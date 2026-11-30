"""E7 case list and validator file (no database)."""
import json

from new.experiments import e7


def test_case_list_is_complete_and_fixed():
    ids = [c[0] for c in e7.CASES]
    assert ids == [f"I{i:02d}" for i in range(1, 24)]
    for cid, rule, text, pred, why in e7.CASES:
        assert set(pred) == set(e7.CONFIGS), cid
        assert set(pred.values()) <= {"accepted", "rejected", "rolled_back", "partial",
                                      "consistent", "stale"}, cid
        assert rule and text and why
    fk = [c for c in e7.CASES if c[1] == "foreign key"]
    assert all(p["pg_default"] == "rejected" and p["mongo_opt"] == "accepted" for *_, p, _ in fk)


def test_validator_covers_the_four_collections():
    v = json.loads(e7.VALIDATOR.read_text(encoding="utf-8"))
    assert sorted(v) == ["customers", "orders", "products", "reviews"]
    r = v["reviews"]["properties"]["rating"]
    assert (r["minimum"], r["maximum"]) == (1, 5)                 # mirrors PG CHECK
    assert "email" in v["customers"]["required"]                  # mirrors PG NOT NULL
    assert v["products"]["properties"]["stock"]["bsonType"] == ["int", "long"]


def test_case_table_matches_the_code(tmp_path, monkeypatch):
    text = (e7.REPO / "new" / "design" / "e7_cases.md").read_text(encoding="utf-8")
    for cid, _, write, pred, _ in e7.CASES:
        assert f"| {cid} |" in text and write in text
