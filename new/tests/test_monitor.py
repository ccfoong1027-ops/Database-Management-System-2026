"""Tests of the E5 monitor and resource summary (no Docker needed)."""
import pandas as pd
import pytest

from new.analysis.resources import describe, window
from new.harness import monitor


def sample(total, pre_total, system, pre_system, cpus=8, usage=500 * 2**20,
           inactive=100 * 2**20):
    return {"read": "2026-11-29T00:00:00Z",
            "cpu_stats": {"cpu_usage": {"total_usage": total}, "system_cpu_usage": system,
                          "online_cpus": cpus},
            "precpu_stats": {"cpu_usage": {"total_usage": pre_total},
                             "system_cpu_usage": pre_system},
            "memory_stats": {"usage": usage, "limit": 6 * 2**30,
                             "stats": {"inactive_file": inactive}}}


def test_cpu_pct_like_docker_cli():
    # 2 of 8 CPUs busy for the whole interval -> 200 %
    assert monitor.cpu_pct(sample(1_200, 1_000, 10_800, 10_000)) == pytest.approx(200.0)
    assert monitor.cpu_pct(sample(1_000, 1_000, 10_800, 10_000)) == 0.0


def test_first_sample_without_previous_reading_is_skipped():
    s = sample(1_200, 0, 10_800, 0)
    del s["precpu_stats"]["system_cpu_usage"]
    assert monitor.cpu_pct(s) is None
    assert monitor.row(s, 0.0) is None


def test_memory_excludes_inactive_file_cache():
    assert monitor.mem_mb(sample(1, 0, 2, 1)) == pytest.approx(400.0)
    r = monitor.row(sample(1_200, 1_000, 10_800, 10_000), 0.0)
    assert r["mem_mb"] == 400.0 and r["mem_limit_mb"] == 6144.0
    assert set(r) == set(monitor.FIELDS)


def test_summary():
    rows = [{"cpu_pct": 100.0, "mem_mb": 10.0}, {"cpu_pct": 300.0, "mem_mb": 30.0}]
    assert monitor.summary(rows) == {"cpu_pct_mean": 200.0, "cpu_pct_max": 300.0,
                                     "mem_mb_mean": 20.0, "mem_mb_max": 30.0}
    assert monitor.summary([])["cpu_pct_mean"] is None


def test_window_keeps_only_measured_samples():
    t0 = 1_800_000_000.0
    df = pd.DataFrame({"ts_epoch": [t0 + s for s in (5, 10, 40, 70, 75)],
                       "cpu_pct": [400, 100, 200, 300, 400], "mem_mb": [1, 2, 3, 4, 5]})
    from datetime import datetime, timezone
    meta = {"t_start_utc": datetime.fromtimestamp(t0, timezone.utc).isoformat(),
            "protocol": {"ramp_s": 10, "window_s": 60}}
    w = window(df, meta)
    assert w["cpu_pct"].tolist() == [100, 200, 300]          # 10 s .. 70 s
    assert len(window(df, {})) == 5                           # single-client: whole run
    d = describe(w)
    assert d["samples"] == 3 and d["cpu_pct_mean"] == 200 and d["mem_mb_max"] == 4
