# Experiment environment (enhancement experiments)

Recorded 27–28 Nov 2026. Update whenever anything changes, with the date.

## Hardware

| Component | Value |
|---|---|
| CPU | Intel Core 5 120U, 10 cores / 12 threads (low-power U-series) |
| RAM | 15.6 GB |
| Disk | Micron 512 GB NVMe SSD (MTFDKBA512QFM) |
| Power | Plugged in, power mode Best performance, for every timed run |

## Software

| Item | Version |
|---|---|
| OS | Windows 11 Home Single Language 10.0.26300 (build 26300) |
| WSL | 3.0.5.0, kernel 6.18.58.1-1, default distro Ubuntu, WSL version 2 |
| Docker | Client 29.9.3 / server 29.9.3 (Docker Desktop, VMM = WSL 2, containerd image store) |
| Python | 3.12.10 (libraries: see `requirements-lock.txt`) |
| Git | 2.56.0.windows.4 |

## WSL2 limits (`%UserProfile%\.wslconfig`)

```ini
[wsl2]
memory=10GB
processors=8
swap=4GB
```

Verified with `docker info`: 8 CPUs, 10,430,861,312 bytes total memory.

## Docker images

| Tag | Digest |
|---|---|
| `postgres:17.5` | `sha256:aadf2c0696f5ef357aa7a68da995137f0cf17bad0bf6e1f17de06ae5c769b302` |
| `mongo:7.0.14` | `sha256:0032d2ca20db5fa34926f196c8a43b74e34ed239a7f2453ff1505b6f12ba8ea6` |
| `alpine:3.20` | `sha256:d9e853e87e55526f6b2917df91a2115c36dd7c696a35be12163d44e6e2a4b6bc` |

## Docker Desktop settings

- Virtual Machine Manager: WSL 2
- Expose daemon on tcp://localhost:2375: off
- Add `*.docker.internal` names to hosts file: off
- Use containerd for pulling and storing images: on
- Resource Saver: off (checked 28 Nov 2026)

## Container limits (`docker/compose.yaml`)

Each database container: 4 CPUs, 6 GB RAM, 1 GB shared memory. Only one database container
runs while timing.

## Data source

Zenodo latest version, record 18450184 (doi: 10.5281/zenodo.18450184, CC BY 4.0),
generator `generate_data_v6.py`. Details in `docs/data.md`.

## Differences from the base article

| | Article | Ours |
|---|---|---|
| CPU | AMD Ryzen 5 2500U | Intel Core 5 120U |
| RAM | 8 GB | 15.6 GB (WSL2 capped at 10 GB; 6 GB per DB container) |
| Disk | SATA SSD | NVMe SSD |
| OS / runtime | Windows 10 Home, native | Windows 11 Home, Docker on WSL2 |

Absolute times are therefore not comparable; we compare ratios between configurations.

## DBMS settings (verified 28 Nov 2026 from the running containers)

Server versions: PostgreSQL 17.5 (Debian 17.5-1.pgdg130+1) on x86_64-pc-linux-gnu, 64-bit;
MongoDB 7.0.14.

### PostgreSQL (`pg_settings`)

| Setting | PG-default | PG-tuned |
|---|---|---|
| `shared_buffers` | 128 MB (16384 × 8 kB), command line | 1536 MB (196608 × 8 kB), command line |
| `effective_cache_size` | 4 GB (524288 × 8 kB), command line | 4 GB (524288 × 8 kB), command line |
| `work_mem` | 4 MB (4096 kB), command line | 32 MB (32768 kB), command line |
| `maintenance_work_mem` | 64 MB (65536 kB), default | 512 MB (524288 kB), command line |
| `random_page_cost` | 4, default | 1.1, command line |
| `effective_io_concurrency` | 1, default | 200, command line |
| `track_io_timing` | on, command line | on, command line |

PG-default reproduces the article's stated values (shared_buffers 128 MB, effective_cache_size
4 GB, work_mem 4 MB); everything else is the PostgreSQL 17.5 default.

### MongoDB

- WiredTiger cache (`maximum bytes configured`): **2560 MB**, set automatically from the
  6 GB container limit: 50% of (6 GB − 1 GB). The article reports about 3 GB on its 8 GB machine.
- All other settings: defaults (`mongod --bind_ip_all`).

## Smoke test

`scripts/smoke.py` connected to both servers from the Python environment on 28 Nov 2026.
