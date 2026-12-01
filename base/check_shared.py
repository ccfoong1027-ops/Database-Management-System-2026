"""base/check_shared.py - BR07: do the shared pg_default / mongo_base queries match the baseline runner?"""
import sys
from pathlib import Path
import psycopg2, pymongo
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).parent))
from base.common.connect import pg_dsn, mongo_uri
import queries_shared as S

Q = S.build_queries(S.LITERALS)
EXPECT = {
    "s1": {"pg": [55, 31, 364, 4543, 4523, 257], "mongo": [55, 31, 314, 4543, 4523, 257]},
    "s2": {"pg": [411, 583, 639, 50002, 32866, 413], "mongo": [411, 583, 608, 50002, 32866, 413]},
    "s3": {"pg": [438, 1729, 1955, 150559, 98743, 422], "mongo": [438, 1729, 1952, 150559, 98743, 422]},
}
ok = True
mc = pymongo.MongoClient(mongo_uri())
for st in ("s1", "s2", "s3"):
    conn = psycopg2.connect(pg_dsn(f"ecom_{st}"))
    cur = conn.cursor()
    pg, mg = [], []
    for i in range(1, 7):
        cur.execute(Q["pg_default"][f"q{i}"])
        pg.append(len(cur.fetchall()))
        mg.append(len(list(Q["mongo_base"][f"q{i}"](mc[f"ecom_{st}"]))))
    conn.close()
    for name, got in (("pg", pg), ("mongo", mg)):
        same = got == EXPECT[st][name]
        ok &= same
        print(st, name, got, "OK" if same else f"DIFFERENT, expected {EXPECT[st][name]}")
print("\nBR07 RESULT:", "shared queries match the runner" if ok else "differences found, paste this output")