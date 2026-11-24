#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""性能指标统计：延迟百分位、FPS 计算。"""

from __future__ import annotations

import statistics
import time
from typing import Dict, List, Optional


def percentile(sorted_values: List[float], p: float) -> float:
    """线性插值百分位（p 取值 0~100）。"""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (p / 100.0) * (len(sorted_values) - 1)
    lo = int(rank)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = rank - lo
    return sorted_values[lo] * (1 - frac) + sorted_values[hi] * frac


class LatencyStats:
    """一组延迟样本的统计（均值 / P50 / P95 / 最大 / 数量）。"""

    def __init__(self, name: str = "") -> None:
        self.name = name
        self._samples: List[float] = []
        self._sorted: List[float] = []

    def add(self, value_ms: float) -> None:
        self._samples.append(float(value_ms))

    @property
    def count(self) -> int:
        return len(self._samples)

    def mean(self) -> float:
        return statistics.mean(self._samples) if self._samples else 0.0

    def p50(self) -> float:
        if not self._sorted:
            self._sorted = sorted(self._samples)
        return percentile(self._sorted, 50.0)

    def p95(self) -> float:
        if not self._sorted:
            self._sorted = sorted(self._samples)
        return percentile(self._sorted, 95.0)

    def maximum(self) -> float:
        return max(self._samples) if self._samples else 0.0

    def reset(self) -> None:
        self._samples.clear()
        self._sorted = []

    def to_dict(self) -> Dict[str, float]:
        return {
            "count": self.count,
            "mean_ms": round(self.mean(), 3),
            "p50_ms": round(self.p50(), 3),
            "p95_ms": round(self.p95(), 3),
            "max_ms": round(self.maximum(), 3),
        }


def compute_fps(frames: int, elapsed_seconds: float) -> float:
    """用实际帧数与耗时计算 FPS，不使用理论值。"""
    if elapsed_seconds <= 0:
        return 0.0
    return frames / elapsed_seconds


class Timer:
    """上下文管理器计时（毫秒）。"""

    def __init__(self, stats: LatencyStats) -> None:
        self.stats = stats
        self._t0: float = 0.0

    def __enter__(self) -> "Timer":
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, *exc) -> None:
        elapsed_ms = (time.perf_counter() - self._t0) * 1000.0
        self.stats.add(elapsed_ms)
