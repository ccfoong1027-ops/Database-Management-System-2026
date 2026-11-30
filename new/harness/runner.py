"""Single-client latency runner (N08), used by E1, E2 and E6.

For one configuration and one stage it runs each query: optionally a cold run (container
restarted, optional OS page-cache drop), then warm-up runs, then measured runs. Latency is
client-side end to end: from sending the query until every row is read into Python
(``time.perf_counter_ns``). Every run is written to a CSV, including failures; nothing is
deleted. A ``.meta.json`` next to it records the environment.

Run from the repo root with the right database container already up (``docker/switch.ps1``):

    python -m new.harness.runner --exp e1 --config pg_tuned --stage s3 --session 1 --cold
    python -m new.harness.runner --exp repro --config pg_default --stage s1 --article-method

``--article-method`` = the base article's protocol: 15 runs, the first 2 marked warm-up.
"""
import argparse
import csv
import json
import os
import platform
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import psutil
import psycopg.errors
import pymongo.errors
import psycopg
import pymongo
from dotenv import load_dotenv
from pymongo import MongoClient

from new.harness.queries import ARTICLE_NAMES, LITERALS, QUERIES, QUERY_IDS, VARIANTS

REPO = Path(__file__).resolve().parents[2]
SEED = 20261127
TIMEOUT_S = 600          # prereg-v2 D3: every operation is stopped by the database after 600 s
DB_SUFFIX = {"pg_default": "", "pg_tuned": "_tuned", "mongo_base": "", "mongo_opt": "_opt"}
CONTAINER = {"pg_default": "pg-default", "pg_tuned": "pg-tuned",
             "mongo_base": "mongo", "mongo_opt": "mongo"}
COLS = ["run_id", "exp", "config", "stage", "query", "phase", "iter", "session", "clients",
        "op_type", "start_ts", "latency_ms", "rows", "ok", "error"]
CONFIGS = list(DB_SUFFIX)                       # the four configurations
DB_SUFFIX.update({v: d["suffix"] for v, d in VARIANTS.items()})        # E6 variants
CONTAINER.update({v: d["container"] for v, d in VARIANTS.items()})
PG_SETTINGS = ["shared_buffers", "effective_cache_size", "work_mem", "maintenance_work_mem",
               "random_page_cost", "effective_io_concurrency", "max_parallel_workers_per_gather",
               "jit", "track_io_timing", "synchronous_commit", "fsync"]

load_dotenv(REPO / "docker" / ".env")


def is_pg(config):
    return config.startswith("pg")


def db_name(config, stage):
    return f"ecom_{stage}{DB_SUFFIX[config]}"


def pg_dsn(dbname):
    return (f"host={os.environ.get('PG_HOST', 'localhost')} "
            f"port={os.environ.get('PG_PORT', '5432')} dbname={dbname} "
            f"user={os.environ['PG_USER']} password={os.environ['PG_PASSWORD']}")


def connect(config, dbname, timeout_s=TIMEOUT_S):
    """psycopg: autocommit, and no automatic server-side prepared statements, so every run
    plans the query the same way (recorded choice). MongoDB: a database handle.
    Both stop any operation after ``timeout_s`` (prereg-v2 D3): PostgreSQL
    ``statement_timeout``; MongoDB client ``timeoutMS`` (the driver sends ``maxTimeMS``)."""
    if is_pg(config):
        conn = psycopg.connect(pg_dsn(dbname), autocommit=True, prepare_threshold=None)
        conn.execute(f"SET statement_timeout = {int(timeout_s * 1000)}")
        return conn
    client = MongoClient(os.environ.get("MONGO_URI", "mongodb://localhost:27017"),
                         serverSelectionTimeoutMS=3000, timeoutMS=int(timeout_s * 1000))
    return client[dbname]


def is_timeout(exc):
    """True if the database stopped the operation because of the time limit."""
    if isinstance(exc, psycopg.errors.QueryCanceled):
        return True
    if isinstance(exc, (pymongo.errors.ExecutionTimeout, pymongo.errors.NetworkTimeout)):
        return True
    return "exceeded time limit" in str(exc).lower() or "timed out" in str(exc).lower()


def close(h):
    if isinstance(h, psycopg.Connection):
        h.close()
    else:
        h.client.close()


def fetch_rows(config, h, q, queries=None):
    """Run one query and read the whole result; returns the rows. ``queries`` defaults to the
    Table 3 literals (``QUERIES``); tests may pass ``build_queries(other_literals)``."""
    spec = (queries or QUERIES)[config][q]
    if is_pg(config):
        with h.cursor() as cur:
            cur.execute(spec)
            return cur.fetchall()
    return list(spec(h))


def execute_query(h, config, q):
    """Used by concurrent.py and mixed.py: run, drain fully, return the row count."""
    return len(fetch_rows(config, h, q))


def sh(*cmd, check=True):
    return subprocess.run(cmd, check=check, capture_output=True, text=True).stdout.strip()


