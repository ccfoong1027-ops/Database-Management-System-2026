# N01 Novelty check (Che Hui)

Purpose: find what has already been done on tuned or schema-optimised MongoDB compared with
PostgreSQL, so that our contribution claims are limited to what the search supports.
Period: 28 Nov – 2 Dec 2026. Years searched: 2021–2026 (older only for standard references).

## 1. Search log

One row per search. "Hits screened" = the number of results whose title and abstract you
actually looked at (for example the first 30–50 by relevance).

| # | Source | Query (exactly as typed) | Date | Hits screened | Relevant | Closest work found |
|---|---|---|---|---|---|---|
| 1 | IEEE Xplore | | | | | |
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

## 2. Closest work (one row per paper kept, every reference verified on the publisher page)

| Ref (IEEE format; check on publisher page before final use) | DBMS | What it already covers | What it does not cover |
|---|---|---|---|
| M. Elkomy, E. Noboa, M. Verőné Wojtaszek, and G. Eigner, "TimescaleDB with PostGIS versus MongoDB for agricultural database workloads," in *Proc. 2026 IEEE 24th Int. Symp. Intelligent Systems and Informatics (SISY)*, Pula, Croatia, 2026, pp. 621–626, doi: 10.1109/SISY71351.2026.11738543. (Author name order and pages to confirm on IEEE Xplore.) | TimescaleDB (PostgreSQL + PostGIS) vs MongoDB | Docker containers with resource caps (4 GB, 2 vCPU) on one host; ingestion throughput; storage (MongoDB 35% smaller); median query latency (100 iterations); **concurrency** 1–30 clients (QPS, P95); **scalability** 500 k–2 M records; indexes used on both (GiST, 2dsphere) | Not e-commerce (agricultural spatiotemporal data); **no default-vs-tuned comparison** (one index setup per system, settings not varied); no MongoDB schema redesign or ablation; reads and writes measured separately, **no mixed read/write load**; **no integrity or access-control tests**; no statistical tests (means/medians only); cites the base article with a wrong issue number (no. 4 instead of no. 2) |
| A. A. Sakhipov, "Comparative analysis of the performance and scalability of NoSQL and relational database management systems in processing structured and semi-structured data" (in Russian), *Central Asian Scientific Journal*, vol. 2, no. 4 (32), pp. 540–551, 2026, doi: 10.5281/zenodo.24344243. | MongoDB 8.x vs PostgreSQL 17/18 (proposed) | A **test methodology**: identical data, CRUD + analytics, 3 data sizes, ≥30 runs with 2 warm-up runs excluded, mean/median/P95/P99, throughput, RAM, disk; recommends testing **without and with optimised indexes**; EXPLAIN and explain("executionStats"); suggests Mann-Whitney U or t-test | **No measurements at all** (result tables say "to measure"; Table 6 states it contains no timing results); proposed hardware only; education domain; no concurrency levels, no integrity or access control. Venue: regional journal, DOI issued by Zenodo, peer review not evident. Use only as an example of a proposed methodology, if at all |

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
- (Add Bryan's and Shireen's Lit Review articles after 5 Dec.)

### Possibly new (only within this search: cited-by screening on 28 Nov 2026; to extend)
- Default vs tuned on **both** systems (four configurations) on identical e-commerce data,
  re-running the base article's six queries.
- A redesigned MongoDB schema with an **ablation** showing what each optimisation contributes.
- **Mixed read/write** loads (90/10, 70/30) with equal durability settings.
- **Integrity** (constraints vs $jsonSchema) and **access-control** tests alongside performance.
- Unpaired statistical tests with confidence intervals and multiple-comparison correction.

### Claims we will not make
- first, novel algorithm, best DBMS, results generalise beyond this hardware and synthetic data

## 4. Notes from inspecting the base article's data (28 Nov 2026)

- Both the PostgreSQL schema (`customerOrder.totalAmount`) and the MongoDB orders
  (`totalAmount`) already store the order total. "Store the total at write time" is therefore
  not new by itself; the point to check is whether the article's select_test4 recomputes the
  total instead of using the stored value.
- MongoDB orders refer to the customer by name and email (no customer ID) and embed the
  shipping address city and country.
