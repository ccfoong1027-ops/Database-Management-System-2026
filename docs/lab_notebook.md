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
- N12/N13 harness (evening): wrote `new/harness/pools.py` (+ `config.yaml`), `load.py`,
  `concurrent.py` (E3), `mixed.py` + `writes.py` (E4) and `new/analysis/throughput.py`.
  Details in `new/harness/README.md`. Fixed `queries.py`: the MongoDB select_test4 dates were
  hard-coded, so pools could not move them; they now come from the literal set (identical for
  the Table 3 values).
- Interpretations where the prereg is not specific (not deviations): (1) a pool entry is one
  parameter set per query (only the data-selecting parameter varies, others stay at Table 3),
  each checked to return rows on PG-default in every stage; q2 has 17 and q5 5 distinct values
  on test data, so those pools hold all of them; (2) in E3 each client picks one of the six
  queries uniformly at random per operation (a mixed read stream per cell, so a cell is
  10 s + 60 s; per-query cells would take about 35 h); (3) the 10 s ramp-up = all clients start
  together and the first 10 s are discarded; operations that end after the window are `tail`,
  not counted; (4) an E4 "order" also decrements its items' stock in the same transaction
  (`new/design/mongo_opt.md` 6, applied to all four configurations); (5) E4 includes 100/0 as the
  in-experiment baseline (prereg section 4 lists 100/0 as a level); MongoDB E4 runs on `mongo-rs`
  for reads and writes.
- Changed during the smoke test: stock decrements first had a "not below 0" guard; on test data
  651 of 769 stock writes became no-ops within 7 s because the 20 pool products (stock 0–100)
  ran out. Removed the guard (the schema has no CHECK on stock) so every write does the same
  work; E4 undoes every change after each repetition anyway. The guarded file is kept.
- `rs.initiate` run once on the shared MongoDB volume (`rs0`, member `localhost:27017`,
  PRIMARY). The standalone `mongo` service still starts on the same volume.
- Smoke test on test data (`smoke_e3`, `smoke_e4`; short windows, 1 rep; one full 10 s + 60 s
  cell): all four configurations, 1–32 clients and 0/10/30% writes, 0 failed operations, every
  E4 repetition restored the data exactly. MongoDB transactions retried up to 17 times under
  write conflicts on the 20 hot products (PostgreSQL waits on row locks, 1 attempt). Host CPU
  63–75% from 4 clients up (clients share the laptop with the database; limitation for the
  report). **Test data: not results.**
- Tests: `new/tests/test_load.py` (20 tests, written by a Claude subagent and checked here) and
  the CSV-schema test now accepts the load-harness columns. Whole suite: 119 passed, 1 skipped.
- Report Section 4: wrote `docs/section4_outline.md`, mapping tracker tasks R44–R59 (Report tab)
  to the repo evidence, with what can be written now (R44–R46, R49–R51, R53–R55), what needs the
  data (R47 after the Lit Review articles, R48 from `docs/data.md`, R52, R56, R57) and what needs
  the runs (R58, R59). Che Hui writes the prose.

## 2026-11-29

- Shireen's Stage I–III data arrived early on branch `tech-base` (`docs/data.md`, seeded
  generator, check scripts, logs; dumps on Google Drive with SHA-256 hashes). Checked it:
  her seven generator changes match `docs/data.md` line by line; the dictionary customer lookup
  gives the same output because emails come from `fake.unique.email()`; counts match Table 2 and
  PostgreSQL = MongoDB; no secrets committed. Small fixes for her branch: generation logs are
  UTF-16 (PowerShell `>`), helper scripts sit at the repo root.
