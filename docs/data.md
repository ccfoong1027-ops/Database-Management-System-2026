# Data generation record (base reproduction)

Data generation for the base reproduction and all experiments.

## 1. Source

- Zenodo latest version, record 18450184 (doi 10.5281/zenodo.18450184, concept doi 10.5281/zenodo.18084838), CC BY 4.0. The article cites the first version (10.5281/zenodo.18084839); the authors' Readme says only the latest version reproduces the published results.
- MD5 checksums, all verified:

| File                               | MD5                              |
| ---------------------------------- | -------------------------------- |
| generate_data_v6.py                | 2248ab4f40a24376693a82896bb1ceb2 |
| ecommerceDB_postgre.sql            | 708840c95a6259a777a3a0f272effcfe |
| Readme.md                          | b92a916d21aba961721a286ce8eae6ac |
| indexed_validation_section_6_5.zip | 371c4a237eb5c296f8c5b66ad9e1b426 |

## 2. Settings

- Seed 20261127, Faker 40.63.0, Python 3.12.10, fixed end date 2025-12-20.
- Images postgres:17.5 and mongo:7.0.14. Databases `ecom_s1`, `ecom_s2`, `ecom_s3` in both systems, user `bench`.

## 3. Changes to the generator (`base/data/generate_data_v6_seeded.py`)

The original is kept unchanged. Changes 1-6 are from the data guide; change 7 is ours.

1. Seeded `random` and Faker.
2. Fixed end date (2025-12-20) instead of `datetime.now()`.
3. Per-stage counts of products, customers, orders and reviews (Table 2), chosen by `STAGE`.
4. Database names per stage; credentials read from `docker/.env`.
5. Customer lookup by dictionary (same output, faster).
6. MongoDB `review` collection dropped before regeneration.
7. **Per-stage sizes of countries, cities, streets, brands and categories from Table 2.** The first run (without this change) used the Stage III sizes for all stages, which did not match Table 2 for Stages I and II. Stages I and II were regenerated with change 7; Stage III is unchanged. Old logs: `results/raw/data_generation/s1_old_dims.log`, `s2_old_dims.log`. Approved on 29 Nov 2026 (`docs/prereg.md` section 10, D2).

## 4. Counts per stage

| Stage | Products | Customers | Orders  | Reviews | Order items (PG = Mongo) | Table 2 order items |
| ----- | -------- | --------- | ------- | ------- | ------------------------ | ------------------- |
| I     | 5,000    | 5,000     | 9,000   | 30,000  | 48,963                   | 49,474 (-1.0%)      |
| II    | 100,000  | 100,000   | 100,000 | 100,000 | 551,199                  | 549,417 (+0.3%)     |
| III   | 300,000  | 300,000   | 300,000 | 300,000 | 1,651,125                | 1,646,921 (+0.26%)  |

Order items are random (1-10 per order), so they cannot match exactly. PostgreSQL and MongoDB agree exactly at every stage.

| Stage | Countries | Cities | Streets | Brands | Categories | Table 2 (countries / cities / streets / brands / categories) |
| ----- | --------- | ------ | ------- | ------ | ---------- | ------------------------------------------------------------ |
| I     | 10        | 100    | 250     | 130    | 25         | 10 / 100 / 250 / 130 / 25                                    |
| II    | 82        | 500    | 1,000   | 1,000  | 250        | 100 / 500 / 1,000 / 1,000 / 250                              |
| III   | 159       | 1,000  | 2,000   | 2,000  | 250        | 250 / 1,000 / 2,000 / 2,000 / 250                            |

Distinct countries are below the nominal number because the generator reuses a country when Faker repeats a name (the original code does the same). Unverified: the article's Stage III data may have the same property.

## 5. Run times

| Stage | Time     |
| ----- | -------- |
| I     | 2.1 min  |
| II    | 28.4 min |
| III   | 79.6 min |

## 6. Database sizes (MB)

| Stage | PostgreSQL total | MongoDB dataSize | MongoDB storageSize | MongoDB indexSize | MongoDB totalSize | Article (PostgreSQL / MongoDB) |
| ----- | ---------------- | ---------------- | ------------------- | ----------------- | ----------------- | ------------------------------ |
| I     | 20.56            | 17.35            | 11.48               | 0.75              | 12.23             | 21.03 / 5.06                   |
| II    | 135.10           | 172.24           | 82.93               | 4.97              | 87.90             | 135.32 / 93.38                 |
| III   | 388.39           | 516.25           | 250.05              | 14.08             | 264.13            | 374.96 / 249.66                |

MongoDB indexSize is the default `_id` index only. The MongoDB size is compared using totalSize (storageSize + indexSize). Stage I MongoDB size is about 2.4 times the article's value; unexplained. At Stage III MongoDB is 32% smaller than PostgreSQL (article: about 33%).

## 7. Query adaptations

