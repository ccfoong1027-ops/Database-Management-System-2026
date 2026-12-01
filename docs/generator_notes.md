# Generator and schema notes (tracker B06)

Prepared by Shireen for Che Hui. Drafted with an AI assistant (Claude); include in the group's AI assistance disclosure.
Source: `generate_data_v6.py` from Zenodo record 18450184 (CC BY 4.0), MD5 in `docs/data.md`. Our seeded copy is `base/data/generate_data_v6_seeded.py`.

## Does it load both databases?

Yes. One script writes PostgreSQL (psycopg2) and MongoDB (pymongo) at the same time, row by row. It empties the 13 PostgreSQL tables with `TRUNCATE ... CASCADE` (which also empties `review`) and drops the MongoDB collections before it refills them. It does not create the schema: the tables must exist (`ecommerceDB_postgre.sql`, 14 tables).

## Tables and collections

- PostgreSQL: country, city, street, address, brand, category, product, productcategory, customer, paymentmethod, orderstatus, customerorder, orderitem, review.
- MongoDB: `products` (embedded `brand` with brandID and brandName, embedded `categories`), `customers` (embedded `address`, no customer ID), `orders` (embedded `customer` summary with name and e-mail, embedded `shippingAddress`, embedded `items`, `paymentMethod` as a plain string, stored `totalAmount`), `review` (embedded `product` with productID, productName and brandID).

## Random settings

The original script never seeds `random` or Faker, and uses `datetime.now()` for order and review dates. Our copy seeds both (20261127), fixes the end date (2025-12-20), and takes the sizes of all tables from Table 2 (seven changes, `docs/data.md` section 3). Each order has 1-10 items (`random.sample`), quantity 1-5, a discount of up to 20% of the price, and a status and payment method chosen at random from four values each.

## Quirks that we keep (we reproduce the authors' data, including these)

- Product categories are chosen once for MongoDB and again, independently, for PostgreSQL. 99.9% of products have different category sets at Stage III (`category_mismatch.py`).
- House numbers, apartment numbers and postcodes are drawn again for the MongoDB copy of an address, so those fields differ between the two systems.
- MongoDB customers have no customer ID. Orders refer to a customer by name and e-mail; reviews refer to customers by customerID.
- Orders hold the shipping address (street, city, country), not the customer's home address.
- `totalAmount` subtracts each item's discount; select_test4 sums unit price times quantity without discount.
- No secondary indexes are created in MongoDB (only `_id`). PostgreSQL has primary keys and the unique indexes on country name and customer e-mail.
- Countries are inserted once per distinct name, so repeated Faker names give fewer distinct countries than the loop count (159 at Stage III, 82 at Stage II).
- Some comments and messages are in Lithuanian.
