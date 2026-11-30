"""N20: report figures from the processed results (no database, no timing).

Style (dataviz method, reference palette, validated 30 Nov 2026: adjacent CVD ΔE 9.1, normal
22.9): the four configurations always use categorical slots 1-4 in this fixed order, and every
mark also has a configuration-specific marker shape or hatch, so the figures stay readable in
grey-scale print and for colour-blind readers (two slots are below 3:1 contrast on white, so
identity is never colour alone: legend + marker/hatch). One y-axis per chart; log scales where
values span orders of magnitude (stated on the axis). Width fits an A4 page (16 cm).

    python -m new.analysis.figures            # writes results/figures/*.png (300 dpi) and *.svg
"""
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from new.analysis.scaling import TOTAL_ROWS  # noqa: E402
from new.analysis.stats import REPO  # noqa: E402

PROC = REPO / "results" / "processed"
OUT = REPO / "results" / "figures"
CONFIGS = ["pg_default", "pg_tuned", "mongo_base", "mongo_opt"]
NAME = {"pg_default": "PG-default", "pg_tuned": "PG-tuned", "mongo_base": "Mongo-baseline",
        "mongo_opt": "Mongo-optimised"}
COLOR = {"pg_default": "#2a78d6", "pg_tuned": "#eb6834", "mongo_base": "#1baf7a",
         "mongo_opt": "#eda100"}
MARKER = {"pg_default": "o", "pg_tuned": "s", "mongo_base": "^", "mongo_opt": "D"}
HATCH = {"pg_default": "", "pg_tuned": "////", "mongo_base": "....", "mongo_opt": "xxxx"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
STAGES = ["s1", "s2", "s3"]
STAGE_NAME = {"s1": "Stage I", "s2": "Stage II", "s3": "Stage III"}
QNAME = {f"q{i}": f"select_test{i}" for i in range(1, 7)}
WIDTH = 6.3                                       # inches (16 cm)

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8, "axes.titlesize": 8.5,
    "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7.5,
    "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.linewidth": 0.6,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "lines.linewidth": 1.5, "lines.markersize": 5, "savefig.dpi": 300,
    "svg.fonttype": "none", "svg.hashsalt": "seg2102",   # reproducible SVG ids
})


def num(x, _=None):
    """Plain tick labels on log axes (0.1, 1, 10, 1,000 ...)."""
    if x >= 1:
        return f"{x:,.0f}"
    return f"{x:g}"


def legend_handles(configs=CONFIGS, bars=False):
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    if bars:
        return [Patch(facecolor=COLOR[c], hatch=HATCH[c], edgecolor="white", label=NAME[c])
                for c in configs]
    return [Line2D([], [], color=COLOR[c], marker=MARKER[c], label=NAME[c]) for c in configs]


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"{name}.{ext}", bbox_inches="tight", facecolor="white",
                    metadata={"Date": None} if ext == "svg" else None)
    plt.close(fig)
    return name


