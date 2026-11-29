// The six queries for Mongo-optimised (N05), as mongosh code, for manual use and for
// new/tests/mongo_opt_schema_check.js. The harness uses new/harness/queries.py, which is the
// single source of truth: if a query changes there, change it here too.
// Literal values here follow Table 3 (the schema check uses them). Experiments use the
// replacements in new/harness/queries.py LITERALS (docs/prereg.md section 10, D1).

const Q = {
  select_test1: () => db.customers.find(
    { "address.city": "Port John" },
    { _id: 1, firstName: 1, secondName: 1, email: 1, "address.city": 1 }),

  select_test2: () => db.products.find(
    { "brand.brandName": /^A/, price: { $gte: 100, $lte: 300 } },
    { _id: 1, productName: 1, price: 1, "brand.brandName": 1 }),

  select_test3: () => db.products.find(
    { "brand.brandName": { $gte: "E", $lte: "M" },
      "categories.categoryName": { $in: ["Under", "Side", "Unit", "After", "Control"] },
      stock: { $gt: 10 } },
    { _id: 1, productName: 1, stock: 1, "brand.brandName": 1, "categories.categoryName": 1 }),

  select_test4: () => db.orders.find(
    { orderDate: { $gte: ISODate("2024-01-01T00:00:00Z"), $lte: ISODate("2024-12-31T00:00:00Z") },
      grossTotal: { $gt: 300 } },
    { _id: 1, orderDate: 1, grossTotal: 1, "customer.customerID": 1,
      "customer.firstName": 1, "customer.secondName": 1 }),

  select_test5: () => db.products.find(
    { "reviewStats.minRating": { $lt: 3 } },
    { _id: 1, productName: 1 }),

  select_test6: () => db.orders.find(
    { paymentMethod: "PayPal", "customer.country": "Estonia" },
    { _id: 1, orderDate: 1, customer: 1, paymentMethod: 1, totalAmount: 1 })
    .sort({ orderDate: -1 }),
};
