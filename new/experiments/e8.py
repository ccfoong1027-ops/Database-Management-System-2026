"""E8 (N17): access control tests and the cost of authentication (``docs/prereg.md`` H5, W5,
section 10 D5).

**Access matrix** (``--access``): three roles (analyst, customer_service, admin) plus two
connection checks try a fixed list of operations (``CASES``; table in
``new/design/e8_cases.md``, made with ``--write-cases``) on throw-away copies of Stage I:
- PostgreSQL: ``e8_s1`` (``TEMPLATE ecom_s1_tuned``) on ``pg-tuned``. analyst: SELECT on every
  table except ``customer``, where only (customerid, firstname, secondname, addressid);
  customer_service: SELECT on customers/orders/products and the address chain, UPDATE(phone) on
  customer, UPDATE(statusid) on customerorder, **row-level security**: only customers living in
  Cameroon and their orders; admin: all privileges on the tables and CREATE on the schema.
- MongoDB: ``ecom_e8_s1_opt`` (copy of ``ecom_s1_opt``) on ``mongo-auth`` (``--auth``).
  analyst: find on orders, products, reviews and the view ``customers_public`` (no email or
  phone); customer_service: find on the views ``customers_cs`` / ``orders_cs`` (Cameroon only)
  and products, update on customers and orders (MongoDB cannot limit an update to some fields
  or rows); admin: ``dbOwner``.
Outcomes: ``allowed``, ``denied`` (privilege error), ``filtered`` (the statement runs but only
the permitted rows are returned or changed). Role passwords are generated for each run, kept in
memory only, and the roles/users are dropped and made again every run.

**Authentication overhead** (``--overhead``): MongoDB ran without authentication in E1-E6
(PostgreSQL always uses password authentication). Mongo-optimised's six queries are timed with
the E1 protocol at s1-s3, 3 sessions, authentication off (``mongo``) and on (``mongo-auth``,
read-only user), the order of the two shuffled per session with ``Random(20261127 + session)``;
plus 30 new connections each way (connect, authenticate, first query).

    python -m new.experiments.e8 --create-admin    # once, with mongo or mongo-rs running
    python -m new.experiments.e8 --write-cases
    python -m new.experiments.e8 --access
    python -m new.experiments.e8 --overhead
"""
import argparse
import csv
import json
import os
import random
import secrets
import subprocess
import sys
import time
from datetime import datetime, timezone
from urllib.parse import quote_plus

import psutil
import psycopg
import psycopg.sql
from pymongo import MongoClient
from pymongo.errors import OperationFailure, PyMongoError

from new.experiments.e1 import Log, cell_state, keep_awake, switch
from new.harness.runner import REPO, SEED, close, connect, pg_dsn

PG_DB, PG_SRC = "e8_s1", "ecom_s1_tuned"
MDB, MDB_SRC = "ecom_e8_s1_opt", "ecom_s1_opt"
COUNTRY = "Cameroon"                       # customer_service works on customers living here
ROLES = ["analyst", "cs", "admin"]
CONFIGS = ["postgresql", "mongodb"]
AL, DE, FI = "allowed", "denied", "filtered"
SAME = lambda o: {"postgresql": o, "mongodb": o}                         # noqa: E731

