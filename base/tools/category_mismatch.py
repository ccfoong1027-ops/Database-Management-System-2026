"""
BR11: how many products have a different set of category NAMES in PostgreSQL and MongoDB?
Run from the repo root (venv active):  python base/tools/category_mismatch.py
Compares by category name (names can repeat in the category table, so ids are not comparable).
Read-only. Output goes to the screen; copy the table into docs/data.md (section 10).
"""
import os
import psycopg2
import pymongo
from dotenv import load_dotenv

load_dotenv("docker/.env")

print(f"{'stage':6}{'products':>10}{'identical':>11}{'differ':>9}{'differ %':>10}{'no overlap':>12}{'avg PG':>8}{'avg Mongo':>11}")
for stage in ["s1", "s2", "s3"]:
    conn = psycopg2.connect(dbname=f"ecom_{stage}", user=os.environ["PG_USER"],
                            password=os.environ["PG_PASSWORD"], host="localhost", port=5432)
    cur = conn.cursor()
    cur.execute("""SELECT p.productid, COALESCE(array_agg(DISTINCT c.categoryname) FILTER (WHERE c.categoryname IS NOT NULL), '{}')
                   FROM product p LEFT JOIN productcategory pc ON p.productid=pc.productid
                   LEFT JOIN category c ON pc.categoryid=c.categoryid GROUP BY p.productid""")
    pg = {pid: frozenset(names) for pid, names in cur.fetchall()}
    conn.close()

    db = pymongo.MongoClient("mongodb://localhost:27017/")[f"ecom_{stage}"]
    mg = {}
    for d in db.products.find({}, {"productID": 1, "categories.categoryName": 1}):
        mg[d["productID"]] = frozenset(c["categoryName"] for c in d.get("categories", []))

    ids = pg.keys() & mg.keys()
    same = sum(1 for i in ids if pg[i] == mg[i])
    none = sum(1 for i in ids if not (pg[i] & mg[i]))
    n = len(ids)
    avg_pg = sum(len(pg[i]) for i in ids) / n
    avg_mg = sum(len(mg[i]) for i in ids) / n
    print(f"{stage:6}{n:>10}{same:>11}{n-same:>9}{100*(n-same)/n:>9.1f}%{none:>12}{avg_pg:>8.2f}{avg_mg:>11.2f}")
    if len(pg) != len(mg):
        print(f"   note: PG has {len(pg)} products, Mongo has {len(mg)}; compared the {n} common ids")
