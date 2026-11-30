# Machine and software (tracker B03)

Generated 2026-11-30 12:19 by machine_info.ps1. Prepared with an AI assistant (Claude); include in the group's AI assistance disclosure.

## This machine

| Item | Value |
|---|---|
| CPU | 12th Gen Intel(R) Core(TM) i5-12500H (12 cores, 16 threads) |
| RAM | 23.7 GB |
| Storage | NVMe WD PC SN740 SDDPTQD-512G-1102, SSD, 477 GB ; C: free 175 GB |
| Operating system | Microsoft Windows 11 Home Single Language 10.0.26200 |
| Power plan | Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced) |
| WSL2 limits (.wslconfig) | [wsl2]; memory=14GB; processors=16; swap=4GB |
| WSL version | WSL version: 3.0.5.0; ; Kernel version: 6.18.58.1-1; ; WSLg version: 1.0.79; ; MSRDC version: 1.2.7391; ; Direct3D version: 1.611.1-81528511; ; DXCore version: 10.0.26100.1-240331-1435.ge-release; ; Windows version: 10.0.26200.9974; ;  |
| Docker | Docker version 29.9.3, build 5457199 ; engine: 29.9.3 | 16 CPUs | 14656860160 bytes |
| Container limits (compose) | cpus: "4.0"; mem_limit: 6g |
| Images | mongo:7.0 (41e8195b2791); postgres:16 (dd2bf3ce2dc8); mongo:7 (884c055bff8b); mongo:7.0.48 (884c055bff8b); postgres:17.5 (aadf2c0696f5); mongo:7.0.14 (0032d2ca20db) |
| Python | Python 3.12.10 |
| Packages | psycopg2 2.9.13 | pymongo 4.20.2 | faker 40.63.0 |

## Differences from the article's machine

| Item | Article (Section 5.1) | This reproduction |
|---|---|---|
| CPU | AMD Ryzen 5 2500U, 4 cores, 8 threads, 2.0 GHz base | 12th Gen Intel(R) Core(TM) i5-12500H |
| RAM | 8 GB DDR4 | 23.7 GB (WSL2 limited, see above) |
| Storage | SSD, SATA III | see Storage above |
| Operating system | Windows 10 Home 64-bit, databases installed natively | Microsoft Windows 11 Home Single Language, databases in Linux containers in Docker |
| PostgreSQL | 17.5, default configuration | 17.5 in the pg-default container (settings in each .meta.json) |
| MongoDB | 7.0.14, WiredTiger, default cache | 7.0.14 in the mongo container |
| Python | 3.12.3 | Python 3.12.10 |

Effect on results: absolute times are not comparable with the article's; the comparison is of trends and ratios.
