"""The two E4 write operations for all four configurations (``docs/prereg.md`` W3).

- **order**: insert one order with 1–5 items (products and quantities 1–5 drawn from the pool)
  and decrement each item's product stock, in **one transaction**. Gross total
  SUM(unitPrice * quantity) is computed by the application and stored where the design stores
  it (PG-tuned ``grosstotal``, Mongo-optimised ``grossTotal``; ``new/design/pg_tuned.md`` 4,
  ``mongo_opt.md`` 6). ``totalAmount`` subtracts the discount, like the generator.
- **stock**: decrement one product's stock by 1 (single statement).

Stock is decremented **without a "not below 0" guard**: the schema has no CHECK on stock, and
with a guard the 20 pool products (stock 0–100) ran out within seconds on test data, after which
most writes changed nothing (28 Nov smoke test: 651 of 769 stock writes were no-ops). Without it
every write does the same work in every configuration; all changes are undone after each
repetition. Integrity rules are tested separately in E7.

Durability: PostgreSQL ``synchronous_commit=on`` and ``fsync=on`` (checked and recorded);
MongoDB write concern ``w:1, j:true`` on the replica set ``rs0`` (container ``mongo-rs``).
MongoDB transactions use ``ClientSession.with_transaction`` (the driver's standard retry of
transient errors); the attempts are counted. PostgreSQL updates products in ascending id
order, so two orders cannot deadlock.

Every writer remembers what it changed (``undo``), and ``restore`` puts the database back after
a repetition, so later experiments see the same data. ``fingerprint`` checks that it worked.

Restore does not rely on ``undo`` alone (30 Nov, E4): a write still running at the window end is
stopped by a client-side timeout, and if that happens while MongoDB is committing, the server
commits but the client never learns it, so the change is missing from ``undo``. Therefore
``snapshot`` records, before each repetition, the stock of the pool products (the only products
any write touches) and the highest order id, and ``restore`` sets those stocks back and deletes
every order that may have been inserted: PostgreSQL orders above the old highest id;
MongoDB orders whose ``_id`` a writer drew *before* trying the insert (``undo.attempted``), and for
Mongo-optimised every ``_id`` at or above ``MONGO_OPT_ID_BASE``.
"""
from datetime import datetime, timezone

from bson import ObjectId
from pymongo import WriteConcern
from pymongo.read_concern import ReadConcern

PAYMENT_METHODS = ["Credit Card", "PayPal", "Bank Transfer", "Cash on Delivery"]
NEW_STATUS = "Pending"
JOURNALED = WriteConcern(w=1, j=True)
MONGO_OPT_ID_BASE = 10**12           # new Mongo-optimised order _id: base + client*10**7 + seq


def aligned(pool, found, key):
    """Customer records in the pool's order, so every configuration draws the same customer
    for the same random number (PG/Mongo-optimised by customerID, Mongo-baseline by email)."""
    out = []
    for c in pool["customers"]:
        if c[key] not in found:
            raise RuntimeError(f"pool customer {c[key]!r} not found in the database")
        out.append(found[c[key]])
    return out


def draw_order(rng, customers, products):
    """Draw one order's contents; the same rng sequence gives the same orders everywhere."""
    cust = rng.choice(customers)
    k = rng.randint(1, min(5, len(products)))
    items = []
    for pid in sorted(rng.sample(sorted(products), k)):
        price = products[pid]["price"]
        items.append({"productID": pid, "quantity": rng.randint(1, 5),
                      "discount": round(rng.uniform(0, price * 0.2), 2), "unitPrice": price})
    payment = rng.choice(PAYMENT_METHODS)
    total = round(sum(round(i["quantity"] * (i["unitPrice"] - i["discount"]), 2)
                      for i in items), 2)
    gross = round(sum(i["unitPrice"] * i["quantity"] for i in items), 2)
    return cust, items, payment, total, gross


class Undo:
    def __init__(self):
        self.orders = []          # inserted order keys (commit confirmed)
        self.attempted = []       # MongoDB: order _ids drawn before each insert attempt
        self.stock = {}           # productID -> total decremented (confirmed)

    def dec(self, pid, n):
        self.stock[pid] = self.stock.get(pid, 0) + n

    def to_dict(self):
        return {"orders": self.orders, "attempted": self.attempted, "stock": self.stock}


# ----------------------------------------------------------------------------- PostgreSQL

