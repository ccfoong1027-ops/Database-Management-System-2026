"""N21: the repository layout stays documented and free of secrets and dumps (no database)."""
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def tracked():
    out = subprocess.run(["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True,
                         check=True).stdout
    return [REPO / f for f in out.splitlines()]


def test_every_raw_folder_is_in_the_results_index():
    index = (REPO / "results" / "README.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"`([a-z0-9_]+)`", index))
    folders = {p.name for p in (REPO / "results" / "raw").iterdir() if p.is_dir()}
    assert folders - listed == set(), f"undocumented raw folders: {sorted(folders - listed)}"


def test_every_figure_has_a_caption():
    captions = (REPO / "results" / "figures" / "README.md").read_text(encoding="utf-8")
    for png in (REPO / "results" / "figures").glob("*.png"):
        assert f"`{png.stem}`" in captions, png.name


def test_no_secrets_dumps_or_huge_files_are_tracked():
    for f in tracked():
        name = f.name.lower()
        assert name != ".env" and not name.endswith((".dump", ".archive")), f
        if f.exists():
            assert f.stat().st_size < 50 * 2**20, f"{f} is over 50 MB"


def test_licence_and_notice_exist():
    lic = (REPO / "LICENSE").read_text(encoding="utf-8")
    assert lic.startswith("MIT License") and "NOTICE.md" in lic
    notice = (REPO / "NOTICE.md").read_text(encoding="utf-8")
    assert "Creative Commons Attribution 4.0" in notice and "MIT" in notice


def test_readme_commands_point_at_existing_modules():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    for mod in set(re.findall(r"python -m ((?:new|scripts|base)(?:\.\w+)+)", text)):
        path = REPO / Path(*mod.split("."))
        assert path.with_suffix(".py").exists() or (path / "__init__.py").exists(), mod
