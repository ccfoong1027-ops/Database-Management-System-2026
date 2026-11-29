"""Throughput and latency summary for E3 and E4 (``docs/prereg.md`` section 8: throughput is
reported as the mean and range of the 5 repetitions, with no significance test).

Reads every CSV in ``results/raw/<exp>/`` written by ``load.py`` (with its ``.meta.json`` for
the window length). Only ``phase = measured`` rows count; throughput = successful operations /
measured-window seconds.

- ``results/processed/throughput_<exp>.csv``: per (config, stage, clients, write_pct): reps,
  mean / min / max ops/s (a repetition with no operation finished in the window counts as 0),
  failed ops (measured, excluding window-end stops), operations stopped at the window end
  (prereg-v2 D3, any phase), and p50/p95/p99 latency of all measured ok operations pooled over
  the repetitions.
- ``results/processed/latency_<exp>.csv``: the same latency columns per query (``q1``–``q6``,
  ``w_order``, ``w_stock``).

    python -m new.analysis.throughput e3
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from new.analysis.summarise import pctl

REPO = Path(__file__).resolve().parents[2]
CELL = ["config", "stage", "clients", "write_pct"]
STOP = "TIMEOUT (window end)"


def load(exp):
    files = sorted(f for f in (REPO / "results" / "raw" / exp).glob("*.csv")
                   if not f.name.endswith(".resources.csv"))
    if not files:
        raise SystemExit(f"no CSV files in results/raw/{exp}")
    frames = []
    for f in files:
        df = pd.read_csv(f, low_memory=False)
        meta = json.loads(f.with_suffix(".meta.json").read_text(encoding="utf-8"))
        df["window_s"] = float(meta["protocol"]["window_s"])
        df["file"] = f.name
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def stopped(df):
    """Operations stopped at the window end (prereg-v2 D3), not failures."""
    return df["error"].fillna("").astype(str).str.startswith(STOP)


def per_rep(df):
    """Throughput of each repetition (one file = one repetition of one cell).

    A repetition in which no operation finished inside the measured window (every client
    still busy with an operation started earlier) has no measured rows; it counts as
    0 ops/s rather than being left out.
    """
    key = CELL + ["session", "file"]
    out = df.groupby(key).agg(window_s=("window_s", "first"))
    stop = stopped(df)
    meas = df[(df["phase"] == "measured")]
    out["ok_ops"] = meas.groupby(key)["ok"].sum()
    out["failed"] = meas[(meas["ok"] == 0) & ~stop[meas.index]].groupby(key).size()
    out["stopped"] = df[stop].groupby(key).size()
    out = out.fillna({"ok_ops": 0, "failed": 0, "stopped": 0})
    out[["ok_ops", "failed", "stopped"]] = out[["ok_ops", "failed", "stopped"]].astype(int)
    out["ops_per_s"] = out["ok_ops"] / out["window_s"]
    return out.reset_index()


def _lat(g):
    x = g.loc[g["ok"] == 1, "latency_ms"].to_numpy(float)
    if len(x) == 0:
        return pd.Series({"n": 0, "p50_ms": np.nan, "p95_ms": np.nan, "p99_ms": np.nan})
    return pd.Series({"n": len(x), "p50_ms": pctl(x, 50), "p95_ms": pctl(x, 95),
                      "p99_ms": pctl(x, 99)})


def throughput(df):
    reps = per_rep(df)
    t = reps.groupby(CELL).agg(reps=("ops_per_s", "size"), ops_per_s_mean=("ops_per_s", "mean"),
                               ops_per_s_min=("ops_per_s", "min"),
                               ops_per_s_max=("ops_per_s", "max"), failed=("failed", "sum"),
                               stopped=("stopped", "sum"))
    meas = df[df["phase"] == "measured"]
    lat = meas.groupby(CELL).apply(_lat, include_groups=False)
    t = t.join(lat.reindex(columns=["n", "p50_ms", "p95_ms", "p99_ms"]))
    t["n"] = t["n"].fillna(0).astype(int)
    return t.reset_index()


def latency_by_query(df):
    meas = df[df["phase"] == "measured"]
    return meas.groupby(CELL + ["query"]).apply(_lat, include_groups=False).reset_index()


def main():
    exp = sys.argv[1] if len(sys.argv) > 1 else "e3"
    df = load(exp)
    out_dir = REPO / "results" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    t = throughput(df)
    t.to_csv(out_dir / f"throughput_{exp}.csv", index=False, float_format="%.4f")
    latency_by_query(df).to_csv(out_dir / f"latency_{exp}.csv", index=False,
                                float_format="%.4f")
    with pd.option_context("display.width", 160, "display.max_columns", 20):
        print(t.round(2).to_string(index=False))
    print(f"wrote results/processed/throughput_{exp}.csv and latency_{exp}.csv")


if __name__ == "__main__":
    main()
