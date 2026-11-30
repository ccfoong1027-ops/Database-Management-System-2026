"""Tests of the statistics module (N18/N19) on synthetic data. No database needed.

    python -m pytest new/tests/test_stats.py -q
"""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import mannwhitneyu
from statsmodels.stats.multitest import multipletests

from new.analysis import stats as st
from new.harness.runner import COLS


# --- frozen constants (prereg section 8) ---------------------------------------------------

def test_constants_match_prereg():
    assert st.SEED == 20261127
    assert st.N_BOOT == 10_000
    assert st.CI_LEVEL == 0.95
    assert st.ALPHA == 0.05
    assert st.THRESHOLDS == (0.147, 0.33, 0.474)


# --- Cliff's delta ---------------------------------------------------------------------------

def brute_delta(a, b):
    a, b = np.asarray(a)[:, None], np.asarray(b)[None, :]
    return ((a > b).sum() - (a < b).sum()) / (a.size * b.size)


@pytest.mark.parametrize("k", range(5))
def test_cliffs_delta_equals_brute_force_with_ties(k):
    rng = np.random.default_rng(k)
    a = rng.integers(0, 10, size=37).astype(float)      # many ties
    b = rng.integers(2, 12, size=29).astype(float)
    assert st.cliffs_delta(a, b) == pytest.approx(brute_delta(a, b))


def test_cliffs_delta_extremes_and_sign():
    assert st.cliffs_delta([5, 6, 7], [1, 2, 3]) == 1.0       # a always slower
    assert st.cliffs_delta([1, 2, 3], [5, 6, 7]) == -1.0
    assert st.cliffs_delta([1, 2, 3], [1, 2, 3]) == 0.0
    rng = np.random.default_rng(1)
    a, b = rng.normal(size=20), rng.normal(size=25)
    assert st.cliffs_delta(a, b) == pytest.approx(-st.cliffs_delta(b, a))


def test_cliffs_delta_agrees_with_mann_whitney_u():
    rng = np.random.default_rng(2)
    a, b = rng.lognormal(0, 0.3, 40), rng.lognormal(0.1, 0.3, 50)
    u, _ = st.mann_whitney(a, b)
    assert st.cliffs_delta(a, b) == pytest.approx(2 * u / (len(a) * len(b)) - 1)


@pytest.mark.parametrize("d,label", [
    (0.0, "negligible"), (0.1469, "negligible"), (0.147, "small"), (-0.2, "small"),
    (0.3299, "small"), (0.33, "medium"), (-0.4739, "medium"), (0.474, "large"),
    (-1.0, "large"), (float("nan"), ""),
])
def test_magnitude_thresholds(d, label):
    assert st.magnitude(d) == label


# --- Mann-Whitney U ----------------------------------------------------------------------------

def test_mann_whitney_matches_scipy_two_sided():
    rng = np.random.default_rng(3)
    a, b = rng.normal(10, 1, 90), rng.normal(10.4, 1, 90)
    u, p = st.mann_whitney(a, b)
    ref = mannwhitneyu(a, b, alternative="two-sided")
    assert u == ref.statistic and p == ref.pvalue


def test_mann_whitney_detects_shift_and_not_noise():
    rng = np.random.default_rng(4)
    base = rng.lognormal(1, 0.2, 90)
    assert st.mann_whitney(base, base * 1.5)[1] < 1e-10
    assert st.mann_whitney(base, rng.permutation(base))[1] == pytest.approx(1.0)


def test_mann_whitney_empty_is_nan():
    assert np.isnan(st.mann_whitney([], [1, 2])[1])


def test_type_i_error_is_near_alpha():
    rng = np.random.default_rng(5)
    ps = [st.mann_whitney(rng.lognormal(0, .3, 30), rng.lognormal(0, .3, 30))[1]
          for _ in range(2000)]
    assert 0.035 < np.mean(np.array(ps) < 0.05) < 0.065


# --- Holm ----------------------------------------------------------------------------------------

def test_holm_hand_example():
    adj, rej = st.holm([0.01, 0.04, 0.03, 0.005])
    # sorted 0.005, 0.01, 0.03, 0.04 -> 4*0.005=0.02, 3*0.01=0.03, 2*0.03=0.06, max(0.06, 0.04)
    assert adj == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert rej.tolist() == [True, False, False, True]


