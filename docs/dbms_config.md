# DBMS configuration actually used (tracker B04)

Written by `dbms_config.py`. Prepared with an AI assistant (Claude); include in the group's AI assistance disclosure.

| Setting | Article (Section 5.1) | This reproduction |
|---|---|---|
| PostgreSQL version | 17.5 | PostgreSQL 17.5 (Debian 17.5-1.pgdg130+1) |
| shared_buffers | 128 MB | 128MB |
| effective_cache_size | 4 GB | 4GB |
| work_mem | 4 MB | 4MB |
| MongoDB version | 7.0.14 | 7.0.14 |
| MongoDB storage engine | WiredTiger | wiredTiger |
| WiredTiger cache | default, about 3 GB (50% of RAM minus 1 GB) | 2.50 GB (default for the container's memory limit) |

PostgreSQL values were read from `20261129-224438_pg_s3.meta.json`. Both servers run with default settings, as in the article.
The containers are limited to 4 CPUs and 6 GB each by `docker/compose.yaml`, so the MongoDB default cache is smaller than the article's.
