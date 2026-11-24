#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""徘徊检测规则。

按 Track ID 维护目标在警戒区域内的停留状态：
- 目标进入区域后开始计时，并累计其在区域内移动的路径长度；
- 仅在“连续停留时间 >= min_duration_seconds”且“累计位移 <= max_move_distance_px”
  时判定为徘徊（短暂经过或快速穿过不触发）；
- 目标离开区域时重置计时，重新进入重新计时。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from events.event_types import Event
from events.geometry import distance, point_in_polygon
from events.rules.base_rule import BaseRule

logger = logging.getLogger("EventEngine.Loitering")


class LoiteringRule(BaseRule):
    """徘徊检测。"""

    rule_type = "loitering"

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        polygon = config.get("polygon", [])
        if len(polygon) < 3:
            raise ValueError("loitering.polygon 至少需要 3 个顶点")
        self.polygon = [(float(p[0]), float(p[1])) for p in polygon]

        self.target_classes = self._target_classes(default=["person"])
        self.min_duration = float(config.get("min_duration_seconds", 10.0))
        self.max_move = float(config.get("max_move_distance_px", 150.0))

        # {tid: {"enter_time": float, "last_center": (x,y), "path": float}}
        self._state: Dict[int, Dict[str, Any]] = {}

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
            if self.target_classes and det.class_name not in self.target_classes:
                continue
            if det.confidence < self.min_confidence:
                continue

            present.add(tid)

            if not point_in_polygon(det.center, self.polygon):
                # 离开区域 → 重置计时
                self._state.pop(tid, None)
                continue

            state = self._state.get(tid)
            if state is None:
                self._state[tid] = {
                    "enter_time": timestamp,
                    "last_center": det.center,
                    "path": 0.0,
                }
                continue

            state["path"] += distance(state["last_center"], det.center)
            state["last_center"] = det.center

            if state["path"] > self.max_move:
                # 位移过大，视为正常经过，重置计时
                self._state[tid] = {
                    "enter_time": timestamp,
                    "last_center": det.center,
                    "path": 0.0,
                }
                continue

            duration = timestamp - state["enter_time"]
            if duration >= self.min_duration:
                if self._cooled_down(tid, timestamp, self.cooldown):
                    events.append(Event(
                        event_type=self.rule_type,
                        timestamp=timestamp,
                        track_ids=[tid],
                        confidence=det.confidence,
                        description=(
                            f"目标 ID:{tid} ({det.class_name}) 在警戒区域徘徊 "
                            f"{duration:.1f}s（位移 {state['path']:.1f}px）"
                        ),
                        bbox=det.bbox,
                        region=[list(p) for p in self.polygon],
                        details={
                            "class_name": det.class_name,
                            "duration_seconds": round(duration, 2),
                            "move_distance_px": round(state["path"], 2),
                        },
                    ))
                    self._mark_emit(tid, timestamp)

        # 清理已消失目标的计时状态
        for tid in list(self._state.keys()):
            if tid not in present:
                del self._state[tid]

        return events

    def reset(self) -> None:
        super().reset()
        self._state.clear()
