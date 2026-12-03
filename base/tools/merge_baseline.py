"""Merge the Nov-29 full Mongo baseline with the select_test5/6 rerun into a new newest CSV.
Originals are kept. Run from repo root: python base\\tools\\merge_baseline.py"""
import csv, glob
from datetime import datetime
RERUN = {"select_test5", "select_test6"}
ts = datetime.now().strftime("%Y%m%d-%H%M%S")
for st in ("s1", "s2", "s3"):
    files = sorted(glob.glob(f"results/raw/baseline/*_mongo_{st}.csv"))
    full = [f for f in files if f.replace("/", "\\").split("\\")[-1].startswith("20261129")][-1]
    part = files[-1]
    if part == full:
        print(st, "no rerun file found, skipped"); continue
    out = []
    with open(full, newline="") as f:
        r = csv.reader(f); head = next(r)
        out += [row for row in r if row[3] not in RERUN]
    with open(part, newline="") as f:
        r = csv.reader(f); next(r)
        out += [row for row in r if row[3] in RERUN]
    out.sort(key=lambda row: (row[3], int(row[4])))
    name = f"results/raw/baseline/{ts}_mongo_{st}.csv"
    with open(name, "w", newline="") as f:
        w = csv.writer(f); w.writerow(head); w.writerows(out)
    print(st, "merged ->", name, len(out), "rows")