@pytest.mark.parametrize("k", range(5))
def test_holm_matches_statsmodels(k):
    p = np.random.default_rng(k).uniform(0, 0.2, size=18)
    rej_ref, adj_ref, _, _ = multipletests(p, alpha=0.05, method="holm")
    adj, rej = st.holm(p)
    assert adj == pytest.approx(adj_ref)
    assert rej.tolist() == rej_ref.tolist()


def test_holm_caps_at_one_and_skips_nan():
    adj, rej = st.holm([0.6, float("nan"), 0.7, 0.01])
    assert np.isnan(adj[1]) and not rej[1]
    assert adj[3] == pytest.approx(0.03)              # m = 3, NaN not counted
    assert adj[0] == 1.0 and adj[2] == 1.0


# --- bootstrap ------------------------------------------------------------------------------------

def test_bootstrap_is_reproducible_with_seed():
    x = np.random.default_rng(6).lognormal(1, 0.4, 90)
    assert st.bootstrap_median_ci(x) == st.bootstrap_median_ci(x)
    assert st.bootstrap_median_ci(x) != st.bootstrap_median_ci(x, seed=1)


def test_bootstrap_median_ci_brackets_the_median():
    x = np.random.default_rng(7).lognormal(1, 0.4, 90)
    med, lo, hi = st.bootstrap_median_ci(x)
    assert med == np.median(x) and lo < med < hi


def test_bootstrap_median_ci_coverage():
    # Lognormal(0, 0.5) has median exactly 1. Coverage of a nominal 95% CI should be near 95%.
    rng = np.random.default_rng(8)
    hits = 0
    for i in range(300):
        _, lo, hi = st.bootstrap_median_ci(rng.lognormal(0, 0.5, 90), n_boot=1000, seed=i)
        hits += lo <= 1.0 <= hi
    assert 0.90 <= hits / 300 <= 0.99


def test_ratio_ci_recovers_known_ratio():
    rng = np.random.default_rng(9)
    b = rng.lognormal(2, 0.2, 90)
    a = rng.lognormal(2 + np.log(0.5), 0.2, 90)         # true ratio of medians 0.5
    r, lo, hi = st.bootstrap_ratio_ci(a, b)
    assert r == pytest.approx(np.median(a) / np.median(b))
    assert lo < r < hi and 0.4 < lo and hi < 0.6       # one sample: coverage is tested above


def test_ratio_ci_includes_one_for_same_distribution():
    rng = np.random.default_rng(10)
    _, lo, hi = st.bootstrap_ratio_ci(rng.lognormal(1, .3, 90), rng.lognormal(1, .3, 90))
    assert lo < 1.0 < hi


# --- whole comparison on runner-format data ----------------------------------------------------

def synthetic_runs(medians, stages=("s1",), queries=("q1", "q2"), sessions=3, n=30, seed=0):
    """Raw rows in the runner.py format. medians: {config: median_ms}. Adds warm-up rows that
    are 100x slower and failed rows that are 1000x slower, which must both be ignored."""
    rng = np.random.default_rng(seed)
    rows = []
    for cfg, med in medians.items():
        for stage in stages:
            for q in queries:
                for s in range(1, sessions + 1):
                    for phase, k, mult, ok in (("warmup", 5, 100, 1), ("measured", n, 1, 1),
                                               ("measured", 2, 1000, 0)):
                        for i in range(k):
                            rows.append({
                                "run_id": "x", "exp": "e1", "config": cfg, "stage": stage,
                                "query": q, "phase": phase, "iter": i, "session": s,
                                "clients": 1, "op_type": "read", "start_ts": 0,
                                "latency_ms": med * mult * rng.lognormal(0, 0.1),
                                "rows": 10, "ok": ok, "error": "" if ok else "boom"})
    return pd.DataFrame(rows, columns=COLS)


