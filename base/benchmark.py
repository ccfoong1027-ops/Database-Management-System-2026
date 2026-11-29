"""
base/benchmark.py - baseline runner, article method (tracker B15-B21).
  15 runs per query, first 2 excluded, mean + sample standard deviation, rows returned.
  Result sets are read fully (Mongo cursors are lazy). No indexes, default configuration.

Run from the repo root, venv active, with ONLY the tested database container running:
  .\\docker\\switch.ps1 pg-default      then  python base\\benchmark.py --db pg --stage s1
  .\\docker\\switch.ps1 mongo           then  python base\\benchmark.py --db mongo --stage s1
Options: --runs 15  --timeout-s 600  --queries select_test1,select_test2

Assumptions (document in docs): queries run sequentially, 15 consecutive runs each; time covers
execute + fetching all rows; a run that errors or times out is recorded and stops that query.
"""
import argparse
import csv
import json
import os
import platform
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


def pg_connect(stage):
    return psycopg2.connect(dbname=f"ecom_{stage}", user=os.environ["PG_USER"],
                            password=os.environ["PG_PASSWORD"], host="localhost", port=5432)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", choices=["pg", "mongo"], required=True)
    ap.add_argument("--stage", choices=["s1", "s2", "s3"], required=True)
    ap.add_argument("--runs", type=int, default=15)
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--timeout-s", type=int, default=600)
    ap.add_argument("--queries", default=",".join(Q.NAMES))
    a = ap.parse_args()
    names = a.queries.split(",")
    ms_limit = a.timeout_s * 1000
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = Path("results/raw/baseline")
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = out_dir / f"{ts}_{a.db}_{a.stage}"

    meta = {"timestamp": ts, "db": a.db, "stage": a.stage, "runs": a.runs, "warmup_excluded": a.warmup,
            "timeout_s": a.timeout_s, "python": platform.python_version(), "t6_mode": Q.T6_MODE,
            "literals": {"city": Q.CITY, "country": Q.COUNTRY, "payment": Q.PAYMENT, "cats": Q.CATS}}

    if a.db == "pg":
        conn = pg_connect(a.stage)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(f"SET statement_timeout = {ms_limit}")
        cur.execute("SELECT version()")
        meta["server"] = cur.fetchone()[0]
        for s in ("shared_buffers", "effective_cache_size", "work_mem"):
            cur.execute(f"SHOW {s}")
            meta[s] = cur.fetchone()[0]
        cur.execute("SELECT indexname FROM pg_indexes WHERE schemaname='public' ORDER BY 1")
        meta["indexes"] = [r[0] for r in cur.fetchall()]

        def run(name):
            sql, params = Q.PG[name]
            cur.execute(sql, params)
            return len(cur.fetchall())
    else:
        client = pymongo.MongoClient("mongodb://localhost:27017/")
        db = client[f"ecom_{a.stage}"]
        meta["server"] = "MongoDB " + client.server_info()["version"]
        meta["pymongo"] = pymongo.version
        meta["indexes"] = {c: sorted(db[c].index_information()) for c in db.list_collection_names()}

        def run(name):
            return len(Q.MONGO[name](db, ms_limit))

    rows_out, summary = [], []
    for name in names:
        times, nrows = [], None
        for i in range(1, a.runs + 1):
            t0 = time.perf_counter()
            try:
                nrows = run(name)
                ms = (time.perf_counter() - t0) * 1000
                status = "ok"
                times.append(ms)
            except Exception as e:  # timeout or error: record it and stop this query
                ms = (time.perf_counter() - t0) * 1000
                status = "error: " + str(e).strip().splitlines()[0][:120]
                rows_out.append([datetime.now().isoformat(timespec="seconds"), a.db, a.stage, name, i,
                                 round(ms, 2), "", status])
                print(f"{name} run {i}: {status}")
                if a.db == "pg":
                    conn.rollback()
                break
            rows_out.append([datetime.now().isoformat(timespec="seconds"), a.db, a.stage, name, i,
                             round(ms, 2), nrows, status])
            print(f"{name} run {i:2}: {ms:10.2f} ms  rows={nrows}")
        kept = times[a.warmup:]
        summary.append((name, nrows, statistics.mean(kept) if kept else None,
                        statistics.stdev(kept) if len(kept) > 1 else None, len(kept)))

    with open(str(stem) + ".csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "db", "stage", "query", "run", "ms", "rows", "status"])
        w.writerows(rows_out)
    meta["summary"] = [{"query": n, "rows": r, "mean_ms": m, "sd_ms": s, "n_used": k} for n, r, m, s, k in summary]
    Path(str(stem) + ".meta.json").write_text(json.dumps(meta, indent=2, default=str))

    print(f"\n{a.db} {a.stage}  (runs 1-{a.warmup} excluded)")
    print(f"{'query':14}{'rows':>9}{'mean ms':>12}{'sd ms':>10}{'n':>4}")
    for n, r, m, s, k in summary:
        print(f"{n:14}{str(r):>9}{(f'{m:.2f}' if m is not None else 'n/a'):>12}"
              f"{(f'{s:.2f}' if s is not None else 'n/a'):>10}{k:>4}")
    print("\nSaved:", str(stem) + ".csv", "and .meta.json")


if __name__ == "__main__":
    main()
