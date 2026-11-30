import os
import psycopg2
from faker import Faker
import random
from decimal import Decimal
from pymongo import MongoClient
from datetime import datetime,timedelta
from dotenv import load_dotenv

load_dotenv("docker/.env")
SEED = int(os.environ.get("SEED", "20261127"))
STAGE = os.environ["STAGE"] 
END_DATE = datetime(2025, 12, 20)  

SIZES = {
    "s1": dict(products=5000, customers=5000, orders=9000, reviews=30000), "s2": dict(products=100000, customers=100000, orders=100000, reviews=100000),
     "s3": dict(products=300000, customers=300000, orders=300000, reviews=300000),
}[STAGE]

# CHANGE 7 (ours): dimension-table sizes per stage, from Table 2 of the article
DIMS = {
    "s1": dict(countries=10, cities=100, streets=250, brands=130, categories=25),
    "s2": dict(countries=100, cities=500, streets=1000, brands=1000, categories=250),
    "s3": dict(countries=250, cities=1000, streets=2000, brands=2000, categories=250),
}[STAGE]


random.seed(SEED)
Faker.seed (SEED)
fake=Faker()
fake.unique.clear()
DB_NAME="ecom_"+STAGE
print("Stage",STAGE,"seed",SEED,"database",DB_NAME,SIZES)



conn = psycopg2.connect(
    dbname=DB_NAME,
    user=os.environ["PG_USER"],
    password=os.environ["PG_PASSWORD"],
    host='localhost',
    port='5432'
)
cur = conn.cursor()
client = MongoClient("mongodb://localhost:27017/")
db = client[DB_NAME]


tables = [
    'orderitem', 'customerorder', 'customer', 'address','street', 'city', 'country',
    'brand', 'category', 'productcategory', 'product',
    'orderstatus', 'paymentmethod'
]

for table in tables:
    cur.execute(f'TRUNCATE TABLE {table} CASCADE;')
conn.commit()
print("Visos lentelės ištuštintos.")


db.orders.drop()
db.customers.drop()
db.products.drop()
db.categories.drop()
db.brands.drop()
db.review.drop()


N_COUNTRIES = DIMS["countries"]
N_CITIES = DIMS["cities"]
N_STREETS = DIMS["streets"]
N_BRANDS = DIMS["brands"]
N_CATEGORIES = DIMS["categories"]
N_PRODUCTS = SIZES["products"]
N_CUSTOMERS = SIZES["customers"]
N_ORDERS =  SIZES["orders"]
N_REVIEWS = SIZES["reviews"]

countries_pg = []
cities_pg = []
streets_pg = []

countries_mongo = []
cities_mongo = []
streets_mongo = []

print("Generating countries, cities, streets...")

for _ in range(N_COUNTRIES):
    country_name = fake.country()
    cur.execute("SELECT countryID FROM country WHERE countryName = %s;", (country_name,))
    res = cur.fetchone()
    if not res:
        cur.execute("INSERT INTO country (countryName) VALUES (%s) RETURNING countryID;", (country_name,))
        country_id = cur.fetchone()[0]
    else:
        country_id = res[0]

    countries_pg.append({"countryID": country_id, "countryName": country_name})
    countries_mongo.append(country_name)

for _ in range(N_CITIES):
    city_name = fake.city()
    country = random.choice(countries_pg)
    cur.execute("INSERT INTO city (cityName, countryID) VALUES (%s, %s) RETURNING cityID;", (city_name, country["countryID"]))
    city_id = cur.fetchone()[0]
    cities_pg.append({"cityID": city_id, "cityName": city_name, "countryID": country["countryID"]})
    cities_mongo.append(city_name)

for _ in range(N_STREETS):
    street_name = fake.street_name()
    city = random.choice(cities_pg)
    cur.execute("INSERT INTO street (streetName, cityID) VALUES (%s, %s) RETURNING streetID;", (street_name, city["cityID"]))
    street_id = cur.fetchone()[0]
    streets_pg.append({"streetID": street_id, "streetName": street_name, "cityID": city["cityID"]})
    streets_mongo.append(street_name)

conn.commit()
print("Countries, cities, streets generated.")


brands_pg = []
brands_mongo = []

print("Generating brands...")

for _ in range(N_BRANDS):
    brand_name = fake.company()
    cur.execute("INSERT INTO brand (brandName) VALUES (%s) RETURNING brandID;", (brand_name,))
    brand_id = cur.fetchone()[0]
    brands_pg.append({"brandID": brand_id, "brandName": brand_name})
    brands_mongo.append({"brandName": brand_name})

conn.commit()
print("Brands generated.")


categories_pg = []
categories_mongo = []

print("Generating categories...")

for _ in range(N_CATEGORIES):
    category_name = fake.word().capitalize()
    cur.execute("INSERT INTO category (categoryName) VALUES (%s) RETURNING categoryID;", (category_name,))
    category_id = cur.fetchone()[0]
    categories_pg.append({"categoryID": category_id, "categoryName": category_name})
    categories_mongo.append({"categoryName": category_name})

