"""Closed-loop multi-client engine shared by E3 (``concurrent.py``) and E4 (``mixed.py``).

Protocol (``docs/prereg.md`` sections 5 and 7):

- N client **processes** (``multiprocessing``, spawn), each with its own connection. A client
  sends one operation, waits for it to finish (every row read), then sends the next one: a
  closed loop with no think time.
- All clients connect first and wait at a barrier; then they start together. The first
  ``ramp_s`` seconds (10) are **ramp-up**, the next ``window_s`` seconds (60) the **measured
  window**. Clients start no new operation after the window.
- Every operation is written to the CSV with its phase: ``rampup`` (started before the window),
  ``measured`` (started and finished inside the window) or ``tail`` (started inside, finished
  after). Only ``measured`` and ``ok = 1`` rows count for latency and throughput.
- Client *c* (1..N) draws its operations with ``random.Random(20261127 + c)`` from the seeded
  pools in ``config.yaml``: which query, which parameter set, and for E4 whether to write.
  So every configuration receives the same sequence of operations.
- Phase boundaries use the wall clock (``time.time``) shared by all processes; latency uses
  ``time.perf_counter_ns`` within the process, as in ``runner.py``.
- prereg-v2 D3: every operation has a database-side time limit of 600 s, and an operation
  still running when the measured window ends is stopped there (``TIMEOUT (window end)``).
- The parent samples host CPU % once a second (``psutil``), because the clients run on the same
  laptop as the database container (recorded limitation).
"""
import argparse
import csv
import json
import multiprocessing as mp
import os
import random
import time
import uuid
from datetime import datetime, timezone

import psutil
import pymongo

from new.harness.queries import LITERALS, QUERY_IDS, build_queries
from new.harness.runner import (COLS, REPO, SEED, TIMEOUT_S, close, container_running,
                                environment, is_pg, is_timeout, wait_ready)

LOAD_COLS = COLS + ["client", "write_pct", "attempts"]
PHASES = ("rampup", "measured", "tail")


def query_specs(config, pools):
    """{q: [spec per parameter set]}, built once per client before timing."""
    return {q: [build_queries({**LITERALS, **p})[config][q] for p in pools["reads"][q]]
            for q in QUERY_IDS}


def run_read(config, h, spec):
    if is_pg(config):
        with h.cursor() as cur:
            cur.execute(spec)
            return len(cur.fetchall())
    return len(list(spec(h)))


def mongo_uri(replset):
    from new.harness.runner import default_mongo_uri
    uri = default_mongo_uri().rstrip("/")
    if replset:
        uri += ("&" if "?" in uri else "/?") + "directConnection=true"
    return uri


def connect_client(config, dbname, replset):
    if is_pg(config):
        return wait_ready(config, dbname)
    from pymongo import MongoClient
    client = MongoClient(mongo_uri(replset), serverSelectionTimeoutMS=5000)
    db = client[dbname]
    db.command("ping")
    return db


def choose(rng, write_pct):
    """One operation: ('read', q, index) or ('write', 'order'|'stock', None).
    Always draws the same number of random numbers, so streams stay aligned."""
    w, kind, q, idx = rng.random(), rng.random(), rng.choice(QUERY_IDS), rng.random()
    if w * 100 < write_pct:
        return "write", "order" if kind < 0.5 else "stock", None
    return "read", q, idx


def client_main(spec, client_no, ready, go, t_start, out_q):
    """One client process. Puts (client_no, rows, info) on out_q when done."""
    from new.harness import writes
    config, write_pct = spec["config"], spec["write_pct"]
    rng = random.Random(SEED + client_no)
    rows, info = [], {"client": client_no, "error": None}
    h = writer = None
    try:
        h = connect_client(config, spec["dbname"], spec["replset"])
        specs = query_specs(config, spec["pools"])
        if write_pct > 0:
            writer = (writes.PgWriter(h, config, spec["pools"]["writes"]) if is_pg(config) else
                      writes.MongoWriter(h, config, spec["pools"]["writes"], client_no))
    except Exception as e:                      # still meet the barrier, then report
        info["error"] = repr(e)[:300]
    ready.wait()
    go.wait()
    if info["error"]:
        out_q.put((client_no, rows, info))
        return
    t0 = t_start.value
    ramp_end, end = t0 + spec["ramp_s"], t0 + spec["ramp_s"] + spec["window_s"]
    while time.time() < t0:
        time.sleep(0.001)
    i = 0
    while True:
        ts = time.time()
        if ts >= end:
            break
        i += 1
        kind, what, idx = choose(rng, write_pct)
        if kind == "read":
            pool = specs[what]
            q_spec, query, op = pool[int(idx * len(pool))], what, "read"
        else:
            query, op = f"w_{what}", f"write_{what}"
        before = writer.attempts if writer else 0
        row = {"run_id": spec["run_id"], "exp": spec["exp"], "config": config,
               "stage": spec["stage"], "query": query, "iter": i, "session": spec["rep"],
               "clients": spec["clients"], "op_type": op,
               "start_ts": datetime.fromtimestamp(ts, timezone.utc).isoformat(),
               "rows": "", "ok": 1, "error": "", "client": client_no,
               "write_pct": write_pct, "attempts": ""}
        # prereg-v2 D3: an operation still running at the end of the window is stopped there.
        limit_s = max(0.05, min(TIMEOUT_S, end - time.time()))
        if is_pg(config):
            h.execute(f"SET statement_timeout = {int(limit_s * 1000)}")
        p0 = time.perf_counter_ns()
        try:
            if is_pg(config):
                row["rows"] = (run_read(config, h, q_spec) if kind == "read"
                               else getattr(writer, what)(rng))
            else:
                with pymongo.timeout(limit_s):
                    row["rows"] = (run_read(config, h, q_spec) if kind == "read"
                                   else getattr(writer, what)(rng))
        except Exception as e:                  # keep the failure, reconnect, carry on
            row["ok"], row["error"] = 0, repr(e)[:300]   # PG transactions roll back on error
            if is_timeout(e):
                row["error"] = "TIMEOUT (window end): " + row["error"][:250]
            if not _alive(config, h):
                try:
                    close(h)
                except Exception:
                    pass
                h = connect_client(config, spec["dbname"], spec["replset"])
                if writer and is_pg(config):
                    writer.conn = h
        lat = (time.perf_counter_ns() - p0) / 1e6
        te = time.time()
        row["latency_ms"] = round(max(lat, 1e-4), 4)
        if writer and kind == "write":
            row["attempts"] = writer.attempts - before
        row["phase"] = "rampup" if ts < ramp_end else ("measured" if te <= end else "tail")
        rows.append(row)
    info["undo"] = writer.undo.to_dict() if writer else None
    info["ops"] = i
    try:
        close(h)
    except Exception:
        pass
    out_q.put((client_no, rows, info))