# ----------------------------------------------------------------------------- F1 E1 + E2
def fig_latency_vs_size():
    d = pd.read_csv(PROC / "scaling_e2.csv")
    x = np.array([TOTAL_ROWS[s] for s in STAGES], float)
    fig, axes = plt.subplots(2, 3, figsize=(WIDTH, 4.4), sharex=True)
    for ax, q in zip(axes.flat, [f"q{i}" for i in range(1, 7)]):
        for c in CONFIGS:
            r = d[(d.config == c) & (d["query"] == q)].iloc[0]
            m = np.array([r[f"median_{s}"] for s in STAGES], float)
            lo = np.array([r[f"median_{s}_lo"] for s in STAGES], float)
            hi = np.array([r[f"median_{s}_hi"] for s in STAGES], float)
            ok = ~np.isnan(m)
            ax.errorbar(x[ok], m[ok], yerr=[m[ok] - lo[ok], hi[ok] - m[ok]], color=COLOR[c],
                        marker=MARKER[c], markeredgecolor="white", markeredgewidth=0.6,
                        capsize=0, elinewidth=1, label=NAME[c])
            if (~ok).any():                     # > 600 s (prereg-v2 D3): open marker at the limit
                last = np.where(ok)[0][-1]
                xs = np.r_[x[last], x[~ok]]
                ys = np.r_[m[last], np.full((~ok).sum(), 6e5)]
                ax.plot(xs, ys, ls=(0, (2, 2)), lw=1, color=COLOR[c])
                ax.plot(x[~ok], np.full((~ok).sum(), 6e5), ls="none", marker=MARKER[c],
                        mfc="white", mec=COLOR[c], mew=1.2)
                ax.axhline(6e5, color=INK2, lw=0.6, ls=":")
                ax.text(x[0], 6e5 * 1.25, "600 s limit", fontsize=6, color=INK2, va="bottom")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(QNAME[q], loc="left")
        ax.yaxis.set_major_formatter(FuncFormatter(num))
        ax.set_xticks(x)
        ax.set_xticklabels(["I", "II", "III"])
        ax.minorticks_off()
        ax.set_xlim(x[0] / 1.6, x[-1] * 1.6)
    for ax in axes[:, 0]:
        ax.set_ylabel("Median latency (ms, log)")
    for ax in axes[1]:
        ax.set_xlabel("Stage (data size, log)")
    from matplotlib.lines import Line2D
    fig.legend(handles=legend_handles() + [Line2D([], [], ls="none", marker="^", mfc="white",
                                                  mec=INK2, label="no run within 600 s")],
               loc="upper center", ncol=5, bbox_to_anchor=(0.5, 1.03), fontsize=7)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    return save(fig, "fig1_latency_vs_size")


# ----------------------------------------------------------------------------- F2 H2
def fig_h2_ratio():
    d = pd.read_csv(PROC / "stats_e1.csv")
    d = d[d.family == 2]
    fig, ax = plt.subplots(figsize=(WIDTH, 2.6))
    qs = [f"q{i}" for i in range(1, 7)]
    offs = {"s1": -0.22, "s2": 0.0, "s3": 0.22}
    shade = {"s1": "#9fc3ee", "s2": "#2a78d6", "s3": "#0c3f7f"}    # one hue, light -> dark
    mk = {"s1": "o", "s2": "s", "s3": "D"}
    for st in STAGES:
        g = d[d.stage == st].set_index("query").reindex(qs)
        y = np.arange(len(qs)) + offs[st]
        ax.errorbar(g["ratio"], y, xerr=[g["ratio"] - g["ratio_lo"], g["ratio_hi"] - g["ratio"]],
                    fmt=mk[st], color=shade[st], markeredgecolor="white", markeredgewidth=0.5,
                    elinewidth=1.2, capsize=0, label=STAGE_NAME[st])
    ax.axvline(1, color=INK2, lw=0.8, ls="--")
    ax.set_xscale("log")
    ticks = [0.5, 0.75, 1, 1.5, 2, 3, 4, 5]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t:g}" for t in ticks])
    ax.minorticks_off()
    ax.set_yticks(range(len(qs)))
    ax.set_yticklabels([QNAME[q] for q in qs])
    ax.invert_yaxis()
    ax.set_xlabel("Median latency ratio, Mongo-optimised / PG-tuned (log; 95% bootstrap CI)")
    ax.text(0.99, 1.02, "Mongo-optimised slower  →", transform=ax.transAxes, ha="right",
            fontsize=7, color=INK2)
    ax.text(0.01, 1.02, "←  Mongo-optimised faster", transform=ax.transAxes, ha="left",
            fontsize=7, color=INK2)
    fig.legend(loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.08))
    ax.grid(axis="y", visible=False)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    return save(fig, "fig2_h2_ratio_mongo_opt_vs_pg_tuned")