conn.commit()
print("Categories generated.")


products_pg = []
products_mongo = []

print("Generating products...")

for _ in range(N_PRODUCTS):
    product_name = fake.word().capitalize() + " " + fake.word().capitalize()
    description = fake.text(max_nb_chars=150)
    price = round(random.uniform(10, 1000), 2)
    stock = random.randint(0, 100)
    brand = random.choice(brands_pg)
    cur.execute(
        "INSERT INTO product (productName, description, price, stock, brandID) VALUES (%s, %s, %s, %s, %s) RETURNING productID;",
        (product_name, description, price, stock, brand["brandID"])
    )
    product_id = cur.fetchone()[0]
    products_pg.append({
        "productID": product_id,
        "productName": product_name,
        "description": description,
        "price": price,
        "stock": stock,
        "brandID": brand["brandID"]
    })


    prod_categories = random.sample(categories_mongo, k=random.randint(1, 3))
    product_mongo = {
        "productID": product_id,
        "productName": product_name,
        "description": description,
        "price": price,
        "stock": stock,
        "brand": brand,
        "categories": prod_categories
    }
    products_mongo.append(product_mongo)

conn.commit()

for p in products_pg:
    prod_cats = random.sample(categories_pg, k=random.randint(1, 3))
    for cat in prod_cats:
        cur.execute(
            "INSERT INTO productCategory (productID, categoryID) VALUES (%s, %s);",
            (p["productID"], cat["categoryID"])
        )
conn.commit()

print("Inserting products into MongoDB...")
db.products.insert_many(products_mongo)
print("Products inserted into MongoDB.")


customers_pg = []
customers_mongo = []

print("Generating customers...")

for _ in range(N_CUSTOMERS):
    first_name = fake.first_name()
    last_name = fake.last_name()
    email = fake.unique.email()
    phone = fake.phone_number()[:15]
    street = random.choice(streets_pg)
    city = next(c for c in cities_pg if c["cityID"] == street["cityID"])
    country = next(c for c in countries_pg if c["countryID"] == city["countryID"])

    cur.execute(
        "INSERT INTO address (houseNo, apartNo, postalCode, streetID) VALUES (%s, %s, %s, %s) RETURNING addressID;",
        (fake.building_number(), random.choice([None, fake.building_number()]), fake.postcode(), street["streetID"])
    )
    address_id = cur.fetchone()[0]

    cur.execute(
        "INSERT INTO customer (firstName, secondName, email, phone, addressID) VALUES (%s, %s, %s, %s, %s) RETURNING customerID;",
        (first_name, last_name, email, phone, address_id)
    )
    customer_id = cur.fetchone()[0]

    customers_pg.append({
        "customerID": customer_id,
        "firstName": first_name,
        "secondName": last_name,
        "email": email,
        "phone": phone,
        "addressID": address_id
    })

    address_mongo = {
        "houseNo": fake.building_number(),
        "apartNo": random.choice([None, fake.building_number()]),
        "postalCode": fake.postcode(),
        "street": street["streetName"],
        "city": city["cityName"],
        "country": country["countryName"]
    }

    customer_mongo = {
        "firstName": first_name,
        "secondName": last_name,
        "email": email,
        "phone": phone,
        "address": address_mongo
    }
    customers_mongo.append(customer_mongo)

conn.commit()

print("Customers generated.")

print("Inserting customers into MongoDB...")
db.customers.insert_many(customers_mongo)
print("Customers inserted into MongoDB.")

def insert_payment_methods():
    methods = ['Credit Card', 'PayPal', 'Bank Transfer', 'Cash on Delivery']
    method_ids = []
    for method in methods:
        cur.execute("INSERT INTO paymentMethod (methodName) VALUES (%s) RETURNING methodID;", (method,))
        method_id = cur.fetchone()[0]
        method_ids.append(method_id)
    conn.commit()
    return method_ids

def insert_order_statuses():
    statuses = ['Pending', 'Shipped', 'Delivered', 'Cancelled']
    status_ids = []
    for status in statuses:
        cur.execute("INSERT INTO orderStatus (statusName) VALUES (%s) RETURNING statusID;", (status,))
        status_id = cur.fetchone()[0]
        status_ids.append(status_id)
    conn.commit()
    return status_ids

def main():
    payment_methods = insert_payment_methods()
    order_statuses = insert_order_statuses()
    print("Methods and statuses generated.")
if __name__ == "__main__":
    main()

customer_mongo_by_email = {c["email"]: c for c in customers_mongo}
print("Generating orders...")

