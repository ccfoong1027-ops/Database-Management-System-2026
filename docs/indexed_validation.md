# Indexed validation, article Section 6.5 (tracker B23)

Prepared by Shireen. Drafted with an AI assistant (Claude); include in the group's AI assistance disclosure.

Stage III (`ecom_s3`), select_test2 and select_test4, same method as the baseline (15 runs, runs 1-2 excluded). The baseline and the indexed run were taken in the same session on the same dataset, so the comparison is within one run, as in the article. Relative change = (baseline mean - indexed mean) / baseline mean x 100 (negative means the indexed run was slower). Raw timings: `results/raw/indexed/`.

Indexes (the article's): PostgreSQL `product (brandID, price)` and `customerorder (orderDate)`; MongoDB `products {brand.brandName: 1, price: 1}` and `orders {orderDate: 1}`.

## Results

**TODO: paste the table printed by `python base\summarise_indexed.py` here** (both databases). MongoDB values from the run of 1 December 2026:

| DBMS       | Query        | Baseline mean (ms) | Baseline sd | Indexed mean (ms) | Indexed sd | Change % | Article change % |
| ---------- | ------------ | ------------------ | ----------- | ----------------- | ---------- | -------- | ---------------- |
| PostgreSQL | select_test2 | 31.55              | 1.98        | 9.01              | 0.56       | 71.43    | -2.78            |
| PostgreSQL | select_test4 | 1055.01            | 94.60       | 1111.31           | 39.69      | -5.34    | 0.22             |
| MongoDB    | select_test2 | 203.28             | 21.06       | 22.19             | 3.44       | 89.08    | 0.00             |
| MongoDB    | select_test4 | 2222.71            | 56.41       | 2497.84           | 64.13      | -12.38   | 1.09             |

## EXPLAIN evidence

- MongoDB select_test2: index scan (IXSCAN) used; 1,729 documents examined, 1,729 returned, 1,840 keys examined.
- MongoDB select_test4 (the `$match` on orderDate): IXSCAN used; 152,565 documents examined and returned, so the date range selects about half of the orders (300,000).
- PostgreSQL: **TODO: paste the output of `python base\explain_check.py --db pg`** (index used True or False for each query).

## Observations

- MongoDB select_test2 is about nine times faster with the index and the plan uses it. The article reports no change (83.99 ms in both runs), which suggests that its index was not used; we cannot confirm this.
- MongoDB select_test4 is slower with the index (-12.4%), although the index is used: the filter selects about half of the collection, and reading half the documents through an index costs more than one collection scan. This explanation fits the plan but was not tested with another date range.
- The MongoDB baseline mean of select_test4 in this session (2,222.71 ms) differs from the 29 November baseline (2,743.73 ms) by about 19%. This is run-to-run variation on one machine, and the reason the comparison is made within a session.
- The article concludes that minimal indexing does not change the trends. Our data agree for the direction of the main finding but not for the size of the index effect.
