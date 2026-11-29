"""E5 resource summary (N14): container CPU % and memory per run, from the ``*.resources.csv``
files the monitor writes next to each timing file, plus the storage sizes from ``sizes.py``.

For every run (timing CSV + ``.meta.json`` + ``.resources.csv``) in ``results/raw/<exp>/``:
config, stage, clients, write_pct, session/repetition, and CPU % mean / p95 / max and memory
mean / max. For E3/E4 files only the samples inside the 60 s measured window are used (the
meta's ``t_start_utc`` + ramp-up); for single-client runs, the whole run. Percentiles:
``numpy.percentile(method="linear")``. CPU % ceiling = 400 (4 CPUs).

    python -m new.analysis.resources e3     # -> results/processed/resources_e3.csv
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]


def window(df, meta):
    """Rows of a resources file inside the measured window (E3/E4), else all rows."""
    proto = meta.get("protocol", {})
    if "t_start_utc" not in meta or "ramp_s" not in proto:
        return df
    t0 = datetime.fromisoformat(meta["t_start_utc"]).timestamp() + float(proto["ramp_s"])
    return df[(df["ts_epoch"] >= t0) & (df["ts_epoch"] <= t0 + float(proto["window_s"]))]


def describe(df):
    if df.empty:
        return {k: np.nan for k in ("samples", "cpu_pct_mean", "cpu_pct_p95", "cpu_pct_max",
                                    "mem_mb_mean", "mem_mb_max")}
    cpu, mem = df["cpu_pct"].to_numpy(float), df["mem_mb"].to_numpy(float)
    return {"samples": len(df), "cpu_pct_mean": cpu.mean(),
            "cpu_pct_p95": float(np.percentile(cpu, 95, method="linear")),
            "cpu_pct_max": cpu.max(), "mem_mb_mean": mem.mean(), "mem_mb_max": mem.max()}


def collect(exp):
    rows = []
    for res in sorted((REPO / "results" / "raw" / exp).glob("*.resources.csv")):
        base = res.name[: -len(".resources.csv")]
        meta_path = res.with_name(base + ".meta.json")
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        args = meta.get("args", {})
        rows.append({
            "file": base, "config": args.get("config"), "stage": args.get("stage"),
            "clients": meta.get("clients", 1), "write_pct": meta.get("write_pct", 0),
            "session": meta.get("rep", args.get("session")),
            **describe(window(pd.read_csv(res), meta))})
    if not rows:
        raise SystemExit(f"no *.resources.csv files in results/raw/{exp}")
    return pd.DataFrame(rows)


def main():
    exp = sys.argv[1] if len(sys.argv) > 1 else "e3"
    df = collect(exp)
    out = REPO / "results" / "processed" / f"resources_{exp}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, float_format="%.2f")
    with pd.option_context("display.width", 160, "display.max_columns", 20):
        print(df.drop(columns="file").round(1).to_string(index=False))
    print(f"wrote {out.relative_to(REPO)}")


if __name__ == "__main__":
    main()
