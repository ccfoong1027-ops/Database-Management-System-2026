"""Seeded parameter pools for E3 and E4 (``docs/prereg.md`` section 5, W2/W3).

For each query, up to 20 parameter sets that exist in the data and return at least one row on
PG-default, for every stage given; plus 20 customers and 20 products per stage for the E4
writes (seed "20261127-<stage>"; IDs differ between stages). Drawn
with seed 20261127 before any timing and written to ``new/harness/config.yaml`` under
``pools.<stage>``. Clients then draw from these pools with seed 20261127 + client number.

Only the parameter that selects the data varies; the others keep their Table 3 values:

| Query | Varies | Fixed (Table 3) |
|---|---|---|
| q1 | city (cities with customers) | — |
| q2 | brand initial (``brand_prefix``) | price 100–300 |
| q3 | the five categories | brand E–M, stock > 10 |
| q4 | one-year order-date window starting on the 1st of a month | total > 300 |
| q5 | rating threshold (``rating_below``, only 2–5 can return rows) | — |
| q6 | (home country, payment method) pairs that have orders | — |

If fewer than 20 values exist (for example q5, or brand initials), the pool holds all that
return rows, in seeded order. Run with ``pg-default`` up (one stage at a time is not needed:
every stage in ``--stage`` is checked in the same running container):

    python -m new.harness.pools --stage s1 --stage s2 --stage s3
    python -m new.harness.pools --stage t0          # test data
"""
import argparse
import random
from datetime import date
from pathlib import Path

import psycopg
import yaml

from new.harness.queries import LITERALS, QUERY_IDS, build_queries
from new.harness.runner import SEED, pg_dsn

REPO = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO / "new" / "harness" / "config.yaml"
POOL_SIZE = 20
N_CATEGORY_SETS = 400            # random 5-category candidate sets for q3

CANDIDATE_SQL = {
    "q1": """SELECT DISTINCT ci.cityname FROM customer c
             JOIN address a ON a.addressid = c.addressid JOIN street s ON s.streetid = a.streetid
             JOIN city ci ON ci.cityid = s.cityid ORDER BY 1""",
    "q2": "SELECT DISTINCT left(brandname, 1) FROM brand WHERE brandname <> '' ORDER BY 1",
    "q4": "SELECT DISTINCT date_trunc('month', orderdate)::date FROM customerorder ORDER BY 1",
    "q5": "SELECT DISTINCT rating + 1 FROM review WHERE rating IS NOT NULL ORDER BY 1",
    "q6": """SELECT DISTINCT co.countryname, pm.methodname FROM customerorder o
             JOIN customer c ON c.customerid = o.customerid
             JOIN address a ON a.addressid = c.addressid JOIN street s ON s.streetid = a.streetid
             JOIN city ci ON ci.cityid = s.cityid JOIN country co ON co.countryid = ci.countryid
             JOIN paymentmethod pm ON pm.methodid = o.paymentmethodid ORDER BY 1, 2""",
}


def _one_year(start):
    end = date(start.year + 1, start.month, 1).toordinal() - 1
    return {"date_from": start.isoformat(), "date_to": date.fromordinal(end).isoformat()}


def candidates(cur, rng):
    """Every candidate parameter set per query, in a deterministic (sorted) order."""
    out = {}
    cur.execute(CANDIDATE_SQL["q1"])
    out["q1"] = [{"city": r[0]} for r in cur.fetchall()]
    cur.execute(CANDIDATE_SQL["q2"])
    out["q2"] = [{"brand_prefix": r[0]} for r in cur.fetchall()]
    cur.execute("SELECT categoryname FROM category ORDER BY 1")
    cats = [r[0] for r in cur.fetchall()]
    k = min(5, len(cats))
    sets = {tuple(sorted(rng.sample(cats, k))) for _ in range(N_CATEGORY_SETS)} if k else set()
    out["q3"] = [{"categories": list(s)} for s in sorted(sets)]
    cur.execute(CANDIDATE_SQL["q4"])
    out["q4"] = [_one_year(r[0]) for r in cur.fetchall()]
    cur.execute(CANDIDATE_SQL["q5"])
    out["q5"] = [{"rating_below": int(r[0])} for r in cur.fetchall() if r[0] > 1]
    cur.execute(CANDIDATE_SQL["q6"])
    out["q6"] = [{"country": c, "payment": p} for c, p in cur.fetchall()]
    return out


