"""Regenerate every processed result, figure and hypothesis verdict from results/raw/ (N19).

    python -m new.analysis.run_all

Order matters (later steps read earlier outputs). Checked 30 Nov 2026: re-running reproduces
every committed file in results/processed/ and results/figures/ byte for byte (bootstrap seed
fixed, SVG ids and dates fixed). The E1 high-CV repeats (`repeats`) read results/raw/e1_repeat.
"""
import subprocess
import sys

from new.analysis.stats import REPO

STEPS = [
    ["summarise", "e1"], ["stats", "e1"], ["repeats"], ["scaling"],
    ["throughput", "e3"], ["throughput", "e4"],
    ["resources", "e1"], ["resources", "e3"], ["resources", "e4"], ["resources_summary"],
    ["write_latency"], ["stats", "e6"], ["auth_overhead"],
    ["figures"], ["hypotheses"],
]


def main():
    for mod, *args in STEPS:
        print(f"== new.analysis.{mod} {' '.join(args)}", flush=True)
        subprocess.run([sys.executable, "-m", f"new.analysis.{mod}", *args], cwd=REPO,
                       check=True)
    print("all analyses regenerated")


if __name__ == "__main__":
    main()
