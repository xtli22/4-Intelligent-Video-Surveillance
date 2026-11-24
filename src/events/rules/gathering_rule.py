#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""人员聚集检测规则。

根据人员检测框中心点计算距离，把彼此距离 <= max_distance_px 的人员聚为一簇；
当某簇人数 >= min_count 且持续 >= min_duration_seconds 时判定为聚集。
- 同一群体（以成员 Track ID 元组为键）在冷却期内不重复触发；
- 群体离散（人数不足或成员变化）后重置计时。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from events.event_types import Event
from events.geometry import bbox_of_points, cluster_by_distance, point_in_polygon
from events.rules.base_rule import BaseRule

logger = logging.getLogger("EventEngine.Gathering")


class GatheringRule(BaseRule):
    """人员聚集检测。"""

    rule_type = "gathering"

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        polygon = config.get("polygon", [])
        self.polygon = (
            [(float(p[0]), float(p[1])) for p in polygon] if len(polygon) >= 3 else None
        )

        self.target_classes = self._target_classes(default=["person"])
        self.min_count = int(config.get("min_count", 5))
        self.max_distance = float(config.get("max_distance_px", 80.0))
        self.min_duration = float(config.get("min_duration_seconds", 3.0))

        # {成员 Track ID 元组: 首次满足 min_count 的时间戳}
        self._group_start: Dict[Tuple[int, ...], float] = {}

    def process(
        self,
        detections: List[Any],
        history: Optional[Any],
        timestamp: float,
        frame_size: Optional[Tuple[int, int]] = None,
    ) -> List[Event]:
        events: List[Event] = []

        persons = [
            det for det in detections
            if det.track_id is not None
            and det.class_name in self.target_classes
            and det.confidence >= self.min_confidence
            and (self.polygon is None or point_in_polygon(det.center, self.polygon))
        ]

        clusters = cluster_by_distance(persons, self.max_distance)
        current_groups: set = set()

        for cluster in clusters:
            if len(cluster) < self.min_count:
                continue
            key = tuple(sorted(det.track_id for det in cluster))
            current_groups.add(key)

            start = self._group_start.get(key)
            if start is None:
                self._group_start[key] = timestamp
                continue

            duration = timestamp - start
            if duration >= self.min_duration:
                if self._cooled_down(key, timestamp, self.cooldown):
                    centers = [det.center for det in cluster]
                    conf = sum(det.confidence for det in cluster) / len(cluster)
                    events.append(Event(
                        event_type=self.rule_type,
                        timestamp=timestamp,
                        track_ids=list(key),
                        confidence=conf,
                        description=(
                            f"检测到人员聚集：{len(key)} 人，持续 {duration:.1f}s"
                        ),
                        bbox=bbox_of_points(centers),
                        region=(
                            [list(p) for p in self.polygon] if self.polygon else None
                        ),
                        details={
                            "count": len(key),
                            "duration_seconds": round(duration, 2),
                            "max_distance_px": self.max_distance,
                        },
                    ))
                    self._mark_emit(key, timestamp)

        # 离散（成员变化或人数不足）→ 重置该群体计时
        for key in list(self._group_start.keys()):
            if key not in current_groups:
                del self._group_start[key]

        return events

    def reset(self) -> None:
        super().reset()
        self._group_start.clear()
