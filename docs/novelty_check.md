# N01 Novelty check (Che Hui)

Purpose: find what has already been done on tuned or schema-optimised MongoDB compared with
PostgreSQL, so that our contribution claims are limited to what the search supports.
Period: 28 Nov – 2 Dec 2026. Years searched: 2021–2026 (older only for standard references).

## 1. Search log

One row per search. "Hits screened" = the number of results whose title and abstract you
actually looked at (for example the first 30–50 by relevance).

| # | Source | Query (exactly as typed) | Date | Hits screened | Relevant | Closest work found |
|---|---|---|---|---|---|---|
| 1 | IEEE Xplore | `MongoDB PostgreSQL performance`, years 2021–2026 | 2026-11-28 | 21 (all) | 4 kept, 2 maybe | Elkomy et al. 2026 (already kept); see "IEEE Xplore screening" below |
| 2 | ACM Digital Library | | | | | |
| 3 | ScienceDirect | | | | | |
| 4 | SpringerLink | | | | | |
| 5 | Taylor & Francis Online | | | | | |
| 6 | DBLP | | | | | |
| 7 | Google Scholar | | | | | |
| 8 | Google Scholar "Cited by" on the base article (MDPI page shows 1 citation) | (citing papers) | 2026-11-28 | 4 | 2 | Elkomy et al. 2026 (IEEE SISY); Sakhipov 2026 (method only) |
| 9 | Base article's own reference list | (database-related entries) | | | | |

### Cited-by screening (28 Nov 2026, Google Scholar, 4 citing papers)

Titles as listed by Google Scholar; not yet verified on the publisher page.

| Paper (Scholar listing) | Venue (Scholar) | Decision | Reason / next step |
|---|---|---|---|
| Comparative analysis of performance and scalability of NoSQL and relational DBMS ... (in Russian), A.A. Sakhipov, 2026 | Central Asian Scientific Journal | **Read; methodology only** | Read 28 Nov. Proposes a MongoDB vs PostgreSQL test plan but reports **no measurements** (its tables say "to measure"). Kept below as closest work, with caution |
| TimescaleDB with PostGIS versus MongoDB for Agricultural Database Workloads, M. Elkomy et al., 2026 | IEEE SISY 2026 | **Read; closest work** | Read 28 Nov. Measured benchmark incl. concurrency and scalability in Docker. Kept below |
| Performance Evaluation of Relational, JSON, and Hybrid Models in MariaDB for Dynamic Form Builders, M.S.M. Akhyar, T. Widiyaningtyas, 2026 | SISTEMASI | Not relevant | Only MariaDB (relational vs JSON inside one DBMS), no document database |
| Data Architecture Strategies for Managing Large Volumes in Cloud-Based CRM Systems, S.K. Balachandran, 2026 | Acta Innovations | Not relevant | Architecture strategies for CRM; no MongoDB vs PostgreSQL measurements (check abstract to confirm) |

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

## 2. Closest work (one row per paper kept, every reference verified on the publisher page)

