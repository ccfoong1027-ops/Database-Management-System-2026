"""Tests of the harness itself (N09). No database needed.

    python -m pytest new/tests -q
"""
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from new.analysis.summarise import pctl, session_medians, summarise
from new.harness.queries import LITERALS, QUERIES, QUERY_IDS, VARIANTS
from new.harness.load import LOAD_COLS
from new.harness.runner import COLS,CONTAINER, DB_SUFFIX, db_name

REPO = Path(__file__).resolve().parents[2]
CONFIGS = ["pg_default", "pg_tuned", "mongo_base", "mongo_opt"]


def test_every_configuration_has_all_six_queries():
    assert sorted(QUERIES) == sorted(CONFIGS + list(VARIANTS))
    for config in CONFIGS:
        assert sorted(QUERIES[config]) == QUERY_IDS, config


def test_literals_are_table3_except_the_d1_replacements():
    from new.harness.queries import TABLE3_LITERALS
    changed = {k for k in TABLE3_LITERALS if TABLE3_LITERALS[k] != LITERALS[k]}
    assert changed == {"city", "categories", "country"}            # prereg-v2 D1
    assert LITERALS["city"] == "New Angel" and LITERALS["country"] == "Cameroon"
    assert LITERALS["categories"] == ["Cultural", "Population", "Role"]


def test_sql_uses_the_experiment_literals():
    for config in ("pg_default", "pg_tuned"):
        sql = QUERIES[config]
        assert f"'{LITERALS['city']}'" in sql["q1"]
        assert "'A%'" in sql["q2"] and "between 100 and 300" in sql["q2"]
        assert all(f"'{c}'" in sql["q3"] for c in LITERALS["categories"])
        assert "> 300" in sql["q4"]
        assert "r.rating < 3" in sql["q5"]
        assert f"'{LITERALS['country']}'" in sql["q6"] and "'PayPal'" in sql["q6"]


def test_select_test6_sql_is_the_corrected_join():
    # the printed join on a.cityID cannot run; the address -> street -> city path must be used
    for config in ("pg_default", "pg_tuned"):
        q6 = QUERIES[config]["q6"]
        assert "a.cityID" not in q6
        assert "ON a.streetID = s.streetID" in q6 and "ON ci.cityID = s.cityID" in q6


def test_pg_tuned_differs_from_pg_default_only_in_q4():
    for q in QUERY_IDS:
        same = QUERIES["pg_default"][q] == QUERIES["pg_tuned"][q]
        assert same == (q != "q4"), q
    assert "grossTotal" in QUERIES["pg_tuned"]["q4"]
    assert "SUM(oi.unitPrice * oi.quantity)" in QUERIES["pg_default"]["q4"]


def test_database_and_container_names():
    assert db_name("pg_default", "s3") == "ecom_s3"
    assert db_name("pg_tuned", "s3") == "ecom_s3_tuned"
    assert db_name("mongo_base", "s3") == "ecom_s3"
    assert db_name("mongo_opt", "s3") == "ecom_s3_opt"
    assert set(DB_SUFFIX) == set(CONTAINER) == set(CONFIGS) | set(VARIANTS)


def test_percentile_is_numpy_linear():
    x = np.arange(1, 101, dtype=float)
    assert pctl(x, 50) == pytest.approx(50.5)
    assert pctl(x, 95) == pytest.approx(95.05)
    assert pctl(x, 99) == pytest.approx(99.01)


def _rows(phase, ok, lat, session=1, rows=10):
    return {"run_id": "t", "exp": "t", "config": "pg_default", "stage": "t0", "query": "q1",
            "phase": phase, "iter": 1, "session": session, "clients": 1, "op_type": "read",
            "start_ts": "", "latency_ms": lat, "rows": rows, "ok": ok, "error": ""}


