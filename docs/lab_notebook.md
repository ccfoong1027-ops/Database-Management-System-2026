# Lab notebook (Tech New, Che Hui)

One dated entry per working day: what was done, what changed and why, what failed, open
questions. Never delete entries; add corrections as new entries.

## 2026-11-27

- Laptop set-up started. Checked hardware and installed tools.
- Created `%UserProfile%\.wslconfig` (memory 10 GB, 8 processors, 4 GB swap). The first
  attempt failed because the commands were typed in Command Prompt instead of PowerShell;
  redone in PowerShell.
- Docker Desktop: VMM = WSL 2 confirmed. `docker info` shows 8 CPUs, 10.4 GB.
- Pulled `postgres:17.5`, `mongo:7.0.14`, `alpine:3.20`; digests in `docs/environment.md`.

## 2026-11-28

- Chose Zenodo **version 1** (record 18084839) as the data source because the article cites
  it. Read `generate_data_v4.py`: no random seed, order dates end at the current date,
  counts fixed at Stage III with 200,000 reviews (Table 2 says 300,000), hard-coded
  credentials, slow customer lookup. Sent Shireen a data-generation guide with five fixes.
- Notes for the Mongo-optimised design (N05): both databases already store the order total
  (`customerOrder.totalAmount` and `orders.totalAmount`); MongoDB orders identify the
  customer by name and email, not by ID, and embed the shipping address city and country.
- Created the Python environment and installed `requirements.txt`.
- **Correction (data source):** the latest Zenodo Readme (record 18450184) says only the latest
  version reproduces the published results; earlier versions are preliminary. Switched from
  version 1 (`generate_data_v4.py`) to the latest (`generate_data_v6.py`); Shireen's guide updated
  (six fixes: the five before plus dropping the MongoDB `review` collection).
- Compared Table 3 of the article with the latest generator and schema: select_test5 (MongoDB)
  looks up `productID` but reviews store `product.productID`; select_test6 (MongoDB) filters on
  `paymentMethod.methodName` and `customer.address.country`, which do not exist (payment method is a
  string; orders only hold `shippingAddress.country`); select_test6 (SQL) joins `a.cityID`, which
  the `address` table does not have. The latest generator also picks product categories separately
  for PostgreSQL and MongoDB (affects select_test3). select_test4 sums unitPrice x quantity without
  discount, so it differs from the stored `totalAmount` (which subtracts discount).
- Set up this repository: layout, Docker compose file, README, NOTICE, environment record.
- Created `docker/.env` locally (generated passwords, git-ignored). First start of
  `pg-default` created volume `seg2102_pgdata`; `mongo` created `seg2102_mongodata`.
- `pg-default`, `pg-tuned` and `mongo` all start healthy through `switch.ps1`; only one runs
  at a time. Smoke test connects to both. Settings verified with `pg_settings` (every
  compose value shows source "command line") and WiredTiger cache = 2560 MB.
- Drafted `docs/prereg.md` (N02, N03 workloads and metrics, N18 statistics plan). Decisions:
  PG-tuned may also store the gross order total; select_test6 uses the customer's home country;
  "gap closed" = 95% bootstrap CI of the median ratio includes or lies below 1.0; 5 repetitions
  for E3/E4. Reviewed by Shireen and Bryan; tagged `prereg-v1`.
- N04: wrote `new/design/pg_tuned.md` and `pg_tuned_indexes.sql`. Tested on an empty copy of the
  authors' schema in `pg-tuned`: all 14 indexes, the `grosstotal` column and VACUUM ANALYZE run
  without errors, and a second run is also clean. The rewritten select_test4 and select_test6
  are valid SQL. **Confirmed** that the article's printed select_test6 fails on the published
  schema: `ERROR: column a.cityid does not exist`. Plans and index use still to be checked on
  real data after 3 Dec.
