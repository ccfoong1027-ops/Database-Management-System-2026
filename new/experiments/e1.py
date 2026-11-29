"""E1 (N10): four-configuration comparison, run end to end (``docs/prereg.md`` sections 5 W1,
7 and 10).

For each session (1–3) the order of the four configurations is shuffled with
``random.Random(20261127 + session)`` (prereg 7: "configuration order shuffled by the seed");
each configuration then runs stages s1, s2, s3. One cell = one ``runner.py`` call:
``--cold --monitor``, i.e. for every query a container restart, 1 cold run, 5 warm-up runs and
30 measured runs, with container CPU/memory sampled every second; every operation has the
600 s limit (prereg-v2 D3). No OS page-cache drop (prereg 7 says restart only).

Before the first cell (preflight, unless ``--skip-preflight``):
- the whole test suite passes, and the equivalence tests pass for every stage in the run
  (prereg 7: correctness tests must pass before any timed run);
- the laptop is on mains power (``docs/environment.md``: plugged in for every timed run);
- at least 5 GB of disk is free.

The right container is started for each configuration (as ``docker/switch.ps1``: the others are
stopped first). A cell whose ``.meta.json`` exists in ``results/raw/<exp>/`` is complete and is
skipped, so the script can be restarted after an interruption. A timing CSV without its
``.meta.json`` is an interrupted cell: it is renamed to ``.csv.incomplete`` (kept, never
deleted, ignored by the analysis) and the cell is run again from the start. Everything is
logged to ``results/raw/<exp>/<time>_e1_log.txt`` and the schedule to ``<time>_schedule.json``.

    python -m new.experiments.e1 --dry-run          # show the schedule only
    python -m new.experiments.e1                    # the real E1 (about 4–5 h)
    python -m new.experiments.e1 --exp smoke_e1 --stages t0 --sessions 1 --runs 3 \
        --warmup 1 --skip-preflight                 # quick test on test data
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

import psutil

from new.harness.runner import REPO, SEED

CV_LIMIT = 0.15
CONFIGS = ["pg_default", "pg_tuned", "mongo_base", "mongo_opt"]
SERVICE = {"pg_default": "pg-default", "pg_tuned": "pg-tuned", "mongo_base": "mongo",
           "mongo_opt": "mongo"}
ALL_SERVICES = ["pg-default", "pg-tuned", "mongo", "mongo-rs", "mongo-auth"]
COMPOSE = ["docker", "compose", "-f", "docker/compose.yaml", "--env-file", "docker/.env"]


def keep_awake():
    """Ask Windows not to idle-sleep while this process runs (ES_CONTINUOUS |
    ES_SYSTEM_REQUIRED). Ends with the process; changes no settings. A closed lid still sleeps."""
    try:
        import ctypes
        return bool(ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001))
    except Exception:
        return False


def schedule(sessions, stages, configs=CONFIGS, seed=SEED):
    """[(session, config, stage), ...] in run order."""
    out = []
    for s in sessions:
        order = list(configs)
        random.Random(seed + s).shuffle(order)
        out += [(s, c, st) for c in order for st in stages]
    return out


def high_cv(raw_dir, limit=CV_LIMIT):
    """{(session, config, stage): [queries]} whose session CV exceeds ``limit``."""
    import pandas as pd
    files = [f for f in raw_dir.glob("*.csv") if not f.name.endswith(".resources.csv")]
    d = pd.concat([pd.read_csv(f) for f in files])
    d = d[(d["phase"] == "measured") & (d["ok"] == 1)]
    g = d.groupby(["session", "config", "stage", "query"])["latency_ms"]
    cv = (g.std(ddof=1) / g.mean()).reset_index(name="cv")
    out = {}
    for r in cv[cv["cv"] > limit].itertuples():
        out.setdefault((int(r.session), r.config, r.stage), []).append(r.query)
    return {k: sorted(v) for k, v in out.items()}


class Log:
    def __init__(self, path):
        self.path = path

    def __call__(self, msg):
        line = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} {msg}"
        print(line, flush=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def switch(service, log):
    """Start exactly one database service and wait until it is healthy (as switch.ps1)."""
    for other in ALL_SERVICES:
        if other != service:
            subprocess.run(COMPOSE + ["--profile", other, "stop"], cwd=REPO,
                           capture_output=True)
    subprocess.run(COMPOSE + ["--profile", service, "up", "-d"], cwd=REPO, check=True,
                   capture_output=True)
    for _ in range(90):
        r = subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", service],
                           capture_output=True, text=True)
        if r.stdout.strip() == "healthy":
            log(f"service {service} healthy")
            return
        time.sleep(2)
    raise SystemExit(f"{service} not healthy after 180 s")


def preflight(stages, log):
    py = sys.executable
    r = subprocess.run([py, "-m", "pytest", "-q"], cwd=REPO, capture_output=True, text=True)
    log("preflight pytest: " + r.stdout.strip().splitlines()[-1])
    if r.returncode != 0:
        raise SystemExit("test suite failed; no timed run (prereg 7)")
    for st in stages:
        env = dict(os.environ, EQ_STAGE=st)
        r = subprocess.run([py, "-m", "pytest", "-q", "new/tests/test_equivalence.py"],
                           cwd=REPO, capture_output=True, text=True, env=env)
        log(f"preflight equivalence {st}: " + r.stdout.strip().splitlines()[-1])
        if r.returncode != 0:
            raise SystemExit(f"equivalence failed at {st}; no timed run (prereg 7)")
    bat = psutil.sensors_battery()
    if bat is not None and not bat.power_plugged:
        raise SystemExit("laptop on battery: plug in (docs/environment.md)")
    free_gb = shutil.disk_usage(REPO).free / 2**30
    log(f"preflight power plugged={None if bat is None else bat.power_plugged}, "
        f"disk free {free_gb:.1f} GB")
    if free_gb < 5:
        raise SystemExit("less than 5 GB free")


def cell_state(out_dir, config, stage, session):
    """'done', 'incomplete' or 'todo' for one cell."""
    pattern = f"*_{config}_{stage}_s{session}"
    if any(out_dir.glob(pattern + ".meta.json")):
        return "done"
    return "incomplete" if any(out_dir.glob(pattern + ".csv")) else "todo"


def main(argv=None):
    ap = argparse.ArgumentParser(description="E1: four-configuration comparison")
    ap.add_argument("--exp", default="e1")
    ap.add_argument("--stages", default="s1,s2,s3")
    ap.add_argument("--sessions", default="1,2,3")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--runs", type=int, default=30, help="measured runs (prereg: 30)")
    ap.add_argument("--warmup", type=int, default=5, help="warm-up runs (prereg: 5)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-preflight", action="store_true", help="test runs only")
    ap.add_argument("--repeat-high-cv", action="store_true",
                    help="prereg 7: repeat once every session-query with CV > 15%%")
    ap.add_argument("--from-exp", default="e1", help="with --repeat-high-cv: source experiment")
    a = ap.parse_args(argv)
    stages = [x for x in a.stages.split(",") if x]
    sessions = [int(x) for x in a.sessions.split(",") if x]
    configs = [x for x in a.configs.split(",") if x]
    plan = schedule(sessions, stages, configs)
    only = None
    if a.repeat_high_cv:
        if a.exp == "e1":
            a.exp = a.from_exp + "_repeat"
        only = high_cv(REPO / "results" / "raw" / a.from_exp)
        plan = [p for p in plan if p in only]
    out_dir = REPO / "results" / "raw" / a.exp
    if a.dry_run:
        for s, c, st in plan:
            q = f"  queries {','.join(only[(s, c, st)])}" if only else ""
            print(f"session {s}  {c:<11} {st}  [{cell_state(out_dir, c, st, s)}]{q}")
        if only:
            print(f"{len(plan)} cells, {sum(len(v) for v in only.values())} session-queries")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    log = Log(out_dir / f"{stamp}_e1_log.txt")
    (out_dir / f"{stamp}_schedule.json").write_text(json.dumps(
        {"seed": SEED, "rule": "per session: configs shuffled with Random(seed + session); "
         "each config runs the stages in order", "runs": a.runs, "warmup": a.warmup,
         "schedule": plan, "repeat_of": a.from_exp if only else None, "cv_limit": CV_LIMIT,
         "queries": {f"{s} {c} {st}": q for (s, c, st), q in (only or {}).items()}},
        indent=1), encoding="utf-8")
    log(f"E1 start: {len(plan)} cells, runs={a.runs}, warmup={a.warmup}, exp={a.exp}, "
        f"keep-awake={keep_awake()}")
    if not a.skip_preflight:
        preflight(stages, log)
    current = None
    for i, (s, c, st) in enumerate(plan, 1):
        state = cell_state(out_dir, c, st, s)
        if state == "done":
            log(f"[{i}/{len(plan)}] session {s} {c} {st}: already done, skipped")
            continue
        if state == "incomplete":
            for pat in (f"*_{c}_{st}_s{s}.csv", f"*_{c}_{st}_s{s}.resources.csv"):
                for f in out_dir.glob(pat):
                    f.rename(f.with_name(f.name + ".incomplete"))
                    log(f"kept interrupted file as {f.name}.incomplete")
        if SERVICE[c] != current:
            switch(SERVICE[c], log)
            current = SERVICE[c]
        log(f"[{i}/{len(plan)}] session {s} {c} {st}: start")
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, "-m", "new.harness.runner", "--exp", a.exp,
                            "--config", c, "--stage", st, "--session", str(s), "--cold",
                            "--monitor", "--runs", str(a.runs), "--warmup", str(a.warmup)]
                           + (["--queries", ",".join(only[(s, c, st)])] if only else []),
                           cwd=REPO, capture_output=True, text=True)
        for line in r.stdout.strip().splitlines()[1:]:
            log("    " + line.strip())
        if r.returncode != 0:
            log(f"    runner FAILED (exit {r.returncode}): {r.stderr.strip()[-500:]}")
            raise SystemExit("stopped: fix the problem and run again (completed cells are kept)")
        log(f"[{i}/{len(plan)}] session {s} {c} {st}: done in "
            f"{(time.monotonic() - t0) / 60:.1f} min")
    log("E1 repeats finished" if only else "E1 finished")


if __name__ == "__main__":
    main()
