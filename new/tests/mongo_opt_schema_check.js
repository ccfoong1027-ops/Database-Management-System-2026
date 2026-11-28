// Schema check for Mongo-optimised (N05): builds a throwaway database from hand-written
// documents in the shape of new/design/mongo_opt.md section 3, creates the indexes, runs the six
// queries, checks the row counts and the plans, then drops the database.
//
// Run (from the repo root, with the `mongo` service up):
//   docker cp new/design/mongo_opt_indexes.js mongo:/tmp/mongo_opt_indexes.js
//   docker cp new/design/mongo_opt_queries.js mongo:/tmp/mongo_opt_queries.js
//   docker cp new/tests/mongo_opt_schema_check.js mongo:/tmp/check.js
//   docker exec mongo mongosh --quiet /tmp/check.js

db = db.getSiblingDB("schema_check_opt");
db.dropDatabase();

const d = (s) => ISODate(s);
db.customers.insertMany([
  { _id: 1, firstName: "Ann", secondName: "Lee", email: "a@x", address: { city: "Port John", country: "Estonia" } },
  { _id: 2, firstName: "Bo", secondName: "Kim", email: "b@x", address: { city: "Port John", country: "Latvia" } },
  { _id: 3, firstName: "Cy", secondName: "Ng", email: "c@x", address: { city: "Lake Ann", country: "Estonia" } },
  { _id: 4, firstName: "Di", secondName: "Ox", email: "d@x", address: { city: "Lake Ann", country: "Peru" } },
]);
db.products.insertMany([
  { _id: 1, productName: "P1", price: 150, stock: 20, brand: { brandID: 1, brandName: "Acme" },
    categories: [{ categoryID: 1, categoryName: "Unit" }], reviewStats: { count: 2, minRating: 2, lowCount: 1 } },
  { _id: 2, productName: "P2", price: 350, stock: 5, brand: { brandID: 2, brandName: "Apex" },
    categories: [{ categoryID: 2, categoryName: "Side" }], reviewStats: { count: 1, minRating: 4, lowCount: 0 } },
  { _id: 3, productName: "P3", price: 200, stock: 50, brand: { brandID: 3, brandName: "Beta" },
    categories: [{ categoryID: 3, categoryName: "Under" }], reviewStats: { count: 1, minRating: 5, lowCount: 0 } },
  { _id: 4, productName: "P4", price: 120, stock: 30, brand: { brandID: 4, brandName: "Fox" },
    categories: [{ categoryID: 3, categoryName: "Under" }, { categoryID: 9, categoryName: "Other" }],
    reviewStats: { count: 3, minRating: 1, lowCount: 2 } },
  { _id: 5, productName: "P5", price: 90, stock: 40, brand: { brandID: 5, brandName: "Kilo" },
    categories: [{ categoryID: 9, categoryName: "Other" }] },
  { _id: 6, productName: "P6", price: 99, stock: 15, brand: { brandID: 6, brandName: "Mu" },
    categories: [{ categoryID: 5, categoryName: "Control" }] },
  { _id: 7, productName: "P7", price: 99, stock: 5, brand: { brandID: 7, brandName: "Echo" },
    categories: [{ categoryID: 4, categoryName: "After" }] },
  { _id: 8, productName: "P8", price: 99, stock: 11, brand: { brandID: 8, brandName: "Gamma" },
    categories: [{ categoryID: 2, categoryName: "Side" }] },
  { _id: 9, productName: "P9", price: 100, stock: 1, brand: { brandID: 9, brandName: "Alpha" },
    categories: [{ categoryID: 9, categoryName: "Other" }] },
]);
const cust = (id, country) => ({ customerID: id, firstName: "F", secondName: "S", city: "C", country: country });
db.orders.insertMany([
  { _id: 1, orderDate: d("2024-03-01T09:00:00Z"), grossTotal: 500, paymentMethod: "PayPal", customer: cust(1, "Estonia"), totalAmount: 480 },
  { _id: 2, orderDate: d("2024-12-31T00:00:00Z"), grossTotal: 301, paymentMethod: "Credit Card", customer: cust(2, "Latvia"), totalAmount: 290 },
  { _id: 3, orderDate: d("2024-12-31T10:00:00Z"), grossTotal: 900, paymentMethod: "PayPal", customer: cust(4, "Peru"), totalAmount: 880 },
  { _id: 4, orderDate: d("2025-01-05T08:00:00Z"), grossTotal: 800, paymentMethod: "PayPal", customer: cust(3, "Estonia"), totalAmount: 790 },
  { _id: 5, orderDate: d("2024-06-01T08:00:00Z"), grossTotal: 300, paymentMethod: "Bank Transfer", customer: cust(4, "Peru"), totalAmount: 290 },
  { _id: 6, orderDate: d("2024-07-01T08:00:00Z"), grossTotal: 450, paymentMethod: "PayPal", customer: cust(2, "Latvia"), totalAmount: 440 },
]);

