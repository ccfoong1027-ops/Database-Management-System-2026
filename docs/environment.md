# Experiment environment (Che Hui's laptop)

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
- Resource Saver: *(to fill in: off / not present)*

## Container limits (`docker/compose.yaml`)

Each database container: 4 CPUs, 6 GB RAM, 1 GB shared memory. Only one database container
runs while timing.

## Data source

Zenodo version 1, record 18084839 (doi: 10.5281/zenodo.18084839, CC BY 4.0),
generator `generate_data_v4.py`. Details in `docs/data.md`.

## Differences from the base article

| | Article | Ours |
|---|---|---|
| CPU | AMD Ryzen 5 2500U | Intel Core 5 120U |
| RAM | 8 GB | 15.6 GB (WSL2 capped at 10 GB; 6 GB per DB container) |
| Disk | SATA SSD | NVMe SSD |
| OS / runtime | Windows 10 Home, native | Windows 11 Home, Docker on WSL2 |

Absolute times are therefore not comparable; we compare ratios between configurations.

## To fill in

- WiredTiger cache size reported by MongoDB
- PostgreSQL settings per configuration (`SHOW ALL`)
