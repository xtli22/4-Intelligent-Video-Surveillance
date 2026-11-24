#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""告警去重与冷却。

按「事件类型 + Track ID 组合 + 空间位置网格」综合判断是否为重复告警。
冷却采用滑动窗口：同一键在冷却期内持续发生时抑制重复告警并刷新最后时间；
事件停止超过冷却时间后允许重新触发。
"""

from __future__ import annotations

import threading
from typing import Any, Dict, Optional, Tuple


class AlertDeduplicator:
    """告警去重器。"""

    def __init__(self, cooldowns: Optional[Dict[str, float]] = None,
                 default_cooldown: float = 10.0,
                 spatial_grid_px: float = 50.0) -> None:
        self.cooldowns = dict(cooldowns or {})
        self.default_cooldown = float(default_cooldown)
        self.spatial_grid_px = float(spatial_grid_px)
        self._last_seen: Dict[Tuple, float] = {}
        self._lock = threading.Lock()

    def _cooldown(self, event_type: str) -> float:
        return float(self.cooldowns.get(event_type, self.default_cooldown))

    def _spatial_key(self, event: Any) -> Optional[Tuple[int, int]]:
        """计算目标中心所在的空间网格，用于区分不同位置的同类事件。"""
        grid = self.spatial_grid_px
        if grid <= 0:
            return None
        bbox = getattr(event, "bbox", None)
        if bbox:
            cx = (bbox[0] + bbox[2]) / 2.0
            cy = (bbox[1] + bbox[3]) / 2.0
            return (int(cx // grid), int(cy // grid))
        region = getattr(event, "region", None)
        if region:
            xs = [p[0] for p in region]
            ys = [p[1] for p in region]
            cx = sum(xs) / len(xs)
            cy = sum(ys) / len(ys)
            return (int(cx // grid), int(cy // grid))
        return None

    def key(self, event: Any) -> Tuple:
        """去重键 = (事件类型, 排序后的 Track ID 组合, 空间网格)。"""
        track_ids = tuple(sorted(int(t) for t in (getattr(event, "track_ids", None) or [])))
        return (event.event_type, track_ids, self._spatial_key(event))

    def should_create(self, event: Any, timestamp: float) -> bool:
        """判断是否应生成新告警。

        返回 True 表示新告警；False 表示在冷却期内被去重（并刷新最后时间）。
        """
        key = self.key(event)
        cooldown = self._cooldown(event.event_type)
        now = float(timestamp)
        with self._lock:
            last = self._last_seen.get(key)
            if last is not None and (now - last) < cooldown:
                # 滑动窗口：刷新最后时间，持续期间保持抑制
                self._last_seen[key] = now
                return False
            self._last_seen[key] = now
            return True

    def reset(self) -> None:
        with self._lock:
            self._last_seen.clear()
