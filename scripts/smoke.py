"""Check that Python can reach PostgreSQL and MongoDB. Run from the repository root."""
import os

import psycopg
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("docker/.env")
user, pw = os.environ["PG_USER"], os.environ["PG_PASSWORD"]

try:
    with psycopg.connect(host="localhost", port=5432, user=user, password=pw,
                         dbname="postgres", connect_timeout=3) as conn:
        print("PostgreSQL:", conn.execute("SELECT version()").fetchone()[0])
except psycopg.OperationalError as e:
    print("PostgreSQL not reachable (is a pg profile running?):", e)

try:
    client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=3000)
    print("MongoDB:", client.server_info()["version"])
except Exception as e:
    print("MongoDB not reachable (is the mongo profile running?):", e)
