"""E6 driver: schedule and variant bookkeeping (no database)."""
from new.experiments import e6
from new.harness.queries import QUERY_IDS


def test_schedule_covers_every_config_stage_session_once():
    plan = e6.schedule([1, 2, 3], ["s1", "s2", "s3"])
    assert len(plan) == 10 * 3 * 3 == len(set(plan))
    assert {c for _, c, _ in plan} == set(e6.CONFIGS)
    assert plan == e6.schedule([1, 2, 3], ["s1", "s2", "s3"])           # seeded


def test_reference_runs_all_queries_and_variants_only_theirs():
    assert e6.queries_of("pg_tuned") == e6.queries_of("mongo_opt") == QUERY_IDS
    assert e6.queries_of("mongo_opt_nocomputed") == ["q4"]
    assert e6.queries_of("mongo_opt_nocover") == ["q1", "q2", "q5"]
    assert e6.queries_of("pg_tuned_noidx") == QUERY_IDS
    assert sum(len(e6.queries_of(c)) for c in e6.CONFIGS) == 6 + 6 + 6 + 6 + 1 + 6 + 1 + 1 + 1 + 3


def test_index_lists_read_from_the_design_files():
    assert len(e6.MONGO_INDEXES) == 6 and all(i.startswith("ix_q") for i in e6.MONGO_INDEXES)
    assert "ix_customerorder_date_gross" in e6.PG_INDEXES and len(e6.PG_INDEXES) == 14
    assert e6.SERVICE["pg_tuned_noset"] == "pg-default" and e6.SERVICE["mongo_opt_noidx"] == "mongo"
