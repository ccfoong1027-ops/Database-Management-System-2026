# Pre-registration — Tech New experiments (N02, N03, N18)

**Status:** Version 1, reviewed by Shireen and Bryan, frozen as Git tag `prereg-v1` on
28 Nov 2026, before any timed run (E1 starts 6 Dec 2026).
**Author:** Che Hui. **Reviewed by:** Shireen, Bryan.
**Rule:** nothing in this file is changed after the tag. Changes go in section 10 (Deviations)
of a new version `prereg-v2`, with date and reason.
**Version 2, frozen as Git tag `prereg-v2` on 29 Nov 2026, before any timed run:** sections 1–9
are unchanged from `prereg-v1`; section 10 adds deviations D1–D3, approved by Che Hui. Che Hui
froze it before Shireen's and Bryan's review of section 10, so that E1 can start; they review
it afterwards, and any change goes into a new version `prereg-v3` with date and reason.
**Version 3, frozen as Git tag `prereg-v3` on 30 Nov 2026, before any timed E6 run:** sections
1–9 and D1–D3 are unchanged; section 10 adds D4 (E6 protocol), approved by Che Hui. Shireen and
Bryan review D1–D4 afterwards.
**Version 4, frozen as Git tag `prereg-v4` on 30 Nov 2026, before any E8 run:** adds D5 (E8
protocol), approved by Che Hui; everything else unchanged.

## 1. Research question

Can a workload-aware MongoDB design (document schema and indexes matched to the queries) close
the performance gap to PostgreSQL in the base article's e-commerce read workload, and what does
it cost in storage, write performance, resource use and integrity guarantees compared with a
tuned PostgreSQL?

## 2. Configurations (identical data, seed 20261127)

| Configuration | Key | Definition |
|---|---|---|
| PG-default | `pg_default` | PostgreSQL 17.5, article settings (shared_buffers 128 MB, effective_cache_size 4 GB, work_mem 4 MB), no secondary indexes, article queries |
| PG-tuned | `pg_tuned` | Same data plus: indexes matched to each query, ANALYZE, tuned settings (see `docs/environment.md`), and a **stored gross order total** (see 2.1) |
| Mongo-baseline | `mongo_base` | MongoDB 7.0.14, the authors' document schema from the latest generator, only `_id` indexes, article queries (adapted only where they cannot run, see 2.2) |
| Mongo-optimised | `mongo_opt` | Same data, redesigned schema: stored gross order total, extended customer reference in orders (customer ID, home city, home country), review summary in products, compound indexes matched to each query, covered queries where possible |

Each database container: 4 CPUs, 6 GB RAM. One container runs at a time while timing.

### 2.1 Decision: stored order total (fairness)

select_test4 computes the order total as SUM(unitPrice × quantity), without discount. This is
not the stored `totalAmount` (which subtracts discount). Mongo-optimised stores this gross total
in each order at write time. **PG-tuned may also store it** (a column on `customerorder`,
maintained on insert), so that the comparison is not one-sided. The ablation (E6) measures what
storing it is worth in each system. Decided 28 Nov 2026.

### 2.2 Decision: query semantics

- All four configurations answer the **same question** as the article's queries in Table 3.
- Where a published query cannot run on the published schema or documents, it is adapted with
  the smallest change that keeps its logic. Every adaptation is listed in `docs/data.md`.
- **select_test6 uses the customer's home country** (the meaning of the article's SQL), not the
  shipping country. Mongo-baseline's query is adapted to reach the customer's home country;
  Mongo-optimised stores it in each order (extended reference). Decided 28 Nov 2026.
- Literal values (Port John, brand ranges, category names, Estonia, PayPal) follow Table 3.
  If a value does not exist in our generated data, the replacement is chosen **before any
  timing** and recorded in `docs/data.md`.

## 3. Hypotheses

Every test is two-sided. The "expected" direction is our prediction, written before data.