# ----------------------------------------------------------------------------- F3/F4 E3
def _e3(col, ylabel, name, floor):
    d = pd.read_csv(PROC / "throughput_e3.csv")
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.5), sharey=True)
    for ax, st in zip(axes, STAGES):
        for c in CONFIGS:
            g = d[(d.config == c) & (d.stage == st)].sort_values("clients")
            y = g[col].to_numpy(float)
            zero = (y <= 0) | np.isnan(y)
            ax.plot(g["clients"][~zero], y[~zero], color=COLOR[c], marker=MARKER[c],
                    markeredgecolor="white", markeredgewidth=0.6, label=NAME[c])
            if zero.any():
                ax.plot(g["clients"][zero], np.full(zero.sum(), floor), ls="none",
                        marker=MARKER[c], mfc="none", color=COLOR[c])
        ax.set_xscale("log", base=2)
        ax.set_xticks([1, 4, 8, 16, 32])
        ax.set_xticklabels(["1", "4", "8", "16", "32"])
        ax.minorticks_off()
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(FuncFormatter(num))
        ax.set_title(STAGE_NAME[st], loc="left")
        ax.set_xlabel("Concurrent clients")
    axes[0].set_ylabel(ylabel)
    from matplotlib.lines import Line2D
    fig.legend(handles=legend_handles() + [Line2D([], [], ls="none", marker="^", mfc="white",
                                                  mec=INK2, label="no operation finished")],
               loc="upper center", ncol=5, bbox_to_anchor=(0.5, 1.06), fontsize=7)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    return save(fig, name)


def fig_e3_throughput():
    return _e3("ops_per_s_mean", "Throughput (ops/s, log; mean of 5)", "fig3_e3_throughput", 0.001)


def fig_e3_p95():
    return _e3("p95_ms", "p95 latency (ms, log)", "fig4_e3_p95_latency", 1)


# ----------------------------------------------------------------------------- F5 E4
def _bars(ax, d, xcol, xs, val, lo, hi, floor):
    w = 0.2
    for i, c in enumerate(CONFIGS):
        g = d[d.config == c].set_index(xcol).reindex(xs)
        pos = np.arange(len(xs)) + (i - 1.5) * w
        v = g[val].to_numpy(float)
        has = ~np.isnan(v) & (v > 0)
        ax.bar(pos[has], v[has], w * 0.92, color=COLOR[c], hatch=HATCH[c], edgecolor="white",
               linewidth=0.4, bottom=0, label=NAME[c])
        if lo:
            ax.errorbar(pos[has], v[has], yerr=[v[has] - g[lo].to_numpy(float)[has],
                                                g[hi].to_numpy(float)[has] - v[has]],
                        fmt="none", ecolor=INK, elinewidth=0.7, capsize=1.5)
        for p in pos[~has]:
            ax.text(p, floor * 1.3, "none", rotation=90, ha="center", va="bottom", fontsize=5.5,
                    color=INK2)
    ax.set_xticks(range(len(xs)))


def fig_e4():
    t = pd.read_csv(PROC / "throughput_e4.csv")
    w = pd.read_csv(PROC / "write_latency_e4.csv")
    fig, axes = plt.subplots(2, 3, figsize=(WIDTH, 4.6))
    for ax, st in zip(axes[0], STAGES):
        _bars(ax, t[t.stage == st], "write_pct", [0, 10, 30], "ops_per_s_mean", "ops_per_s_min",
              "ops_per_s_max", 0.01)
        ax.set_yscale("log")
        ax.set_ylim(0.01, 2000)
        ax.yaxis.set_major_formatter(FuncFormatter(num))
        ax.set_xticklabels(["0%", "10%", "30%"])
        ax.set_title(f"{STAGE_NAME[st]}: throughput", loc="left")
        ax.set_xlabel("Share of writes")
        ax.grid(axis="x", visible=False)
    axes[0, 0].set_ylabel("ops/s (log; mean, min–max of 5)")
    for ax, st in zip(axes[1], STAGES):
        _bars(ax, w[w.stage == st], "write_pct", [10, 30], "p95_mean", "p95_min", "p95_max", 10)
        ax.set_yscale("log")
        ax.set_ylim(10, 10000)
        ax.yaxis.set_major_formatter(FuncFormatter(num))
        ax.set_xticklabels(["10%", "30%"])
        ax.set_title(f"{STAGE_NAME[st]}: write p95", loc="left")
        ax.set_xlabel("Share of writes")
        ax.grid(axis="x", visible=False)
    axes[1, 0].set_ylabel("Write p95 (ms, log; mean, min–max)")
    fig.legend(handles=legend_handles(bars=True), loc="upper center", ncol=4,
               bbox_to_anchor=(0.5, 1.03))
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    return save(fig, "fig5_e4_read_write_mix")


