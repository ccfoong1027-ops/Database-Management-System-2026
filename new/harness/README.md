# Benchmark harness (N08)

| File | Purpose |
|---|---|
| `queries.py` | The six queries for all four configurations (single source of truth; adaptations explained in its docstring) |
| `runner.py` | Single-client latency runner: cold run, warm-up, measured runs; CSV + `.meta.json` per run |
| `plans.py` | Saves execution plans (EXPLAIN ANALYZE / explain executionStats) |
| `../analysis/summarise.py` | Summary per configuration, stage and query; session medians |

Later: `concurrent.py` (E3), `mixed.py` (E4), `monitor.py` (E5).

## How a run works (`docs/prereg.md` section 7)

1. Check the right container is running (`pg-default`, `pg-tuned` or `mongo`); it never starts or
   stops other containers, so use `docker/switch.ps1` first.
2. With `--cold`, before each query: `docker restart` the container (empty database cache), and
   with `--drop-os-cache` also drop the WSL2 page cache, then **1 cold run**.
3. `--warmup` runs (default 5), kept in the CSV and flagged `warmup`.
4. `--runs` measured runs (default 30).
5. Latency = client side, `time.perf_counter_ns()` from sending the query until every row has
   been read into Python. psycopg uses `prepare_threshold=None` (no automatic prepared
   statements), autocommit.
6. Failures are written with `ok = 0` and the error text; the connection is reopened. Nothing
   is deleted.

```powershell
# repo root, venv active
.\docker\switch.ps1 pg-tuned
python -m new.harness.runner --exp e1 --config pg_tuned --stage s3 --session 1 --cold
python -m new.harness.runner --exp repro --config pg_default --stage s1 --article-method
python -m new.harness.plans --config pg_tuned --stage s3
python -m new.analysis.summarise e1
```

Output: `results/raw/<exp>/<YYYYMMDD-HHMMSS>_<config>_<stage>_s<session>.csv` with columns
`run_id, exp, config, stage, query, phase, iter, session, clients, op_type, start_ts,
latency_ms, rows, ok, error`, and a `.meta.json` with the git commit, image digest, container
CPU and memory limits, database settings, indexes, host facts and the literal values used.

## Smoke test on test data (28 Nov 2026)

Test data `ecom_t0` (`new/tests/make_test_data.py`), 5 measured runs, 2 warm-up, cold start,
all four configurations; results in `results/raw/smoke/` and
`results/processed/summary_smoke.csv`. **Test data only; these times are not results.**

- All 24 query runs succeeded; row counts agree across configurations (q2 = 10, q4 = 298,
  q5 = 352; q1, q3 and q6 return 0 because Port John, the five categories and Estonia do not
  exist in the small test data).
- `--drop-os-cache` works on this Docker Desktop (WSL2): all six drops reported success.
- Plans: PG-tuned uses the N04 indexes (e.g. select_test2 `Index Scan using
  ix_product_brand_price`, select_test5 `Index Only Scan using ix_review_lowrating_product`);
  Mongo-optimised select_test1, 2, 3, 5 and 6 examine 0 documents; Mongo-baseline scans every
  collection.
