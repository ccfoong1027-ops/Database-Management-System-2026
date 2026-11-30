# Figures and tables for the report (N20)

Made by `python -m new.analysis.figures` (from the repository root) from the processed results
in `results/processed/`; nothing is measured here. Each figure is saved as PNG (300 dpi) and SVG,
16 cm wide (A4 text width). The four configurations always have the same colour and marker
(PG-default blue circle, PG-tuned orange square, Mongo-baseline green triangle,
Mongo-optimised yellow diamond; bars also hatched), so the figures also work in grey-scale print.
Colours: validated categorical palette (colour-blind separation ΔE ≥ 9). Where a value spans
orders of magnitude the axis is logarithmic and says so.

| File | Caption (draft) |
|---|---|
| `fig1_latency_vs_size` | **E1/E2. Median warm latency of the six queries at Stages I–III** (x: data size, total rows 0.12 M / 1.35 M / 4.06 M, log; y: ms, log; error bars: 95% bootstrap CI of the median, 90 runs per point). Open triangles: Mongo-baseline select_test5/6 did not finish within the 600 s limit at Stages II–III (prereg D3). Source: `scaling_e2.csv`. |
| `fig2_h2_ratio_mongo_opt_vs_pg_tuned` | **H2. Median latency of Mongo-optimised relative to PG-tuned** per query and stage (log scale; 95% bootstrap CI). Left of 1: Mongo-optimised faster. The gap is "closed" where the CI reaches 1 or lies below it. Source: `stats_e1.csv`, family 2. |
| `fig3_e3_throughput` | **E3. Throughput against concurrent clients** (read-only mix, 10 s + 60 s windows, mean of 5 repetitions; log scale). Open triangles: no operation finished within the window. Source: `throughput_e3.csv`. |
| `fig4_e3_p95_latency` | **E3. p95 latency against concurrent clients** (log scale). Source: `throughput_e3.csv`. |
| `fig5_e4_read_write_mix` | **E4. Throughput (top) and write p95 latency (bottom) at 0/10/30% writes, 8 clients** (mean of 5 repetitions, bars: min–max; log scale). "none": Mongo-baseline completed no operation / no write. Source: `throughput_e4.csv`, `write_latency_e4.csv`. |
| `fig6_storage` | **E5/H4. Storage per configuration and stage**: data (filled) and indexes (outlined, on top), MB. MongoDB sizes are WiredTiger's compressed storage size. Source: `pg_index_sizes_sN.csv`, `mongo_index_sizes_sN.csv`. |
| `fig7_e6_ablation` | **E6. What each optimisation is worth**: median latency with the optimisation removed ÷ with it (log; 95% CI). Right of 1: the optimisation helps. Each variant only on the queries it serves (prereg D4). Source: `stats_e6.csv`. |
| `fig8_e3_cpu_memory` | **E5. Container CPU (top; 400 % = all 4 CPUs) and memory (bottom; limit 6 GB) against concurrent clients** in E3 (CPU: median of the 5 repetitions' means; memory: largest value seen; memory includes the database cache). Source: `resources_e3.csv`. |
| `tables.md` | **Tables A–E**: E7 integrity outcomes, E8 access-control matrix, E8 authentication cost per connection, E5 storage cost of each optimisation, E5 CPU/memory per configuration. Source: `integrity_e7.csv`, `access_e8.csv`, `connections_e8.csv`, `storage_cost_e5.csv`, `resources_summary_e5.csv`. |
