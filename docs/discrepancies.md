# Discrepancies between the article and this reproduction (tracker B28)

Prepared by Shireen. Drafted with an AI assistant (Claude); include in the group's AI assistance disclosure.
Each row says what was measured and whether the cause is **evidence** (shown by our data) or **hypothesis** (plausible, not tested). Numbers are from `results/processed/baseline_comparison.csv`, `baseline_stats.csv` and `docs/data.md`.

| # | Difference | Our numbers | Possible cause | Status |
|---|---|---|---|---|
| 1 | Absolute times are mostly lower than the article's | Stage III, our mean over the article's: PostgreSQL select_test1 44.5/117.97 ms (0.38), select_test4 1,096.9/3,586.9 (0.31); MongoDB select_test1 169.3/488.6 (0.35), select_test4 2,743.7/5,747.1 (0.48) | Newer, faster hardware (i5-12500H, 12 cores, 23.7 GB RAM against Ryzen 5 2500U, 4 cores, 8 GB) | Hypothesis, not isolated |
| 2 | At Stage I two PostgreSQL queries are slower than the article's | select_test1 4.47 against 3.55 ms; select_test2 2.76 against 2.04 ms | Fixed per-query overhead of a Docker container at very small result sizes; different data values | Hypothesis |
| 3 | Operating system and deployment differ | Linux containers in Docker on Windows 11 (4 CPUs, 6 GB each) against a native Windows 10 install | Different I/O path and CPU limits | Hypothesis, not isolated |
| 4 | Ratios (MongoDB mean over PostgreSQL mean) differ | Stage III ours against article: select_test1 3.81/4.14, select_test2 6.14/15.11, select_test3 7.58/5.73, select_test4 2.50/1.60 | Hardware, data values, and different query literals | Hypothesis |
| 5 | The direction of the main finding is the same | PostgreSQL faster on select_test1-4 at all three stages, paired and Welch tests p < 0.001 | n/a | Evidence (`baseline_stats.csv`) |
| 6 | Row counts differ from Table 4 | For example select_test2: 31, 583, 1,729 against 123, 2,228, 6,011; select_test5 at Stage III 98,743 against 70,070 | Same generator, different random data (seed 20261127); replaced literal values; the article's data may use about 200,000 reviews at Stage III (unverified) | Evidence for the data differences; hypothesis for select_test5 |
| 7 | Literal values had to be replaced | Port John -> New Angel; Estonia -> Cameroon; five categories -> Cultural, Population, Role | The values do not occur in the regenerated data | Evidence (`docs/data.md` section 8) |
| 8 | MongoDB select_test5 and select_test6 time out at Stages II and III | 600 s limit reached on the first run; at Stage I they take 23,492 ms and 6,536 ms against 66 ms and 18 ms in the article | The adapted $lookup pipelines have no index; the article's reported times cannot come from the printed pipelines; with two lookup indexes (rerun, 1 December) select_test5 takes 365, 1,312 and 3,711 ms and select_test6 89, 954 and 2,727 ms at Stages I-III | Evidence (CSV files); the cause in the article's own run is unknown |
| 9 | PostgreSQL select_test6 is far slower than the article's at Stage I | 203.01 against 18.31 ms; also slower at Stage I than at Stage II (123.41 ms) | The corrected join through address, street, city and country; at Stage I the planner estimated 1 street for the chosen country but 27 matched, and chose a nested loop that re-reads customerorder 27 times (63,261 customer and address lookups, 248 ms under EXPLAIN ANALYZE); at Stage II it chose a hash join with one scan of customerorder (24,938 lookups, 149 ms) | Evidence (plans); after ANALYZE (run on 1 December at 14:03; the tables had never been analyzed before) the same query uses a hash join and takes 5.9 ms under EXPLAIN ANALYZE at Stage I and 65 ms at Stage II |
| 10 | DBMS versions and settings | Same versions (PostgreSQL 17.5, MongoDB 7.0.14), default settings; MongoDB cache is the default for a 6 GB container | Not a cause of the differences in 1-4 | Evidence (`docs/dbms_config.md`) |
| 11 | Timing method | The article gives no script. We time execute plus fetching all rows with `perf_counter`, 15 runs, runs 1-2 excluded, sample standard deviation | A different timing method changes absolute times | Assumption, stated |
| 12 | Cache state | Each database container was freshly started at the start of its run set; runs 1-2 excluded; the first run is visibly slower in the CSV files | Cold or warm cache affects the first runs only | Evidence (CSV files) |
| 13 | Storage | PostgreSQL within about 4% of the article; MongoDB 32% smaller at Stage III (article about 33%); Stage I MongoDB 12.23 MB against 5.06 MB | Stage I MongoDB difference not explained | Open |

Statement for the report: absolute timings are not comparable with the article's because machine, operating system, deployment and data differ. The comparison is of direction and ratios, and where a result could not be reproduced (rows 8 and 9) this is reported as a finding and not adjusted.



