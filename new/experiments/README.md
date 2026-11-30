# experiments/ — run scripts for E1–E8 (Che Hui)

| Script | Experiment | Status |
|---|---|---|
| `e1.py` | E1 four-configuration comparison (N10), also the data for E2 scalability (N11) and E5 resources (N14); `--repeat-high-cv` repeats sessions with CV > 15% (prereg 7) | Run 29 Nov; repeats run 29 Nov |
| `e3.py` | E3 concurrency (N12): 4 configurations × s1–s3 × 1/4/8/16/32 clients × 5 reps | Run 29–30 Nov (6.4 h) |
| `e4.py` | E4 read/write mix (N13): 4 configurations × s1–s3 × 0/10/30% writes × 8 clients × 5 reps (MongoDB on `mongo-rs`) | Run 30 Nov (3.7 h) |
| `e6.py` | E6 ablation (N15, prereg-v3 D4): PG-tuned, Mongo-optimised and 8 variants × s1–s3 × 3 sessions, E1 protocol, each variant only its affected queries | Run 30 Nov (47 min) |
| `e7.py` | E7 integrity (N16): 23 fixed cases × 4 configurations on throw-away Stage I copies; predictions in `new/design/e7_cases.md` | Run 30 Nov (92/92 as predicted) |
| `e8.py` | E8 access control (N17, prereg-v4 D5): `--access` 21 cases × PostgreSQL/MongoDB (predictions `new/design/e8_cases.md`); `--overhead` Mongo-optimised with authentication off/on; `--create-admin` the MongoDB admin user | Run 30 Nov (42/42; overhead 9 min) |

## E1 (`e1.py`)

```powershell
# repo root, venv active, laptop plugged in, Best performance, nothing heavy running
python -m new.experiments.e1 --dry-run      # schedule, and which cells are already done
python -m new.experiments.e1                # the real E1: 36 cells, about 4–5 h
python -m new.analysis.summarise e1; python -m new.analysis.stats e1; python -m new.analysis.resources e1
```

- 3 sessions; in each, the four configurations in an order shuffled with
  `random.Random(20261127 + session)`, each running s1, s2, s3 (`<time>_schedule.json`).
- Each cell = `runner.py --cold --monitor`: per query a container restart, 1 cold, 5 warm-up,
  30 measured runs; CPU/memory every second; 600 s limit per operation (prereg-v2 D3).
- Preflight: whole test suite + equivalence for each stage pass, mains power, 5 GB free.
- Starts the right container itself (stops the others). Do not use Docker while it runs.
- Restartable: complete cells (with `.meta.json`) are skipped; an interrupted cell's files are
  kept as `*.incomplete` (ignored by the analysis) and the cell is run again.
- Log: `results/raw/e1/<time>_e1_log.txt`.

Smoke test 29 Nov (`results/raw/smoke_e1/`, test data `t0`, 3 runs, not results): preflight
passed, 4 configurations with switches and cold restarts, no errors; re-running skipped the
done cells; a planted half file was kept as `.incomplete` and its cell re-run; summarise,
stats and resources read the files correctly.

## E3 (`e3.py`)

```powershell
python -m new.experiments.e3 --dry-run      # schedule and which levels are done
python -m new.experiments.e3                # the real E3: 60 levels x 5 reps, about 6 h
python -m new.analysis.throughput e3; python -m new.analysis.resources e3
```

- Configuration order shuffled once with `random.Random(20261127)` (mongo_opt, pg_tuned,
  mongo_base, pg_default); each runs s1, s2, s3; client counts ascending.
- Each level = `concurrent.py --clients N`: 5 × (10 s ramp-up + 60 s window), monitor on.
- Same preflight as E1. Restartable: complete levels skipped; a repetition without
  `.meta.json` is kept as `*.incomplete` and the level resumes there (`--first-rep`).

Smoke test 29 Nov (`results/raw/smoke_e3x/`, t0, 1 and 4 clients, 2 reps, 5 s windows): all
four configurations, 0 failed operations; removing one `.meta.json` made the re-run keep that
repetition as `.incomplete`, redo only rep 2 of that level and skip the rest.

## E4 (`e4.py`)

```powershell
python -m new.experiments.e4 --dry-run      # schedule and which levels are done
python -m new.experiments.e4                # the real E4: 36 levels x 5 reps, about 4 h
python -m new.analysis.throughput e4; python -m new.analysis.resources e4
```

- Same order rule as E3 (mongo_opt, pg_tuned, mongo_base, pg_default); each runs s1, s2, s3;
  write shares 0, 10, 30% ascending. 8 clients.
- Each level = `mixed.py --write-pct W`: 5 × (10 s + 60 s), monitor on; MongoDB on the
  replica-set container `mongo-rs` (transactions, `w:1, j:true`); PostgreSQL fsync and
  synchronous_commit checked to be on.
- After every repetition the writes are undone and the data fingerprint must match. After
  every level the driver checks that all repetitions of that configuration and stage started
  from the same fingerprint and were restored.
- Restartable: complete levels skipped. A repetition without `.meta.json` may have left writes
  in the database, so the driver **stops** instead of resuming: check or restore the data,
  rename the CSV to `.csv.incomplete`, run again.

Smoke test 30 Nov (`results/raw/smoke_e4x/`, t0, 2 reps, 2 s + 5 s): all 12 levels, data
restored after every repetition (up to 742 orders inserted and deleted per repetition), data
check OK after every level; each repetition took about 7 s more than its ramp + window
(start-up, restore, fingerprint). Fingerprint at s3: 0.1 s PostgreSQL, 0.9 s MongoDB.

## E6 (`e6.py`)

```powershell
python -m new.experiments.e6 --dry-run      # 90 cells, 333 cell-queries, and which are done
python -m new.experiments.e6                # the real E6
```

- Ten configurations: full PG-tuned and Mongo-optimised (all six queries, the reference) and
  the eight variants of `VARIANTS` in `new/harness/queries.py`, each timed only on the queries
  its removed optimisation serves (prereg-v3 D4). Shuffled per session with
  `Random(20261127 + session)`; each runs s1, s2, s3; one `runner.py --cold --monitor` call per
  cell, as E1.
- Variant set-up leaves the E1 databases unchanged: `ecom_sN_tuned_noidx` is a copy (made once);
  Mongo-optimised's indexes are hidden only during the `mongo_opt_noidx` cell and unhidden in a
  `finally` and again whenever the driver switches to `mongo`; PG-tuned − settings uses the
  `pg-default` service on the same volume.
- Preflight also checks that every variant's timed queries return the same rows as the full
  configuration at every stage (`results/processed/equivalence_e6.csv`).
- Restartable like E1: complete cells skipped, interrupted ones kept as `.csv.incomplete`.
