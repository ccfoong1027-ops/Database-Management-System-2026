"""
base/indexed_validation.py - B23, article Section 6.5. Stage III, select_test2 and select_test4.
Run from the repo root, venv active, with ONLY the tested database container running:
    .\\docker\\switch.ps1 pg-default      then   python base\\indexed_validation.py --db pg --keep
    .\\docker\\switch.ps1 mongo           then   python base\\indexed_validation.py --db mongo --keep
In one session it (1) drops the article's indexes if present and times the two queries (baseline),
(2) creates the indexes and times them again (indexed). 15 runs, runs 1-2 excluded, as in the baseline.
Relative change = (baseline mean - indexed mean) / baseline mean x 100, as in Table 6 (negative = indexed slower).
--keep leaves the indexes in place so explain_check.py can be run afterwards; drop them when you are done.
Raw timings go to results/raw/indexed/ (not to results/raw/baseline/).
"""
import argparse
import csv
import os
import statistics
import sys
import time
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
ap.add_argument("--runs", type=int, default=15)
ap.add_argument("--warmup", type=int, default=2)
ap.add_argument("--keep", action="store_true")
a = ap.parse_args()
NAMES = ["select_test2", "select_test4"]

if a.db == "pg":
    conn = psycopg2.connect(dbname=f"ecom_{a.stage}", user=os.environ["PG_USER"],
                            password=os.environ["PG_PASSWORD"], host="localhost", port=5432)
    conn.autocommit = True
    cur = conn.cursor()

    def drop():
        cur.execute("DROP INDEX IF EXISTS idx_product_brandid_price")
        cur.execute("DROP INDEX IF EXISTS idx_customerorder_orderdate")

    def create():
        cur.execute("CREATE INDEX idx_product_brandid_price ON product (brandID, price)")
        cur.execute("CREATE INDEX idx_customerorder_orderdate ON customerorder (orderDate)")

    def run(name):
        sql, params = Q.PG[name]
        cur.execute(sql, params)
        return len(cur.fetchall())
else:
    db = pymongo.MongoClient("mongodb://localhost:27017/")[f"ecom_{a.stage}"]

    def drop():
        for coll, idx in (("products", "idx_brand_price"), ("orders", "idx_orderdate")):
            try:
                db[coll].drop_index(idx)
            except Exception:
                pass

    def create():
        db.products.create_index([("brand.brandName", 1), ("price", 1)], name="idx_brand_price")
        db.orders.create_index([("orderDate", 1)], name="idx_orderdate")

    def run(name):
        return len(Q.MONGO[name](db, 600000))

rows, summary = [], {}
for phase in ("baseline", "indexed"):
    drop()
    if phase == "indexed":
        create()
    for name in NAMES:
        times = []
        for i in range(1, a.runs + 1):
            t0 = time.perf_counter()
            n = run(name)
            ms = (time.perf_counter() - t0) * 1000
            times.append(ms)
            rows.append([datetime.now().isoformat(timespec="seconds"), a.db, a.stage, phase, name, i, round(ms, 2), n])
            print(f"{phase:8} {name} run {i:2}: {ms:9.2f} ms rows={n}")
        kept = times[a.warmup:]
        summary[(name, phase)] = (statistics.mean(kept), statistics.stdev(kept))

if not a.keep:
    drop()

out = Path("results/raw/indexed")
out.mkdir(parents=True, exist_ok=True)
f = out / f"{datetime.now():%Y%m%d-%H%M%S}_{a.db}_{a.stage}.csv"
with open(f, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["timestamp", "db", "stage", "phase", "query", "run", "ms", "rows"])
    w.writerows(rows)

print(f"\n{a.db} {a.stage}: baseline vs indexed (runs 1-{a.warmup} excluded)")
print(f"{'query':14}{'base mean':>11}{'base sd':>9}{'idx mean':>10}{'idx sd':>8}{'change %':>10}")
for name in NAMES:
    bm, bs = summary[(name, "baseline")]
    im, isd = summary[(name, "indexed")]
    print(f"{name:14}{bm:11.2f}{bs:9.2f}{im:10.2f}{isd:8.2f}{(bm - im) / bm * 100:10.2f}")
print("Saved:", f)
if a.keep:
    print("Indexes were kept: run explain_check.py now, then drop them (see the guide).")
