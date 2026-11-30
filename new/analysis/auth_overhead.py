"""E8 authentication overhead (prereg-v4 D5): Mongo-optimised with authentication on vs off.

Query latency: section 8's tests per (stage, query), auth-on as configuration ``mongo_opt_auth``
against ``mongo_opt`` (auth off), Holm over the 18 tests (``stats.compare``, family 4).
Connection time (connect, authenticate, first query): medians and the ratio on/off with a
bootstrap 95% CI.

    python -m new.analysis.auth_overhead          # writes results/processed/stats_e8.csv,
                                                  # results/processed/connections_e8.csv
"""
import sys

import pandas as pd

from new.analysis import stats as st

REPO = st.REPO


def main(exp="e8"):
    off = st.load(f"{exp}_noauth")
    on = st.load(f"{exp}_auth")
    on["config"] = "mongo_opt_auth"
    out = st.compare(pd.concat([off, on], ignore_index=True))
    out = out[out["family"] == 4]
    out["family_name"] = "auth_on_vs_off"
    path = REPO / "results" / "processed" / f"stats_{exp}.csv"
    out.to_csv(path, index=False, float_format="%.6g")
    with pd.option_context("display.width", 180):
        print(out[["stage", "query", "median_b", "median_a", "ratio", "ratio_lo", "ratio_hi",
                   "p_holm", "cliffs_delta", "magnitude"]].round(4).to_string(index=False))
    c = pd.read_csv(REPO / "results" / "raw" / f"{exp}_auth" / "connections.csv")
    x_on = c.loc[c["auth"] == "on", "connect_first_query_ms"].to_numpy(float)
    x_off = c.loc[c["auth"] == "off", "connect_first_query_ms"].to_numpy(float)
    r = st.compare_pair(x_on, x_off)
    conn = pd.DataFrame([{"n_on": r["n_a"], "n_off": r["n_b"], "median_on_ms": r["median_a"],
                          "median_off_ms": r["median_b"], "ratio": r["ratio"],
                          "ratio_lo": r["ratio_lo"], "ratio_hi": r["ratio_hi"], "p": r["p"],
                          "cliffs_delta": r["cliffs_delta"], "magnitude": r["magnitude"]}])
    conn.to_csv(REPO / "results" / "processed" / f"connections_{exp}.csv", index=False,
                float_format="%.6g")
    print(conn.round(3).to_string(index=False))
    print(f"wrote {path.relative_to(REPO)} and connections_{exp}.csv")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "e8")
