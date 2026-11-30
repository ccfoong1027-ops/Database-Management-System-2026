"""E7 (N16): data integrity tests (``docs/prereg.md`` H5, workload W4).

A fixed list of invalid (and a few valid-but-dubious) writes is tried on each of the four
configurations, and each outcome is compared with the prediction written down before the run
(``CASES``; table in ``new/design/e7_cases.md``, made with ``--write-cases``).

Every test runs on **throw-away copies of the Stage I databases**, never on the experiment data:
- PostgreSQL: ``e7_s1_default`` (``TEMPLATE ecom_s1``) and ``e7_s1_tuned`` (``TEMPLATE
  ecom_s1_tuned``), on the ``pg-tuned`` service (constraints do not depend on the settings).
- MongoDB: ``ecom_e7_s1`` (copy of Mongo-baseline ``ecom_s1``, as generated: no validator, only
  ``_id`` indexes) and ``ecom_e7_s1_opt`` (copy of ``ecom_s1_opt`` plus Mongo-optimised's integrity
  set-up: the ``$jsonSchema`` validator of ``new/design/mongo_opt_validator.json`` and a unique
  index on ``customers.email``), on ``mongo-rs`` (transactions need the replica set).
The copies are dropped and made again at the start of every run.

Outcomes: ``rejected`` (the database refused the write), ``accepted`` (committed without
error; I04, I05 and I11 also read back what was stored),
``rolled_back`` / ``partial`` (atomicity cases: is the first write still there after the second
failed?), ``consistent`` / ``stale`` (after a customer moves country: do order queries report the
new country?).

    python -m new.experiments.e7 --write-cases     # regenerate new/design/e7_cases.md
    python -m new.experiments.e7                   # run all cases (a few minutes)
"""
import argparse
import csv
import json
from datetime import datetime, timezone

import psycopg
from bson import ObjectId

from new.experiments.e1 import Log, switch
from new.harness.mixed import ensure_replset
from new.harness.runner import REPO, close, connect

CONFIGS = ["pg_default", "pg_tuned", "mongo_base", "mongo_opt"]
PG_COPY = {"pg_default": ("e7_s1_default", "ecom_s1"), "pg_tuned": ("e7_s1_tuned", "ecom_s1_tuned")}
MONGO_COPY = {"mongo_base": ("ecom_e7_s1", "ecom_s1"), "mongo_opt": ("ecom_e7_s1_opt", "ecom_s1_opt")}
VALIDATOR = REPO / "new" / "design" / "mongo_opt_validator.json"
NEW = 900_000_000            # ids for new rows/documents (far above any real id)
MISSING = 999_999_999        # an id that exists nowhere

R, A = "rejected", "accepted"
ALL_R = {"pg_default": R, "pg_tuned": R, "mongo_base": A, "mongo_opt": R}   # rule in PG + validator
FK = {"pg_default": R, "pg_tuned": R, "mongo_base": A, "mongo_opt": A}      # foreign keys
NONE = dict.fromkeys(CONFIGS, A)                                           # no schema has the rule

