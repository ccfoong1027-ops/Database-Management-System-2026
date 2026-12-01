# Base reproduction: PostgreSQL against MongoDB in e-commerce (README section, tracker B30)

Reproduces Urnikiene, Steponaviciene and Atanasov, *Big Data Cogn. Comput.* 2026, 10, 66 (doi 10.3390/bdcc10020066). The authors' data, generator and schema are on Zenodo (record 18450184, CC BY 4.0, doi 10.5281/zenodo.18450184); see `NOTICE.md` for what we changed. Prepared with an AI assistant (Claude); see the group's AI assistance disclosure.

## Requirements

Windows with Docker Desktop (WSL2 engine), Git, Python 3.12, PowerShell. Images `postgres:17.5` and `mongo:7.0.14`. Faker 40.63.0 (pinned in `requirements.txt`: the same seed gives the same data only with the same Faker version).

## Setup

```powershell
git clone https://github.com/ccfoong1027-ops/Database-Management-System-2026.git repo
cd repo
git switch tech-base
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install psycopg2-binary pymongo python-dotenv scipy matplotlib
```
Create `docker/.env` with `PG_USER=bench`, a random `PG_PASSWORD`, `MONGO_ADMIN_USER=admin` and a random `MONGO_ADMIN_PASSWORD`. This file is git-ignored and must never be committed. Start one database at a time: `.\docker\switch.ps1 pg-default` or `.\docker\switch.ps1 mongo`.

## Data (Stages I-III, databases ecom_s1, ecom_s2, ecom_s3)

1. Download the Zenodo files into `base/data/zenodo_latest/` and check the MD5 values in `docs/data.md` section 1.
2. The seeded generator `base/data/generate_data_v6_seeded.py` is committed (seven documented changes, `docs/data.md` section 3). Use it unchanged.
3. Start both databases for generation: `docker compose -f docker/compose.yaml --env-file docker/.env --profile pg-default --profile mongo up -d`.
4. Create the three PostgreSQL databases and load `ecommerceDB_postgre.sql` into each (`ecom_s1`, `ecom_s2`, `ecom_s3`).
5. Generate each stage (seed 20261127), one at a time:
```powershell
$env:PYTHONUTF8="1"; $env:SEED="20261127"; $env:STAGE="s1"
python base\data\generate_data_v6_seeded.py
```
Repeat with `s2` and `s3`. Run times on the reference laptop: 2.1, 28.4 and 79.6 minutes.
6. Check the counts against the table below, or restore the dumps from the group's Google Drive instead of generating (see "Restoring dumps").

Expected counts (PostgreSQL and MongoDB must agree; order items are random and within about 1% of the article):

| Stage | Products, customers, orders, reviews | Order items |
|---|---|---|
| I | 5,000 / 5,000 / 9,000 / 30,000 | 48,963 |
| II | 100,000 each | 551,199 |
| III | 300,000 each | 1,651,125 |

## Query values and row counts

The article's literal values (Port John, Estonia and five category names) do not occur in data generated with the published generator. Replacements (`docs/data.md` section 8): New Angel, Cameroon, and Cultural/Population/Role.
```powershell
python find_values.py
python query_check.py
python base\check_shared.py
```
Expected PostgreSQL rows for select_test1 to 6: Stage I 55, 31, 364, 4,543, 4,523, 257; Stage II 411, 583, 639, 50,002, 32,866, 413; Stage III 438, 1,729, 1,955, 150,559, 98,743, 422.

## Baseline benchmark (article method: 15 runs, first 2 excluded, no indexes, defaults)

```powershell
.\docker\switch.ps1 pg-default
python base\benchmark.py --db pg --stage s1
.\docker\switch.ps1 mongo
python base\benchmark.py --db mongo --stage s1
```
Repeat for `s2` and `s3`. Raw timings and metadata go to `results/raw/baseline/` (one CSV and one `.meta.json` per database and stage). Each query has a 600 s limit per run; MongoDB select_test5 and select_test6 exceed it at Stages II and III (adapted `$lookup`, no index) and are recorded as errors, not removed. Run conditions: `docs/baseline_run_conditions.md`; machine: `docs/machine_and_config.md`; DBMS settings: `docs/dbms_config.md`.

## Analysis and figures

```powershell
python base\analyze_baseline.py
python base\plot_baseline.py
```
Tables go to `results/processed/` (summary, statistics with paired and Welch tests and Cohen's d, published against reproduced) and figures to `figures/`.

## Indexed validation (article Section 6.5, Stage III)

```powershell
python base\indexed_validation.py --db pg --keep
python base\explain_check.py --db pg
python base\summarise_indexed.py
```
Run the same for `--db mongo` with the mongo container, then drop the indexes (`DROP INDEX idx_product_brandid_price, idx_customerorder_orderdate;` in PostgreSQL; `dropIndex('idx_brand_price')` and `dropIndex('idx_orderdate')` in MongoDB) so later runs start from the baseline.

## Restoring dumps (not yet tested on a clean machine)

```powershell
docker cp data\dumps\pg_ecom_s1.dump pg-default:/tmp/ecom_s1.dump
docker exec pg-default pg_restore -U bench -d ecom_s1 --clean --if-exists /tmp/ecom_s1.dump
docker cp data\dumps\mongo_ecom_s1.archive mongo:/tmp/ecom_s1.archive
docker exec mongo mongorestore --gzip --archive=/tmp/ecom_s1.archive --drop
```
The database must exist before `pg_restore`. Repeat for the other stages.

## Known differences from the article

See `docs/data.md` (generator changes, query adaptations, replaced values, row counts, sizes), `docs/generator_notes.md` and `docs/discrepancies.md`. Absolute timings are not comparable with the article's (different hardware, Docker on Windows, different random data); the comparison is of direction and ratios.
