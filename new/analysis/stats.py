"""Statistical comparisons of configurations (N18, N19), as frozen in ``docs/prereg.md`` section 8.

For each pair of configurations and each (stage, query), on measured, successful warm runs:

- Mann-Whitney U, two-sided, alpha = 0.05 (``scipy.stats.mannwhitneyu``, ``method="auto"``:
  exact for small samples without ties, otherwise the normal approximation with continuity
  correction).
- Cliff's delta = P(a > b) - P(a < b); magnitude by |delta|: < 0.147 negligible, < 0.33 small,
  < 0.474 medium, otherwise large. A positive delta means configuration ``a`` is slower.
- Bootstrap 95% CI (10,000 resamples, seed 20261127, percentile method) for each median and for
  the ratio of medians median(a) / median(b). The two samples are resampled independently.
  Every CI starts a fresh generator with the seed and the samples are sorted first, so a result
  depends neither on the order of comparisons nor on the order of rows in the raw files.
- Holm correction within each family, over all (stage, query) tests of that family:
    1. mongo_opt vs mongo_base
    2. mongo_opt vs pg_tuned  (adds ``gap_closed`` for H2: ratio CI includes 1.0 or lies below it)
    3. pg_tuned vs pg_default
    4. each ablation variant (config named ``mongo_opt_<variant>``) vs mongo_opt
    5. each PG-tuned variant (``pg_tuned_<variant>``) vs pg_tuned (prereg-v3 D4 splits family 4
       into 4a = family 4 here and 4b = family 5 here)
  An ablation variant is compared only on the (stage, query) cells it timed (D4).
- Session-level medians are reported next to the run-level test (median of the session medians
  of each configuration, and their ratio), because consecutive runs are not fully independent.

Throughput (E3, E4) is not tested here: prereg reports mean and range of the 5 repetitions only.

    python -m new.analysis.stats e1        # writes results/processed/stats_e1.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

REPO = Path(__file__).resolve().parents[2]

ALPHA = 0.05
SEED = 20261127
N_BOOT = 10_000
CI_LEVEL = 0.95
THRESHOLDS = (0.147, 0.33, 0.474)          # Cliff's delta: negligible / small / medium / large

FAMILIES = {                               # family number -> list of (a, b); ratio = a / b
    1: [("mongo_opt", "mongo_base")],
    2: [("mongo_opt", "pg_tuned")],
    3: [("pg_tuned", "pg_default")],
    # 4: filled from the data: every mongo_opt_<variant> vs mongo_opt
}
FAMILY_NAMES = {1: "opt_vs_baseline", 2: "opt_vs_pg_tuned", 3: "pg_tuned_vs_default",
                4: "ablation_vs_opt", 5: "ablation_vs_pg_tuned"}
OUT_COLS = ["family", "family_name", "a", "b", "stage", "query", "n_a", "n_b",
            "median_a", "median_a_lo", "median_a_hi", "median_b", "median_b_lo", "median_b_hi",
            "ratio", "ratio_lo", "ratio_hi", "u", "p", "p_holm", "significant",
            "cliffs_delta", "magnitude", "sessions_a", "sessions_b", "session_median_a",
            "session_median_b", "session_ratio", "gap_closed", "note"]


def _arr(x):
    """Float array without NaNs, sorted so that bootstrap results do not depend on row order."""
    x = np.asarray(x, dtype=float)
    return np.sort(x[~np.isnan(x)])


def mann_whitney(a, b):
    """Two-sided Mann-Whitney U. Returns (U for sample a, p). NaN if either sample is empty."""
    a, b = _arr(a), _arr(b)
    if len(a) == 0 or len(b) == 0:
        return float("nan"), float("nan")
    r = mannwhitneyu(a, b, alternative="two-sided", method="auto")
    return float(r.statistic), float(r.pvalue)


def cliffs_delta(a, b):
    """Cliff's delta = (#(a_i > b_j) - #(a_i < b_j)) / (n_a * n_b), exact, O((n+m) log m)."""
    a, b = _arr(a), _arr(b)
    if len(a) == 0 or len(b) == 0:
        return float("nan")
    bs = np.sort(b)
    lower = np.searchsorted(bs, a, side="left")           # b_j < a_i
    upper = len(bs) - np.searchsorted(bs, a, side="right")  # b_j > a_i
    return float((lower.sum() - upper.sum()) / (len(a) * len(b)))


