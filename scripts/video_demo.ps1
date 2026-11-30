# N23: the live part of the explanatory video (Che Hui). Run from the repository root with the
# venv active and Docker Desktop open. It pauses before each step so you can talk over it.
# Script and timings: docs/video/n23_video_script.md. Takes about 3 minutes of machine time.
# Demo output goes to results/raw/demo_video, results/raw/demo_e7 and
# results/processed/integrity_demo_e7.csv (all git-ignored); the real results are not touched.
# NEVER open docker\.env on screen (it holds the passwords).

function Wait-Step($title) {
    Write-Host ""
    Write-Host "=== $title ===" -ForegroundColor Cyan
    Read-Host "Press Enter to run" | Out-Null
}

Wait-Step "1. The checks that run before any experiment"
python -m pytest -q new/tests/test_equivalence.py new/tests/test_layout.py

Wait-Step "2. select_test6 at Stage I: Mongo-baseline (lookup) vs Mongo-optimised (extended reference)"
.\docker\switch.ps1 mongo
python -m new.harness.runner --exp demo_video --config mongo_base --stage s1 --queries q6 --runs 3 --warmup 1
python -m new.harness.runner --exp demo_video --config mongo_opt --stage s1 --queries q6 --runs 3 --warmup 1

Wait-Step "3. Integrity tests (E7) on throw-away copies"
python -m new.experiments.e7 --exp demo_e7

Wait-Step "4. The verdicts and two figures"
Get-Content results\processed\hypotheses.md -TotalCount 12
Start-Process results\figures\fig2_h2_ratio_mongo_opt_vs_pg_tuned.png
Start-Process results\figures\fig7_e6_ablation.png
Write-Host "Demo finished." -ForegroundColor Green