def returns_rows(cur, q, params):
    sql = build_queries({**LITERALS, **params})["pg_default"][q]
    cur.execute(f"SELECT EXISTS (SELECT 1 FROM ({sql.strip().rstrip(';')}) AS x)")
    return cur.fetchone()[0]


def build(stages, seed=SEED, size=POOL_SIZE):
    """Pools valid in every stage. Candidates come from the first stage."""
    rng = random.Random(seed)
    conns = [psycopg.connect(pg_dsn(f"ecom_{s}"), autocommit=True) for s in stages]
    try:
        curs = [c.cursor() for c in conns]
        cand = candidates(curs[0], rng)
        reads, counts = {}, {}
        for q in QUERY_IDS:
            pool = list(cand[q])
            rng.shuffle(pool)
            keep = []
            for p in pool:
                if all(returns_rows(c, q, p) for c in curs):
                    keep.append(p)
                if len(keep) == size:
                    break
            reads[q], counts[q] = keep, len(cand[q])
        # Write pools are drawn per stage: customer and product IDs differ between stages
        # (Shireen regenerated Stages I and II, so their serial IDs start at 5001 / 100001).
        writes = {}
        for stage, c in zip(stages, curs):
            c.execute("SELECT customerid FROM customer ORDER BY 1")
            cust = [r[0] for r in c.fetchall()]
            c.execute("SELECT productid FROM product WHERE stock > 0 ORDER BY 1")
            prod = [r[0] for r in c.fetchall()]
            wr = random.Random(f"{seed}-{stage}")
            customers = sorted(wr.sample(cust, min(size, len(cust))))
            products = sorted(wr.sample(prod, min(size, len(prod))))
            c.execute("SELECT customerid, email FROM customer WHERE customerid = ANY(%s) "
                      "ORDER BY customerid", (customers,))
            emails = dict(c.fetchall())
            writes[stage] = {"customers": [{"customerID": i, "email": emails[i]}
                                           for i in customers], "products": products}
    finally:
        for c in conns:
            c.close()
    return {
        "built_from": list(stages), "seed": seed, "size": size,
        "candidates": counts,
        "reads": reads,
        "writes_by_stage": writes,
    }


def load_pools(stage, path=CONFIG_PATH):
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    try:
        return cfg["pools"][stage]
    except (KeyError, TypeError):
        raise SystemExit(f"no parameter pool for stage {stage} in {path.name}; build it with "
                         f"python -m new.harness.pools --stage {stage}")


def save(pools, stages, path=CONFIG_PATH):
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
    cfg = cfg or {"_comment": "Parameter pools for E3/E4 (docs/prereg.md section 5). Written "
                              "by new/harness/pools.py before any timing; never edit by hand."}
    cfg.setdefault("pools", {})
    for s in stages:
        entry = {k: v for k, v in pools.items() if k != "writes_by_stage"}
        entry["writes"] = pools["writes_by_stage"][s]
        cfg["pools"][s] = entry
    path.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True, width=100),
                    encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Build seeded parameter pools (E3/E4)")
    ap.add_argument("--stage", action="append", required=True)
    a = ap.parse_args()
    pools = build(a.stage)
    save(pools, a.stage)
    for q in QUERY_IDS:
        n = len(pools["reads"][q])
        flag = "" if n == POOL_SIZE else f"  (only {n} of {POOL_SIZE}: all candidates that return rows)"
        print(f"  {q}: {n} parameter sets from {pools['candidates'][q]} candidates{flag}")
    for st, w in pools["writes_by_stage"].items():
        print(f"  writes {st}: {len(w['customers'])} customers, {len(w['products'])} products")
    print(f"wrote {CONFIG_PATH.relative_to(REPO)} pools for {', '.join(a.stage)}")


if __name__ == "__main__":
    main()