def magnitude(delta):
    """Label |delta| with the prereg thresholds (0.147, 0.33, 0.474)."""
    if delta is None or np.isnan(delta):
        return ""
    d = abs(delta)
    if d < THRESHOLDS[0]:
        return "negligible"
    if d < THRESHOLDS[1]:
        return "small"
    if d < THRESHOLDS[2]:
        return "medium"
    return "large"


def _boot_medians(x, rng, n_boot):
    idx = rng.integers(0, len(x), size=(n_boot, len(x)))
    return np.median(x[idx], axis=1)


def _pct_ci(values, level):
    tail = (1 - level) / 2 * 100
    lo, hi = np.percentile(values, [tail, 100 - tail], method="linear")
    return float(lo), float(hi)


def bootstrap_median_ci(x, n_boot=N_BOOT, seed=SEED, level=CI_LEVEL):
    """Percentile bootstrap CI of the median. Returns (median, lo, hi)."""
    x = _arr(x)
    if len(x) == 0:
        return (float("nan"),) * 3
    meds = _boot_medians(x, np.random.default_rng(seed), n_boot)
    return (float(np.median(x)), *_pct_ci(meds, level))


def bootstrap_ratio_ci(a, b, n_boot=N_BOOT, seed=SEED, level=CI_LEVEL):
    """Percentile bootstrap CI of median(a) / median(b), a and b resampled independently.
    Returns (ratio, lo, hi)."""
    a, b = _arr(a), _arr(b)
    if len(a) == 0 or len(b) == 0 or np.median(b) == 0:
        return (float("nan"),) * 3
    rng = np.random.default_rng(seed)
    ma = _boot_medians(a, rng, n_boot)
    mb = _boot_medians(b, rng, n_boot)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratios = ma / mb
    return (float(np.median(a) / np.median(b)), *_pct_ci(ratios, level))


def holm(pvals, alpha=ALPHA):
    """Holm step-down adjusted p-values. NaNs are left out (and stay NaN).
    Returns (adjusted p array, reject boolean array)."""
    p = np.asarray(pvals, dtype=float)
    adj = np.full_like(p, np.nan)
    ok = np.flatnonzero(~np.isnan(p))
    m = len(ok)
    if m:
        order = ok[np.argsort(p[ok], kind="stable")]
        running = 0.0
        for k, i in enumerate(order):
            running = max(running, min(1.0, (m - k) * p[i]))
            adj[i] = running
    reject = np.where(np.isnan(adj), False, adj <= alpha)
    return adj, reject


def measured_ok(df):
    return df[(df["phase"] == "measured") & (df["ok"] == 1)]


def pairs_for(df):
    """(family, a, b) pairs present in the data, in family order."""
    configs = set(df["config"].unique())
    out = [(f, a, b) for f, prs in FAMILIES.items() for a, b in prs
           if a in configs and b in configs]
    if "mongo_opt" in configs:
        out += [(4, c, "mongo_opt") for c in sorted(configs) if c.startswith("mongo_opt_")]
    if "pg_tuned" in configs:
        out += [(5, c, "pg_tuned") for c in sorted(configs) if c.startswith("pg_tuned_")]
    return out


def compare_pair(xa, xb, sa=None, sb=None, n_boot=N_BOOT, seed=SEED):
    """All statistics for one comparison. xa, xb: run latencies; sa, sb: session medians."""
    u, p = mann_whitney(xa, xb)
    d = cliffs_delta(xa, xb)
    ma = bootstrap_median_ci(xa, n_boot, seed)
    mb = bootstrap_median_ci(xb, n_boot, seed)
    r = bootstrap_ratio_ci(xa, xb, n_boot, seed)
    sa = _arr(sa if sa is not None else [])
    sb = _arr(sb if sb is not None else [])
    sma = float(np.median(sa)) if len(sa) else float("nan")
    smb = float(np.median(sb)) if len(sb) else float("nan")
    return {
        "n_a": len(_arr(xa)), "n_b": len(_arr(xb)),
        "median_a": ma[0], "median_a_lo": ma[1], "median_a_hi": ma[2],
        "median_b": mb[0], "median_b_lo": mb[1], "median_b_hi": mb[2],
        "ratio": r[0], "ratio_lo": r[1], "ratio_hi": r[2],
        "u": u, "p": p, "cliffs_delta": d, "magnitude": magnitude(d),
        "sessions_a": ";".join(f"{v:.4f}" for v in sa),
        "sessions_b": ";".join(f"{v:.4f}" for v in sb),
        "session_median_a": sma, "session_median_b": smb,
        "session_ratio": sma / smb if smb else float("nan"),
    }


