"""Build the Mongo-optimised database from PostgreSQL (N06).

Reads the normalised PostgreSQL database of one stage (default ``ecom_<stage>``) and writes the
documents described in ``new/design/mongo_opt.md`` section 3 into ``ecom_<stage>_opt``:
customers, products (with categories and review summary), orders (with items, the customer's
extended reference and the computed gross total) and reviews.

Run from the repository root with both ``pg-default`` (or ``pg-tuned``) and ``mongo`` up:

    python -m new.migrate.migrate_to_opt --stage s1 --create-indexes

The target database is dropped first, so the script can be re-run. It checks the result against
PostgreSQL and writes a log to ``results/raw/migration/``. Nothing here is timed for the
experiments; the migration time is recorded only as a one-off load cost.
"""
import argparse
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import psycopg
import pymongo
from dotenv import load_dotenv
from psycopg.rows import dict_row
from pymongo import MongoClient

REPO = Path(__file__).resolve().parents[2]
BATCH = 5000

SQL_CUSTOMERS = """
SELECT c.customerid, c.firstname, c.secondname, c.email, c.phone,
       a.houseno, a.apartno, a.postalcode, s.streetname, ci.cityname, co.countryname
FROM customer c
LEFT JOIN address a  ON a.addressid = c.addressid
LEFT JOIN street s   ON s.streetid = a.streetid
LEFT JOIN city ci    ON ci.cityid = s.cityid
LEFT JOIN country co ON co.countryid = ci.countryid
ORDER BY c.customerid
"""

SQL_PRODUCTS = """
SELECT p.productid, p.productname, p.description, p.price, p.stock,
       b.brandid, b.brandname,
       COALESCE(cat.categories, '[]'::json) AS categories,
       COALESCE(r.cnt, 0) AS review_count, r.minrating, COALESCE(r.lowcnt, 0) AS low_count
FROM product p
LEFT JOIN brand b ON b.brandid = p.brandid
LEFT JOIN (
    SELECT pc.productid,
           json_agg(json_build_object('categoryID', c.categoryid,
                                      'categoryName', c.categoryname)
                    ORDER BY c.categoryid) AS categories
    FROM productcategory pc
    JOIN category c ON c.categoryid = pc.categoryid
    GROUP BY pc.productid
) cat ON cat.productid = p.productid
LEFT JOIN (
    SELECT productid, count(*) AS cnt, min(rating) AS minrating,
           count(*) FILTER (WHERE rating < 3) AS lowcnt
    FROM review
    GROUP BY productid
) r ON r.productid = p.productid
ORDER BY p.productid
"""

# Items are aggregated once with GROUP BY (not a correlated subquery per order), because the
# PG-default database has no index on orderitem.orderid.
SQL_ORDERS = """
SELECT o.orderid, o.orderdate, os.statusname, pm.methodname, o.totalamount,
       c.customerid, c.firstname, c.secondname,
       hci.cityname AS home_city, hco.countryname AS home_country,
       sa.houseno AS s_houseno, sa.apartno AS s_apartno, sa.postalcode AS s_postalcode,
       ss.streetname AS s_street, sci.cityname AS s_city, sco.countryname AS s_country,
       COALESCE(it.items, '[]'::json) AS items, it.gross
FROM customerorder o
LEFT JOIN orderstatus os   ON os.statusid = o.statusid
LEFT JOIN paymentmethod pm ON pm.methodid = o.paymentmethodid
LEFT JOIN customer c       ON c.customerid = o.customerid
LEFT JOIN address ha       ON ha.addressid = c.addressid
LEFT JOIN street hs        ON hs.streetid = ha.streetid
LEFT JOIN city hci         ON hci.cityid = hs.cityid
LEFT JOIN country hco      ON hco.countryid = hci.countryid
LEFT JOIN address sa       ON sa.addressid = o.shippingaddressid
LEFT JOIN street ss        ON ss.streetid = sa.streetid
LEFT JOIN city sci         ON sci.cityid = ss.cityid
LEFT JOIN country sco      ON sco.countryid = sci.countryid
LEFT JOIN (
    SELECT oi.orderid,
           json_agg(json_build_object('productID', oi.productid,
                                      'productName', p.productname,
                                      'unitPrice', oi.unitprice,
                                      'quantity', oi.quantity,
                                      'discount', oi.discount)
                    ORDER BY oi.orderitemid) AS items,
           SUM(oi.unitprice * oi.quantity) AS gross
    FROM orderitem oi
    JOIN product p ON p.productid = oi.productid
    GROUP BY oi.orderid
) it ON it.orderid = o.orderid
ORDER BY o.orderid
"""

