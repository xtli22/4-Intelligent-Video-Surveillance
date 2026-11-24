#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""阶段 4：性能监控模块测试。

只验证指标计算正确性与统计逻辑，不使用不稳定的固定 FPS 阈值断言。
"""

from __future__ import annotations

import pytest


# =====================================================================
# metrics
# =====================================================================

def test_compute_fps():
    from monitoring.metrics import compute_fps
    assert compute_fps(100, 2.0) == pytest.approx(50.0)
    assert compute_fps(0, 2.0) == 0.0
    assert compute_fps(100, 0.0) == 0.0  # 除零保护
    assert compute_fps(100, -1.0) == 0.0


def test_percentile():
    from monitoring.metrics import percentile
    values = sorted([1.0, 2.0, 3.0, 4.0, 5.0])
    assert percentile(values, 0.0) == pytest.approx(1.0)
    assert percentile(values, 50.0) == pytest.approx(3.0)
    assert percentile(values, 100.0) == pytest.approx(5.0)
    assert percentile([], 50.0) == 0.0
    assert percentile([7.0], 95.0) == pytest.approx(7.0)


def test_latency_stats():
    from monitoring.metrics import LatencyStats
    s = LatencyStats("test")
    assert s.count == 0 and s.mean() == 0.0 and s.p50() == 0.0 and s.p95() == 0.0
    for v in range(1, 101):
        s.add(float(v))
    assert s.count == 100
    assert s.mean() == pytest.approx(50.5)
    assert s.p50() == pytest.approx(50.5)
    assert s.maximum() == pytest.approx(100.0)
    assert 95.0 <= s.p95() <= 96.0  # 第 95 百分位在 95~96 之间
    d = s.to_dict()
    assert set(["count", "mean_ms", "p50_ms", "p95_ms", "max_ms"]).issubset(d.keys())


# =====================================================================
# PerformanceMonitor
# =====================================================================

def test_performance_monitor_frame_counters():
    from monitoring.performance_monitor import PerformanceMonitor
    mon = PerformanceMonitor()
    mon.incr_captured(10)
    mon.incr_processed(8)
    mon.incr_dropped(2)
    assert mon.frames_captured == 10
    assert mon.frames_processed == 8
    assert mon.frames_dropped == 2
    assert mon.drop_ratio() == pytest.approx(0.2)


def test_performance_monitor_stage_fps():
    from monitoring.performance_monitor import PerformanceMonitor
    mon = PerformanceMonitor()
    # 10 次，每次 10ms => 100 FPS
    for _ in range(10):
        mon.add_sample("detection", 10.0)
    assert mon.stage_fps("detection") == pytest.approx(100.0)
    assert mon.to_dict()["detection_fps"] == pytest.approx(100.0, abs=0.1)


def test_performance_monitor_to_dict_structure():
    from monitoring.performance_monitor import PerformanceMonitor
    mon = PerformanceMonitor()
    d = mon.to_dict()
    for key in ["frames_captured", "frames_processed", "frames_dropped", "drop_ratio",
                "capture_fps", "detection_fps", "tracking_fps", "event_fps",
                "end_to_end_fps", "latency"]:
        assert key in d


# =====================================================================
# ResourceMonitor
# =====================================================================

def test_resource_monitor_sample():
    from monitoring.resource_monitor import ResourceMonitor
    rm = ResourceMonitor()
    s = rm.sample()
    assert "cpu_percent" in s
    assert "ram_used_mb" in s
    assert "process_rss_mb" in s
    assert "gpu" in s
    # 进程内存应为正值
    assert s["process_rss_mb"] > 0


def test_resource_monitor_summary():
    from monitoring.resource_monitor import ResourceMonitor
    rm = ResourceMonitor()
    rm.sample()
    rm.sample()
    summary = rm.summary()
    assert summary["samples"] == 2
    assert "cpu_percent_avg" in summary
    assert "process_rss_mb_max" in summary
    # GPU 可能可用也可能不可用，但 summary 必须能正常生成
    assert "gpu_available" in summary


def test_resource_monitor_cpu_only_environment():
    """GPU 不可用时 ResourceMonitor 不应抛异常（通过模拟空 gpu 采样验证）。"""
    from monitoring.resource_monitor import ResourceMonitor
    rm = ResourceMonitor()
    # 直接调用内部 GPU 采样：无论有无 GPU，都不应抛异常
    gpu = rm._gpu_sample()
    assert isinstance(gpu, dict)
