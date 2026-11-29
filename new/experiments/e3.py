"""E3 (N12): concurrency, run end to end (``docs/prereg.md`` W2, sections 7 and 10).

Every configuration × stage (s1, s2, s3) × client count (1, 4, 8, 16, 32) × 5 repetitions of
10 s ramp-up + 60 s measured window (``new/harness/concurrent.py``, engine ``load.py``):
read-only closed loop, each client draws a query and parameters from the seeded pools; container
CPU/memory sampled every second (always on in ``load.run_cell``); an operation still running at
the window end is stopped (prereg-v2 D3). MongoDB runs on the standalone ``mongo`` container.

Order (prereg 4: "run order shuffled with the seed"): the four configurations are shuffled with
``random.Random(20261127)``; each runs s1, s2, s3; client counts ascending. One container switch
per configuration (as ``docker/switch.ps1``).

Preflight (unless ``--skip-preflight``), as E1: the whole test suite and the equivalence tests for
each stage pass, mains power, at least 5 GB free. Restartable: a (configuration, stage, clients)
level with all repetitions' ``.meta.json`` present is skipped; a repetition's CSV without its
``.meta.json`` is renamed ``.csv.incomplete`` (kept, ignored by the analysis) and the level
resumes from that repetition (``--first-rep``). Log ``results/raw/<exp>/<time>_e3_log.txt``,
schedule ``<time>_schedule.json``.

    python -m new.experiments.e3 --dry-run
    python -m new.experiments.e3                  # the real E3, about 6 h
    python -m new.experiments.e3 --exp smoke_e3x --stages t0 --clients 1,4 --reps 1 \\
        --ramp 2 --window 5 --skip-preflight      # quick test on test data
"""
import argparse
import json
import random
import subprocess
import sys
import time
from datetime import datetime, timezone

from new.experiments.e1 import CONFIGS, SERVICE, Log, keep_awake, preflight, switch
from new.harness.concurrent import CLIENTS, RAMP_S, REPS, WINDOW_S
from new.harness.runner import REPO, SEED


def schedule(stages, clients, configs=CONFIGS, seed=SEED):
    order = list(configs)
    random.Random(seed).shuffle(order)
    return [(c, st, n) for c in order for st in stages for n in clients]


def done_reps(out_dir, config, stage, n):
    """Repetitions of one level with a .meta.json; renames orphan CSVs to .incomplete."""
    done = sorted(int(f.name.rsplit("_r", 1)[1].split(".")[0])
                  for f in out_dir.glob(f"*_{config}_{stage}_c{n}_w0_r*.meta.json"))
    orphans = [f for f in out_dir.glob(f"*_{config}_{stage}_c{n}_w0_r*.csv")
               if not f.name.endswith(".resources.csv")
               and not f.with_suffix(".meta.json").exists()]
    return done, orphans


def main(argv=None):
    ap = argparse.ArgumentParser(description="E3: concurrency")
    ap.add_argument("--exp", default="e3")
    ap.add_argument("--stages", default="s1,s2,s3")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--clients", default=",".join(map(str, CLIENTS)))
    ap.add_argument("--reps", type=int, default=REPS)
    ap.add_argument("--ramp", type=float, default=RAMP_S)
    ap.add_argument("--window", type=float, default=WINDOW_S)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-preflight", action="store_true", help="test runs only")
    a = ap.parse_args(argv)
    stages = [x for x in a.stages.split(",") if x]
    clients = [int(x) for x in a.clients.split(",") if x]
    plan = schedule(stages, clients, [x for x in a.configs.split(",") if x])
    out_dir = REPO / "results" / "raw" / a.exp
    if a.dry_run:
        for c, st, n in plan:
            d, o = done_reps(out_dir, c, st, n) if out_dir.exists() else ([], [])
            print(f"{c:<11} {st} clients {n:>2}  done reps {d}{'  interrupted' if o else ''}")
        print(f"{len(plan)} levels x {a.reps} reps; about "
              f"{len(plan) * a.reps * (a.ramp + a.window + 2) / 3600:.1f} h")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    log = Log(out_dir / f"{stamp}_e3_log.txt")
    (out_dir / f"{stamp}_schedule.json").write_text(json.dumps(
        {"seed": SEED, "rule": "configs shuffled with Random(seed); each runs the stages in "
         "order; client counts ascending", "reps": a.reps, "ramp_s": a.ramp,
         "window_s": a.window, "schedule": plan}, indent=1), encoding="utf-8")
    log(f"E3 start: {len(plan)} levels x {a.reps} reps, exp={a.exp}, keep-awake={keep_awake()}")
    if not a.skip_preflight:
        preflight(stages, log)
    current = None
    for i, (c, st, n) in enumerate(plan, 1):
        done, orphans = done_reps(out_dir, c, st, n)
        for f in orphans:
            for g in (f, f.with_suffix(".resources.csv")):
                if g.exists():
                    g.rename(g.with_name(g.name + ".incomplete"))
                    log(f"kept interrupted file as {g.name}.incomplete")
        first = max(done, default=0) + 1
        if first > a.reps:
            log(f"[{i}/{len(plan)}] {c} {st} clients {n}: already done, skipped")
            continue
        if SERVICE[c] != current:
            switch(SERVICE[c], log)
            current = SERVICE[c]
        log(f"[{i}/{len(plan)}] {c} {st} clients {n}: start (reps {first}-{a.reps})")
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, "-m", "new.harness.concurrent", "--exp", a.exp,
                            "--config", c, "--stage", st, "--clients", str(n),
                            "--reps", str(a.reps), "--first-rep", str(first),
                            "--ramp", str(a.ramp), "--window", str(a.window)],
                           cwd=REPO, capture_output=True, text=True)
        for line in r.stdout.strip().splitlines():
            log("    " + line.strip())
        if r.returncode != 0:
            log(f"    concurrent FAILED (exit {r.returncode}): {r.stderr.strip()[-500:]}")
            raise SystemExit("stopped: fix the problem and run again (completed reps are kept)")
        log(f"[{i}/{len(plan)}] {c} {st} clients {n}: done in "
            f"{(time.monotonic() - t0) / 60:.1f} min")
    log("E3 finished")


if __name__ == "__main__":
    main()
