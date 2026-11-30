"""N20: every figure and the tables build from the committed processed results."""
from new.analysis import figures


def test_all_figures_and_tables_build(tmp_path, monkeypatch):
    monkeypatch.setattr(figures, "OUT", tmp_path)
    figures.main()
    pngs = sorted(p.name for p in tmp_path.glob("*.png"))
    assert len(pngs) == 7 and len(list(tmp_path.glob("*.svg"))) == 7
    text = (tmp_path / "tables.md").read_text(encoding="utf-8")
    assert "Table A" in text and "Table B" in text and "Table C" in text


def test_fixed_colour_and_marker_per_configuration():
    assert list(figures.COLOR) == figures.CONFIGS == list(figures.MARKER) == list(figures.HATCH)
    assert len(set(figures.COLOR.values())) == len(set(figures.MARKER.values())) == 4
