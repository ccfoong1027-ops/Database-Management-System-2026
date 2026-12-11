# Baseline run conditions

## Method

- Runner: `base/benchmark.py`, queries in `base/queries.py`. 15 runs per query, runs 1-2 excluded (13 used), mean and sample standard deviation (n-1), rows returned. Result sets are read fully (MongoDB cursors are lazy). Time covers execute plus fetching all rows (`time.perf_counter`).
- No secondary indexes; default settings. Each `.meta.json` records the server version, the PostgreSQL settings, the indexes found and the literal values used.
- The 15 runs of one query are consecutive; the six queries run in order select_test1 to select_test6.
- Timeout 600 s per run. A run that errors or times out is recorded in the CSV and stops that query; no raw file was deleted or edited.

## Machine and software

- Windows 11 Home laptop: Intel Core i5-12500H (12 cores, 16 threads), 23.7 GB RAM, WD NVMe SSD 477 GB; WSL2 limited by `.wslconfig` to memory 14 GB, 16 processors, swap 4 GB. Full details in `docs/machine_and_config.md`.
- Docker 29.9.3, Python 3.12.10, Faker 40.63.0 (data generation only), images `postgres:17.5` and `mongo:7.0.14`.
- Differences from the article's machine (Ryzen 5 2500U, 8 GB RAM, SATA SSD, native Windows 10): Linux containers in Docker on Windows, more RAM and threads, different CPU.

## Run conditions

- Date: 29 November 2026, about 22:25 to 23:31.
- Only one database container ran at a time, switched with `docker/switch.ps1` (pg-default, then mongo, and so on).
- Order of the run sets (from the file time stamps): pg s1 (22:24), mongo s1 (22:34), pg s2 (22:43), pg s3 (22:44), mongo s2 (22:47), mongo s3 (23:09). `docker/switch.ps1` stops the other database containers and starts the target one, so each database container was freshly started at the beginning of its run set (pg s1, mongo s1, pg s2 and s3, mongo s2 and s3). Stages run back to back on the same container (pg s2 then s3; mongo s2 then s3) were not restarted in between.
- Cache state: runs 1-2 of every query are excluded, so a warm cache is expected. The first run is visibly slower in the CSV files.
- Power state and power plan during the runs: not recorded.
- Unusual events during the runs: none recorded.

## Result files

`results/raw/baseline/`: one CSV and one `.meta.json` per database and stage, 12 files. Row counts match `query_check.py` (see `docs/data.md`).

## Timeouts (findings, not failures)

MongoDB select_test5 and select_test6 hit the 600 s limit on their first run at Stage II and Stage III (about 600,000 ms in the CSV), so they have no mean there. At Stage I they finished (select_test5 about 23,492 ms, select_test6 about 6,536 ms). Cause: the adapted pipelines use `$lookup` with no index, so MongoDB scans the foreign collection for each input document. The article's own select_test5 and select_test6 times for these queries are in the hundreds of milliseconds at Stage II, so its real queries cannot have been these pipelines. Decision: the timeout is kept as the result (`docs/prereg.md` section 10, D3).

## Open observations

- PostgreSQL select_test6 is slower at Stage I (about 203 ms) than at Stage II (about 123 ms). Explained by missing planner statistics: see the rerun below and `docs/discrepancies.md` row 9.

## Rerun, 1 December 2026 (separate variants, not the article-method baseline)

- PostgreSQL: the tables had never been analyzed when the 29 November baseline ran (`last_autoanalyze` empty). ANALYZE was run at 14:03 on 1 December and PostgreSQL was rerun with the same indexes (files `20261201-1403*`), reported as `results/processed/pg_after_analyze_*.csv`. The 29 November files remain the primary baseline until it is decided which PostgreSQL run is the baseline.
- MongoDB: select_test5 and select_test6 were rerun with two added indexes (`lk_email` on customers, `lk_productID` on products), files `20261201-135*`, reported as `results/processed/lookup_variant_*.csv`. The 29 November MongoDB files (no secondary indexes) are the article-method baseline.
- `base/tools/merge_baseline.py` created merged files `20261201-140152_mongo_s*.csv` that mix both configurations. They are kept as raw data and are not used in any table.
