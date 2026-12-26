import csv

CSV_PATH = r"results\processed\baseline_summary.csv"

# Draft Table V values: (stage, query, pg_mean, pg_sd, mongo_mean, mongo_sd)
# None means the draft shows a timeout
draft = [
    ("s1","select_test1",4.47,0.54,6.54,0.65),
    ("s1","select_test2",2.76,0.78,7.18,0.79),
    ("s1","select_test3",9.39,0.97,14.27,0.93),
    ("s1","select_test4",44.37,5.81,65.40,8.44),
    ("s1","select_test5",17.04,1.82,23492.07,531.27),
    ("s1","select_test6",203.01,9.81,6536.01,109.93),
    ("s2","select_test1",22.16,1.51,64.00,6.85),
    ("s2","select_test2",24.72,3.98,80.33,3.47),
    ("s2","select_test3",25.97,4.31,100.51,10.26),
    ("s2","select_test4",539.54,23.38,661.31,43.21),
    ("s2","select_test5",80.09,10.29,None,None),
    ("s2","select_test6",123.41,5.50,None,None),
    ("s3","select_test1",44.49,3.06,169.31,22.11),
    ("s3","select_test2",32.86,2.47,201.88,23.68),
    ("s3","select_test3",42.69,2.92,323.35,30.42),
    ("s3","select_test4",1096.86,104.11,2743.73,158.53),
    ("s3","select_test5",152.86,7.78,None,None),
    ("s3","select_test6",203.10,11.05,None,None),
]

def close(a, b):
    return abs(float(a) - float(b)) < 0.005

rows = {}
with open(CSV_PATH, newline="") as f:
    for r in csv.DictReader(f):
        rows[(r["stage"], r["query"])] = r

mismatches = 0
for stage, query, pg_m, pg_sd, mg_m, mg_sd in draft:
    r = rows.get((stage, query))
    if r is None:
        print(f"{stage} {query}: NOT IN CSV"); mismatches += 1; continue
    problems = []
    if not close(r["mean_pg_ms"], pg_m): problems.append(f"PG mean csv={r['mean_pg_ms']} draft={pg_m}")
    if not close(r["sd_pg_ms"], pg_sd):  problems.append(f"PG sd csv={r['sd_pg_ms']} draft={pg_sd}")
    if mg_m is None:
        if r["n_mongo"] not in ("0",):  problems.append(f"Mongo csv n={r['n_mongo']}, draft says timeout")
    else:
        if not close(r["mean_mongo_ms"], mg_m): problems.append(f"Mongo mean csv={r['mean_mongo_ms']} draft={mg_m}")
        if not close(r["sd_mongo_ms"], mg_sd):  problems.append(f"Mongo sd csv={r['sd_mongo_ms']} draft={mg_sd}")
    if problems:
        mismatches += 1
        print(f"MISMATCH {stage} {query}: " + "; ".join(problems))
    else:
        print(f"MATCH    {stage} {query}")

print(f"\nDone. Mismatches: {mismatches} of {len(draft)} rows.")