"""
base/common/connect.py - shared connection helpers (tracker BR04). Che Hui's harness imports this.
Reads docker/.env (PG_USER, PG_PASSWORD, MONGO_ADMIN_USER, MONGO_ADMIN_PASSWORD). Never prints passwords.

    from base.common.connect import pg_dsn, mongo_uri
    conn = psycopg2.connect(pg_dsn("ecom_s1"))
    client = pymongo.MongoClient(mongo_uri())              # the plain mongo container
    client = pymongo.MongoClient(mongo_uri(auth=True))     # the mongo-auth container
Host and port can be overridden with PG_HOST, PG_PORT, MONGO_HOST, MONGO_PORT in the environment.
"""
import os
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

_ENV = Path(__file__).resolve().parents[2] / "docker" / ".env"
load_dotenv(_ENV)


def _need(name):
    v = os.environ.get(name)
    if not v:
        raise RuntimeError(f"{name} is not set; check {_ENV}")
    return v


def pg_dsn(dbname):
    host = os.environ.get("PG_HOST", "localhost")
    port = os.environ.get("PG_PORT", "5432")
    return f"host={host} port={port} dbname={dbname} user={_need('PG_USER')} password={_need('PG_PASSWORD')}"


def mongo_uri(auth=False):
    host = os.environ.get("MONGO_HOST", "localhost")
    port = os.environ.get("MONGO_PORT", "27017")
    if not auth:
        return f"mongodb://{host}:{port}/"
    user, pw = quote_plus(_need("MONGO_ADMIN_USER")), quote_plus(_need("MONGO_ADMIN_PASSWORD"))
    return f"mongodb://{user}:{pw}@{host}:{port}/?authSource=admin"


if __name__ == "__main__":
    # self-test; never prints secrets
    print("env file:", _ENV, "| exists:", _ENV.exists())
    print("pg_dsn builds:", pg_dsn("ecom_s1").startswith("host="))
    print("mongo_uri:", mongo_uri())
    try:
        import psycopg2
        psycopg2.connect(pg_dsn("postgres"), connect_timeout=3).close()
        print("PostgreSQL connection: OK")
    except Exception as e:
        print("PostgreSQL connection: not available (", str(e).strip().splitlines()[0][:80], ")")
    try:
        import pymongo
        pymongo.MongoClient(mongo_uri(), serverSelectionTimeoutMS=3000).admin.command("ping")
        print("MongoDB connection: OK")
    except Exception as e:
        print("MongoDB connection: not available (", str(e).strip().splitlines()[0][:80], ")")
