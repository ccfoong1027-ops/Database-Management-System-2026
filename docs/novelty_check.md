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
| 8 | Google Scholar "Cited by" on the base article (MDPI page shows 1 citation) | (citing papers) | 2026-11-28 | 4 | 2 to check | see "Cited-by screening" below |
| 9 | Base article's own reference list | (database-related entries) | | | | |

### Cited-by screening (28 Nov 2026, Google Scholar, 4 citing papers)

Titles as listed by Google Scholar; not yet verified on the publisher page.

| Paper (Scholar listing) | Venue (Scholar) | Decision | Reason / next step |
|---|---|---|---|
| Comparative analysis of performance and scalability of NoSQL and relational DBMS ... (in Russian), A.A. Sakhipov, 2026 | cajournal.kz | **Check** | MongoDB vs PostgreSQL performance and scalability, the same comparison as ours. Open the PDF; check peer review, DBMS versions, whether indexes/tuning, concurrency or writes were tested |
| TimescaleDB with PostGIS versus MongoDB for Agricultural Database Workloads, M. Elkomy et al., 2026 | IEEE conference (ieeexplore.ieee.org) | **Check** | PostgreSQL-based vs MongoDB, different domain. Check whether indexing, concurrency or schema design were tested |
| Performance Evaluation of Relational, JSON, and Hybrid Models in MariaDB for Dynamic Form Builders, M.S.M. Akhyar, T. Widiyaningtyas, 2026 | SISTEMASI | Not relevant | Only MariaDB (relational vs JSON inside one DBMS), no document database |
| Data Architecture Strategies for Managing Large Volumes in Cloud-Based CRM Systems, S.K. Balachandran, 2026 | Acta Innovations | Not relevant | Architecture strategies for CRM; no MongoDB vs PostgreSQL measurements (check abstract to confirm) |

## 2. Closest work (one row per paper kept, every reference verified on the publisher page)

| Ref (IEEE format, verified) | DBMS | What it already covers | What it does not cover |
|---|---|---|---|
| | | | |

Checklist for each paper kept:
- [ ] DOI opened at https://doi.org/... and resolves to the publisher page
- [ ] Title, authors, venue, year, volume, issue, pages/article number match the publisher page
- [ ] Peer-reviewed, reputable publisher
- [ ] Abstract, method and limitations read
- [ ] Found by me in a database search (not suggested by an AI tool)

## 3. What is new and what is not

### Not new (already done by: reference numbers)
-

### Possibly new (only within this search, dated, using the queries above)
-

### Claims we will not make
- first, novel algorithm, best DBMS, results generalise beyond this hardware and synthetic data

## 4. Notes from inspecting the base article's data (28 Nov 2026)

- Both the PostgreSQL schema (`customerOrder.totalAmount`) and the MongoDB orders
  (`totalAmount`) already store the order total. "Store the total at write time" is therefore
  not new by itself; the point to check is whether the article's select_test4 recomputes the
  total instead of using the stored value.
- MongoDB orders refer to the customer by name and email (no customer ID) and embed the
  shipping address city and country.
