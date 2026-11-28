// Mongo-optimised indexes (N05). Design and reasons: new/design/mongo_opt.md section 4.
// Run on each optimised database, e.g.:
//   Get-Content new/design/mongo_opt_indexes.js -Raw | docker exec -i mongo mongosh ecom_s3_opt --quiet
// createIndex is idempotent: running it again with the same key and name does nothing.

const indexes = [
  // select_test1: equality on city, covered (projection fields + _id are in the key)
  ["customers", { "address.city": 1, firstName: 1, secondName: 1, email: 1, _id: 1 },
   "ix_q1_city_covered"],
  // select_test2: anchored prefix on brand name, price range, covered
  ["products", { "brand.brandName": 1, price: 1, productName: 1, _id: 1 },
   "ix_q2_brand_price_covered"],
  // select_test3: $in on the category array first (multikey, so not coverable)
  ["products", { "categories.categoryName": 1, "brand.brandName": 1, stock: 1 },
   "ix_q3_cat_brand_stock"],
  // select_test4: date range then stored gross total
  ["orders", { orderDate: 1, grossTotal: 1 }, "ix_q4_date_gross"],
  // select_test5: products whose lowest rating is below 3, covered
  ["products", { "reviewStats.minRating": 1, productName: 1, _id: 1 },
   "ix_q5_minrating_covered"],
  // select_test6: equality, equality, then the sort key (no in-memory sort)
  ["orders", { paymentMethod: 1, "customer.country": 1, orderDate: -1 },
   "ix_q6_pay_country_date"],
];

for (const [coll, key, name] of indexes) {
  db.getCollection(coll).createIndex(key, { name: name });
  print(`${db.getName()}.${coll}: ${name}`);
}
