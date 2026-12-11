# Experiment log

Condensed record of how the study was carried out: decisions, problems and their fixes, and
where each result is. Dates are 2026, times UTC. The pre-registration (`docs/prereg.md`) fixes
the hypotheses and analysis; this log records what happened when they were applied.

## Environment and data (27–29 Nov)

- One laptop, Docker Desktop on WSL 2 (VM: 10 GB, 8 CPUs), images `postgres:17.5` and
  `mongo:7.0.14` pinned by digest (`docs/environment.md`). Each database container: 4 CPUs,
  6 GB. Only one database service runs during a timed run (`docker/switch.ps1`).
- Data source: the **latest** Zenodo version of the authors' generator (record 18450184); its
  Readme states that only this version reproduces the published results. The generator was
  copied and changed in seven documented ways (`NOTICE.md`, `docs/data.md`).
- Stage I–III dumps (SHA-256 verified) were restored into PostgreSQL and MongoDB; all 30 counts
  match `docs/data.md` (`scripts/verify_restore.py`, `results/raw/restore/`).
- Three Table 3 literals do not occur in the seeded data; replacements chosen before any timing
  by closeness to the article's row counts (prereg-v2 D1).
- The authors' generator crashes on the Windows console (UnicodeEncodeError); run it with
  `PYTHONUTF8=1` or `python -X utf8`.

## Designs and their checks (28–29 Nov)

- **PG-tuned** (`new/design/pg_tuned.md`): 14 query-matched indexes, stored gross order total,
  tuned memory/planner settings, `VACUUM (ANALYZE)`. Built from the PG-default databases with
  `CREATE DATABASE ... TEMPLATE`.
- **Mongo-optimised** (`new/design/mongo_opt.md`): built from PostgreSQL (the baseline documents
  lack customer and product IDs, and their categories were generated independently). Computed,
  extended-reference and summary patterns; six compound indexes. All 9 migration checks match
  PostgreSQL at every stage (`results/raw/migration/`).
- Alternative index orders for select_test3/4 were timed before the experiments and never faster;
  the designed orders were kept (`results/raw/index_order/`).
- **Equivalence:** PG-tuned and Mongo-optimised return exactly PG-default's rows, keys and totals
  for all six queries at s1–s3. Mongo-baseline matches except select_test3, whose categories
  differ by construction of the generator (reported, not corrected).
- Mongo-baseline's `$lookup` queries (select_test5/6) scan a whole collection per document with
  only `_id` indexes. Instead of adding an index to the baseline, every operation got a 600 s
  limit (prereg-v2 D3); their equivalence at s2/s3 is checked in two steps without `$lookup`.

## Pre-registration

| Tag | Date | Content |
|---|---|---|
| `prereg-v1` | 28 Nov | Question, hypotheses H1–H5, workloads, metrics, statistics plan |
| `prereg-v2` | 29 Nov | D1 replacement literals, D2 per-stage dimension sizes, D3 600 s limit |
| `prereg-v3` | 30 Nov | D4 E6 ablation protocol (affected queries only; reference re-timed) |
| `prereg-v4` | 30 Nov | D5 E8 access matrix and authentication-overhead protocol |

Each tag was created before the experiment it governs was run.

## E1 – four configurations (29 Nov, 07:09–10:10)

- 36 cells (4 configurations x 3 stages x 3 sessions), E1 protocol: per query a container
  restart, 1 cold, 5 warm-up and 30 measured runs; CPU/memory sampled every second.
- Mongo-baseline select_test5/6 timed out at s2 and s3 in every session; those cells are
  reported as "not completed within 600 s" and not tested.
- PG-tuned was slower than PG-default in 4 of 18 cells. Three at Stage I are millisecond noise.
  select_test5 at s3 is real: the tuned settings led the planner to a serial plan; with the
  parallel cost settings lowered, the same index gave a parallel plan faster than PG-default
  (diagnosis `new/design/explain_pg_tuned_slower.py`, `results/raw/pg_diag/`). E1 is reported as
  measured; parallel cost settings are future work.
- **Rule applied late:** prereg 7 repeats any session whose CV exceeds 15%. It was missed in the
  first run and applied afterwards as written: 145 session-queries repeated (10:41–10:56,
  `results/raw/e1_repeat/`). Primary analysis unchanged; a sensitivity analysis with the repeats
  keeps 44 of 54 conclusions. Between-session variation is larger than within-session spread, so
  only conclusions that hold in both analyses are claimed (`stats_e1_with_repeats.csv`).

