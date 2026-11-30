"""E4 driver: schedule, restart bookkeeping and data checks (no database)."""
import json

from new.experiments import e4


def test_schedule_order_and_size():
    plan = e4.schedule(["s1", "s2", "s3"], [0, 10, 30])
    assert len(plan) == 36
    configs = list(dict.fromkeys(c for c, _, _ in plan))
    assert configs == ["mongo_opt", "pg_tuned", "mongo_base", "pg_default"]   # as E3
    assert plan[:4] == [("mongo_opt", "s1", 0), ("mongo_opt", "s1", 10),
                        ("mongo_opt", "s1", 30), ("mongo_opt", "s2", 0)]


def test_mongo_runs_on_replica_set():
    assert e4.E4_SERVICE["mongo_opt"] == e4.E4_SERVICE["mongo_base"] == "mongo-rs"
    assert e4.E4_SERVICE["pg_tuned"] == "pg-tuned"


def _meta(d, name, fp, ok=True):
    (d / f"{name}.csv").write_text("x", encoding="utf-8")
    (d / f"{name}.meta.json").write_text(json.dumps({"fingerprint_before": fp,
                                                     "restore_ok": ok}), encoding="utf-8")


def test_done_reps_and_orphans(tmp_path):
    fp = {"orders": 5}
    _meta(tmp_path, "t1_pg_tuned_s1_c8_w10_r1", fp)
    _meta(tmp_path, "t2_pg_tuned_s1_c8_w10_r2", fp)
    (tmp_path / "t3_pg_tuned_s1_c8_w10_r3.csv").write_text("x", encoding="utf-8")
    (tmp_path / "t3_pg_tuned_s1_c8_w10_r3.resources.csv").write_text("x", encoding="utf-8")
    done, orphans = e4.done_reps(tmp_path, "pg_tuned", "s1", 10)
    assert done == [1, 2] and [f.name for f in orphans] == ["t3_pg_tuned_s1_c8_w10_r3.csv"]
    assert e4.done_reps(tmp_path, "pg_tuned", "s1", 30) == ([], [])


def test_check_level(tmp_path):
    fp = {"orders": 5, "stock": 100}
    _meta(tmp_path, "t1_mongo_opt_s1_c8_w0_r1", fp)
    _meta(tmp_path, "t2_mongo_opt_s1_c8_w10_r1", fp)
    assert e4.check_level(tmp_path, "mongo_opt", "s1") == []
    _meta(tmp_path, "t3_mongo_opt_s1_c8_w30_r1", {"orders": 6, "stock": 100})
    _meta(tmp_path, "t4_mongo_opt_s1_c8_w30_r2", fp, ok=False)
    p = e4.check_level(tmp_path, "mongo_opt", "s1")
    assert len(p) == 2 and any("restore_ok" in x for x in p) and any("differs" in x for x in p)
    assert e4.check_level(tmp_path, "mongo_opt", "s2") == []
