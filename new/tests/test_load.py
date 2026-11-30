"""Tests of the E3/E4 multi-client harness (load, writes, pools, throughput). No database.

    python -m pytest new/tests/test_load.py -q
"""
import random
from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest
import yaml

from new.analysis import throughput as tp
from new.analysis.summarise import pctl
from new.harness import concurrent, load, mixed, pools, writes
from new.harness.queries import LITERALS, QUERY_IDS
from new.harness.runner import COLS, SEED


# --- columns, choose, seeds -----------------------------------------------------------------

def test_load_cols():
    assert load.LOAD_COLS == COLS + ["client", "write_pct", "attempts"]


def test_choose_keeps_streams_aligned():
    a, b = random.Random(5), random.Random(5)
    for _ in range(3):
        load.choose(a, 0)
        load.choose(b, 30)
    assert a.random() == b.random()


def test_choose_extremes():
    rng = random.Random(1)
    assert all(load.choose(rng, 0)[0] == "read" for _ in range(2000))
    assert all(load.choose(rng, 100)[0] == "write" for _ in range(2000))


def test_choose_mix_and_reproducibility():
    n = 20_000
    rng = random.Random(7)
    ops = [load.choose(rng, 30) for _ in range(n)]
    writes_ = [o for o in ops if o[0] == "write"]
    assert abs(len(writes_) / n - 0.30) < 0.015
    orders = sum(o[1] == "order" for o in writes_)
    assert abs(orders / len(writes_) - 0.5) < 0.05
    assert {o[1] for o in writes_} == {"order", "stock"}
    reads = [o for o in ops if o[0] == "read"]
    counts = {q: sum(o[1] == q for o in reads) for q in QUERY_IDS}
    assert all(abs(c / len(reads) - 1 / 6) < 0.02 for c in counts.values()), counts
    assert all(0 <= o[2] < 1 for o in reads)
    rng2 = random.Random(7)
    assert ops == [load.choose(rng2, 30) for _ in range(n)]


def test_client_seeds_differ():
    s1, s2 = random.Random(SEED + 1), random.Random(SEED + 2)
    assert [s1.random() for _ in range(5)] != [s2.random() for _ in range(5)]


# --- writes ---------------------------------------------------------------------------------

PRODUCTS = {pid: {"price": 10.0 + 7.35 * pid} for pid in range(1, 21)}
CUSTOMERS = [(i, 100 + i) for i in range(1, 11)]


def test_draw_order_deterministic():
    a = writes.draw_order(random.Random(3), CUSTOMERS, PRODUCTS)
    b = writes.draw_order(random.Random(3), CUSTOMERS, PRODUCTS)
    assert a == b


def test_draw_order_invariants():
    rng = random.Random(11)
    sizes = set()
    for _ in range(500):
        cust, items, payment, total, gross = writes.draw_order(rng, CUSTOMERS, PRODUCTS)
        assert cust in CUSTOMERS and payment in writes.PAYMENT_METHODS
        sizes.add(len(items))
        assert 1 <= len(items) <= 5
        ids = [i["productID"] for i in items]
        assert ids == sorted(set(ids))
        for i in items:
            assert 1 <= i["quantity"] <= 5
            assert 0 <= i["discount"] <= 0.2 * i["unitPrice"] + 1e-9
            assert i["unitPrice"] == PRODUCTS[i["productID"]]["price"]
        assert gross == round(sum(i["unitPrice"] * i["quantity"] for i in items), 2)
        assert total == round(sum(round(i["quantity"] * (i["unitPrice"] - i["discount"]), 2)
                                  for i in items), 2)
        assert total <= gross + 1e-9
    assert sizes == {1, 2, 3, 4, 5}


def test_draw_order_small_product_pool():
    _, items, *_ = writes.draw_order(random.Random(1), CUSTOMERS, {1: {"price": 5.0},
                                                                    2: {"price": 6.0}})
    assert 1 <= len(items) <= 2


def test_aligned_keeps_pool_order_and_raises():
    pool = {"customers": [{"customerID": 3}, {"customerID": 1}, {"customerID": 2}]}
    found = {1: "a", 2: "b", 3: "c"}
    assert writes.aligned(pool, found, "customerID") == ["c", "a", "b"]
    with pytest.raises(RuntimeError):
        writes.aligned(pool, {1: "a", 2: "b"}, "customerID")


def test_undo():
    u = writes.Undo()
    u.dec(5, 2)
    u.dec(5, 3)
    u.dec(7, 1)
    u.orders.append(99)
    assert u.stock == {5: 5, 7: 1}
    u.attempted.append(98)
    assert u.to_dict() == {"orders": [99], "attempted": [98], "stock": {5: 5, 7: 1}}


