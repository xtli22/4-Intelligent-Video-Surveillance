#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""规则基类：统一接口、冷却去重与按 Track ID 维护状态。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from events.event_types import Event


class BaseRule(ABC):
    """五类事件规则的公共基类。

    约定：
    - `process()` 的入参 detections 与 history 均使用原始视频帧像素坐标；
    - 冷却去重按“键”维护，键通常是 Track ID（聚集事件是 ID 元组）；
    - 各规则自行维护按 Track ID 的跨帧状态，并在 reset() 中清空。
    """

    rule_type: str = ""

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        self.config = config or {}
        self.enabled = bool(self.config.get("enabled", True))
        self._last_emit: Dict[Any, float] = {}

    # ---- 冷却去重 ----
    def _cooled_down(self, key: Any, timestamp: float, cooldown: float) -> bool:
        """距离上次触发是否已超过 cooldown 秒。"""
        if cooldown <= 0:
            return True
        last = self._last_emit.get(key)
        return last is None or (timestamp - last) >= cooldown

    def _mark_emit(self, key: Any, timestamp: float) -> None:
        self._last_emit[key] = timestamp

    # ---- 常用配置解析 ----
    def _target_classes(self, default: Optional[List[str]] = None) -> set:
        classes = self.config.get("target_classes", default)
        if classes is None:
            return set()
        return set(classes)

    @property
    def min_confidence(self) -> float:
        return float(self.config.get("min_confidence", 0.5))

    @property
    def cooldown(self) -> float:
        return float(self.config.get("cooldown_seconds", 5.0))

    # ---- 抽象接口 ----
    @abstractmethod
    def process(
        self,
        detections: List[Any],
        history: Optional[Any],
        timestamp: float,
        frame_size: Optional[Tuple[int, int]] = None,
    ) -> List[Event]:
        """处理一帧，返回触发的事件列表。"""

    def reset(self) -> None:
        """清空规则内部跨帧状态。"""
        self._last_emit.clear()
