# PG-tuned design (N04)

PG-tuned = the same data as PG-default, plus (1) indexes matched to each query, (2) a stored
gross order total, (3) tuned memory and planner settings, (4) fresh statistics (VACUUM ANALYZE).
The queries keep the article's meaning (`docs/prereg.md` 2.2). Status: **designed 28 Nov 2026; SQL tested on an empty copy of the schema (runs cleanly, twice)
and on the test data `ecom_t0` (plans in `results/plans/pg_tuned/t0/`); to be verified with
EXPLAIN plans on the Stage I–III data (3 Dec)**.

## 1. Settings (`docker/compose.yaml`, service `pg-tuned`, container limit 6 GB, 4 CPUs)

| Setting | PG-default (article) | PG-tuned | Reason for the tuned value |
|---|---|---|---|
| `shared_buffers` | 128 MB | 1536 MB | PostgreSQL documentation suggests about 25% of RAM for a dedicated server: 25% of 6 GB. Lets the Stage III working set (~375 MB per the article) stay in PostgreSQL's own cache |
| `effective_cache_size` | 4 GB | 4 GB | Planner estimate of OS + PostgreSQL cache, about two-thirds of the container's 6 GB. Unchanged from the article, which already set 4 GB |
| `work_mem` | 4 MB | 32 MB | Per sort/hash operation. select_test4 groups ~180,000 orders and select_test5 de-duplicates ~70,000 products; 4 MB risks sorts spilling to disk ("external merge" in EXPLAIN). 32 MB × 32 clients × a few operations still fits in 6 GB |
| `maintenance_work_mem` | 64 MB (default) | 512 MB | Faster CREATE INDEX and VACUUM; not used during timed queries |
| `random_page_cost` | 4 (default, spinning disk) | 1.1 | NVMe SSD: random reads cost almost the same as sequential reads, so the planner should not avoid index scans |
| `effective_io_concurrency` | 1 (default) | 200 | SSDs handle many parallel reads; helps bitmap heap scans |
| `track_io_timing` | on | on | Same in both: adds I/O timing to EXPLAIN (ANALYZE, BUFFERS) |

Verified on the running containers on 28 Nov (`docs/environment.md`): every value shows
`source = command line`.

## 2. Indexes per query (`new/design/pg_tuned_indexes.sql`)

| Query | What the planner must avoid without indexes | Index(es) | Expected plan |
|---|---|---|---|
| select_test1 (city = 'Port John') | Full scans of customer (300 k), address (600 k) and street, joined by hash | `city(cityname)`, `street(cityid)`, `address(streetid)`, `customer(addressid)` | Index scan on city → nested loops down the chain; touches only the matching customers |
| select_test2 (brand LIKE 'A%', price 100–300) | Full scan of product (300 k) | `brand(brandname text_pattern_ops)`, `product(brandid, price) INCLUDE (productname, stock)` | Few 'A' brands → index range scan on product per brand, price filtered inside the index |
| select_test3 (brand E–M, 5 categories, stock > 10) | Full scans of product and productcategory (~600 k rows) | `category(categoryname)`, `productcategory(categoryid, productid)`, `brand(brandname)` | Start from the 5 categories (most selective), then product by primary key, filter brand and stock |
| select_test4 (orders in 2024, gross total > 300) | Join of all order items (~1.65 M rows) and a large GROUP BY | stored `customerorder.grosstotal`; `customerorder(orderdate) INCLUDE (grosstotal, customerid)`; `orderitem(orderid)` | No join to orderitem and no GROUP BY: range scan on orderdate, filter on grosstotal, join customer by primary key. About half of all orders are in 2024, so the planner may still prefer a sequential scan; that is acceptable if it is faster |
| select_test5 (rating < 3, distinct products) | Full scan of review (300 k) and a large sort for DISTINCT | partial `review(productid) WHERE rating < 3` | Index-only scan of the partial index, already in product order, so DISTINCT needs no sort |
| select_test6 (Estonia, PayPal) | Full scans of customerorder, customer and address | chain indexes from select_test1 plus `city(countryid)`, `customerorder(customerid, paymentmethodid) INCLUDE (orderdate, totalamount)` | country → cities → streets → addresses → customers (a few hundred) → their PayPal orders |

The brand table has only 2,000 rows, so the planner may ignore the brand indexes. Any index
whose `idx_scan` stays 0 after a full E1 session is dropped and the reason recorded.

## 3. Queries used by PG-tuned

Same as the article (Table 3) except:

- **select_test4** reads the stored total instead of grouping order items:

```sql
SELECT c.customerid, c.firstname, c.secondname, o.orderid, o.orderdate,
       o.grosstotal AS order_total
FROM customerorder o
INNER JOIN customer c ON c.customerid = o.customerid
WHERE o.orderdate BETWEEN '2024-01-01' AND '2024-12-31'
  AND o.grosstotal > 300;
```

  Same rows and the same totals as the article's query (checked in N07). Note the article's
  `BETWEEN '2024-01-01' AND '2024-12-31'` on a timestamp excludes 31 Dec after 00:00:00; we
  keep that exactly as published in all configurations.

- **select_test6** joins address → street → city, because `address` has no `cityID` column (the
  printed query cannot run). This adaptation is shared with PG-default and recorded in
  `docs/data.md`:

```sql
SELECT o.orderid, o.orderdate, c.customerid, c.firstname, c.secondname,
       co.countryname, pm.methodname, o.totalamount
FROM customerorder o
INNER JOIN customer c       ON o.customerid = c.customerid
INNER JOIN address a        ON c.addressid = a.addressid
INNER JOIN street s         ON a.streetid = s.streetid
INNER JOIN city ci          ON ci.cityid = s.cityid
INNER JOIN country co       ON co.countryid = ci.countryid
INNER JOIN paymentmethod pm ON o.paymentmethodid = pm.methodid
WHERE pm.methodname = 'PayPal'
  AND co.countryname = 'Estonia'
ORDER BY o.orderdate DESC;
```

## 4. Writes (E4)

The gross total is maintained by the application in the same transaction that inserts the
order and its items, exactly as Mongo-optimised computes it when it writes the order document.
No trigger, so both systems do the same amount of work per write. Index maintenance cost of
the extra indexes is part of what E4 measures.

## 5. Ablation variants for E6

| Variant | Change from full PG-tuned |
|---|---|
| PG-tuned − indexes | Drop the indexes in section 2 (keep settings and stored total) |
| PG-tuned − settings | Run the PG-tuned database under the `pg-default` service settings |
| PG-tuned − stored total | Use the article's select_test4 (GROUP BY over order items) |

## 6. Steps once the data exists (3 Dec)

1. For each stage: `CREATE DATABASE ecom_sN_tuned TEMPLATE ecom_sN;` (stop other connections).
2. Run `pg_tuned_indexes.sql` on each `ecom_sN_tuned`.
3. Save plans before (PG-default) and after (PG-tuned) with `EXPLAIN (ANALYZE, BUFFERS,
   FORMAT JSON)` to `results/plans/<config>/<stage>/<query>.json`.
4. Check each plan uses the intended index; if not, change one thing at a time and log it in
   `docs/lab_notebook.md`. Never force plans with `enable_seqscan = off` in timed runs.
5. Record index sizes (`pg_relation_size` per index, `pg_indexes_size` per table) to
   `results/processed/pg_index_sizes_<stage>.csv`.
6. Confirm row counts match PG-default for every query (N07).
