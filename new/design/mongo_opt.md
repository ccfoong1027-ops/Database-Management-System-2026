# Mongo-optimised design (N05)

Mongo-optimised = MongoDB 7.0.14 holding the **same logical data** as PostgreSQL, in documents
designed for the six queries, with compound indexes matched to each query and covered queries
where possible. Status: **designed 28 Nov 2026; indexes and queries tested on a small sample
database (see section 8); to be verified with `explain("executionStats")` on real data after
3 Dec**.

## 1. What is wrong with the baseline documents for these queries

Mongo-baseline is the authors' document model from `generate_data_v6.py` (the latest Zenodo
version). Reading the generator against the six queries:

| Query | Baseline document problem | Cost at query time |
|---|---|---|
| select_test4 | Orders store items but not the gross total the query needs (`totalAmount` subtracts discount) | `$unwind` of every item of every 2024 order (~1.65 M items at Stage III), then `$group` |
| select_test5 | Low ratings live in `review`, product names in `products` | `$lookup` from ~120 k low reviews into products, then `$group` to de-duplicate |
| select_test6 | Orders hold the customer's name and email but no ID and no home country | `$lookup` into customers by email for every PayPal order (decision 2.2 in `docs/prereg.md`) |
| select_test1–3 | Fields exist, but only `_id` is indexed | Full collection scans |

The baseline also has three data gaps that rule it out as the source for the optimised model:

- Customers have **no `customerID`**, and orders identify the customer only by name and email.
- Order items have **no `productID`**, only `productName`, which is not unique.
- Product categories are drawn **separately** from PostgreSQL's `productcategory` table, so the two
  databases disagree on which products are in which category (affects select_test3).

## 2. Decision: build Mongo-optimised from PostgreSQL

The migration (N06) reads the normalised PostgreSQL database of the same stage and writes the
optimised documents. Reasons:

1. PostgreSQL holds every key (customerID, productID, orderID) and the single correct set of
   product categories.
2. All three of PG-default, PG-tuned and Mongo-optimised then contain the **same logical data**,
   so H2 (Mongo-optimised vs PG-tuned) compares like with like, and N07 can require identical
   result sets for all six queries.
3. Mongo-baseline stays exactly as the authors' generator made it, for the reproduction.
   Its select_test3 rows differ from the other three configurations because of the category
   gap; that difference is reported, not hidden.