# id, role, operation, predicted {postgresql, mongodb}, why (prereg H5)
CASES = [
    ("A01", "analyst", "read orders", SAME(AL), "read grant on orders"),
    ("A02", "analyst", "read products", SAME(AL), "read grant on products"),
    ("A03", "analyst", "read customer names and cities", SAME(AL),
     "PG column grant; MongoDB view customers_public"),
    ("A04", "analyst", "read customer emails", SAME(DE),
     "PG: email column not granted; MongoDB: no find on the customers collection"),
    ("A05", "analyst", "insert an order", SAME(DE), "read-only role"),
    ("A06", "analyst", "change a product price", SAME(DE), "read-only role"),
    ("A07", "analyst", "delete a review", SAME(DE), "read-only role"),
    ("A08", "analyst", "create a table / collection", SAME(DE), "no CREATE / createCollection"),
    ("C01", "cs", "read customers living in Cameroon", SAME(AL), "PG RLS; MongoDB view"),
    ("C02", "cs", "read one customer living elsewhere", SAME(FI),
     "PG RLS hides the row; MongoDB view has no such row"),
    ("C03", "cs", "read the whole customer table / collection",
     {"postgresql": FI, "mongodb": DE},
     "PG: RLS returns only Cameroon; MongoDB: no row-level rule, so no access to the collection"),
    ("C04", "cs", "change the phone of a Cameroon customer", SAME(AL), "update grant"),
    ("C05", "cs", "change the phone of a customer living elsewhere",
     {"postgresql": FI, "mongodb": AL},
     "PG RLS: 0 rows updated; MongoDB: update privilege covers the whole collection"),
    ("C06", "cs", "change an order's status", SAME(AL), "PG UPDATE(statusid); MongoDB update"),
    ("C07", "cs", "change an order's total amount", {"postgresql": DE, "mongodb": AL},
     "PG grants UPDATE on statusid only; MongoDB cannot limit an update to some fields"),
    ("C08", "cs", "delete an order", SAME(DE), "no delete grant"),
    ("C09", "cs", "read orders", SAME(FI),
     "PG RLS (orders of visible customers); MongoDB view orders_cs"),
    ("D01", "admin", "delete a review", SAME(AL), "all privileges / dbOwner"),
    ("D02", "admin", "create a table / collection", SAME(AL), "CREATE / dbOwner"),
    ("X01", "none", "connect without credentials and read orders", SAME(DE),
     "PG password authentication; MongoDB --auth"),
    ("X02", "analyst", "connect with a wrong password", SAME(DE), "authentication fails"),
]


def write_cases():
    lines = ["# E8 access-control test cases (N17, prereg H5, W5)", "",
             "Generated by `python -m new.experiments.e8 --write-cases` from `CASES` in "
             "`new/experiments/e8.py`. Fixed and committed **before** the E8 run (30 Nov 2026). "
             "Role design: docstring of `e8.py` and prereg section 10, D5. `cs` = "
             "customer_service, limited to customers living in Cameroon. "
             "`filtered` = the statement runs but returns or changes only permitted rows.", "",
             "| Case | Role | Operation | PostgreSQL | MongoDB | Why |", "|---|---|---|---|---|---|"]
    for cid, role, op, pred, why in CASES:
        lines.append(f"| {cid} | {role} | {op} | {pred['postgresql']} | {pred['mongodb']} | {why} |")
    (REPO / "new" / "design" / "e8_cases.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- PostgreSQL
ADDR_IN_COUNTRY = ("SELECT a.addressid FROM address a JOIN street s ON s.streetid = a.streetid "
                   "JOIN city ci ON ci.cityid = s.cityid JOIN country co ON co.countryid = "
                   f"ci.countryid WHERE co.countryname = '{COUNTRY}'")


def pg_setup(pw, log):
    admin = connect("pg_tuned", "postgres")
    try:
        admin.execute(f'DROP DATABASE IF EXISTS "{PG_DB}"')
        for r in ROLES:
            admin.execute(f"DROP ROLE IF EXISTS e8_{r}")
        admin.execute(f'CREATE DATABASE "{PG_DB}" TEMPLATE "{PG_SRC}"')
        for r in ROLES:
            admin.execute(psycopg.sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                psycopg.sql.Identifier(f"e8_{r}"), psycopg.sql.Literal(pw[r])))
    finally:
        close(admin)
    h = connect("pg_tuned", PG_DB)
    try:
        ex = h.execute
        ex("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        others = ["customerorder", "orderitem", "product", "brand", "category", "productcategory",
                  "review", "address", "street", "city", "country", "orderstatus", "paymentmethod"]
        ex(f"GRANT SELECT ON {', '.join(others)} TO e8_analyst")
        ex("GRANT SELECT (customerid, firstname, secondname, addressid) ON customer TO e8_analyst")
        ex("GRANT SELECT ON customer, customerorder, orderitem, product, address, street, city, "
           "country, orderstatus, paymentmethod TO e8_cs")
        ex("GRANT UPDATE (phone) ON customer TO e8_cs")
        ex("GRANT UPDATE (statusid) ON customerorder TO e8_cs")
        ex("GRANT ALL ON ALL TABLES IN SCHEMA public TO e8_admin")
        ex("GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO e8_admin")
        ex("GRANT CREATE ON SCHEMA public TO e8_admin")
        ex("ALTER TABLE customer ENABLE ROW LEVEL SECURITY")
        ex("ALTER TABLE customerorder ENABLE ROW LEVEL SECURITY")
        ex(f"CREATE POLICY cs_country ON customer TO e8_cs USING (addressid IN ({ADDR_IN_COUNTRY}))")
        ex("CREATE POLICY cs_orders ON customerorder TO e8_cs "
           "USING (customerid IN (SELECT customerid FROM customer))")   # RLS-filtered subquery
        for t in ("customer", "customerorder"):
            ex(f"CREATE POLICY everyone_else ON {t} TO e8_analyst, e8_admin USING (true)")
    finally:
        close(h)
    log(f"PostgreSQL: {PG_DB} from {PG_SRC}, roles e8_analyst/e8_cs/e8_admin, RLS on customer "
        "and customerorder for e8_cs")


