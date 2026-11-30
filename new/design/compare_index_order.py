"""Compare the alternative Mongo-optimised index orders for select_test3 and select_test4 (N05,
``mongo_opt.md`` section 9 step 4). Design tuning before E1, not an experiment.

| Query | Current (design) | Alternative |
|---|---|---|
| select_test3 | ``ix_q3_cat_brand_stock`` {categories.categoryName, brand.brandName, stock} | ``ix_q3_alt_brand_cat_stock`` {brand.brandName, categories.categoryName, stock} |
| select_test4 | ``ix_q4_date_gross`` {orderDate, grossTotal} | ``ix_q4_alt_gross_date`` {grossTotal, orderDate} |

Method, fixed before running: for each stage (s1–s3) the alternative index is created next to
the current one; each query is forced onto each index with ``hint()``. 5 warm-up runs, then 30
measured rounds; in each round both variants run once, in alternating order (ABAB / BABA) so
cache drift affects both equally. Latency is client-side to the last document, as in
``runner.py``. Both variants must return the same number of documents.

**Decision rule (fixed before running):** keep the current order unless, at **s3** (the largest
stage), the alternative's median is lower **and** the 95% bootstrap CI of
median(alternative) / median(current) lies entirely below 1.0 (``new/analysis/stats.py``, seed
20261127, 10,000 resamples). Afterwards only the chosen index stays in each database.

Needs ``mongo`` running. Writes ``results/raw/index_order/<time>_<stage>.csv`` and
``results/processed/index_order.csv``.

    python -m new.design.compare_index_order
"""
import csv
import time
from datetime import datetime, timezone

from pymongo import MongoClient

from new.analysis.stats import bootstrap_median_ci, bootstrap_ratio_ci, mann_whitney
from new.harness.queries import QUERIES
from new.harness.runner import REPO

STAGES = ["s1", "s2", "s3"]
WARMUP, ROUNDS = 5, 30
VARIANTS = {
    "q3": ("products", "ix_q3_cat_brand_stock",
           ("ix_q3_alt_brand_cat_stock",
            {"brand.brandName": 1, "categories.categoryName": 1, "stock": 1})),
    "q4": ("orders", "ix_q4_date_gross",
           ("ix_q4_alt_gross_date", {"grossTotal": 1, "orderDate": 1})),
}


def timed(db, q, index):
    cur = QUERIES["mongo_opt"][q](db).hint(index)
    t0 = time.perf_counter_ns()
    n = sum(1 for _ in cur)
    return (time.perf_counter_ns() - t0) / 1e6, n


def explain(db, q, index):
    ex = QUERIES["mongo_opt"][q](db).hint(index).explain()["executionStats"]
    return ex["totalKeysExamined"], ex["totalDocsExamined"]


def main():
    from base.common.connect import mongo_uri
    mc = MongoClient(mongo_uri(), serverSelectionTimeoutMS=5000)
    out_dir = REPO / "results" / "raw" / "index_order"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = []
    for stage in STAGES:
        db = mc[f"ecom_{stage}_opt"]
        stamp = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
        raw = []
        for q, (coll, cur_ix, (alt_ix, alt_key)) in VARIANTS.items():
            db[coll].create_index(list(alt_key.items()), name=alt_ix)
            pair = [("current", cur_ix), ("alternative", alt_ix)]
            for i in range(1, WARMUP + 1):
                for variant, ix in pair:
                    ms, n = timed(db, q, ix)
                    raw.append([stage, q, variant, ix, "warmup", i, round(ms, 4), n])
            for i in range(1, ROUNDS + 1):
                for variant, ix in (pair if i % 2 else pair[::-1]):
                    ms, n = timed(db, q, ix)
                    raw.append([stage, q, variant, ix, "measured", i, round(ms, 4), n])
            lat = {v: [r[6] for r in raw if r[1] == q and r[2] == v and r[4] == "measured"]
                   for v, _ in pair}
            rows = {v: {r[7] for r in raw if r[1] == q and r[2] == v} for v, _ in pair}
            ratio = bootstrap_ratio_ci(lat["alternative"], lat["current"])
            _, p = mann_whitney(lat["alternative"], lat["current"])
            keys = {v: explain(db, q, ix) for v, ix in pair}
            summary.append({
                "stage": stage, "query": q, "current": cur_ix, "alternative": alt_ix,
                "rows_current": ";".join(map(str, sorted(rows["current"]))),
                "rows_alternative": ";".join(map(str, sorted(rows["alternative"]))),
                "median_current_ms": round(bootstrap_median_ci(lat["current"])[0], 3),
                "median_alternative_ms": round(bootstrap_median_ci(lat["alternative"])[0], 3),
                "ratio_alt_over_current": round(ratio[0], 4), "ratio_lo": round(ratio[1], 4),
                "ratio_hi": round(ratio[2], 4), "mwu_p": f"{p:.3g}",
                "keys_docs_current": "%d/%d" % keys["current"],
                "keys_docs_alternative": "%d/%d" % keys["alternative"]})
            s = summary[-1]
            print(f"{stage} {q}: current {s['median_current_ms']} ms, alternative "
                  f"{s['median_alternative_ms']} ms, ratio {s['ratio_alt_over_current']} "
                  f"[{s['ratio_lo']}, {s['ratio_hi']}], keys/docs {s['keys_docs_current']} vs "
                  f"{s['keys_docs_alternative']}, rows {s['rows_current']} / "
                  f"{s['rows_alternative']}")
        with open(out_dir / f"{stamp}_{stage}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["stage", "query", "variant", "index", "phase", "iter", "latency_ms",
                        "rows"])
            w.writerows(raw)
    decisions = {}
    for s in summary:
        if s["stage"] == "s3":
            switch = (s["median_alternative_ms"] < s["median_current_ms"]
                      and s["ratio_hi"] < 1.0)
            decisions[s["query"]] = "alternative" if switch else "current"
    for s in summary:
        s["decision_at_s3"] = decisions[s["query"]]
    path = REPO / "results" / "processed" / "index_order.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    # Keep only the chosen index in every stage.
    for stage in STAGES:
        db = mc[f"ecom_{stage}_opt"]
        for q, (coll, cur_ix, (alt_ix, _)) in VARIANTS.items():
            db[coll].drop_index(cur_ix if decisions[q] == "alternative" else alt_ix)
    print("decision:", decisions)
    print(f"wrote {path.relative_to(REPO)} and results/raw/index_order/")


if __name__ == "__main__":
    main()
