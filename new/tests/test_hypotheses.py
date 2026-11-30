"""N19 hypothesis verdicts from the committed processed results (no database)."""
import pandas as pd

from new.analysis import hypotheses as hy


def test_every_hypothesis_has_a_verdict_and_known_labels():
    rows = pd.DataFrame(hy.h1() + hy.h2() + hy.h3() + hy.h4() + hy.h5())
    assert set(rows.hypothesis) == {"H1", "H2", "H3", "H4", "H5"}
    assert set(rows.verdict) <= {"supported", "not supported", "not testable", "gap closed",
                                 "gap remains"}
    assert (rows.hypothesis == "H1").sum() == 6          # q4-q6 x s2-s3 (prereg 3)
    assert (rows.hypothesis == "H2").sum() == 18         # 6 queries x 3 stages
    assert (rows.hypothesis == "H3").sum() == 12         # 3 stages x 2 shares x parts a/b


def test_h1_holm_runs_over_h1_tests_only():
    rows = pd.DataFrame(hy.h1())
    tested = rows[rows.verdict != "not testable"]
    assert len(tested) == 2 and tested.evidence.str.contains("m = 6").all()
    assert rows[rows.verdict == "not testable"].evidence.str.contains("600 s").all()
