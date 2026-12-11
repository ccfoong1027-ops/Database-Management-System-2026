# results/

| Folder | What is in it | Made by |
|---|---|---|
| `raw/<folder>/` | Every timing file exactly as written, with a `.meta.json` (code commit, settings, container, versions) next to it. **Never edited or deleted**, outliers and failed runs included. | the harness and experiment scripts |
| `processed/` | Summaries, statistics and hypothesis verdicts. Regenerated from `raw/` by `python -m new.analysis.run_all` (byte for byte; see `new/analysis/README.md`). | `new/analysis/`, `base/analyze_baseline.py` |
| `figures/` | Report figures (PNG 300 dpi + SVG) and tables, with draft captions in its README; `figures/baseline/` holds the reproduction's bar charts. | `new/analysis/figures.py`, `base/plot_baseline.py` |
| `plans/<config>/<stage>/` | Saved execution plans (`EXPLAIN (ANALYZE, BUFFERS)` / `explain("executionStats")`). | `new/harness/plans.py` |

## Index of `raw/`

Real = data used in the report. Smoke = short test run on small or test data (`t0`), kept as
evidence that the code was checked before the real run; never analysed for the report.
Dates are UTC; Malaysia time is UTC+8. Details of every run: `docs/experiment_log.md`.

| Folder | Kind | Contents | Date | Command |
|---|---|---|---|---|
| `baseline` | real (base) | Reproduction of the article's benchmark (own CSV/metadata schema); 1 Dec reruns kept as separate variants: PostgreSQL after `ANALYZE`, MongoDB select_test5/6 with lookup indexes, and merged MongoDB files used in no table (`docs/baseline_run_conditions.md`) | 29 Nov, 1 Dec | `base/benchmark.py`, `base/tools/merge_baseline.py` |
| `indexed` | real (base) | Indexed validation, article Section 6.5: Stage III select_test2/4 with and without the article's indexes (`docs/indexed_validation.md`) | 1 Dec | `base/indexed_validation.py` |
| `data_generation` | real (base) | Generator logs per stage, incl. the first run without change 7 (`*_old_dims.log`) | 29 Nov | `base/data/generate_data_v6_seeded.py` |
| `restore` | real | Logs of restoring the Stage I–III dumps and building PG-tuned and Mongo-optimised | 29 Nov | see top-level README, "Data" |
| `migration` | real | Migration logs with the 9 checks against PostgreSQL (t0, s1, s2, s3) | 28–29 Nov | `new.migrate.migrate_to_opt` |
| `index_order` | real (design) | Alternative Mongo-optimised index orders for select_test3/4 | 29 Nov | `new.design.compare_index_order` |
| `pg_diag` | real (diagnostic) | Why PG-tuned select_test5 was slower at s3 (serial plan) | 29 Nov | `new.design.explain_pg_tuned_slower` |
| `e1` | real | E1: 36 cells (4 configurations × 3 stages × 3 sessions), also the E2 and E5 data | 29 Nov | `new.experiments.e1` |
| `e1_repeat` | real | E1 sessions repeated because CV > 15% (prereg 7), 145 session-queries | 29 Nov | `new.experiments.e1 --repeat-high-cv` |
| `e3` | real | E3: 60 levels × 5 repetitions (concurrency) | 29–30 Nov | `new.experiments.e3` |
| `e4` | real | E4: 36 levels × 5 repetitions (read/write mix); one failed repetition kept as `*.restore_failed` | 30 Nov | `new.experiments.e4` |
| `e6` | real | E6: 90 cells (ablation, prereg-v3 D4) | 30 Nov | `new.experiments.e6` |
| `e7` | real | E7: log and outcomes of the 23 integrity cases | 30 Nov | `new.experiments.e7` |
| `e8` | real | E8: logs of the access matrix and the overhead run | 30 Nov | `new.experiments.e8 --access`, `--overhead` |
| `e8_auth`, `e8_noauth` | real | E8: Mongo-optimised timed with authentication on / off; `connections.csv` | 30 Nov | `new.experiments.e8 --overhead` |
| `smoke` | smoke | First runner test, four configurations on t0 | 28 Nov | `new.harness.runner` |
| `smoke_e1`, `smoke_e1_repeat` | smoke | E1 driver and repeat mode on t0 | 29 Nov | `new.experiments.e1 --exp smoke_e1 ...` |
| `smoke_e3`, `smoke_e3x` | smoke | E3 harness and driver | 28–29 Nov | `new.harness.concurrent`, `new.experiments.e3` |
| `smoke_e4`, `smoke_e4x`, `smoke_e4y` | smoke | E4 harness, driver, and the restore fix | 28–30 Nov | `new.harness.mixed`, `new.experiments.e4` |
| `smoke_e5` | smoke | CPU/memory monitor | 29 Nov | `new.harness.runner --monitor` |
| `smoke_e6` | smoke | E6 driver and variant check on t0 | 30 Nov | `new.experiments.e6 --exp smoke_e6 ...` |
| `smoke_e8`, `smoke_e8_auth`, `smoke_e8_noauth` | smoke | E8 overhead on t0 | 30 Nov | `new.experiments.e8 --overhead --exp smoke_e8 ...` |
| `demo_video`, `demo_e7` | demo | Runs made by `scripts/video_demo.ps1` while recording the explanatory video; git-ignored, never analysed (exist only on the recording machine) | — | `scripts/video_demo.ps1` |
| `smoke_br04` | smoke | Harness through the shared connect module | 30 Nov | `new.harness.runner`, `new.harness.mixed` |

`new/tests/test_layout.py` fails if a folder in `raw/` is missing from this index.
