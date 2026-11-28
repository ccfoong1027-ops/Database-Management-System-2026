# Migration to Mongo-optimised (N06)

`migrate_to_opt.py` builds `ecom_<stage>_opt` (MongoDB) from `ecom_<stage>` (PostgreSQL), in the
document model of `new/design/mongo_opt.md` section 3. Why PostgreSQL is the source: section 2
of that file.

```powershell
# repo root, venv active; pg-default (or pg-tuned) AND mongo must both be running:
docker compose -f docker/compose.yaml --env-file docker/.env --profile pg-default --profile mongo up -d
python -m new.migrate.migrate_to_opt --stage s1 --create-indexes
```

- The target database is dropped first, so a re-run gives a clean copy.
- PostgreSQL is read in one REPEATABLE READ, READ ONLY transaction (a consistent snapshot) with
  server-side cursors, 5,000 rows per batch.
- NUMERIC values become doubles (BSON has no NUMERIC); timestamps are stored as UTC.
- `--create-indexes` runs `new/design/mongo_opt_indexes.js` inside the `mongo` container.
- Afterwards it checks against PostgreSQL: documents per collection, order items, product-category
  links, sum of gross totals, products with a rating below 3, orders without a home country.
- A JSON log goes to `results/raw/migration/<YYYYMMDD-HHMM>_<stage>.json`.

## Test run (28 Nov 2026, test data `ecom_t0`, made with `new/tests/make_test_data.py`)

| Collection | Documents | Time |
|---|---|---|
| customers | 400 | 0.0 s |
| products | 500 | 0.1 s |
| orders (3,447 items) | 600 | 0.1 s |
| reviews | 1,500 | 0.1 s |

All 9 checks matched PostgreSQL (log `results/raw/migration/20261128-0913_t0.json`). Query
counts also matched: select_test4 (article SQL) 298 = 298, select_test5 352 = 352, select_test6
(corrected SQL, test country Eritrea) 17 = 17.
