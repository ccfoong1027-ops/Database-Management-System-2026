"""
base/plot_baseline.py - bar charts (mean with standard deviation) per stage, MongoDB vs PostgreSQL.
Run from the repo root, venv active:
    pip install matplotlib        (once)
    python base\\plot_baseline.py
Reads results/processed/baseline_summary.csv (from analyze_baseline.py) and writes, for each stage,
results/figures/baseline/baseline_<stage>_linear.png and results/figures/baseline/baseline_<stage>_log.png.
Timed-out queries (no mean) are marked in the chart; nothing is invented.
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SRC = "results/processed/baseline_summary.csv"
NAMES = {"s1": "Stage I", "s2": "Stage II", "s3": "Stage III"}


def num(x):
    return None if x in ("n/a", "", None) else float(x)


rows = list(csv.DictReader(open(SRC)))
Path("results/figures/baseline").mkdir(parents=True, exist_ok=True)

for stage, label in NAMES.items():
    rs = [r for r in rows if r["stage"] == stage]
    q = [r["query"] for r in rs]
    mg = [num(r["mean_mongo_ms"]) for r in rs]
    mgsd = [num(r["sd_mongo_ms"]) or 0 for r in rs]
    pg = [num(r["mean_pg_ms"]) for r in rs]
    pgsd = [num(r["sd_pg_ms"]) or 0 for r in rs]
    for scale in ("linear", "log"):
        fig, ax = plt.subplots(figsize=(9, 5))
        x = list(range(len(q)))
        w = 0.38
        top = max(v for v in mg + pg if v) * (3 if scale == "log" else 1.15)
        floor = 1 if scale == "log" else 0
        for i in x:
            for off, val, sd, colr in ((-w / 2, mg[i], mgsd[i], "#444444"), (w / 2, pg[i], pgsd[i], "#b5b5b5")):
                if val is None:
                    ax.text(i + off, floor + (1.5 if scale == "log" else top * 0.02), "timeout\n(>600 s)",
                            ha="center", va="bottom", fontsize=7, rotation=90, color="#B5472B")
                    continue
                ax.bar(i + off, val - (0 if scale == "linear" else 0), w, bottom=0, color=colr,
                       yerr=sd, capsize=3, error_kw={"lw": 0.8})
                ax.text(i + off, val + sd, f"{val:.0f}" if val >= 100 else f"{val:.1f}",
                        ha="center", va="bottom", fontsize=7)
        ax.set_xticks(x)
        ax.set_xticklabels(q, rotation=20, fontsize=8)
        ax.set_xlabel("Query")
        ax.set_ylabel("Execution time (ms)" + (", log scale" if scale == "log" else ""))
        if scale == "log":
            ax.set_yscale("log")
            ax.set_ylim(floor, top)
        else:
            ax.set_ylim(0, top)
        ax.set_title(f"Average query execution time with standard deviation, {label} (reproduction, 13 runs)",
                     fontsize=10)
        ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color="#444444"), plt.Rectangle((0, 0), 1, 1, color="#b5b5b5")],
                  labels=["MongoDB", "PostgreSQL"], loc="upper left", fontsize=8)
        fig.tight_layout()
        out = f"results/figures/baseline/baseline_{stage}_{scale}.png"
        fig.savefig(out, dpi=200)
        plt.close(fig)
        print("wrote", out)
