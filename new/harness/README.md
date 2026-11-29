# Benchmark harness (N08)

| File | Purpose |
|---|---|
| `queries.py` | The six queries for all four configurations (single source of truth; adaptations explained in its docstring) |
| `runner.py` | Single-client latency runner: cold run, warm-up, measured runs; CSV + `.meta.json` per run |
| `plans.py` | Saves execution plans (EXPLAIN ANALYZE / explain executionStats) |
| `pools.py`, `config.yaml` | Seeded parameter pools for E3/E4 (20 per query where that many exist; 20 customers, 20 products for writes) |
| `load.py` | Closed-loop multi-client engine (processes, barrier start, ramp-up / measured / tail phases) |
| `concurrent.py` | E3: read-only, 1/4/8/16/32 clients, 5 × (10 s + 60 s) |
| `mixed.py`, `writes.py` | E4: 8 clients, 100/0, 90/10, 70/30; order insert (1 transaction) and stock decrement; data restored after every repetition |
| `../analysis/summarise.py` | Summary per configuration, stage and query; session medians |
| `monitor.py` | E5: container CPU % and memory every second (`runner.py --monitor`; always on in E3/E4) → `<run>.resources.csv` |
| `sizes.py` | E5/H4: storage and index sizes per stage → `results/processed/*_index_sizes_<stage>.csv` |
| `../analysis/resources.py` | E5: CPU mean/p95/max and memory mean/max per run (E3/E4: measured window only) |
| `../analysis/throughput.py` | E3/E4: ops/s mean and range over repetitions; p50/p95/p99 per cell and per query |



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

## E3 and E4 (multi-client)

```powershell
# once per stage set, pg-default up (pools must exist in every stage):
python -m new.harness.pools --stage s1 --stage s2 --stage s3
.\docker\switch.ps1 pg-tuned
python -m new.harness.concurrent --config pg_tuned --stage s3     # E3, about 30 min per config/stage
python -m new.harness.mixed --config pg_tuned --stage s3          # E4, about 18 min
.\docker\switch.ps1 mongo-rs                                       # E4 MongoDB needs the replica set
python -m new.harness.mixed --config mongo_opt --stage s3
python -m new.analysis.throughput e3
```

How it works (`load.py`, prereg sections 5 and 7):

- N client processes connect, meet at a barrier and start together. Closed loop, no think time.
  10 s ramp-up, then a 60 s measured window; no new operation starts after the window.
- Each operation is one CSV row (`LOAD_COLS` = runner columns + `client, write_pct, attempts`)
  with `phase` `rampup`, `measured` (started and finished in the window) or `tail` (finished
  after it). Only `measured`, `ok = 1` rows count. Throughput = those / 60 s.
- Client *c* uses `random.Random(20261127 + c)`: which query (uniform over the six), which
  parameter set, and in E4 read or write; every configuration gets the same sequence.
- Pools vary only the data-selecting parameter of each query (table in `pools.py`); the
  others keep the Table 3 values. q2 (brand initials) and q5 (rating thresholds 2–6) have
  fewer than 20 distinct values, so their pools hold all that return rows.
- E4 writes (`writes.py`): 50% "order" = insert an order with 1–5 pool products (quantity 1–5)
  and decrement their stock, one transaction (PG-tuned also stores `grosstotal`, Mongo-optimised
  `grossTotal` and the customer extended reference; Mongo-baseline uses the authors' document
  shape); 50% "stock" = decrement one product's stock by 1. No "not below 0" guard (see the
  `writes.py` docstring). PostgreSQL `synchronous_commit=on`, `fsync=on` are checked before the
  run; MongoDB `w:1, j:true`, transactions on `mongo-rs` (`rs.initiate` with host
  `localhost:27017` is run once automatically). MongoDB transaction retries are counted in
  `attempts`.
- Before each E4 repetition the data is fingerprinted (orders, order items, stock sum); after it
  every inserted order is deleted and every decrement added back, and the fingerprint must match
  (`restore_ok` in the `.meta.json`; a mismatch stops the run).
- The parent records host CPU % every second (`host_cpu_pct_1s`): the clients share the laptop
  with the database container.
- `throughput.py` pools every file of a cell in `results/raw/<exp>/`, so a cell must be run
  once per experiment folder (re-runs go to a new `--exp` name).

## E3/E4 smoke test on test data (28 Nov 2026)

`ecom_t0`, `_tuned`, `_opt`, pools `t0`; short windows (2 s + 5 s), 1 repetition, plus one
full-length cell (10 s + 60 s, Mongo-optimised, 8 clients, 30% writes: 48,636 ok operations).
Results in `results/raw/smoke_e3/`, `smoke_e4/`, `results/processed/throughput_smoke_e*.csv`.
**Test data only; these numbers are not results.**

- All four configurations ran E3 (1, 4, 16, 32 clients) and E4 (0, 10, 30% writes) with
  **0 failed operations**, and every E4 repetition restored the data exactly (`restore_ok`).
- MongoDB transactions were retried by the driver up to 17 times (Mongo-optimised, 30% writes)
  because 8 clients write the same 20 pool products; PostgreSQL waits on row locks instead
  (always 1 attempt). This is a real behaviour difference to report in E4.
- Host CPU was 63–75% from 4 clients up (clients and database on one laptop).
- The first PG-default 30% file (`...124127_pg_default_t0_c8_w30_r1`) used the earlier guarded
  stock update (651 of 769 stock writes were no-ops); kept, not used.

## E5 resource monitor (`monitor.py`, 29 Nov 2026)

- Docker stats stream of the database container, one sample per second; CPU % as `docker stats`
  computes it (100 = one CPU, ceiling 400 for the 4-CPU limit); memory = usage − inactive file
  cache, MB. The stream has a 3 s read timeout and is reopened after a container restart
  (`--cold`); `stop()` waits 1.5 s so the last samples arrive. Monitoring errors never stop a
  timed run (`monitor_error`, `gaps` in the `.meta.json`).
- Single-client: `python -m new.harness.runner ... --monitor`. E3/E4: always on; the meta also
  has `window_*` values for the 60 s measured window. Summary: `python -m new.analysis.resources
  <exp>` → `results/processed/resources_<exp>.csv`.
- Checked on 29 Nov (`results/raw/smoke_e5/`, test runs, not results): E3 4 clients, 10 s window
  → 10 samples in the window; single client with `--cold` on s2 (two restarts, 21 s) → 17
  samples, one 1 s gap at the restart. Two earlier versions (a plain stream that hung after a
  restart, and per-second polling that only reached one sample per 2 s) were replaced; their
  smoke files are kept.
