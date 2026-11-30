"""N19: verdict for each pre-registered hypothesis (``docs/prereg.md`` section 3), applying its
decision rule to the processed results. Nothing new is measured or tested here except the H1
Holm adjustment, which the prereg defines over H1's own six tests (not the whole family 1).

    python -m new.analysis.hypotheses     # -> results/processed/hypotheses.csv and hypotheses.md

Rules (prereg 3):
- H1: Mongo-optimised faster than Mongo-baseline for select_test4-6 at s2 and s3: Mann-Whitney U,
  Holm over the 6 tests; supported per cell if Holm p < 0.05 and median(opt) < median(base).
  A cell where Mongo-baseline never finished is not tested (prereg-v2 D3); Holm then runs over
  the tests performed, and the stricter m = 6 adjustment is shown too.
- H2: ratio median(opt) / median(PG-tuned): "closed" if its 95% CI includes 1 or lies below it,
  "gap remains" if entirely above; all 6 queries x 3 stages. Also shown with the E1 high-CV
  repeats (sensitivity, notebook 29 Nov).
- H3: write p95 per repetition (E4, 10% and 30% writes): (a) Mongo-optimised higher than
  Mongo-baseline in all 5 repetitions; (b) Mongo-optimised differs from PG-tuned = the same side
  in all 5 repetitions.
- H4: data + index size: Mongo-baseline < Mongo-optimised < PG-tuned at s1-s3.
- H5: every E7 and E8 outcome equals its prediction.
"""
import pandas as pd

from new.analysis import stats as st
from new.analysis.figures import storage

PROC = st.REPO / "results" / "processed"
QN = {f"q{i}": f"select_test{i}" for i in range(1, 7)}


def h1():
    d = pd.read_csv(PROC / "stats_e1.csv")
    d = d[(d.family == 1) & d["query"].isin(["q4", "q5", "q6"]) & d.stage.isin(["s2", "s3"])]
    d = d.sort_values(["stage", "query"]).reset_index(drop=True)
    tested = d["p"].notna()
    adj, _ = st.holm(d.loc[tested, "p"].to_numpy(float))
    d.loc[tested, "p_holm_h1"] = adj
    d["p_holm_m6"] = (d["p"] * 6).clip(upper=1.0)
    sc = pd.read_csv(PROC / "scaling_e2.csv").set_index(["config", "query"])
    rows = []
    for r in d.itertuples():
        if pd.isna(r.p):
            verdict = "not testable"
            m = sc.loc[("mongo_opt", r.query), f"median_{r.stage}"]
            ev = (f"Mongo-baseline: no run finished within 600 s (D3); Mongo-optimised median "
                  f"{m:,.1f} ms, i.e. at least {600000 / m:,.0f}x faster")
        else:
            ok = r.p_holm_h1 < 0.05 and r.median_a < r.median_b
            verdict = "supported" if ok else "not supported"
            ev = (f"median {r.median_a:,.1f} vs {r.median_b:,.1f} ms (ratio {r.ratio:.2f}, CI "
                  f"{r.ratio_lo:.2f}-{r.ratio_hi:.2f}); Holm p {r.p_holm_h1:.2g} "
                  f"(m = 6: {r.p_holm_m6:.2g}); Cliff's delta {r.cliffs_delta:.2f}")
        rows.append({"hypothesis": "H1", "part": "opt faster than baseline", "stage": r.stage,
                     "query": QN[r.query], "verdict": verdict, "evidence": ev})
    return rows


def h2():
    d = pd.read_csv(PROC / "stats_e1.csv")
    s = pd.read_csv(PROC / "stats_e1_with_repeats.csv")
    d, s = d[d.family == 2], s[s.family == 2].set_index(["stage", "query"])
    rows = []
    for r in d.sort_values(["query", "stage"]).itertuples():
        verdict = "gap closed" if r.ratio_lo <= 1.0 else "gap remains"
        sens = s.loc[(r.stage, r.query)]
        sv = "gap closed" if sens.ratio_lo <= 1.0 else "gap remains"
        ev = (f"ratio {r.ratio:.2f} (CI {r.ratio_lo:.2f}-{r.ratio_hi:.2f}); with E1 repeats: {sv}"
              + ("" if sv == verdict else " (NOT robust)"))
        rows.append({"hypothesis": "H2", "part": "opt / PG-tuned", "stage": r.stage,
                     "query": QN[r.query], "verdict": verdict, "evidence": ev})
    return rows