load("/tmp/mongo_opt_indexes.js");
load("/tmp/mongo_opt_queries.js");

// expected rows, worked out by hand from the documents above
const expected = { select_test1: 2, select_test2: 2, select_test3: 2, select_test4: 3,
                   select_test5: 2, select_test6: 2 };
const indexOf = { select_test1: "ix_q1_city_covered", select_test2: "ix_q2_brand_price_covered",
                  select_test3: "ix_q3_cat_brand_stock", select_test4: "ix_q4_date_gross",
                  select_test5: "ix_q5_minrating_covered", select_test6: "ix_q6_pay_country_date" };
const covered = ["select_test1", "select_test2", "select_test5"];

// With only a few documents the planner may prefer another index; that says nothing about the
// real data. So: rows must be right; if the planner chose a different index, the intended index
// is forced with hint() and must give the same rows (WARN, checked again on real data after 3 Dec).
const chosenIndexes = (plan) => (plan.match(/"indexName":"([^"]+)"/g) || [])
  .map((s) => s.split(":")[1].replace(/"/g, ""));
let failures = 0;
let warnings = 0;
for (const q of Object.keys(expected)) {
  const rows = Q[q]().toArray().length;
  const ex = Q[q]().explain("executionStats");
  const plan = JSON.stringify(ex.queryPlanner.winningPlan);
  const usesIndex = plan.includes(indexOf[q]);
  const docs = ex.executionStats.totalDocsExamined;
  const sortStage = plan.includes('"SORT"');
  let ok = rows === expected[q];
  if (covered.includes(q)) ok = ok && usesIndex && docs === 0;
  if (q === "select_test6") ok = ok && usesIndex && !sortStage;
  let note = "";
  if (ok && !usesIndex) {
    const hinted = Q[q]().hint(indexOf[q]).toArray().length;
    ok = hinted === expected[q];
    warnings++;
    note = ` | planner chose ${chosenIndexes(plan).join(", ") || "COLLSCAN"}; ` +
           `hint(${indexOf[q]}) gives ${hinted} rows -> recheck on real data`;
  }
  if (!ok) failures++;
  const tag = !ok ? "FAIL" : note ? "WARN" : "PASS";
  print(`${tag}  ${q}: rows ${rows} (expected ${expected[q]}), index ${usesIndex ? "used" : "not chosen"}, ` +
        `docsExamined ${docs}${q === "select_test6" ? (sortStage ? ", in-memory SORT" : ", no in-memory sort") : ""}${note}`);
}
const first = Q.select_test6().toArray()[0]._id;
print(`${first === 4 ? "PASS" : "FAIL"}  select_test6 order: newest first (got order ${first})`);
if (first !== 4) failures++;

db.dropDatabase();
print(failures === 0 ? `ALL CHECKS PASSED (${warnings} warning(s))` : `${failures} CHECK(S) FAILED`);
