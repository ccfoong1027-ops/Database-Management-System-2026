"""
base/queries.py - the six article queries for the baseline reproduction (tracker B15, BR07).
Printed Table 3 queries with ONLY the adaptations listed in docs/data.md section 7 and the
replacement literals from section 8 (provisional until Che Hui approves for prereg-v2).
Compare with new/harness/queries.py (pg_default / mongo_base) before the timed runs (BR07).
"""
import os
from datetime import datetime

CITY = "New Angel"                       # article: Port John
COUNTRY = "Cameroon"                     # article: Estonia
PAYMENT = "PayPal"
CATS = ["Cultural", "Population", "Role"]    # article: Under, Side, Unit, After, Control

# select_test6 on MongoDB: "home"  = customer's home country via customers (pre-registration, 2.3)
#                          "ship"  = orders.shippingAddress.country (what an order-only find can do)
T6_MODE = os.environ.get("T6_MODE", "home")

NAMES = ["select_test1", "select_test2", "select_test3", "select_test4", "select_test5", "select_test6"]

# ---------------- PostgreSQL: (sql, params) ----------------
PG = {
    "select_test1": ("""SELECT c.customerID, c.firstName, c.secondName, c.email, ci.cityName
        FROM customer c INNER JOIN address a ON c.addressID = a.addressID
        INNER JOIN street s ON a.streetID = s.streetID
        INNER JOIN city ci ON s.cityID = ci.cityID
        WHERE ci.cityName = %s;""", (CITY,)),
    "select_test2": ("""SELECT p.productID, p.productName, p.price, b.brandName
        FROM product p INNER JOIN brand b ON p.brandID = b.brandID
        WHERE b.brandName like 'A%%' AND p.price between 100 and 300;""", ()),
    "select_test3": ("""SELECT p.productID, p.productName, p.stock, b.brandName, c.categoryName
        FROM product p INNER JOIN brand b ON p.brandID = b.brandID
        INNER JOIN productcategory pc ON p.productID = pc.productID
        INNER JOIN category c ON pc.categoryID = c.categoryID
        WHERE b.brandName between 'E' and 'M' AND c.categoryName = ANY(%s) AND p.stock > 10;""", (CATS,)),
    "select_test4": ("""SELECT c.customerID, c.firstName, c.secondName, o.orderID, o.orderDate,
        SUM(oi.unitPrice * oi.quantity) AS order_total
        FROM customer c INNER JOIN customerorder o ON c.customerID = o.customerID
        INNER JOIN orderitem oi ON o.orderID = oi.orderID
        WHERE o.orderDate BETWEEN '2024-01-01' AND '2024-12-31'
        GROUP BY c.customerID, c.firstName, c.secondName, o.orderID, o.orderDate
        HAVING SUM(oi.unitPrice * oi.quantity) > 300;""", ()),
    "select_test5": ("""SELECT DISTINCT p.productID, p.productName
        FROM product p INNER JOIN review r ON p.productID = r.productID WHERE r.rating < 3;""", ()),
    # corrected join: address -> street -> city (printed ci.cityID = a.cityID fails)
    "select_test6": ("""SELECT o.orderid, o.orderdate, c.customerid, c.firstname, c.secondname,
        co.countryname, pm.methodname, o.totalamount
        FROM customerorder o INNER JOIN customer c ON o.customerid = c.customerid
        INNER JOIN address a ON c.addressid = a.addressid
        INNER JOIN street s ON a.streetid = s.streetid
        INNER JOIN city ci ON ci.cityid = s.cityid
        INNER JOIN country co ON co.countryid = ci.countryid
        INNER JOIN paymentmethod pm ON o.paymentmethodid = pm.methodid
        WHERE pm.methodname = %s AND co.countryname = %s
        ORDER BY o.orderdate DESC;""", (PAYMENT, COUNTRY)),
}


# ---------------- MongoDB: functions returning the fully read result list ----------------
def mongo_select_test1(db, ms):
    return list(db.customers.find({"address.city": CITY}, max_time_ms=ms))


def mongo_select_test2(db, ms):
    return list(db.products.find({"brand.brandName": {"$regex": "^A"},
                                  "price": {"$gte": 100, "$lte": 300}}, max_time_ms=ms))


def mongo_select_test3(db, ms):
    return list(db.products.find(
        {"stock": {"$gt": 10}, "brand.brandName": {"$gte": "E", "$lte": "M"},
         "categories.categoryName": {"$in": CATS}},
        {"productName": 1, "stock": 1, "brand.brandName": 1, "categories.categoryName": 1},
        max_time_ms=ms))


def mongo_select_test4(db, ms):
    return list(db.orders.aggregate([
        {"$match": {"orderDate": {"$gte": datetime(2024, 1, 1), "$lte": datetime(2024, 12, 31)}}},
        {"$unwind": "$items"},
        {"$group": {"_id": "$_id", "orderDate": {"$first": "$orderDate"}, "customer": {"$first": "$customer"},
                    "order_total": {"$sum": {"$multiply": ["$items.unitPrice", "$items.quantity"]}}}},
        {"$match": {"order_total": {"$gt": 300}}},
        {"$project": {"orderID": "$_id", "orderDate": 1, "order_total": 1,
                      "firstName": "$customer.firstName", "secondName": "$customer.secondName"}},
    ], allowDiskUse=True, maxTimeMS=ms))


def mongo_select_test5(db, ms):
    # adapted: reviews store the product id at product.productID
    return list(db.review.aggregate([
        {"$match": {"rating": {"$lt": 3}}},
        {"$lookup": {"from": "products", "localField": "product.productID",
                     "foreignField": "productID", "as": "product"}},
        {"$unwind": "$product"},
        {"$project": {"_id": 0, "productID": "$product.productID", "productName": "$product.productName"}},
        {"$group": {"_id": "$productID", "productName": {"$first": "$productName"}}},
    ], allowDiskUse=True, maxTimeMS=ms))


def mongo_select_test6(db, ms):
    if T6_MODE == "ship":
        return list(db.orders.find({"paymentMethod": PAYMENT, "shippingAddress.country": COUNTRY},
                                   max_time_ms=ms))
    return list(db.orders.aggregate([
        {"$match": {"paymentMethod": PAYMENT}},
        {"$lookup": {"from": "customers", "localField": "customer.email",
                     "foreignField": "email", "as": "cust"}},
        {"$unwind": "$cust"},
        {"$match": {"cust.address.country": COUNTRY}},
        {"$sort": {"orderDate": -1}},
        {"$project": {"orderDate": 1, "customer.firstName": 1, "customer.secondName": 1,
                      "country": "$cust.address.country", "paymentMethod": 1, "totalAmount": 1}},
    ], allowDiskUse=True, maxTimeMS=ms))


MONGO = {n: globals()["mongo_" + n] for n in NAMES}
