"""
base/explain_check.py - was the index really used? (tracker B23, article Section 6.5)
Run from the repo root, venv active, with the database container running and the indexes created:
  python base\\explain_check.py --db pg      (Stage III, select_test2 and select_test4 SQL)
  python base\\explain_check.py --db mongo   (select_test2 find, and the $match of select_test4)
Read-only. Prints the plan evidence; copy it into your notes.
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import psycopg2
import pymongo
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
import queries as Q  # noqa: E402

load_dotenv("docker/.env")
ap = argparse.ArgumentParser()
ap.add_argument("--db", choices=["pg", "mongo"], required=True)
ap.add_argument("--stage", default="s3")
a = ap.parse_args()

if a.db == "pg":
    conn = psycopg2.connect(dbname=f"ecom_{a.stage}", user=os.environ["PG_USER"],
                            password=os.environ["PG_PASSWORD"], host="localhost", port=5432)
    cur = conn.cursor()
    for name in ("select_test2", "select_test4"):
        sql, params = Q.PG[name]
        cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params)
        lines = [r[0] for r in cur.fetchall()]
        scans = [l.strip() for l in lines if "Scan" in l]
        print(f"\n== PostgreSQL {name} ({a.stage})")
        for l in scans:
            print("  ", l[:150])
        print("   index used:", any("Index" in l or "Bitmap" in l for l in scans))
        print("  ", [l.strip() for l in lines if l.strip().startswith("Execution Time")])
else:
    db = pymongo.MongoClient("mongodb://localhost:27017/")[f"ecom_{a.stage}"]
    cmds = {
        "select_test2 (find)": {"explain": {"find": "products", "filter": {
            "brand.brandName": {"$regex": "^A"}, "price": {"$gte": 100, "$lte": 300}}},
            "verbosity": "executionStats"},
        "select_test4 ($match on orderDate)": {"explain": {"aggregate": "orders", "cursor": {}, "pipeline": [
            {"$match": {"orderDate": {"$gte": datetime(2024, 1, 1), "$lte": datetime(2024, 12, 31)}}}]},
            "verbosity": "executionStats"},
    }
    for label, cmd in cmds.items():
        r = db.command(cmd)
        text = json.dumps(r, default=str)
        stats = r.get("executionStats") or next(iter(r.get("stages", [{}])), {}).get("$cursor", {}).get("executionStats", {})
        print(f"\n== MongoDB {label} ({a.stage})")
        print("   IXSCAN in plan:", "IXSCAN" in text, "| COLLSCAN in plan:", "COLLSCAN" in text)
        print("   nReturned:", stats.get("nReturned"), "| docsExamined:", stats.get("totalDocsExamined"),
              "| keysExamined:", stats.get("totalKeysExamined"), "| ms:", stats.get("executionTimeMillis"))