| ID | Hypothesis | Metric | Test and support rule |
|---|---|---|---|
| H1 | Mongo-optimised has a lower median warm latency than Mongo-baseline for select_test4, select_test5 and select_test6 at s2 and s3 | Median warm latency (ms) | Mann-Whitney U, Holm over the 6 tests. Supported for a query and stage if Holm-adjusted p < 0.05 **and** median(Mongo-optimised) < median(Mongo-baseline) |
| H2 | Mongo-optimised closes the gap to PG-tuned | Ratio R = median(Mongo-optimised) / median(PG-tuned), per query and stage | **Closed** if the 95% bootstrap CI of R includes 1.0 or lies entirely below 1.0. **Gap remains** if the CI lies entirely above 1.0. Reported for all 6 queries × 3 stages; expected: closed for select_test4–6, uncertain for select_test1–3 |
| H3 | Under 90/10 and 70/30 read/write mixes, Mongo-optimised has a higher write p95 latency than Mongo-baseline (it maintains extra fields), and differs from PG-tuned | Write p95 latency (ms), throughput (ops/s) | 5 repetitions per cell: described with mean and range across repetitions, no significance test. Supported if all 5 repetitions are in the expected direction |
| H4 | Mongo-optimised uses more storage than Mongo-baseline (extra fields and indexes) and less than PG-tuned | Data + index size (MB) at s1–s3 | Direct comparison of measured sizes (deterministic, no test) |
| H5 | Integrity and access control differ as predicted below | Pass/fail per test case | Each case's actual result compared with the prediction |

H5 predictions:
- Foreign keys: enforced by PostgreSQL; not available in MongoDB (orphan references accepted).
- CHECK / NOT NULL / types / ranges / enumerations: enforced by PostgreSQL constraints and by
  MongoDB `$jsonSchema` (Mongo-optimised); not enforced by Mongo-baseline (no validator).
- Uniqueness: enforced by both with unique constraints / unique indexes.
- Multi-statement atomicity: both, with a transaction (MongoDB needs the replica set `rs0`).
- Row-level security: PostgreSQL yes (policies); MongoDB no native equivalent (views only).
- Role granularity: PostgreSQL to table and column; MongoDB to collection (and views).

## 4. Variables

- **Independent:** configuration (4); stage (s1, s2, s3, optional s4); query (select_test1–6);
  concurrent clients (1, 4, 8, 16, 32); read/write mix (100/0, 90/10, 70/30); ablation variant.
- **Dependent:** latency (mean, SD, p50, p95, p99); throughput; CPU %; RAM; disk and index size;
  correctness (row count and result hash); integrity and access-control outcomes.
- **Controlled:** laptop and power mode, container limits, software versions and image digests,
  data and seed 20261127, query text, run protocol, run order (shuffled with the seed).

## 5. Workloads (N03)

| ID | Workload | Experiment | Parameters |
|---|---|---|---|
| W1 | The six queries, one client | E1, E2, E6 | Article's literal values (Table 3), for comparability |
| W2 | The six queries, 1/4/8/16/32 closed-loop clients | E3 | Seeded random parameter pools |
| W3 | Mixed 90/10 and 70/30: reads = the six queries; writes = 50% insert an order with 1–5 items, 50% decrement one product's stock | E4 | Seeded pools; 8 clients |
| W4 | Integrity test cases (invalid inserts and updates) | E7 | Fixed list of cases |
| W5 | Access matrix: roles analyst, customer_service, admin × operations | E8 | Fixed list |

**Parameter pools (W2, W3):** for each query parameter, a pool of 20 values that exist in the
data and return rows at s1–s3, drawn with seed 20261127 before any timing and stored in
`new/harness/config.yaml`. Each client draws from the pool with seed 20261127 + client number.

**Durability for writes (W3):** PostgreSQL `synchronous_commit=on`, `fsync=on`; MongoDB write
concern `w:1, j:true`. Both systems use a transaction per order (MongoDB on replica set `rs0`).

## 6. Metrics (N03)