The migration is a one-off load step, not part of any timed query. Joins it performs (for
example to fill the customer's home country into each order) are paid once, at write time;
that is the trade-off the design measures.

## 3. Document model

```javascript
// customers  (one document per customer; _id = customerID)
{ _id: 101, firstName: "Ann", secondName: "Lee", email: "...", phone: "...",
  address: { houseNo: "12", apartNo: null, postalCode: "...", street: "...",
             city: "Port John", country: "Estonia" } }

// products  (_id = productID)
{ _id: 5001, productName: "Alpha Beta", description: "...", price: 149.5, stock: 40,
  brand: { brandID: 7, brandName: "Acme Ltd" },
  categories: [ { categoryID: 3, categoryName: "Unit" } ],          // from productcategory
  reviewStats: { count: 4, minRating: 2, lowCount: 1 } }           // SUMMARY pattern

// orders  (_id = orderID)
{ _id: 9001, orderDate: ISODate("2024-03-02T10:15:00Z"), status: "Shipped",
  paymentMethod: "PayPal",
  customer: { customerID: 101, firstName: "Ann", secondName: "Lee",   // EXTENDED REFERENCE
              city: "Port John", country: "Estonia" },               // customer's HOME address
  shippingAddress: { street: "...", houseNo: "...", apartNo: null, postalCode: "...",
                     city: "...", country: "..." },
  items: [ { productID: 5001, productName: "Alpha Beta", unitPrice: 149.5,
             quantity: 2, discount: 3.1 } ],
  totalAmount: 293.8,     // as generated (discount subtracted), kept for select_test6 output
  grossTotal: 299.0 }     // COMPUTED pattern: SUM(unitPrice * quantity), no discount

// reviews  (_id = reviewID; kept so writes and integrity tests have a home)
{ _id: 77, customerID: 101, productID: 5001, rating: 2, comment: "...", reviewDate: ISODate(...) }
```

| Pattern | Field | Serves | Write-time cost (measured in E4, ablated in E6) |
|---|---|---|---|
| Computed | `orders.grossTotal` | select_test4: no `$unwind`, no `$group` | Computed when the order is inserted |
| Extended reference | `orders.customer.{customerID, firstName, secondName, city, country}` | select_test6: no `$lookup`; also select_test4 output | Copied at insert; stale if a customer moves (E7 measures staleness) |
| Summary | `products.reviewStats.{count, minRating, lowCount}` | select_test5: no `$lookup`, no `$group` | Updated with `$inc` / `$min` on every new review |
| Embedding | `products.categories`, `products.brand`, `orders.items` | select_test2, select_test3 | Same as baseline |

## 4. Indexes (`new/design/mongo_opt_indexes.js`)

Rule used: ESR (Equality, Sort, Range) for field order; add the projected fields (and `_id`) at
the end of the key when the query can then be **covered** (answered from the index alone, no
document fetch). Covered queries are impossible on multikey (array) indexes, so select_test3
cannot be covered.

| Query | Index key | Covered? | Notes |
|---|---|---|---|
| select_test1 | `{ "address.city": 1, firstName: 1, secondName: 1, email: 1, _id: 1 }` | Yes | Equality on city |
| select_test2 | `{ "brand.brandName": 1, price: 1, productName: 1, _id: 1 }` | Yes | Anchored, case-sensitive `/^A/` gives tight index bounds, like `LIKE 'A%'` |
| select_test3 | `{ "categories.categoryName": 1, "brand.brandName": 1, stock: 1 }` | No (multikey) | `$in` on categories first (most selective). Alternative `{brand, categories, stock}` tested 29 Nov: not faster (s3 ratio 1.11, CI 0.91–1.29) and reads ~2× the index keys; **kept** |
| select_test4 | `{ orderDate: 1, grossTotal: 1 }` | No | About half of all orders are in 2024. Alternative `{ grossTotal: 1, orderDate: 1 }` tested 29 Nov: slower (s3 ratio 1.04, CI 1.006–1.10), ~2× the index keys; **kept** |
| select_test5 | `{ "reviewStats.minRating": 1, productName: 1, _id: 1 }` | Yes | `minRating < 3` |
| select_test6 | `{ paymentMethod: 1, "customer.country": 1, orderDate: -1 }` | No | Equality, equality, then the sort key: no in-memory sort |

## 5. Queries used by Mongo-optimised (`new/design/mongo_opt_queries.js`)

Each returns the same columns as the PostgreSQL query.

```javascript
// select_test1: customers in Port John (covered)
db.customers.find({ "address.city": "Port John" },
  { _id: 1, firstName: 1, secondName: 1, email: 1, "address.city": 1 })

// select_test2: brand starts with A, price 100-300 (covered)
db.products.find({ "brand.brandName": /^A/, price: { $gte: 100, $lte: 300 } },
  { _id: 1, productName: 1, price: 1, "brand.brandName": 1 })

// select_test3: brand E-M, five categories, stock > 10
db.products.find({ "brand.brandName": { $gte: "E", $lte: "M" },
                   "categories.categoryName": { $in: ["Under", "Side", "Unit", "After", "Control"] },
                   stock: { $gt: 10 } },
  { _id: 1, productName: 1, stock: 1, "brand.brandName": 1, "categories.categoryName": 1 })

// select_test4: 2024 orders with gross total > 300 (no $unwind, no $group)
db.orders.find({ orderDate: { $gte: ISODate("2024-01-01"), $lte: ISODate("2024-12-31") },
                 grossTotal: { $gt: 300 } },
  { _id: 1, orderDate: 1, grossTotal: 1, "customer.customerID": 1,
    "customer.firstName": 1, "customer.secondName": 1 })

// select_test5: products with at least one review rated below 3 (covered, no $lookup)
db.products.find({ "reviewStats.minRating": { $lt: 3 } }, { _id: 1, productName: 1 })

// select_test6: PayPal orders of customers living in Estonia, newest first (no $lookup)
db.orders.find({ paymentMethod: "PayPal", "customer.country": "Estonia" },
  { _id: 1, orderDate: 1, customer: 1, paymentMethod: 1, totalAmount: 1 })
  .sort({ orderDate: -1 })
```

Notes for equivalence (N07):

- select_test3 in PostgreSQL returns one row per (product, matching category); this find returns
  one document per product with its category array. N07 compares after expanding the array to
  (product, category) pairs, which gives exactly the PostgreSQL rows.
- select_test4's date bounds match PostgreSQL's `BETWEEN '2024-01-01' AND '2024-12-31'` on a
  timestamp: both stop at 31 Dec 00:00:00. Timestamps are migrated as UTC on both sides.
- select_test3's brand range: PostgreSQL compares with the database collation, MongoDB with
  binary order. N07 checks whether any brand name falls differently (none expected for names
  starting with a capital letter).

## 6. Writes (E4)

- **New order:** the application computes `grossTotal`, copies the customer's ID, names, city and
  country into `customer`, inserts the order, and decrements each product's `stock`. All in one
  multi-document transaction on the `mongo-rs` replica set, write concern `w:1, j:true`.
- **New review:** insert into `reviews` and update the product with
  `{ $inc: { "reviewStats.count": 1, "reviewStats.lowCount": rating < 3 ? 1 : 0 },
     $min: { "reviewStats.minRating": rating } }` in the same transaction.

## 7. Ablation variants for E6

| Variant | Change from full Mongo-optimised | Query affected |
|---|---|---|
| − compound indexes | Drop all indexes in section 4 (keep `_id`) | All |
| − computed total | select_test4 recomputes the total with `$unwind` + `$group` | select_test4 |
| − extended reference | select_test6 reaches the country with `$lookup` into customers | select_test6 |
| − review summary | select_test5 uses `$match` on reviews + `$lookup` + `$group` | select_test5 |
| − covered projection | Return whole documents (no projection) | select_test1, 2, 5 |

## 8. Test on a sample database (28 Nov 2026)

`new/tests/mongo_opt_schema_check.js` creates a throwaway database `schema_check_opt` with a few
hand-written documents in the shape of section 3, creates the section 4 indexes, runs the six
queries, checks the result counts, and reads `explain("executionStats")` to confirm that
select_test1, 2 and 5 are covered (`totalDocsExamined: 0`) and the others use their index.
It drops the database at the end. Result: see `docs/lab_notebook.md`.

## 9. Steps once the data exists (3 Dec)

1. Run the migration (N06) for each stage into `ecom_sN_opt`.
2. Run `mongo_opt_indexes.js` on each `ecom_sN_opt`.
3. Save `explain("executionStats")` for each query to `results/plans/mongo_opt/<stage>/<query>.json`.
4. ~~Compare the alternative index orders for select_test3 and select_test4~~ **done 29 Nov**
   (`new/design/compare_index_order.py`, `results/processed/index_order.csv`): current orders kept.
5. Record collection and index sizes (`db.stats()`, `$collStats`) to
   `results/processed/mongo_index_sizes_<stage>.csv`.
6. N07: compare every query's rows with PG-default.
