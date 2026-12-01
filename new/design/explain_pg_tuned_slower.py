"""Why was PG-tuned slower than PG-default in four E1 cells? (diagnosis after E1, not an
experiment; no design is changed by it, prereg-v2 stays as frozen).

E1 (``results/processed/stats_e1.csv``) found PG-tuned slower in s1 select_test3 (ratio 1.03),
s1 select_test5 (1.27), s1 select_test6 (1.41) and s3 select_test5 (1.29). The plans saved before
E1 (``results/plans/``) are single runs, so they do not separate planning from execution or
show run-to-run variation.

Method: for each of the four cells and each PostgreSQL configuration (warm cache, the same
connection settings as ``runner.py``): 5 warm-up runs, then 30 rounds of

- the plain query, timed client-side to the last row (as E1), and
- ``EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)``: server planning and execution time, and the plan
  shape (node types, workers launched).

For s3 select_test5 on PG-tuned two diagnostic variants, set only in this session:
``parallel`` (``parallel_setup_cost = 0``, ``parallel_tuple_cost = 0``: lets the planner pick a
parallel plan as PG-default did) and ``no_ios`` (``enable_indexonlyscan = off``: no partial
index on review).

Needs Docker; switches pg-default / pg-tuned itself (as ``docker/switch.ps1``). Writes
``results/raw/pg_diag/<time>.csv``; prints medians.

    python -m new.design.explain_pg_tuned_slower
"""
import csv
import json
import statistics
import time
from datetime import datetime, timezone

from new.experiments.e1 import Log, switch
from new.harness.queries import QUERIES
from new.harness.runner import REPO, close, connect, db_name

CELLS = [("s1", "q3"), ("s1", "q5"), ("s1", "q6"), ("s3", "q5")]
VARIANTS = {("pg_tuned", "s3", "q5"): {
    "parallel": ["SET parallel_setup_cost = 0", "SET parallel_tuple_cost = 0"],
    "no_ios": ["SET enable_indexonlyscan = off"]}}
WARMUP, ROUNDS = 5, 30


def shape(node, out=None):
    out = [] if out is None else out
    w = node.get("Workers Launched")
    out.append(node["Node Type"] + (f"[{node.get('Index Name')}]" if node.get("Index Name")
                                     else "") + (f"(w{w})" if w is not None else ""))
    for c in node.get("Plans", []):
        shape(c, out)
    return out


def measure(config, stage, q, variant, setup, writer):
    h = connect(config, db_name(config, stage))
    sql = QUERIES[config][q]
    for s in setup:
        h.execute(s)
    with h.cursor() as cur:
        for _ in range(WARMUP):
            cur.execute(sql)
            cur.fetchall()
        lat, plan_ms, exec_ms, shapes = [], [], [], set()
        for i in range(ROUNDS):
            t0 = time.perf_counter()
            cur.execute(sql)
            rows = len(cur.fetchall())
            lat.append((time.perf_counter() - t0) * 1000)
            cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql)
            p = cur.fetchone()[0][0]
            plan_ms.append(p["Planning Time"])
            exec_ms.append(p["Execution Time"])
            sh = " > ".join(shape(p["Plan"]))
            shapes.add(sh)
            writer.writerow([config, stage, q, variant, i, round(lat[-1], 4), p["Planning Time"],
                             p["Execution Time"], rows, sh])
    close(h)
    return (statistics.median(lat), statistics.median(plan_ms), statistics.median(exec_ms),
            len(shapes))


def main():
    out_dir = REPO / "results" / "raw" / "pg_diag"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    log = Log(out_dir / f"{stamp}_log.txt")
    with open(out_dir / f"{stamp}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["config", "stage", "query", "variant", "iter", "latency_ms", "planning_ms",
                    "execution_ms", "rows", "plan_shape"])
        for config, service in (("pg_default", "pg-default"), ("pg_tuned", "pg-tuned")):
            switch(service, log)
            for stage, q in CELLS:
                variants = {"as_run": []} | VARIANTS.get((config, stage, q), {})
                for v, setup in variants.items():
                    lat, pl, ex, n = measure(config, stage, q, v, setup, w)
                    log(f"{config:<10} {stage} {q} {v:<8} latency {lat:8.2f} ms  planning "
                        f"{pl:6.2f}  execution {ex:8.2f}  plan shapes {n}")
    log("done")


if __name__ == "__main__":
    main()
