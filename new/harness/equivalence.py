"""Result equivalence fingerprints (N07, N09).

For one configuration and stage, runs each query once and records a fingerprint of its result:

- ``rows``: number of comparable rows. For select_test3 this is the number of (product,
  category) pairs, because PostgreSQL returns one row per pair and MongoDB one document per
  product with a category array; MongoDB documents are expanded to the matching pairs.
- ``key_hash``: SHA-256 of the sorted result keys (customer email, product ID, order ID, or
  (product ID, category) pairs), where the configuration has those keys. Mongo-baseline has no
  customer or order IDs and no product IDs in select_test3, so some of its keys are empty.
- ``value_sum``: sum of a value column, rounded to 2 decimals, where there is one (order totals
  for select_test4 and select_test6).
- ``order_ok``: select_test6 must be sorted newest first.

The fingerprints are upserted into ``results/processed/equivalence_<stage>.csv``.
``new/tests/test_equivalence.py`` compares every configuration with PG-default. Run it once per
configuration while that configuration's container is up:

    python -m new.harness.equivalence --config pg_default --stage s1
    python -m new.harness.equivalence --config mongo_base --stage s3 --two-step

``--two-step`` (prereg-v2 D3): Mongo-baseline select_test5/6 are computed without ``$lookup``
(too slow at s2/s3); the ``method`` column says which way each fingerprint was made.
"""
import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone

from new.harness.queries import LITERALS, QUERY_IDS, build_queries
from new.harness.runner import REPO, close, connect, db_name, fetch_rows, is_pg

FIELDS = ["stage", "config", "query", "rows", "key_hash", "value_sum", "order_ok", "error",
          "checked_utc", "method"]
TWO_STEP = {"q5", "q6"}      # Mongo-baseline $lookup queries (prereg-v2 D3)
CATS = set(LITERALS["categories"])   # replaced by --literals


def _get(doc, path):
    for part in path.split("."):
        doc = doc.get(part) if isinstance(doc, dict) else None
    return doc


def _cats(doc):
    return [c.get("categoryName") for c in (doc.get("categories") or [])
            if c.get("categoryName") in CATS]


def fingerprint(config, q, rows):
    """Return (n, keys or None, values or None, dates or None) for one query result."""
    if is_pg(config):
        # column positions follow the SELECT lists in new/harness/queries.py
        if q == "q1":
            return len(rows), [r[3] for r in rows], None, None
        if q == "q2":
            return len(rows), [r[0] for r in rows], None, None
        if q == "q3":
            return len(rows), [(r[0], r[4]) for r in rows], None, None
        if q == "q4":
            return len(rows), [r[3] for r in rows], [r[5] for r in rows], None
        if q == "q5":
            return len(rows), [r[0] for r in rows], None, None
        if q == "q6":
            return len(rows), [r[0] for r in rows], [r[7] for r in rows], [r[1] for r in rows]
    base = config == "mongo_base"
    if q == "q1":
        return len(rows), [d.get("email") for d in rows], None, None
    if q == "q2":
        return len(rows), [d.get("productID") if base else d["_id"] for d in rows], None, None
    if q == "q3":
        if base:   # baseline projection has no productID: compare the number of pairs only
            return sum(len(_cats(d)) for d in rows), None, None, None
        pairs = [(d["_id"], c) for d in rows for c in _cats(d)]
        return len(pairs), pairs, None, None
    if q == "q4":
        if base:
            return len(rows), None, [d.get("order_total") for d in rows], None
        return len(rows), [d["_id"] for d in rows], [d.get("grossTotal") for d in rows], None
    if q == "q5":
        return len(rows), [d["_id"] for d in rows], None, None
    if q == "q6":
        keys = None if base else [d["_id"] for d in rows]
        return (len(rows), keys, [d.get("totalAmount") for d in rows],
                [d.get("orderDate") for d in rows])
    raise ValueError(q)