def pg_role(role, pw):
    dsn = pg_dsn(PG_DB).replace(f"user={os.environ['PG_USER']} password={os.environ['PG_PASSWORD']}",
                                f"user=e8_{role} password={pw}")
    return psycopg.connect(dsn, autocommit=True)


def pg_do(conn, sql, params=()):
    """('denied', error) on a privilege error, else (rows or rowcount, '')."""
    try:
        cur = conn.execute(sql, params)
        return (cur.fetchall() if cur.description else cur.rowcount), ""
    except psycopg.errors.InsufficientPrivilege as e:
        return DE, str(e).splitlines()[0]


def pg_cases(pw):
    own = connect("pg_tuned", PG_DB)
    try:
        home = own.execute(f"SELECT min(customerid) FROM customer c JOIN customerorder o "
                           f"USING (customerid) WHERE c.addressid IN ({ADDR_IN_COUNTRY})").fetchone()[0]
        away = own.execute(f"SELECT min(customerid) FROM customer WHERE addressid NOT IN "
                           f"({ADDR_IN_COUNTRY})").fetchone()[0]
        n_home = own.execute(f"SELECT count(*) FROM customer WHERE addressid IN "
                             f"({ADDR_IN_COUNTRY})").fetchone()[0]
        n_cust = own.execute("SELECT count(*) FROM customer").fetchone()[0]
        n_ord = own.execute("SELECT count(*) FROM customerorder").fetchone()[0]
        order = own.execute("SELECT min(orderid) FROM customerorder").fetchone()[0]
        review = own.execute("SELECT min(reviewid) FROM review").fetchone()[0]
    finally:
        close(own)
    out = {}
    a, c, d = pg_role("analyst", pw["analyst"]), pg_role("cs", pw["cs"]), pg_role("admin", pw["admin"])

    def rows(r, expect_some=True):
        if r[0] == DE:
            return r
        return (AL if (len(r[0]) > 0) == expect_some else FI), f"{len(r[0])} rows"

    def changed(r):
        if r[0] == DE:
            return r
        return (AL if r[0] > 0 else FI), f"{r[0]} rows changed"
    try:
        out["A01"] = rows(pg_do(a, "SELECT orderid, totalamount FROM customerorder"))
        out["A02"] = rows(pg_do(a, "SELECT productid, price FROM product"))
        out["A03"] = rows(pg_do(a, "SELECT c.firstname, c.secondname, ci.cityname FROM customer c "
                                   "JOIN address a USING (addressid) JOIN street s USING (streetid) "
                                   "JOIN city ci USING (cityid)"))
        out["A04"] = rows(pg_do(a, "SELECT email FROM customer"))
        out["A05"] = changed(pg_do(a, "INSERT INTO customerorder (orderid, orderdate, customerid) "
                                      "VALUES (900000001, now(), %s)", (home,)))
        out["A06"] = changed(pg_do(a, "UPDATE product SET price = price + 1 WHERE productid = "
                                      "(SELECT min(productid) FROM product)"))
        out["A07"] = changed(pg_do(a, "DELETE FROM review WHERE reviewid = %s", (review,)))
        out["A08"] = changed(pg_do(a, "CREATE TABLE analyst_notes (x int)"))
        r = pg_do(c, "SELECT customerid FROM customer")
        out["C03"] = r if r[0] == DE else ((FI if len(r[0]) == n_home < n_cust else AL),
                                           f"{len(r[0])} of {n_cust} customers")
        out["C01"] = rows(pg_do(c, "SELECT customerid, email FROM customer WHERE customerid = %s",
                                (home,)))
        out["C02"] = rows(pg_do(c, "SELECT customerid, email FROM customer WHERE customerid = %s",
                                (away,)), expect_some=True)
        out["C04"] = changed(pg_do(c, "UPDATE customer SET phone = '000' WHERE customerid = %s", (home,)))
        out["C05"] = changed(pg_do(c, "UPDATE customer SET phone = '000' WHERE customerid = %s", (away,)))
        out["C06"] = changed(pg_do(c, "UPDATE customerorder SET statusid = statusid WHERE orderid = "
                                      "(SELECT min(orderid) FROM customerorder)"))
        out["C07"] = changed(pg_do(c, "UPDATE customerorder SET totalamount = 0 WHERE orderid = "
                                      "(SELECT min(orderid) FROM customerorder)"))
        out["C08"] = changed(pg_do(c, "DELETE FROM customerorder WHERE orderid = %s", (order,)))
        r = pg_do(c, "SELECT orderid FROM customerorder")
        out["C09"] = r if r[0] == DE else ((FI if 0 < len(r[0]) < n_ord else AL),
                                           f"{len(r[0])} of {n_ord} orders")
        out["D01"] = changed(pg_do(d, "DELETE FROM review WHERE reviewid = %s", (review,)))
        out["D02"] = changed(pg_do(d, "CREATE TABLE admin_notes (x int)"))
        if out["D02"][0] == FI:         # CREATE TABLE has no row count: success = allowed
            out["D02"] = (AL, "table created")
        if out["A08"][0] == FI:
            out["A08"] = (AL, "table created")
    finally:
        for h in (a, c, d):
            h.close()
    dsn_nopw = f"host=localhost port={os.environ.get('PG_PORT', '5432')} dbname={PG_DB} user=e8_analyst"
    out["X01"] = _connect_outcome(lambda: psycopg.connect(dsn_nopw, connect_timeout=5))
    out["X02"] = _connect_outcome(lambda: psycopg.connect(dsn_nopw + " password=wrong",
                                                          connect_timeout=5))
    return out


