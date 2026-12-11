# Results for Section 5: index with captions

| ID | Item | Source file | Caption |
|---|---|---|---|
| R1 | Row counts against Table 4 | `docs/data.md` section 9 | Number of rows returned by the six queries on PostgreSQL and MongoDB at Stages I-III, next to the article's Table 4. Replacement literal values were used for select_test1, 3 and 6. |
| R2 | Database sizes against Section 6.1 | `docs/data.md` section 6 | Total PostgreSQL size and MongoDB dataSize, storageSize, indexSize and totalSize in MB, next to the article's values. |
| R3 | Means and standard deviations | `results/processed/baseline_summary.csv` | Mean execution time and sample standard deviation (13 runs after excluding 2) for every query, database and stage. |
| R4 | Ratios and statistics | `results/processed/baseline_stats.csv` | MongoDB over PostgreSQL mean time per query and stage (Table 5 style), with paired t-tests, Cohen's d and Welch tests. |
| R5 | Published against reproduced | `results/processed/baseline_comparison.csv` | Article means (read from its Figures 3-5) next to our means and their ratios. Nothing was adjusted. |
| R6 | Indexed validation | `docs/indexed_validation.md` | select_test2 and select_test4 at Stage III with the article's indexes, relative change against our own baseline on the same dataset, and the EXPLAIN evidence. |
| F1-F3 | Execution time per stage | `results/figures/baseline/baseline_s1..s3_log.png` (and `_linear`) | Mean execution time with standard deviation per query, Stage I, II and III, log scale. Article-method baseline (29 Nov). MongoDB select_test5 and select_test6 at Stages II and III timed out (600 s) and have no bar. |
| T1 | Findings | `docs/data.md`, `docs/generator_notes.md`, `docs/discrepancies.md` | Reproducibility findings (queries that cannot run, generator changes, missing literals, category mismatch, timeouts). |
| T2 | Discrepancies | `docs/discrepancies.md` | Each difference with its evidence or hypothesis. |
| R5b | PostgreSQL after ANALYZE (rerun, 1 Dec) | `results/processed/pg_after_analyze_*.csv` | Same method and indexes as the baseline, run after `ANALYZE` (`docs/discrepancies.md` row 15); PostgreSQL is 1.1-6 times faster than in the 29 Nov run. |
| R5c | MongoDB with lookup indexes | `results/processed/lookup_variant_*.csv` | select_test5 and select_test6 rerun with two added lookup indexes (`docs/discrepancies.md` row 14); a separate variant, not the article-method baseline. |
