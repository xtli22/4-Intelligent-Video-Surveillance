#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""越线检测规则。

使用同一 Track ID 的连续轨迹点判断目标是否跨越配置的虚拟线段：
1. 取该轨迹最近两个中心点，判断各自在线段两侧的符号；
2. 符号相反（跨越）时，再做线段与线段的实际相交判断，避免仅凭
   中心点距离/无限直线误判；
3. 按 direction 过滤穿越方向，并按 Track ID 冷却去重，避免重复告警。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from events.event_types import Event
from events.geometry import point_line_side, segments_intersect
from events.rules.base_rule import BaseRule

logger = logging.getLogger("EventEngine.LineCrossing")

VALID_DIRECTIONS = ("both", "forward", "backward")


class LineCrossingRule(BaseRule):
    """越线检测。"""

    rule_type = "line_crossing"

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        line = config.get("line", [[0, 0], [1, 0]])
        if len(line) != 2 or any(len(p) != 2 for p in line):
            raise ValueError("line_crossing.line 必须是两个端点 [[x1,y1],[x2,y2]]")
        self.a = (float(line[0][0]), float(line[0][1]))
        self.b = (float(line[1][0]), float(line[1][1]))

        self.direction = str(config.get("direction", "both")).lower()
        if self.direction not in VALID_DIRECTIONS:
            raise ValueError(f"line_crossing.direction 非法: {self.direction}")

        self.target_classes = self._target_classes(default=["person"])

    def process(
        self,
        detections: List[Any],
        history: Optional[Any],
        timestamp: float,
        frame_size: Optional[Tuple[int, int]] = None,
    ) -> List[Event]:
        if history is None:
            return []

        events: List[Event] = []
        for det in detections:
            tid = det.track_id
            if tid is None:
                continue
            if self.target_classes and det.class_name not in self.target_classes:
                continue
            if det.confidence < self.min_confidence:
                continue

            hist = history.get(tid)
            if hist is None or len(hist.positions) < 2:
                continue

            prev_center = hist.positions[-2].center
            curr_center = hist.positions[-1].center

            side_prev = point_line_side(prev_center, self.a, self.b)
            side_curr = point_line_side(curr_center, self.a, self.b)

            # 点在线上或未跨越（同侧）不处理
            if side_prev == 0 or side_curr == 0:
                continue
            if (side_prev > 0) == (side_curr > 0):
                continue

            # 实际线段相交判断（避免仅靠无限直线侧向符号误判）
            if not segments_intersect(prev_center, curr_center, self.a, self.b):
                continue

            forward = side_prev < 0 and side_curr > 0
            backward = side_prev > 0 and side_curr < 0
            if self.direction == "forward" and not forward:
                continue
            if self.direction == "backward" and not backward:
                continue

            if not self._cooled_down(tid, timestamp, self.cooldown):
                continue

            direction_desc = "正向" if forward else "反向"
            events.append(Event(
                event_type=self.rule_type,
                timestamp=timestamp,
                track_ids=[tid],
                confidence=det.confidence,
                description=(
                    f"目标 ID:{tid} ({det.class_name}) 以{direction_desc}穿越警戒线"
                ),
                bbox=det.bbox,
                region=[list(self.a), list(self.b)],
                details={
                    "class_name": det.class_name,
                    "direction": "forward" if forward else "backward",
                    "line": [list(self.a), list(self.b)],
                },
            ))
            self._mark_emit(tid, timestamp)

        return events
