"""Record storage and index sizes per stage (N04/N05 step 5; input for H4 and E5).

PostgreSQL (``ecom_<stage>`` = PG-default, ``ecom_<stage>_tuned`` = PG-tuned): per table
``pg_table_size`` (data incl. TOAST), ``pg_indexes_size``, ``pg_total_relation_size``, and per
index ``pg_relation_size``. MongoDB (``ecom_<stage>`` = Mongo-baseline, ``ecom_<stage>_opt`` =
Mongo-optimised): per collection ``size`` (uncompressed data), ``storageSize``,
``totalIndexSize`` and each index's size (``collStats``). 1 MB = 1,048,576 bytes.

Needs pg-default (or pg-tuned: same volume) and mongo running. Read-only.

    python -m new.harness.sizes --stage s3
    -> results/processed/pg_index_sizes_s3.csv, results/processed/mongo_index_sizes_s3.csv
"""
import argparse
import csv

import psycopg
from pymongo import MongoClient

from base.common.connect import mongo_uri as base_mongo_uri
from new.harness.runner import REPO, pg_dsn

MB = 1_048_576
FIELDS = ["config", "database", "object", "kind", "bytes", "mb"]


def pg_rows(config, dbname):
    rows = []
    with psycopg.connect(pg_dsn(dbname)) as c:
        for name, data, idx, total in c.execute(
                "SELECT c.relname, pg_table_size(c.oid), pg_indexes_size(c.oid), "
                "pg_total_relation_size(c.oid) FROM pg_class c "
                "JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY 1"):
            rows += [(config, dbname, name, "table_data", data), (config, dbname, name,
                     "table_indexes", idx), (config, dbname, name, "table_total", total)]
        for name, size in c.execute(
                "SELECT indexrelname, pg_relation_size(indexrelid) FROM pg_stat_user_indexes "
                "ORDER BY 1"):
            rows.append((config, dbname, name, "index", size))
        rows.append((config, dbname, "(database)", "database_total",
                     c.execute("SELECT pg_database_size(current_database())").fetchone()[0]))
    return rows


def mongo_rows(config, db):
    rows = []
    for coll in sorted(db.list_collection_names()):
        s = db.command("collStats", coll)
        rows += [(config, db.name, coll, "data_uncompressed", s["size"]),
                 (config, db.name, coll, "storage", s["storageSize"]),
                 (config, db.name, coll, "indexes_total", s["totalIndexSize"])]
        for name, size in sorted(s["indexSizes"].items()):
            rows.append((config, db.name, f"{coll}.{name}", "index", size))
    st = db.command("dbStats")
    rows += [(config, db.name, "(database)", "storage_total", st["storageSize"]),
             (config, db.name, "(database)", "indexes_total", st["indexSize"]),
             (config, db.name, "(database)", "total", st["storageSize"] + st["indexSize"])]
    return rows


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for r in rows:
            w.writerow([*r, f"{r[4] / MB:.3f}"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage", required=True)
    a = ap.parse_args()
    out = REPO / "results" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    pg = pg_rows("pg_default", f"ecom_{a.stage}") + pg_rows("pg_tuned", f"ecom_{a.stage}_tuned")
    mc = MongoClient(base_mongo_uri(), serverSelectionTimeoutMS=5000)
    mg = (mongo_rows("mongo_base", mc[f"ecom_{a.stage}"]) +
          mongo_rows("mongo_opt", mc[f"ecom_{a.stage}_opt"]))
    write(out / f"pg_index_sizes_{a.stage}.csv", pg)
    write(out / f"mongo_index_sizes_{a.stage}.csv", mg)
    for r in pg + mg:
        if r[3] in ("database_total", "total", "indexes_total") and r[2] == "(database)":
            print(f"  {a.stage} {r[0]:11} {r[3]:15} {r[4] / MB:9.2f} MB")
    print(f"wrote results/processed/pg_index_sizes_{a.stage}.csv and "
          f"mongo_index_sizes_{a.stage}.csv")


if __name__ == "__main__":
    main()
