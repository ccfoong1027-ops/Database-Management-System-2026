"""E6 (N15): ablation, run end to end (``docs/prereg.md`` section 7 and section 10, D4).

Each variant removes one optimisation from PG-tuned or Mongo-optimised
(``new/design/pg_tuned.md`` 5, ``new/design/mongo_opt.md`` 7; list in
``new.harness.queries.VARIANTS``). A variant times only the queries the removed optimisation
serves, or all six when it serves all of them (the indexes; PG-tuned's settings). The two full
configurations are timed again in the same run, all six queries, as the reference.

Protocol as E1 (prereg 7): per cell one ``runner.py --cold --monitor`` call, i.e. for every
query a container restart, 1 cold run, 5 warm-up runs and 30 measured runs; 600 s limit
(prereg-v2 D3). For each session (1-3) the order of the ten configurations is shuffled with
``random.Random(20261127 + session)``; each then runs s1, s2, s3.

How the variants are made (no change to the E1 databases):
- ``pg_tuned_noidx``: a copy ``ecom_sN_tuned_noidx`` (``CREATE DATABASE ... TEMPLATE``) with the
  indexes of ``pg_tuned_indexes.sql`` dropped and ``ANALYZE`` run; the stored total stays.
- ``pg_tuned_noset``: the PG-tuned database served by the ``pg-default`` service (same data
  volume, the article's settings).
- ``mongo_opt_noidx``: the six compound indexes are **hidden** (``collMod hideIndex``) just
  before the cell and unhidden right after it (also at the start, in case a run was killed).
- the others are other queries on the same database (``queries.py``).

Preflight (unless ``--skip-preflight``): as E1 (tests, equivalence, mains power, disk), plus every
variant's affected queries must return the same rows (count, key hash, total) as the full
configuration at every stage (``results/processed/equivalence_e6.csv``).

    python -m new.experiments.e6 --dry-run
    python -m new.experiments.e6                    # the real E6
    python -m new.experiments.e6 --exp smoke_e6 --stages t0 --sessions 1 --runs 3 --warmup 1
"""
import argparse
import csv
import json
import random
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

from new.experiments.e1 import Log, cell_state, keep_awake, preflight, switch
from new.harness.queries import QUERY_IDS, VARIANTS
from new.harness.runner import REPO, SEED, close, connect, db_name, fetch_rows, is_pg

REFERENCE = ["pg_tuned", "mongo_opt"]
CONFIGS = REFERENCE + list(VARIANTS)
SERVICE = {"pg_tuned": "pg-tuned", "mongo_opt": "mongo",
           **{v: d["container"] for v, d in VARIANTS.items()}}
PG_INDEXES = re.findall(r"CREATE INDEX IF NOT EXISTS (\w+)",
                        (REPO / "new/design/pg_tuned_indexes.sql").read_text(encoding="utf-8"))
MONGO_INDEXES = re.findall(r'"(ix_q\w+)"',
                           (REPO / "new/design/mongo_opt_indexes.js").read_text(encoding="utf-8"))


def queries_of(config):
    return VARIANTS[config]["queries"] if config in VARIANTS else QUERY_IDS


def schedule(sessions, stages, configs=CONFIGS, seed=SEED):
    out = []
    for s in sessions:
        order = list(configs)
        random.Random(seed + s).shuffle(order)
        out += [(s, c, st) for c in order for st in stages]
    return out


# --------------------------------------------------------------------------- variant setup
def ensure_pg_noidx(stage, log):
    """Create ecom_<stage>_tuned_noidx once (pg-tuned must be running)."""
    target, source = db_name("pg_tuned_noidx", stage), db_name("pg_tuned", stage)
    admin = connect("pg_tuned", "postgres")
    try:
        if admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target,)).fetchone():
            return
        t0 = time.monotonic()
        admin.execute(f'CREATE DATABASE "{target}" TEMPLATE "{source}"')
    finally:
        close(admin)
    h = connect("pg_tuned", target, timeout_s=3600)
    try:
        for ix in PG_INDEXES:
            h.execute(f"DROP INDEX IF EXISTS {ix}")
        h.execute("ANALYZE")
        left = h.execute("SELECT indexname FROM pg_indexes WHERE indexname = ANY(%s)",
                         (PG_INDEXES,)).fetchall()
    finally:
        close(h)
    if left:
        raise SystemExit(f"{target}: indexes still present {left}")
    log(f"created {target} from {source} without {len(PG_INDEXES)} indexes "
        f"({time.monotonic() - t0:.0f} s)")


def set_hidden(stage, hidden, log=None):
    """Hide or unhide Mongo-optimised's compound indexes in ecom_<stage>_opt."""
    db = connect("mongo_opt", db_name("mongo_opt", stage))
    try:
        done = []
        for coll in ("customers", "products", "orders"):
            for ix in db[coll].list_indexes():
                if ix["name"] in MONGO_INDEXES and bool(ix.get("hidden")) != hidden:
                    db.command("collMod", coll, index={"name": ix["name"], "hidden": hidden})
                    done.append(ix["name"])
        state = {ix["name"]: bool(ix.get("hidden")) for coll in ("customers", "products",
                 "orders") for ix in db[coll].list_indexes() if ix["name"] in MONGO_INDEXES}
    finally:
        close(db)
    if sorted(state) != sorted(MONGO_INDEXES) or any(v != hidden for v in state.values()):
        raise SystemExit(f"{stage}: index state not as wanted (hidden={hidden}): {state}")
    if log and done:
        log(f"{'hid' if hidden else 'unhid'} {len(done)} indexes in {db_name('mongo_opt', stage)}")


