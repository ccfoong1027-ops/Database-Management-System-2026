"""The six benchmark queries for all four configurations (single source of truth).

- ``pg_default``: the article's SQL (Table 3), except select_test6, whose printed join
  ``ci.cityID = a.cityID`` cannot run (the ``address`` table has no ``cityID``); it joins
  address -> street -> city instead (``docs/prereg.md`` 2.2, ``new/design/pg_tuned.md`` 3).
- ``pg_tuned``: the same, except select_test4 reads the stored ``grosstotal``
  (``docs/prereg.md`` 2.1).
- ``mongo_base``: the article's MongoDB code for the authors' documents (latest generator),
  adapted only where it cannot run: select_test5 looks up ``product.productID``; select_test6
  filters the plain-string ``paymentMethod`` and reaches the customer's home country through
  ``customers`` (orders hold no customer address).
- ``mongo_opt``: the optimised documents (``new/design/mongo_opt.md`` section 5).

Each MongoDB entry is a function ``db -> cursor``; the harness reads every cursor to the end.
Literal values follow Table 3 (``TABLE3_LITERALS``) except three that do not exist in the seeded
data; ``LITERALS`` holds the replacements approved in ``docs/prereg.md`` section 10, D1
(29 Nov 2026), also recorded in ``docs/data.md`` section 8.
"""
from datetime import datetime

QUERY_IDS = ["q1", "q2", "q3", "q4", "q5", "q6"]
ARTICLE_NAMES = {f"q{i}": f"select_test{i}" for i in range(1, 7)}

TABLE3_LITERALS = {
    "city": "Port John",
    "brand_prefix": "A",
    "price_min": 100, "price_max": 300,
    "brand_from": "E", "brand_to": "M",
    "categories": ["Under", "Side", "Unit", "After", "Control"],
    "stock_min": 10,
    "date_from": "2024-01-01", "date_to": "2024-12-31",
    "total_min": 300,
    "rating_below": 3,
    "country": "Estonia",
    "payment": "PayPal",
}

# prereg-v2 D1: replacements for values absent from the seeded data (all three stages).
LITERALS = {**TABLE3_LITERALS,
            "city": "New Angel",
            "categories": ["Cultural", "Population", "Role"],
            "country": "Cameroon"}


