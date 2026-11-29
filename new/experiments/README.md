# experiments/ — run scripts for E1–E8 (Che Hui)

| Script | Experiment | Status |
|---|---|---|
| `e1.py` | E1 four-configuration comparison (N10), also the data for E2 scalability (N11) and E5 resources (N14); `--repeat-high-cv` repeats sessions with CV > 15% (prereg 7) | Run 29 Nov; repeats run 29 Nov |
| `e3.py` | E3 concurrency (N12): 4 configurations × s1–s3 × 1/4/8/16/32 clients × 5 reps | Smoke-tested 29 Nov |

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