def h3():
    r = pd.read_csv(PROC / "write_latency_e4_reps.csv")
    p = r.pivot_table(index=["stage", "write_pct", "rep"], columns="config", values="p95")
    rows = []
    for (stage, wp), q in p.groupby(level=[0, 1]):
        base = q["mongo_base"] if "mongo_base" in q else pd.Series(dtype=float)
        n_base = int(base.notna().sum())
        higher = int((q["mongo_opt"] > base).sum())
        if n_base < 5:
            va = "not testable" if n_base == 0 else "not supported"
            ea = (f"Mongo-baseline wrote in {n_base}/5 repetitions" +
                  (f"; opt higher in {higher}/{n_base}" if n_base else ""))
        else:
            va = "supported" if higher == 5 else "not supported"
            ea = (f"opt higher in {higher}/5 repetitions (opt p95 {q['mongo_opt'].min():.0f}-"
                  f"{q['mongo_opt'].max():.0f} ms, baseline {base.min():.0f}-{base.max():.0f} ms, "
                  f"baseline only 1-3 writes per repetition)")
        rows.append({"hypothesis": "H3", "part": "(a) opt write p95 > baseline", "stage": stage,
                     "query": f"{wp}% writes", "verdict": va, "evidence": ea})
        hi = int((q["mongo_opt"] > q["pg_tuned"]).sum())
        vb = "supported" if hi in (0, 5) else "not supported"
        side = "lower" if hi == 0 else "higher"
        eb = (f"opt higher than PG-tuned in {hi}/5 repetitions"
              + (f" (always {side}; opt {q['mongo_opt'].mean():.0f} vs PG-tuned "
                 f"{q['pg_tuned'].mean():.0f} ms mean)" if vb == "supported" else ""))
        rows.append({"hypothesis": "H3", "part": "(b) opt differs from PG-tuned", "stage": stage,
                     "query": f"{wp}% writes", "verdict": vb, "evidence": eb})
    return rows


def h4():
    d = storage()
    d["total"] = d.data_mb + d.index_mb
    rows = []
    for stage, g in d.groupby("stage"):
        t = g.set_index("config")["total"]
        more = t["mongo_opt"] > t["mongo_base"]
        less = t["mongo_opt"] < t["pg_tuned"]
        rows.append({"hypothesis": "H4", "part": "base < opt < PG-tuned", "stage": stage,
                     "query": "", "verdict": "supported" if more and less else "not supported",
                     "evidence": f"Mongo-baseline {t['mongo_base']:.1f}, Mongo-optimised "
                                 f"{t['mongo_opt']:.1f}, PG-tuned {t['pg_tuned']:.1f} MB "
                                 f"(PG-default {t['pg_default']:.1f})"})
    return rows


def h5():
    rows = []
    for exp, f in (("E7 integrity", "integrity_e7.csv"), ("E8 access control", "access_e8.csv")):
        d = pd.read_csv(PROC / f)
        n, ok = len(d), int(d.as_predicted.sum())
        rows.append({"hypothesis": "H5", "part": exp, "stage": "s1 copies", "query": "",
                     "verdict": "supported" if ok == n else "not supported",
                     "evidence": f"{ok} of {n} outcomes as predicted"})
    return rows


def main():
    out = pd.DataFrame(h1() + h2() + h3() + h4() + h5())
    out.to_csv(PROC / "hypotheses.csv", index=False)
    lines = ["# Hypothesis verdicts (N19)", "",
             "Generated by `python -m new.analysis.hypotheses` from the processed results, "
             "applying the decision rules of `docs/prereg.md` section 3 (see the script's "
             "docstring). Non-supported and untestable results are reported as clearly as "
             "supported ones (prereg 8).", ""]
    for h, g in out.groupby("hypothesis", sort=True):
        counts = ", ".join(f"{v} {n}" for v, n in g.verdict.value_counts().items())
        lines += [f"## {h} ({counts})", "", "| Part | Stage | Cell | Verdict | Evidence |",
                  "|---|---|---|---|---|"]
        lines += [f"| {r.part} | {r.stage} | {r.query} | **{r.verdict}** | {r.evidence} |"
                  for r in g.itertuples()]
        lines.append("")
    (PROC / "hypotheses.md").write_text(chr(10).join(lines), encoding="utf-8")
    print(out.groupby(["hypothesis", "verdict"]).size().to_string())
    print("wrote results/processed/hypotheses.csv and hypotheses.md")


if __name__ == "__main__":
    main()
