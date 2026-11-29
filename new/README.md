# new/ — enhancement experiments (Che Hui)

| Folder | Contents | Task | Status (28 Nov) |
|---|---|---|---|
| `design/` | PG-tuned design + index SQL; Mongo-optimised design, indexes, mongosh queries | N04, N05 | Designed and tested on test data |
| `migrate/` | PostgreSQL → Mongo-optimised migration | N06 | Tested on test data |
| `harness/` | Shared queries (all four configurations), single-client runner, plans, equivalence fingerprints; parameter pools, E3 concurrency and E4 mixed read/write harnesses | N07, N08, N12, N13 | Tested on test data |
| `analysis/` | Summary statistics; statistics tests (Mann-Whitney U, Cliff's delta, bootstrap CI, Holm); throughput; E5 resources; figures to come | N08, N18–N20 | Summary and statistics done (28 Nov), tested on synthetic data |
| `tests/` | Automatic tests, test-data generator, MongoDB schema check | N09 | 126 passed (incl. 39 statistics, 20 load-harness and 5 monitor tests); equivalence passes on s1–s3 real data |
| `experiments/` | Run scripts for E1–E8 | N10–N17 | E1 script ready (29 Nov) |

Every folder has its own README. Real runs start once the Stage I–III data exists (3 Dec).
