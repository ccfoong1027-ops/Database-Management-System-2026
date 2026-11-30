# base/ — reproduction of the base article (Shireen)

Planned contents (see `Shireen_Data_Generation_Guide.pdf` and tracker Tech Base, BR01–BR11):

- `data/zenodo_latest/` — unchanged files from the **latest** Zenodo version (record 18450184):
  `generate_data_v6.py`, `ecommerceDB_postgre.sql`, `Readme.md`, `indexed_validation_section_6_5.zip`
- `data/generate_data_v6_seeded.py` — the seeded copy with six fixes (listed in `NOTICE.md`)
- `common/connect.py` — shared connection module (`pg_dsn(dbname)`, `mongo_uri()`), reading `docker/.env`
- the reproduction benchmark runner (article method: 15 runs, first 2 excluded) and its analysis
- `tools/` — helper scripts used for `docs/data.md`, run from the repo root (e.g. `python base/tools/query_check.py`): `add_dims.py` (generator change 7), `category_mismatch.py` (BR11), `find_values.py` (replacement literals, prereg D1), `query_check.py` (row counts, BR08). Moved here from the repository root on 30 Nov 2026 (only their run instructions changed).

The six queries are **not** kept here: both parts use the single shared file
`new/harness/queries.py` (all four configurations), so the query text cannot drift apart.
Data generation notes and every query adaptation go in `docs/data.md`.