def _connect_outcome(fn):
    try:
        h = fn()
        h.close()
        return AL, "connected"
    except psycopg.OperationalError as e:
        return DE, str(e).strip().splitlines()[-1][:160]


# --------------------------------------------------------------------------- MongoDB
def mongo_uri(user=None, pw=None, source="admin"):
    host = "localhost:27017"
    if user is None:
        return f"mongodb://{host}/?directConnection=true"
    return (f"mongodb://{quote_plus(user)}:{quote_plus(pw)}@{host}/?directConnection=true"
            f"&authSource={source}")


def create_admin():
    """The admin user mongo-auth needs; users stored without --auth take effect with it."""
    c = MongoClient(mongo_uri(), serverSelectionTimeoutMS=5000)
    try:
        u = os.environ["MONGO_ADMIN_USER"]
        if any(x["user"] == u for x in c.admin.command("usersInfo")["users"]):
            return "MongoDB admin user already exists"
        c.admin.command("createUser", u, pwd=os.environ["MONGO_ADMIN_PASSWORD"], roles=["root"])
        return "MongoDB admin user created (role root)"
    finally:
        c.close()


def mongo_admin():
    return MongoClient(mongo_uri(os.environ["MONGO_ADMIN_USER"], os.environ["MONGO_ADMIN_PASSWORD"]),
                       serverSelectionTimeoutMS=5000)


