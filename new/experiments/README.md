# experiments/ — run scripts for E1–E8 (Che Hui)

| Script | Experiment | Status |
|---|---|---|
| `e1.py` | E1 four-configuration comparison (N10), also the data for E2 scalability (N11) and E5 resources (N14) | Ready, smoke-tested 29 Nov |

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
