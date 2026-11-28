"""Save execution plans for the six queries (N08; used by N04, N05 and the results discussion).

PostgreSQL: ``EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)``. MongoDB: ``explain("executionStats")``
(for aggregations, the aggregate command with ``explain``). Plans are collected separately from
timed runs, because EXPLAIN ANALYZE adds overhead. Output:
``results/plans/<config>/<stage>/<query>.json`` plus a one-line summary per query.

    python -m new.harness.plans --config pg_tuned --stage s3
"""
import argparse
import json
from pathlib import Path

from pymongo.command_cursor import CommandCursor

from new.harness.queries import QUERIES, QUERY_IDS
from new.harness.runner import REPO, close, connect, db_name, is_pg


def pg_plan(h, sql):
    with h.cursor() as cur:
        cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql.strip().rstrip(";"))
        plan = cur.fetchone()[0][0]
    nodes = []

    def walk(n):
        label = n["Node Type"] + (f" on {n['Relation Name']}" if "Relation Name" in n else "")
        if "Index Name" in n:
            label += f" using {n['Index Name']}"
        nodes.append(label)
        for c in n.get("Plans", []):
            walk(c)

    walk(plan["Plan"])
    summary = (f"{plan['Execution Time']:.2f} ms server; " + " > ".join(nodes[:6]) +
               (" ..." if len(nodes) > 6 else ""))
    return plan, summary


def mongo_plan(h, fn):
    cur = fn(h)
    if isinstance(cur, CommandCursor):   # aggregation: re-run the pipeline as an explain
        raise TypeError("aggregation")
    ex = cur.explain()
    stats = ex.get("executionStats", {})
    text = json.dumps(ex.get("queryPlanner", {}).get("winningPlan", {}))
    idx = sorted({p.split('"')[0] for p in text.split('"indexName": "')[1:]})
    summary = (f"{stats.get('executionTimeMillis')} ms server; docsExamined "
               f"{stats.get('totalDocsExamined')}, keysExamined {stats.get('totalKeysExamined')}"
               f", returned {stats.get('nReturned')}; indexes {idx or ['none (COLLSCAN)']}")
    return ex, summary


def mongo_agg_plan(h, fn):
    """Explain an aggregation by capturing its pipeline from a recording collection."""
    captured = {}

    class Rec:
        def __init__(self, name):
            self.name = name

        def aggregate(self, pipeline, **kw):
            captured["coll"], captured["pipeline"] = self.name, pipeline
            return iter(())

    class FakeDb:
        def __getattr__(self, name):
            return Rec(name)

    fn(FakeDb())
    ex = h.command("aggregate", captured["coll"], pipeline=captured["pipeline"],
                   explain=True, allowDiskUse=True)
    text = json.dumps(ex, default=str)
    idx = sorted({p.split('"')[0] for p in text.split('"indexName": "')[1:]})
    stages = [list(s.keys())[0] for s in ex.get("stages", [])] or ["(single stage)"]
    return ex, f"aggregation stages {stages}; indexes {idx or ['none (COLLSCAN)']}"


def main():
    ap = argparse.ArgumentParser(description="Save execution plans")
    ap.add_argument("--config", required=True, choices=list(QUERIES))
    ap.add_argument("--stage", required=True)
    ap.add_argument("--db", help="override the database name")
    a = ap.parse_args()
    dbname = a.db or db_name(a.config, a.stage)
    out = REPO / "results" / "plans" / a.config / a.stage
    out.mkdir(parents=True, exist_ok=True)
    h = connect(a.config, dbname)
    for q in QUERY_IDS:
        spec = QUERIES[a.config][q]
        if is_pg(a.config):
            plan, summary = pg_plan(h, spec)
        else:
            try:
                plan, summary = mongo_plan(h, spec)
            except TypeError:
                plan, summary = mongo_agg_plan(h, spec)
        (out / f"{q}.json").write_text(json.dumps(plan, indent=2, default=str),
                                       encoding="utf-8")
        print(f"{q}: {summary}")
    close(h)
    print(f"saved to {out.relative_to(REPO)}")


if __name__ == "__main__":
    main()
