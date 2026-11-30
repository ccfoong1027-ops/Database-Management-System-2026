"""
Change 7: per-stage sizes for countries, cities, streets, brands, categories (article Table 2).
Run from the repo root:  python base/tools/add_dims.py
Edits base/data/generate_data_v6_seeded.py in place (makes a .bak copy first). Safe to run once.
"""
import re, shutil, sys
from pathlib import Path

P = Path("base/data/generate_data_v6_seeded.py")
s = P.read_text(encoding="utf-8")
if "DIMS = " in s:
    sys.exit("Already patched (DIMS found). Nothing to do.")

DIMS = '''
# CHANGE 7 (ours): dimension-table sizes per stage, from Table 2 of the article
DIMS = {
    "s1": dict(countries=10, cities=100, streets=250, brands=130, categories=25),
    "s2": dict(countries=100, cities=500, streets=1000, brands=1000, categories=250),
    "s3": dict(countries=250, cities=1000, streets=2000, brands=2000, categories=250),
}[STAGE]
'''

m = re.findall(r"^\}\[STAGE\][ \t]*$", s, flags=re.M)
if len(m) != 1:
    sys.exit(f"}}[STAGE] line found {len(m)} times; edit by hand")
s = re.sub(r"^\}\[STAGE\][ \t]*$", lambda x: x.group(0) + "\n" + DIMS, s, flags=re.M)

for name, key, old in [("N_COUNTRIES", "countries", 250), ("N_CITIES", "cities", 1000),
                       ("N_STREETS", "streets", 2000), ("N_BRANDS", "brands", 2000),
                       ("N_CATEGORIES", "categories", 250)]:
    pat = rf"^{name}\s*=\s*{old}[ \t]*$"
    if len(re.findall(pat, s, flags=re.M)) != 1:
        sys.exit(f"{name} = {old} not found exactly once; edit by hand")
    s = re.sub(pat, f'{name} = DIMS["{key}"]', s, flags=re.M)

shutil.copy(P, str(P) + ".bak")
P.write_text(s, encoding="utf-8", newline="\n")
print("OK: patched. Backup:", str(P) + ".bak")
