"""E3: concurrency (``docs/prereg.md`` W2). Read-only closed loop, 1/4/8/16/32 clients.

For one configuration and stage: for each client count, ``--reps`` repetitions (5) of
10 s ramp-up + 60 s measured window. Each client picks one of the six queries at random and a
parameter set from the seeded pool (``new/harness/config.yaml``, built by ``pools.py``).
MongoDB runs on the standalone ``mongo`` container, as in E1. Engine and phases: ``load.py``.

    python -m new.harness.concurrent --config pg_tuned --stage s3
    python -m new.harness.concurrent --config mongo_opt --stage t0 --clients 1,4 --reps 1 \
        --ramp 2 --window 5 --exp smoke_e3           # quick test on test data

Output per cell: ``results/raw/<exp>/<time>_<config>_<stage>_c<N>_w0_r<rep>.csv`` (+ .meta.json).
Summarise with ``python -m new.analysis.throughput e3``.
"""
import argparse
from datetime import datetime, timezone

from new.harness import load
from new.harness.pools import load_pools
from new.harness.runner import CONTAINER, DB_SUFFIX, db_name

CLIENTS = [1, 4, 8, 16, 32]
REPS, RAMP_S, WINDOW_S = 5, 10, 60


def build_parser(exp="e3", description=None):
    ap = argparse.ArgumentParser(description=description or __doc__.splitlines()[0])
    ap.add_argument("--exp", default=exp)
    ap.add_argument("--config", required=True, choices=list(DB_SUFFIX))
    ap.add_argument("--stage", required=True)
    ap.add_argument("--clients", default=",".join(map(str, CLIENTS)))
    ap.add_argument("--reps", type=int, default=REPS)
    ap.add_argument("--first-rep", type=int, default=1,
                    help="start at this repetition (resume after an interruption)")
    ap.add_argument("--ramp", type=float, default=RAMP_S, help="ramp-up seconds (discarded)")
    ap.add_argument("--window", type=float, default=WINDOW_S, help="measured seconds")
    ap.add_argument("--db", help="override the database name")
    ap.add_argument("--pool-stage", help="use the pool of another stage (default: --stage)")
    return ap


def run(a, write_pcts=(0,), container=None, replset=False, before_rep=None, after_rep=None):
    """Shared by concurrent.py and mixed.py. ``before_rep``/``after_rep``: hooks returning
    dicts merged into the cell's meta (E4 uses them to fingerprint and restore the data)."""
    container = container or CONTAINER[a.config]
    load.check_container(container)
    dbname = a.db or db_name(a.config, a.stage)
    pools = load_pools(a.pool_stage or a.stage)
    clients = [int(c) for c in str(a.clients).split(",") if c.strip()]
    base_meta = load.describe(a.config, dbname, vars(a), container, replset)
    base_meta.update({"database": dbname, "pools_built_from": pools["built_from"],
                      "protocol": {"ramp_s": a.ramp, "window_s": a.window, "reps": a.reps,
                                   "closed_loop": True, "think_time_s": 0,
                                   "client_seed": "20261127 + client number"}})
    for wp in write_pcts:
        for n in clients:
            for rep in range(getattr(a, "first_rep", 1), a.reps + 1):
                run_id, started, csv_path, meta_path = load.new_run(
                    a.exp, a.config, a.stage, n, wp, rep, "")
                spec = {"run_id": run_id, "exp": a.exp, "config": a.config, "stage": a.stage,
                        "dbname": dbname, "clients": n, "write_pct": wp, "rep": rep,
                        "ramp_s": a.ramp, "window_s": a.window, "pools": pools,
                        "replset": replset, "container": container}
                meta = dict(base_meta, run_id=run_id, clients=n, write_pct=wp, rep=rep,
                            started_utc=started.isoformat(timespec="seconds"))
                if before_rep:
                    meta.update(before_rep())
                rows, infos, cell = load.run_cell(spec, csv_path)
                meta.update(cell)
                if after_rep:
                    meta.update(after_rep(infos))
                meta["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                load.write_meta(meta_path, meta)
                errs = f"  CLIENT ERRORS: {len(cell['client_errors'])}" if cell[
                    "client_errors"] else ""
                print(f"  {a.config} {a.stage} clients={n:>2} write={wp:>2}% rep {rep}: "
                      f"{load.summary_line(rows, a.window)}{errs}", flush=True)
                if meta.get("restore_ok") is False:
                    raise SystemExit("data not restored after the repetition; stopping. See "
                                     f"{meta_path.name}")


def main(argv=None):
    run(build_parser().parse_args(argv))


if __name__ == "__main__":
    main()