| Ref (IEEE format; check on publisher page before final use) | DBMS | What it already covers | What it does not cover |
|---|---|---|---|
| M. Elkomy, E. Noboa, V. W. Malgorzata, and G. Eigner, "TimescaleDB with PostGIS versus MongoDB for agricultural database workloads," in *Proc. 2026 IEEE 24th Int. Symp. Intelligent Systems and Informatics (SISY)*, Pula, Croatia, 2026, pp. 621–626, doi: 10.1109/SISY71351.2026.11738543. (Checked on IEEE Xplore 28 Nov: authors listed as Mustafa Elkomy, Erick Noboa, Verőné Wojtaszek Malgorzata, György Eigner; printed pages 621–626 from the PDF. Confirm the author format with IEEE Xplore "Cite This" → IEEE.) | TimescaleDB (PostgreSQL + PostGIS) vs MongoDB | Docker containers with resource caps (4 GB, 2 vCPU) on one host; ingestion throughput; storage (MongoDB 35% smaller); median query latency (100 iterations); **concurrency** 1–30 clients (QPS, P95); **scalability** 500 k–2 M records; indexes used on both (GiST, 2dsphere) | Not e-commerce (agricultural spatiotemporal data); **no default-vs-tuned comparison** (one index setup per system, settings not varied); no MongoDB schema redesign or ablation; reads and writes measured separately, **no mixed read/write load**; **no integrity or access-control tests**; no statistical tests (means/medians only); cites the base article with a wrong issue number (no. 4 instead of no. 2) |
| A. A. Sakhipov, "Comparative analysis of the performance and scalability of NoSQL and relational database management systems in processing structured and semi-structured data" (in Russian), *Central Asian Scientific Journal*, vol. 2, no. 4 (32), pp. 540–551, 2026, doi: 10.5281/zenodo.24344243. | MongoDB 8.x vs PostgreSQL 17/18 (proposed) | A **test methodology**: identical data, CRUD + analytics, 3 data sizes, ≥30 runs with 2 warm-up runs excluded, mean/median/P95/P99, throughput, RAM, disk; recommends testing **without and with optimised indexes**; EXPLAIN and explain("executionStats"); suggests Mann-Whitney U or t-test | **No measurements at all** (result tables say "to measure"; Table 6 states it contains no timing results); proposed hardware only; education domain; no concurrency levels, no integrity or access control. Venue: regional journal, DOI issued by Zenodo, peer review not evident. Use only as an example of a proposed methodology, if at all |
| D. Yedilkhan, A. Mukasheva, D. Bissengaliyeva, and Y. Suynullayev, "Performance analysis of scaling NoSQL vs SQL: A comparative study of MongoDB, Cassandra, and PostgreSQL," in *Proc. 2023 IEEE Int. Conf. Smart Information Systems and Technologies (SIST)*, Astana, Kazakhstan, 2023, doi: 10.1109/SIST58284.2023.10223568. (Abstract only; get pages via "Cite This".) | MongoDB, Cassandra, PostgreSQL | Scalability on multiple clusters (cloud and on-premises); insert, select and delete operations; cost-effectiveness | (From abstract) single-host tuning not studied; no schema optimisation; no integrity or access-control tests; not e-commerce analytics |
| M. Ed-Daoudi, K. Moumane, Z. Mouman, I. AIT Lakhal, and F. Oudaoud, "Performance and security in AI-driven mHealth: A comparative evaluation of PostgreSQL, MongoDB, and Firebase for endometriosis management," in *Proc. 2025 12th Int. Conf. Wireless Networks and Mobile Communications (WINCOM)*, Riyadh, Saudi Arabia, 2025, doi: 10.1109/WINCOM65874.2025.11313464. (Abstract only; get pages via "Cite This".) | PostgreSQL, MongoDB, Firebase | Backend performance under load with Apache JMeter, **up to 100 concurrent users** (PostgreSQL 28–32 ms average, 0% errors); **application security** scans (MobSF, Burp Suite) | Security is tested at the **application** level (app scans, exposed API key), not DBMS integrity constraints or role-based access control; no tuning or schema optimisation; not e-commerce |
| M. Fotache, C. Badea, M.-I. Cluci, C. Pînzaru, C.-S. Eşanu, and O. Rusu, "OLAP performance of distributed PostgreSQL and MongoDB on OpenStack. Preliminary results on smaller scale factors," in *Proc. 2024 23rd RoEduNet Conf.: Networking in Education and Research (RoEduNet)*, Bucharest, Romania, 2024, doi: 10.1109/RoEduNet64292.2024.10722556. (Abstract only; get pages via "Cite This".) | PostgreSQL/Citus vs MongoDB (distributed) | **TPC-H converted to a denormalised JSON schema** in MongoDB; 296 analytical queries mapped from SQL to the Aggregation Framework; 3, 6, 9 nodes; small scale factors (0.01, 0.1 GB) | Reports query **success within a 10-minute timeout**, not latency distributions (from abstract); distributed, not single host; no default-vs-tuned comparison or ablation; no writes, integrity or access control |

Checklist for each paper kept:
- [ ] DOI opened at https://doi.org/... and resolves to the publisher page
- [ ] Title, authors, venue, year, volume, issue, pages/article number match the publisher page
- [ ] Peer-reviewed, reputable publisher
- [ ] Abstract, method and limitations read
- [ ] Found by me in a database search (not suggested by an AI tool)

## 3. What is new and what is not

### Not new (already done by: reference numbers)
- MongoDB vs PostgreSQL(-based) comparison in Docker with resource limits, including
  concurrency (1–30 clients) and scalability by data size: Elkomy et al. 2026.
- Reporting median and P95 latency, throughput and storage for both systems: Elkomy et al. 2026.
- The idea of comparing without and with optimised indexes, ≥30 runs, P95/P99, Mann-Whitney:
  proposed (not executed) by Sakhipov 2026.
- Concurrent-user load testing of PostgreSQL vs MongoDB (JMeter, up to 100 users):
  Ed-Daoudi et al. 2025.
- Converting a relational schema into a denormalised MongoDB document schema for analytical
  queries: Fotache et al. 2024 (TPC-H). Our schema redesign is therefore not new as an idea;
  what we add is measuring each change separately (ablation) on the base article's workload.
- Write operations (insert, delete) alongside reads, and scaling across clusters:
  Yedilkhan et al. 2023.
- (Add Bryan's and Shireen's Lit Review articles after 5 Dec.)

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
- first, novel algorithm, best DBMS, results generalise beyond this hardware and synthetic data

## 4. Notes from inspecting the base article's data (28 Nov 2026)

- Both systems store `totalAmount` per order, but it subtracts item discounts. The article's
  select_test4 computes a different total (sum of unitPrice x quantity, no discount), so the stored
  value cannot replace it. Storing that gross total at write time (computed pattern) is therefore
  still a real optimisation for Mongo-optimised (corrected 28 Nov after reading Table 3).
- MongoDB orders refer to the customer by name and email (no customer ID) and embed the
  shipping address city and country.
