#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""区域入侵检测规则。

根据目标中心点是否进入警戒多边形区域判断入侵。
- 支持 `target_classes`（哪些类别才纳入判断）与 `allow_classes`（允许进入、不触发）；
- 仅在“进入”的瞬间触发（由区域外 → 区域内），持续位于区域内不重复触发；
- 离开后再进入会再次触发（受冷却限制），按 Track ID 维护进入状态。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from events.event_types import Event
from events.geometry import point_in_polygon
from events.rules.base_rule import BaseRule

logger = logging.getLogger("EventEngine.Intrusion")


class IntrusionRule(BaseRule):
    """区域入侵检测。"""

    rule_type = "intrusion"

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        polygon = config.get("polygon", [])
        if len(polygon) < 3:
            raise ValueError("intrusion.polygon 至少需要 3 个顶点")
        self.polygon = [(float(p[0]), float(p[1])) for p in polygon]

        self.target_classes = self._target_classes(default=None)  # None/空 = 所有类别
        self.allow_classes = set(config.get("allow_classes", []))

        self._inside: Dict[int, bool] = {}

    def process(
        self,
        detections: List[Any],
        history: Optional[Any],
        timestamp: float,
        frame_size: Optional[Tuple[int, int]] = None,
    ) -> List[Event]:
        events: List[Event] = []
        present: set = set()

        for det in detections:
            tid = det.track_id
            if tid is None:
                continue
            if det.class_name in self.allow_classes:
                continue
            if self.target_classes and det.class_name not in self.target_classes:
                continue
            if det.confidence < self.min_confidence:
                continue

            present.add(tid)
            inside = point_in_polygon(det.center, self.polygon)
            was_inside = self._inside.get(tid, False)

            if inside and not was_inside:
                if self._cooled_down(tid, timestamp, self.cooldown):
                    events.append(Event(
                        event_type=self.rule_type,
                        timestamp=timestamp,
                        track_ids=[tid],
                        confidence=det.confidence,
                        description=(
                            f"目标 ID:{tid} ({det.class_name}) 进入警戒区域"
                        ),
                        bbox=det.bbox,
                        region=[list(p) for p in self.polygon],
                        details={"class_name": det.class_name},
                    ))
                    self._mark_emit(tid, timestamp)

            self._inside[tid] = inside

        # 清理已消失目标的进入状态
        for tid in list(self._inside.keys()):
            if tid not in present:
                del self._inside[tid]

        return events

    def reset(self) -> None:
        super().reset()
        self._inside.clear()
