"""Tests of the E1 driver helpers (no database needed).

    python -m pytest new/tests/test_e1.py -q
"""
import pandas as pd

from new.experiments import e1
from new.harness.runner import COLS


def test_schedule_is_seeded_and_complete():
    plan = e1.schedule([1, 2, 3], ["s1", "s2", "s3"])
    assert len(plan) == 36 and len(set(plan)) == 36
    assert plan == e1.schedule([1, 2, 3], ["s1", "s2", "s3"])
    assert plan[0] == (1, "pg_tuned", "s1")            # the order E1 actually ran


def test_high_cv_selects_only_session_queries_above_15_percent(tmp_path):
    rows = []

    def add(session, config, query, latencies, phase="measured", ok=1):
        for i, x in enumerate(latencies):
            rows.append({"run_id": "x", "exp": "e1", "config": config, "stage": "s1",
                         "query": query, "phase": phase, "iter": i, "session": session,
                         "clients": 1, "op_type": "read", "start_ts": 0, "latency_ms": x,
                         "rows": 1, "ok": ok, "error": ""})
    add(1, "pg_tuned", "q1", [10, 10.1, 9.9, 10])             # CV ~1%: not repeated
    add(1, "pg_tuned", "q2", [5, 10, 15, 20])                 # CV ~52%: repeated
    add(1, "pg_tuned", "q1", [1000, 1], phase="warmup")       # warm-up ignored
    add(2, "pg_tuned", "q1", [10, 10, 10, 10])
    add(2, "pg_tuned", "q1", [1, 1000], ok=0)                 # failed runs ignored
    add(2, "mongo_base", "q5", [600000], ok=0)                # timeout only: no CV, no repeat
    pd.DataFrame(rows, columns=COLS).to_csv(tmp_path / "a.csv", index=False)
    (tmp_path / "a.resources.csv").write_text("ts,cpu\n1,2\n")  # monitor files ignored
    assert e1.high_cv(tmp_path) == {(1, "pg_tuned", "s1"): ["q2"]}


def test_repeat_substitution_replaces_only_repeated_session_queries():
    from new.analysis import repeats, stats
    from new.tests.test_stats import synthetic_runs
    orig = synthetic_runs({"pg_tuned": 10, "mongo_opt": 20})
    rep = synthetic_runs({"pg_tuned": 10}, queries=("q1",), sessions=1, seed=9)
    rep["latency_ms"] *= 1.1
    sub = repeats.substitute(orig, rep)
    assert len(sub) == len(orig)                         # same run counts, rows swapped
    k = (sub["config"] == "pg_tuned") & (sub["query"] == "q1") & (sub["session"] == 1)
    assert sub.loc[k, "latency_ms"].tolist() == rep["latency_ms"].tolist()
    untouched = (sub["config"] == "mongo_opt") | (sub["query"] == "q2") | (sub["session"] > 1)
    assert len(sub[untouched]) == len(orig) - len(rep)
    chk = repeats.check(stats.compare(orig, n_boot=200), stats.compare(sub, n_boot=200))
    assert chk["same_conclusion"].all()                  # 10% shift in one session: no change