def compare(df, n_boot=N_BOOT, seed=SEED, alpha=ALPHA):
    """Run every family comparison present in a raw-timings DataFrame (runner.py columns)."""
    ok = measured_ok(df)
    sess = ok.groupby(["config", "stage", "query", "session"])["latency_ms"].median()
    timed_out = set(map(tuple, df.loc[df["error"].astype(object).fillna("").astype(str).str.startswith(
        "TIMEOUT"), ["config", "stage", "query"]].drop_duplicates().to_numpy()))
    rows = []
    for fam, a, b in pairs_for(df):
        cells = df[df["config"] == a] if fam in (4, 5) else df[df["config"].isin([a, b])]
        for (stage, query), _ in cells.groupby(["stage", "query"]):
            g = ok[(ok["stage"] == stage) & (ok["query"] == query)]
            xa = g.loc[g["config"] == a, "latency_ms"].to_numpy(float)
            xb = g.loc[g["config"] == b, "latency_ms"].to_numpy(float)
            if len(xa) == 0 or len(xb) == 0:
                # prereg-v2 D3: no successful measured run -> not tested, reported as such
                missing = [c for c, x in ((a, xa), (b, xb)) if len(x) == 0]
                why = ("not completed within 600 s" if any((c, stage, query) in timed_out
                                                         for c in missing)
                       else "no successful measured run")
                rows.append({"family": fam, "family_name": FAMILY_NAMES[fam], "a": a, "b": b,
                             "stage": stage, "query": query, "n_a": len(xa), "n_b": len(xb),
                             "p": np.nan, "note": f"{', '.join(missing)}: {why}"})
                continue
            sa = sess.get((a, stage, query), pd.Series(dtype=float)).to_numpy(float)
            sb = sess.get((b, stage, query), pd.Series(dtype=float)).to_numpy(float)
            rows.append({"family": fam, "family_name": FAMILY_NAMES[fam], "a": a, "b": b,
                         "stage": stage, "query": query,
                         **compare_pair(xa, xb, sa, sb, n_boot, seed)})
    out = pd.DataFrame(rows, columns=[c for c in OUT_COLS if c not in
                                      ("p_holm", "significant", "gap_closed")])
    out["note"] = out["note"].astype(object).fillna("")
    out["p_holm"] = np.nan
    out["significant"] = False
    for fam, idx in out.groupby("family").groups.items():
        adj, rej = holm(out.loc[idx, "p"].to_numpy(float), alpha)
        out.loc[idx, "p_holm"] = adj
        out.loc[idx, "significant"] = rej
    # Family 2 only (H2, prereg section 3): closed if the ratio CI includes 1.0 or lies below it.
    out["gap_closed"] = np.where(out["family"] == 2,
                                 np.where(out["ratio_lo"].isna(), "",
                                          np.where(out["ratio_lo"] <= 1.0, "yes", "no")), "")
    return out[OUT_COLS]


def load(exp):
    files = sorted(f for f in (REPO / "results" / "raw" / exp).glob("*.csv")
                   if not f.name.endswith(".resources.csv"))
    if not files:
        raise SystemExit(f"no CSV files in results/raw/{exp}")
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True)


def main():
    exp = sys.argv[1] if len(sys.argv) > 1 else "e1"
    out = compare(load(exp))
    out_dir = REPO / "results" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"stats_{exp}.csv"
    out.to_csv(path, index=False, float_format="%.6g")
    with pd.option_context("display.width", 180, "display.max_columns", 20):
        print(out[["family", "a", "b", "stage", "query", "median_a", "median_b", "ratio",
                   "ratio_lo", "ratio_hi", "p_holm", "cliffs_delta", "magnitude",
                   "gap_closed"]].round(4).to_string(index=False))
    print(f"wrote {path.relative_to(REPO)}")


if __name__ == "__main__":
    main()