# ----------------------------------------------------------------------------- F6 storage
def storage():
    rows = []
    for st in STAGES:
        p = pd.read_csv(PROC / f"pg_index_sizes_{st}.csv")
        for c in ("pg_default", "pg_tuned"):
            g = p[p.config == c]
            rows.append({"stage": st, "config": c,
                         "data_mb": g.loc[g.kind == "table_data", "mb"].sum(),
                         "index_mb": g.loc[g.kind == "table_indexes", "mb"].sum()})
        m = pd.read_csv(PROC / f"mongo_index_sizes_{st}.csv")
        for c in ("mongo_base", "mongo_opt"):
            g = m[(m.config == c) & (m.object == "(database)")].set_index("kind")["mb"]
            rows.append({"stage": st, "config": c, "data_mb": g["storage_total"],
                         "index_mb": g["indexes_total"]})
    return pd.DataFrame(rows)


def fig_storage():
    d = storage()
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.6))
    for ax, st in zip(axes, STAGES):
        g = d[d.stage == st].set_index("config").reindex(CONFIGS)
        pos = np.arange(len(CONFIGS))
        for i, c in enumerate(CONFIGS):
            ax.bar(pos[i], g.loc[c, "data_mb"], 0.62, color=COLOR[c], hatch=HATCH[c],
                   edgecolor="white", linewidth=0.4)
            ax.bar(pos[i], g.loc[c, "index_mb"], 0.62, bottom=g.loc[c, "data_mb"] + 0.004 *
                   ax.get_ylim()[1], color="white", edgecolor=COLOR[c], hatch="", linewidth=1.2)
            total = g.loc[c, "data_mb"] + g.loc[c, "index_mb"]
            ax.text(pos[i], total, f"{total:,.0f}", ha="center", va="bottom", fontsize=6.5,
                    color=INK)
        ax.set_xticks(pos)
        ax.set_xticklabels([NAME[c] for c in CONFIGS], rotation=35, ha="right", fontsize=6.5)
        ax.set_title(STAGE_NAME[st], loc="left")
        ax.grid(axis="x", visible=False)
        ax.set_ylim(0, ax.get_ylim()[1] * 1.12)
    axes[0].set_ylabel("Size (MB)")
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(facecolor="#8a8984", edgecolor="white", label="Data (filled)"),
                        Patch(facecolor="white", edgecolor="#8a8984", lw=1.2,
                              label="Indexes (outlined, on top)")],
               loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.05))
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    return save(fig, "fig6_storage")


# ----------------------------------------------------------------------------- F7 E6
VNAME = {"mongo_opt_noextref": "− extended reference", "mongo_opt_nosummary": "− review summary",
         "mongo_opt_nocomputed": "− computed total", "mongo_opt_nocover": "− covered projection",
         "mongo_opt_noidx": "− compound indexes", "pg_tuned_nostored": "− stored total",
         "pg_tuned_noidx": "− indexes", "pg_tuned_noset": "− tuned settings"}


