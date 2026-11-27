# Lab notebook (Tech New, Che Hui)

One dated entry per working day: what was done, what changed and why, what failed, open
questions. Never delete entries; add corrections as new entries.

## 2026-11-27

- Laptop set-up started. Checked hardware and installed tools.
- Created `%UserProfile%\.wslconfig` (memory 10 GB, 8 processors, 4 GB swap). The first
  attempt failed because the commands were typed in Command Prompt instead of PowerShell;
  redone in PowerShell.
- Docker Desktop: VMM = WSL 2 confirmed. `docker info` shows 8 CPUs, 10.4 GB.
- Pulled `postgres:17.5`, `mongo:7.0.14`, `alpine:3.20`; digests in `docs/environment.md`.

## 2026-11-28

- Chose Zenodo **version 1** (record 18084839) as the data source because the article cites
  it. Read `generate_data_v4.py`: no random seed, order dates end at the current date,
  counts fixed at Stage III with 200,000 reviews (Table 2 says 300,000), hard-coded
  credentials, slow customer lookup. Sent Shireen a data-generation guide with five fixes.
- Notes for the Mongo-optimised design (N05): both databases already store the order total
  (`customerOrder.totalAmount` and `orders.totalAmount`); MongoDB orders identify the
  customer by name and email, not by ID, and embed the shipping address city and country.
- Created the Python environment and installed `requirements.txt`.
- Set up this repository: layout, Docker compose file, README, NOTICE, environment record.
- Created `docker/.env` locally (generated passwords, git-ignored). First start of
  `pg-default` created volume `seg2102_pgdata`; `mongo` created `seg2102_mongodata`.
- `pg-default`, `pg-tuned` and `mongo` all start healthy through `switch.ps1`; only one runs
  at a time. Smoke test connects to both. Settings verified with `pg_settings` (every
  compose value shows source "command line") and WiredTiger cache = 2560 MB.