def container_running(name):
    try:
        return sh("docker", "inspect", "-f", "{{.State.Running}}", name) == "true"
    except subprocess.CalledProcessError:
        return False


def wait_ready(config, dbname, timeout_s=120):
    deadline = time.monotonic() + timeout_s
    last = None
    while time.monotonic() < deadline:
        try:
            h = connect(config, dbname)
            if is_pg(config):
                h.execute("SELECT 1")
            else:
                h.command("ping")
            return h
        except Exception as e:  # server still starting
            last = e
            time.sleep(1)
    raise RuntimeError(f"{config}/{dbname} not ready after {timeout_s} s: {last}")


def drop_os_cache():
    """Drop the Linux page cache of the Docker VM (WSL2). Returns True if it worked."""
    try:
        sh("docker", "run", "--rm", "--privileged", "alpine:3.20", "sh", "-c",
           "sync; echo 3 > /proc/sys/vm/drop_caches")
        return True
    except subprocess.CalledProcessError:
        return False


def make_cold(config, dbname, drop_cache, container=None):
    """Restart the container so the database cache is empty; optionally drop the OS cache."""
    sh("docker", "restart", container or CONTAINER[config])
    dropped = drop_os_cache() if drop_cache else False
    return wait_ready(config, dbname), dropped


def environment(config, h, args, container=None):
    """Facts for the .meta.json: code version, machine, container, database settings.
    ``container`` overrides the default (E4 runs MongoDB on ``mongo-rs``)."""
    def safe(f):
        try:
            return f()
        except Exception as e:
            return f"unavailable: {e}"

    container = container or CONTAINER[config]
    meta = {
        "git_commit": safe(lambda: sh("git", "-C", str(REPO), "rev-parse", "HEAD")),
        "git_dirty": safe(lambda: bool(sh("git", "-C", str(REPO), "status", "--porcelain"))),
        "args": vars(args), "seed": SEED, "literals": LITERALS,
        "host": {"platform": platform.platform(), "processor": platform.processor(),
                 "logical_cpus": psutil.cpu_count(), "ram_gb": round(
                     psutil.virtual_memory().total / 2**30, 1),
                 "power_plugged": safe(lambda: psutil.sensors_battery().power_plugged)},
        "python": platform.python_version(), "psycopg": psycopg.__version__,
        "pymongo": pymongo.version,
        "container": {
            "name": container,
            "image": safe(lambda: sh("docker", "inspect", "-f", "{{.Config.Image}}", container)),
            "image_digest": safe(lambda: sh("docker", "inspect", "-f", "{{.Image}}", container)),
            "nano_cpus": safe(lambda: sh("docker", "inspect", "-f", "{{.HostConfig.NanoCpus}}",
                                         container)),
            "memory_bytes": safe(lambda: sh("docker", "inspect", "-f", "{{.HostConfig.Memory}}",
                                            container)),
        },
    }
    if is_pg(config):
        with h.cursor() as cur:
            cur.execute("SELECT version()")
            meta["server_version"] = cur.fetchone()[0]
            cur.execute("SELECT name, setting, unit, source FROM pg_settings "
                        "WHERE name = ANY(%s) ORDER BY name", (PG_SETTINGS,))
            meta["settings"] = {n: {"setting": s, "unit": u, "source": src}
                                for n, s, u, src in cur.fetchall()}
            cur.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'public' "
                        "ORDER BY indexname")
            meta["indexes"] = [r[0] for r in cur.fetchall()]
    else:
        admin = h.client.admin
        meta["server_version"] = h.client.server_info()["version"]
        meta["cmd_line"] = safe(lambda: admin.command("getCmdLineOpts")["argv"])
        meta["wiredtiger_cache_bytes"] = safe(lambda: admin.command("serverStatus")[
            "wiredTiger"]["cache"]["maximum bytes configured"])
        meta["indexes"] = {c: [i["name"] + (" (hidden)" if i.get("hidden") else "")
                               for i in h[c].list_indexes()]
                           for c in sorted(h.list_collection_names())}
    return meta