class PgWriter:
    def __init__(self, conn, config, pool):
        self.conn, self.tuned = conn, config == "pg_tuned"
        self.undo, self.attempts = Undo(), 0
        with conn.cursor() as cur:
            ids = [c["customerID"] for c in pool["customers"]]
            cur.execute("SELECT customerid, addressid FROM customer WHERE customerid = ANY(%s)",
                        (ids,))
            addr = dict(cur.fetchall())
            self.customers = aligned(pool, addr, "customerID")   # (customerid, addressid)
            self.customers = [(c, a) for c, a in zip(ids, self.customers)]
            cur.execute("SELECT productid, price FROM product WHERE productid = ANY(%s)",
                        (pool["products"],))
            self.products = {p: {"price": float(pr)} for p, pr in cur.fetchall()}
            if len(self.products) != len(pool["products"]):
                raise RuntimeError("pool products missing from the database")
            cur.execute("SELECT methodname, methodid FROM paymentmethod")
            self.methods = dict(cur.fetchall())
            cur.execute("SELECT statusid FROM orderstatus WHERE statusname = %s", (NEW_STATUS,))
            self.status = cur.fetchone()[0]

    def order(self, rng):
        (cid, addr), items, payment, total, gross = draw_order(rng, self.customers,
                                                               self.products)
        self.attempts += 1
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        dec = []
        with self.conn.transaction(), self.conn.cursor() as cur:
            cols = "customerid, orderdate, statusid, shippingaddressid, totalamount, paymentmethodid"
            vals = [cid, now, self.status, addr, total, self.methods[payment]]
            if self.tuned:
                cols += ", grosstotal"
                vals.append(gross)
            cur.execute(f"INSERT INTO customerorder ({cols}) VALUES "
                        f"({', '.join(['%s'] * len(vals))}) RETURNING orderid", vals)
            oid = cur.fetchone()[0]
            cur.executemany("INSERT INTO orderitem (orderid, productid, quantity, unitprice, "
                            "discount) VALUES (%s, %s, %s, %s, %s)",
                            [(oid, i["productID"], i["quantity"], i["unitPrice"], i["discount"])
                             for i in items])
            for i in items:                                   # ascending productID
                cur.execute("UPDATE product SET stock = stock - %s WHERE productid = %s",
                            (i["quantity"], i["productID"]))
                if cur.rowcount == 1:
                    dec.append((i["productID"], i["quantity"]))
        self.undo.orders.append(oid)                          # only after commit
        for pid, n in dec:
            self.undo.dec(pid, n)
        return 1 + len(items)

    def stock(self, rng):
        pid = rng.choice(sorted(self.products))
        self.attempts += 1
        with self.conn.cursor() as cur:
            cur.execute("UPDATE product SET stock = stock - 1 WHERE productid = %s", (pid,))
            n = cur.rowcount
        if n == 1:
            self.undo.dec(pid, 1)
        return n


def pg_snapshot(conn, products):
    with conn.cursor() as cur:
        cur.execute("SELECT productid, stock FROM product WHERE productid = ANY(%s)",
                    (list(products),))
        stock = {int(p): int(s) for p, s in cur.fetchall()}
        cur.execute("SELECT COALESCE(max(orderid), 0) FROM customerorder")
        return {"stock": stock, "max_order_id": int(cur.fetchone()[0])}


def pg_restore(conn, undo, snap):
    """Delete every order above the snapshot's highest id and set the pool stocks back."""
    top = snap["max_order_id"]
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM orderitem WHERE orderid > %s", (top,))
        cur.execute("DELETE FROM customerorder WHERE orderid > %s", (top,))
        for pid, n in sorted(snap["stock"].items()):
            cur.execute("UPDATE product SET stock = %s WHERE productid = %s", (n, pid))


def pg_fingerprint(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT (SELECT count(*) FROM customerorder), (SELECT count(*) FROM orderitem),"
                    " (SELECT COALESCE(sum(stock), 0) FROM product)")
        o, i, s = cur.fetchone()
    return {"orders": int(o), "orderitems": int(i), "stock_sum": int(s)}


def pg_durability(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT name, setting FROM pg_settings "
                    "WHERE name IN ('synchronous_commit', 'fsync') ORDER BY name")
        return dict(cur.fetchall())


# ----------------------------------------------------------------------------- MongoDB

