# new/ — enhancement experiments (Che Hui)

| Folder | Contents | Task | Status (30 Nov) |
|---|---|---|---|
| `design/` | PG-tuned design + index SQL; Mongo-optimised design, indexes, mongosh queries, `$jsonSchema` validator (E7); E7/E8 case lists; index-order and PG-tuned diagnostics | N04, N05, N16, N17 | Done |
| `migrate/` | PostgreSQL -> Mongo-optimised migration with 9 checks | N06 | Done (s1–s3) |
| `harness/` | Shared queries (four configurations + 8 E6 variants), single-client runner, plans, sizes, equivalence fingerprints, parameter pools, E3 concurrency and E4 mixed read/write harnesses; connections through Shireen's `base/common/connect.py` (BR04) | N07, N08, N12, N13 | Done |
| `experiments/` | Drivers for E1, E3, E4, E6, E7, E8 (E2 and E5 analyse E1/E3/E4 data) | N10–N17 | All run 29–30 Nov |
| `analysis/` | Summaries, statistics (Mann-Whitney U, Cliff's delta, bootstrap CI, Holm), E2 scaling, E3/E4 throughput, E5 resources and storage cost, H1–H5 verdicts, figures and tables; `run_all.py` regenerates everything | N14, N18–N20 | Done |
| `tests/` | Automatic tests (incl. statistics against reference implementations, equivalence, schedules, figures, repository layout), test-data generator, MongoDB schema check | N09 | All pass |

Every folder has its own README. How to set up, run and analyse everything: the top-level `README.md`.
