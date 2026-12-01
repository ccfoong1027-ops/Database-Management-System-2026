# Indexed validation, article Section 6.5 (tracker B23)

Prepared by Shireen. Drafted with an AI assistant (Claude); include in the group's AI assistance disclosure.

Stage III (`ecom_s3`), select_test2 and select_test4, same method as the baseline (15 runs, runs 1-2 excluded, 13 used). The baseline and the indexed run were taken in the same session on the same dataset, so the comparison is within one run, as in the article. Relative change = (baseline mean - indexed mean) / baseline mean x 100 (negative means the indexed run was slower, as in Table 6). Raw timings: `results/raw/indexed/` (PostgreSQL 20261201-080917, MongoDB 20261201-080148). Summary produced by `base/summarise_indexed.py`; plans by `base/explain_check.py`.

Indexes (the article's): PostgreSQL `product (brandID, price)` and `customerorder (orderDate)`; MongoDB `products {brand.brandName: 1, price: 1}` and `orders {orderDate: 1}`. All were dropped after the check, so later runs start from the baseline.

## Results

| DBMS | Query | Baseline mean (ms) | Baseline sd | Indexed mean (ms) | Indexed sd | Change % | Article change % |
|---|---|---|---|---|---|---|---|
| PostgreSQL | select_test2 | 31.55 | 1.98 | 9.01 | 0.56 | 71.43 | -2.78 |
| PostgreSQL | select_test4 | 1055.01 | 94.60 | 1111.31 | 39.69 | -5.34 | 0.22 |
| MongoDB | select_test2 | 203.28 | 21.06 | 22.19 | 3.44 | 89.08 | 0.00 |
| MongoDB | select_test4 | 2222.71 | 56.41 | 2497.84 | 64.13 | -12.38 | 1.09 |

## EXPLAIN evidence

- **PostgreSQL select_test2:** the index `idx_product_brandid_price` is used. The plan scans the 56 brands starting with "A" (Seq Scan on brand) and runs one Bitmap Index Scan on the index per brand (loops=56, about 31 rows each). Execution time 8.5 ms.
- **PostgreSQL select_test4:** the index `idx_customerorder_orderdate` is not used. The plan uses parallel sequential scans on orderitem, customerorder and customer; the date range selects about 152,565 of 300,000 orders (about half), so a sequential scan is cheaper. The baseline and the indexed run therefore execute the same plan.
- **MongoDB select_test2:** index scan (IXSCAN) used; 1,729 documents examined for 1,729 returned, 1,840 keys examined.
- **MongoDB select_test4** (the `$match` on orderDate): IXSCAN used; 152,565 documents examined and returned, about half of the 300,000 orders.

## Observations

- select_test2 is much faster with the index on both systems (PostgreSQL +71.4%, MongoDB +89.1%) and both plans use it. The article reports no change (-2.78% and 0.00%; its MongoDB times are identical, 83.99 ms in both runs, which suggests the index was not used). We cannot confirm why the article's result differs.
- select_test4 shows no benefit. In PostgreSQL the index is not used (the filter keeps about half of the table) and the -5.3% difference is within the baseline's run-to-run variation (sd 94.6 ms). In MongoDB the index is used and the query is 12.4% slower: reading about half of the documents through an index costs more than one collection scan. This explanation fits the plan but was not tested with another date range. The article reports +0.22% and +1.09%.
- The direction of the main finding holds with the indexes: PostgreSQL is faster than MongoDB for both queries (select_test2 9.01 against 22.19 ms; select_test4 1,111 against 2,498 ms).
- The MongoDB baseline for select_test4 in this session (2,222.71 ms) differs from the 29 November baseline (2,743.73 ms) by about 19%; the PostgreSQL baselines agree closely (select_test2 31.55 against 32.86 ms, select_test4 1,055 against 1,096.9 ms). This is run-to-run variation on one machine, and the reason the comparison is made within one session.
- The article concludes that minimal indexing does not change the performance trends. In our data the trend (PostgreSQL faster) is unchanged, but the size of the effect of the select_test2 index is large and the article's "no change" is not reproduced.