class MongoWriter:
    """``db`` must come from a client connected to the replica set (transactions)."""

    def __init__(self, db, config, pool, client_no):
        self.db, self.client, self.opt = db, db.client, config == "mongo_opt"
        self.orders = db.get_collection("orders", write_concern=JOURNALED)
        self.products_c = db.get_collection("products", write_concern=JOURNALED)
        self.undo, self.attempts = Undo(), 0
        self.next_id = MONGO_OPT_ID_BASE + client_no * 10**7
        pids = pool["products"]
        if self.opt:
            custs = db.customers.find({"_id": {"$in": [c["customerID"] for c in
                                                        pool["customers"]]}})
            prods = db.products.find({"_id": {"$in": pids}}, {"productName": 1, "price": 1})
            self.products = {p["_id"]: {"price": float(p["price"]), "name": p["productName"]}
                             for p in prods}
            self.customers = aligned(pool, {c["_id"]: c for c in custs}, "customerID")
        else:
            custs = db.customers.find({"email": {"$in": [c["email"] for c in
                                                          pool["customers"]]}})
            prods = db.products.find({"productID": {"$in": pids}},
                                     {"productID": 1, "productName": 1, "price": 1})
            self.products = {p["productID"]: {"price": float(p["price"]),
                                              "name": p["productName"]} for p in prods}
            self.customers = aligned(pool, {c["email"]: c for c in custs}, "email")
        missing = set(pids) - set(self.products)
        if missing:
            raise RuntimeError(f"pool products missing from {db.name}: {sorted(missing)[:5]}")

    def _key(self, pid):
        return {"_id": pid} if self.opt else {"productID": pid}

    def _doc(self, cust, items, payment, total, gross):
        a = cust.get("address", {})
        ship = {k: a.get(k) for k in ("street", "houseNo", "apartNo", "postalCode", "city",
                                      "country")}
        doc = {"orderDate": datetime.now(timezone.utc).replace(tzinfo=None),
               "status": NEW_STATUS, "paymentMethod": payment, "shippingAddress": ship,
               "totalAmount": total}
        if self.opt:
            self.next_id += 1
            doc["_id"] = self.next_id
            doc["customer"] = {"customerID": cust["_id"], "firstName": cust["firstName"],
                               "secondName": cust["secondName"], "city": a.get("city"),
                               "country": a.get("country")}
            doc["items"] = [{"productID": i["productID"],
                             "productName": self.products[i["productID"]]["name"],
                             "unitPrice": i["unitPrice"], "quantity": i["quantity"],
                             "discount": i["discount"]} for i in items]
            doc["grossTotal"] = gross
        else:                                    # the authors' document shape
            doc["customer"] = {"firstName": cust["firstName"], "secondName": cust["secondName"],
                               "email": cust["email"]}
            doc["items"] = [{"productName": self.products[i["productID"]]["name"],
                             "unitPrice": i["unitPrice"], "quantity": i["quantity"],
                             "discount": i["discount"],
                             "lineTotal": round(i["quantity"] * (i["unitPrice"] - i["discount"]),
                                                2)} for i in items]
        return doc

    def order(self, rng):
        cust, items, payment, total, gross = draw_order(rng, self.customers, self.products)
        doc = self._doc(cust, items, payment, total, gross)
        doc.setdefault("_id", ObjectId())          # drawn before the attempt (see restore)
        self.undo.attempted.append(doc["_id"])
        result = {}

        def txn(session):
            self.attempts += 1
            result.clear()
            doc_copy = dict(doc)
            r = self.orders.insert_one(doc_copy, session=session)
            result["id"] = r.inserted_id
            result["dec"] = []
            for i in items:
                u = self.products_c.update_one(
                    self._key(i["productID"]),
                    {"$inc": {"stock": -i["quantity"]}}, session=session)
                if u.modified_count == 1:
                    result["dec"].append((i["productID"], i["quantity"]))

        with self.client.start_session() as s:
            s.with_transaction(txn, read_concern=ReadConcern("local"),
                               write_concern=JOURNALED)
        self.undo.orders.append(result["id"])
        for pid, n in result["dec"]:
            self.undo.dec(pid, n)
        return 1 + len(items)

    def stock(self, rng):
        pid = rng.choice(sorted(self.products))
        self.attempts += 1
        u = self.products_c.update_one(self._key(pid),
                                       {"$inc": {"stock": -1}})
        if u.modified_count == 1:
            self.undo.dec(pid, 1)
        return u.modified_count


def mongo_snapshot(db, config, products):
    key = "_id" if config == "mongo_opt" else "productID"
    stock = {int(d[key]): int(d["stock"]) for d in
             db.products.find({key: {"$in": list(products)}}, {key: 1, "stock": 1})}
    return {"stock": stock}


def mongo_restore(db, config, undo, snap):
    """Delete every order a writer may have inserted and set the pool stocks back."""
    orders = db.get_collection("orders", write_concern=JOURNALED)
    products = db.get_collection("products", write_concern=JOURNALED)
    ids = list({*undo["orders"], *undo.get("attempted", [])})
    for k in range(0, len(ids), 10000):
        orders.delete_many({"_id": {"$in": ids[k:k + 10000]}})
    if config == "mongo_opt":
        orders.delete_many({"_id": {"$gte": MONGO_OPT_ID_BASE}})
    key = "_id" if config == "mongo_opt" else "productID"
    for pid, n in sorted(snap["stock"].items()):
        products.update_one({key: pid}, {"$set": {"stock": n}})


def mongo_fingerprint(db):
    s = list(db.products.aggregate([{"$group": {"_id": None, "s": {"$sum": "$stock"}}}]))
    items = list(db.orders.aggregate([{"$group": {"_id": None,
                                                  "n": {"$sum": {"$size": "$items"}}}}]))
    return {"orders": db.orders.count_documents({}),
            "orderitems": int(items[0]["n"]) if items else 0,
            "stock_sum": int(s[0]["s"]) if s else 0}
