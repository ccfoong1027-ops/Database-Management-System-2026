"""E2 (N11): how latency grows with data size, from the E1 runs (method: lab notebook 30 Nov).

Per (configuration, query): median warm latency per stage (bootstrap 95% CI), growth ratios
s2/s1 and s3/s1 (bootstrap CI of the ratio of medians) and the scaling exponent
k = ln(s3/s1 ratio) / ln(s3/s1 data size), with its CI from the ratio CI. Data size = total rows
of all PostgreSQL tables per stage. Descriptive (the prereg has no E2 hypothesis).
Cells with no successful run (> 600 s, prereg-v2 D3) get a lower bound from 600 s.

    python -m new.analysis.scaling          # writes results/processed/scaling_e2.csv
"""
import math
import sys

import numpy as np
import pandas as pd

from new.analysis import stats as st

REPO = st.REPO
TIMEOUT_MS = 600_000
# rows of all PostgreSQL tables (counted 30 Nov 2026 on ecom_s1..s3)
TOTAL_ROWS = {"s1": 122_478, "s2": 1_354_075, "s3": 4_056_277}
MAIN_ROWS = {   # main table of each query: s1, s2, s3 rows
    "q1": ("customer", (5_000, 100_000, 300_000)),
    "q2": ("product", (5_000, 100_000, 300_000)),
    "q3": ("product", (5_000, 100_000, 300_000)),
    "q4": ("customerorder", (9_000, 100_000, 300_000)),
    "q5": ("review", (30_000, 100_000, 300_000)),
    "q6": ("customerorder", (9_000, 100_000, 300_000)),
}
SIZE_RATIO = TOTAL_ROWS["s3"] / TOTAL_ROWS["s1"]


def exponent(ratio, size_ratio=SIZE_RATIO):
    return math.log(ratio) / math.log(size_ratio) if ratio and ratio > 0 else float("nan")


def label(k_lo, k_hi):
    if np.isnan(k_lo) or np.isnan(k_hi):
        return ""
    if k_hi < 1:
        return "sublinear"
    if k_lo > 1:
        return "superlinear"
    return "about linear"


def scaling(df, n_boot=st.N_BOOT, seed=st.SEED):
    ok = st.measured_ok(df)
    rows = []
    for (config, q), g in df.groupby(["config", "query"]):
        x = {s: ok.loc[(ok["config"] == config) & (ok["query"] == q) & (ok["stage"] == s),
                       "latency_ms"].to_numpy(float) for s in ("s1", "s2", "s3")}
        rec = {"config": config, "query": q, "main_table": MAIN_ROWS[q][0],
               "main_table_growth_s3_s1": MAIN_ROWS[q][1][2] / MAIN_ROWS[q][1][0],
               "total_rows_growth_s3_s1": round(SIZE_RATIO, 2), "note": ""}
        for s in ("s1", "s2", "s3"):
            if len(x[s]):
                m, lo, hi = st.bootstrap_median_ci(x[s], n_boot, seed)
            else:
                m = lo = hi = np.nan
            rec.update({f"n_{s}": len(x[s]), f"median_{s}": m, f"median_{s}_lo": lo,
                        f"median_{s}_hi": hi})
        for s in ("s2", "s3"):
            if len(x[s]) and len(x["s1"]):
                r, lo, hi = st.bootstrap_ratio_ci(x[s], x["s1"], n_boot, seed)
            else:
                r = lo = hi = np.nan
            rec.update({f"growth_{s}_s1": r, f"growth_{s}_s1_lo": lo, f"growth_{s}_s1_hi": hi})
        if len(x["s3"]) and len(x["s1"]):
            rec["k"] = exponent(rec["growth_s3_s1"])
            rec["k_lo"] = exponent(rec["growth_s3_s1_lo"])
            rec["k_hi"] = exponent(rec["growth_s3_s1_hi"])
            rec["scaling"] = label(rec["k_lo"], rec["k_hi"])
        elif len(x["s1"]):
            rec["k"] = rec["k_lo"] = rec["k_hi"] = np.nan
            rec["k_lower_bound"] = exponent(TIMEOUT_MS / rec["median_s1"])
            rec["scaling"] = "superlinear (lower bound)" if rec["k_lower_bound"] > 1 else ""
            missing = [s for s in ("s2", "s3") if not len(x[s])]
            rec["note"] = f"{', '.join(missing)}: no run completed within 600 s"
        rows.append(rec)
    out = pd.DataFrame(rows)
    if "k_lower_bound" not in out:
        out["k_lower_bound"] = np.nan
    return out


def main(exp="e1"):
    out = scaling(st.load(exp))
    path = REPO / "results" / "processed" / "scaling_e2.csv"
    out.to_csv(path, index=False, float_format="%.6g")
    with pd.option_context("display.width", 200):
        print(out[["config", "query", "median_s1", "median_s2", "median_s3", "growth_s3_s1",
                   "growth_s3_s1_lo", "growth_s3_s1_hi", "k", "k_lo", "k_hi", "k_lower_bound",
                   "scaling"]].round(3).to_string(index=False))
    print(f"wrote {path.relative_to(REPO)} (data size s3/s1 = {SIZE_RATIO:.1f}x)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "e1")
