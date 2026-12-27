# Novelty check

Purpose: find what has already been done on tuned or schema-optimised MongoDB compared with
PostgreSQL, so that our contribution claims are limited to what the search supports.
Period: 28 Nov – 2 Dec 2026. Years searched: 2021–2026 (older only for standard references).

## 1. Search log

One row per search. "Hits screened" = the number of results whose title and abstract you
actually looked at (for example the first 30–50 by relevance).

| # | Source | Query (exactly as typed) | Date | Hits screened | Relevant | Closest work found |
|---|---|---|---|---|---|---|
| 1 | IEEE Xplore (novelty check) | `MongoDB PostgreSQL performance`, years 2021–2026 | 2026-11-28 | 21 (all) | 4 kept, 2 maybe | Elkomy et al. 2026 [13]; see "IEEE Xplore screening" below |
| 2 | ACM Digital Library | `"NoSQL" OR "MongoDB"`; `"HTAP"`; `"Databases"` | 2026-12-12 | not recorded | 2 kept | Gupta et al. 2021 [12] (ABAC compiled to MongoDB RBAC); Li & Zhang 2022 [17] |
| 3 | ScienceDirect | not searched | — | — | — | — |
| 4 | SpringerLink | `"MongoDB"`, `"PostgreSQL"`, `"performance"` | not recorded | not recorded | 2 kept | Makris et al. 2021 [8] (MongoDB vs PostgreSQL with/without indexes); Güney & Ceylan 2022 [6] |
| 5 | Taylor & Francis Online | not searched | — | — | — | — |
| 6 | DBLP | not searched | — | — | — | — |
| 7 | Google Scholar (keyword search) | not searched | — | — | — | — |
| 8 | Google Scholar "Cited by" on the base article (MDPI page shows 1 citation) | (citing papers) | 2026-11-28 | 4 | 2 | Elkomy et al. 2026 [13] (IEEE SISY); Sakhipov 2026 (method only) |
| 9 | Base article's own reference list | not searched | — | — | — | — |
| 10 | IEEE Xplore (literature review extension) | `"SQL"`, `"NoSQL"`, `"Performance"`, `"MongoDB"`, `"NewSQL"`, `"benchmark"` | 2026-12-14 | not recorded | 11 kept | Thirupattur et al. 2024 [1]; Mok 2024 [9]; Ferreira et al. 2025 [10]; Fruth et al. 2021 [11] |
| 11 | IEEE Xplore (reproducibility reference) | not recorded | not recorded | not recorded | 1 kept | Anand et al. 2026 [21] (benchmark reproducibility audit in Docker) |

### Cited-by screening (28 Nov 2026, Google Scholar, 4 citing papers)

Titles as listed by Google Scholar; not yet verified on the publisher page.

| Paper (Scholar listing) | Venue (Scholar) | Decision | Reason / next step |
|---|---|---|---|
| Comparative analysis of performance and scalability of NoSQL and relational DBMS ... (in Russian), A.A. Sakhipov, 2026 | Central Asian Scientific Journal | **Read; methodology only** | Read 28 Nov. Proposes a MongoDB vs PostgreSQL test plan but reports **no measurements** (its tables say "to measure"). Kept below as closest work, with caution |
| TimescaleDB with PostGIS versus MongoDB for Agricultural Database Workloads, M. Elkomy et al., 2026 | IEEE SISY 2026 | **Read; closest work** | Read 28 Nov. Measured benchmark incl. concurrency and scalability in Docker. Kept below |
| Performance Evaluation of Relational, JSON, and Hybrid Models in MariaDB for Dynamic Form Builders, M.S.M. Akhyar, T. Widiyaningtyas, 2026 | SISTEMASI | Not relevant | Only MariaDB (relational vs JSON inside one DBMS), no document database |
| Data Architecture Strategies for Managing Large Volumes in Cloud-Based CRM Systems, S.K. Balachandran, 2026 | Acta Innovations | Not relevant | Architecture strategies for CRM; no MongoDB vs PostgreSQL measurements |

### IEEE Xplore screening (28 Nov 2026, `MongoDB PostgreSQL performance`, 2021–2026, 21 results)

Listing as shown by IEEE Xplore; open the abstract of each "Check" paper.