# --- query_specs ----------------------------------------------------------------------------

def fake_pools(q4=None):
    return {"reads": {
        "q1": [{"city": "Alpha"}, {"city": "Beta"}],
        "q2": [{"brand_prefix": "B"}],
        "q3": [{"categories": ["Under", "Side"]}],
        "q4": q4 or [{}],
        "q5": [{"rating_below": 4}],
        "q6": [{"country": "Latvia", "payment": "Cash on Delivery"}],
    }}


def test_query_specs_pg_and_mongo():
    for config in ("pg_default", "pg_tuned"):
        specs = load.query_specs(config, fake_pools())
        assert sorted(specs) == QUERY_IDS
        assert all(isinstance(s, str) for v in specs.values() for s in v)
        assert len(specs["q1"]) == 2
        assert "'Alpha'" in specs["q1"][0] and "'Beta'" in specs["q1"][1]
        assert "'Latvia'" in specs["q6"][0]
    for config in ("mongo_base", "mongo_opt"):
        specs = load.query_specs(config, fake_pools())
        assert sorted(specs) == QUERY_IDS
        assert all(callable(s) for v in specs.values() for s in v)


class FakeColl:
    def __init__(self, log):
        self.log = log

    def find(self, *args, **kw):
        self.log.append(args)

    def aggregate(self, pipeline, **kw):
        self.log.append(pipeline)


class FakeDb:
    def __init__(self):
        self.log = []
        self.orders = FakeColl(self.log)


def test_mongo_q4_dates_come_from_the_pool():
    p = fake_pools([{"date_from": "2023-03-01", "date_to": "2024-02-29"}])
    db = FakeDb()
    load.query_specs("mongo_opt", p)["q4"][0](db)
    win = db.log[0][0]["orderDate"]
    assert win["$gte"] == datetime(2023, 3, 1) and win["$lte"] == datetime(2024, 2, 29)
    db = FakeDb()
    load.query_specs("mongo_base", p)["q4"][0](db)
    win = db.log[0][0]["$match"]["orderDate"]
    assert win["$gte"] == datetime(2023, 3, 1) and win["$lte"] == datetime(2024, 2, 29)
    # without a q4 override the Table 3 literals apply
    db = FakeDb()
    load.query_specs("mongo_opt", fake_pools())["q4"][0](db)
    assert db.log[0][0]["orderDate"]["$gte"] == datetime.fromisoformat(LITERALS["date_from"])


# --- pools ----------------------------------------------------------------------------------

def test_one_year():
    assert pools._one_year(date(2024, 3, 1)) == {"date_from": "2024-03-01",
                                                 "date_to": "2025-02-28"}
    assert pools._one_year(date(2024, 12, 1)) == {"date_from": "2024-12-01",
                                                  "date_to": "2025-11-30"}
    assert pools._one_year(date(2023, 3, 1)) == {"date_from": "2023-03-01",
                                                 "date_to": "2024-02-29"}
    assert pools._one_year(date(2024, 1, 1)) == {"date_from": "2024-01-01",
                                                 "date_to": "2024-12-31"}


def test_pools_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "config.yaml"
    common = {"built_from": ["s1", "s2"], "seed": SEED, "reads": {"q1": [{"city": "Nandu"}]}}
    w1, w2 = {"customers": [], "products": [1, 2]}, {"customers": [], "products": [7]}
    pools.save({**common, "writes_by_stage": {"s1": w1, "s2": w2}}, ["s1", "s2"], path=path)
    assert yaml.safe_load(path.read_text(encoding="utf-8"))["_comment"]
    assert pools.load_pools("s1", path=path) == {**common, "writes": w1}   # reads shared,
    assert pools.load_pools("s2", path=path) == {**common, "writes": w2}   # writes per stage
    pools.save({"x": 1, "writes_by_stage": {"s3": {"products": []}}}, ["s3"], path=path)
    assert pools.load_pools("s3", path=path) == {"x": 1, "writes": {"products": []}}
    assert pools.load_pools("s1", path=path) == {**common, "writes": w1}  # keeps the others


def test_load_pools_missing(tmp_path):
    with pytest.raises(SystemExit):
        pools.load_pools("s9", path=tmp_path / "nope.yaml")
    path = tmp_path / "config.yaml"
    pools.save({"x": 1, "writes_by_stage": {"s1": {}}}, ["s1"], path=path)
    with pytest.raises(SystemExit):
        pools.load_pools("s2", path=path)


# --- throughput -----------------------------------------------------------------------------

