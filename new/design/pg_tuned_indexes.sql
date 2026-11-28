-- PG-tuned: indexes and stored gross order total (N04).
-- Run on a COPY of each stage, never on the PG-default databases:
--   CREATE DATABASE ecom_s3_tuned TEMPLATE ecom_s3;   (no other connections to ecom_s3)
--   psql -U bench -d ecom_s3_tuned -v ON_ERROR_STOP=1 -f new/design/pg_tuned_indexes.sql
-- Safe to run twice (IF NOT EXISTS). Design and reasons: new/design/pg_tuned.md.
-- Identifiers are unquoted camelCase in the schema, so PostgreSQL stores them in lower case.

-- ---------------------------------------------------------------------------
-- select_test1 and select_test6: join path customer -> address -> street -> city -> country
-- PostgreSQL does not index foreign keys automatically, so each join column gets one.
CREATE INDEX IF NOT EXISTS ix_city_cityname      ON city (cityname);
CREATE INDEX IF NOT EXISTS ix_city_countryid     ON city (countryid);
CREATE INDEX IF NOT EXISTS ix_street_cityid      ON street (cityid);
CREATE INDEX IF NOT EXISTS ix_address_streetid   ON address (streetid);
CREATE INDEX IF NOT EXISTS ix_customer_addressid ON customer (addressid);

-- ---------------------------------------------------------------------------
-- select_test2: brandName LIKE 'A%' AND price BETWEEN 100 AND 300
-- text_pattern_ops lets LIKE 'A%' use the index under a non-C collation.
CREATE INDEX IF NOT EXISTS ix_brand_brandname_pattern ON brand (brandname text_pattern_ops);
-- Product rows found by brand, then filtered by price inside the index; INCLUDE avoids a heap
-- visit for productName (index-only scan once the visibility map is set by VACUUM).
CREATE INDEX IF NOT EXISTS ix_product_brand_price
    ON product (brandid, price) INCLUDE (productname, stock);

-- ---------------------------------------------------------------------------
-- select_test3: brandName BETWEEN 'E' AND 'M' AND categoryName IN (5 names) AND stock > 10
-- The category list is the most selective condition (5 of 250 categories).
CREATE INDEX IF NOT EXISTS ix_category_categoryname ON category (categoryname);
-- The primary key is (productID, categoryID); the reverse order is needed to start from a
-- category.
CREATE INDEX IF NOT EXISTS ix_productcategory_cat_prod ON productcategory (categoryid, productid);
-- Plain btree for the brand range (BETWEEN uses the default collation, not text_pattern_ops).
CREATE INDEX IF NOT EXISTS ix_brand_brandname ON brand (brandname);

-- ---------------------------------------------------------------------------
-- select_test4: orders in 2024 with SUM(unitPrice * quantity) > 300
-- Decision 2.1 in docs/prereg.md: PG-tuned stores the gross total (no discount), like
-- Mongo-optimised. It is NOT the existing totalAmount, which subtracts discounts.
ALTER TABLE customerorder ADD COLUMN IF NOT EXISTS grosstotal NUMERIC(12,2);
UPDATE customerorder o
   SET grosstotal = s.total
  FROM (SELECT orderid, SUM(unitprice * quantity) AS total
          FROM orderitem GROUP BY orderid) s
 WHERE s.orderid = o.orderid
   AND o.grosstotal IS DISTINCT FROM s.total;
CREATE INDEX IF NOT EXISTS ix_customerorder_date_gross
    ON customerorder (orderdate) INCLUDE (grosstotal, customerid);
-- Needed by the unchanged article query (ablation "no stored total") and by every join from
-- orders to their items.
CREATE INDEX IF NOT EXISTS ix_orderitem_orderid ON orderitem (orderid);

-- ---------------------------------------------------------------------------
-- select_test5: DISTINCT products with at least one review rating < 3
-- Partial index: only the low-rating reviews, already ordered by product.
CREATE INDEX IF NOT EXISTS ix_review_lowrating_product ON review (productid) WHERE rating < 3;

-- ---------------------------------------------------------------------------
-- select_test6: PayPal orders of customers whose home country is Estonia (docs/prereg.md 2.2)
-- Path: country (unique index exists) -> city -> street -> address -> customer -> orders.
CREATE INDEX IF NOT EXISTS ix_customerorder_customer_pay
    ON customerorder (customerid, paymentmethodid) INCLUDE (orderdate, totalamount);

-- ---------------------------------------------------------------------------
-- Statistics for the planner and visibility map for index-only scans.
VACUUM (ANALYZE);