def _alive(config, h):
    try:
        if is_pg(config):
            h.execute("SELECT 1")
        else:
            h.command("ping")
        return True
    except Exception:
        return False


def run_cell(spec, out_path):
    """Run one (config, stage, clients, write_pct, rep) cell and write CSV + .meta.json.
    Returns (rows, infos, meta)."""
    ctx = mp.get_context("spawn")
    n = spec["clients"]
    ready, go = ctx.Barrier(n + 1), ctx.Barrier(n + 1)
    t_start = ctx.Value("d", 0.0)
    out_q = ctx.Queue()
    procs = [ctx.Process(target=client_main, args=(spec, c, ready, go, t_start, out_q),
                         daemon=True) for c in range(1, n + 1)]
    from new.harness.monitor import Monitor, summary
    res_path = out_path.with_suffix(".resources.csv")
    mon = Monitor(spec["container"], res_path).start()
    for p in procs:
        p.start()
    ready.wait(timeout=300)
    t_start.value = time.time() + 0.5
    go.wait(timeout=60)
    cpu, total = [], spec["ramp_s"] + spec["window_s"]
    psutil.cpu_percent(None)
    while time.time() < t_start.value + total:
        time.sleep(1)
        cpu.append(psutil.cpu_percent(None))
    results = [out_q.get() for _ in procs]      # drain before join (large payloads)
    for p in procs:
        p.join()
    res = mon.stop()
    w0 = t_start.value + spec["ramp_s"]
    window = [r for r in mon.rows if w0 <= r["ts_epoch"] <= w0 + spec["window_s"]]
    res.update({f"window_{k}": v for k, v in summary(window).items()},
               window_samples=len(window), file=res_path.name)
    results.sort(key=lambda r: r[0])
    rows = [r for _, rs, _ in results for r in rs]
    infos = [i for _, _, i in results]
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOAD_COLS)
        w.writeheader()
        w.writerows(rows)
    meta = {"t_start_utc": datetime.fromtimestamp(t_start.value, timezone.utc).isoformat(),
            "resources": res,
            "host_cpu_pct_1s": cpu, "client_errors": [i for i in infos if i["error"]],
            "ops_per_client": {i["client"]: i.get("ops") for i in infos}}
    return rows, infos, meta


def new_run(exp, config, stage, clients, write_pct, rep, label):
    run_id = uuid.uuid4().hex[:12]
    started = datetime.now(timezone.utc)
    out_dir = REPO / "results" / "raw" / exp
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{started:%Y%m%d-%H%M%S}_{config}_{stage}_c{clients}_w{write_pct}_r{rep}{label}"
    return run_id, started, out_dir / f"{stem}.csv", out_dir / f"{stem}.meta.json"


def describe(config, dbname, args, container, replset):
    """Environment facts (same as runner.py) from one short connection."""
    h = connect_client(config, dbname, replset)
    try:
        meta = environment(config, h, argparse.Namespace(**args), container=container)
    finally:
        close(h)
    return meta


def write_meta(path, meta):
    path.write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")


def check_container(name):
    if not container_running(name):
        raise SystemExit(f"Container '{name}' is not running. Start it first: "
                         f".\\docker\\switch.ps1 {name}")


def summary_line(rows, window_s):
    m = [r for r in rows if r["phase"] == "measured"]
    ok = [r for r in m if r["ok"] == 1]
    failed = len(m) - len(ok)
    lat = sorted(r["latency_ms"] for r in ok)
    p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))] if lat else float("nan")
    return (f"{len(ok) / window_s:8.1f} ops/s, {len(ok)} ok, {failed} failed, "
            f"p95 ~{p95:.1f} ms")
