"""
B04 - record the DBMS configuration actually used. Run from the repo root, venv active, with the MongoDB
container running (the PostgreSQL values are read from the newest baseline metadata file):
    python dbms_config.py
Writes docs/dbms_config.md.
"""
import glob
import json
import os
from pathlib import Path

import pymongo

pg = sorted(glob.glob("results/raw/baseline/*_pg_s*.meta.json"))
meta = json.load(open(pg[-1])) if pg else {}
client = pymongo.MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=4000)
ss = client.admin.command("serverStatus")
cache_b = ss["wiredTiger"]["cache"]["maximum bytes configured"]
mver = client.server_info()["version"]
engine = ss.get("storageEngine", {}).get("name", "?")

rows = [
    "# DBMS configuration actually used (tracker B04)", "",
    "Written by `dbms_config.py`. Prepared with an AI assistant (Claude); include in the group's AI assistance disclosure.", "",
    "| Setting | Article (Section 5.1) | This reproduction |", "|---|---|---|",
    f"| PostgreSQL version | 17.5 | {str(meta.get('server', 'n/a')).split(' on ')[0]} |",
    f"| shared_buffers | 128 MB | {meta.get('shared_buffers', 'n/a')} |",
    f"| effective_cache_size | 4 GB | {meta.get('effective_cache_size', 'n/a')} |",
    f"| work_mem | 4 MB | {meta.get('work_mem', 'n/a')} |",
    f"| MongoDB version | 7.0.14 | {mver} |",
    f"| MongoDB storage engine | WiredTiger | {engine} |",
    f"| WiredTiger cache | default, about 3 GB (50% of RAM minus 1 GB) | {cache_b / 1024**3:.2f} GB (default for the container's memory limit) |",
    "", f"PostgreSQL values were read from `{os.path.basename(pg[-1]) if pg else 'n/a'}`. Both servers run with default settings, as in the article.",
    "The containers are limited to 4 CPUs and 6 GB each by `docker/compose.yaml`, so the MongoDB default cache is smaller than the article's.",
]
Path("docs").mkdir(exist_ok=True)
Path("docs/dbms_config.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
print("\n".join(rows))
