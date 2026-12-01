# Tests: run before any timed experiment

```powershell
# repo root, venv active
python -m pytest -q                       # harness tests + equivalence for EQ_STAGE (default t0)
$env:EQ_STAGE = "s1"; python -m pytest -q new/tests/test_equivalence.py
```

| File | What it checks |
|---|---|
| `test_harness.py` | All four configurations define all six queries; SQL uses the Table 3 values; select_test6 uses the corrected join; PG-tuned differs from PG-default only in select_test4; database names; percentiles = numpy linear; summaries use only measured, successful runs and count failures; sample SD; session medians; every raw CSV has the agreed columns (runner or load-harness set) and keeps error text for failures; every `.meta.json` has the git commit, seed, literals, container and server version, and no password |
| `test_equivalence.py` | Reads `results/processed/equivalence_<EQ_STAGE>.csv` and compares PG-tuned, Mongo-baseline and Mongo-optimised with PG-default: row count, SHA-256 of the sorted result keys, sum of order totals, select_test6 sorted newest first, no query errors, no empty results on real data. Known differences are `xfail` with the reason |
| `test_stats.py` | Statistics module (prereg section 8) on synthetic data: constants (seed, 10,000 resamples, thresholds); Cliff's delta vs brute force with ties and vs U; magnitude boundaries; Mann-Whitney U vs `scipy`, type I error near 5%; Holm vs hand example and `statsmodels`, NaN handling; bootstrap reproducibility and ~95% coverage; ratio CI; full comparison: only measured ok runs, family pairs and direction, Holm within family only, H2 `gap_closed`, ablation family 4, row-order independence |
| `test_load.py` | E3/E4 harness without a database: CSV columns; operation choice (alignment of random streams, write share, query mix, seeds); order drawing rules; pool order of customers; undo log; pool-built queries (incl. MongoDB q4 dates from the pool); one-year windows; pool file round trip; throughput and latency summaries count only measured, successful operations; CLI defaults (1/4/8/16/32 clients, 5 reps, 10 s + 60 s; E4 8 clients, 0/10/30%) |
| `test_monitor.py` | E5 monitor without Docker: CPU % like the docker CLI, first sample skipped, memory excludes inactive file cache, summaries, measured-window cut |
| `test_e1.py`, `test_e4.py`, `test_e6.py` | Experiment schedules (seeded order, sizes), restart bookkeeping, E4 data checks, E6 variant bookkeeping |
| `test_e7.py`, `test_e8.py` | E7/E8 case lists complete, predictions well-formed, validator file and case tables match the code |
| `test_scaling.py`, `test_hypotheses.py`, `test_figures.py` | E2 exponents and timeout bounds; H1–H5 verdict rules; every figure and table builds |
| `test_layout.py` | Every raw-results folder indexed, every figure captioned, no secrets or dumps tracked, README commands point at existing modules, licence and notice present |
| `mongo_opt_schema_check.js` | Mongo-optimised indexes and plans on hand-written documents |
| `make_test_data.py`, `t0_literals.json` | Small seeded TEST data `ecom_t0`, and values that exist in it |

Before the equivalence test, record fingerprints once per configuration (each with its container
up): `python -m new.harness.equivalence --config <config> --stage <stage>`.

## Current results

Whole suite on the test database (`EQ_STAGE=t0`): 158 tests, 157 passed, 1 skipped (the
equivalence test needs values that exist in the data). On the real data, `EQ_STAGE=s1`, `s2`
and `s3` each give 50 passed and 1 expected failure (Mongo-baseline select_test3: the generator
draws product categories separately for the two systems).