| Paper | Venue | Decision | Why |
|---|---|---|---|
| Performance Analysis of Scaling NoSQL vs SQL: A Comparative Study of MongoDB, Cassandra, and PostgreSQL, D. Yedilkhan et al., 2023 | IEEE SIST 2023 | **Kept** (abstract read) | See closest work |
| Performance and Security in AI-Driven mHealth: A Comparative Evaluation of PostgreSQL, MongoDB, and Firebase ..., M. Ed-Daoudi et al., 2025 | IEEE WINCOM 2025 | **Kept** (abstract read) | See closest work |
| OLAP Performance of Distributed PostgreSQL and MongoDB on OpenStack. Preliminary Results on Smaller Scale Factors, M. Fotache et al., 2024 | RoEduNet 2024 | **Kept** (abstract read) | See closest work |
| Free DBMSs Performance for an Inventory Management System based on Spring Boot, V. Guzhov, K. Smelyakov, 2024 | IEEE eStream 2024 | Weak (abstract read) | Application-level comparison of MySQL, PostgreSQL, MongoDB, SQLite in Spring Boot; abstract gives no method or numbers. Not kept |
| An Investigation into the Efficiency of Specific Databases for Tracking Purposes in Scope of IT Startup, V. A. Franiv et al., 2023 | IEEE ELIT 2023 | Maybe | Check abstract for MongoDB vs PostgreSQL measurements |
| Multilingual Comparative Study of Query Performance: Relational vs Non-Relational Databases on Indian Languages, S. Vellaipandiyan et al., 2025 | IEEE MPCON 2025 | Maybe | Relational vs non-relational query performance; language data focus |
| TimescaleDB with PostGIS versus MongoDB for Agricultural Database Workloads (Elkomy et al.) | IEEE SISY 2026 | Kept | Already in closest work |
| Other 14 results (client- vs server-side DBs, spatial image queries, pagination, AI chatbots, RAG, knowledge graphs, atomic commit, smart grids, microservices, REST vs gRPC, blockchain, polyglot query decomposition, BETZE, AI e-commerce cost) | various | Not relevant | Not a measured MongoDB vs PostgreSQL comparison |

## 2. Closest work (one row per overlapping paper kept; report reference numbers in brackets)