def _row(file, phase, ok, lat, query="q1", session=1, window=10.0, config="pg_tuned"):
    return {"run_id": "r", "exp": "e3", "config": config, "stage": "t0", "query": query,
            "phase": phase, "iter": 1, "session": session, "clients": 4, "op_type": "read",
            "start_ts": "", "latency_ms": lat, "rows": 1, "ok": ok, "error": "" if ok else "x",
            "client": 1, "write_pct": 0, "attempts": "", "window_s": window, "file": file}


@pytest.fixture
def df():
    rows = []
    rows += [_row("a", "measured", 1, float(i + 1)) for i in range(20)]
    rows += [_row("a", "measured", 0, 9999.0) for _ in range(2)]
    rows += [_row("a", "rampup", 1, 5000.0), _row("a", "tail", 1, 5000.0)]
    rows += [_row("b", "measured", 1, 100.0 + i, session=2) for i in range(40)]
    rows += [_row("b", "measured", 1, 50.0, query="q2", session=2)]
    return pd.DataFrame(rows)


def test_per_rep(df):
    r = tp.per_rep(df).set_index("file")
    assert r.loc["a", "ok_ops"] == 20 and r.loc["a", "failed"] == 2
    assert r.loc["a", "ops_per_s"] == pytest.approx(2.0)
    assert r.loc["b", "ok_ops"] == 41 and r.loc["b", "failed"] == 0
    assert r.loc["b", "ops_per_s"] == pytest.approx(4.1)


def test_throughput(df):
    t = tp.throughput(df)
    assert len(t) == 1
    t = t.iloc[0]
    assert t["reps"] == 2 and t["failed"] == 2
    assert t["ops_per_s_mean"] == pytest.approx(3.05)
    assert t["ops_per_s_min"] == pytest.approx(2.0)
    assert t["ops_per_s_max"] == pytest.approx(4.1)
    x = np.array([i + 1.0 for i in range(20)] + [100.0 + i for i in range(40)] + [50.0])
    assert t["n"] == len(x)
    for q, col in ((50, "p50_ms"), (95, "p95_ms"), (99, "p99_ms")):
        assert t[col] == pytest.approx(pctl(x, q))
    assert t["p99_ms"] < 5000


def test_empty_rep_counts_as_zero_and_stops_are_not_failures(df):
    stop = "TIMEOUT (window end): x"
    extra = [_row("c", "rampup", 1, 3.0, session=3), _row("c", "tail", 0, 70000.0, session=3)]
    extra[1]["error"] = stop
    m = _row("a", "measured", 0, 9999.0)
    m["error"] = stop
    d = pd.concat([df, pd.DataFrame(extra + [m])], ignore_index=True)
    r = tp.per_rep(d).set_index("file")
    assert r.loc["c", "ops_per_s"] == 0 and r.loc["c", "ok_ops"] == 0
    assert r.loc["c", "stopped"] == 1 and r.loc["c", "failed"] == 0
    assert r.loc["a", "failed"] == 2 and r.loc["a", "stopped"] == 1
    t = tp.throughput(d).iloc[0]
    assert t["reps"] == 3 and t["ops_per_s_min"] == 0
    assert t["ops_per_s_mean"] == pytest.approx((2.0 + 4.1 + 0) / 3)
    assert t["failed"] == 2 and t["stopped"] == 2
    only = tp.throughput(pd.DataFrame(extra)).iloc[0]
    assert only["reps"] == 1 and only["n"] == 0 and only["ops_per_s_mean"] == 0


def test_latency_by_query(df):
    lat = tp.latency_by_query(df).set_index("query")
    assert lat.loc["q2", "n"] == 1 and lat.loc["q2", "p50_ms"] == pytest.approx(50.0)
    x = [i + 1.0 for i in range(20)] + [100.0 + i for i in range(40)]
    assert lat.loc["q1", "n"] == 60
    assert lat.loc["q1", "p95_ms"] == pytest.approx(pctl(x, 95))


# --- command-line defaults ------------------------------------------------------------------

def test_concurrent_parser_defaults():
    a = concurrent.build_parser().parse_args(["--config", "pg_tuned", "--stage", "s1"])
    assert a.clients == "1,4,8,16,32" and a.reps == 5 and a.ramp == 10 and a.window == 60
    assert a.exp == "e3"


def test_mixed_parse_args_defaults():
    a = mixed.parse_args(["--config", "pg_tuned", "--stage", "s1"])
    assert a.clients == "8" and a.write_pcts == [0, 10, 30] and a.exp == "e4"
    a = mixed.parse_args(["--config", "mongo_opt", "--stage", "t0", "--write-pct", "10"])
    assert a.write_pcts == [10]
