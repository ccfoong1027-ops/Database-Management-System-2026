"""Summarise raw timing CSVs (N08).

Reads every CSV in ``results/raw/<exp>/`` and writes two tables:
- ``results/processed/summary_<exp>.csv``: per (config, stage, query) over all measured, ok
  runs: n, failed, mean, sd, min, p50, p95, p99, max, cv, distinct row counts.
- ``results/processed/session_medians_<exp>.csv``: median per (config, stage, query, session),
  because consecutive runs are not fully independent (``docs/prereg.md`` section 8).

    python -m new.analysis.summarise e1
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
KEYS = ["config", "stage", "query"]


def pctl(x, q):
    return float(np.percentile(np.asarray(x, dtype=float), q, method="linear"))


def summarise(df):
    meas = df[df["phase"] == "measured"]
    ok = meas[meas["ok"] == 1]

    def stats(g):
        x = g["latency_ms"].to_numpy(dtype=float)
        mean = x.mean()
        sd = x.std(ddof=1) if len(x) > 1 else float("nan")
        return pd.Series({
            "n": len(x), "mean_ms": mean, "sd_ms": sd, "min_ms": x.min(),
            "p50_ms": pctl(x, 50), "p95_ms": pctl(x, 95), "p99_ms": pctl(x, 99),
            "max_ms": x.max(), "cv": sd / mean if mean else float("nan"),
            "rows": ";".join(str(r) for r in sorted(g["rows"].unique())),
        })

    out = ok.groupby(KEYS).apply(stats, include_groups=False).reset_index()
    failed = meas[meas["ok"] == 0].groupby(KEYS).size().rename("failed").reset_index()
    out = out.merge(failed, on=KEYS, how="left").fillna({"failed": 0})
    out["failed"] = out["failed"].astype(int)
    return out


def session_medians(df):
    ok = df[(df["phase"] == "measured") & (df["ok"] == 1)]
    return (ok.groupby(KEYS + ["session"])["latency_ms"].median()
              .rename("median_ms").reset_index())


def load(exp):
    files = sorted(f for f in (REPO / "results" / "raw" / exp).glob("*.csv")
                   if not f.name.endswith(".resources.csv"))
    if not files:
        raise SystemExit(f"no CSV files in results/raw/{exp}")
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True)


def main():
    exp = sys.argv[1] if len(sys.argv) > 1 else "e1"
    df = load(exp)
    out_dir = REPO / "results" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    s = summarise(df)
    s.to_csv(out_dir / f"summary_{exp}.csv", index=False, float_format="%.4f")
    session_medians(df).to_csv(out_dir / f"session_medians_{exp}.csv", index=False,
                               float_format="%.4f")
    with pd.option_context("display.width", 160, "display.max_columns", 20):
        print(s[KEYS + ["n", "failed", "mean_ms", "p50_ms", "p95_ms", "cv", "rows"]]
              .round(3).to_string(index=False))
    print(f"wrote results/processed/summary_{exp}.csv and session_medians_{exp}.csv")


if __name__ == "__main__":
    main()