| Query                  | Change                                                                                | Reason                                                                                                      |
| ---------------------- | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| select_test6 (SQL)     | Join address -> street -> city                                                        | The printed `ci.cityID = a.cityID` fails: `column a.cityid does not exist` (confirmed at all three stages). |
| select_test5 (MongoDB) | `$lookup` uses `product.productID`                                                    | Reviews store the product ID in an embedded `product` document.                                             |
| select_test6 (MongoDB) | `paymentMethod: "PayPal"`; the customer's home country is reached through `customers` | `paymentMethod` is a plain string and orders have no customer address (pre-registration decision).          |

Row-count checks (`query_check.py`) count the same rows as these queries; for MongoDB select_test5 and select_test6 the counts are computed in two steps because the `$lookup` versions are very slow without an index.

## 8. Replaced literal values (approved 29 Nov 2026, `docs/prereg.md` section 10, D1)

The original values do not exist in the seeded data, and each replacement must exist at all three stages.

| Query        | Original                          | Replacement                                                       |
| ------------ | --------------------------------- | ----------------------------------------------------------------- |
| select_test1 | Port John                         | New Angel                                                         |
| select_test6 | Estonia                           | Cameroon                                                          |
| select_test3 | Under, Side, Unit, After, Control | Cultural, Population, Role (only three names exist in all stages) |

Brands starting with A, brands E to M and PayPal exist at all stages and are unchanged.

## 9. Row counts against article Table 4 (PostgreSQL / MongoDB)

| Query        | Stage I       | Table 4       | Stage II        | Table 4         | Stage III         | Table 4           |
| ------------ | ------------- | ------------- | --------------- | --------------- | ----------------- | ----------------- |
| select_test1 | 55 / 55       | 56 / 56       | 411 / 411       | 320 / 320       | 438 / 438         | 440 / 440         |
| select_test2 | 31 / 31       | 123 / 123     | 583 / 583       | 2,228 / 2,228   | 1,729 / 1,729     | 6,011 / 6,011     |
| select_test3 | 364 / 314     | 424 / 426     | 639 / 608       | 216 / 210       | 1,955 / 1,952     | 5,467 / 5,198     |
| select_test4 | 4,543 / 4,543 | 5,475 / 5,475 | 50,002 / 50,002 | 59,846 / 59,846 | 150,559 / 150,559 | 179,907 / 179,907 |
| select_test5 | 4,523 / 4,523 | 4,556 / 4,556 | 32,866 / 32,866 | 32,941 / 32,941 | 98,743 / 98,743   | 70,070 / 70,070   |
| select_test6 | 257 / 257     | 183 / 181     | 413 / 413       | 633 / 620       | 422 / 422         | 402 / 430         |

## 10. Findings for Section 5 (reproducibility)

- The printed select_test6 SQL cannot run on the published schema (`a.cityid` does not exist). Two MongoDB queries (select_test5, select_test6) also need field changes.
- The original literal values (Port John, Estonia, five category names) do not occur in data generated with the published generator, so replacements were needed.
- The generator picks product categories separately for PostgreSQL and MongoDB. Measured with `category_mismatch.py`, comparing category names per product: Stage I 4,976 of 5,000 products differ (99.5%; 4,253 share no category), Stage II 99,955 of 100,000 (100.0%; 98,018 share none), Stage III 299,808 of 300,000 (99.9%; 294,000 share none). Both systems average 2.00 categories per product. So select_test3 returns mostly different products in the two systems, and its row counts are similar only by chance.
- Differences from Table 4 that are not yet explained: select_test2 (lower at all stages), select_test4 (lower at Stage III), select_test5 at Stage III (98,743 vs 70,070; the article's value may correspond to about 200,000 reviews, unverified).

## 11. Dumps

Stored on the group's Google Drive (not in GitHub): https://drive.google.com/drive/folders/1evXl0_yO5G7BU573-iR2AJOs26zVeo-c

`zipfilee.zip` in that folder contains all six files below. `pg_ecom_s1.dump`, `pg_ecom_s2.dump`
and `mongo_ecom_s1.archive` are also there as single files; the other three are only in the zip.

| File                  | SHA256                                                           |
| --------------------- | ---------------------------------------------------------------- |
| pg_ecom_s1.dump       | 14aaa7af1100f76301e663789ddd87d0c26ea8dd3a6b0da97049b8902fef5800 |
| pg_ecom_s2.dump       | 6dbbccb735121fe843bf8b3ec2fcf7ac847e724d887f79a24a02e0ca3ace801e |
| pg_ecom_s3.dump       | 7d7d970f42666ecb0ad7047ab20542274fa52adc939ee0eb58e9a0af3e3e8c15 |
| mongo_ecom_s1.archive | c8c92eccf40bfde517cca009c50dbbd24c8edfcad89d64c51f6a259bf612ef9a |
| mongo_ecom_s2.archive | 333bdcc796de9ba64993151fe4e658f15aaa317cca41d086967834fb082076b9 |
| mongo_ecom_s3.archive | 895a83b5e375f0e22e9db61728da8bf039b6fa62293de91d27878fa04f97dfb1 |

Restore: `pg_restore` for the PostgreSQL dumps and `mongorestore --gzip --archive=<file>` for the MongoDB archives.
