# analysis/ — summaries and statistics (N08, N18, N19)

| File | What it does |
|---|---|
| `summarise.py` | Per (config, stage, query): n, failed, mean, SD, min, p50/p95/p99, max, CV, row counts; plus session medians. `python -m new.analysis.summarise e1` |
| `stats.py` | The statistics frozen in `docs/prereg.md` section 8. `python -m new.analysis.stats e1` -> `results/processed/stats_e1.csv` |
| `repeats.py` | E1 high-CV repeats sensitivity -> `stats_e1_with_repeats.csv` |
| `scaling.py` | E2 growth ratios and scaling exponents -> `scaling_e2.csv` |
| `throughput.py`, `resources.py`, `write_latency.py` | E3/E4 throughput and latency, CPU/RAM, H3 write p95 (summary + per repetition) |
| `auth_overhead.py` | E8 authentication on vs off -> `stats_e8.csv`, `connections_e8.csv` |
| `resources_summary.py` | N14/E5 CPU and memory summary and storage cost per optimisation -> `resources_summary_e5.csv`, `storage_cost_e5.csv` |
| `figures.py` | N20 figures and tables -> `results/figures/` |
| `hypotheses.py` | N19 verdict per hypothesis H1–H5 (prereg 3 rules) -> `hypotheses.csv`, `hypotheses.md` |
| `run_all.py` | Regenerates all of the above from `results/raw/` (`python -m new.analysis.run_all`); reproduces the committed files byte for byte |

## `stats.py` in short

Input: every CSV in `results/raw/<exp>/` (runner columns). Only `phase = measured` and `ok = 1`
rows are used; failed runs are counted by `summarise.py`, not tested.

For each family pair present in the data and each (stage, query):

| Column | Meaning |
|---|---|
| `family`, `a`, `b` | 1 mongo_opt vs mongo_base; 2 mongo_opt vs pg_tuned; 3 pg_tuned vs pg_default; 4 each `mongo_opt_<variant>` vs mongo_opt |
| `median_a`, `median_a_lo/hi` (same for b) | Median and percentile bootstrap 95% CI (10,000 resamples, seed 20261127) |
| `ratio`, `ratio_lo/hi` | median(a) / median(b) and its bootstrap 95% CI (a and b resampled independently). Below 1 = a faster |
| `u`, `p` | Mann-Whitney U (for a), two-sided p (`scipy` `method="auto"`) |
| `p_holm`, `significant` | Holm-adjusted p within the family (over all stage × query tests); significant if `p_holm <= 0.05` |
| `cliffs_delta`, `magnitude` | P(a > b) − P(a < b); positive = a slower. negligible < 0.147 ≤ small < 0.33 ≤ medium < 0.474 ≤ large |
| `sessions_a/b`, `session_median_a/b`, `session_ratio` | Session medians (runs are not fully independent), the median of them, and their ratio |
| `gap_closed` | Family 2 only (H2): `yes` if the ratio CI includes 1.0 or lies below it, `no` if entirely above |
| `note` | prereg-v2 D3: a cell where one side has no successful measured run is listed but not tested ("not completed within 600 s" if it timed out); it does not count in Holm |

Implementation choices where the prereg is silent (not deviations): percentile bootstrap; each
CI starts its own generator with the seed and the samples are sorted first, so results do not
depend on row or comparison order; throughput (E3, E4) is not tested (prereg: mean and range).

Tests: `new/tests/test_stats.py` (synthetic data only; checks against brute force, `scipy`,
`statsmodels`, bootstrap coverage, and the full comparison on runner-format data).
