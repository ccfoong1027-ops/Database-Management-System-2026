# results/

- `raw/<experiment>/` — every timing file exactly as written by the harness, with a
  `.meta.json` next to it. Never edited or deleted, outliers included.
- `processed/` — summaries and statistics produced by scripts in `new/analysis/` and `base/`.
- `plans/<config>/<stage>/` — saved execution plans (EXPLAIN / explain).