- Che Hui approved generator change 7 and the replacement literal values. Wrote prereg
  version 2 draft (section 10: D1 replacements New Angel / Cameroon / Cultural, Population, Role,
  select_test3 now 3 categories; D2 per-stage dimension sizes; open item: Stage III 300,000
  reviews vs 200,000 in the authors' code). `queries.py` now uses the D1 values (`LITERALS`),
  keeping `TABLE3_LITERALS`; `NOTICE.md` lists change 7. Tag `prereg-v2` not created yet: waits
  for Shireen's and Bryan's review of section 10. Tests: 120 passed, 1 skipped.
- Brought `main`'s README commit (e4b6088, AI-assistance section removed) into `tech-new` by
  fast-forward.
- Downloaded Shireen's dumps from the group Drive folder (public link in her `docs/data.md`) to
  `C:\seg2102\data_dumps\` (outside the repo). The folder holds 4 files, not the 6 listed:
  `mongo_ecom_s1.archive`, `pg_ecom_s1.dump`, `pg_ecom_s2.dump` and `zipfilee.zip` (279 MB),
  which contains all six dumps (extracted to `data_dumps\from_zip\`). **All six SHA-256 hashes
  match `docs/data.md` section 11**, and the three loose copies match too. File types:
  PostgreSQL custom dump v1.16 (pg_restore), gzip mongodump archives. Nothing restored yet.
- Restored all six verified dumps into `pg-default` (`pg_restore -j 4 --no-owner
  --no-privileges --exit-on-error`) and `mongo` (`mongorestore --gzip --nsInclude ecom_sN.*`)
  as `ecom_s1`–`ecom_s3`; none existed before. 0 errors, 0 failed documents; total time about
  1 min (log `results/raw/restore/restore_20261129.log`). New check `scripts/verify_restore.py`:
  **all 30 counts match `docs/data.md` section 4** (products, customers, orders, reviews, order
  items in both systems; countries, cities, streets, brands, categories in PostgreSQL). No
  ANALYZE run on PG-default (ANALYZE is a PG-tuned step in the prereg; autovacuum may still run).
- Built `ecom_s1..s3_tuned` (`CREATE DATABASE ... TEMPLATE ecom_sN`, then
  `pg_tuned_indexes.sql`, incl. `VACUUM (ANALYZE)`) and migrated `ecom_s1..s3_opt` with indexes:
  **all 9 migration checks match PostgreSQL at every stage** (logs `results/raw/migration/
  20261129-*.json`, `results/raw/restore/build_tuned_opt_20261129.log`). Under 2 min in total.
- New `new/harness/sizes.py`: storage and index sizes per stage (`results/processed/
  pg_index_sizes_sN.csv`, `mongo_index_sizes_sN.csv`). Totals (MB) s1 / s2 / s3: PG-default
  20.8 / 135.7 / 386.3; PG-tuned 24.1 / 171.5 / 496.1; Mongo-baseline 8.5 / 87.5 / 260.5;
  Mongo-optimised 9.0 / 106.3 / 315.4. Matches H4's prediction at every stage (Mongo-opt >
  Mongo-baseline, < PG-tuned). Mongo-baseline s1 is 8.5 MB here vs 12.2 MB in Shireen's
  record: a restored database is stored more compactly than one built by many single inserts.
- Plans saved for all configurations at s1–s3 (Mongo-baseline: s1 only). Mongo-optimised uses
  its intended index for all six queries at every stage; q1, q2 and q5 are covered (0 documents
  examined). PG-tuned uses its intended indexes; the first PG-tuned plans ran on a just-started
  container (cold cache), so they were re-run warm (files overwritten with the warm run).
  Watch in E1: PG-tuned select_test5 at s3 (single warm EXPLAIN about 230 ms vs PG-default
  about 120 ms). Single EXPLAIN runs are not timings.
- Equivalence on real data: **PG-tuned and Mongo-optimised give exactly the same rows, keys and
  totals as PG-default for all six queries at s1, s2 and s3.** Mongo-baseline at s1: all match
  except the expected select_test3 (327 vs 364 product-category pairs; xfail); select_test4/6
  have no IDs, so rows and totals are compared, and match. `pytest` EQ_STAGE=s1: 50 passed,
  1 xfailed; s2/s3: all pass except "Mongo-baseline not checked yet".
- **Problem:** Mongo-baseline at s1 took 46 s for plans + fingerprints, almost all in the two
  `$lookup` queries (select_test5, select_test6) that scan a whole collection per matching
  document with only `_id` indexes. Work grows roughly with the square of the size, so s2/s3
  are estimated at hours per run. Not run at s2/s3; needs a decision before E1 (see handover).
- Bug found and fixed in `pools.py`: write pools assumed the same customer/product IDs exist in
  every stage, but Stage I and II IDs start at 5001 / 100001 (Shireen regenerated those stages,
  so the serial counters continued; harmless for the data). Write pools are now drawn per stage
  (seed "20261127-<stage>"); read pools still must return rows at all three stages. Built:
  q1–q4, q6 20 sets each; q5 5 (only 5 thresholds exist). Tests updated: 120 passed, 1 skipped.
- **Decision (Che Hui): Mongo-baseline stays as defined (only `_id` indexes); every operation
  gets a 600 s time limit** instead. Written as prereg-v2 D3 (draft): PostgreSQL
  `statement_timeout`, MongoDB `timeoutMS`; a stopped run = `ok = 0`, error `TIMEOUT`; in single-
  client runs the rest of that query's runs in the session are skipped (listed in `.meta.json`);
  in E3/E4 an operation running at the end of the window is stopped there. Implemented in
  `runner.py` (`TIMEOUT_S`, `is_timeout`) and `load.py`. Checked: MongoDB Mongo-baseline
  select_test6 at s2 with a 5 s limit stopped after 5.0 s (`ExecutionTimeout`); PostgreSQL
  `pg_sleep(10)` with a 2 s limit stopped after 2.0 s (`QueryCanceled`), connection still usable.
- Equivalence for Mongo-baseline select_test5/6 at s2/s3 uses `equivalence.py --two-step`
  (no `$lookup`; new `method` column). Validated at s1 first: two-step fingerprints identical
  to the real queries (`results/processed/equivalence_s1_twostep_check.csv`). Result:
  **Mongo-baseline matches PG-default at s1–s3 for every query except the expected
  select_test3** (s2 613 vs 639, s3 1,963 vs 1,955 pairs). `pytest` with EQ_STAGE=s1, s2, s3:
  50 passed, 1 xfailed each. Whole suite: 121 passed, 1 skipped. N07 and N09 done.
- N05 last step: compared the alternative Mongo-optimised index orders (`new/design/
  compare_index_order.py`; method and decision rule written in its docstring before running:
  hint() each index, 5 warm-up + 30 alternating rounds per stage; switch only if at s3 the
  alternative is faster with the 95% bootstrap CI of the median ratio entirely below 1.0).
  Result (alternative / current, median ratio [95% CI]): select_test3 s1 1.11 [0.83, 1.34],
  s2 1.12 [0.82, 1.49], s3 1.11 [0.91, 1.29]; select_test4 s1 1.02 [0.89, 1.27], s2 1.14
  [1.003, 1.19], s3 1.04 [1.006, 1.10]. The alternatives examine about twice the index keys for
  the same documents and are never faster: **current orders kept**, alternative indexes dropped
  (6 indexes per stage, as designed). Same rows for both variants. Raw: `results/raw/
  index_order/`; summary `results/processed/index_order.csv`. Design tuning, not an experiment.
- N14 (E5): wrote `new/harness/monitor.py` (container CPU % and memory every second from the
  Docker stats stream, as `docker stats` computes them; ceiling 400% for 4 CPUs) and
  `new/analysis/resources.py`; `runner.py --monitor`, always on in E3/E4 (meta has the
  measured-window values). The analysis scripts now skip `*.resources.csv`. Two first versions
  failed in the smoke test and were replaced: a plain stream hung after `--cold` restarted the
  container (0 samples), and per-request polling only reached one sample per 2 s. Final:
  stream with a 3 s read timeout, reopened after a restart, and a 1.5 s wait in `stop()`.
  Checked: E3 4 clients → 10 samples in a 10 s window; single client `--cold` s2, 21 s with two
  restarts → 17 samples. `test_monitor.py` (5 tests); CSV-schema test now skips monitor files
  and the N05 index-order files. Suite: 126 passed, 1 skipped. Smoke files in
  `results/raw/smoke_e5/` are test runs, not results.
- Reviewed the prereg-v2 draft before freezing. One gap: D3 says a query with no successful
  run is reported as "not completed within 600 s", but `stats.py` dropped such cells silently.
  Fixed: such cells are now listed with a `note` and no test (p = NaN, so they do not count in
  Holm); new test. Suite: 127 passed, 1 skipped.
- **Tagged `prereg-v2`** (D1–D3) on Che Hui's instruction, before Shireen's and Bryan's review
  so that E1 can start; the header says so, and any change after their review goes into
  `prereg-v3`. No timed run has been made yet.
- N10: wrote `new/experiments/e1.py` (schedule, preflight, container switching, restartable;
  README `new/experiments/README.md`). Session order rule (prereg 7 "configuration order
  shuffled by the seed"): per session, `random.Random(20261127 + session)` shuffles the four
  configurations; each runs s1, s2, s3. No OS page-cache drop (prereg 7: restart only).
  Smoke test on `t0` (`results/raw/smoke_e1/`): preflight passed (127 tests, equivalence,
  mains power, 124 GB free), all four configurations ran with cold restarts, no errors;
  restart logic checked (done cells skipped; planted half file kept as `.incomplete`, cell
  re-run); summarise/stats/resources read the output correctly. Ready for the real E1.
- **E1 (N10) run**, 07:09–10:10 UTC (`new/experiments/e1.py`, log
  `results/raw/e1/*_e1_log.txt`, schedule `*_schedule.json`). Preflight passed (127 passed,
  1 skipped; equivalence s1–s3 50 passed, 1 xfailed each; mains power). All 36 cells completed,
  no runner failure, no `.incomplete` file. Mongo-baseline cells took 12/21/22 min (s1/s2/s3),
  all others under 1.5 min. **Timeouts (D3):** Mongo-baseline select_test5 and select_test6
  timed out in the cold run at s2 and s3 in all three sessions (12 events), so those 4 cells are
  reported as "not completed within 600 s" and not tested. Nothing else timed out.
  Raw: 110 files, 1.6 MB. Analysis: `summary_e1.csv`, `session_medians_e1.csv`,
  `stats_e1.csv`, `resources_e1.csv` in `results/processed/`.
  Results (ratio = median a / median b, 95% bootstrap CI; Holm within family):
  - Family 1 (Mongo-optimised vs Mongo-baseline): 14 cells tested, 13 significant, all in
    favour of Mongo-optimised. s1 ratios 0.57–0.82 for q1–q4 (q3 0.82 [0.75, 0.99] not
    significant after Holm, negligible), q5 0.001 and q6 0.002 (Mongo-baseline 15.3 s and
    4.2 s median at s1). s2 0.21–0.47, s3 0.11–0.49. The gain grows with the stage.
  - Family 2 (Mongo-optimised vs PG-tuned): 18 tested, 15 significant. PG-tuned is faster in
    most cells (ratios 1.3–4.4). Gap closed (CI covers or is below 1) only for q6 at s1
    (1.25 [0.96, 1.70]), s2 (0.81, Mongo-optimised faster) and s3 (0.58, faster), and q5 at s3
    (1.00 [0.92, 1.13]).
  - Family 3 (PG-tuned vs PG-default): 18 tested, 18 significant. PG-tuned faster in 14 cells
    (s2/s3 ratios down to 0.09); slower in 4: s1 q3 1.03 (small), s1 q5 1.27, s1 q6 1.41
    (small), s3 q5 1.29 (medium). To look into with plans before the write-up.
  - Resources (E5 data from the same runs; median over sessions of the per-cell mean, % of one
    core, ceiling 400): Mongo-baseline about 120% for 12–22 min per cell, memory peak 705 MB at
    s3; Mongo-optimised 46–64%, peak 612 MB; PG-tuned 13–69%, peak 140 MB; PG-default 22%,
    79%, 172% at s1/s2/s3 (highest mean at s3, peak 266%), peak 178 MB. See
    `resources_e1.csv`. Short cells have few samples (5–58), so these are indicative.
- **Why PG-tuned was slower than PG-default in 4 E1 cells** (diagnosis, not an experiment; no
  design changed): `new/design/explain_pg_tuned_slower.py`, warm cache, 5 warm-up + 30 rounds of
  the plain query (client latency) and `EXPLAIN (ANALYZE, BUFFERS)`. Raw:
  `results/raw/pg_diag/20261129-102322.csv` and `_log.txt`. Medians (latency / execution ms):
  - **s3 select_test5 (E1 ratio 1.29, medium): explained.** PG-default runs a parallel plan
    (Gather, 2 workers, seq scans): 122 / 96. PG-tuned's planner picks a **serial** plan with an
    index-only scan on `ix_review_lowrating_product` (0 heap fetches, 12 ms): 186 / 161. The
    index itself is fast; the time goes in the serial hash join and aggregate over 300,000
    products. Diagnostic variant with `parallel_setup_cost = parallel_tuple_cost = 0` (session
    only): same index, Gather with 2 workers, **106 / 78**, faster than PG-default. With
    `enable_indexonlyscan = off`: 218 / 214. So the slowdown is the lost parallelism, not the
    index: the planner's default parallel cost settings made the cheaper-looking serial plan win.
    E1 stays as measured (prereg-v2); the tuning design did not test parallel costs, which goes
    into the limitations. Changing PG-tuned now would need prereg-v3 and a re-run of PG-tuned.
  - **s1 select_test3, 5, 6 (ratios 1.03, 1.27, 1.41, all "small" effects): mostly noise at
    a few milliseconds.** Absolute differences are 0.06–1.7 ms. E1 session medians overlap
    (select_test6: PG-tuned 3.3 / 5.8 / 10.2 ms vs PG-default 11.0 / 3.7 / 3.1 ms). In the warm
    diagnosis PG-tuned was *faster* for select_test3 (2.8 vs 3.2 ms) and select_test6 (2.7 vs
    2.8 ms), with index plans (planning 0.34–0.42 vs 0.25–0.28 ms, more indexes to consider).
    select_test5 at s1 stayed slower on PG-tuned (8.2 vs 6.7 ms; execution 7.9 vs 5.8) although
    its index-only scan takes 1.4 ms with 0 heap fetches; the extra time is in the join and
    aggregate and is not explained further at this size.
- **Decision (Che Hui, 29 Nov):** E1 is reported as measured; PG-tuned is not re-tuned and no
  prereg-v3 is made for this. The lost parallel plan at s3 select_test5 is reported as a
  limitation (Section 4.6) and the diagnostic numbers (78 vs 96 ms execution) as an exploratory
  observation, outside the pre-registered tests, in the results/discussion; "include parallel
  cost settings in the tuning design" goes into future work.
- **Missed rule found before E3 (prereg section 7):** "A session whose coefficient of variation
  exceeds 15% for a query is repeated once; both sessions are kept and reported." `e1.py` did
  not apply it. Check on the E1 raw data (CV = SD (ddof=1) / mean of the measured ok runs of one
  query in one session): **145 of 204** session-query cells exceed 15% (median CV: Mongo-baseline
  0.16, PG-default 0.17, Mongo-optimised 0.30, PG-tuned 0.32). The 4 Mongo-baseline cells with
  no successful run (D3) have no CV and are not repeated. Che Hui decided: **follow the rule as
  written** (no deviation). Fixed **before running the repeats**:
  - Unit: each (configuration, stage, session, query) above 15% is run once more with the E1
    protocol (`runner.py --cold --monitor`, 1 cold + 5 warm-up + 30 measured), all affected
    queries of one (configuration, stage, session) in one runner call, in the E1 schedule order.
    Output in `results/raw/e1_repeat/` (same session numbers). One repeat only, whatever its CV.
  - **Primary analysis unchanged:** `stats_e1.csv` on the three original sessions (the
    pre-registered families and Holm sets).
  - **Sensitivity analysis:** each repeated session replaces its original session for that
    query, and `stats.py` is run again (`stats_e1_with_repeats.csv`). Reported: for every
    comparison, whether the direction, significance after Holm and `gap_closed` stay the same;
    and how many repeats are still above 15%.
  - Both sessions stay in the raw data and are reported; nothing is deleted.
- **E1 repeats run** 10:41–10:56 UTC (`e1.py --repeat-high-cv`, log `results/raw/e1_repeat/
  *_e1_log.txt`): preflight passed (129 passed, 1 skipped; equivalence s1–s3 50 + 1 xfail; mains
  power), 35 cells / 145 session-queries, no failure, no timeout. Analysis
  `new/analysis/repeats.py` (plan as fixed above): `results/processed/repeats_e1_cv.csv`,
  `stats_e1_with_repeats.csv`, `repeats_e1_check.csv`.
  - **CV:** 112 of the 145 repeats are still above 15% (median CV 0.31 original, 0.24 repeat).
    As expected, the 15% limit does not fit millisecond queries in Docker on WSL 2.
  - **Sensitivity (repeat replaces original):** same conclusion (direction, Holm significance,
    gap_closed) in **44 of 54** comparisons. Family 1 (Mongo-optimised vs Mongo-baseline): 17/18
    (s1 select_test2 0.75 -> 1.14, no longer significant). Family 3 (PG-tuned vs PG-default):
    18/18 significant, direction changes only in the three s1 cells already judged as noise
    (select_test3/5/6, now PG-tuned faster). Family 2 (Mongo-optimised vs PG-tuned): **12/18**;
    changed: s1 select_test1, 5, 6; s2 select_test5 (2.32 -> 0.91, gap now closed); s3
    select_test3 (1.38 -> 1.09, gap now closed) and s3 select_test5 (1.00 -> 0.64, now
    significant in favour of Mongo-optimised).
  - **Why:** session medians of the same configuration and query differ by up to a factor of
    about 2 between sessions (e.g. PG-tuned s2 select_test5: 34, 32, 65 ms original; 52, 73,
    37 ms repeat). Between-session variation is larger than the within-session spread, so the
    run-level tests (90 runs treated as independent) are too confident for the small
    differences. Robust in both analyses: all of family 1 except s1 select_test2; family 2
    select_test1–4 at s2 and s3 except s3 select_test3 (PG-tuned 2.5–4.4x faster); select_test6
    gap closed at every stage; family 3 at s2 and s3.
  - For the write-up: report the primary analysis and the sensitivity analysis side by side;
    claim only conclusions that hold in both, and use the session medians, not only run-level p
    values, for the select_test5 and Stage I comparisons. Limitation: three sessions on one
    laptop are few for between-session variation.
- N12: wrote `new/experiments/e3.py` (E3 driver: configuration order shuffled once with
  `random.Random(20261127)` -> mongo_opt, pg_tuned, mongo_base, pg_default; each s1–s3; clients
  1/4/8/16/32 ascending; 5 reps of 10 s + 60 s per level; E1 preflight; restartable) and
  `concurrent.py --first-rep`. Smoke test `results/raw/smoke_e3x/` (t0, test runs only): no
  failed operation; resume checked. Suite 130 passed, 1 skipped. Starting the real E3.
- E3 start attempts: 19:02 stopped by the preflight (laptop on battery); 19:24 stopped at the
  first container switch because Docker Desktop had been closed (mongo had exited with code
  255, an unclean stop). Docker restarted. Because the preflight equivalence test reads the
  saved fingerprints, not the live databases, Mongo-baseline and Mongo-optimised were
  re-fingerprinted live at s1–s3 (`equivalence.py`, `--two-step` for Mongo-baseline at s2/s3):
  every row count, key hash, value sum and order check is identical to the committed ones;
  `test_equivalence.py` 50 passed + 1 xfail per stage. (PG containers had stopped cleanly.)
  Both stopped starts' logs are kept in `results/raw/e3/`; no timed run was made.

## 2026-11-30

- E3 (N12) finished (started 29 Nov 19:27, finished 30 Nov 01:51 Malaysia time; commit
  8312f3a; log `results/raw/e3/20261129-112717_e3_log.txt`): 60 levels x 5 reps, all
  300 repetitions complete, no interrupted file, no client error. Every operation with
  `ok = 0` (3,177 of 1.82 million rows) is a prereg-v2 D3 stop at the window end, not a
  failure.
- Analysis bug found and fixed before reading any result into the report: `throughput.py`
  built repetitions from measured rows only, so the 29 Mongo-baseline repetitions in which no
  operation finished inside the 60 s window were left out (mean taken over the other
  repetitions, or the level missing). Now one file = one repetition, an empty repetition
  counts as 0 ops/s, `failed` excludes window-end stops, and a new `stopped` column counts
  them. Test added (`test_load.py`); suite 131 passed, 1 skipped. Raw files unchanged.
- Results (`results/processed/throughput_e3.csv`, `latency_e3.csv`, `resources_e3.csv`), peak
  mean throughput (ops/s, clients at peak):

  | Stage | PG-default | PG-tuned | Mongo-baseline | Mongo-optimised |
  |---|---|---|---|---|
  | s1 | 398 (4) | 555 (4) | 0.23 (4) | 489 (8) |
  | s2 | 33 (4) | 72 (4) | 0.47 (32) | 60 (8) |
  | s3 | 7.0 (1) | 24 (4) | 0.23 (32) | 22 (8) |

  - Throughput peaks at 4 (PostgreSQL) or 8 (Mongo-optimised) clients and then flattens or
    falls; container CPU reaches the 400% ceiling (4 CPUs) from 8 clients for every
    configuration (from 4 for Mongo-baseline and for PG-default at s2/s3), so beyond that
    more clients only add queueing (p95 grows roughly with the client count).
  - Mongo-baseline is blocked: each client in turn draws select_test5 or select_test6
    ($lookup), which runs past the window end, so almost every client ends the window stuck
    (stopped = clients x 5 at most levels); 0 ops/s at s1 32 clients, s2 1–4 clients and s3
    1–4 clients. Report it as "no usable throughput", not as a ranking among small numbers.
  - PG-default s3 falls from 7.0 ops/s at 1 client to about 3 at 8–32 clients.
  - Memory: Mongo-optimised about 1.9–2.5 GB (WiredTiger cache), Mongo-baseline 0.3–2.2 GB,
    PG-tuned 0.1–1.3 GB, PG-default 0.05–1.9 GB (container memory grows with clients).
  - Throughput is reported as mean and range of 5 reps with no test (prereg 8).
- N13: wrote `new/experiments/e4.py` (E4 driver, same order rule as E3: mongo_opt, pg_tuned,
  mongo_base, pg_default; s1–s3; write shares 0/10/30% ascending; 8 clients; 5 reps of
  10 s + 60 s; MongoDB on `mongo-rs`). Data safety: `mixed.py` already undoes each
  repetition's writes and stops if the fingerprint differs; the driver also checks after every
  level that all repetitions of a configuration and stage started from the same fingerprint,
  and it stops (does not resume) when a repetition was interrupted, since its writes may not
  have been undone. Tests `test_e4.py` (4); suite 135 passed, 1 skipped.
- E4 smoke test (`results/raw/smoke_e4x/`, t0, 2 reps, 2 s + 5 s, test runs only): 12 levels,
  every repetition restored (`restore_ok` true), data check OK after every level; the only
  `ok = 0` rows are window-end stops (Mongo-baseline $lookup). Overhead about 7 s per
  repetition; fingerprint at s3 0.1 s (PostgreSQL) and 0.9 s (MongoDB). Estimate for the real
  E4: 180 repetitions x about 80 s, about 4 h.
- E4 start 1 (06:57 UTC, 14:57 Malaysia): preflight passed (135 passed; equivalence s1–s3;
  mains power), then stopped at the first container switch because Docker Desktop had been
  closed; `mongo-rs` had exited with code 255 (unclean stop). No timed run was made (log
  `results/raw/e4/20261130-065721_e4_log.txt` kept). Docker restarted; Mongo-baseline and
  Mongo-optimised re-fingerprinted live on `mongo-rs` at s1–s3 (`equivalence.py --label
  recheck_sN`, `--two-step` for Mongo-baseline at s2/s3): all 36 fingerprints identical to
  `equivalence_s1..s3.csv` (files `equivalence_recheck_s1..s3.csv`). E4 restarted.
- E4 start 2 (07:01 UTC): levels 1–2 (mongo_opt s1, 0% and 10% writes) completed with data
  check OK; level 3 (30%) rep 1 measured normally but its restore left one order (5 items,
  18 units of stock) in `ecom_s1_opt` (`restore_ok` false), and `mixed.py` stopped as
  designed. Cause: an order transaction still committing at the window end was stopped by the
  client-side timeout (prereg-v2 D3); the server committed it but the client got a timeout,
  so the order was not in the undo list. Fixed the data by hand (deleted order
  1000030000666, added its 18 units back per product): fingerprint again 9000 / 48963 /
  247888, as before rep 1.
- Restore fix (`writes.py`, `mixed.py`; writes and measurement unchanged): before each
  repetition a snapshot of the 20 pool products' stock (the only products written) and, for
  PostgreSQL, the highest order id; afterwards the stocks are set back from the snapshot and
  every possibly inserted order is deleted (PostgreSQL: ids above the snapshot; MongoDB: the
  `_id`s each writer drew before the insert attempt, and for Mongo-optimised every `_id` from
  `MONGO_OPT_ID_BASE` up). New meta field `unconfirmed_order_attempts`. Checked on t0 for all
  four configurations with committed writes deliberately removed from the undo list: restored
  exactly every time; smoke `results/raw/smoke_e4y/` (30% writes) data check OK, with 2 and 3
  unconfirmed attempts cleaned up. Restore at s3 under 1 s. Suite 135 passed, 1 skipped.
- The interrupted repetition's files are kept as `*.restore_failed` (not analysed); the level
  is rerun from rep 1. Levels 1–2 are kept (their restore was verified by the fingerprint).
- E4 finished (start 3, 07:25–11:08 UTC, 15:25–19:08 Malaysia; log
  `results/raw/e4/20261130-072510_e4_log.txt`): 36 levels x 5 reps = 180 repetitions, every
  `restore_ok` true and data check OK after every level, no failed operations
  (`failed` = 0 everywhere; the only `ok = 0` rows are window-end stops, prereg-v2 D3).
  `unconfirmed_order_attempts`: 175 reps 0, 3 reps 1, 2 reps 2, all removed by the restore.
  Level time 6.3–7.0 min.
- E4 results (`throughput_e4.csv`, `latency_e4.csv`, `resources_e4.csv`,
  `write_latency_e4.csv`; new script `new/analysis/write_latency.py`). Mean ops/s at
  0 / 10 / 30% writes:
  - s1: PG-tuned 410 / 607 / 530, Mongo-opt 639 / 542 / 488, PG-default 187 / 264 / 440,
    Mongo-baseline 0.13 / 0.19 / 0.14.
  - s2: Mongo-opt 62 / 70 / 81, PG-tuned 36 / 39 / 52, PG-default 14 / 14 / 17,
    Mongo-baseline 0.01 / 0 / 0.
  - s3: Mongo-opt 24 / 25 / 28, PG-tuned 13 / 13 / 17, PG-default 3.1 / 4.4 / 4.5,
    Mongo-baseline 0.15 / 0.09 / 0.07.
  - Throughput rises with the write share at s2/s3 because a write is much cheaper than the
    average read (reads include the heavy q5/q6); this is a property of the mix, not a sign
    that writes speed up reads.
- H3 (write p95, all 5 reps; prereg: supported only if all 5 reps go the expected way):
  - Mongo-opt write p95 36–103 ms (s1), 48–68 ms (s2), 54–71 ms (s3); PG-tuned 61–70 / 105–121
    / 105–124 ms; PG-default 59–95 / 119–131 / 124–161 ms.
  - Mongo-opt vs Mongo-baseline: **not supported**. Mongo-opt is never higher (0 of 5 reps at
    s1 and s3). Caveat: Mongo-baseline completed only 1–3 writes per repetition (its 8 clients
    sit in the q5/q6 $lookup reads) and none at s2, so its write p95 rests on very few
    writes, and at s3 they queue behind the reads (p95 0.6–4.0 s).
  - Mongo-opt vs PG-tuned: they differ in every cell, but not in one direction: Mongo-opt is
    lower at s2 and s3 (0 of 5 reps higher, both write shares) and mixed at s1 (1/5 at 10%,
    4/5 at 30%).
- N15 E6 decision (Che Hui, 30 Nov): each variant times only the queries its optimisation serves
  (all six for the indexes and PG-tuned's settings); full PG-tuned and Mongo-optimised are
  re-timed inside E6 as the reference. Written as prereg D4 (E6 protocol, families 4a/4b) and
  frozen as tag `prereg-v3` before any E6 timing; the open reviews question is now "D5 if
  changed".
- E6 code: variants in `new/harness/queries.py` (`VARIANTS`, 8 variants; runner knows their
  database and container), driver `new/experiments/e6.py` (90 cells = 10 configurations x
  s1-s3 x 3 sessions, 333 cell-queries; E1 protocol). PG-tuned − indexes is a copy
  `ecom_sN_tuned_noidx` (14 indexes dropped, ANALYZE); Mongo-optimised − indexes hides the
  6 compound indexes only during its cell (`hideIndex`, unhidden in `finally` and on every
  switch to `mongo`; the runner's meta now marks hidden indexes). Tests `test_e6.py` (3) and
  one in `test_harness.py`; suite 139 passed, 1 skipped.
- E6 smoke test (`results/raw/smoke_e6/`, t0, 1 session, 3 runs + 1 warm-up): first try
  stopped in the variant check (a pymongo Database cannot be used as a truth value; fixed), second
  try: all 25 variant-queries return the same rows, keys and totals as the full configuration
  (`equivalence_smoke_e6.csv`), all 10 cells ran. Checked by hand: with the indexes hidden
  MongoDB uses COLLSCAN, after unhiding the index again; PG-tuned − settings ran with
  shared_buffers 128 MB and work_mem 4 MB; PG-tuned − indexes has 16 of PG-tuned's 30 indexes.
- E6 run (30 Nov 11:41–12:30 UTC, 19:41–20:30 Malaysia; log `results/raw/e6/20261130-114104_e6_log.txt`):
  preflight passed (139 tests; equivalence s1–s3; mains power; 128 GB free); variant check: all
  75 variant-queries (8 variants x their queries x s1–s3) return the same rows, keys and totals
  as the full configuration (`results/processed/equivalence_e6.csv`). 90/90 cells, no timeout,
  no failed run, no row-count warning. 47 min, far below the 2–3 h estimate: the `$lookup`
  variants use the `_id` index (point lookups), unlike Mongo-baseline's `$lookup` on an
  unindexed field, so none came near 600 s.
- E6 statistics (`new/analysis/stats.py`: new family 5 = PG-tuned variants vs PG-tuned, D4's 4b;
  a variant is compared only on the queries it timed; test added, 41 stats tests pass;
  `results/processed/stats_e6.csv`). 75 tests, 61 significant after Holm. Ratio = median(variant)
  / median(full), > 1 = the optimisation helps:
  - Mongo − extended reference (q6): 11.7x / 161x / 395x at s1 / s2 / s3 (4–5 ms -> 1.8 s at s3).
    The largest single effect.
  - Mongo − review summary (q5): 29.7x / 14.3x / 19.0x.
  - Mongo − computed total (q4): 2.4x / 1.8x / 1.9x. PG-tuned − stored total (q4): 1.6x / 2.1x /
    2.1x. The stored total is worth about 2x in both systems.
  - Mongo − covered projection: q5 5.3x / 5.0x / 6.6x (large); q1 2.1x / 1.9x / **0.63x** and q2
    1.5x (n.s.) / 3.2x / 1.15x: covering helps q5 clearly, q1/q2 mixed (q1 at s3 faster with
    whole documents).
  - Mongo − compound indexes: q1–q3 and q6 2–22x slower (grows with stage); q5 1.3–1.5x; **q4
    faster without its index** (0.85x at s2, 0.72x at s3; s1 n.s.): about half of all orders are
    in 2024, so the date-range index costs more than a collection scan.
  - PG-tuned − indexes: q1 1.2x / 4.5x / 11.3x, q2 2.4–5.2x, q3 1.3–2.8x, q6 1.3x (n.s.) / 1.6x /
    2.6x; q5 no effect (n.s. at all stages); **q4 faster without indexes** (0.87x s2, 0.85x s3),
    the same pattern as MongoDB.
  - PG-tuned − settings: mixed. q2/q3 at s2 and q6 at s2/s3 slower (1.2–1.7x), but **q4 and q5 at
    s3 faster with the article's settings** (0.79x, 0.62x). q5 matches the E1 diagnosis (the tuned
    settings lost the parallel plan at s3). Several cells n.s.
  - Note: a median ratio can be large while the runs overlap: covered q2 at s1 has ratio 1.53
    (CI 1.22–1.72) but Cliff's delta is negligible and Holm p 0.75 (ms-level noise at s1).
    Report the ratio CI, delta and Holm p together.
- Reference check: E6's full Mongo-opt and PG-tuned medians are the E6 day's; E1's numbers are
  not used in these comparisons (D4).
- N16 E7 (integrity, H5): case list I01–I23 with predictions per configuration, Mongo-optimised
  `$jsonSchema` validator (`new/design/mongo_opt_validator.json`, mirrors the PostgreSQL column
  types, NOT NULL columns and the one CHECK, rating 1–5) and `new/experiments/e7.py` committed
  **before** the run (`bc7a682`; table `new/design/e7_cases.md`). Mongo-optimised had no unique
  index on `customers.email` (PostgreSQL has UNIQUE); the E7 copy adds one as part of its
  integrity set-up. All tests on throw-away Stage I copies (`e7_s1_default`, `e7_s1_tuned`,
  `ecom_e7_s1`, `ecom_e7_s1_opt`; dropped and remade on every run); every existing Stage I
  document passes the validator.
- E7 run (30 Nov 12:48 UTC, under 1 min): **92 of 92 outcomes as predicted**
  (`results/processed/integrity_e7.csv`, raw `results/raw/e7/`):
  - Foreign keys (I01–I05): PostgreSQL rejects all five; both MongoDB models accept them.
    Deleting a customer left 5 orders, deleting a product 13 orders, pointing at nothing.
    (PostgreSQL's error for I04/I05 names the review foreign key: the customer and product
    also have reviews; either key blocks the delete.)
  - NOT NULL, types, CHECK, enumerations (I06–I13, I17–I18): PostgreSQL and Mongo-optimised
    with the validator reject all; Mongo-baseline accepts all (text price, text date, rating 6
    and 0, unknown payment method and status stored as given).
  - I11 stock 2.5: PostgreSQL silently rounds to 3 (assignment cast), Mongo-baseline stores
    2.5, only the validator rejects it.
  - I14–I16 (negative price, negative stock, quantity 0): accepted everywhere: the article's
    schema has no such rule, and the validator mirrors it.
  - Uniqueness (I19–I20): rejected by PostgreSQL and Mongo-optimised; Mongo-baseline accepts a
    duplicate email and a duplicate productID (plain field, not `_id`).
  - Atomicity (I21–I22): with a transaction all four roll back the first write; without one the
    first write stays in all four.
  - Staleness (I23): after a customer moves country, PostgreSQL and Mongo-baseline (lookup at
    query time) report the new country for 2 of 2 orders; Mongo-optimised's orders keep the old
    country (2 of 2 stale) until the application also updates the orders.
  - Checked afterwards: every accepted MongoDB write is stored and the rolled-back order is absent.
  - Limitation for the report: the validator exists only in the E7 copy; E1–E6 ran without it,
    so its write cost is not measured.
- N17 E8 (access control, H5): protocol written as prereg D5 and tagged `prereg-v4`, with the
  21-case access matrix and its predictions (`new/design/e8_cases.md`) and `new/experiments/e8.py`,
  committed before any E8 run (`e4ea161`). The MongoDB admin user (from `docker/.env`, role root)
  was created on the shared Mongo volume first (none existed); runner got `--container`.
- E8 access run (13:00 UTC, on throw-away copies `e8_s1` of PG-tuned and `ecom_e8_s1_opt` of
  Mongo-optimised; role passwords random per run, never stored). First try stopped in set-up
  (`CREATE ROLE ... PASSWORD $1`: DDL takes no parameters; fixed with a quoted literal) before
  any case ran. Second try: **42 of 42 outcomes as predicted** (`results/processed/access_e8.csv`):
  - analyst: reads orders, products and customer names/cities (PG column grant; MongoDB view
    `customers_public`); denied emails, insert, update, delete and create in both.
  - customer_service (Cameroon, 544 of 5,000 customers; 1,005 of 9,000 orders): PG RLS returns
    only Cameroon rows for the whole table (`filtered`), MongoDB denies the collection and gives
    the same rows through views. **Differences:** changing the phone of a customer elsewhere is
    filtered by PG RLS (0 rows) but allowed in MongoDB (update privilege covers the whole
    collection); changing an order's total is denied by PG (UPDATE granted on statusid only) but
    allowed in MongoDB (no field-level update rights).
  - admin: delete and create allowed in both. No credentials / wrong password: denied in both
    (PG "no password supplied" / "password authentication failed"; MongoDB codes 13 / 18).
  - Checked by hand: the analyst's MongoDB `create` is refused by the command itself (code 13),
    not only by pymongo's `listCollections` check.
- E8 authentication overhead (13:01–13:09 UTC; smoke on t0 first, `smoke_e8_*`): 18 cells, no
  failures (`results/raw/e8_noauth`, `e8_auth`; analysis `new/analysis/auth_overhead.py`,
  `stats_e8.csv`, `connections_e8.csv`). Auth-on runs confirmed on `mongo-auth` with `--auth`.
  - Queries: no systematic cost. 8 of 18 (stage, query) tests significant after Holm, in both
    directions (5 faster, 3 slower with auth on; ratios 0.75–1.25); the rest n.s. Authentication
    happens once per connection, and the harness keeps one connection per session.
  - New connections (connect, authenticate, first query): median 46.3 ms on vs 37.7 ms off,
    ratio 1.23 (CI 1.13–1.43), large delta: about 8.5 ms per new connection (SCRAM handshake).
    Matters only for applications that open many short connections without a pool.
- N11 E2 (scalability, Stages I–III) **method, written before computing** (30 Nov). No new timed
  runs: E1 timed all four configurations at s1–s3 with the protocol E2 needs (prereg 7); the
  prereg has no hypothesis for E2, so it is descriptive (no significance test). Optional s4 not
  attempted (decision on it by 8 Dec, prereg 7).
  - Data: E1 main runs (`results/raw/e1`), measured successful warm runs, as in `stats_e1.csv`.
  - Data size: total rows of all PostgreSQL tables per stage (counted 30 Nov): s1 122,478;
    s2 1,354,075; s3 4,056,277 (s3/s1 = 33.1x). Tables grow unevenly (customers 60x, orders
    33x, order items 34x, reviews only 10x, products 60x), so the main table of each query is
    listed next to its result.
  - Per (configuration, query): median latency at each stage with bootstrap 95% CI; growth
    ratios s2/s1 and s3/s1 with bootstrap CI (`stats.bootstrap_ratio_ci`, seed 20261127,
    10,000 resamples); scaling exponent k = ln(s3/s1 latency ratio) / ln(33.1), with CI from the
    ratio CI; k < 1 grows slower than the data, k ≈ 1 in step, k > 1 faster. Label: CI of k
    entirely below 1 = sublinear, entirely above 1 = superlinear, otherwise "about linear".
  - Cells with no successful run (Mongo-baseline q5/q6 at s2/s3, > 600 s, prereg-v2 D3):
    reported as "> 600 s", with k as a lower bound from 600 s.
- E2 results (`new/analysis/scaling.py`, `results/processed/scaling_e2.csv`; tests
  `test_scaling.py`). Data grow 33.1x from s1 to s3; exponent k = how latency grows relative
  to that (1 = in step). Result sizes also grow (rows returned s1 -> s3: q1 8x, q2 56x, q3 5x,
  q4 33x, q5 22x, q6 1.6x), which drives most of the q4/q5 growth.
  - **q4 grows in step with the data in every configuration** (it returns about half of all 2024
    orders): k = 0.97 PG-default, 0.93 PG-tuned, 1.03 Mongo-optimised (all about linear or just
    below), 1.07 Mongo-baseline (superlinear, CI 1.04–1.11).
  - **Indexed lookups barely grow:** Mongo-optimised q6 k = 0.04 (7.5 -> 8.5 ms) and q3 0.26;
    PG-tuned q1 0.15 (1.5 -> 2.5 ms) and q6 0.26. Without the query-matched indexes the same
    queries grow much more: PG-default q1 0.65, q6 0.71; Mongo-baseline q1–q3 0.80–0.91.
  - Everything else is sublinear (k 0.37–0.81), i.e. grows slower than the data.
  - **Mongo-baseline q5/q6:** median 15.3 s and 4.2 s at s1, > 600 s at s2/s3: k >= 1.05 and
    >= 1.42 (lower bounds), i.e. at least in step with the data and for q6 clearly faster than it,
    consistent with `$lookup` scanning a whole collection per document (prereg-v2 D3).
  - Fixed on the way: `test_harness.test_runner_csv_schema` failed on E8's
    `results/raw/e8_auth/connections.csv` (own schema, pushed in `f52228e` without running the full
    suite); the test now skips that file like the other non-runner files. Suite 148 passed, 1 skipped.
- N20 figures (`new/analysis/figures.py`, output `results/figures/`, captions in its README):
  7 figures (PNG 300 dpi + SVG, 16 cm wide) and `tables.md` (E7, E8 access, E8 connection cost).
  Planned figures 1 (E1 per stage) and 3 (E2 vs size) merged into one (same medians; tracker:
  no redundant charts); E8 connection cost became Table C instead of a chart. Palette: categorical
  slots 1–4 of the reference palette, validated (adjacent CVD ΔE 9.1, normal-vision 22.9; two
  colours below 3:1 on white, so every series also has its own marker or hatch and a legend).
  Each figure viewed and fixed: timeouts drawn as open markers at the 600 s limit, plain log
  tick labels, legends moved off the data, tilted bar labels, "no operation finished" markers
  placed below every real value. Tests `test_figures.py` (2); suite 150 passed, 1 skipped.
- N19 statistics (30 Nov): all experiment statistics already existed (E1 families 1–3 + repeats
  sensitivity, E2 scaling, E3/E4 mean and range as the prereg says (no test), E6, E8); added
  `new/analysis/hypotheses.py`, which applies each prereg section-3 rule
  (`results/processed/hypotheses.md` / `.csv`), `write_latency_e4_reps.csv` (per-repetition H3
  values) and `new/analysis/run_all.py`. Verdicts:
  - **H1** supported for select_test4 at s2 and s3 (opt 0.47x / 0.49x of baseline, Holm p ~1e-30,
    also with m = 6); select_test5/6 at s2/s3 **not testable** (Mongo-baseline never finished
    within 600 s, D3; Mongo-optimised medians 8.5–179 ms, i.e. at least 3,000x faster). Holm here
    runs over H1's own tests as prereg 3 says, not over all of family 1.
  - **H2** gap closed in 4 of 18 cells (select_test6 at s1–s3, select_test5 at s3); gap remains
    in 14, including select_test4 at every stage (expected closed). Two cells change with the E1
    repeats (select_test3 s3, select_test5 s2: remains -> closed): reported as not robust.
  - **H3** (a) not supported (Mongo-optimised never above baseline; 2 cells not testable at s2);
    (b) supported at s2 and s3 (Mongo-optimised write p95 always below PG-tuned, about 60 vs
    110 ms), not at s1 (1/5 and 4/5 repetitions).
  - **H4** supported at s1–s3 (baseline 8.5 / 87.5 / 260.5 < optimised 9.0 / 106.3 / 315.4 <
    PG-tuned 16.0 / 163.5 / 488.1 MB).
  - **H5** supported (E7 92/92, E8 42/42).
  - Reproducibility: `run_all` re-ran every analysis from `results/raw/`; all committed processed
    CSVs and PNGs came out byte-identical. SVGs differed only by their date and random ids; now
    fixed (`svg.hashsalt`, no date), identical across runs. Suite 152 passed, 1 skipped.
- N14 E5 finished (30 Nov): the CPU/RAM data (sampled every second in E1, E3, E4) and the sizes
  were collected earlier but never summarised. New `new/analysis/resources_summary.py`
  (`resources_summary_e5.csv`, `storage_cost_e5.csv`, in `run_all`), figure 8
  (`fig8_e3_cpu_memory`) and Tables D–E in `results/figures/tables.md`.
  - Storage cost of the optimisations at s3: PG-tuned +109.6 MB over PG-default (14 indexes 82.0 MB;
    stored total <= 22.5 MB, an upper bound: the one-off UPDATE left dead row versions);
    Mongo-optimised +55.0 MB over Mongo-baseline (6 compound indexes 52.9 MB; document changes
    only +2.7 MB, compressed). The optimisations cost mostly indexes in both systems.
  - CPU: every configuration reaches the 4-CPU ceiling (~390–400 %) from 8 clients (E3, E4); at
    1 client Mongo-optimised and PG-tuned use the least (64–88 % at s3), PG-default the most (172 %).
    E4 Stage I with 30 % writes: PG-tuned 227 %, PG-default 322 % (waiting on commits/fsync).
  - Memory stays below 2.6 GB of the 6 GB limit everywhere; Mongo-optimised's container holds
    ~1.9–2.5 GB in E3 even at 1 client (WiredTiger cache, warmed by earlier runs in the same
    container), so container memory is reported as observed, not as a per-query cost.
  - `run_all` re-run: all earlier committed outputs unchanged. Suite 152 passed, 1 skipped.
- N08 / BR04 (30 Nov, at Che Hui's request): Shireen's `tech-base` merged into `tech-new`
  (merge commit `d1d6be3`; no conflicts, her branch only adds files: BR04 `base/common/connect.py`,
  her generators, baseline benchmark, `docs/data.md`, results). The harness now uses her module:
  `runner.py` imports `pg_dsn` and `mongo_uri` from `base.common.connect` (re-exported, so
  `pools.py`, `sizes.py`, `e8.py` follow), its own `pg_dsn` and `.env` loading removed;
  `load.py`, `sizes.py`, `migrate_to_opt.py` and `compare_index_order.py` take the MongoDB address
  from her `mongo_uri()` (`MONGO_URI` still overrides it, as E8 needs); E8 keeps its own URI helper
  for the per-run test users. Her `mongo_uri()` ends in "/", so `load.py` trims it before adding
  `?directConnection=true`. Strings are identical to before, so no earlier result is affected.
  Tests: two harness tests scanned her `results/raw/baseline` files (own schema) and failed; her
  folders are now exempt from the harness column/provenance rules but still checked for secrets
  (none). Suite 152 passed, 1 skipped. Live check through her module (`results/raw/smoke_br04/`,
  t0): PG-tuned and Mongo-optimised single-client rows 352 / 4 as in the equivalence checks; E4-style
  run on `mongo-rs`, 0 failed, restore OK. (Docker Desktop had been closed; restarted.)
- N21 + N22 (30 Nov): layout and README.
  - Top-level `README.md` rewritten: status, layout (incl. Shireen's four root helper scripts,
    left in place: they are hers, moving them needs her OK), requirements, set-up, data (restore
    our dumps or regenerate), building PG-tuned / Mongo-optimised / pools, equivalence and tests,
    every experiment command with our run times, `run_all` and the expected outputs.
  - `results/README.md`: index of all 28 `results/raw/` folders (real vs smoke, date, command);
    raw folders not moved (the notebook and metadata refer to these paths). Empty root
    `figures/` removed (figures live in `results/figures/`). `new/README.md` and
    `new/experiments/README.md` brought up to date (E7, E8, statuses).
  - `python -m new.experiments.e8 --create-admin` added (the MongoDB admin user E8 needs had been
    created by hand); tried: idempotent.
  - New `new/tests/test_layout.py` (4 tests): every raw folder indexed, every figure captioned, no
    `.env` / dump / > 50 MB file tracked, every `python -m` command in the README points at an
    existing module. Suite 156 passed, 1 skipped.
  - README commands tried for real: PostgreSQL `pg_restore` and `mongorestore` of the Stage I dumps
    into throw-away databases (9,000 orders each, then dropped; real data untouched); PG-tuned
    build in PowerShell exactly as written into a throw-away database (14 indexes, dropped).
    `pg_tuned_indexes.sql` is plain ASCII, so PowerShell 5.1 piping cannot alter it. Corrected a
    first-draft claim: only E1, E3, E4 and E6 run the preflight tests (E8 `--overhead` checks power).
- N21 follow-up (30 Nov, Che Hui's decision): Shireen's four root helper scripts moved to
  `base/tools/` (`git mv`, history kept). Only their run instruction changed (now
  `python base/tools/<name>.py`, still from the repo root, so their relative paths `docker/.env`
  and `base/data/...` keep working). README layout and `base/README.md` updated; the docs that name
  them (`docs/data.md`, `docs/baseline_run_conditions.md`, frozen `docs/prereg.md`) use file names
  only and stay correct. Check: `python base/tools/find_values.py` gives select_test3 rows
  364 / 639 / 1,955 as in `docs/data.md`. Suite 156 passed, 1 skipped. **Tell Shireen** (her files).
- N23 video (30 Nov): **paused** by Che Hui. The brief only lists an "explanatory video" as an
  example of supplementary material ("such as"), with no length or format rule; whether it is
  mandatory is already an open question for the lecturer in the group handover. Prepared and
  kept for later: `scripts/video_demo.ps1` (on-camera demo with pauses: tests, select_test6 at
  Stage I Mongo-baseline vs Mongo-optimised (4,393 ms vs 2.8 ms, 257 rows each), E7 on
  throw-away copies, verdicts and two figures), git-ignored demo output folders, index row in
  `results/README.md`. Steps 1–2 timed (2 s, 30 s); step 3 timing interrupted. No script or
  storyboard written yet. Resume after the lecturer answers.
- N24 check (30 Nov), part 1 (scan; nothing changed):
  - Secrets: the real PG and MongoDB admin passwords from `docker/.env` occur in none of the 78
    commits on any branch (searched without printing them); `docker/.env` was never committed;
    no token or key patterns (ghp_, AKIA, private keys) tracked.
  - Private data: no local user name or Windows path in tracked files; none of the 795 raw
    metadata files contains the computer name or Windows user; no personal e-mail addresses in
    files (the generated customers' e-mails are Faker addresses on example domains). Commit
    metadata does carry the team's personal Gmail addresses (normal on GitHub; public once the
    repository is public).
  - Third-party: the only third-party file tracked is the authors' `generate_data_v6.py` (CC BY
    4.0), attributed with all seven changes in `NOTICE.md`; article and Zenodo cited in README and
    NOTICE; no PDFs, Office files, dumps or archives tracked.
  - Open: **no LICENSE file** (needs a group choice); the group Drive link in `docs/data.md`
    (section 11) becomes public with the repository; `docs/data.md` still has two stale TODOs
    (change 7 and the replacement values were approved on 29 Nov, prereg-v2 D1/D2).
- N24 part 2 (30 Nov): Che Hui chose MIT for the group's code. `LICENSE` added (copyright Bryan,
  Shireen and Che Hui), with a scope note: reused authors' material stays CC BY 4.0 per
  `NOTICE.md`; README has a Licence section, NOTICE points to it; `test_layout.py` checks both.
  Suite 157 passed, 1 skipped. Left for others: Drive folder sharing (group), the two stale TODOs
  in `docs/data.md` (Shireen).
- N26 (30 Nov): `docs/results_handover.md` for Shireen (Section 5): where every result is, the
  configuration table, the numbers to quote per experiment with source files, a suggested order
  for R63, surprises, limitations and a "do not claim" list (incl. keeping her reproduction and
  E1 in separate tables: different protocols). Checked against the processed results. To refresh
  at the freeze (17 Dec) only if something changes (e.g. Stage IV).
- Also for Che Hui (not in the repository): a private 11-page guide for Bryan
  (`C:\seg2102\report\Bryan_Project_Guide.pdf`) explaining the project in plain English and his
  tasks step by step (literature review R30–R37, Introduction R20–R26, references R84–R86, IEEE
  layout R88–R91). It covers part of N27 (briefing Bryan).