def two_step_rows(db, q, lit):
    """Mongo-baseline select_test5/6 computed without $lookup (prereg-v2 D3), returning documents
    shaped like the query's output, so ``fingerprint`` treats them the same way."""
    if q == "q5":
        ids = db.review.distinct("product.productID", {"rating": {"$lt": lit["rating_below"]}})
        found = {d["productID"]: d for d in db.products.find(
            {"productID": {"$in": ids}}, {"productID": 1, "productName": 1})}
        return [{"_id": i, "productName": found[i]["productName"]} for i in ids if i in found]
    if q == "q6":
        emails = {}
        for c in db.customers.find({"address.country": lit["country"]}, {"email": 1}):
            emails[c["email"]] = emails.get(c["email"], 0) + 1
        out = []
        for o in db.orders.find({"paymentMethod": lit["payment"]},
                                {"orderDate": 1, "totalAmount": 1, "customer.email": 1}):
            out += [o] * emails.get(o["customer"]["email"], 0)   # $lookup + $unwind semantics
        return sorted(out, key=lambda d: d["orderDate"], reverse=True)
    raise ValueError(q)


def digest(keys):
    if keys is None:
        return ""
    text = "\n".join(repr(k) for k in sorted(keys, key=repr))
    return hashlib.sha256(text.encode()).hexdigest()


def run(config, stage, dbname=None, literals=None, two_step=False):
    global CATS
    lit = {**LITERALS, **(literals or {})}
    CATS = set(lit["categories"])
    queries = build_queries(lit)
    dbname = dbname or db_name(config, stage)
    h = connect(config, dbname)
    out = []
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for q in QUERY_IDS:
        rec = {"stage": stage, "config": config, "query": q, "rows": "", "key_hash": "",
               "value_sum": "", "order_ok": "", "error": "", "checked_utc": now,
               "method": "query"}
        try:
            if two_step and config == "mongo_base" and q in TWO_STEP:
                rec["method"] = "two-step"
                result = two_step_rows(h, q, lit)
            else:
                result = fetch_rows(config, h, q, queries)
            n, keys, values, dates = fingerprint(config, q, result)
            rec["rows"], rec["key_hash"] = n, digest(keys)
            if values is not None:
                rec["value_sum"] = f"{round(sum(float(v) for v in values), 2):.2f}"
            if dates is not None:
                rec["order_ok"] = int(all(a >= b for a, b in zip(dates, dates[1:])))
        except Exception as e:
            rec["error"] = repr(e)[:300]
        out.append(rec)
    close(h)
    return out


def upsert(label, records):
    path = REPO / "results" / "processed" / f"equivalence_{label}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    new_keys = {(r["config"], r["query"]) for r in records}
    rows = [r for r in rows if (r["config"], r["query"]) not in new_keys] + records
    rows.sort(key=lambda r: (r["config"], r["query"]))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return path


def main():
    ap = argparse.ArgumentParser(description="Record result fingerprints for one configuration")
    ap.add_argument("--config", required=True,
                    choices=["pg_default", "pg_tuned", "mongo_base", "mongo_opt"])
    ap.add_argument("--stage", required=True)
    ap.add_argument("--db", help="override the database name")
    ap.add_argument("--literals", help="JSON file with literal values to use instead of Table 3 "
                    "(e.g. values that exist in the small test data)")
    ap.add_argument("--label", help="output file label (default: the stage)")
    ap.add_argument("--two-step", action="store_true",
                    help="Mongo-baseline select_test5/6 without $lookup (prereg-v2 D3)")
    a = ap.parse_args()
    lit = json.loads(open(a.literals, encoding="utf-8").read()) if a.literals else None
    records = run(a.config, a.stage, a.db, lit, a.two_step)
    for r in records:
        print(f"{r['config']:<11} {r['query']}: rows {r['rows']:>7}  key {r['key_hash'][:12] or '-':<12}"
              f"  sum {r['value_sum'] or '-':>12}  order {r['order_ok'] if r['order_ok'] != '' else '-'}"
              f"  {r['error']}")
    print(f"updated {upsert(a.label or a.stage, records).relative_to(REPO)}")


if __name__ == "__main__":
    main()