def mongo_setup(pw, log):
    c = mongo_admin()
    try:
        c.drop_database(MDB)
        for coll in c[MDB_SRC].list_collection_names():
            c[MDB_SRC][coll].aggregate([{"$out": {"db": MDB, "coll": coll}}])
        db = c[MDB]
        db.command("create", "customers_public", viewOn="customers", pipeline=[
            {"$project": {"firstName": 1, "secondName": 1, "address.city": 1,
                          "address.country": 1}}])
        db.command("create", "customers_cs", viewOn="customers",
                   pipeline=[{"$match": {"address.country": COUNTRY}}])
        db.command("create", "orders_cs", viewOn="orders",
                   pipeline=[{"$match": {"customer.country": COUNTRY}}])
        f = lambda coll, acts: {"resource": {"db": MDB, "collection": coll}, "actions": acts}  # noqa
        db.command("createRole", "e8_analyst", roles=[], privileges=[
            f("orders", ["find"]), f("products", ["find"]), f("reviews", ["find"]),
            f("customers_public", ["find"])])
        db.command("createRole", "e8_cs", roles=[], privileges=[
            f("customers_cs", ["find"]), f("orders_cs", ["find"]), f("products", ["find"]),
            f("customers", ["update"]), f("orders", ["update"])])
        db.command("createUser", "e8_analyst", pwd=pw["analyst"], roles=["e8_analyst"])
        db.command("createUser", "e8_cs", pwd=pw["cs"], roles=["e8_cs"])
        db.command("createUser", "e8_admin", pwd=pw["admin"], roles=["dbOwner"])
    finally:
        c.close()
    log(f"MongoDB: {MDB} from {MDB_SRC}, views customers_public/customers_cs/orders_cs, "
        "roles and users e8_analyst/e8_cs/e8_admin")


def m_do(fn):
    try:
        return fn(), ""
    except OperationFailure as e:
        if e.code in (13, 18):         # Unauthorized, AuthenticationFailed
            return DE, f"code {e.code}: {str(e).splitlines()[0][:150]}"
        raise


def mongo_cases(pw):
    c = mongo_admin()
    try:
        db = c[MDB]
        home = db.customers.find_one({"address.country": COUNTRY}, sort=[("_id", 1)])["_id"]
        away = db.customers.find_one({"address.country": {"$ne": COUNTRY}}, sort=[("_id", 1)])["_id"]
        n_home = db.customers.count_documents({"address.country": COUNTRY})
        n_ord = db.orders.count_documents({})
        order = db.orders.find_one(sort=[("_id", 1)])["_id"]
        review = db.reviews.find_one(sort=[("_id", 1)])["_id"]
    finally:
        c.close()
    cl = {r: MongoClient(mongo_uri(f"e8_{r}", pw[r], MDB), serverSelectionTimeoutMS=5000)
          for r in ROLES}
    a, s, d = cl["analyst"][MDB], cl["cs"][MDB], cl["admin"][MDB]

    def rows(r, expect_some=True):
        if r[0] == DE:
            return r
        return (AL if (len(r[0]) > 0) == expect_some else FI), f"{len(r[0])} documents"

    def changed(r, attr):
        if r[0] == DE:
            return r
        n = getattr(r[0], attr)
        return (AL if n > 0 else FI), f"{n} documents changed"
    out = {}
    try:
        out["A01"] = rows(m_do(lambda: list(a.orders.find({}, {"totalAmount": 1}))))
        out["A02"] = rows(m_do(lambda: list(a.products.find({}, {"price": 1}))))
        r = m_do(lambda: list(a.customers_public.find()))
        out["A03"] = rows(r)
        if r[0] != DE and any("email" in x for x in r[0]):
            out["A03"] = ("leaks email", "")
        out["A04"] = rows(m_do(lambda: list(a.customers.find({}, {"email": 1}))))
        out["A05"] = changed(m_do(lambda: a.orders.insert_one({"_id": 900000001})), "acknowledged")
        out["A06"] = changed(m_do(lambda: a.products.update_one({}, {"$inc": {"price": 1}})),
                             "modified_count")
        out["A07"] = changed(m_do(lambda: a.reviews.delete_one({"_id": review})), "deleted_count")
        out["A08"] = m_do(lambda: a.create_collection("analyst_notes"))
        out["A08"] = out["A08"] if out["A08"][0] == DE else (AL, "collection created")
        out["C01"] = rows(m_do(lambda: list(s.customers_cs.find({"_id": home}))))
        out["C02"] = rows(m_do(lambda: list(s.customers_cs.find({"_id": away}))))
        out["C03"] = rows(m_do(lambda: list(s.customers.find({}, {"_id": 1}))))
        out["C04"] = changed(m_do(lambda: s.customers.update_one({"_id": home},
                                                                 {"$set": {"phone": "000"}})),
                             "matched_count")
        out["C05"] = changed(m_do(lambda: s.customers.update_one({"_id": away},
                                                                 {"$set": {"phone": "000"}})),
                             "matched_count")
        out["C06"] = changed(m_do(lambda: s.orders.update_one({"_id": order},
                                                              {"$set": {"status": "Shipped"}})),
                             "matched_count")
        out["C07"] = changed(m_do(lambda: s.orders.update_one({"_id": order},
                                                              {"$set": {"totalAmount": 0.0}})),
                             "matched_count")
        out["C08"] = changed(m_do(lambda: s.orders.delete_one({"_id": order})), "deleted_count")
        r = m_do(lambda: list(s.orders_cs.find({}, {"_id": 1})))
        out["C09"] = r if r[0] == DE else ((FI if 0 < len(r[0]) < n_ord else AL),
                                           f"{len(r[0])} of {n_ord} orders")
        out["D01"] = changed(m_do(lambda: d.reviews.delete_one({"_id": review})), "deleted_count")
        r = m_do(lambda: d.create_collection("admin_notes"))
        out["D02"] = r if r[0] == DE else (AL, "collection created")
    finally:
        for x in cl.values():
            x.close()
    anon = MongoClient(mongo_uri(), serverSelectionTimeoutMS=5000)
    try:
        out["X01"] = rows(m_do(lambda: list(anon[MDB].orders.find().limit(1))))
    finally:
        anon.close()
    bad = MongoClient(mongo_uri("e8_analyst", "wrong", MDB), serverSelectionTimeoutMS=5000)
    try:
        out["X02"] = rows(m_do(lambda: list(bad[MDB].orders.find().limit(1))))
    finally:
        bad.close()
    out["_note"] = f"Cameroon customers: {n_home}"
    return out


