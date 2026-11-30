# Notice and attribution

## Base article

J. Urnikienė, V. Steponavičienė, and S. Atanasov, "Comparative Read Performance Analysis of
PostgreSQL and MongoDB in E-Commerce: An Empirical Study of Filtering and Analytical Queries,"
*Big Data and Cognitive Computing*, vol. 10, no. 2, Art. no. 66, 2026.
doi: 10.3390/bdcc10020066. Open access, CC BY.

## Reused material

From the authors' Zenodo record, **latest version** (record 18450184, doi: 10.5281/zenodo.18450184,
published 1 February 2026; concept doi 10.5281/zenodo.18084838; the article text cites the first
version, 10.5281/zenodo.18084839), licensed under Creative Commons Attribution 4.0 International
(https://creativecommons.org/licenses/by/4.0/):

| File | Used for |
|---|---|
| `generate_data_v6.py` | Generating the Stage I–III datasets |
| `indexed_validation_section_6_5.zip` | Reproducing the article's Section 6.5 indexed check |
| `ecommerceDB_postgre.sql` | PostgreSQL schema |
| `query_results_*_etapas.xlsx`, `statistical_analysis_cohens_d_*_etapas.xlsx` | Published values, used only for comparison |

The six benchmark queries are taken from Table 3 of the article.

## Changes made to the reused material

`base/data/generate_data_v6_seeded.py` is a modified copy of `generate_data_v6.py`. The
original is kept unchanged. Changes:

1. Seeded `random` and Faker (seed recorded in `docs/data.md`).
2. Fixed end date (2025-12-20) for order and review dates instead of the current date.
3. Per-stage record counts from Table 2 of the article, selected by a `STAGE` setting.
4. Database names per stage and credentials read from `docker/.env` instead of hard-coded.
5. Customer lookup by dictionary instead of a linear search (same output, faster).
6. The MongoDB `review` collection is dropped before regeneration, like the other collections.
7. Per-stage numbers of countries, cities, streets, brands and categories from Table 2 of the
   article (the original uses the Stage III numbers for every stage); Stage III is unchanged.
   Confirmed by Che Hui on 29 Nov 2026 (`docs/prereg.md` section 10, D2).

Change 3 follows Table 2 also for Stage III reviews (300,000); the original code generates
200,000 (see `docs/data.md`). No other changes were made.

`new/tests/make_test_data.py` is a second modified copy, used **only to make small test data**
(`ecom_t0`) for testing our tools: the same changes 1, 2, 4 and 6, plus much smaller fixed counts
(500 products, 400 customers, 600 orders, 1,500 reviews). It is never used for experiment data.

## Our own work

Everything else in this repository (benchmark harness, PG-tuned and Mongo-optimised designs,
migration scripts, experiments, analysis and figures) was written by the group and is released
under the MIT licence (`LICENSE`).
