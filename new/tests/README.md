# Tests (N09): run before any timed experiment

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
| `mongo_opt_schema_check.js` | Mongo-optimised indexes and plans on hand-written documents (N05) |
| `make_test_data.py`, `t0_literals.json` | Small seeded TEST data `ecom_t0`, and values that exist in it |

Before the equivalence test, record fingerprints once per configuration (each with its container
up): `python -m new.harness.equivalence --config <config> --stage <stage>`.

## Results on test data (28 Nov 2026)

- `EQ_STAGE=t0lit` (test values so all six queries return rows): **59 passed, 1 xfailed,
  1 skipped**. All four configurations return identical results (same rows, keys and totals)
  for all six queries, except the expected Mongo-baseline select_test3 difference (32 vs 33
  product-category pairs: the generator's separate category draw). The adapted Mongo-baseline
  select_test6 matches PostgreSQL exactly (17 orders, total 91,437.33).
- `EQ_STAGE=t0` (Table 3 values, mostly empty on test data): 50 passed, 1 skipped.
- Negative check: a copy with one wrong row count and one wrong key hash produced exactly
  2 failures.

## Statistics tests (28 Nov 2026)

`test_stats.py`: **39 passed** (synthetic data). Whole suite: `EQ_STAGE=t0lit` 98 passed,
1 xfailed, 1 skipped; default `t0` 99 passed, 1 skipped.

## E3/E4 harness tests (28 Nov 2026)

`test_load.py`: 20 passed. Whole suite (`t0`): **119 passed, 1 skipped**.

## Real data and E5 monitor (29 Nov 2026)

`EQ_STAGE=s1`, `s2`, `s3`: 50 passed, 1 xfailed each (Mongo-baseline select_test3).
Whole suite (`t0`): **126 passed, 1 skipped** (adds `test_monitor.py` and the D3 timeout test).