def fig_ablation():
    d = pd.read_csv(PROC / "stats_e6.csv")
    d = d[d.family.isin([4, 5])]
    groups = [("Mongo-optimised variants", [v for v in VNAME if v.startswith("mongo")]),
              ("PG-tuned variants", [v for v in VNAME if v.startswith("pg")])]
    nrows = [sum(d[d.a == v]["query"].nunique() for v in vs) for _, vs in groups]
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 5.0), gridspec_kw={"wspace": 0.85})
    shade = {"s1": "#9fc3ee", "s2": "#2a78d6", "s3": "#0c3f7f"}
    mk = {"s1": "o", "s2": "s", "s3": "D"}
    offs = {"s1": -0.25, "s2": 0.0, "s3": 0.25}
    for ax, (title, vs), n in zip(axes, groups, nrows):
        labels, y0 = [], 0
        for v in vs:
            for q in sorted(d[d.a == v]["query"].unique()):
                g = d[(d.a == v) & (d["query"] == q)].set_index("stage")
                for st in STAGES:
                    if st in g.index:
                        r = g.loc[st]
                        ax.errorbar(r["ratio"], y0 + offs[st],
                                    xerr=[[r["ratio"] - r["ratio_lo"]], [r["ratio_hi"] - r["ratio"]]],
                                    fmt=mk[st], color=shade[st], ms=3.6, elinewidth=1, capsize=0,
                                    markeredgecolor="white", markeredgewidth=0.4,
                                    label=STAGE_NAME[st] if y0 == 0 else None)
                labels.append(f"{VNAME[v]} · {QNAME[q]}")
                y0 += 1
            ax.axhline(y0 - 0.5, color=GRID, lw=0.8)
        ax.axvline(1, color=INK2, lw=0.8, ls="--")
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(FuncFormatter(num))
        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels, fontsize=6.3)
        ax.set_ylim(len(labels) - 0.5, -0.5)
        ax.grid(axis="y", visible=False)
        ax.set_title(title, loc="left")
        ax.set_xlabel("Latency ratio, variant / full\n(log; 95% CI; > 1 = optimisation helps)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.0))
    return save(fig, "fig7_e6_ablation")


# ----------------------------------------------------------------------------- F8 E3/E5
def fig_e3_resources():
    d = pd.read_csv(PROC / "resources_e3.csv")
    g = d.groupby(["config", "stage", "clients"]).agg(cpu=("cpu_pct_mean", "median"),
                                                      mem=("mem_mb_max", "max")).reset_index()
    fig, axes = plt.subplots(2, 3, figsize=(WIDTH, 4.4), sharex=True)
    for j, st in enumerate(STAGES):
        for c in CONFIGS:
            h = g[(g.config == c) & (g.stage == st)].sort_values("clients")
            kw = dict(color=COLOR[c], marker=MARKER[c], markeredgecolor="white",
                      markeredgewidth=0.6, label=NAME[c])
            axes[0, j].plot(h.clients, h.cpu, **kw)
            axes[1, j].plot(h.clients, h.mem / 1024, **kw)
        axes[0, j].axhline(400, color=INK2, lw=0.6, ls=":")
        axes[0, j].text(1, 410, "4 CPUs", fontsize=6, color=INK2, va="bottom")
        axes[0, j].set_ylim(0, 470)
        axes[1, j].set_ylim(0, 6.2)
        axes[1, j].axhline(6, color=INK2, lw=0.6, ls=":")
        axes[1, j].text(1, 5.85, "6 GB limit", fontsize=6, color=INK2, va="top")
        axes[0, j].set_title(STAGE_NAME[st], loc="left")
        axes[1, j].set_xlabel("Concurrent clients")
        for ax in axes[:, j]:
            ax.set_xscale("log", base=2)
            ax.set_xticks([1, 4, 8, 16, 32])
            ax.set_xticklabels(["1", "4", "8", "16", "32"])
            ax.minorticks_off()
    axes[0, 0].set_ylabel("Container CPU (%, median)")
    axes[1, 0].set_ylabel("Container memory (GB, max)")
    fig.legend(handles=legend_handles(), loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.03))
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    return save(fig, "fig8_e3_cpu_memory")