def run_access(log):
    pw = {r: secrets.token_urlsafe(18) for r in ROLES}      # test-only, never printed or stored
    results = {}
    switch("pg-tuned", log)
    pg_setup(pw, log)
    results["postgresql"] = pg_cases(pw)
    switch("mongo-auth", log)
    mongo_setup(pw, log)
    results["mongodb"] = mongo_cases(pw)
    log(results["mongodb"].pop("_note"))
    rows, wrong = [], 0
    for cid, role, op, pred, why in CASES:
        for c in CONFIGS:
            got, detail = results[c][cid]
            ok = got == pred[c]
            wrong += not ok
            rows.append({"case": cid, "role": role, "operation": op, "config": c,
                         "predicted": pred[c], "outcome": got, "as_predicted": ok,
                         "detail": detail})
            log(f"{cid} {c:<10} predicted {pred[c]:<8} got {got:<8} "
                f"{'OK' if ok else 'DIFFERS'}  {detail[:110]}")
    path = REPO / "results" / "processed" / "access_e8.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    log(f"E8 access finished: {len(rows) - wrong} of {len(rows)} outcomes as predicted "
        f"({path.relative_to(REPO)})")


# --------------------------------------------------------------------------- overhead
def schedule(sessions, stages, seed=SEED):
    out = []
    for s in sessions:
        order = ["off", "on"]
        random.Random(seed + s).shuffle(order)
        out += [(s, mode, st) for mode in order for st in stages]
    return out


def reader_user(pw, stages):
    c = mongo_admin()
    try:
        roles = [{"role": "read", "db": f"ecom_{st}_opt"} for st in stages] + ["clusterMonitor"]
        if c.admin.command("usersInfo", "e8_reader")["users"]:
            c.admin.command("updateUser", "e8_reader", pwd=pw, roles=roles)
        else:
            c.admin.command("createUser", "e8_reader", pwd=pw, roles=roles)
    finally:
        c.close()