# --------------------------------------------------------------------------- equivalence
def fp(config, q, rows):
    from new.harness.equivalence import digest, fingerprint
    n, keys, values, _ = fingerprint(config, q, rows)
    return {"rows": n, "key_hash": digest(keys),
            "value_sum": "" if values is None else f"{round(sum(float(v) for v in values), 2):.2f}"}


def check_variants(stages, log, out_csv):
    """Every variant's timed queries return what the full configuration returns."""
    problems, recs = [], []
    by_service = {}
    for v in VARIANTS:
        by_service.setdefault(SERVICE[v], []).append(v)
    for service in ("pg-tuned", "mongo", "pg-default"):
        switch(service, log)
        for st in stages:
            if service == "mongo":
                set_hidden(st, False, log)
            if service == "pg-tuned":
                ensure_pg_noidx(st, log)
            for v in by_service[service]:
                base = VARIANTS[v]["base"]
                if v == "mongo_opt_noidx":
                    set_hidden(st, True, log)
                try:
                    hv, hb = connect(v, db_name(v, st)), None
                    if service != "pg-default":
                        hb = connect(base, db_name(base, st))
                    for q in VARIANTS[v]["queries"]:
                        got = fp(v, q, fetch_rows(v, hv, q))
                        want = fp(base, q, fetch_rows(base, hb, q)) if hb is not None else None
                        ok = want is None or got == want
                        recs.append({"stage": st, "variant": v, "query": q, **got,
                                     "same_as_full": "n/a (same SQL, same database)"
                                     if want is None else ok})
                        if not ok:
                            problems.append(f"{v} {st} {q}: {got} != {want}")
                    close(hv)
                    if hb is not None:
                        close(hb)
                finally:
                    if v == "mongo_opt_noidx":
                        set_hidden(st, False, log)
            log(f"variant check {service} {st}: done")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(recs[0]))
        w.writeheader()
        w.writerows(recs)
    for p in problems:
        log("    DIFFERS " + p)
    if problems:
        raise SystemExit("a variant returns other rows than its full configuration")
    log(f"variant check: {len(recs)} variant-queries identical to the full configuration "
        f"({out_csv.relative_to(REPO)})")


# --------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="E6: ablation")
    ap.add_argument("--exp", default="e6")
    ap.add_argument("--stages", default="s1,s2,s3")
    ap.add_argument("--sessions", default="1,2,3")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-preflight", action="store_true",
                    help="skip tests/power/disk (the variant check still runs)")
    a = ap.parse_args(argv)
    stages = [x for x in a.stages.split(",") if x]
    sessions = [int(x) for x in a.sessions.split(",") if x]
    plan = schedule(sessions, stages, [c for c in a.configs.split(",") if c])
    out_dir = REPO / "results" / "raw" / a.exp
    if a.dry_run:
        for s, c, st in plan:
            print(f"session {s}  {c:<21} {st}  [{cell_state(out_dir, c, st, s)}]  "
                  f"{','.join(queries_of(c))}")
        print(f"{len(plan)} cells, {sum(len(queries_of(c)) for _, c, _ in plan)} cell-queries")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    log = Log(out_dir / f"{stamp}_e6_log.txt")
    (out_dir / f"{stamp}_schedule.json").write_text(json.dumps(
        {"seed": SEED, "rule": "per session: configs shuffled with Random(seed + session); "
         "each config runs the stages in order", "runs": a.runs, "warmup": a.warmup,
         "schedule": plan, "queries": {c: queries_of(c) for c in CONFIGS},
         "variants": VARIANTS}, indent=1), encoding="utf-8")
    log(f"E6 start: {len(plan)} cells, runs={a.runs}, warmup={a.warmup}, exp={a.exp}, "
        f"keep-awake={keep_awake()}")
    if not a.skip_preflight:
        preflight(stages, log)
    check_variants(stages, log, REPO / "results" / "processed" /
                   f"equivalence_{a.exp}.csv")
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
            if current == "mongo":
                for x in stages:
                    set_hidden(x, False, log)       # in case an earlier run was killed
        if c == "mongo_opt_noidx":
            set_hidden(st, True, log)
        log(f"[{i}/{len(plan)}] session {s} {c} {st}: start ({','.join(queries_of(c))})")
        t0 = time.monotonic()
        try:
            r = subprocess.run([sys.executable, "-m", "new.harness.runner", "--exp", a.exp,
                                "--config", c, "--stage", st, "--session", str(s), "--cold",
                                "--monitor", "--runs", str(a.runs), "--warmup", str(a.warmup),
                                "--queries", ",".join(queries_of(c))],
                               cwd=REPO, capture_output=True, text=True)
        finally:
            if c == "mongo_opt_noidx":
                set_hidden(st, False, log)
        for line in r.stdout.strip().splitlines()[1:]:
            log("    " + line.strip())
        if r.returncode != 0:
            log(f"    runner FAILED (exit {r.returncode}): {r.stderr.strip()[-500:]}")
            raise SystemExit("stopped: fix the problem and run again (completed cells are kept)")
        log(f"[{i}/{len(plan)}] session {s} {c} {st}: done in "
            f"{(time.monotonic() - t0) / 60:.1f} min")
    log("E6 finished")


if __name__ == "__main__":
    main()
