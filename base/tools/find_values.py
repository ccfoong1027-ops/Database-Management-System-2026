"""
Ranks replacement values that exist in ALL three stages by how close their row counts are to the
article's Table 4 (select_test1 city, select_test6 country, select_test3 categories).
Run from the repo root (venv active):  python base/tools/find_values.py
Suggestions only; the values chosen are recorded in docs/prereg.md section 10, D1.
"""
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv("docker/.env")
STAGES = ["s1", "s2", "s3"]
T1 = [56, 320, 440]      # select_test1 PG
T3 = [424, 216, 5467]    # select_test3 PG
T6 = [183, 633, 402]     # select_test6 PG
CATS = ["Cultural", "Population", "Role"]   # the only names present in all three stages


def conn(s):
    return psycopg2.connect(dbname=f"ecom_{s}", user=os.environ["PG_USER"],
                            password=os.environ["PG_PASSWORD"], host="localhost", port=5432)


def rows(c, sql, params=None):
    cur = c.cursor()
    cur.execute(sql, params)
    return cur.fetchall()


def score(counts, targets):
    return sum(abs(c - t) / t for c, t in zip(counts, targets))


cities, countries = {}, {}
c3 = {}
for s in STAGES:
    c = conn(s)
    cities[s] = dict(rows(c, """SELECT ci.cityname, count(*) FROM customer cu
        JOIN address a ON cu.addressid=a.addressid JOIN street st ON a.streetid=st.streetid
        JOIN city ci ON ci.cityid=st.cityid GROUP BY ci.cityname"""))
    countries[s] = dict(rows(c, """SELECT co.countryname, count(*) FROM customerorder o
        JOIN customer cu ON o.customerid=cu.customerid JOIN address a ON cu.addressid=a.addressid
        JOIN street st ON a.streetid=st.streetid JOIN city ci ON ci.cityid=st.cityid
        JOIN country co ON co.countryid=ci.countryid JOIN paymentmethod pm ON o.paymentmethodid=pm.methodid
        WHERE pm.methodname='PayPal' GROUP BY co.countryname"""))
    c3[s] = rows(c, """SELECT count(*) FROM product p JOIN brand b ON p.brandid=b.brandid
        JOIN productcategory pc ON p.productid=pc.productid JOIN category cg ON pc.categoryid=cg.categoryid
        WHERE b.brandname BETWEEN 'E' AND 'M' AND cg.categoryname = ANY(%s) AND p.stock > 10""", (CATS,))[0][0]
    c.close()


def rank(d, targets, label):
    common = set(d["s1"]) & set(d["s2"]) & set(d["s3"])
    ranked = sorted(common, key=lambda k: score([d[s][k] for s in STAGES], targets))
    print(f"\n{label} (present in all 3 stages; article = {targets})")
    for k in ranked[:6]:
        print(f"  {k:32}", [d[s][k] for s in STAGES])


rank(cities, T1, "select_test1 CITY candidates: customers per stage")
rank(countries, T6, "select_test6 COUNTRY candidates: PayPal orders (home country) per stage")
print(f"\nselect_test3 with CATS={CATS}: rows per stage = {[c3[s] for s in STAGES]}  (article = {T3})")