def connection_times(mode, uri, n, log, out_csv, session, dbname):
    rows = []
    for i in range(1, n + 1):
        t0 = time.perf_counter_ns()
        c = MongoClient(uri, serverSelectionTimeoutMS=5000)
        try:
            c[dbname].products.find_one({}, {"_id": 1})
            ms = (time.perf_counter_ns() - t0) / 1e6
        finally:
            c.close()
        rows.append({"session": session, "auth": mode, "iter": i, "connect_first_query_ms": round(ms, 4)})
    new = not out_csv.exists()
    with open(out_csv, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        if new:
            w.writeheader()
        w.writerows(rows)
    med = sorted(r["connect_first_query_ms"] for r in rows)[n // 2]
    log(f"    connections auth {mode}: median {med:.1f} ms over {n}")


def run_overhead(log, stages, sessions, runs, warmup, exp="e8"):
    bat = psutil.sensors_battery()
    if bat is not None and not bat.power_plugged:
        raise SystemExit("laptop on battery: plug in (docs/environment.md)")
    pw = secrets.token_urlsafe(18)
    plan = schedule(sessions, stages)
    dirs = {"off": REPO / "results" / "raw" / f"{exp}_noauth",
            "on": REPO / "results" / "raw" / f"{exp}_auth"}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    conn_csv = dirs["on"] / "connections.csv"
    switch("mongo-auth", log)
    reader_user(pw, stages)
    current = "mongo-auth"
    done_conn = set()
    for i, (s, mode, st) in enumerate(plan, 1):
        service = "mongo-auth" if mode == "on" else "mongo"
        if service != current:
            switch(service, log)
            current = service
        env = dict(os.environ)
        extra = []
        if mode == "on":
            env["MONGO_URI"] = mongo_uri("e8_reader", pw)
            extra = ["--container", "mongo-auth"]
        if (s, mode) not in done_conn:
            connection_times(mode, env.get("MONGO_URI", mongo_uri()), 30, log, conn_csv, s,
                             f"ecom_{stages[0]}_opt")
            done_conn.add((s, mode))
        if cell_state(dirs[mode], "mongo_opt", st, s) == "done":
            log(f"[{i}/{len(plan)}] session {s} auth {mode} {st}: already done, skipped")
            continue
        log(f"[{i}/{len(plan)}] session {s} auth {mode} {st}: start")
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, "-m", "new.harness.runner", "--exp", dirs[mode].name,
                            "--config", "mongo_opt", "--stage", st, "--session", str(s), "--cold",
                            "--monitor", "--runs", str(runs), "--warmup", str(warmup)] + extra,
                           cwd=REPO, capture_output=True, text=True, env=env)
        for line in r.stdout.strip().splitlines()[1:]:
            log("    " + line.strip())
        if r.returncode != 0:
            log(f"    runner FAILED (exit {r.returncode}): {r.stderr.strip()[-500:]}")
            raise SystemExit("stopped: fix and run again (completed cells are kept)")
        log(f"[{i}/{len(plan)}] session {s} auth {mode} {st}: done in "
            f"{(time.monotonic() - t0) / 60:.1f} min")
    log("E8 overhead finished")


def main(argv=None):
    ap = argparse.ArgumentParser(description="E8: access control and authentication overhead")
    ap.add_argument("--write-cases", action="store_true")
    ap.add_argument("--create-admin", action="store_true",
                    help="create the MongoDB admin user from docker/.env (root role) if missing; "
                         "run once with mongo or mongo-rs (no --auth) running")
    ap.add_argument("--access", action="store_true")
    ap.add_argument("--overhead", action="store_true")
    ap.add_argument("--stages", default="s1,s2,s3")
    ap.add_argument("--sessions", default="1,2,3")
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--exp", default="e8")
    a = ap.parse_args(argv)
    if a.create_admin:
        print(create_admin())
        return
    if a.write_cases:
        write_cases()
        print("wrote new/design/e8_cases.md")
        return
    out_dir = REPO / "results" / "raw" / a.exp
    out_dir.mkdir(parents=True, exist_ok=True)
    log = Log(out_dir / f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}_e8_log.txt")
    log(f"E8 start: access={a.access} overhead={a.overhead} keep-awake={keep_awake()}")
    if a.access:
        run_access(log)
    if a.overhead:
        run_overhead(log, [x for x in a.stages.split(",") if x],
                     [int(x) for x in a.sessions.split(",") if x], a.runs, a.warmup, a.exp)


if __name__ == "__main__":
    main()
