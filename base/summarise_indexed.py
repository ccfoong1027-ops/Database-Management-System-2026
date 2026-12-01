"""
base/summarise_indexed.py - B23: Table 6-style summary from results/raw/indexed/*.csv (newest file per database).
Run from the repo root, venv active:  python base\\summarise_indexed.py
Relative change = (baseline mean - indexed mean) / baseline mean x 100, as in the article's Table 6.
"""
import csv
import glob
import os
import statistics as st
from collections import defaultdict

ART = {("pg", "select_test2"): -2.78, ("mongo", "select_test2"): 0.00,
       ("pg", "select_test4"): 0.22, ("mongo", "select_test4"): 1.09}
print("| DBMS | Query | Baseline mean (ms) | Baseline sd | Indexed mean (ms) | Indexed sd | Change % | Article change % |")
print("|---|---|---|---|---|---|---|---|")
for db in ("pg", "mongo"):
    files = sorted(glob.glob(f"results/raw/indexed/*_{db}_s3.csv"))
    if not files:
        print(f"| {db} | (no file) | | | | | | |")
        continue
    t = defaultdict(list)
    with open(files[-1], newline="") as fh:
        for r in csv.DictReader(fh):
            if int(r["run"]) > 2:
                t[(r["query"], r["phase"])].append(float(r["ms"]))
    for q in ("select_test2", "select_test4"):
        b, i = t[(q, "baseline")], t[(q, "indexed")]
        bm, im = st.mean(b), st.mean(i)
        print(f"| {'PostgreSQL' if db == 'pg' else 'MongoDB'} | {q} | {bm:.2f} | {st.stdev(b):.2f} | {im:.2f} | {st.stdev(i):.2f} | {(bm-im)/bm*100:.2f} | {ART[(db, q)]:.2f} |")
    print(f"<!-- {os.path.basename(files[-1])} -->")