| Metric | Definition | Unit |
|---|---|---|
| Latency | Client-side, from sending the query to the last row read into Python (`time.perf_counter_ns`) | ms |
| Mean, SD | Mean and sample SD (`ddof=1`) of measured warm runs | ms |
| p50, p95, p99 | `numpy.percentile(x, q, method="linear")`; p99 on the 90 pooled runs, descriptive | ms |
| Throughput | Successful operations / seconds of the measured window | ops/s |
| CPU, RAM | Container CPU % (ceiling 400% for 4 CPUs) and memory, sampled every 1 s | %, MB |
| Disk, index size | `pg_total_relation_size` / `pg_indexes_size`; `dbStats` storageSize / indexSize | MB (1 MB = 1,048,576 bytes) |
| Correctness | Row count and SHA-256 of the sorted result keys equal to the reference | pass/fail |

## 7. Run protocol, outliers and stopping rules

- **Single-client runs (E1, E2, E6):** restart the container → 1 cold run → 5 warm-up runs
  (kept, flagged) → 30 measured runs. 3 sessions, configuration order shuffled by the seed.
- **Concurrency and mixed runs (E3, E4):** 10 s ramp-up (discarded) + 60 s measured window,
  **5 repetitions** per cell. Decided 28 Nov 2026.
- **No run is deleted.** Failed runs (ok = false) are counted and excluded from latency
  statistics. A sensitivity analysis with and without IQR outliers may be reported, both ways.
- A session whose coefficient of variation exceeds 15% for a query is repeated once; both
  sessions are kept and reported.
- No extra runs are added after looking at results.
- **Optional stage s4** is attempted only if, by 8 Dec, a trial shows generation + load under
  2 hours and at least 40 GB of disk would remain free. Otherwise it is dropped and reported.
- Correctness tests (N07, N09) must pass before any timed run.

## 8. Statistics plan (N18)

- Unit of analysis: measured warm runs; session-level medians also reported, because
  consecutive runs are not fully independent.
- Comparison of two configurations: Mann-Whitney U, two-sided, α = 0.05.
- Effect size: Cliff's delta (|δ| < 0.147 negligible, < 0.33 small, < 0.474 medium, else large).
- Bootstrap 95% CI (10,000 resamples, seed 20261127) for medians and the ratio of medians.
- Holm correction within each family: (1) Mongo-optimised vs Mongo-baseline, (2) Mongo-optimised
  vs PG-tuned, (3) PG-tuned vs PG-default, (4) each ablation variant vs full Mongo-optimised.
- Throughput (E3, E4): 5 repetitions, mean and range; no significance test.
- No difference is called significant without the matching test. Non-supported hypotheses are
  reported as clearly as supported ones.

## 9. Fairness rules (handover 4.3)

Same machine, data, seed and workload for all four configurations; only the variable under test
changes. All settings recorded. Docker on WSL2 differs from the article's native Windows 10, so
ratios, not absolute times, are compared with the article. Same durability settings for writes.
All raw timings kept. Real measurements only; no simulated or adjusted numbers.

## 10. Deviations

### D1. Replacement literal values (29 Nov 2026; sections 2.2 and 5, W1)

**What:** three Table 3 values do not occur in the seeded data at all three stages, so the
experiments use replacements:

