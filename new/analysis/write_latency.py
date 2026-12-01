"""H3: write p95 latency per repetition (E4, 10% and 30% writes). Run from the repo root:

    python -m new.analysis.write_latency

Writes results/processed/write_latency_e4.csv (summary) and write_latency_e4_reps.csv
(one row per repetition, used for the H3 verdict in hypotheses.py)."""
import glob
import re

import pandas as pd

rows = []
for f in glob.glob("results/raw/e4/*_w[13]0_r[1-5].csv"):
    m = re.search(r"\d{6}_(\w+?)_(s\d)_c8_w(\d+)_r(\d)\.csv$", f)
    d = pd.read_csv(f, low_memory=False, usecols=["phase", "op_type", "ok", "latency_ms", "query"])
    w = d[(d.phase == "measured") & d.op_type.str.startswith("write") & (d.ok == 1)]
    rows.append(dict(config=m[1], stage=m[2], write_pct=int(m[3]), rep=int(m[4]), n=len(w),
                     p95=w.latency_ms.quantile(.95) if len(w) else None,
                     ops=",".join(sorted(set(w["op_type"])))))
r = pd.DataFrame(rows)
print("write op names:", sorted(set(",".join(r.ops).split(",")) - {""}))
s = (r.groupby(["config", "stage", "write_pct"])
      .agg(reps_with_writes=("n", lambda x: int((x > 0).sum())), n=("n", "sum"),
           p95_mean=("p95", "mean"), p95_min=("p95", "min"), p95_max=("p95", "max")).round(1))
print(s.to_string())
s.to_csv("results/processed/write_latency_e4.csv")
(r.drop(columns="ops").sort_values(["config", "stage", "write_pct", "rep"])
  .to_csv("results/processed/write_latency_e4_reps.csv", index=False, float_format="%.4f"))
p = r.pivot_table(index=["stage", "write_pct", "rep"], columns="config", values="p95")
for (st, wp), q in p.groupby(level=[0, 1]):
    base = q.get("mongo_base")
    vs_base = ("no Mongo-baseline writes completed" if base is None or base.isna().all()
               else f"opt > base in {int((q.mongo_opt > base).sum())}/{base.notna().sum()} reps")
    print(st, wp, "|", vs_base, "| opt > pg_tuned in", int((q.mongo_opt > q.pg_tuned).sum()), "/5")
