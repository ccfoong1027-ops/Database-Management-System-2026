# Section 4 (Research Methodology): evidence outline, R44–R59

For Che Hui, who writes the prose. One block per Report-tracker task: what the subsection must
say (from the tracker's acceptance text), the facts already settled, where the evidence is in
this repository, and what is still missing. **Status** = what can be written now:
✅ ready now · 🟡 partly (finish after the data arrives on 3 Dec) · ⏳ after the runs (6–17 Dec).

Prepared 28 Nov 2026. Re-check every fact against what was actually run at R59.

| Task | Subsection | Status | Main evidence |
|---|---|---|---|
| R44 | 4.1 Introduction | ✅ | `docs/prereg.md` 1 |
| R45 | 4.2 Research design | ✅ | `docs/prereg.md` 1–4 |
| R46 | 4.3 Objectives and criteria | ✅ | `docs/prereg.md` 3, 6 |
| R47 | 4.3 Literature step and novelty | 🟡 | `docs/novelty_check.md` |
| R48 | 4.3 Data collection | 🟡 | `docs/environment.md` "Data source"; `docs/data.md` (Shireen, due 3 Dec) |
| R49 | 4.3 Experimental setup | ✅ | `docs/environment.md`, `docker/compose.yaml` |
| R50 | 4.3 Implementation | ✅ | `new/design/`, `new/migrate/`, `new/harness/queries.py` |
| R51 | 4.3 Evaluation procedure | ✅ | `docs/prereg.md` 5, 7, 8; `new/harness/README.md` |
| R52 | 4.3 Validation of results | 🟡 | `new/tests/`, `new/harness/equivalence.py`, `TECHNEW_HANDOVER.md` "Findings" |
| R53 | 4.4 Tools and technologies | ✅ | `docs/environment.md`, `requirements-lock.txt` |
| R54 | 4.5 Flow diagram | ✅ (draw) | outline below |
| R55 | Pseudocode | ✅ | `new/migrate/migrate_to_opt.py`, `new/harness/load.py`, `writes.py` |
| R56 | Design decisions: integrity, access control, scalability, security | 🟡 | `docs/prereg.md` 3 (H5); E7/E8 not built yet |
| R57 | 4.6 Challenges and limitations | 🟡 | `docs/lab_notebook.md`, `docs/environment.md` "Differences" |
| R58 | 4.7 Summary | ⏳ | — |
| R59 | Final update | ⏳ | check against `results/raw/*/*.meta.json` |

---

## R44 — 4.1 Introduction to the methodology ✅

- Why it matters: the comparison is only meaningful if both systems get the same data,
  workload, hardware limits and durability, and if differences are tested, not eyeballed.
- What the section covers: design → criteria → literature/novelty → data → setup →
  implementation → evaluation → validation → tools → flow diagram → design decisions →
  limitations → summary.
- Mention that the plan was pre-registered (frozen as Git tag `prereg-v1`, 28 Nov 2026, before
  any timed run) and reviewed by Shireen and Bryan.
- Evidence: `docs/prereg.md` header and section 1.

## R45 — 4.2 Research design ✅

- Quantitative, experimental, comparative. NoSQL DBMS = **MongoDB 7.0.14**; relational
  comparator = **PostgreSQL 17.5**.
- Research question: `docs/prereg.md` 1 (quote it exactly).
- Four configurations (table in `docs/prereg.md` 2): PG-default, PG-tuned, Mongo-baseline,
  Mongo-optimised. Use these names everywhere (tracker R04).
- Variables (`docs/prereg.md` 4):
  - Independent: configuration, stage (s1–s3, optional s4), query (select_test1–6), clients
    (1/4/8/16/32), read/write mix (100/0, 90/10, 70/30), ablation variant.
  - Dependent: latency (mean, SD, p50, p95, p99), throughput, CPU, RAM, disk and index size,
    correctness, integrity and access-control outcomes.
  - Controlled: laptop and power mode, container limits (4 CPU, 6 GB), versions and image
    digests, data and seed 20261127, query text, run protocol, shuffled run order.
- Hypotheses H1–H5 with their support rules: `docs/prereg.md` 3 (a table works well here).
- Two fairness decisions to state: stored gross order total allowed in PG-tuned as well as
  Mongo-optimised (`prereg.md` 2.1); select_test6 means the customer's **home** country
  (`prereg.md` 2.2).

## R46 — 4.3 Objectives and criteria for comparison ✅

- Criteria and exact definitions: `docs/prereg.md` 6 (metric table). Latency is client-side
  from sending the query to the last row read into Python (`time.perf_counter_ns`).
  Percentiles: `numpy.percentile(..., method="linear")`. 1 MB = 1,048,576 bytes.
- Map each criterion to its experiment: E1 four-configuration latency; E2 scalability (stages);
  E3 concurrency (throughput, p95); E4 read/write mix; E5 CPU/RAM/disk/index; E6 ablation;
  E7 integrity; E8 access control (tracker N10–N17).
- Variability = SD and coefficient of variation; correctness = row count + SHA-256 of sorted
  result keys equal to the reference (`new/harness/equivalence.py`).

## R47 — 4.3 Literature step and novelty 🟡  ⚠️ reminder

- **Use `docs/novelty_check.md` and cite Elkomy et al. 2026** (IEEE SISY,
  doi 10.1109/SISY71351.2026.11738543, pp. 621–626). Get the exact reference from IEEE Xplore
  "Cite This" → IEEE.
- How existing solutions were collected: search log in `novelty_check.md` 1 (Google Scholar
  cited-by of the base article, 4 papers; IEEE Xplore `MongoDB PostgreSQL performance`,
  2021–2026, 21 results; date 28 Nov 2026) plus the group's 20 Lit Review articles.
- What is **not** new: `novelty_check.md` 3 "Not new" (Elkomy 2026, Sakhipov 2026,
  Ed-Daoudi 2025, Fotache 2024, Yedilkhan 2023). Say so plainly.
- What is **possibly** new, within this search only: `novelty_check.md` 3 "Possibly new" (default
  vs tuned on both systems on identical data; schema redesign with ablation; mixed read/write
  with equal durability; DBMS-level integrity and access-control tests; unpaired tests with CIs
  and Holm).
- Claims **not** to make: first, novel algorithm, best DBMS, generalisation
  (`novelty_check.md` 3).
- Missing: Bryan's and Shireen's articles (after 5 Dec); then re-check the "possibly new" list.

## R48 — 4.3 Data collection 🟡

- Source: the base study's generator, Zenodo **latest version**, record 18450184
  (doi 10.5281/zenodo.18450184, CC BY 4.0, `generate_data_v6.py`); concept DOI
  10.5281/zenodo.18084838. Why the latest version: its Readme says only it reproduces the
  paper (`TECHNEW_HANDOVER.md` decision 1; `docs/environment.md` "Data source").
- Seed 20261127, Faker 40.63.0 pinned (`requirements.txt`). Shireen's generator adds the seed
  and other fixes (tracker Tech Base BR01–BR11).
- Generator issues found (useful one sentence + footnote): no seed, dates end at
  `datetime.now()`, Stage III has 200,000 reviews where Table 2 says 300,000
  (`TECHNEW_HANDOVER.md` "Findings").
- Mongo-optimised is built **from PostgreSQL**, not from the baseline documents, so three
  configurations hold the same logical data (`new/design/mongo_opt.md` 2).
- **Missing (Shireen, `docs/data.md`, due 3 Dec):** row/document counts per stage, sizes,
  distributions, any replaced literal values. Ask her for a table of counts per stage.

## R49 — 4.3 Experimental setup ✅

- Hardware, OS, WSL2, Docker: `docs/environment.md` "Hardware", "Software", "WSL2 limits".
- Containers: `postgres:17.5`, `mongo:7.0.14` with digests (`docs/environment.md`
  "Docker images"); each limited to 4 CPUs / 6 GB (`docker/compose.yaml`); one runs at a time
  (`docker/switch.ps1`).
- Single-host topology: client processes and the database on the same laptop; MongoDB
  standalone for reads, single-node replica set `rs0` (`mongo-rs`) for transactions in E4.
- Settings for all four configurations: `docs/environment.md` "DBMS settings" (PG-default vs
  PG-tuned table; WiredTiger cache 2560 MB). Reasons for each PG-tuned value:
  `new/design/pg_tuned.md` 1.
- Differences from the article (table in `docs/environment.md` "Differences"): Ryzen 5 2500U /
  8 GB / native Windows 10 vs Core 5 120U / 15.6 GB / Docker on WSL2, so **ratios**, not
  absolute times, are compared with the article (`prereg.md` 9).

## R50 — 4.3 Implementation of the solutions ✅

Mark reused vs new clearly (a two-column table is the easiest way):

| Part | Reused from the base study | New (ours) |
|---|---|---|
| Schema PG / Mongo-baseline | Authors' generator schema and documents | — |
| Queries | Table 3 SQL and MongoDB code | Smallest adaptations where they cannot run: select_test6 SQL join, Mongo-baseline select_test5/6 (`new/harness/queries.py` docstring) |
| PG-tuned | — | Indexes per query, ANALYZE, settings, stored `grosstotal` (`new/design/pg_tuned.md`, `pg_tuned_indexes.sql`) |
| Mongo-optimised | — | Document model with computed total, extended customer reference, review summary; compound indexes by the ESR rule; covered queries (`new/design/mongo_opt.md` 3–5, `mongo_opt_indexes.js`) |
| Migration | — | PostgreSQL → Mongo-optimised (`new/migrate/migrate_to_opt.py`) |
| Harness | Article's protocol available as `--article-method` | Runner, multi-client engine, writes, pools (`new/harness/`) |

- Ablation variants (E6): `new/design/mongo_opt.md` 7 and `pg_tuned.md` 5.
- Add the EXPLAIN / explain plan evidence after 3 Dec (`results/plans/<config>/<stage>/`).

## R51 — 4.3 Evaluation procedure ✅

- Single client (E1, E2, E6): restart container → 1 cold run → 5 warm-up (kept, flagged) →
  30 measured; 3 sessions; configuration order shuffled with the seed (`prereg.md` 7).
  Optional OS page-cache drop (`runner.py --drop-os-cache`).
- Concurrency (E3): closed loop, 1/4/8/16/32 client processes, each picks one of the six
  queries at random with pool parameters; 10 s ramp-up + 60 s window; 5 repetitions
  (`new/harness/README.md` "E3 and E4").
- Mixed (E4): 8 clients, 100/0, 90/10, 70/30; writes = 50% order in one transaction, 50% stock
  decrement; PG `synchronous_commit=on`, `fsync=on`; MongoDB `w:1, j:true` on `rs0`; data
  restored and checked after every repetition (`new/harness/mixed.py`, `writes.py`).
- Parameter pools: 20 seeded values per query where available, client seed 20261127 + client
  number (`new/harness/pools.py`, `config.yaml`).
- Statistics (`prereg.md` 8; `new/analysis/README.md`): Mann-Whitney U two-sided, α = 0.05;
  Cliff's delta (0.147 / 0.33 / 0.474); bootstrap 95% CI, 10,000 resamples, seed 20261127, for
  medians and the ratio of medians; Holm within four families; session medians; throughput as
  mean and range of 5 repetitions, no test.
- Rules: no run deleted; failures counted and excluded; CV > 15% → session repeated once, both
  kept; no extra runs after seeing results (`prereg.md` 7).

## R52 — 4.3 Validation of results 🟡

- Correctness before timing: result fingerprints (row count, SHA-256 of sorted keys, order
  total sum, select_test6 order) must match PG-default for every configuration
  (`new/harness/equivalence.py`, `new/tests/test_equivalence.py`). Known difference:
  Mongo-baseline select_test3 (generator draws categories separately; 32 vs 33 pairs on test
  data).
- Automatic tests: 119 passing (`new/tests/README.md`), incl. statistics checked against
  `scipy`/`statsmodels` and bootstrap coverage.
- Repeated independent runs, sessions, seeds (R51).
- Comparison with the base paper's published numbers: Shireen's reproduction (Section 5.2,
  `base/`); compare ratios only.
- Problems found in the base article (state factually, details in Section 5): select_test6 SQL
  fails (`column a.cityid does not exist`); Mongo select_test5/6 cannot match; select_test3
  categories; select_test4 total ignores discount (`TECHNEW_HANDOVER.md` "Findings").
- Sentence required by the tracker: all results are real measurements on this machine, no
  simulated or adjusted numbers (`prereg.md` 9); raw files never edited (`results/README.md`).
- Missing: equivalence and tests on s1–s3 (after 3 Dec).

## R53 — 4.4 Tools and technologies ✅

Table from `docs/environment.md` and `requirements-lock.txt`: PostgreSQL 17.5, MongoDB
7.0.14, Docker 29.9.3 (Docker Desktop, WSL2), Python 3.12.10, psycopg 3.3.9, pymongo 4.20.2,
numpy 2.5.5, pandas 3.1.1, scipy 1.18.1, statsmodels 0.15.0, psutil 7.2.2, PyYAML 6.0.4,
matplotlib 3.11.2 (plots, N20), pytest 9.2.0, Faker 40.63.0, Git 2.56.0. Versions as locked
on 28 Nov 2026; re-check at R59.

## R54 — 4.5 Flow diagram ✅ (draw it ourselves)

Suggested boxes, left to right:

1. **Data**: seeded generator (Zenodo v-latest) → PostgreSQL `ecom_sN` and Mongo-baseline
2. **Build**: PG-tuned (indexes, ANALYZE, `grosstotal`) · Mongo-optimised (migration from
   PostgreSQL + indexes)
3. **Validate**: equivalence fingerprints + tests (gate: must pass before timing)
4. **Benchmark**: runner (E1/E2/E6), concurrent (E3), mixed (E4), monitor (E5), integrity and
   access tests (E7/E8) → raw CSV + `.meta.json`
5. **Evaluate**: summarise, stats (MWU, Cliff's δ, bootstrap CI, Holm), throughput → tables
   and figures → Section 5

## R55 — Pseudocode in IEEE format ✅

Two candidates (pick one or both):

- **Migration to Mongo-optimised** (`new/migrate/migrate_to_opt.py`): for each order, join
  customer home address, aggregate items, compute gross total, write the document with the
  extended reference; batched inserts; then the 9 count/sum checks against PostgreSQL.
- **Closed-loop client** (`new/harness/load.py` `client_main`): connect; wait at barrier; until
  window end: draw op with seed; time it; tag rampup/measured/tail.
- (Option) **Order write** (`new/harness/writes.py` `order`): draw items; compute totals; one
  transaction: insert order (+ items), decrement stock.

## R56 — Design decisions: integrity, access control, scalability, security 🟡

- Integrity: predictions in `prereg.md` 3 (H5): FK (PG only), CHECK/NOT NULL vs `$jsonSchema`
  (Mongo-optimised), uniqueness both, atomicity both (MongoDB needs `rs0`). Trade-off: the
  extended reference in Mongo-optimised can go stale (`mongo_opt.md` 3; E7 measures it).
- Access control: PG GRANT + row-level security vs MongoDB RBAC per collection/view; roles
  analyst / customer_service / admin (`prereg.md` 5 W5; container `mongo-auth`).
- Scalability: stages s1–s3 (E2) and clients (E3); single host only, so no sharding or
  replication scaling (say why it is out of scope rather than inventing an experiment).
- Security: generated passwords, git-ignored `docker/.env`; tests in a local environment only.
- Missing: E7/E8 test lists and results (N16/N17, from 10 Dec).

## R57 — 4.6 Challenges and limitations 🟡

From `docs/lab_notebook.md` and the smoke tests:

- Synthetic data; single laptop; Docker on WSL2 (not native as in the article).
- Clients share the laptop with the database: host CPU 63–75% from 4 clients up in the smoke
  test (`new/harness/README.md` smoke section).
- Generator problems (no seed, `datetime.now()`, review count) and article query problems
  (R52).
- MongoDB transactions retry under write conflicts while PostgreSQL waits on locks (E4 smoke
  test, up to 17 attempts): a behaviour difference, not a fault, but it shapes E4.
- Stock decremented without a "not below 0" guard in E4 (reason: `writes.py` docstring).
- q2 and q5 parameter pools have fewer than 20 distinct values.
- Add anything met during the real runs (6–17 Dec).

## R58 — 4.7 Summary ⏳

Tie the steps to the objectives (R46) and hypotheses (R45) once the runs are done.

## R59 — Final update ⏳

Check every number and setting against what was actually run: `.meta.json` files (git commit,
settings, image digests, cold runs), `docs/environment.md`, and `docs/prereg.md` section 10
(Deviations, if any `prereg-v2`).