def test_summary_uses_only_measured_ok_runs_and_counts_failures():
    df = pd.DataFrame([_rows("cold", 1, 999.0), _rows("warmup", 1, 500.0),
                       _rows("measured", 1, 10.0), _rows("measured", 1, 20.0),
                       _rows("measured", 1, 30.0), _rows("measured", 0, 1.0)])
    s = summarise(df).iloc[0]
    assert s["n"] == 3 and s["failed"] == 1
    assert s["mean_ms"] == pytest.approx(20.0)
    assert s["sd_ms"] == pytest.approx(10.0)          # sample SD (ddof = 1)
    assert s["p50_ms"] == pytest.approx(20.0)
    assert s["max_ms"] == pytest.approx(30.0)


def test_session_medians_are_per_session():
    df = pd.DataFrame([_rows("measured", 1, 10.0, 1), _rows("measured", 1, 30.0, 1),
                       _rows("measured", 1, 100.0, 2)])
    m = session_medians(df).set_index("session")["median_ms"]
    assert m[1] == pytest.approx(20.0) and m[2] == pytest.approx(100.0)


def _latest(pattern):
    files = sorted((REPO / "results" / "raw").glob(pattern))
    if not files:
        pytest.skip(f"no run output yet matching {pattern}")
    return files


# Raw folders written by Shireen's base-reproduction benchmark (base/benchmark.py, tech-base),
# merged 30 Nov: their own CSV and metadata schema.
OTHER_HARNESS = ("baseline", "data_generation")


def test_runner_csv_schema():
    for path in _latest("*/*.csv"):
        if path.name.endswith(".resources.csv") or path.parent.name in ("index_order", "pg_diag")                 or path.name == "connections.csv" or path.parent.name in OTHER_HARNESS:
            continue          # monitor output / N05 design tuning / E8 connection times: own schemas
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames == LOAD_COLS:      # written by load.py (E3/E4)
                phases = {"rampup", "measured", "tail"}
            else:                                   # written by runner.py
                assert reader.fieldnames == COLS, path.name
                phases = {"cold", "warmup", "measured"}
            for r in reader:
                assert r["phase"] in phases, path.name
                assert r["ok"] in {"0", "1"}
                assert float(r["latency_ms"]) > 0
                if r["ok"] == "0":
                    assert r["error"], "a failed run must keep its error text"


def test_run_metadata_has_provenance_and_no_secrets():
    for path in _latest("*/*.meta.json"):
        text = path.read_text(encoding="utf-8")
        assert "password" not in text.lower(), path.name
        meta = json.loads(text)
        if path.parent.name in OTHER_HARNESS:      # own schema; secrets check above still applies
            continue
        for key in ("git_commit", "seed", "literals", "container", "server_version"):
            assert key in meta, (path.name, key)
        assert meta["seed"] == 20261127


def test_timeout_is_600_s_and_recognised():
    """prereg-v2 D3: 600 s limit; both drivers' time-limit errors are classed as TIMEOUT."""
    import psycopg.errors
    import pymongo.errors
    from new.harness.runner import TIMEOUT_S, is_timeout
    assert TIMEOUT_S == 600
    assert is_timeout(psycopg.errors.QueryCanceled("canceling statement due to statement timeout"))
    assert is_timeout(pymongo.errors.ExecutionTimeout("operation exceeded time limit"))
    assert not is_timeout(ValueError("syntax error"))


def test_e6_variants_change_only_their_queries():
    for v, d in VARIANTS.items():
        base = QUERIES[d["base"]]
        assert sorted(QUERIES[v]) == QUERY_IDS and d["queries"]
        changed = [q for q in QUERY_IDS if QUERIES[v][q] is not base[q]]
        if v.endswith(("_noidx", "_noset")):
            assert changed == [] and d["queries"] == QUERY_IDS, v    # same queries, other setup
        else:
            assert changed == d["queries"], v
    assert db_name("pg_tuned_noidx", "s2") == "ecom_s2_tuned_noidx"
    assert CONTAINER["pg_tuned_noset"] == "pg-default"
    assert db_name("mongo_opt_nocover", "s1") == "ecom_s1_opt"
