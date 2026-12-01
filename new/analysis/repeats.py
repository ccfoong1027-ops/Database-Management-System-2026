"""E1 sensitivity analysis for the repeated sessions (prereg section 7; plan fixed in
``docs/experiment_log.md``, written before the repeats were run).

The primary analysis stays ``stats_e1.csv`` (three original sessions). Here each repeated
(configuration, stage, session, query) from ``results/raw/e1_repeat/`` replaces its original
session, ``stats.compare`` is run again, and every comparison is checked for the same direction
(ratio below or above 1), the same significance after Holm and the same ``gap_closed``.

Writes ``results/processed/stats_e1_with_repeats.csv`` (same columns as ``stats_e1.csv``),
``repeats_e1_cv.csv`` (CV of the original and the repeated session) and
``repeats_e1_check.csv`` (one row per comparison: primary vs sensitivity).

    python -m new.analysis.repeats
"""
import numpy as np
import pandas as pd

from new.analysis.stats import compare, load, measured_ok
from new.harness.runner import REPO

KEY = ["config", "stage", "query", "session"]
LIMIT = 0.15


def session_cv(df):
    g = measured_ok(df).groupby(KEY)["latency_ms"]
    return (g.std(ddof=1) / g.mean()).rename("cv")


def substitute(orig, rep):
    """orig with every session-query present in rep replaced by rep's rows."""
    keys = set(map(tuple, rep[KEY].drop_duplicates().to_numpy()))
    keep = ~orig[KEY].apply(tuple, axis=1).isin(keys)
    return pd.concat([orig[keep], rep], ignore_index=True)


def check(primary, sens):
    k = ["family", "a", "b", "stage", "query"]
    m = primary.merge(sens, on=k, suffixes=("", "_rep"))
    out = m[k + ["ratio", "ratio_rep", "p_holm", "p_holm_rep", "significant", "significant_rep",
                 "gap_closed", "gap_closed_rep", "note"]].copy()
    tested = out["note"] == ""
    out["same_direction"] = np.where(tested, np.sign(np.log(out["ratio"]))
                                     == np.sign(np.log(out["ratio_rep"])), True)
    out["same_significance"] = out["significant"].astype(bool) == out["significant_rep"].astype(bool)
    out["same_gap_closed"] = out["gap_closed"].fillna("") == out["gap_closed_rep"].fillna("")
    out["same_conclusion"] = out[["same_direction", "same_significance", "same_gap_closed"]].all(axis=1)
    return out


def main():
    orig, rep = load("e1"), load("e1_repeat")
    cv = pd.concat([session_cv(orig).rename("cv_original"),
                    session_cv(rep).rename("cv_repeat")], axis=1, join="inner").reset_index()
    sens = compare(substitute(orig, rep))
    primary = pd.read_csv(REPO / "results" / "processed" / "stats_e1.csv").fillna({"note": "",
                                                                                   "gap_closed": ""})
    chk = check(primary, sens.fillna({"note": "", "gap_closed": ""}))
    out = REPO / "results" / "processed"
    sens.to_csv(out / "stats_e1_with_repeats.csv", index=False, float_format="%.6g")
    cv.to_csv(out / "repeats_e1_cv.csv", index=False, float_format="%.4f")
    chk.to_csv(out / "repeats_e1_check.csv", index=False, float_format="%.6g")
    print(f"repeated session-queries: {len(cv)}; repeat still CV > {LIMIT:.0%}: "
          f"{(cv['cv_repeat'] > LIMIT).sum()}; median CV original {cv['cv_original'].median():.3f}"
          f", repeat {cv['cv_repeat'].median():.3f}")
    for fam, g in chk.groupby("family"):
        print(f"family {fam}: {len(g)} comparisons, same conclusion {g['same_conclusion'].sum()}"
              f" (direction {g['same_direction'].sum()}, significance "
              f"{g['same_significance'].sum()}, gap_closed {g['same_gap_closed'].sum()})")
    changed = chk[~chk["same_conclusion"]]
    if len(changed):
        print(changed.round(4).to_string(index=False))
    print("wrote stats_e1_with_repeats.csv, repeats_e1_cv.csv, repeats_e1_check.csv")


if __name__ == "__main__":
    main()
