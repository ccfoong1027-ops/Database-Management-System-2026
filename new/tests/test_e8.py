"""E8 case list and overhead schedule (no database)."""
from new.experiments import e8


def test_case_list_is_complete():
    ids = [c[0] for c in e8.CASES]
    assert len(ids) == len(set(ids)) == 21
    for cid, role, op, pred, why in e8.CASES:
        assert set(pred) == {"postgresql", "mongodb"}, cid
        assert set(pred.values()) <= {"allowed", "denied", "filtered"}, cid
        assert role in ("analyst", "cs", "admin", "none") and op and why
    differ = {c[0] for c in e8.CASES if c[3]["postgresql"] != c[3]["mongodb"]}
    assert differ == {"C03", "C05", "C07"}          # RLS and column granularity (prereg H5)


def test_overhead_schedule_alternates_auth_per_session():
    plan = e8.schedule([1, 2, 3], ["s1", "s2", "s3"])
    assert len(plan) == 18 == len(set(plan))
    for s in (1, 2, 3):
        modes = [m for ss, m, _ in plan if ss == s]
        assert sorted(set(modes)) == ["off", "on"] and modes.count("on") == 3


def test_case_table_matches_the_code():
    text = (e8.REPO / "new" / "design" / "e8_cases.md").read_text(encoding="utf-8")
    for cid, _, op, _, _ in e8.CASES:
        assert f"| {cid} |" in text and op in text