- N05: wrote `new/design/mongo_opt.md`, `mongo_opt_indexes.js`, `mongo_opt_queries.js`. Decision:
  build Mongo-optimised from PostgreSQL (baseline customers have no customerID, order items have
  no productID, and baseline categories differ from PostgreSQL's), so PG-default, PG-tuned and
  Mongo-optimised hold the same logical data. Mongo-baseline stays as generated.
- N05 test (`new/tests/mongo_opt_schema_check.js`, throwaway database `schema_check_opt`, dropped
  afterwards): all six queries return the expected rows; select_test1, 2 and 5 are covered
  (0 documents examined); select_test4 and 6 use their indexes; select_test6 needs no in-memory
  sort. WARN: on 9 sample products the planner chose the select_test2 brand index for
  select_test3; the intended index gives the same rows with hint(). Recheck with explain on real
  data after 3 Dec.
- N06: wrote `new/migrate/migrate_to_opt.py` (PostgreSQL -> Mongo-optimised). Made a small seeded
  test dataset `ecom_t0` in both databases with `new/tests/make_test_data.py` (TEST DATA ONLY,
  not the handover data). Migration of `ecom_t0` into `ecom_t0_opt`: all 9 checks match
  PostgreSQL; select_test4/5/6 row counts match the SQL (298, 352, 17). Logs in
  `results/raw/migration/`.
- Found: the authors' generator crashes on the Windows console (UnicodeEncodeError, Lithuanian
  "ė" in a print). Fix: `$env:PYTHONUTF8 = "1"` (or `python -X utf8`). Added to Shireen's guide.
  Note: `python -I` ignores PYTHONUTF8, so use `-X utf8` with `-I`.
- A first test run was cut off when `switch.ps1 mongo` was run in another window and stopped
  pg-default mid-run; rerun was clean.
- N08: wrote `new/harness/queries.py` (all four configurations), `runner.py`, `plans.py` and
  `new/analysis/summarise.py`. Built `ecom_t0_tuned` from `ecom_t0` with `pg_tuned_indexes.sql`:
  first run of the N04 script on real rows, `UPDATE 600`, and the sum of `grosstotal`
  (4,991,024.95) equals the migrated MongoDB sum.
- N08 smoke test on test data (5 runs, cold start, all four configurations): no failures, row
  counts agree across configurations, `--drop-os-cache` works on Docker Desktop, plans saved.
  Mongo-baseline select_test5 with the adapted `$lookup` returns the same 352 products as SQL.
  Test data only: the times are not results.
- N09: wrote `new/harness/equivalence.py` (result fingerprints: rows, key hash, total, order),
  `new/tests/test_harness.py`, `new/tests/test_equivalence.py`, `pytest.ini`. `queries.py` now
  builds the queries from a literal set (`build_queries`), so the test data can use values that
  exist in it (`new/tests/t0_literals.json`); experiments still use the Table 3 values.
- N09 results on test data: 59 passed, 1 xfailed (Mongo-baseline select_test3: 32 vs 33 pairs,
  the expected category mismatch, now confirmed on data), 1 skipped. All four configurations
  give identical rows for all six queries otherwise. A deliberately corrupted copy failed
  exactly the 2 planted checks.
- N18/N19 (evening): wrote `new/analysis/stats.py`, the statistics frozen in prereg section 8:
  Mann-Whitney U (two-sided, `scipy` `method="auto"`), Cliff's delta with the
  0.147/0.33/0.474 labels, percentile bootstrap 95% CI (10,000 resamples, seed 20261127) for
  each median and for the ratio of medians, Holm within each of the four families, session
  medians next to each test, and `gap_closed` for H2 (ratio CI includes 1.0 or lies below it).
  Output `results/processed/stats_<exp>.csv`; README `new/analysis/README.md`.
- Choices where the prereg is silent (not deviations): percentile bootstrap; the two samples of
  a ratio are resampled independently; every CI restarts the generator with the seed and sorts
  the sample first, so results do not depend on row order or comparison order (without the sort,
  shuffled raw rows would give a slightly different CI; a test checks this).
- `new/tests/test_stats.py` (synthetic data): 39 passed. One first-draft test failed because it
  expected a single sample's 95% CI to contain the true ratio (0.501 vs 0.5, which happens 5% of
  the time); changed to check the estimate, since coverage is tested separately (300 samples,
  within 90–99%). Whole suite: 99 passed, 1 skipped (`t0`); 98 passed, 1 xfailed, 1 skipped
  (`t0lit`).
- Ran `python -m new.analysis.stats smoke` on the 5-run smoke files to check the whole path:
  works, wrote `results/processed/stats_smoke.csv`. **Test data, 5 runs: not results.**
