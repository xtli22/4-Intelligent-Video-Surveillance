#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""分阶段性能监控：采集/检测/跟踪/事件/端到端 FPS、延迟与帧计数。"""

from __future__ import annotations

import threading
import time
from typing import Dict, List, Optional

from monitoring.metrics import LatencyStats, compute_fps


class PerformanceMonitor:
    """记录各阶段帧数、耗时与延迟。

    阶段划分：
    - capture：视频采集（捕获线程）；
    - detection：YOLO 检测耗时（含 preprocess/inference/postprocess）；
    - tracking：检测 + ByteTrack 关联整体耗时；
    - event：五类事件规则耗时；
    - alert：告警提交（去重 + 元数据落盘）耗时；
    - end_to_end：完整系统实际处理帧率。

    说明：各阶段 FPS 均基于“该阶段实际执行的帧数 / 该阶段实际耗时”计算，
    不使用理论值；端到端 FPS 基于系统运行期间实际处理帧数 / 运行时间。
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.latency: Dict[str, LatencyStats] = {
            "motion": LatencyStats("motion"),
            "detection": LatencyStats("detection"),
            "tracking": LatencyStats("tracking"),
            "event": LatencyStats("event"),
            "alert": LatencyStats("alert"),
            "end_to_end": LatencyStats("end_to_end"),
        }
        # 各阶段累计耗时（秒）与执行帧数
        self._stage_time: Dict[str, float] = {k: 0.0 for k in self.latency}
        self._stage_frames: Dict[str, int] = {k: 0 for k in self.latency}
        # 帧计数
        self.frames_captured = 0
        self.frames_processed = 0
        self.frames_dropped = 0
        self._started_at: Optional[float] = None

    def start(self) -> None:
        self._started_at = time.time()

    @property
    def elapsed(self) -> float:
        if self._started_at is None:
            return 0.0
        return time.time() - self._started_at

    def add_sample(self, stage: str, value_ms: float) -> None:
        with self._lock:
            if stage in self.latency:
                self.latency[stage].add(value_ms)
                self._stage_time[stage] += value_ms / 1000.0
                self._stage_frames[stage] += 1

    def incr_captured(self, n: int = 1) -> None:
        with self._lock:
            self.frames_captured += n

    def incr_processed(self, n: int = 1) -> None:
        with self._lock:
            self.frames_processed += n

    def incr_dropped(self, n: int = 1) -> None:
        with self._lock:
            self.frames_dropped += n

    def stage_fps(self, stage: str) -> float:
        with self._lock:
            t = self._stage_time.get(stage, 0.0)
            f = self._stage_frames.get(stage, 0)
            return compute_fps(f, t)

    def end_to_end_fps(self) -> float:
        with self._lock:
            return compute_fps(self.frames_processed, self.elapsed)

    def capture_fps(self) -> float:
        with self._lock:
            return compute_fps(self.frames_captured, self.elapsed)

    def drop_ratio(self) -> float:
        with self._lock:
            total = self.frames_captured
            if total == 0:
                return 0.0
            return self.frames_dropped / total

    def to_dict(self) -> Dict:
        with self._lock:
            latency = {k: v.to_dict() for k, v in self.latency.items()}
        return {
            "frames_captured": self.frames_captured,
            "frames_processed": self.frames_processed,
            "frames_dropped": self.frames_dropped,
            "drop_ratio": round(self.drop_ratio(), 4),
            "capture_fps": round(self.capture_fps(), 2),
            "motion_fps": round(self.stage_fps("motion"), 2),
            "detection_fps": round(self.stage_fps("detection"), 2),
            "tracking_fps": round(self.stage_fps("tracking"), 2),
            "event_fps": round(self.stage_fps("event"), 2),
            "alert_fps": round(self.stage_fps("alert"), 2),
            "end_to_end_fps": round(self.end_to_end_fps(), 2),
            "latency": latency,
        }