def test_compare_families_direction_and_filters():
    df = synthetic_runs({"pg_default": 20, "pg_tuned": 10, "mongo_base": 40, "mongo_opt": 10})
    out = st.compare(df, n_boot=2000)
    assert list(out.columns) == st.OUT_COLS
    pairs = set(zip(out["family"], out["a"], out["b"]))
    assert pairs == {(1, "mongo_opt", "mongo_base"), (2, "mongo_opt", "pg_tuned"),
                     (3, "pg_tuned", "pg_default")}
    assert (out["n_a"] == 90).all() and (out["n_b"] == 90).all()   # 3 sessions x 30, no warm-up/failed
    f1 = out[out["family"] == 1]
    assert f1["ratio"].between(0.2, 0.3).all()                    # 10 / 40
    assert (f1["cliffs_delta"] == -1).all() and (f1["magnitude"] == "large").all()
    assert f1["significant"].all()
    f2 = out[out["family"] == 2]
    assert (f2["gap_closed"] == "yes").all()                      # same median -> CI covers 1
    assert (out.loc[out["family"] != 2, "gap_closed"] == "").all()
    assert out["sessions_a"].str.count(";").eq(2).all()            # 3 session medians each
    assert out["session_ratio"].notna().all()


def test_gap_remains_when_mongo_opt_is_slower():
    df = synthetic_runs({"pg_tuned": 10, "mongo_opt": 13}, queries=("q4",))
    row = st.compare(df, n_boot=2000).iloc[0]
    assert row["family"] == 2 and row["ratio_lo"] > 1.0 and row["gap_closed"] == "no"


def test_holm_is_applied_within_each_family_only():
    df = synthetic_runs({"pg_default": 10, "pg_tuned": 10.2, "mongo_base": 10.5,
                         "mongo_opt": 10}, stages=("s1", "s2"), queries=("q1", "q2", "q3"))
    out = st.compare(df, n_boot=500)
    for fam, g in out.groupby("family"):
        adj, _ = st.holm(g["p"].to_numpy())
        assert g["p_holm"].to_numpy() == pytest.approx(adj)
    assert (out["p_holm"] >= out["p"]).all()


def test_ablation_variants_form_family_4():
    df = synthetic_runs({"mongo_opt": 10, "mongo_opt_noidx": 30, "mongo_opt_noembed": 12},
                        queries=("q5",))
    out = st.compare(df, n_boot=500)
    f4 = out[out["family"] == 4]
    assert set(f4["a"]) == {"mongo_opt_noidx", "mongo_opt_noembed"}
    assert (f4["b"] == "mongo_opt").all() and len(f4) == 2


def test_compare_is_order_independent():
    df = synthetic_runs({"pg_tuned": 10, "mongo_opt": 11})
    a = st.compare(df, n_boot=500)
    b = st.compare(df.sample(frac=1, random_state=3), n_boot=500)
    pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True))


def test_timed_out_cell_is_reported_not_tested():
    """prereg-v2 D3: a cell with no successful run is listed as not completed, without a test,
    and does not count in the Holm family."""
    df = synthetic_runs({"mongo_base": 40, "mongo_opt": 10}, queries=("q5", "q6"))
    df.loc[(df["config"] == "mongo_base") & (df["query"] == "q6"), ["ok", "error"]] = \
        [0, "TIMEOUT (> 600 s): ExecutionTimeout"]
    out = st.compare(df, n_boot=500).set_index("query")
    assert out.loc["q6", "note"] == "mongo_base: not completed within 600 s"
    assert np.isnan(out.loc["q6", "p"]) and np.isnan(out.loc["q6", "p_holm"])
    assert not out.loc["q6", "significant"]
    assert out.loc["q5", "note"] == "" and out.loc["q5", "p_holm"] == pytest.approx(
        out.loc["q5", "p"])                                 # Holm over 1 test only


def test_pg_variants_form_family_5_and_only_their_timed_queries():
    """prereg-v3 D4: PG-tuned variants vs PG-tuned; a variant only on the queries it timed."""
    full = synthetic_runs({"pg_tuned": 10, "mongo_opt": 11}, queries=("q4", "q5"))
    var = synthetic_runs({"pg_tuned_nostored": 40, "mongo_opt_nosummary": 30}, queries=("q4",))
    var.loc[var["config"] == "mongo_opt_nosummary", "query"] = "q5"
    out = st.compare(pd.concat([full, var], ignore_index=True), n_boot=500)
    f5, f4 = out[out["family"] == 5], out[out["family"] == 4]
    assert list(zip(f5["a"], f5["b"], f5["query"])) == [("pg_tuned_nostored", "pg_tuned", "q4")]
    assert list(zip(f4["a"], f4["query"])) == [("mongo_opt_nosummary", "q5")]
    assert f5["note"].eq("").all() and f4["note"].eq("").all()
