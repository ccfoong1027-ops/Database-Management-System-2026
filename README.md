# SEG2102 Database Management Systems — Group Project (September 2026)

**Working title:** Schema-Optimised and Index-Tuned MongoDB versus PostgreSQL for E-Commerce
Read Workloads under Concurrency *(provisional)*

This repository holds the code, configuration, data-generation scripts, raw results and
plotting scripts for our SEG2102 final assessment. It has two parts:

| Part | Owner | Folder | What it does |
|---|---|---|---|
| Base reproduction | Shireen | `base/` | Reproduces the base article's PostgreSQL vs MongoDB read benchmark |
| Enhancement (Tech New) | Che Hui | `new/` | PG-tuned and Mongo-optimised designs; experiments E1–E8 |

> **Status (28 Nov 2026):** environment, pre-registration (tag `prereg-v1`), designs, migration,
> benchmark harness and tests are built and tested on small test data. No experiment has been
> run and no result exists yet; the Stage I–III data is due 3 Dec.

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
docker/        compose.yaml (all database services), .env.example, switch.ps1
base/          base-article reproduction (Shireen)
new/           enhancement: design, migration, harness, experiments, analysis (Che Hui)
results/       raw/ (every timing file, never edited), processed/, plans/
figures/       generated figures (from scripts only)
docs/          environment.md, lab_notebook.md, data.md, prereg.md, section4_outline.md
scripts/       small helper scripts (smoke test)
```

## Requirements

- Windows 11 with WSL2 and Docker Desktop (WSL 2 engine)
- Docker images `postgres:17.5` and `mongo:7.0.14` (digests in [docs/environment.md](docs/environment.md))
- Python 3.12

## Quick start

All commands are PowerShell, run from the repository root.

```powershell
# 1. Python environment (outside or inside the repo; .venv/ is git-ignored)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Secrets: copy the example and fill in generated passwords (never commit docker/.env)
Copy-Item docker\.env.example docker\.env
python -c "import secrets; print(secrets.token_urlsafe(18))"

# 3. Start exactly one database service and check it is healthy
.\docker\switch.ps1 pg-default
python scripts\smoke.py
```

Database services (only one runs at a time while timing):

| Service | Port | Purpose |
|---|---|---|
| `pg-default` | 5432 | PostgreSQL with the article's settings |
| `pg-tuned` | 5432 | Same data volume, tuned settings |
| `mongo` | 27017 | MongoDB standalone (Mongo-baseline and Mongo-optimised databases) |
| `mongo-rs` | 27017 | Same data, single-node replica set `rs0` (transactions) |
| `mongo-auth` | 27017 | Same data with authentication (access-control tests) |

## Where things are

| Document | Content |
|---|---|
| [docs/prereg.md](docs/prereg.md) | Research question, hypotheses, workloads, metrics, statistics plan (frozen as tag `prereg-v1`) |
| [docs/environment.md](docs/environment.md) | Hardware, versions, image digests, verified database settings |
| [docs/novelty_check.md](docs/novelty_check.md) | Literature search log and what is (not) new |
| [docs/lab_notebook.md](docs/lab_notebook.md) | Dated record of work and findings |
| [docs/section4_outline.md](docs/section4_outline.md) | Report Section 4 (Methodology) evidence outline: R44–R59 mapped to repo files |
| [new/README.md](new/README.md) | Enhancement code: designs, migration, harness, tests |

## Tests

```powershell
python -m pytest -q
```

Run before any timed experiment (`new/tests/README.md`).

Data generation, experiment commands, expected outputs and run times will be added as each
part is completed.

## Team

Bryan, Shireen, Che Hui. Group contribution table: see the report.

## AI assistance

The project plan, task breakdown and parts of the set-up scaffolding were drafted with an AI
assistant (Claude) and reviewed by the group. Experiments, data, results and report text are
the group's own work.