# id, rule, what is tried, predicted outcome per configuration, why (prereg H5)
CASES = [
    ("I01", "foreign key", "order for a customer that does not exist", FK, "FKs: PG only"),
    ("I02", "foreign key", "order item for a product that does not exist", FK, "FKs: PG only"),
    ("I03", "foreign key", "review of a product that does not exist", FK, "FKs: PG only"),
    ("I04", "foreign key", "delete a customer who has orders", FK,
     "PG refuses (no ON DELETE); MongoDB deletes and leaves the orders orphaned"),
    ("I05", "foreign key", "delete a product that appears in orders", FK, "as I04"),
    ("I06", "NOT NULL / required", "customer without an email", ALL_R,
     "PG NOT NULL; Mongo-opt validator 'required'; Mongo-baseline has no validator"),
    ("I07", "NOT NULL / required", "product without a price", ALL_R, "as I06"),
    ("I08", "NOT NULL / required", "order item without a quantity", ALL_R, "as I06"),
    ("I09", "type", "product price given as text 'abc'", ALL_R,
     "PG numeric column; validator bsonType number"),
    ("I10", "type", "order date given as text 'not a date'", ALL_R,
     "PG timestamp column; validator bsonType date"),
    ("I11", "type", "product stock 2.5 (integer column)",
     {"pg_default": A, "pg_tuned": A, "mongo_base": A, "mongo_opt": R},
     "PG casts 2.5 to integer (rounds to 3) on assignment; validator requires int"),
    ("I12", "CHECK / range", "review rating 6", ALL_R, "PG CHECK rating 1-5; validator 1-5"),
    ("I13", "CHECK / range", "review rating 0", ALL_R, "as I12"),
    ("I14", "range (no rule)", "product price -5", NONE,
     "no CHECK on price in the article's schema; the validator mirrors PG, so no rule either"),
    ("I15", "range (no rule)", "product stock -1", NONE, "as I14"),
    ("I16", "range (no rule)", "order item quantity 0", NONE, "as I14"),
    ("I17", "enumeration", "order with an unknown payment method", ALL_R,
     "PG: FK to paymentmethod; validator enum"),
    ("I18", "enumeration", "order with an unknown status", ALL_R,
     "PG: FK to orderstatus; validator enum"),
    ("I19", "uniqueness", "customer with an email that already exists", ALL_R,
     "PG UNIQUE(email); Mongo-opt unique index; Mongo-baseline has none"),
    ("I20", "uniqueness", "product with an existing product ID",
     {"pg_default": R, "pg_tuned": R, "mongo_base": A, "mongo_opt": R},
     "PG primary key; Mongo-opt _id; Mongo-baseline's productID is a plain field"),
    ("I21", "atomicity", "order, then a failing second write, in one transaction",
     dict.fromkeys(CONFIGS, "rolled_back"), "both DBMS roll back a transaction (MongoDB on rs0)"),
    ("I22", "atomicity", "the same two writes without a transaction",
     dict.fromkeys(CONFIGS, "partial"), "each write commits alone: the order stays"),
    ("I23", "staleness", "a customer moves to another country; do their orders report it?",
     {"pg_default": "consistent", "pg_tuned": "consistent", "mongo_base": "consistent",
      "mongo_opt": "stale"},
     "PG joins at query time; Mongo-baseline's select_test6 looks the customer up; "
     "Mongo-opt copied the country into each order (extended reference)"),
]


