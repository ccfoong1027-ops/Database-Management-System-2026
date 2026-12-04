"""
base/analyze_baseline.py - B24-B27 from the raw baseline CSVs. Run from the repo root, venv active:
    pip install scipy        (once)
    python base\\analyze_baseline.py
Reads the newest results/raw/baseline/<prefix>*_{pg,mongo}_{s1,s2,s3}.csv (default prefix 20261129 = the article-method baseline; see --pg-prefix, --mongo-prefix, --out), drops runs 1-2 and failed runs, and writes
results/processed/baseline_summary.csv, baseline_stats.csv and baseline_comparison.csv.
  B24: paired t-test (runs paired by attempt index, as the article did) and Cohen's d = mean(diff)/sd(diff), diff = PG - Mongo
  B25: ratio = Mongo mean / PostgreSQL mean (article Table 5)
  B26: Welch (unpaired) t-test, to see whether the conclusion changes
  B27: published (article Figures 3-5) versus reproduced means; nothing is adjusted.
"""
import argparse
import csv
import glob
import math
import os
import statistics as st
from collections import defaultdict
from pathlib import Path

from scipy import stats

WARMUP = 2
Q = [f"select_test{i}" for i in range(1, 7)]
STAGES = ["s1", "s2", "s3"]
# Article means in ms (Figures 3-5): (MongoDB, PostgreSQL) per query for Stage I, II, III
ART = {
    "s1": [(8.04, 3.55), (9.89, 2.04), (16.59, 11.56), (133.62, 68.37), (66.18, 16.91), (18.33, 18.31)],
    "s2": [(129.03, 109.56), (170.90, 40.45), (212.40, 26.49), (2161.03, 1155.56), (472.80, 108.62), (165.61, 303.49)],
    "s3": [(488.61, 117.97), (1722.22, 113.97), (703.71, 122.72), (5747.07, 3586.88), (937.58, 306.48), (377.58, 683.79)],
}


def newest(db, stage):
    prefix = A.pg_prefix if db == "pg" else A.mongo_prefix
    files = sorted(glob.glob(f"results/raw/baseline/{prefix}*_{db}_{stage}.csv"))
    return files[-1] if files else None


def load(db, stage):
    f = newest(db, stage)
    runs = defaultdict(list)
    if not f:
        return runs, None
    with open(f, newline="") as fh:
        for r in csv.DictReader(fh):
            if r["status"] == "ok" and int(r["run"]) > WARMUP:
                runs[r["query"]].append(float(r["ms"]))
    return runs, os.path.basename(f)


def fmt(x, d=2):
    return "n/a" if x is None else f"{x:.{d}f}"


ap = argparse.ArgumentParser(description="Baseline statistics from results/raw/baseline.")
ap.add_argument("--pg-prefix", default="20261129", help="only PostgreSQL files whose name starts with this (default: the 29 Nov article-method baseline)")
ap.add_argument("--mongo-prefix", default="20261129", help="only MongoDB files whose name starts with this")
ap.add_argument("--out", default="baseline", help="output name: results/processed/<out>_summary.csv, _stats.csv, _comparison.csv")
A = ap.parse_args()

data, files = {}, {}
for db in ("pg", "mongo"):
    for s in STAGES:
        data[(db, s)], files[(db, s)] = load(db, s)

Path("results/processed").mkdir(parents=True, exist_ok=True)
summary, statrows, comp = [], [], []
print("Files used:", {f"{k[0]}_{k[1]}": v for k, v in files.items()})

for s in STAGES:
    for i, q in enumerate(Q):
        pg, mg = data[("pg", s)].get(q, []), data[("mongo", s)].get(q, [])
        m_pg = st.mean(pg) if pg else None
        m_mg = st.mean(mg) if mg else None
        sd_pg = st.stdev(pg) if len(pg) > 1 else None
        sd_mg = st.stdev(mg) if len(mg) > 1 else None
        summary.append([s, q, len(pg), fmt(m_pg), fmt(sd_pg), len(mg), fmt(m_mg), fmt(sd_mg)])
        ratio = (m_mg / m_pg) if (m_pg and m_mg) else None
        # B24 paired and B26 unpaired
        t_p = d = p_p = t_w = p_w = None
        if len(pg) == len(mg) and len(pg) > 2:
            diff = [a - b for a, b in zip(pg, mg)]
            t_p, p_p = stats.ttest_rel(pg, mg)
            d = st.mean(diff) / st.stdev(diff) if st.stdev(diff) > 0 else None
        if len(pg) > 1 and len(mg) > 1:
            t_w, p_w = stats.ttest_ind(pg, mg, equal_var=False)
        sig = lambda p: "n/a" if p is None else ("yes" if p < 0.05 else "no")
        statrows.append([s, q, fmt(ratio), fmt(t_p), fmt(p_p, 6) if p_p is not None else "n/a", fmt(d),
                         sig(p_p), fmt(t_w), fmt(p_w, 6) if p_w is not None else "n/a", sig(p_w)])
        a_mg, a_pg = ART[s][i]
        comp.append([s, q, a_pg, fmt(m_pg), fmt(m_pg / a_pg if m_pg else None), a_mg, fmt(m_mg),
                     fmt(m_mg / a_mg if m_mg else None), fmt(a_mg / a_pg), fmt(ratio)])


def save(name, head, rows):
    with open(f"results/processed/{name}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(head); w.writerows(rows)


H1 = ["stage", "query", "n_pg", "mean_pg_ms", "sd_pg_ms", "n_mongo", "mean_mongo_ms", "sd_mongo_ms"]
H2 = ["stage", "query", "ratio_mongo_over_pg", "paired_t", "paired_p", "cohen_d", "paired_sig_0.05",
      "welch_t", "welch_p", "welch_sig_0.05"]
H3 = ["stage", "query", "pub_pg_ms", "repro_pg_ms", "repro/pub_pg", "pub_mongo_ms", "repro_mongo_ms",
      "repro/pub_mongo", "pub_ratio", "repro_ratio"]
save(f"{A.out}_summary", H1, summary); save(f"{A.out}_stats", H2, statrows); save(f"{A.out}_comparison", H3, comp)

for title, head, rows in [("B24-B26 statistics", H2, statrows), ("B27 published vs reproduced", H3, comp)]:
    print(f"\n{title}")
    print(" | ".join(head))
    for r in rows:
        print(" | ".join(str(x) for x in r))
print(f"\nWrote results/processed/{A.out}_summary.csv, {A.out}_stats.csv, {A.out}_comparison.csv")
