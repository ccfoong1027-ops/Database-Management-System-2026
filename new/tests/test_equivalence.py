"""Result equivalence between configurations (N07, N09).

Reads ``results/processed/equivalence_<stage>.csv`` (written by ``new.harness.equivalence``,
once per configuration) and compares every configuration with PG-default, the reference.
Stage: environment variable ``EQ_STAGE`` (default ``t0``, the test data).

    $env:EQ_STAGE = "s1"; python -m pytest new/tests/test_equivalence.py -q

Known, documented differences (``new/design/mongo_opt.md`` sections 1-2) are marked xfail with
the reason, so they stay visible in every test report instead of being hidden.
"""
import csv
import os
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
STAGE = os.environ.get("EQ_STAGE", "t0")
PATH = REPO / "results" / "processed" / f"equivalence_{STAGE}.csv"
CONFIGS = ["pg_default", "pg_tuned", "mongo_base", "mongo_opt"]
QUERIES = ["q1", "q2", "q3", "q4", "q5", "q6"]

KNOWN_DIFFERENCES = {
    ("mongo_base", "q3"): "the authors' generator draws product categories separately for "
                          "MongoDB and PostgreSQL, so select_test3 cannot match",
}


def load():
    if not PATH.exists():
        pytest.skip(f"{PATH.name} not found: run new.harness.equivalence for each configuration")
    with open(PATH, newline="", encoding="utf-8") as f:
        return {(r["config"], r["query"]): r for r in csv.DictReader(f)}


@pytest.mark.parametrize("config", CONFIGS)
def test_all_configurations_were_checked(config):
    data = load()
    missing = [q for q in QUERIES if (config, q) not in data]
    assert not missing, f"run: python -m new.harness.equivalence --config {config} --stage {STAGE}"


@pytest.mark.parametrize("config", CONFIGS)
@pytest.mark.parametrize("query", QUERIES)
def test_query_ran_without_error(config, query):
    r = load().get((config, query))
    if r is None:
        pytest.skip("not checked yet")
    assert not r["error"], r["error"]


@pytest.mark.parametrize("config", ["pg_tuned", "mongo_base", "mongo_opt"])
@pytest.mark.parametrize("query", QUERIES)
def test_same_result_as_pg_default(config, query):
    data = load()
    ref, r = data.get(("pg_default", query)), data.get((config, query))
    if ref is None or r is None:
        pytest.skip("not checked yet")
    if (config, query) in KNOWN_DIFFERENCES:
        if r["rows"] != ref["rows"]:
            pytest.xfail(KNOWN_DIFFERENCES[(config, query)] +
                         f" (rows {r['rows']} vs PG-default {ref['rows']})")
    assert r["rows"] == ref["rows"], "row count differs from PG-default"
    if r["key_hash"] and ref["key_hash"]:
        assert r["key_hash"] == ref["key_hash"], "same count but different rows"
    if r["value_sum"] and ref["value_sum"]:
        assert float(r["value_sum"]) == pytest.approx(float(ref["value_sum"]), abs=0.01)


@pytest.mark.parametrize("config", CONFIGS)
def test_select_test6_newest_first(config):
    r = load().get((config, "q6"))
    if r is None or r["order_ok"] == "":
        pytest.skip("not checked yet")
    assert r["order_ok"] == "1"


def test_results_are_not_all_empty():
    """At least half of the queries must return rows, or the literals do not fit the data."""
    data = load()
    nonempty = [q for q in QUERIES if data.get(("pg_default", q), {}).get("rows") not in ("", "0")]
    if STAGE.startswith("t"):
        pytest.skip("test data: the experiment city, categories and country do not exist in it")
    assert len(nonempty) == len(QUERIES), f"queries with no rows: " \
        f"{sorted(set(QUERIES) - set(nonempty))}; agree replacement values (docs/prereg.md 2.2)"