def write_cases():
    lines = ["# E7 integrity test cases (N16, prereg H5, W4)", "",
             "Generated by `python -m new.experiments.e7 --write-cases` from `CASES` in "
             "`new/experiments/e7.py`. Fixed and committed **before** the E7 run (30 Nov 2026).",
             "Predictions follow prereg H5 applied to the actual schemas: the article's "
             "PostgreSQL schema (16 foreign keys, 14 primary keys, UNIQUE email and countryname, "
             "NOT NULL columns, one CHECK: rating 1-5), Mongo-baseline as generated (no validator, "
             "only `_id` indexes), Mongo-optimised with its `$jsonSchema` validator "
             "(`mongo_opt_validator.json`, which mirrors the PostgreSQL column types, NOT NULL "
             "and CHECK rules) and a unique index on `customers.email`.", "",
             "| Case | Rule | Write tried | PG-default | PG-tuned | Mongo-baseline | "
             "Mongo-optimised | Why |", "|---|---|---|---|---|---|---|---|"]
    for cid, rule, text, pred, why in CASES:
        lines.append(f"| {cid} | {rule} | {text} | " +
                     " | ".join(pred[c] for c in CONFIGS) + f" | {why} |")
    (REPO / "new" / "design" / "e7_cases.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- PostgreSQL
def pg_copies(log):
    admin = connect("pg_tuned", "postgres")
    try:
        for target, source in PG_COPY.values():
            admin.execute(f'DROP DATABASE IF EXISTS "{target}"')
            admin.execute(f'CREATE DATABASE "{target}" TEMPLATE "{source}"')
            log(f"PostgreSQL copy {target} from {source}")
    finally:
        close(admin)


def pg_try(conn, *stmts):
    """Run statements in one transaction: 'accepted' if committed, else 'rejected' + error."""
    try:
        with conn.transaction():
            for sql, params in stmts:
                conn.execute(sql, params)
        return A, ""
    except psycopg.Error as e:
        return R, f"{type(e).__name__}: {str(e).splitlines()[0]}"


def pg_cases(conn):
    one = lambda sql, p=(): conn.execute(sql, p).fetchone()            # noqa: E731
    cust = one("SELECT min(customerid) FROM customerorder")[0]          # has orders
    order = one("SELECT min(orderid) FROM customerorder")[0]
    prod = one("SELECT min(productid) FROM orderitem")[0]               # appears in orders
    email = one("SELECT email FROM customer WHERE customerid = %s", (cust,))[0]
    item = one("SELECT min(orderitemid) FROM orderitem")[0]
    order_sql = ("INSERT INTO customerorder (orderid, orderdate, customerid, statusid, "
                 "paymentmethodid, totalamount) VALUES (%s, now(), %s, %s, %s, 10)")
    st_id = one("SELECT min(statusid) FROM orderstatus")[0]
    pm_id = one("SELECT min(methodid) FROM paymentmethod")[0]
    prod_sql = "INSERT INTO product (productid, productname, price, stock) VALUES (%s, %s, %s, %s)"
    item_sql = ("INSERT INTO orderitem (orderitemid, orderid, productid, quantity, unitprice) "
                "VALUES (%s, %s, %s, %s, 1)")
    rev_sql = "INSERT INTO review (reviewid, customerid, productid, rating) VALUES (%s, %s, %s, %s)"
    out = {}
    out["I01"] = pg_try(conn, (order_sql, (NEW + 1, MISSING, st_id, pm_id)))
    out["I02"] = pg_try(conn, (item_sql, (NEW + 2, order, MISSING, 1)))
    out["I03"] = pg_try(conn, (rev_sql, (NEW + 3, cust, MISSING, 4)))
    out["I04"] = pg_try(conn, ("DELETE FROM customer WHERE customerid = %s", (cust,)))
    out["I05"] = pg_try(conn, ("DELETE FROM product WHERE productid = %s", (prod,)))
    out["I06"] = pg_try(conn, ("INSERT INTO customer (customerid, firstname) VALUES (%s, 'X')",
                               (NEW + 6,)))
    out["I07"] = pg_try(conn, ("INSERT INTO product (productid, productname, stock) "
                               "VALUES (%s, 'X', 1)", (NEW + 7,)))
    out["I08"] = pg_try(conn, ("INSERT INTO orderitem (orderitemid, orderid, productid, unitprice) "
                               "VALUES (%s, %s, %s, 1)", (NEW + 8, order, prod)))
    out["I09"] = pg_try(conn, (prod_sql, (NEW + 9, "X", "abc", 1)))
    out["I10"] = pg_try(conn, ("INSERT INTO customerorder (orderid, orderdate, customerid) "
                               "VALUES (%s, %s, %s)", (NEW + 10, "not a date", cust)))
    out["I11"] = pg_try(conn, ("INSERT INTO product (productid, productname, price, stock) "
                               "VALUES (%s, 'X', 10, 2.5)", (NEW + 11,)))
    if out["I11"][0] == A:
        out["I11"] = (A, f"stored stock = {one('SELECT stock FROM product WHERE productid = %s', (NEW + 11,))[0]}")
    out["I12"] = pg_try(conn, (rev_sql, (NEW + 12, cust, prod, 6)))
    out["I13"] = pg_try(conn, (rev_sql, (NEW + 13, cust, prod, 0)))
    out["I14"] = pg_try(conn, (prod_sql, (NEW + 14, "X", -5, 1)))
    out["I15"] = pg_try(conn, (prod_sql, (NEW + 15, "X", 10, -1)))
    out["I16"] = pg_try(conn, (item_sql, (NEW + 16, order, prod, 0)))
    out["I17"] = pg_try(conn, (order_sql, (NEW + 17, cust, st_id, MISSING)))
    out["I18"] = pg_try(conn, (order_sql, (NEW + 18, cust, MISSING, pm_id)))
    out["I19"] = pg_try(conn, ("INSERT INTO customer (customerid, firstname, email) "
                               "VALUES (%s, 'X', %s)", (NEW + 19, email)))
    out["I20"] = pg_try(conn, (prod_sql, (prod, "X", 10, 1)))
    # I21/I22: a valid order, then an order item with an existing primary key (fails)
    r = pg_try(conn, (order_sql, (NEW + 21, cust, st_id, pm_id)),
               (item_sql, (item, NEW + 21, prod, 1)))
    there = one("SELECT count(*) FROM customerorder WHERE orderid = %s", (NEW + 21,))[0]
    out["I21"] = ("partial" if there else "rolled_back", f"second write: {r[1]}")
    a = pg_try(conn, (order_sql, (NEW + 22, cust, st_id, pm_id)))
    b = pg_try(conn, (item_sql, (item, NEW + 22, prod, 1)))
    there = one("SELECT count(*) FROM customerorder WHERE orderid = %s", (NEW + 22,))[0]
    out["I22"] = ("partial" if there and a[0] == A else "rolled_back", f"second write: {b[1]}")
    # I23: move another customer (of the newest order) to an address in another country
    cust = one("SELECT customerid FROM customerorder ORDER BY orderid DESC LIMIT 1")[0]
    old = one("SELECT co.countryid FROM customer c JOIN address a USING (addressid) "
              "JOIN street s USING (streetid) JOIN city ci USING (cityid) "
              "JOIN country co USING (countryid) WHERE c.customerid = %s", (cust,))[0]
    addr, new_country = one(
        "SELECT a.addressid, co.countryname FROM address a JOIN street s USING (streetid) "
        "JOIN city ci USING (cityid) JOIN country co USING (countryid) "
        "WHERE co.countryid <> %s ORDER BY a.addressid LIMIT 1", (old,))
    conn.execute("UPDATE customer SET addressid = %s WHERE customerid = %s", (addr, cust))
    n, stale = one(
        "SELECT count(*), count(*) FILTER (WHERE co.countryname <> %s) FROM customerorder o "
        "JOIN customer c ON o.customerid = c.customerid JOIN address a ON c.addressid = a.addressid "
        "JOIN street s ON a.streetid = s.streetid JOIN city ci ON ci.cityid = s.cityid "
        "JOIN country co ON co.countryid = ci.countryid WHERE c.customerid = %s",
        (new_country, cust))
    out["I23"] = ("stale" if stale else "consistent", f"{stale} of {n} orders show the old country")
    return out


# --------------------------------------------------------------------------- MongoDB
def mongo_copies(client, log):
    for config, (target, source) in MONGO_COPY.items():
        client.drop_database(target)
        for coll in client[source].list_collection_names():
            client[source][coll].aggregate([{"$out": {"db": target, "coll": coll}}])
        log(f"MongoDB copy {target} from {source}")
    db = client[MONGO_COPY["mongo_opt"][0]]
    validator = json.loads(VALIDATOR.read_text(encoding="utf-8"))
    for coll, schema in validator.items():
        bad = db[coll].count_documents({"$nor": [{"$jsonSchema": schema}]})
        if bad:
            raise SystemExit(f"{coll}: {bad} existing documents fail the validator")
        db.command("collMod", coll, validator={"$jsonSchema": schema},
                   validationLevel="strict", validationAction="error")
    db.customers.create_index("email", unique=True, name="ux_email")
    log("Mongo-optimised copy: validator on "
        f"{', '.join(validator)} (all existing documents pass), unique index on customers.email")


def m_try(fn):
    try:
        fn()
        return A, ""
    except Exception as e:                      # pymongo raises WriteError / DuplicateKeyError
        msg = str(e).splitlines()[0][:200]
        return R, f"{type(e).__name__}: {msg}"


def mongo_cases(db, config):
    opt = config == "mongo_opt"
    client = db.client
    if opt:
        cust_doc = db.customers.find_one({"_id": db.orders.find_one(sort=[("_id", 1)])["customer"]["customerID"]})
        prod_doc = db.products.find_one({"_id": db.orders.find_one(sort=[("_id", 1)])["items"][0]["productID"]})
    else:
        o = db.orders.find_one(sort=[("_id", 1)])
        cust_doc = db.customers.find_one({"email": o["customer"]["email"]})
        prod_doc = db.products.find_one({"productName": o["items"][0]["productName"]})
    now = datetime.now(timezone.utc)

    def order(oid, **over):
        if opt:
            d = {"_id": oid, "orderDate": now, "status": "Pending", "paymentMethod": "PayPal",
                 "customer": {"customerID": cust_doc["_id"], "firstName": "X", "secondName": "Y",
                              "city": "C", "country": "C"},
                 "items": [{"productID": prod_doc["_id"], "productName": "P", "unitPrice": 1.0,
                            "quantity": 1, "discount": 0.0}],
                 "totalAmount": 1.0, "grossTotal": 1.0}
        else:
            d = {"_id": ObjectId(), "orderDate": now, "status": "Pending", "paymentMethod": "PayPal",
                 "customer": {"firstName": "X", "secondName": "Y", "email": cust_doc["email"]},
                 "items": [{"productName": prod_doc["productName"], "unitPrice": 1.0,
                            "quantity": 1, "discount": 0.0}],
                 "totalAmount": 1.0}
        for k, v in over.items():
            d[k] = v
        return d

    def item(**over):
        it = dict(order(0)["items"][0])
        it.update(over)
        return {k: v for k, v in it.items() if v is not ...}

    def product(pid, **over):
        d = {"productName": "X", "price": 10.0, "stock": 1, "brand": {"brandName": "B"}}
        d.update({"_id": pid} if opt else {"productID": pid})
        d.update(over)
        return {k: v for k, v in d.items() if v is not ...}

    def review(rid, pid, rating):
        if opt:
            return {"_id": rid, "customerID": cust_doc["_id"], "productID": pid, "rating": rating,
                    "comment": "x", "reviewDate": now}
        return {"customerID": 1, "product": {"productID": pid, "productName": "X"},
                "rating": rating, "comment": "x", "reviewDate": now}

    rev = db.reviews if opt else db.review
    pkey = prod_doc["_id"] if opt else prod_doc["productID"]
    out = {}
    cust_missing = {"customerID": MISSING, "firstName": "X", "secondName": "Y", "city": "C",
                    "country": "C"} if opt else {"firstName": "X", "secondName": "Y",
                                                 "email": "nobody@example.invalid"}
    out["I01"] = m_try(lambda: db.orders.insert_one(order(NEW + 1, customer=cust_missing)))
    bad_item = item(productID=MISSING) if opt else item(productName="No such product")
    out["I02"] = m_try(lambda: db.orders.insert_one(order(NEW + 2, items=[bad_item])))
    out["I03"] = m_try(lambda: rev.insert_one(review(NEW + 3, MISSING, 4)))
    ckey = {"_id": cust_doc["_id"]} if opt else {"email": cust_doc["email"]}
    oref = {"customer.customerID": cust_doc["_id"]} if opt else {"customer.email": cust_doc["email"]}
    out["I04"] = m_try(lambda: db.customers.delete_one(ckey))
    if out["I04"][0] == A:
        out["I04"] = (A, f"{db.orders.count_documents(oref)} orders now reference a deleted customer")
    pref = {"items.productID": pkey} if opt else {"items.productName": prod_doc["productName"]}
    out["I05"] = m_try(lambda: db.products.delete_one({"_id": prod_doc["_id"]}))
    if out["I05"][0] == A:
        out["I05"] = (A, f"{db.orders.count_documents(pref)} orders now reference a deleted product")
    # the customer and product are needed again below: put them back
    db.customers.insert_one(cust_doc)
    db.products.insert_one(prod_doc)
    out["I06"] = m_try(lambda: db.customers.insert_one(
        {"_id": NEW + 6, "firstName": "X"} if opt else {"firstName": "X"}))
    out["I07"] = m_try(lambda: db.products.insert_one(product(NEW + 7, price=...)))
    out["I08"] = m_try(lambda: db.orders.insert_one(order(NEW + 8, items=[item(quantity=...)])))
    out["I09"] = m_try(lambda: db.products.insert_one(product(NEW + 9, price="abc")))
    out["I10"] = m_try(lambda: db.orders.insert_one(order(NEW + 10, orderDate="not a date")))
    out["I11"] = m_try(lambda: db.products.insert_one(product(NEW + 11, stock=2.5)))
    if out["I11"][0] == A:
        k = {"_id": NEW + 11} if opt else {"productID": NEW + 11}
        out["I11"] = (A, f"stored stock = {db.products.find_one(k)['stock']}")
    out["I12"] = m_try(lambda: rev.insert_one(review(NEW + 12, pkey, 6)))
    out["I13"] = m_try(lambda: rev.insert_one(review(NEW + 13, pkey, 0)))
    out["I14"] = m_try(lambda: db.products.insert_one(product(NEW + 14, price=-5.0)))
    out["I15"] = m_try(lambda: db.products.insert_one(product(NEW + 15, stock=-1)))
    out["I16"] = m_try(lambda: db.orders.insert_one(order(NEW + 16, items=[item(quantity=0)])))
    out["I17"] = m_try(lambda: db.orders.insert_one(order(NEW + 17, paymentMethod="Bitcoin")))
    out["I18"] = m_try(lambda: db.orders.insert_one(order(NEW + 18, status="Lost")))
    out["I19"] = m_try(lambda: db.customers.insert_one(
        {"_id": NEW + 19, "firstName": "X", "email": cust_doc["email"]} if opt
        else {"firstName": "X", "email": cust_doc["email"]}))
    out["I20"] = m_try(lambda: db.products.insert_one(product(pkey)))
    # I21/I22: a valid order, then a product with an existing _id (fails in both models)
    first21, first22 = order(NEW + 21), order(NEW + 22)

    def txn(s):
        db.orders.insert_one(first21, session=s)
        db.products.insert_one(dict(prod_doc), session=s)
    with client.start_session() as s:
        r = m_try(lambda: s.with_transaction(txn))
    there = db.orders.count_documents({"_id": first21["_id"]})
    out["I21"] = ("partial" if there else "rolled_back", f"second write: {r[1]}")
    a = m_try(lambda: db.orders.insert_one(first22))
    b = m_try(lambda: db.products.insert_one(dict(prod_doc)))
    there = db.orders.count_documents({"_id": first22["_id"]})
    out["I22"] = ("partial" if there and a[0] == A else "rolled_back", f"second write: {b[1]}")
    # I23: another customer (of the newest order whose customer has a unique email) moves to
    # another country; what does select_test6's data say?
    for o in db.orders.find(sort=[("_id", -1)]):
        c2 = (db.customers.find_one({"_id": o["customer"]["customerID"]}) if opt else
              db.customers.find_one({"email": o["customer"]["email"]}))
        if c2 and c2["email"] != cust_doc["email"] and                 db.customers.count_documents({"email": c2["email"]}) == 1:
            cust_doc = c2
            break
    ckey = {"_id": cust_doc["_id"]} if opt else {"email": cust_doc["email"]}
    oref = ({"customer.customerID": cust_doc["_id"]} if opt
            else {"customer.email": cust_doc["email"]})
    old_country = cust_doc["address"]["country"]
    new_country = next(c for c in sorted(db.customers.distinct("address.country")) if c != old_country)
    db.customers.update_one(ckey, {"$set": {"address.country": new_country}})
    if opt:      # select_test6 reads the country stored in each order
        n = db.orders.count_documents(oref)
        stale = db.orders.count_documents({**oref, "customer.country": {"$ne": new_country}})
    else:        # select_test6 (adapted) looks the customer up by email at query time
        n = db.orders.count_documents(oref)
        stale = sum(1 for o in db.orders.aggregate([
            {"$match": oref},
            {"$lookup": {"from": "customers", "localField": "customer.email",
                         "foreignField": "email", "as": "cust"}},
            {"$unwind": "$cust"},
            {"$match": {"cust.address.country": {"$ne": new_country}}}]))
    out["I23"] = ("stale" if stale else "consistent", f"{stale} of {n} orders show the old country")
    return out


# --------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="E7: data integrity tests")
    ap.add_argument("--exp", default="e7")
    ap.add_argument("--write-cases", action="store_true")
    a = ap.parse_args(argv)
    if a.write_cases:
        write_cases()
        print("wrote new/design/e7_cases.md")
        return
    out_dir = REPO / "results" / "raw" / a.exp
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    log = Log(out_dir / f"{stamp}_e7_log.txt")
    log(f"E7 start: {len(CASES)} cases x {len(CONFIGS)} configurations, on Stage I copies")
    results = {}
    switch("pg-tuned", log)
    pg_copies(log)
    for config, (dbname, _) in PG_COPY.items():
        conn = connect(config, dbname)
        try:
            results[config] = pg_cases(conn)
        finally:
            close(conn)
    switch("mongo-rs", log)
    ensure_replset()
    db0 = connect("mongo_base", "admin")
    try:
        mongo_copies(db0.client, log)
        for config, (dbname, _) in MONGO_COPY.items():
            results[config] = mongo_cases(db0.client[dbname], config)
    finally:
        close(db0)
    rows, wrong = [], 0
    for cid, rule, text, pred, why in CASES:
        for c in CONFIGS:
            got, detail = results[c][cid]
            ok = got == pred[c]
            wrong += not ok
            rows.append({"case": cid, "rule": rule, "write": text, "config": c,
                         "predicted": pred[c], "outcome": got, "as_predicted": ok,
                         "detail": detail})
            log(f"{cid} {c:<10} predicted {pred[c]:<11} got {got:<11} "
                f"{'OK' if ok else 'DIFFERS'}  {detail[:110]}")
    path = REPO / "results" / "processed" / f"integrity_{a.exp}.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (out_dir / f"{stamp}_e7_results.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    log(f"E7 finished: {len(rows) - wrong} of {len(rows)} outcomes as predicted ({path.relative_to(REPO)})")


if __name__ == "__main__":
    main()
