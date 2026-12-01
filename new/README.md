# new/ — enhancement experiments

| Folder | Contents |
|---|---|
| `design/` | PG-tuned design and index SQL; Mongo-optimised design, indexes, queries and `$jsonSchema` validator; E7/E8 case lists; design diagnostics |
| `migrate/` | PostgreSQL -> Mongo-optimised migration with 9 checks |
| `harness/` | Shared queries (four configurations and the E6 variants), single-client runner, execution plans, sizes, equivalence fingerprints, parameter pools, concurrency (E3) and read/write (E4) harnesses |
| `experiments/` | Drivers for E1, E3, E4, E6, E7 and E8 (E2 and E5 analyse E1/E3/E4 data) |
| `analysis/` | Summaries, statistics, scaling, throughput, resources and storage cost, hypothesis verdicts, figures and tables; `run_all.py` regenerates everything |
| `tests/` | Automatic tests, test-data generator, MongoDB schema check |

Set-up, commands and expected outputs: the top-level `README.md`.
