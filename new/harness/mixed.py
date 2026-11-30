"""E4: read/write mix (``docs/prereg.md`` W3). 8 closed-loop clients; 100/0, 90/10 and 70/30.

Reads = the six queries with seeded pool parameters (as E3). Writes = 50% "insert an order
with 1–5 items and decrement their stock" (one transaction), 50% "decrement one product's
stock" (``writes.py``). PostgreSQL ``synchronous_commit=on``, ``fsync=on`` (checked, recorded);
MongoDB write concern ``w:1, j:true`` with transactions on the single-node replica set ``rs0``,
so **MongoDB runs on the ``mongo-rs`` container** (start it with ``switch.ps1 mongo-rs``; this
script runs ``rs.initiate`` once if the set is not initiated yet).

Before each repetition the data is fingerprinted (order count, order-item count, stock sum);
afterwards every inserted order is deleted and every decrement added back, and the fingerprint
must match again, so E4 leaves the database exactly as it found it. A mismatch stops the run.

    python -m new.harness.mixed --config pg_tuned --stage s3
    python -m new.harness.mixed --config mongo_opt --stage t0 --write-pct 10 --reps 1 \
        --ramp 2 --window 5 --exp smoke_e4
"""
import subprocess
import time

from new.harness import concurrent, writes
from new.harness.load import connect_client
from new.harness.pools import load_pools
from new.harness.runner import CONTAINER, close, db_name, is_pg

CLIENTS = 8
WRITE_PCTS = [0, 10, 30]
MONGO_RS = "mongo-rs"
RS_INIT = ("try { rs.status().ok } catch (e) { rs.initiate({_id: 'rs0', members: "
           "[{_id: 0, host: 'localhost:27017'}]}).ok }")


def ensure_replset(timeout_s=60):
    """Initiate rs0 once (host localhost:27017, reachable from Windows) and wait for PRIMARY."""
    out = subprocess.run(["docker", "exec", MONGO_RS, "mongosh", "--quiet", "--eval", RS_INIT],
                         capture_output=True, text=True)
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        r = subprocess.run(["docker", "exec", MONGO_RS, "mongosh", "--quiet", "--eval",
                            "db.hello().isWritablePrimary"], capture_output=True, text=True)
        if r.stdout.strip() == "true":
            return out.stdout.strip()
        time.sleep(1)
    raise SystemExit(f"replica set rs0 has no primary after {timeout_s} s: {out.stderr}")


def main(argv=None):
    a = parse_args(argv)
    mongo = not is_pg(a.config)
    container = MONGO_RS if mongo else CONTAINER[a.config]
    if mongo:
        concurrent.load.check_container(container)
        ensure_replset()
    dbname = a.db or db_name(a.config, a.stage)
    conn = connect_client(a.config, dbname, mongo)
    products = [int(p) for p in load_pools(a.pool_stage or a.stage)["writes"]["products"]]
    try:
        if is_pg(a.config):
            dur = writes.pg_durability(conn)
            if dur != {"fsync": "on", "synchronous_commit": "on"}:
                raise SystemExit(f"durability settings differ from the prereg: {dur}")
            fp = lambda: writes.pg_fingerprint(conn)                       # noqa: E731
            snap = lambda: writes.pg_snapshot(conn, products)              # noqa: E731
            restore = lambda u, sn: writes.pg_restore(conn, u, sn)         # noqa: E731
            durability = {"postgres": dur}
        else:
            fp = lambda: writes.mongo_fingerprint(conn)                    # noqa: E731
            snap = lambda: writes.mongo_snapshot(conn, a.config, products)  # noqa: E731
            restore = lambda u, sn: writes.mongo_restore(conn, a.config, u, sn)  # noqa: E731
            durability = {"mongodb_write_concern": {"w": 1, "j": True},
                          "transactions": "replica set rs0, with_transaction"}
        state = {}

        def before():
            state["fp"] = fp()
            state["snap"] = snap()
            return {"fingerprint_before": state["fp"], "durability": durability}

        def after(infos):
            undo = {"orders": [], "attempted": [], "stock": {}}
            for i in infos:
                u = i.get("undo") or {"orders": [], "stock": {}}
                undo["orders"] += u["orders"]
                undo["attempted"] += u.get("attempted", [])
                for pid, n in u["stock"].items():
                    undo["stock"][pid] = undo["stock"].get(pid, 0) + n
            restore(undo, state["snap"])
            now = fp()
            return {"inserted_orders": len(undo["orders"]),
                    "unconfirmed_order_attempts": len(set(map(str, undo["attempted"]))
                                                      - set(map(str, undo["orders"]))),
                    "stock_decremented": sum(undo["stock"].values()),
                    "fingerprint_after_restore": now, "restore_ok": now == state["fp"]}

        concurrent.run(a, write_pcts=a.write_pcts, container=container, replset=mongo,
                       before_rep=before, after_rep=after)
    finally:
        close(conn)


def parse_args(argv=None):
    ap = concurrent.build_parser(exp="e4", description=__doc__.splitlines()[0])
    ap.set_defaults(clients=str(CLIENTS))
    ap.add_argument("--write-pct", default=",".join(map(str, WRITE_PCTS)),
                    help="percent of operations that are writes, comma-separated")
    a = ap.parse_args(argv)
    a.write_pcts = [int(x) for x in a.write_pct.split(",") if x.strip()]
    return a


if __name__ == "__main__":
    main()