SQL_REVIEWS = """
SELECT reviewid, customerid, productid, rating, comment, reviewdate
FROM review
ORDER BY reviewid
"""


def num(x):
    """PostgreSQL NUMERIC arrives as Decimal, which BSON cannot store; use a double."""
    return float(x) if isinstance(x, Decimal) else x


def customer_doc(r):
    return {
        "_id": r["customerid"], "firstName": r["firstname"], "secondName": r["secondname"],
        "email": r["email"], "phone": r["phone"],
        "address": {"houseNo": r["houseno"], "apartNo": r["apartno"],
                    "postalCode": r["postalcode"], "street": r["streetname"],
                    "city": r["cityname"], "country": r["countryname"]},
    }


def product_doc(r):
    return {
        "_id": r["productid"], "productName": r["productname"],
        "description": r["description"], "price": num(r["price"]), "stock": r["stock"],
        "brand": {"brandID": r["brandid"], "brandName": r["brandname"]},
        "categories": r["categories"],
        "reviewStats": {"count": r["review_count"], "minRating": r["minrating"],
                        "lowCount": r["low_count"]},
    }


def order_doc(r):
    return {
        "_id": r["orderid"], "orderDate": r["orderdate"], "status": r["statusname"],
        "paymentMethod": r["methodname"],
        "customer": {"customerID": r["customerid"], "firstName": r["firstname"],
                     "secondName": r["secondname"], "city": r["home_city"],
                     "country": r["home_country"]},
        "shippingAddress": {"street": r["s_street"], "houseNo": r["s_houseno"],
                            "apartNo": r["s_apartno"], "postalCode": r["s_postalcode"],
                            "city": r["s_city"], "country": r["s_country"]},
        "items": r["items"],
        "totalAmount": num(r["totalamount"]),
        "grossTotal": num(r["gross"]) if r["gross"] is not None else 0.0,
    }


def review_doc(r):
    return {"_id": r["reviewid"], "customerID": r["customerid"], "productID": r["productid"],
            "rating": r["rating"], "comment": r["comment"], "reviewDate": r["reviewdate"]}


def copy_collection(pg, mdb, name, sql, to_doc):
    """Stream rows from PostgreSQL with a server-side cursor and insert them in batches."""
    t0 = time.perf_counter()
    n = 0
    batch = []
    with pg.cursor(name=f"mig_{name}", row_factory=dict_row) as cur:
        cur.itersize = BATCH
        cur.execute(sql)
        for row in cur:
            batch.append(to_doc(row))
            if len(batch) >= BATCH:
                mdb[name].insert_many(batch, ordered=False)
                n += len(batch)
                batch = []
    if batch:
        mdb[name].insert_many(batch, ordered=False)
        n += len(batch)
    secs = time.perf_counter() - t0
    print(f"  {name:<10} {n:>9,} documents  {secs:7.1f} s")
    return {"documents": n, "seconds": round(secs, 2)}


def check(pg, mdb):
    """Compare the migrated data with PostgreSQL. Returns a list of (name, pg, mongo, ok)."""
    def one(sql):
        with pg.cursor() as cur:
            return cur.execute(sql).fetchone()[0]

    agg = lambda coll, pipe: next(mdb[coll].aggregate(pipe), {}).get("v")  # noqa: E731
    rows = [
        ("customers", one("SELECT count(*) FROM customer"),
         mdb.customers.count_documents({})),
        ("products", one("SELECT count(*) FROM product"), mdb.products.count_documents({})),
        ("orders", one("SELECT count(*) FROM customerorder"), mdb.orders.count_documents({})),
        ("reviews", one("SELECT count(*) FROM review"), mdb.reviews.count_documents({})),
        ("order items", one("SELECT count(*) FROM orderitem"),
         agg("orders", [{"$group": {"_id": None, "v": {"$sum": {"$size": "$items"}}}}])),
        ("product-category links", one("SELECT count(*) FROM productcategory"),
         agg("products", [{"$group": {"_id": None, "v": {"$sum": {"$size": "$categories"}}}}])),
        ("sum of gross totals", round(float(one(
            "SELECT COALESCE(SUM(unitprice * quantity), 0) FROM orderitem")), 2),
         round(agg("orders", [{"$group": {"_id": None, "v": {"$sum": "$grossTotal"}}}]) or 0, 2)),
        ("products with a rating < 3",
         one("SELECT count(DISTINCT productid) FROM review WHERE rating < 3"),
         mdb.products.count_documents({"reviewStats.minRating": {"$lt": 3}})),
        ("orders without home country", 0,
         mdb.orders.count_documents({"customer.country": None})),
    ]
    out = []
    for name, p, m in rows:
        ok = abs(p - m) < 0.01 if isinstance(p, float) else p == m
        out.append((name, p, m, ok))
    return out


