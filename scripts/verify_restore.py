"""Check restored Stage I–III databases against the counts in docs/data.md section 4 (Shireen).

Needs pg-default and mongo running together. Read-only.

    python -m scripts.verify_restore            # from the repo root
"""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from pymongo import MongoClient

REPO = Path(__file__).resolve().parents[1]
load_dotenv(REPO / "docker" / ".env")

# docs/data.md section 4 (branch tech-base, 29 Nov 2026)
EXPECTED = {
    "s1": dict(product=5_000, customer=5_000, customerorder=9_000, review=30_000,
               orderitem=48_963, country=10, city=100, street=250, brand=130, category=25),
    "s2": dict(product=100_000, customer=100_000, customerorder=100_000, review=100_000,
               orderitem=551_199, country=82, city=500, street=1_000, brand=1_000, category=250),
    "s3": dict(product=300_000, customer=300_000, customerorder=300_000, review=300_000,
               orderitem=1_651_125, country=159, city=1_000, street=2_000, brand=2_000,
               category=250),
}
MONGO = {"product": "products", "customer": "customers", "customerorder": "orders",
         "review": "review"}


def main():
    dsn = (f"host=localhost port=5432 user={os.environ['PG_USER']} "
           f"password={os.environ['PG_PASSWORD']}")
    mc = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=5000)
    bad = 0
    for stage, exp in EXPECTED.items():
        db = mc[f"ecom_{stage}"]
        with psycopg.connect(f"{dsn} dbname=ecom_{stage}") as pg:
            for table, n in exp.items():
                got = pg.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                if table == "country":        # distinct names, as data.md counts them
                    got = pg.execute("SELECT count(DISTINCT countryname) FROM country").fetchone()[0]
                if table == "orderitem":
                    mg = next(db.orders.aggregate([{"$group": {"_id": None, "n": {
                        "$sum": {"$size": "$items"}}}}]))["n"]
                else:
                    mg = db[MONGO[table]].estimated_document_count() if table in MONGO else None
                ok = got == n and (mg is None or mg == n)
                bad += not ok
                print(f"{stage} {table:14} expected {n:>9,}  PG {got:>9,}  "
                      f"Mongo {'-' if mg is None else f'{mg:,}':>9}  {'OK' if ok else 'MISMATCH'}")
    print("ALL MATCH" if not bad else f"{bad} MISMATCHES")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
