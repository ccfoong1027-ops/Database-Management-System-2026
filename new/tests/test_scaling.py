"""E2 scaling analysis (no database)."""
import math

import numpy as np
import pandas as pd

from new.analysis import scaling as sc


def test_exponent_and_label():
    assert sc.exponent(sc.SIZE_RATIO) == 1.0
    assert math.isclose(sc.exponent(math.sqrt(sc.SIZE_RATIO)), 0.5)
    assert sc.label(0.2, 0.4) == "sublinear" and sc.label(1.1, 1.3) == "superlinear"
    assert sc.label(0.9, 1.1) == "about linear"


def _runs(config, query, medians):
    rows = []
    for stage, m in medians.items():
        for i in range(30):
            rows.append({"config": config, "query": query, "stage": stage, "phase": "measured",
                         "ok": 1, "latency_ms": m * (1 + 0.01 * (i % 5)), "error": ""})
    return rows


def test_linear_growth_and_timeout_lower_bound():
    r = sc.SIZE_RATIO
    df = pd.DataFrame(_runs("pg_tuned", "q4", {"s1": 10, "s2": 50, "s3": 10 * r}) +
                      _runs("mongo_base", "q5", {"s1": 100}))
    df = pd.concat([df, pd.DataFrame([{"config": "mongo_base", "query": "q5", "stage": "s3",
                                       "phase": "cold", "ok": 0, "latency_ms": 600000,
                                       "error": "TIMEOUT"}])])
    out = sc.scaling(df, n_boot=300).set_index(["config", "query"])
    assert math.isclose(out.loc[("pg_tuned", "q4"), "k"], 1.0, rel_tol=1e-6)
    assert out.loc[("pg_tuned", "q4"), "scaling"] == "about linear"
    mb = out.loc[("mongo_base", "q5")]
    assert np.isnan(mb["k"]) and math.isclose(mb["k_lower_bound"], sc.exponent(600000 / mb["median_s1"]))
    assert "600 s" in mb["note"]