def create_indexes(mongo_db, container):
    js = REPO / "new" / "design" / "mongo_opt_indexes.js"
    subprocess.run(["docker", "cp", str(js), f"{container}:/tmp/mongo_opt_indexes.js"],
                   check=True, capture_output=True)
    res = subprocess.run(["docker", "exec", container, "mongosh", mongo_db, "--quiet",
                          "/tmp/mongo_opt_indexes.js"], check=True, capture_output=True,
                         text=True)
    print(res.stdout.strip())


def git_commit():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True,
                              capture_output=True, text=True).stdout.strip()
    except Exception:  # not fatal: the log just has no commit
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage", required=True, help="s1, s2, s3 (or a test name such as t0)")
    ap.add_argument("--pg-db", help="source PostgreSQL database (default ecom_<stage>)")
    ap.add_argument("--mongo-db", help="target MongoDB database (default ecom_<stage>_opt)")
    ap.add_argument("--create-indexes", action="store_true",
                    help="run new/design/mongo_opt_indexes.js in the mongo container afterwards")
    ap.add_argument("--mongo-container", default="mongo")
    a = ap.parse_args()
    pg_db = a.pg_db or f"ecom_{a.stage}"
    mongo_db = a.mongo_db or f"ecom_{a.stage}_opt"

    load_dotenv(REPO / "docker" / ".env")
    dsn = (f"host={os.environ.get('PG_HOST', 'localhost')} "
           f"port={os.environ.get('PG_PORT', '5432')} dbname={pg_db} "
           f"user={os.environ['PG_USER']} password={os.environ['PG_PASSWORD']}")
    client = MongoClient(os.environ.get("MONGO_URI", "mongodb://localhost:27017"),
                         serverSelectionTimeoutMS=5000)
    client.drop_database(mongo_db)
    mdb = client[mongo_db]

    started = datetime.now(timezone.utc)
    print(f"Migrating PostgreSQL {pg_db} -> MongoDB {mongo_db}")
    steps = {}
    with psycopg.connect(dsn) as pg:          # one read-only transaction: a consistent snapshot
        pg.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        steps["customers"] = copy_collection(pg, mdb, "customers", SQL_CUSTOMERS, customer_doc)
        steps["products"] = copy_collection(pg, mdb, "products", SQL_PRODUCTS, product_doc)
        steps["orders"] = copy_collection(pg, mdb, "orders", SQL_ORDERS, order_doc)
        steps["reviews"] = copy_collection(pg, mdb, "reviews", SQL_REVIEWS, review_doc)
        checks = check(pg, mdb)

    if a.create_indexes:
        create_indexes(mongo_db, a.mongo_container)

    print("Checks against PostgreSQL:")
    for name, p, m, ok in checks:
        print(f"  {'OK  ' if ok else 'FAIL'} {name:<30} postgres={p}  mongo={m}")
    all_ok = all(ok for *_, ok in checks)

    log = {
        "task": "N06 migration PostgreSQL -> Mongo-optimised",
        "stage": a.stage, "source": f"postgresql/{pg_db}", "target": f"mongodb/{mongo_db}",
        "started_utc": started.isoformat(timespec="seconds"),
        "total_seconds": round(sum(s["seconds"] for s in steps.values()), 2),
        "steps": steps, "indexes_created": a.create_indexes,
        "checks": [{"name": n, "postgres": p, "mongo": m, "ok": ok} for n, p, m, ok in checks],
        "all_checks_ok": all_ok, "git_commit": git_commit(),
        "python": platform.python_version(), "psycopg": psycopg.__version__,
        "pymongo": pymongo.version, "mongodb": client.server_info()["version"],
    }
    out_dir = REPO / "results" / "raw" / "migration"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{started:%Y%m%d-%H%M}_{a.stage}.json"
    out.write_text(json.dumps(log, indent=2, default=str), encoding="utf-8")
    print(f"Log: {out.relative_to(REPO)}")
    print("ALL CHECKS OK" if all_ok else "SOME CHECKS FAILED")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