| Ref (IEEE format; verified against Crossref / publisher pages) | DBMS | What it already covers | What it does not cover |
|---|---|---|---|
| [13] M. Elkomy, E. Noboa, V. W. Malgorzata, and G. Eigner, "TimescaleDB with PostGIS versus MongoDB for agricultural database workloads," in *Proc. IEEE 24th Int. Symp. Intell. Syst. Informat. (SISY)*, Pula, Croatia, 2026, pp. 621–626, doi: 10.1109/SISY71351.2026.11738543. | TimescaleDB (PostgreSQL + PostGIS) vs MongoDB | Docker containers with resource caps (4 GB, 2 vCPU) on one host; ingestion throughput; storage (MongoDB 35% smaller); median query latency (100 iterations); **concurrency** 1–30 clients (QPS, P95); **scalability** 500 k–2 M records; indexes used on both (GiST, 2dsphere) | Not e-commerce (agricultural spatiotemporal data); **no default-vs-tuned comparison** (one index setup per system, settings not varied); no MongoDB schema redesign or ablation; reads and writes measured separately, **no mixed read/write load**; **no integrity or access-control tests**; no statistical tests (means/medians only); cites the base article with a wrong issue number (no. 4 instead of no. 2) |
| (Not cited in report) A. A. Sakhipov, "Comparative analysis of the performance and scalability of NoSQL and relational database management systems in processing structured and semi-structured data" (in Russian), *Central Asian Scientific Journal*, vol. 2, no. 4 (32), pp. 540–551, 2026, doi: 10.5281/zenodo.24344243. | MongoDB 8.x vs PostgreSQL 17/18 (proposed) | A **test methodology**: identical data, CRUD + analytics, 3 data sizes, ≥30 runs with 2 warm-up runs excluded, mean/median/P95/P99, throughput, RAM, disk; recommends testing **without and with optimised indexes**; EXPLAIN and explain("executionStats"); suggests Mann-Whitney U or t-test | **No measurements at all** (result tables say "to measure"; Table 6 states it contains no timing results); proposed hardware only; education domain; no concurrency levels, no integrity or access control. Venue: regional journal, DOI issued by Zenodo, peer review not evident. Excluded from report citations |
| [19] D. Yedilkhan, A. Mukasheva, D. Bissengaliyeva, and Y. Suynullayev, "Performance analysis of scaling NoSQL vs SQL: A comparative study of MongoDB, Cassandra, and PostgreSQL," in *Proc. IEEE Int. Conf. Smart Inf. Syst. Technol. (SIST)*, Astana, Kazakhstan, 2023, pp. 479–483, doi: 10.1109/SIST58284.2023.10223568. | MongoDB, Cassandra, PostgreSQL | Scalability across cloud and on-premises setups up to 5 M rows with 100 threads; insert, select, where, and delete operations | Single-host tuning not studied; no schema optimisation or ablation; no mixed read/write contention; no integrity or access-control tests; not e-commerce analytics |
| [20] M. Ed-Daoudi, K. Moumane, Z. Mouman, I. Ait Lakhal, and F. Oudaoud, "Performance and security in AI-driven mHealth: A comparative evaluation of PostgreSQL, MongoDB, and Firebase for endometriosis management," in *Proc. 12th Int. Conf. Wireless Netw. Mobile Commun. (WINCOM)*, Riyadh, Saudi Arabia, 2025, pp. 1–7, doi: 10.1109/WINCOM65874.2025.11313464. | PostgreSQL, MongoDB, Firebase | Backend performance under load with Apache JMeter, **up to 100 concurrent users** (PostgreSQL 28–32 ms average, 0% errors); **application security** scans (MobSF, Burp Suite) | Security is tested at the **application** level (app scans, exposed API key), not DBMS integrity constraints or role-based access control; different web frameworks used per DBMS; no tuning or schema optimisation; not e-commerce |
| [14] M. Fotache, C. Badea, M.-I. Cluci, C. Pînzaru, C.-S. Eşanu, and O. Rusu, "OLAP performance of distributed PostgreSQL and MongoDB on OpenStack. Preliminary results on smaller scale factors," in *Proc. 23rd RoEduNet Conf., Netw. Educ. Res. (RoEduNet)*, Bucharest, Romania, 2024, pp. 1–6, doi: 10.1109/RoEduNet64292.2024.10722556. | PostgreSQL/Citus vs MongoDB (distributed) | **TPC-H converted to a denormalised JSON schema** in MongoDB; 296 analytical queries mapped from SQL to the Aggregation Framework; 3, 6, 9 nodes; small scale factors (0.01, 0.1 GB); Chi-square and Cochran's Q tests | Focuses on **10-minute query completion/timeouts** (MongoDB had 309 of 315 timeouts) rather than latency distributions; distributed clusters, not single host; no default-vs-tuned comparison or per-change ablation; no writes, integrity, or access control |
| [6] E. Güney and N. Ceylan, "Response times comparison of MongoDB and PostgreSQL databases in specific test scenarios," in *Electrical and Computer Engineering*, M. N. Seyman, Ed. (LNICST, vol. 436). Cham, Switzerland: Springer, 2022, pp. 178–188, doi: 10.1007/978-3-031-01984-5_15. | PostgreSQL vs MongoDB | Controlled response-time comparison on lookup and grouped queries (PostgreSQL ~2x faster on average, up to 5x on grouped queries) | Single configuration per system; no schema redesign or ablation; no concurrency, mixed writes, resource profiling, integrity, or access-control tests |
| [8] A. Makris, K. Tserpes, G. Spiliopoulos, D. Zissis, and D. Anagnostopoulos, "MongoDB vs PostgreSQL: A comparative study on performance aspects," *GeoInformatica*, vol. 25, no. 2, pp. 243–268, Apr. 2021, doi: 10.1007/s10707-020-00407-w. | PostgreSQL (PostGIS) vs MongoDB | Large-scale (146 M records) comparison of **unindexed and indexed** queries on both PostgreSQL (GiST) and MongoDB (2d/2dsphere); shows indexing sharply cuts MongoDB latency | Spatiotemporal maritime domain, not e-commerce; does not compare server-parameter tuning or document-schema redesign with per-change ablation; no mixed read/write workloads, integrity, or access-control tests |
| [9] W. Y. Mok, "A conceptual model based design methodology for MongoDB databases," in *Proc. 7th Int. Conf. Inf. Comput. Technol. (ICICT)*, Honolulu, HI, USA, 2024, pp. 151–159, doi: 10.1109/ICICT62343.2024.00030. | MongoDB | Formal conceptual-to-document design rules for embedding and avoiding cross-collection lookups in MongoDB | Schema design methodology only; does not benchmark against tuned PostgreSQL or measure per-change ablation, storage/write overhead, or integrity/access control |
| [10] S. Ferreira, J. Mendonça, B. Nogueira, W. Tiengo, and E. Andrade, "Benchmarking consistency levels of cloud-distributed NoSQL databases using YCSB," *IEEE Access*, vol. 13, pp. 63428–63438, 2025, doi: 10.1109/ACCESS.2025.3558923. | MongoDB, Cassandra, Redis | Evaluates how MongoDB consistency settings (`local`, `majority`, `linearizable`) affect throughput and runtime on YCSB read/write workloads | Distributed cloud key-value/YCSB focus; no PostgreSQL comparison, no e-commerce analytical queries or schema redesign, no integrity constraints or access-control tests |
| [11] M. Fruth, K. Dauberschmidt, and S. Scherzinger, "Josch: Managing schemas for NoSQL document stores," in *Proc. IEEE 37th Int. Conf. Data Eng. (ICDE)*, Chania, Greece, 2021, pp. 2693–2696, doi: 10.1109/ICDE51399.2021.00306. | MongoDB | Extracts implicit schemas and toggles write-time `$jsonSchema` validation on/off in MongoDB | Schema-validation tool demo only; studied apart from query/write performance benchmarking and relational foreign-key comparison |
| [12] E. Gupta, S. Sural, J. Vaidya, and V. Atluri, "Attribute-based access control for NoSQL databases," in *Proc. 11th ACM Conf. Data Appl. Secur. Privacy (CODASPY)*, Virtual Event, USA, 2021, pp. 317–319, doi: 10.1145/3422337.3450323. | MongoDB | Highlights MongoDB's coarse native RBAC and compiles ABAC policies into disjoint MongoDB roles via role mining with zero query-time overhead | Access-control mechanism only; no comparison against PostgreSQL row-level security/column grants within a shared performance benchmark |