for order_idx in range(N_ORDERS):
    customer_pg = random.choice(customers_pg)
    customer_mongo = customer_mongo_by_email[customer_pg["email"]]

    n_items = random.randint(1, 10)
    order_products_pg = random.sample(products_pg, n_items)

    items_pg = []
    items_mongo = []
    total_pg = 0

    start = datetime(2024, 1, 1)
    end = END_DATE

    order_date = fake.date_time_between(start_date=start, end_date=end)
    status_name = random.choice(['Pending', 'Shipped', 'Delivered', 'Cancelled'])
    payment_method_name = random.choice(['Credit Card', 'PayPal', 'Bank Transfer', 'Cash on Delivery'])

    for p in order_products_pg:
        quantity = random.randint(1, 5)
        discount = round(random.uniform(0, p["price"] * 0.2), 2)
        line_total = round(quantity * (p["price"] - discount), 2)
        total_pg += line_total

        items_pg.append({
            "productID": p["productID"],
            "quantity": quantity,
            "discount": discount,
            "lineTotal": line_total,
            "unitPrice": p["price"]
        })

        items_mongo.append({
            "productName": p["productName"],
            "unitPrice": p["price"],
            "quantity": quantity,
            "discount": discount,
            "lineTotal": line_total
        })

    # Shipping address
    # Pasirenkame gatvę iš SQL duomenų
    street = random.choice(streets_pg)
    city = next(c for c in cities_pg if c["cityID"] == street["cityID"])
    country = next(c for c in countries_pg if c["countryID"] == city["countryID"])

    # SQL shipping address
    cur.execute(
        "INSERT INTO address (houseNo, apartNo, postalCode, streetID) VALUES (%s, %s, %s, %s) RETURNING addressID;",
        (fake.building_number(), random.choice([None, fake.building_number()]), fake.postcode(), street["streetID"])
    )
    shipping_address_id = cur.fetchone()[0]

    # Užsakymo statusas ir mokėjimo metodas
    cur.execute("SELECT statusID FROM orderStatus WHERE statusName = %s;", (status_name,))
    status_id = cur.fetchone()[0]

    cur.execute("SELECT methodID FROM paymentMethod WHERE methodName = %s;", (payment_method_name,))
    payment_method_id = cur.fetchone()[0]

    # SQL užsakymas
    cur.execute(
        """INSERT INTO customerOrder (customerID, orderDate, statusID, shippingAddressID, totalAmount, paymentMethodID)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING orderID;""",
        (customer_pg["customerID"], order_date, status_id, shipping_address_id, total_pg, payment_method_id)
    )
    order_id = cur.fetchone()[0]

    # SQL order items
    for item in items_pg:
        cur.execute(
            """INSERT INTO orderitem (orderID, productID, quantity, unitPrice, discount) 
               VALUES (%s, %s, %s, %s, %s);""",
            (order_id, item["productID"], item["quantity"], item["unitPrice"], item["discount"])
        )

    shipping_address = {
        "street": street["streetName"],
        "houseNo": fake.building_number(),
        "apartNo": random.choice([None, fake.building_number()]),
        "postalCode": fake.postcode(),
        "city": city["cityName"],
        "country": country["countryName"] 
    }

    # MongoDB užsakymas
    order_mongo = {
        "customer": {
            "firstName": customer_mongo["firstName"],
            "secondName": customer_mongo["secondName"],
            "email": customer_mongo["email"]
        },
        "orderDate": order_date,
        "status": status_name,
        "paymentMethod": payment_method_name,
        "shippingAddress": shipping_address,
        "items": items_mongo,
        "totalAmount": round(total_pg, 2)
    }
    db.orders.insert_one(order_mongo)

print("Generating reviews...")

review_data_pg = []
review_documents_mongo = []

for _ in range(N_REVIEWS):
    # Pasirenkame atsitiktinį klientą ir produktą
    customer = random.choice(customers_pg)
    product = random.choice(products_pg)
    
    # Sukuriame review duomenis
    rating = random.randint(1, 5)
    comment = fake.sentence(nb_words=random.randint(5, 15))
    review_date = fake.date_time_between(start_date=END_DATE - timedelta(days=365),end_date=END_DATE)
    
    # PostgreSQL: įterpiame su customerID ir productID
    review_data_pg.append(
        (customer["customerID"], product["productID"], rating, comment, review_date)
    )
    
    # MongoDB: embediname produkto pavadinimą ir brand, bet id sutampa su PostgreSQL produktu
    review_doc_mongo = {
        "customerID": customer["customerID"],
        "product": {
            "productID": product["productID"],  # Sutampa su PostgreSQL
            "productName": product["productName"],
            "brand": product["brandID"]         # Galima brandName jei norisi
        },
        "rating": rating,
        "comment": comment,
        "reviewDate": review_date
    }
    review_documents_mongo.append(review_doc_mongo)

# Įterpiame į PostgreSQL
psql_insert_query = """
    INSERT INTO review (customerID, productID, rating, comment, reviewDate)
    VALUES (%s, %s, %s, %s, %s)
"""
cur.executemany(psql_insert_query, review_data_pg)
conn.commit()

# Įterpiame į MongoDB
review_collection = db["review"]
review_collection.insert_many(review_documents_mongo)


print("Reviews generated.")

conn.commit()
print("Orders generated and inserted into both DBs.")
