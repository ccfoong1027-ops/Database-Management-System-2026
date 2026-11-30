"""N14 (E5): resource use and the storage cost of the optimisations, summarised for the report.

- ``resources_summary_e5.csv``: container CPU % (400 % = all 4 CPUs) and memory per configuration
  and stage, in E1 (single client, cold + warm runs), E3 (1, 8 and 32 clients, read-only) and E4
  (8 clients, 0 % and 30 % writes). Per cell: the median over sessions / repetitions of each run's
  mean CPU, and the largest memory seen.
- ``storage_cost_e5.csv``: what each optimisation adds on disk, per stage: PG-tuned's 14 indexes and
  stored total (vs PG-default), Mongo-optimised's 6 compound indexes and document changes (vs
  Mongo-baseline). PG-tuned's ``customerorder`` grew by more than the new column itself: the
  one-off ``UPDATE`` that filled ``grosstotal`` left dead row versions, which ``VACUUM`` marks
  reusable but does not return to the operating system, so that figure is an upper bound.

    python -m new.analysis.resources_summary
"""
import pandas as pd

from new.analysis.stats import REPO

PROC = REPO / "results" / "processed"
CONFIGS = ["pg_default", "pg_tuned", "mongo_base", "mongo_opt"]
STAGES = ["s1", "s2", "s3"]


def resources():
    rows = []
    sets = [("E1", "e1", {"clients": 1})] + \
           [("E3", "e3", {"clients": c}) for c in (1, 8, 32)] + \
           [("E4", "e4", {"clients": 8, "write_pct": w}) for w in (0, 30)]
    for exp, f, sel in sets:
        d = pd.read_csv(PROC / f"resources_{f}.csv")
        for k, v in sel.items():
            d = d[d[k] == v]
        for (c, st), g in d.groupby(["config", "stage"]):
            label = exp + "".join((f", {v} client" + ("s" if v != 1 else "")) if k == "clients" else f", {v}% writes"
                                  for k, v in sel.items())
            rows.append({"experiment": label, "config": c, "stage": st, "n": len(g),
                         "cpu_pct_median_of_means": round(g.cpu_pct_mean.median(), 1),
                         "cpu_pct_p95_max": round(g.cpu_pct_p95.max(), 1),
                         "mem_mb_max": round(g.mem_mb_max.max(), 1)})
    return pd.DataFrame(rows)


def storage_cost():
    rows = []
    for st in STAGES:
        p = pd.read_csv(PROC / f"pg_index_sizes_{st}.csv")
        m = pd.read_csv(PROC / f"mongo_index_sizes_{st}.csv")
        pg = lambda c, kind: p[(p.config == c) & (p.kind == kind)]          # noqa: E731
        ix = pg("pg_tuned", "index")
        ix_new = ix[ix.object.str.startswith("ix_")].mb.sum()
        co = lambda c: pg(c, "table_data").set_index("object").loc["customerorder", "mb"]  # noqa
        tot = lambda c: pg(c, "table_data").mb.sum() + pg(c, "table_indexes").mb.sum()   # noqa
        rows += [
            {"stage": st, "system": "PostgreSQL", "optimisation": "14 query-matched indexes",
             "mb": round(ix_new, 1)},
            {"stage": st, "system": "PostgreSQL",
             "optimisation": "stored gross total (customerorder growth, upper bound)",
             "mb": round(co("pg_tuned") - co("pg_default"), 1)},
            {"stage": st, "system": "PostgreSQL", "optimisation": "total PG-tuned minus PG-default",
             "mb": round(tot("pg_tuned") - tot("pg_default"), 1)},
        ]
        db = lambda c: m[(m.config == c) & (m.object == "(database)")].set_index("kind").mb  # noqa
        mi = m[(m.config == "mongo_opt") & (m.kind == "index") & m.object.str.contains(r"\.ix_q")]
        rows += [
            {"stage": st, "system": "MongoDB", "optimisation": "6 compound indexes",
             "mb": round(mi.mb.sum(), 1)},
            {"stage": st, "system": "MongoDB",
             "optimisation": "document changes (computed total, extended reference, summary, IDs)",
             "mb": round(db("mongo_opt")["storage_total"] - db("mongo_base")["storage_total"], 1)},
            {"stage": st, "system": "MongoDB",
             "optimisation": "total Mongo-optimised minus Mongo-baseline",
             "mb": round(db("mongo_opt")["total"] - db("mongo_base")["total"], 1)},
        ]
    return pd.DataFrame(rows)


def main():
    r, s = resources(), storage_cost()
    r.to_csv(PROC / "resources_summary_e5.csv", index=False)
    s.to_csv(PROC / "storage_cost_e5.csv", index=False)
    with pd.option_context("display.width", 200):
        print(r.pivot_table(index=["experiment", "stage"], columns="config",
                            values="cpu_pct_median_of_means").round(0).to_string())
        print(r.pivot_table(index=["experiment", "stage"], columns="config",
                            values="mem_mb_max").round(0).to_string())
        print(s.pivot_table(index=["system", "optimisation"], columns="stage", values="mb",
                            sort=False).to_string())
    print("wrote results/processed/resources_summary_e5.csv and storage_cost_e5.csv")


if __name__ == "__main__":
    main()