Checklist for each paper kept:
- [x] DOI opened at https://doi.org/... and resolves to the publisher page
- [x] Title, authors, venue, year, volume, issue, pages/article number match the publisher page
- [x] Peer-reviewed, reputable publisher
- [x] Abstract, method and limitations read
- [x] Found by me in a database search (not suggested by an AI tool)

## 3. What is new and what is not

### Not new (already done by: reference numbers)
- MongoDB vs PostgreSQL(-based) comparison in Docker with resource limits, including concurrency (1–30 clients) and scalability by data size: Elkomy et al. 2026 [13].
- Reporting median and P95 latency, throughput and storage for both systems: Elkomy et al. 2026 [13].
- Comparing PostgreSQL and MongoDB with and without indexes: Makris et al. 2021 [8] (and limited two-query index check in the base study [7]).
- The idea of comparing without and with optimised indexes, ≥30 runs, P95/P99, Mann-Whitney: proposed (not executed) by Sakhipov 2026.
- Concurrent-user load testing of PostgreSQL vs MongoDB (JMeter, up to 100 users) and application-level security scanning: Ed-Daoudi et al. 2025 [20].
- Converting a relational schema into a denormalised MongoDB document schema for analytical queries or formalising MongoDB embedding rules: Fotache et al. 2024 [14] (TPC-H), Mok 2024 [9]. Our schema redesign is therefore not new as an idea; what we add is measuring each change separately (ablation) on the base article's workload.
- Write operations (insert, delete) alongside reads, and scaling across clusters: Yedilkhan et al. 2023 [19].
- Evaluating MongoDB consistency settings on YCSB workloads: Ferreira et al. 2025 [10].
- Studying MongoDB `$jsonSchema` validation or RBAC/ABAC access control in isolation: Fruth et al. 2021 [11], Gupta et al. 2021 [12].

### Possibly new (only within this search: cited-by and IEEE Xplore, 28 Nov 2026; to extend)
- Default vs tuned on **both** systems (four configurations) on identical e-commerce data,
  re-running the base article's six queries.
- A redesigned MongoDB schema with an **ablation** showing what each optimisation contributes.
- **Mixed read/write** loads (90/10, 70/30) with equal durability settings.
- **Integrity** (constraints vs $jsonSchema) and **access-control** (GRANT/RLS vs RBAC) tests at the
  **DBMS level** alongside performance. Ed-Daoudi et al. 2025 test security only at the
  application level (app scans).
- Unpaired statistical tests with confidence intervals and multiple-comparison correction.

### Claims we will not make
- first, novel algorithm, best DBMS, "no prior study used statistical tests" (the base study [7] used paired t-tests and Fotache et al. [14] used Chi-square and Cochran's Q), or that results generalise beyond this hardware and synthetic data.

## 4. Notes from inspecting the base article's data (28 Nov 2026)

- Both systems store `totalAmount` per order, but it subtracts item discounts. The article's
  select_test4 computes a different total (sum of unitPrice x quantity, no discount), so the stored
  value cannot replace it. Storing that gross total at write time (computed pattern) is therefore
  still a real optimisation for Mongo-optimised (corrected 28 Nov after reading Table 3).
- MongoDB orders refer to the customer by name and email (no customer ID) and embed the
  shipping address city and country.
