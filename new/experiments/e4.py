"""E4 (N13): read/write mix, run end to end (``docs/prereg.md`` W3, H3, sections 7 and 10).

Every configuration × stage (s1, s2, s3) × write share (0, 10, 30%) × 5 repetitions of 10 s
ramp-up + 60 s measured window with 8 closed-loop clients (``new/harness/mixed.py``): writes are
50% "insert an order with 1–5 items and decrement their stock" (one transaction) and 50%
"decrement one product's stock"; PostgreSQL ``fsync=on, synchronous_commit=on`` (checked);
MongoDB ``w:1, j:true`` with transactions, so **MongoDB runs on the ``mongo-rs`` container**
(replica set ``rs0``, same data volume as ``mongo``). After every repetition the inserted
orders are deleted and the stock added back; the fingerprint (order count, item count, stock
sum) must match the one taken before, otherwise ``mixed.py`` stops.

Order (prereg 4), as E3: configurations shuffled with ``random.Random(20261127)``; each runs
s1, s2, s3; write shares ascending. One container switch per configuration.

Preflight (unless ``--skip-preflight``) as E1/E3. Restartable: a (configuration, stage, write
share) level with all repetitions' ``.meta.json`` present is skipped. Data safety:

- a repetition's CSV without its ``.meta.json`` means a repetition stopped before its writes
  were undone, so the database may be changed: the driver stops; check the data (its
  fingerprint against an earlier repetition's ``fingerprint_before``) or restore it from the
  dump, rename the CSV to ``.csv.incomplete``, then run again;
- after each level, every repetition's ``fingerprint_before`` must equal the first one recorded
  for that configuration and stage (all repetitions start from the same data).

Log ``results/raw/<exp>/<time>_e4_log.txt``, schedule ``<time>_schedule.json``.

    python -m new.experiments.e4 --dry-run
    python -m new.experiments.e4                  # the real E4, about 4-5 h
    python -m new.experiments.e4 --exp smoke_e4x --stages t0 --reps 1 --ramp 2 --window 5 \\
        --skip-preflight                          # quick test on test data
"""
import argparse
import json
import random
import subprocess
import sys
import time
from datetime import datetime, timezone

from new.experiments.e1 import CONFIGS, SERVICE, Log, keep_awake, preflight, switch
from new.harness.concurrent import RAMP_S, REPS, WINDOW_S
from new.harness.mixed import CLIENTS, MONGO_RS, WRITE_PCTS
from new.harness.runner import REPO, SEED, is_pg

E4_SERVICE = {c: (SERVICE[c] if is_pg(c) else MONGO_RS) for c in CONFIGS}


def schedule(stages, write_pcts, configs=CONFIGS, seed=SEED):
    order = list(configs)
    random.Random(seed).shuffle(order)
    return [(c, st, w) for c in order for st in stages for w in write_pcts]


def _pattern(config, stage, wp, clients=CLIENTS):
    return f"*_{config}_{stage}_c{clients}_w{wp}_r*"


def done_reps(out_dir, config, stage, wp, clients=CLIENTS):
    """Repetitions of one level with a .meta.json, and CSVs without one (interrupted)."""
    pat = _pattern(config, stage, wp, clients)
    done = sorted(int(f.name.rsplit("_r", 1)[1].split(".")[0])
                  for f in out_dir.glob(pat + ".meta.json"))
    orphans = [f for f in out_dir.glob(pat + ".csv")
               if not f.name.endswith(".resources.csv")
               and not f.with_suffix(".meta.json").exists()]
    return done, orphans


def start_fingerprints(out_dir, config, stage, clients=CLIENTS):
    """fingerprint_before of every finished repetition of one configuration and stage."""
    out = {}
    for f in sorted(out_dir.glob(f"*_{config}_{stage}_c{clients}_w*_r*.meta.json")):
        m = json.loads(f.read_text(encoding="utf-8"))
        out[f.name] = (m.get("fingerprint_before"), m.get("restore_ok"))
    return out


