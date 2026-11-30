"""
Row-count check for guide step 8 / tracker BR08. Run from the repo root (venv active):
    python base/tools/query_check.py      (from the repo root)
Edit the three values below ONLY after Che Hui agrees a replacement (record it in docs/data.md).

NOTE: these are COUNT checks, not the benchmark queries. For Mongo select_test5/6 the counts are
computed in two steps (the $lookup versions are very slow without an index on 300k documents),
but they return the same rows as the adapted queries.
"""
import os
from datetime import datetime
import psycopg2
import pymongo
from dotenv import load_dotenv

load_dotenv("docker/.env")
PAYMENT = "PayPal"

CITY = "New Angel"
COUNTRY = "Cameroon"
CATS = ["Cultural", "Population", "Role"]

# Article Table 4: (PG, Mongo) for stage I, II, III
ART = {
    "select_test1": [(56, 56), (320, 320), (440, 440)],
    "select_test2": [(123, 123), (2228, 2228), (6011, 6011)],
    "select_test3": [(424, 426), (216, 210), (5467, 5198)],
    "select_test4": [(5475, 5475), (59846, 59846), (179907, 179907)],
    "select_test5": [(4556, 4556), (32941, 32941), (70070, 70070)],
    "select_test6": [(183, 181), (633, 620), (402, 430)],
}

PG = {
    "select_test1": ("""SELECT count(*) FROM customer c
        JOIN address a ON c.addressid=a.addressid JOIN street s ON a.streetid=s.streetid
        JOIN city ci ON s.cityid=ci.cityid WHERE ci.cityname=%s""", (CITY,)),
    "select_test2": ("""SELECT count(*) FROM product p JOIN brand b ON p.brandid=b.brandid
        WHERE b.brandname LIKE 'A%%' AND p.price BETWEEN 100 AND 300""", ()),
    "select_test3": ("""SELECT count(*) FROM product p JOIN brand b ON p.brandid=b.brandid
        JOIN productcategory pc ON p.productid=pc.productid JOIN category c ON pc.categoryid=c.categoryid
        WHERE b.brandname BETWEEN 'E' AND 'M' AND c.categoryname = ANY(%s) AND p.stock > 10""", (CATS,)),
    "select_test4": ("""SELECT count(*) FROM (SELECT o.orderid FROM customer c
        JOIN customerorder o ON c.customerid=o.customerid JOIN orderitem oi ON o.orderid=oi.orderid
        WHERE o.orderdate BETWEEN '2024-01-01' AND '2024-12-31'
        GROUP BY c.customerid,c.firstname,c.secondname,o.orderid,o.orderdate
        HAVING SUM(oi.unitprice*oi.quantity) > 300) t""", ()),
    "select_test5": ("""SELECT count(DISTINCT p.productid) FROM product p
        JOIN review r ON p.productid=r.productid WHERE r.rating < 3""", ()),
    # corrected join (address -> street -> city), home country of the customer
    "select_test6": ("""SELECT count(*) FROM customerorder o
        JOIN customer c ON o.customerid=c.customerid JOIN address a ON c.addressid=a.addressid
        JOIN street s ON a.streetid=s.streetid JOIN city ci ON ci.cityid=s.cityid
        JOIN country co ON co.countryid=ci.countryid JOIN paymentmethod pm ON o.paymentmethodid=pm.methodid
        WHERE pm.methodname=%s AND co.countryname=%s""", (PAYMENT, COUNTRY)),
}

PRINTED_T6 = """SELECT count(*) FROM customerorder o JOIN customer c ON o.customerid=c.customerid
    JOIN address a ON c.addressid=a.addressid JOIN city ci ON ci.cityid=a.cityid"""


def pg_counts(stage):
    conn = psycopg2.connect(dbname=f"ecom_{stage}", user=os.environ["PG_USER"],
                            password=os.environ["PG_PASSWORD"], host="localhost", port=5432)
    out = {}
    cur = conn.cursor()
    for name, (sql, params) in PG.items():
        cur.execute(sql, params)
        out[name] = cur.fetchone()[0]
    # record the printed select_test6 error (reproducibility finding)
    conn.rollback()
    try:
        cur.execute(PRINTED_T6)
        out["t6_printed"] = "ran (unexpected)"
    except Exception as e:
        out["t6_printed"] = str(e).strip().splitlines()[0]
        conn.rollback()
    conn.close()
    return out


def mongo_counts(stage):
    db = pymongo.MongoClient("mongodb://localhost:27017/")[f"ecom_{stage}"]
    out = {}
    out["select_test1"] = db.customers.count_documents({"address.city": CITY})
    out["select_test2"] = db.products.count_documents(
        {"brand.brandName": {"$regex": "^A"}, "price": {"$gte": 100, "$lte": 300}})
    out["select_test3"] = db.products.count_documents(
        {"stock": {"$gt": 10}, "brand.brandName": {"$gte": "E", "$lte": "M"},
         "categories.categoryName": {"$in": CATS}})
    r = list(db.orders.aggregate([
        {"$match": {"orderDate": {"$gte": datetime(2024, 1, 1), "$lte": datetime(2024, 12, 31)}}},
        {"$unwind": "$items"},
        {"$group": {"_id": "$_id", "t": {"$sum": {"$multiply": ["$items.unitPrice", "$items.quantity"]}}}},
        {"$match": {"t": {"$gt": 300}}}, {"$count": "n"}]))
    out["select_test4"] = r[0]["n"] if r else 0
    # same rows as the $lookup version: distinct products having a review with rating < 3
    out["select_test5"] = len(db.review.distinct("product.productID", {"rating": {"$lt": 3}}))
    # home-country version: customers of COUNTRY, then PayPal orders by their e-mail
    emails = db.customers.distinct("email", {"address.country": COUNTRY})
    out["select_test6"] = db.orders.count_documents(
        {"paymentMethod": PAYMENT, "customer.email": {"$in": emails}}) if emails else 0
    return out


def main():
    for i, stage in enumerate(["s1", "s2", "s3"]):
        pg, mg = pg_counts(stage), mongo_counts(stage)
        print(f"\n=== {stage}")
        print(f"{'query':14}{'PG':>10}{'Mongo':>10}   article (PG, Mongo)")
        for q in ART:
            print(f"{q:14}{pg[q]:>10}{mg[q]:>10}   {ART[q][i]}")
        print("printed select_test6 SQL ->", pg["t6_printed"])


if __name__ == "__main__":
    main()
