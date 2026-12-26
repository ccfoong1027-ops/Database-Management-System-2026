import csv
import glob

for path in sorted(glob.glob(r"results\processed\*.csv")):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader, None)

        if header is None:
            continue

        print("=" * 70)
        print(path)
        print("HEADER:", header)

        for i, row in enumerate(reader):
            if i == 2:
                break
            print("ROW:   ", row)