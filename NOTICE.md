# Notice and attribution

## Base article

J. Urnikienė, V. Steponavičienė, and S. Atanasov, "Comparative Read Performance Analysis of
PostgreSQL and MongoDB in E-Commerce: An Empirical Study of Filtering and Analytical Queries,"
*Big Data and Cognitive Computing*, vol. 10, no. 2, Art. no. 66, 2026.
doi: 10.3390/bdcc10020066. Open access, CC BY.

## Reused material

From the authors' Zenodo record, **version 1** (doi: 10.5281/zenodo.18084839, published
29 December 2025), licensed under Creative Commons Attribution 4.0 International
(https://creativecommons.org/licenses/by/4.0/):

| File | Used for |
|---|---|
| `generate_data_v4.py` | Generating the Stage I–III datasets |
| `ecommerceDB_postgre.sql` | PostgreSQL schema |
| `query_results_*_etapas.xlsx`, `statistical_analysis_cohens_d_*_etapas.xlsx` | Published values, used only for comparison |

The six benchmark queries are taken from Table 3 of the article.

## Changes made to the reused material

`base/data/generate_data_v4_seeded.py` is a modified copy of `generate_data_v4.py`. The
original is kept unchanged. Changes:

1. Seeded `random` and Faker (seed recorded in `docs/data.md`).
2. Fixed end date (2025-12-20) for order and review dates instead of the current date.
3. Per-stage record counts from Table 2 of the article, selected by a `STAGE` setting.
4. Database names per stage and credentials read from `docker/.env` instead of hard-coded.
5. Customer lookup by dictionary instead of a linear search (same output, faster).

No other changes were made.

## Our own work

Everything else in this repository (benchmark harness, PG-tuned and Mongo-optimised designs,
migration scripts, experiments, analysis and figures) was written by the group.
