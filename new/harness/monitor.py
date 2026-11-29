"""Container resource monitor for E5 (N14; ``docs/prereg.md`` section 6: container CPU % and
memory, sampled every 1 s).

A background thread reads the Docker stats stream of one container (one sample about every
second, computed by Docker over that second; reopened after a container restart) and writes one
CSV row per sample:

| Column | Meaning |
|---|---|
| ``ts_utc`` | Time of the sample (Docker's ``read`` time) |
| ``ts_epoch`` | Local wall clock when the sample arrived (``time.time()``), to cut a measured window |
| ``elapsed_s`` | Seconds since the monitor started |
| ``cpu_pct`` | CPU % as ``docker stats`` computes it: 100 = one CPU, ceiling 400 for the 4-CPU limit |
| ``mem_mb`` | Memory in use = usage − inactive file cache (as ``docker stats``), MB (1,048,576 bytes) |
| ``mem_limit_mb`` | Container memory limit (6 GB) |

The first sample of a stream has no previous CPU reading and is skipped. The harnesses start
the monitor before a run and stop it after (``runner.py --monitor``, ``load.py`` always), and
write ``<run>.resources.csv`` next to the timing CSV; ``new/analysis/resources.py`` summarises.

    with Monitor("pg-tuned", path):      # or m = Monitor(...); m.start(); ...; m.stop()
        ...
"""
import csv
import threading
import time
from datetime import datetime

MB = 1_048_576
FIELDS = ["ts_utc", "ts_epoch", "elapsed_s", "cpu_pct", "mem_mb", "mem_limit_mb"]


def cpu_pct(sample):
    """CPU % from one Docker stats sample, as the docker CLI computes it; None if not available."""
    cpu, pre = sample.get("cpu_stats", {}), sample.get("precpu_stats", {})
    try:
        d_cpu = cpu["cpu_usage"]["total_usage"] - pre["cpu_usage"]["total_usage"]
        d_sys = cpu["system_cpu_usage"] - pre["system_cpu_usage"]
    except (KeyError, TypeError):
        return None
    if d_sys <= 0 or d_cpu < 0:
        return None
    n = cpu.get("online_cpus") or len(cpu["cpu_usage"].get("percpu_usage") or []) or 1
    return d_cpu / d_sys * n * 100.0


def mem_mb(sample):
    """Memory in use (MB): usage minus inactive file cache (cgroup v2) or cache (v1)."""
    m = sample.get("memory_stats", {})
    if "usage" not in m:
        return None
    st = m.get("stats", {})
    cache = st.get("inactive_file", st.get("total_inactive_file", st.get("cache", 0)))
    return (m["usage"] - cache) / MB


def row(sample, t0):
    c, m = cpu_pct(sample), mem_mb(sample)
    if c is None or m is None:
        return None
    return {"ts_utc": sample.get("read", ""), "ts_epoch": round(time.time(), 3),
            "elapsed_s": round(time.monotonic() - t0, 3),
            "cpu_pct": round(c, 2), "mem_mb": round(m, 2),
            "mem_limit_mb": round(sample.get("memory_stats", {}).get("limit", 0) / MB, 1)}


class Monitor:
    """Samples one container in a daemon thread until ``stop()``."""

    def __init__(self, container, path):
        self.container, self.path = container, path
        self.rows, self.error = [], None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        """Reads Docker's stats stream (one sample per second). The client has a 3 s read
        timeout, so when the stream stalls (``runner.py --cold`` restarts the container) the
        read fails, the gap is counted, and a new stream is opened."""
        import docker
        t0 = time.monotonic()
        client = docker.from_env(timeout=3)
        while not self._stop.is_set():
            try:
                stream = client.containers.get(self.container).stats(stream=True, decode=True)
                for sample in stream:
                    if self._stop.is_set():
                        break
                    r = row(sample, t0)
                    if r:
                        self.rows.append(r)
            except Exception as e:      # never break a timed run because of monitoring
                self.error = repr(e)[:300]
            if not self._stop.is_set():
                self.gaps = getattr(self, "gaps", 0) + 1
                time.sleep(0.5)

    def start(self):
        self.started = datetime.now().astimezone().isoformat(timespec="seconds")
        self._thread.start()
        return self

    def stop(self):
        time.sleep(1.5)                 # Docker sends each sample about a second late
        self._stop.set()
        self._thread.join(timeout=5)    # the stream yields about once a second
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(self.rows)
        return summary(self.rows) | {"samples": len(self.rows), "monitor_error": self.error,
                                     "gaps": getattr(self, "gaps", 0)}

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()


def summary(rows):
    """Mean and max CPU %, mean and max memory (MB) of a list of sample rows."""
    if not rows:
        return {"cpu_pct_mean": None, "cpu_pct_max": None, "mem_mb_mean": None,
                "mem_mb_max": None}
    cpu = [r["cpu_pct"] for r in rows]
    mem = [r["mem_mb"] for r in rows]
    return {"cpu_pct_mean": round(sum(cpu) / len(cpu), 2), "cpu_pct_max": round(max(cpu), 2),
            "mem_mb_mean": round(sum(mem) / len(mem), 2), "mem_mb_max": round(max(mem), 2)}
