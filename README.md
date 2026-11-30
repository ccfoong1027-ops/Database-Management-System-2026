# SEG2102 Database Management Systems — Group Project (September 2026)

**Working title:** Schema-Optimised and Index-Tuned MongoDB versus PostgreSQL for E-Commerce
Read Workloads under Concurrency *(provisional)*

This repository holds the code, configuration, data-generation scripts, raw results, analysis
and plotting scripts for our SEG2102 final assessment. It has two parts:

| Part | Owner | Folder | What it does |
|---|---|---|---|
| Base reproduction | Shireen | `base/` | Reproduces the base article's PostgreSQL vs MongoDB read benchmark |
| Enhancement (Tech New) | Che Hui | `new/` | PG-tuned and Mongo-optimised designs; experiments E1–E8 |

> **Status (30 Nov 2026):** all experiments E1–E8 have been run on Stages I–III and analysed
> (verdicts: `results/processed/hypotheses.md`; figures and tables: `results/figures/`). The
> optional Stage IV was not run (decision by 8 Dec, prereg section 7).

## Base article and data

J. Urnikienė, V. Steponavičienė, and S. Atanasov, "Comparative Read Performance Analysis of
PostgreSQL and MongoDB in E-Commerce: An Empirical Study of Filtering and Analytical Queries,"
*Big Data and Cognitive Computing*, vol. 10, no. 2, Art. no. 66, 2026,
doi: [10.3390/bdcc10020066](https://doi.org/10.3390/bdcc10020066).

Data generator, schema and published results: Zenodo, **latest version** (record 18450184),
doi: [10.5281/zenodo.18450184](https://doi.org/10.5281/zenodo.18450184), concept doi
10.5281/zenodo.18084838 (CC BY 4.0). The authors' Readme says only the latest version reproduces
the published results; the article text cites the first version (10.5281/zenodo.18084839).
See [NOTICE.md](NOTICE.md) for attribution and the changes we made.

## Repository layout

```
docker/            compose.yaml (all database services), .env.example, switch.ps1
base/              base-article reproduction (Shireen): generator, benchmark, connect module (BR04)
  common/connect.py    shared connection helpers, used by both parts
  tools/               helper scripts (docs/data.md): add_dims.py, category_mismatch.py,
                       find_values.py, query_check.py; run from the repo root
new/               enhancement (Che Hui), every folder has its own README
  design/              PG-tuned and Mongo-optimised designs, index SQL/JS, validator, E7/E8 case lists
  migrate/             PostgreSQL -> Mongo-optimised migration
  harness/             queries (all configurations and E6 variants), runners, pools, equivalence
  experiments/         drivers for E1, E3, E4, E6, E7, E8 (E2 and E5 reuse E1/E3/E4 data)
  analysis/            statistics, summaries, hypothesis verdicts, figures; run_all.py
  tests/               automatic tests (pytest), test-data generator
results/           raw/ (never edited), processed/, figures/, plans/  -> results/README.md
docs/              prereg.md, environment.md, data.md, lab_notebook.md, ...
scripts/           smoke.py (connection check), verify_restore.py (restored data counts)
```

## 1. Requirements

- Windows 11 with WSL 2 and Docker Desktop (WSL 2 engine); about 10 GB of disk for the
  databases. Our machine and every version: [docs/environment.md](docs/environment.md).
- Docker images `postgres:17.5` and `mongo:7.0.14` (digests in `docs/environment.md`).
- Python 3.12 (we used 3.12.10). Exact package versions: `requirements-lock.txt`.

## 2. Set-up

All commands are PowerShell, run from the repository root.

```powershell
# Python environment (.venv/ is git-ignored)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt

# Secrets: copy the example and fill in generated passwords (never commit docker/.env)
Copy-Item docker\.env.example docker\.env
python -c "import secrets; print(secrets.token_urlsafe(18))"

# Start exactly one database service and check that it answers
.\docker\switch.ps1 pg-default
python scripts\smoke.py
```

Database services. All PostgreSQL services share one data volume and all MongoDB services
another; only one service runs at a time while timing (`switch.ps1` stops the others; the
experiment scripts switch by themselves). Never run `docker compose down -v` (deletes the data).

| Service | Port | Purpose |
|---|---|---|
| `pg-default` | 5432 | PostgreSQL with the article's settings |
| `pg-tuned` | 5432 | Same data volume, tuned settings |
| `mongo` | 27017 | MongoDB standalone (Mongo-baseline and Mongo-optimised databases) |
| `mongo-rs` | 27017 | Same data, single-node replica set `rs0` (transactions, E4, E7) |
| `mongo-auth` | 27017 | Same data with authentication (E8) |

## 3. Data (Stages I–III)

**Option A, restore our dumps** (fast; identical data). Download the six files from the group
Drive folder listed in [docs/data.md](docs/data.md) section 11 into a folder outside the
repository (we use `C:\seg2102\data_dumps\`), check them against the SHA-256 values there, and
restore them (shown for Stage I; repeat with `s2`, `s3`; `bench` = your `PG_USER`):

```powershell
Get-FileHash C:\seg2102\data_dumps\pg_ecom_s1.dump -Algorithm SHA256
.\docker\switch.ps1 pg-default
docker cp C:\seg2102\data_dumps\pg_ecom_s1.dump pg-default:/tmp/
docker exec pg-default createdb -U bench ecom_s1
docker exec pg-default pg_restore -U bench -d ecom_s1 /tmp/pg_ecom_s1.dump
.\docker\switch.ps1 mongo
docker cp C:\seg2102\data_dumps\mongo_ecom_s1.archive mongo:/tmp/
docker exec mongo mongorestore --gzip --archive=/tmp/mongo_ecom_s1.archive
```

```powershell
docker compose -f docker/compose.yaml --env-file docker/.env --profile pg-default --profile mongo up -d
python -m scripts.verify_restore
```

**Option B, regenerate** with the seeded generator (Stage III takes about 80 min): with
`pg-default` and `mongo` both running, `$env:STAGE = "s1"; python base\data\generate_data_v6_seeded.py`
(details and counts: [docs/data.md](docs/data.md)).

## 4. Build PG-tuned, Mongo-optimised and the parameter pools

Per stage (shown for `s1`). Designs and reasons: `new/design/pg_tuned.md`, `new/design/mongo_opt.md`.

```powershell
# PG-tuned: a copy of the PostgreSQL database plus the query indexes and the stored total
.\docker\switch.ps1 pg-tuned
docker exec pg-tuned psql -U bench -d postgres -c "CREATE DATABASE ecom_s1_tuned TEMPLATE ecom_s1"
Get-Content new\design\pg_tuned_indexes.sql -Raw | docker exec -i pg-tuned psql -U bench -d ecom_s1_tuned -v ON_ERROR_STOP=1
```

```powershell
# Mongo-optimised: migrated from PostgreSQL, with its six indexes and 9 checks
docker compose -f docker/compose.yaml --env-file docker/.env --profile pg-default --profile mongo up -d
python -m new.migrate.migrate_to_opt --stage s1 --create-indexes
```

```powershell
# Parameter pools for E3/E4, and the MongoDB admin user that E8 needs (once)
python -m new.harness.pools --stage s1 --stage s2 --stage s3
python -m new.experiments.e8 --create-admin
```

Then check that all four configurations return the same results (N07), one configuration at a
time with its service running, and run the tests:

```powershell
python -m new.harness.equivalence --config pg_default --stage s1
python -m new.harness.equivalence --config mongo_base --stage s3 --two-step
python -m pytest -q
```

## 5. Run the experiments

For the timed experiments the laptop must be plugged in, with nothing heavy running and Docker
Desktop open. E1, E3, E4 and E6 first run the tests and the equivalence checks and check mains
power and free disk (E8 `--overhead` checks power); every driver starts the right container
itself and logs to `results/raw/<exp>/`. E1, E3, E4 and E6 can be restarted (finished cells are
skipped) and have `--dry-run`. E7 and E8 `--access` work on throw-away copies made at each run.
Our run times:

| Experiment | Command | Our time | Output (`results/raw/`) |
|---|---|---|---|
| E1 four configurations (also E2, E5 data) | `python -m new.experiments.e1` | 3 h | `e1/` |
| E1 repeats of sessions with CV > 15% | `python -m new.experiments.e1 --repeat-high-cv` | 15 min | `e1_repeat/` |
| E3 concurrency 1–32 clients | `python -m new.experiments.e3` | 6.4 h | `e3/` |
| E4 read/write mix | `python -m new.experiments.e4` | 3.7 h | `e4/` |
| E6 ablation | `python -m new.experiments.e6` | 47 min | `e6/` |
| E7 integrity | `python -m new.experiments.e7` | < 1 min | `e7/` |
| E8 access control | `python -m new.experiments.e8 --access` | < 1 min | `e8/` |
| E8 authentication overhead | `python -m new.experiments.e8 --overhead` | 9 min | `e8_auth/`, `e8_noauth/` |

Details, smoke-test commands and what each driver checks: [new/experiments/README.md](new/experiments/README.md).

## 6. Analyse

```powershell
python -m new.analysis.run_all
```

regenerates everything in `results/processed/` and `results/figures/` from `results/raw/` (a few
minutes). On our raw files it reproduces the committed outputs byte for byte, so after a re-run
`git status results/` should show no change. Expected outputs:

| File | Content |
|---|---|
| `results/processed/hypotheses.md` | Verdict for H1–H5 by the pre-registered rules (e.g. H1 supported for select_test4 at Stages II–III; H4 and H5 supported) |
| `results/processed/stats_e1.csv`, `stats_e6.csv`, `stats_e8.csv` | Mann-Whitney U, Cliff's delta, bootstrap CIs, Holm per family |
| `results/processed/throughput_e3.csv`, `throughput_e4.csv`, `write_latency_e4.csv` | E3/E4 throughput and latency, mean and range of 5 repetitions |
| `results/processed/scaling_e2.csv` | E2 growth ratios and scaling exponents |
| `results/processed/integrity_e7.csv`, `access_e8.csv` | E7 (92/92) and E8 (42/42) outcomes against predictions |
| `results/figures/` | Figures 1–8 and Tables A–E with captions |

## 7. Tests

```powershell
python -m pytest -q
```

157 tests (one skipped on test data). They cover the harness, the statistics against reference
implementations, the equivalence results, the experiment schedules, the figures and the
repository layout. Run them before any timed experiment (E1, E3, E4 and E6 refuse to start
otherwise).

## Where things are

| Document | Content |
|---|---|
| [docs/prereg.md](docs/prereg.md) | Research question, hypotheses, workloads, metrics, statistics plan; frozen as tags `prereg-v1` to `prereg-v4` (deviations D1–D5 in section 10) |
| [docs/environment.md](docs/environment.md) | Hardware, versions, image digests, verified database settings |
| [docs/data.md](docs/data.md) | Data generation, counts, query adaptations, dumps (Shireen) |
| [docs/baseline_run_conditions.md](docs/baseline_run_conditions.md), [docs/machine_and_config.md](docs/machine_and_config.md) | Base-reproduction run conditions and machine record (Shireen) |
| [docs/novelty_check.md](docs/novelty_check.md) | Literature search log and what is (not) new |
| [docs/lab_notebook.md](docs/lab_notebook.md) | Dated record of all work, problems and findings |
| [docs/section4_outline.md](docs/section4_outline.md) | Report Section 4 (Methodology) evidence outline |
| [results/README.md](results/README.md) | Index of every raw-results folder |
| [new/README.md](new/README.md) | Enhancement code, by folder |

## Licence

The group's code is under the MIT licence ([LICENSE](LICENSE)). Material reused from the base article's authors (their data generator and our modified copies) stays under CC BY 4.0; attribution and changes: [NOTICE.md](NOTICE.md).

## Team and AI assistance

Bryan, Shireen, Che Hui. Group contribution table: see the report. Code, documents and report
drafts were partly produced with an AI assistant (Claude); this is stated in the group's
AI-assistance disclosure.
