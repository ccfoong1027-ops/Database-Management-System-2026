"""
base/explain_t6.py - why is PostgreSQL select_test6 slower at Stage I (about 203 ms) than at Stage II (about 123 ms)?
Run from the repo root, venv active, with the pg-default container running:
    python base\\explain_t6.py
Read-only. Prints the plan (scan and join node types, row estimates against actual rows) and the execution time
for ecom_s1 and ecom_s2. Copy the evidence into docs/data.md (open observations).
"""
import os
import sys
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
import queries as Q  # noqa: E402

load_dotenv("docker/.env")
sql, params = Q.PG["select_test6"]
for stage in ("s1", "s2"):
    conn = psycopg2.connect(dbname=f"ecom_{stage}", user=os.environ["PG_USER"],
                            password=os.environ["PG_PASSWORD"], host="localhost", port=5432)
    cur = conn.cursor()
    for attempt in (1, 2):   # run twice: the second run shows the warm-cache plan
        cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params)
        lines = [r[0] for r in cur.fetchall()]
    print(f"\n===== {stage} select_test6 (second run) =====")
    for l in lines:
        if any(k in l for k in ("Scan", "Join", "Sort", "Hash", "Aggregate", "Planning Time", "Execution Time")):
            print(l[:170])
    conn.close()