def check_level(out_dir, config, stage, clients=CLIENTS):
    """Problems: a repetition not restored, or starting from different data than the first."""
    fps = start_fingerprints(out_dir, config, stage, clients)
    problems = [f"{n}: restore_ok is {ok}" for n, (_, ok) in fps.items() if ok is not True]
    if fps:
        ref_name, (ref, _) = next(iter(fps.items()))
        problems += [f"{n}: fingerprint_before {fp} differs from {ref_name} {ref}"
                     for n, (fp, _) in fps.items() if fp != ref]
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description="E4: read/write mix")
    ap.add_argument("--exp", default="e4")
    ap.add_argument("--stages", default="s1,s2,s3")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--write-pct", default=",".join(map(str, WRITE_PCTS)))
    ap.add_argument("--clients", type=int, default=CLIENTS)
    ap.add_argument("--reps", type=int, default=REPS)
    ap.add_argument("--ramp", type=float, default=RAMP_S)
    ap.add_argument("--window", type=float, default=WINDOW_S)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-preflight", action="store_true", help="test runs only")
    a = ap.parse_args(argv)
    stages = [x for x in a.stages.split(",") if x]
    wps = [int(x) for x in a.write_pct.split(",") if x]
    plan = schedule(stages, wps, [x for x in a.configs.split(",") if x])
    out_dir = REPO / "results" / "raw" / a.exp
    if a.dry_run:
        for c, st, w in plan:
            d, o = done_reps(out_dir, c, st, w, a.clients) if out_dir.exists() else ([], [])
            print(f"{c:<11} {st} write {w:>2}%  done reps {d}{'  INTERRUPTED' if o else ''}")
        print(f"{len(plan)} levels x {a.reps} reps; about "
              f"{len(plan) * a.reps * (a.ramp + a.window + 15) / 3600:.1f} h "
              "(15 s per rep assumed for fingerprint + restore)")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    log = Log(out_dir / f"{stamp}_e4_log.txt")
    (out_dir / f"{stamp}_schedule.json").write_text(json.dumps(
        {"seed": SEED, "rule": "configs shuffled with Random(seed); each runs the stages in "
         "order; write shares ascending", "clients": a.clients, "reps": a.reps,
         "ramp_s": a.ramp, "window_s": a.window, "schedule": plan}, indent=1), encoding="utf-8")
    log(f"E4 start: {len(plan)} levels x {a.reps} reps, exp={a.exp}, keep-awake={keep_awake()}")
    if not a.skip_preflight:
        preflight(stages, log)
    current = None
    for i, (c, st, w) in enumerate(plan, 1):
        done, orphans = done_reps(out_dir, c, st, w, a.clients)
        if orphans:
            log(f"[{i}/{len(plan)}] {c} {st} write {w}%: interrupted repetition "
                f"{[f.name for f in orphans]}; its writes may not have been undone")
            raise SystemExit("stopped: check the data of this configuration and stage (or "
                             "restore it from the dump), then rename the CSV to "
                             ".csv.incomplete and run again")
        first = max(done, default=0) + 1
        if first > a.reps:
            log(f"[{i}/{len(plan)}] {c} {st} write {w}%: already done, skipped")
            continue
        if E4_SERVICE[c] != current:
            switch(E4_SERVICE[c], log)
            current = E4_SERVICE[c]
        log(f"[{i}/{len(plan)}] {c} {st} write {w}%: start (reps {first}-{a.reps})")
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, "-m", "new.harness.mixed", "--exp", a.exp,
                            "--config", c, "--stage", st, "--clients", str(a.clients),
                            "--write-pct", str(w), "--reps", str(a.reps),
                            "--first-rep", str(first), "--ramp", str(a.ramp),
                            "--window", str(a.window)],
                           cwd=REPO, capture_output=True, text=True)
        for line in r.stdout.strip().splitlines():
            log("    " + line.strip())
        if r.returncode != 0:
            log(f"    mixed FAILED (exit {r.returncode}): {r.stderr.strip()[-500:]}")
            raise SystemExit("stopped: fix the problem and run again (completed reps are kept)")
        problems = check_level(out_dir, c, st, a.clients)
        if problems:
            for p in problems:
                log("    DATA CHECK: " + p)
            raise SystemExit("stopped: repetitions did not start from the same data")
        log(f"[{i}/{len(plan)}] {c} {st} write {w}%: done in "
            f"{(time.monotonic() - t0) / 60:.1f} min; data check OK")
    log("E4 finished")


if __name__ == "__main__":
    main()