def main():
    ap = argparse.ArgumentParser(description="Single-client latency runner (N08)")
    ap.add_argument("--exp", required=True, help="experiment id, e.g. e1, e2, e6, smoke")
    ap.add_argument("--config", required=True, choices=list(DB_SUFFIX))
    ap.add_argument("--stage", required=True, help="s1, s2, s3, s4 or a test stage such as t0")
    ap.add_argument("--session", type=int, default=1)
    ap.add_argument("--runs", type=int, default=30, help="measured runs per query")
    ap.add_argument("--warmup", type=int, default=5, help="warm-up runs per query")
    ap.add_argument("--cold", action="store_true",
                    help="restart the container before each query and record one cold run")
    ap.add_argument("--drop-os-cache", action="store_true",
                    help="with --cold: also drop the WSL2 page cache (privileged container)")
    ap.add_argument("--article-method", action="store_true",
                    help="article protocol: 15 runs, first 2 marked warm-up, no cold run")
    ap.add_argument("--queries", default=",".join(QUERY_IDS))
    ap.add_argument("--db", help="override the database name")
    ap.add_argument("--container", help="override the container (E8: mongo-auth; credentials "
                    "then come from the MONGO_URI environment variable)")
    ap.add_argument("--monitor", action="store_true",
                    help="E5: sample container CPU and memory every second (monitor.py)")
    a = ap.parse_args()
    if a.article_method:
        a.runs, a.warmup, a.cold = 13, 2, False

    container = a.container or CONTAINER[a.config]
    if not container_running(container):
        raise SystemExit(f"Container '{container}' is not running. Start it first: "
                         f".\\docker\\switch.ps1 {container}")
    dbname = a.db or db_name(a.config, a.stage)
    queries = [q.strip() for q in a.queries.split(",") if q.strip()]
    run_id = uuid.uuid4().hex[:12]
    started = datetime.now(timezone.utc)
    out_dir = REPO / "results" / "raw" / a.exp
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{started:%Y%m%d-%H%M%S}_{a.config}_{a.stage}_s{a.session}"
    csv_path, meta_path = out_dir / f"{stem}.csv", out_dir / f"{stem}.meta.json"

    h = wait_ready(a.config, dbname)
    meta = environment(a.config, h, a, container)
    meta.update({"run_id": run_id, "database": dbname, "started_utc":
                 started.isoformat(timespec="seconds"), "cold_runs": [],
                 "os_cache_dropped": [], "timeout_s": TIMEOUT_S,
                 "skipped_after_timeout": []})
    print(f"run {run_id}: {a.config} {dbname} session {a.session}, queries {queries}, "
          f"cold={a.cold} warmup={a.warmup} runs={a.runs}")

    mon = None
    if a.monitor:
        from new.harness.monitor import Monitor
        mon = Monitor(container, csv_path.with_suffix(".resources.csv")).start()
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()

        def run_once(q, phase, i):
            nonlocal h
            row = {"run_id": run_id, "exp": a.exp, "config": a.config, "stage": a.stage,
                   "query": q, "phase": phase, "iter": i, "session": a.session, "clients": 1,
                   "op_type": "read", "start_ts": datetime.now(timezone.utc).isoformat(),
                   "rows": "", "ok": 1, "error": ""}
            t0 = time.perf_counter_ns()
            try:
                rows = fetch_rows(a.config, h, q)
                row["latency_ms"] = round((time.perf_counter_ns() - t0) / 1e6, 4)
                row["rows"] = len(rows)
            except Exception as e:  # keep the failure, never drop it silently
                row["latency_ms"] = round((time.perf_counter_ns() - t0) / 1e6, 4)
                row["ok"], row["error"] = 0, repr(e)[:300]
                if is_timeout(e):
                    row["error"] = f"TIMEOUT (> {TIMEOUT_S} s): " + row["error"][:250]
                try:
                    close(h)
                except Exception:
                    pass
                h = wait_ready(a.config, dbname)
            w.writerow(row)
            return row

        def timed_out(r, q, phase, i):
            """prereg-v2 D3: after the first timeout, skip the rest of this query's runs."""
            if r["error"].startswith("TIMEOUT"):
                meta["skipped_after_timeout"].append({"query": q, "phase": phase, "iter": i})
                print(f"  {q}: TIMEOUT in {phase} run {i}; remaining runs of {q} skipped")
                return True
            return False

        for q in queries:
            if a.cold:
                close(h)
                h, dropped = make_cold(a.config, dbname, a.drop_os_cache, container)
                meta["cold_runs"].append(q)
                meta["os_cache_dropped"].append(dropped)
                if timed_out(run_once(q, "cold", 0), q, "cold", 0):
                    continue
            stop = False
            for i in range(1, a.warmup + 1):
                if timed_out(run_once(q, "warmup", i), q, "warmup", i):
                    stop = True
                    break
            if stop:
                continue
            rows_seen = set()
            lat = []
            for i in range(1, a.runs + 1):
                r = run_once(q, "measured", i)
                if timed_out(r, q, "measured", i):
                    break
                if r["ok"]:
                    rows_seen.add(r["rows"])
                    lat.append(r["latency_ms"])
            f.flush()
            med = sorted(lat)[len(lat) // 2] if lat else float("nan")
            flag = "" if len(rows_seen) <= 1 else f"  WARNING: row counts differ {rows_seen}"
            print(f"  {q} ({ARTICLE_NAMES[q]}): rows {sorted(rows_seen)}, median "
                  f"{med:.2f} ms over {len(lat)} ok runs{flag}")

    close(h)
    if mon:
        meta["resources"] = mon.stop()
        meta["resources"]["file"] = csv_path.with_suffix(".resources.csv").name
    meta["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    meta_path.write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
    print(f"wrote {csv_path.relative_to(REPO)}")


if __name__ == "__main__":
    main()