| Query | Table 3 value | Replacement |
|---|---|---|
| select_test1 | city Port John | New Angel |
| select_test6 | country Estonia | Cameroon (customer's home country, as in 2.2) |
| select_test3 | categories Under, Side, Unit, After, Control | Cultural, Population, Role |

All other Table 3 values (brands starting with A, price 100–300, brands E–M, stock > 10, 2024
dates, total > 300, rating < 3, PayPal) exist at all stages and are unchanged.

**Why:** prereg 2.2 requires a replacement when a value does not exist, chosen before timing.
**How chosen:** Shireen's `find_values.py` (branch `tech-base`) ranks the values present in all
three stages by the summed relative difference of their row counts from the article's Table 4,
and the closest was taken (`docs/data.md` section 8). No timing was involved.

**Consequence:** select_test3 filters on **three** categories instead of five, because only
three category names exist in all three stages (Stage I has 25 categories). Its row counts
(PostgreSQL 364 / 639 / 1,955 at s1 / s2 / s3) are therefore not comparable with Table 4
(424 / 216 / 5,467), and Section 5 compares select_test3 with the article only as a ratio
between systems, with this caveat. Code: `new/harness/queries.py` (`LITERALS`; the Table 3
values are kept as `TABLE3_LITERALS`).

### D2. Per-stage dimension sizes in the generator (29 Nov 2026; section 2, data)

**What:** the seeded generator (`base/data/generate_data_v6_seeded.py`, change 7 in
`docs/data.md` and `NOTICE.md`) uses Table 2's per-stage numbers of countries, cities, streets,
brands and categories. The authors' code uses the Stage III sizes for every stage.
**Why:** with the original sizes, Stages I and II did not match Table 2. Stage III is unchanged.
**Consequence:** none for the configurations or hypotheses. Distinct countries stay below the
nominal number (82 at s2, 159 at s3) because the generator reuses a country when Faker repeats
a name, as the original does.

### D3. Time limit per operation (29 Nov 2026; sections 2 and 7)

**What:** every query and write, in every configuration and experiment, is stopped by the
database after **600 s** (PostgreSQL `statement_timeout`; MongoDB `maxTimeMS` through the
driver's `timeoutMS`). A stopped run is recorded with `ok = 0` and error `TIMEOUT`, counted, and
excluded from latency statistics like any failed run; it is reported as "> 600 s".
- **E1, E2, E6 (single client):** after the first timeout of a query in a session, the remaining
  runs of that query in that session are not executed (listed in the run's `.meta.json`). Each
  session tries again from its cold run.
- **E3, E4 (multi-client):** an operation still running at the end of the 60 s measured window
  is stopped there; such operations were already excluded (`tail`), so this only keeps each
  repetition at 10 s + 60 s.
- **Mann-Whitney / bootstrap:** a (configuration, stage, query) with no successful measured
  run is not tested; the comparison is reported as "not completed within 600 s".

**Why:** Mongo-baseline keeps only `_id` indexes (section 2). Its adapted select_test5 and
select_test6 use `$lookup`, which scans a whole collection for each matching document. At s1
the two took about 46 s together; the work grows roughly with the square of the data size, so
s2 and s3 were estimated at hours per run, which the protocol (36 runs per cell) cannot absorb.
Keeping the baseline as defined and capping the time was preferred over adding an index to it.

**Equivalence check (N07) for those two queries at s2/s3:** the same result is computed in two
steps (`new/harness/equivalence.py --two-step`: distinct product IDs of low-rated reviews, then
the products; PayPal orders joined in Python with the customers of the chosen country), as in
Shireen's `query_check.py`. This checks the data, not the query's speed.

### D4. E6 ablation protocol (30 Nov 2026; sections 3, 7 and 8)

**What:** the prereg names E6 and its comparison family but not which queries each variant
times. Fixed before any E6 timing:

| Variant (removes one optimisation) | Queries timed | How it is made |
|---|---|---|
| PG-tuned − indexes | all six | copy `ecom_sN_tuned_noidx` of the PG-tuned database, the indexes of `pg_tuned_indexes.sql` dropped, `ANALYZE`; settings and stored total kept |
| PG-tuned − settings | all six | the PG-tuned database served by the `pg-default` service (article settings, same data volume) |
| PG-tuned − stored total | select_test4 | the article's select_test4 (GROUP BY over order items) on the PG-tuned database |
| Mongo-optimised − compound indexes | all six | the six indexes of `mongo_opt_indexes.js` hidden (`hideIndex`) during the cell, unhidden after it; `_id` kept |
| Mongo-optimised − computed total | select_test4 | total recomputed with `$unwind` + `$group` over the items |
| Mongo-optimised − extended reference | select_test6 | home country reached with `$lookup` into customers (by customer ID) |
| Mongo-optimised − review summary | select_test5 | low-rated reviews, `$lookup` into products, `$group` |
| Mongo-optimised − covered projection | select_test1, 2, 5 | whole documents returned (no projection) |

- A variant times only the queries its optimisation serves (the design tables in
  `new/design/pg_tuned.md` 5 and `mongo_opt.md` 7); for an unaffected query it would run the
  same query on the same indexes as the full configuration.
- **The full PG-tuned and Mongo-optimised are timed again inside E6** (all six queries), and
  each variant is compared with these, not with E1, so both sides share the same day and
  machine state.
- Stages s1–s3, the E1 protocol (section 7: restart, 1 cold, 5 warm-up, 30 measured runs,
  3 sessions; the ten configurations shuffled per session with `Random(20261127 + session)`),
  600 s limit (D3). Code: `new/experiments/e6.py`, `VARIANTS` in `new/harness/queries.py`.
- Before timing, every variant's timed queries must return the same rows (count, key hash,
  totals) as its full configuration at every stage.
- **Statistics:** family (4) of section 8 is read as two families: (4a) each Mongo-optimised
  variant vs full Mongo-optimised, (4b) each PG-tuned variant vs full PG-tuned; Holm within each,
  over the (variant, query, stage) tests. Same tests as section 8 (Mann-Whitney U, Cliff's delta,
  bootstrap CI of the ratio of medians). No hypothesis is attached to E6: it is reported as
  "what each optimisation is worth", including optimisations whose removal changes nothing.

**Why:** the prereg left the query set open; timing unaffected queries would only repeat the
full configuration and add tests without information. The reference is re-timed because E1 ran
on another day. Family (4) named only Mongo-optimised although `pg_tuned.md` 5 already listed
PG-tuned variants.

### D5. E8 access control and authentication overhead (30 Nov 2026; sections 3, 5 W5, 7)

**What:** W5 names the roles but not the operations or how the overhead is measured. Fixed
before any E8 run:
- **Access matrix:** 21 cases (`new/design/e8_cases.md`, from `CASES` in `new/experiments/e8.py`):
  8 analyst, 9 customer_service, 2 admin, 2 connection checks, each with a predicted outcome for
  PostgreSQL and MongoDB (`allowed`, `denied`, or `filtered` = runs but only permitted rows are
  returned or changed). customer_service is limited to customers living in Cameroon (PostgreSQL
  row-level security; MongoDB views, since it has no row-level rules). Run once on throw-away
  copies of Stage I (PG-tuned's and Mongo-optimised's databases; access control does not
  depend on the schema optimisations), MongoDB on `mongo-auth`.
- **Authentication overhead:** E1–E6 ran MongoDB without authentication, PostgreSQL always with
  password authentication. So the overhead measured is MongoDB's: Mongo-optimised's six queries,
  E1 protocol (section 7), s1–s3, 3 sessions, authentication off (`mongo`) vs on (`mongo-auth`,
  a read-only user), the order of off/on shuffled per session with `Random(20261127 + session)`;
  plus 30 new connections per session and mode (connect, authenticate, first query).
- **Statistics:** auth-on vs auth-off per (stage, query) with section 8's tests (Mann-Whitney U,
  Cliff's delta, bootstrap CI of the ratio of medians), Holm over the 18 tests; connection times
  reported as medians and ratio with bootstrap CI.

**Why:** the prereg named W5 but not its operations; the tracker task (N17) asks for the
overhead with authentication on, which only applies to MongoDB here.

### Open (not yet a deviation)

- Stage III has 300,000 reviews (Table 2); the authors' code generates 200,000. This likely
  explains select_test5 at s3 (98,743 rows vs 70,070 in Table 4). To be agreed with Shireen;
  recorded here as D6 if the data are changed.
