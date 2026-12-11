# base/ — reproduction of the base article

Reproduces the article's read benchmark on PG-default and Mongo-baseline with the article's
method (15 runs per query, runs 1–2 excluded).

| Path | Content |
|---|---|
| `data/zenodo_latest/generate_data_v6.py` | The authors' data generator, unchanged (CC BY 4.0) |
| `data/generate_data_v6_seeded.py` | Seeded copy with the seven changes listed in `NOTICE.md` |
| `common/connect.py` | Connection helpers (`pg_dsn`, `mongo_uri`), shared with `new/` |
| `queries.py` | The six article queries with the adaptations in `docs/data.md` section 7 |
| `benchmark.py` | Benchmark runner |
| `analyze_baseline.py` | Statistics and the published-vs-reproduced comparison |
| `explain_check.py` | Index-use check for the article's Section 6.5 |
| `tools/` | Data checks used for `docs/data.md` (row counts, category mismatch, replacement values, generator change 7) |

## Run

From the repository root with the virtual environment active and the data restored (top-level
README, section 3):

```powershell
.\docker\switch.ps1 pg-default
python base/benchmark.py --db pg --stage s1
.\docker\switch.ps1 mongo
python base/benchmark.py --db mongo --stage s1
python base/analyze_baseline.py
```

Repeat the benchmark for `s2` and `s3`. Output: `results/raw/baseline/` and
`results/processed/baseline_*.csv` (the article-method baseline of 29 Nov); run conditions in
`docs/baseline_run_conditions.md`. The two 1 Dec variants and the bar charts are rebuilt with:

```powershell
python base/analyze_baseline.py --pg-prefix 20261201-1403 --out pg_after_analyze
python base/analyze_baseline.py --pg-prefix 20261201-1403 --mongo-prefix 20261201-135 --out lookup_variant
python base/plot_baseline.py
```