# ----------------------------------------------------------------------------- tables
def tables():
    """E7 and E8 as report tables (markdown): outcomes are categories, so a table, not a chart."""
    e7 = pd.read_csv(PROC / "integrity_e7.csv")
    e8 = pd.read_csv(PROC / "access_e8.csv")
    conn = pd.read_csv(PROC / "connections_e8.csv").iloc[0]
    out = ["# Report tables (N20)", "",
           "Generated by `python -m new.analysis.figures` from `integrity_e7.csv`, "
           "`access_e8.csv` and `connections_e8.csv`. Every outcome equals its prediction "
           f"(E7 {int(e7.as_predicted.sum())}/{len(e7)}, E8 {int(e8.as_predicted.sum())}/{len(e8)}).",
           "", "## Table A. E7 integrity: outcome of each invalid or doubtful write", "",
           "| Case | Rule | Write tried | " + " | ".join(NAME[c] for c in CONFIGS) + " |",
           "|---|---|---|" + "---|" * len(CONFIGS)]
    for cid, g in e7.groupby("case", sort=True):
        g = g.set_index("config")
        out.append(f"| {cid} | {g.iloc[0]['rule']} | {g.iloc[0]['write']} | " +
                   " | ".join(g.loc[c, "outcome"] for c in CONFIGS) + " |")
    out += ["", "## Table B. E8 access control (PostgreSQL = PG-tuned copy, MongoDB = "
            "Mongo-optimised copy on `mongo-auth`)", "",
            "| Case | Role | Operation | PostgreSQL | MongoDB |", "|---|---|---|---|---|"]
    role = {"analyst": "analyst", "cs": "customer service (Cameroon)", "admin": "admin",
            "none": "no credentials"}
    for cid, g in e8.groupby("case", sort=False):
        g = g.set_index("config")
        out.append(f"| {cid} | {role[g.iloc[0]['role']]} | {g.iloc[0]['operation']} | "
                   f"{g.loc['postgresql', 'outcome']} | {g.loc['mongodb', 'outcome']} |")
    out += ["", "`filtered` = the statement runs but returns or changes only the permitted rows.",
            "", "## Table C. E8 MongoDB authentication cost per new connection", "",
            "| Authentication | Median connect + first query (ms) | n |", "|---|---|---|",
            f"| off | {conn.median_off_ms:.1f} | {int(conn.n_off)} |",
            f"| on | {conn.median_on_ms:.1f} | {int(conn.n_on)} |", "",
            f"Ratio on/off {conn.ratio:.2f} (95% bootstrap CI {conn.ratio_lo:.2f}–{conn.ratio_hi:.2f}). "
            "Per query no systematic difference (`stats_e8.csv`)."]
    from new.analysis.resources_summary import resources, storage_cost
    sc = storage_cost()
    out += ["", "## Table D. E5 storage cost of the optimisations (MB)", "",
            "| System | What is added | Stage I | Stage II | Stage III |", "|---|---|---|---|---|"]
    for (sysname, opt), g in sc.groupby(["system", "optimisation"], sort=False):
        v = g.set_index("stage").mb
        out.append(f"| {sysname} | {opt} | {v['s1']:.1f} | {v['s2']:.1f} | {v['s3']:.1f} |")
    out += ["", "PG-tuned's stored-total figure is an upper bound: the one-off UPDATE that "
            "filled the column left dead row versions that VACUUM does not return to the "
            "operating system. MongoDB sizes are compressed (WiredTiger).",
            "", "## Table E. E5 CPU and memory per configuration (Stage III)", "",
            "| Workload | " + " | ".join(NAME[c] for c in CONFIGS) + " |",
            "|---|" + "---|" * len(CONFIGS)]
    r = resources()
    r = r[r.stage == "s3"]
    for exp, g in r.groupby("experiment", sort=False):
        g = g.set_index("config")
        out.append(f"| {exp} | " + " | ".join(
            f"{g.loc[c, 'cpu_pct_median_of_means']:.0f}% / {g.loc[c, 'mem_mb_max'] / 1024:.1f} GB"
            for c in CONFIGS) + " |")
    out += ["", "CPU: median over sessions/repetitions of each run's mean container CPU (400% = "
            "all 4 CPUs). Memory: largest container memory seen, which includes the database "
            "cache and so depends on what ran before in the same container. All stages: "
            "`resources_summary_e5.csv`."]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tables.md").write_text(chr(10).join(out) + chr(10), encoding="utf-8")
    return "tables"


FIGURES = [fig_latency_vs_size, fig_h2_ratio, fig_e3_throughput, fig_e3_p95, fig_e4, fig_storage,
           fig_ablation, fig_e3_resources, tables]


def main(names=None):
    done = [f() for f in FIGURES if not names or f.__name__ in names]
    print("wrote", ", ".join(f"results/figures/{n}.png/.svg" for n in done))


if __name__ == "__main__":
    main(sys.argv[1:])
