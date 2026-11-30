# Results handover for Section 5 (N26)

For Shireen (Section 5, Results and Discussion, tasks R60–R74); Che Hui reviews the technical
accuracy (R75). Written 30 Nov 2026 from the committed results; to be refreshed at the technical
freeze (17 Dec) only if something changes (for example if Stage IV is run). Every number below
can be regenerated with `python -m new.analysis.run_all` and is traceable to the file named next
to it. Drafted with an AI assistant (Claude) for Che Hui; include in the AI-assistance disclosure.

## 1. Where everything is

| What | File |
|---|---|
| Verdict for each hypothesis H1–H5, with evidence | `results/processed/hypotheses.md` |
| Figures 1–8 (PNG for Word, SVG), draft captions | `results/figures/`, captions in `results/figures/README.md` |
| Tables A–E (E7 integrity, E8 access, E8 connection cost, E5 storage cost, E5 CPU/memory) | `results/figures/tables.md` |
| Configuration and settings tables (Tables I–III of Section 4) | Section 4 draft; also section 2 below |
| Full statistics per comparison (medians, CIs, p, Cliff's delta) | `results/processed/stats_e1.csv`, `stats_e6.csv`, `stats_e8.csv` |
| Everything that happened, with dates and problems | `docs/lab_notebook.md` (29–30 Nov entries) |
| What was pre-registered (hypotheses, rules) and the deviations D1–D5 | `docs/prereg.md` |

## 2. Configuration table (same as Section 4, Table I)

| Configuration | Definition |
|---|---|
| PG-default | PostgreSQL 17.5, the article's settings (shared_buffers 128 MB, work_mem 4 MB), primary keys only, the article's queries |
| PG-tuned | Same data; 14 query-matched indexes, ANALYZE, tuned memory/planner settings (shared_buffers 1,536 MB, work_mem 32 MB, random_page_cost 1.1), stored gross order total |
| Mongo-baseline | MongoDB 7.0.14, the authors' documents, only `_id` indexes, the article's MongoDB queries (adapted only where they cannot run) |
| Mongo-optimised | Same logical data as PostgreSQL in redesigned documents: stored gross total (computed pattern), customer copied into orders (extended reference), review summary in products (summary pattern), 6 compound indexes, covered queries for select_test1/2/5 |

All on one laptop in Docker, each database limited to 4 CPUs and 6 GB, one database at a time.

## 3. Findings per experiment (numbers to quote)

Protocol reminder: E1, E6, E8 use 30 measured warm runs per query and session, 3 sessions
(90 runs per cell); E3 and E4 use 5 repetitions of a 60 s window. Medians are the headline
statistic (prereg 8), not means.

### E1, four configurations (H1, H2) — `stats_e1.csv`, Figure 1, Figure 2

Median latency (ms) at Stage III:

| Query | PG-default | PG-tuned | Mongo-baseline | Mongo-optimised |
|---|---|---|---|---|
| select_test1 | 27.2 | 2.5 | 86.9 | 9.9 |
| select_test2 | 17.9 | 5.2 | 115.2 | 16.5 |
| select_test3 | 22.5 | 15.4 | 172.7 | 21.2 |
| select_test4 | 829.5 | 448.8 | 2,260.8 | 1,103.6 |
| select_test5 | 138.9 | 179.0 | > 600 s | 179.0 |
| select_test6 | 51.8 | 14.6 | > 600 s | 8.5 |

- **H1 (Mongo-optimised faster than Mongo-baseline):** supported for select_test4 at Stages II
  and III (0.47x and 0.49x of the baseline time, Holm p about 1e-30). select_test5/6 at Stages
  II–III are **not testable**: the baseline never finished within 600 s (prereg-v2 D3), while
  Mongo-optimised took 8.5–179 ms. Over all 18 cells, Mongo-optimised was faster in all 14
  testable cells (13 significant); ratios 0.11–0.49 at Stage III.
- **H2 (Mongo-optimised closes the gap to PG-tuned):** gap closed in 4 of 18 cells
  (select_test6 at all stages, select_test5 at Stage III); PG-tuned stays 1.3–4.4x faster
  elsewhere, including select_test4 (expected to close, did not). Two cells change verdict with
  the E1 repeat runs (select_test3 s3, select_test5 s2): call them not robust.
- PG-tuned vs PG-default: significantly faster in most cells, but **slower in 4 of 18**: three
  at Stage I (2–10 ms queries, ms-level noise) and select_test5 at Stage III (1.29x), where the
  tuned settings led the planner to a serial plan (diagnosis in the notebook, 29 Nov).

### E2, scalability — `scaling_e2.csv`, Figure 1

Data grow 33x from Stage I to III. Scaling exponent k (1 = latency grows in step with the data):
select_test4 about 1 in every configuration (it returns half of all 2024 orders); indexed
lookups hardly grow (Mongo-optimised select_test6 k = 0.04, PG-tuned select_test1 0.15); most
others 0.4–0.8; Mongo-baseline select_test5/6 at least 1.05 and 1.42 (lower bounds, timeouts).

### E3, concurrency — `throughput_e3.csv`, Figures 3, 4, 8

Peak throughput (ops/s) at Stage I / II / III: PG-tuned 555 / 72 / 24, Mongo-optimised
489 / 60 / 22, PG-default 398 / 33 / 7, Mongo-baseline under 0.5 (its clients wait in the
`$lookup` queries). From 8 clients every configuration uses all 4 CPUs (Figure 8), so higher
client counts mostly add waiting time (p95 grows, throughput flat or falling). At Stage III with
8–32 clients Mongo-optimised sustains more than PG-tuned (17–22 vs 11–13 ops/s).

### E4, read/write mix (H3) — `throughput_e4.csv`, `write_latency_e4.csv`, Figure 5

8 clients; 0 / 10 / 30 % writes; equal durability (PostgreSQL fsync + synchronous_commit,
MongoDB w:1 j:true). Stage III throughput: Mongo-optimised 24 / 25 / 28, PG-tuned 13 / 13 / 17,
PG-default 3 / 4 / 5, Mongo-baseline < 0.2 ops/s. Throughput rises with more writes because a
write is cheaper than the average read (not because writes speed reads up).
- **H3 (a) not supported:** Mongo-optimised's write p95 was never above Mongo-baseline's;
  caveat: the baseline managed only 1–3 writes per repetition (none at Stage II).
- **H3 (b) supported at Stages II–III:** Mongo-optimised's write p95 always below PG-tuned's
  (about 60 vs 110 ms); mixed at Stage I.
- All 180 repetitions restored the data exactly afterwards (data fingerprint checked).

### E5, resources and storage (H4) — Figures 6, 8, Tables D–E

- **H4 supported** at all stages: Mongo-baseline < Mongo-optimised < PG-tuned (Stage III 260.5 <
  315.4 < 488.1 MB data + indexes; PG-default 378.5).
- Cost of the optimisations at Stage III: PG-tuned +110 MB (indexes 82 MB; stored total at most
  22.5 MB), Mongo-optimised +55 MB (indexes 53 MB; document changes only +2.7 MB). Mostly indexes.
- CPU at 4 CPUs from 8 clients; memory < 2.6 GB of 6 GB everywhere (container memory includes
  the database cache).

### E6, ablation — `stats_e6.csv`, Figure 7

Slowdown when one optimisation is removed (variant / full, Stage I / II / III):
extended reference (select_test6) 12x / 161x / 395x — the largest effect; review summary
(select_test5) 30x / 14x / 19x; stored total about 2x in both systems; covered projection
select_test5 5–7x but mixed for select_test1/2; indexes up to 22x (MongoDB) and 11x (PostgreSQL)
for select_test1–3 and 6. 61 of 75 comparisons significant after Holm.

### E7, integrity (H5) — `integrity_e7.csv`, Table A

92 of 92 outcomes as predicted. Foreign keys only in PostgreSQL (deleting a customer in MongoDB
left 5 orders pointing at nothing); with a `$jsonSchema` validator Mongo-optimised rejects the
same missing/typed/range/enumeration errors as PostgreSQL, Mongo-baseline accepts all of them;
PostgreSQL silently rounds stock 2.5 to 3; transactions roll back in both; the extended reference
goes stale when a customer moves (2 of 2 orders kept the old country).

### E8, access control (H5) — `access_e8.csv`, `connections_e8.csv`, Tables B–C

42 of 42 outcomes as predicted. PostgreSQL row-level security limits customer service to its
country's rows (544 of 5,000 customers); MongoDB has no row-level rules, so the same role could
change a customer elsewhere, and it cannot limit updates to some fields (could change an order
total; PostgreSQL's column grant refused it). Authentication in MongoDB: no systematic cost per
query; about +8.5 ms per new connection (1.23x, CI 1.13–1.43).

## 4. Suggested order of the enhancement results (R63)

1. Configurations (Table I) and validation (all four return identical results; 157 automated tests).
2. E1 latency (Figure 1, H1 and H2 with Figure 2).
3. E2 scalability (Figure 1 again, exponents in the text).
4. E3 concurrency (Figures 3, 4; CPU ceiling Figure 8).
5. E4 read/write mix (Figure 5, H3).
6. E5 storage and resources (Figure 6, Tables D–E, H4).
7. E6 ablation (Figure 7): explains *why* E1 looks as it does.
8. E7 and E8 (Tables A–C, H5).
9. Summary table of H1–H5 verdicts (`hypotheses.md`).

## 5. Surprises worth discussing (R66, R72)

- select_test4 is **faster without its index** in both systems (0.72x MongoDB, 0.85x PostgreSQL
  at Stage III): half of all orders are in 2024, so a full scan beats the date index.
- PG-tuned's settings made select_test5 at Stage III slower (lost parallel plan); with the
  article's settings it was 0.62x of the tuned time (E6). Tuning is not automatically better.
- The schema redesign matters far more than indexes for MongoDB: removing the extended
  reference costs up to 395x, removing all compound indexes at most 22x.
- H3 was wrong: maintaining extra fields did not make Mongo-optimised's writes slower.
- Covering projections helped select_test5 but not select_test1 at Stage III (0.63x).

## 6. Limitations to state (R70, R72)

One laptop, Docker on WSL 2, synthetic data; client and database share the CPU (from 8 clients
all 4 CPUs are busy); absolute times are not comparable with the article (different hardware),
only ratios; Mongo-baseline's `$lookup` queries time out at Stages II–III, so H1 is partly
untestable; Mongo-baseline wrote too few times for a solid H3 (a); the E7 validator was not
present in E1–E6, so its write cost is unmeasured; Stage IV not run (decision by 8 Dec); container
memory includes cache; the stored-total storage cost is an upper bound.

## 7. Do not claim

- That MongoDB (or PostgreSQL) is faster in general: it depends on query and design.
- Any comparison of our absolute times with the article's (different hardware); ratios only.
- Significance without the matching test (E3/E4 throughput has no test, by design).
- That Mongo-optimised "beat" Mongo-baseline on select_test5/6 at Stages II–III with a test:
  they are untestable; say the baseline did not finish within 600 s.
- The base paper's results as ours, or our E1 Mongo-baseline numbers as the reproduction: your
  reproduction (`results/raw/baseline/`, article method: 15 runs, 2 excluded) and E1 (cold
  restart, 5 warm-up, 30 measured runs, 3 sessions) are different protocols; keep them in
  separate tables.