def build_queries(L):
    """Build the query dict for a set of literal values (default: Table 3)."""
    # Table 3: datetime(2024, 1, 1) .. datetime(2024, 12, 31). Taken from the literal set so that
    # parameter pools (E3, E4) move the MongoDB window too; midnight, like BETWEEN ... 'date' on
    # a PostgreSQL timestamp.
    DATE_FROM = datetime.fromisoformat(L["date_from"])
    DATE_TO = datetime.fromisoformat(L["date_to"])


    def _sql_list(values):
        return ", ".join("'" + v.replace("'", "''") + "'" for v in values)


    def _q(s):
        return "'" + str(s).replace("'", "''") + "'"


    # --------------------------------------------------------------------------- PostgreSQL
    SQL_Q1 = f"""
    SELECT c.customerID, c.firstName, c.secondName, c.email, ci.cityName
    FROM customer c
    INNER JOIN address a ON c.addressID = a.addressID
    INNER JOIN street s ON a.streetID = s.streetID
    INNER JOIN city ci ON s.cityID = ci.cityID
    WHERE ci.cityName = {_q(L['city'])};
    """

    SQL_Q2 = f"""
    SELECT p.productID, p.productName, p.price, b.brandName
    FROM product p
    INNER JOIN brand b ON p.brandID = b.brandID
    WHERE b.brandName like {_q(L['brand_prefix'] + '%')}
      AND p.price between {L['price_min']} and {L['price_max']};
    """

    SQL_Q3 = f"""
    SELECT p.productID, p.productName, p.stock, b.brandName, c.categoryName
    FROM product p
    INNER JOIN brand b ON p.brandID = b.brandID
    INNER JOIN productcategory pc ON p.productID = pc.productID
    INNER JOIN category c ON pc.categoryID = c.categoryID
    WHERE b.brandName between {_q(L['brand_from'])} and {_q(L['brand_to'])}
      AND c.categoryName in ({_sql_list(L['categories'])})
      AND p.stock > {L['stock_min']};
    """

    SQL_Q4_ARTICLE = f"""
    SELECT c.customerID, c.firstName, c.secondName, o.orderID, o.orderDate,
           SUM(oi.unitPrice * oi.quantity) AS order_total
    FROM customer c
    INNER JOIN customerorder o ON c.customerID = o.customerID
    INNER JOIN orderitem oi ON o.orderID = oi.orderID
    WHERE o.orderDate BETWEEN {_q(L['date_from'])} AND {_q(L['date_to'])}
    GROUP BY c.customerID, c.firstName, c.secondName, o.orderID, o.orderDate
    HAVING SUM(oi.unitPrice * oi.quantity) > {L['total_min']};
    """

    SQL_Q4_STORED = f"""
    SELECT c.customerID, c.firstName, c.secondName, o.orderID, o.orderDate,
           o.grossTotal AS order_total
    FROM customerorder o
    INNER JOIN customer c ON c.customerID = o.customerID
    WHERE o.orderDate BETWEEN {_q(L['date_from'])} AND {_q(L['date_to'])}
      AND o.grossTotal > {L['total_min']};
    """

    SQL_Q5 = f"""
    SELECT DISTINCT p.productID, p.productName
    FROM product p
    INNER JOIN review r ON p.productID = r.productID
    WHERE r.rating < {L['rating_below']};
    """

    SQL_Q6 = f"""
    SELECT o.orderID, o.orderDate, c.customerID, c.firstName, c.secondName,
           co.countryName, pm.methodName, o.totalAmount
    FROM customerorder o
    INNER JOIN customer c ON o.customerID = c.customerID
    INNER JOIN address a ON c.addressID = a.addressID
    INNER JOIN street s ON a.streetID = s.streetID
    INNER JOIN city ci ON ci.cityID = s.cityID
    INNER JOIN country co ON co.countryID = ci.countryID
    INNER JOIN paymentmethod pm ON o.paymentMethodID = pm.methodID
    WHERE pm.methodName = {_q(L['payment'])}
      AND co.countryName = {_q(L['country'])}
    ORDER BY o.orderDate DESC;
    """

    # --------------------------------------------------------------------------- Mongo-baseline
    def mb_q1(db):
        return db.customers.find({"address.city": L["city"]})


    def mb_q2(db):
        return db.products.find({"brand.brandName": {"$regex": "^" + L["brand_prefix"]},
                                 "price": {"$gte": L["price_min"], "$lte": L["price_max"]}})


    def mb_q3(db):
        return db.products.find(
            {"stock": {"$gt": L["stock_min"]},
             "brand.brandName": {"$gte": L["brand_from"], "$lte": L["brand_to"]},
             "categories.categoryName": {"$in": L["categories"]}},
            {"productName": 1, "stock": 1, "brand.brandName": 1, "categories.categoryName": 1})


    def mb_q4(db):
        return db.orders.aggregate([
            {"$match": {"orderDate": {"$gte": DATE_FROM, "$lte": DATE_TO}}},
            {"$unwind": "$items"},
            {"$group": {"_id": "$_id", "orderDate": {"$first": "$orderDate"},
                        "customer": {"$first": "$customer"},
                        "order_total": {"$sum": {"$multiply": ["$items.unitPrice",
                                                               "$items.quantity"]}}}},
            {"$match": {"order_total": {"$gt": L["total_min"]}}},
            {"$project": {"orderID": "$_id", "orderDate": 1, "order_total": 1,
                          "firstName": "$customer.firstName",
                          "secondName": "$customer.secondName"}},
        ], allowDiskUse=True)


    def mb_q5(db):
        return db.review.aggregate([
            {"$match": {"rating": {"$lt": L["rating_below"]}}},
            {"$lookup": {"from": "products", "localField": "product.productID",   # adapted
                         "foreignField": "productID", "as": "product"}},
            {"$unwind": "$product"},
            {"$project": {"_id": 0, "productID": "$product.productID",
                          "productName": "$product.productName"}},
            {"$group": {"_id": "$productID", "productName": {"$first": "$productName"}}},
        ], allowDiskUse=True)


    def mb_q6(db):                                                                # adapted
        return db.orders.aggregate([
            {"$match": {"paymentMethod": L["payment"]}},
            {"$lookup": {"from": "customers", "localField": "customer.email",
                         "foreignField": "email", "as": "cust"}},
            {"$unwind": "$cust"},
            {"$match": {"cust.address.country": L["country"]}},
            {"$sort": {"orderDate": -1}},
            {"$project": {"orderDate": 1, "customer.firstName": 1, "customer.secondName": 1,
                          "country": "$cust.address.country", "paymentMethod": 1,
                          "totalAmount": 1}},
        ], allowDiskUse=True)


    # --------------------------------------------------------------------------- Mongo-optimised
    def mo_q1(db):
        return db.customers.find({"address.city": L["city"]},
                                 {"_id": 1, "firstName": 1, "secondName": 1, "email": 1,
                                  "address.city": 1})


    def mo_q2(db):
        return db.products.find({"brand.brandName": {"$regex": "^" + L["brand_prefix"]},
                                 "price": {"$gte": L["price_min"], "$lte": L["price_max"]}},
                                {"_id": 1, "productName": 1, "price": 1, "brand.brandName": 1})


    def mo_q3(db):
        return db.products.find(
            {"brand.brandName": {"$gte": L["brand_from"], "$lte": L["brand_to"]},
             "categories.categoryName": {"$in": L["categories"]},
             "stock": {"$gt": L["stock_min"]}},
            {"_id": 1, "productName": 1, "stock": 1, "brand.brandName": 1,
             "categories.categoryName": 1})


    def mo_q4(db):
        return db.orders.find({"orderDate": {"$gte": DATE_FROM, "$lte": DATE_TO},
                               "grossTotal": {"$gt": L["total_min"]}},
                              {"_id": 1, "orderDate": 1, "grossTotal": 1,
                               "customer.customerID": 1, "customer.firstName": 1,
                               "customer.secondName": 1})


    def mo_q5(db):
        return db.products.find({"reviewStats.minRating": {"$lt": L["rating_below"]}},
                                {"_id": 1, "productName": 1})


    def mo_q6(db):
        return db.orders.find({"paymentMethod": L["payment"], "customer.country": L["country"]},
                              {"_id": 1, "orderDate": 1, "customer": 1, "paymentMethod": 1,
                               "totalAmount": 1}).sort("orderDate", -1)


    return {
        "pg_default": {"q1": SQL_Q1, "q2": SQL_Q2, "q3": SQL_Q3, "q4": SQL_Q4_ARTICLE,
                       "q5": SQL_Q5, "q6": SQL_Q6},
        "pg_tuned": {"q1": SQL_Q1, "q2": SQL_Q2, "q3": SQL_Q3, "q4": SQL_Q4_STORED,
                     "q5": SQL_Q5, "q6": SQL_Q6},
        "mongo_base": {"q1": mb_q1, "q2": mb_q2, "q3": mb_q3, "q4": mb_q4, "q5": mb_q5,
                       "q6": mb_q6},
        "mongo_opt": {"q1": mo_q1, "q2": mo_q2, "q3": mo_q3, "q4": mo_q4, "q5": mo_q5,
                      "q6": mo_q6},
    }

QUERIES = build_queries(LITERALS)