## E3 – concurrency (29 Nov, 11:27–17:51)

- 60 levels x 5 repetitions (10 s ramp-up, 60 s window), 1–32 clients, seeded parameter pools.
- Two earlier start attempts stopped before any timing (laptop on battery; Docker Desktop
  closed). The MongoDB data were re-fingerprinted live and found identical before restarting.
- The throughput summary first left out repetitions in which no operation finished, which
  overstated Mongo-baseline's throughput; fixed before any number was reported (such a
  repetition counts as 0 ops/s).

## E4 – read/write mix (30 Nov)

- 36 levels x 5 repetitions, 8 clients, 0/10/30% writes; equal durability (PostgreSQL fsync and
  synchronous_commit on; MongoDB `w:1, j:true`, transactions on replica set `rs0`).
- After the first real levels, one repetition failed its data check: an order transaction still
  committing at the window end was stopped on the client but committed by the server, so the
  undo list missed it. The run stopped as designed, the data were repaired and verified, and the
  restore was changed to a snapshot of the affected rows plus deletion of every order the
  repetition could have inserted. The failed repetition is kept as `*.restore_failed` and not
  analysed. All 180 repetitions of the final run restored the data exactly.

## E2, E5 – scalability and resources

- E2 uses the E1 runs (same protocol at three stages); method written down before computing:
  growth ratios and a scaling exponent against total rows (33x from s1 to s3).
- E5 uses the CPU/memory samples of E1, E3 and E4 and the catalogue sizes per stage. The
  stored-total storage cost in PG-tuned is an upper bound (the one-off `UPDATE` left dead row
  versions); container memory includes the database cache.

## E6 – ablation (30 Nov, 11:41–12:30)

- 8 variants (3 PG-tuned, 5 Mongo-optimised), each timed only on the queries its optimisation
  serves; full PG-tuned and Mongo-optimised re-timed in the same run as the reference
  (prereg-v3 D4). PG-tuned without indexes ran on a database copy; Mongo-optimised without
  indexes hid them during its cells only.
- All 75 variant-queries returned the same rows as the full configurations; 90/90 cells, no
  timeout.

## E7 – integrity (30 Nov)

- 23 cases with predicted outcomes and a `$jsonSchema` validator for Mongo-optimised (mirroring
  PostgreSQL's types, NOT NULL columns and CHECK) committed before the run; tests on throw-away
  Stage I copies. 92 of 92 outcomes as predicted. The validator exists only in the E7 copy, so
  its write cost was not measured.

## E8 – access control and authentication (30 Nov)

- 21 cases (three roles plus connection checks) with predictions committed before the run
  (prereg-v4 D5); throw-away copies; role passwords generated per run and never stored.
  42 of 42 outcomes as predicted.
- Authentication overhead (MongoDB, off vs on, s1–s3, 3 sessions): no systematic per-query cost;
  about +8.5 ms per new connection.

## Base reproduction, follow-up runs (1 Dec)

- Indexed validation (article Section 6.5): Stage III select_test2/4 with the article's indexes,
  in `results/raw/indexed/`; results and plans in `docs/indexed_validation.md`.
- Reruns of the baseline, kept as separate variants; the article-method baseline stays the
  29 Nov run. PostgreSQL after `ANALYZE` (the tables had never been analyzed before the
  29 Nov run), 1.1–6 times faster; MongoDB select_test5/6 with two lookup indexes the article's
  baseline does not have (`docs/discrepancies.md` rows 14–15). The E1–E8 configurations are not
  affected (Mongo-baseline there keeps `_id` only).

## Analysis and reproducibility

- Statistics as pre-registered (Mann-Whitney U, Cliff's delta, bootstrap CIs, Holm per family);
  hypothesis verdicts applied by script (`results/processed/hypotheses.md`).
- `python -m new.analysis.run_all` regenerates every processed result, figure and verdict from
  `results/raw/`; on the committed raw data it reproduces the committed outputs byte for byte.
- Smoke runs on the small test database `t0` checked every driver before its real run; they are
  kept in `results/raw/smoke*` and never analysed.

## Open

- Optional Stage IV dropped: no decision to run it was taken by the 8 Dec deadline (prereg 7),
  so all results cover Stages I–III.
- Stage III follows Table 2 with 300,000 reviews; the authors' code generates 200,000 (prereg
  section 10, open item).
