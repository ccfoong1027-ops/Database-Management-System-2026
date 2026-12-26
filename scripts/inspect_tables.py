import csv
import os

DATA_DIR = r"results\processed"

def read_csv(filename):
    path = os.path.join(DATA_DIR, filename)

    if not os.path.exists(path):
        print(f"\nFILE NOT FOUND: {filename}")
        return []

    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def show_file(filename, condition=None):
    rows = read_csv(filename)

    if condition:
        rows = [r for r in rows if condition(r)]

    print("\n" + "=" * 90)
    print(filename)
    print("Rows found:", len(rows))
    print("=" * 90)

    for row in rows:
        print(row)


stage3 = lambda r: r.get("stage", "").lower() == "s3"

# ==================================================
# TABLE VIII - E1
# ==================================================

print("\n\nTABLE VIII - E1")

show_file("stats_e1.csv", stage3)
show_file("stats_e6.csv", stage3)
show_file("summary_e1.csv", stage3)


# ==================================================
# TABLE IX(a) - E3 THROUGHPUT
# ==================================================

print("\n\nTABLE IX(a) - E3 THROUGHPUT")

show_file(
    "throughput_e3.csv",
    lambda r: stage3(r) and r["write_pct"] == "0"
)

show_file(
    "resources_e3.csv",
    lambda r: stage3(r) and r["write_pct"] == "0"
)


# ==================================================
# TABLE IX(b) - E4 MIXED LOAD
# ==================================================

print("\n\nTABLE IX(b) - E4 MIXED LOAD")

show_file(
    "throughput_e4.csv",
    lambda r: stage3(r) and r["clients"] == "8"
)

show_file(
    "resources_e4.csv",
    lambda r: stage3(r) and r["clients"] == "8"
)


# ==================================================
# TABLE X - E5 STORAGE
# ==================================================

print("\n\nTABLE X - E5 STORAGE")

show_file("storage_cost_e5.csv", stage3)

show_file("pg_index_sizes_s3.csv")
show_file("mongo_index_sizes_s3.csv")

print("\n\nEXTRACTION COMPLETED.")