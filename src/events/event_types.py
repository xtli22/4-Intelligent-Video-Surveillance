#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""统一事件数据结构。

所有五类事件规则输出本结构，供主程序、报告与后续告警模块统一消费。
坐标约定：bbox / region 均使用原始视频帧像素坐标（与 event_rules.yaml 一致）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class Event:
    """一次规则触发产生的统一事件。

    Attributes:
        event_type: 事件类型，取值之一：violation_object / line_crossing /
            intrusion / loitering / gathering。
        timestamp: 触发时间戳（秒）。
        track_ids: 关联的 Track ID 列表；聚集事件可包含多个 ID，其余通常单个。
        confidence: 事件置信度或规则判断依据（0~1）。
        description: 人类可读的事件描述。
        bbox: 目标框 (x1, y1, x2, y2)，像素坐标；可选。
        region: 事件区域（多边形顶点列表）；可选。
        details: 结构化判断依据（如持续时间、人数、穿越方向等）。
    """

    event_type: str
    timestamp: float
    track_ids: List[int]
    confidence: float
    description: str
    bbox: Optional[Tuple[float, float, float, float]] = None
    region: Optional[List[Tuple[float, float]]] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type,
            "timestamp": self.timestamp,
            "track_ids": list(self.track_ids),
            "confidence": self.confidence,
            "description": self.description,
            "bbox": list(self.bbox) if self.bbox is not None else None,
            "region": [list(p) for p in self.region] if self.region is not None else None,
            "details": dict(self.details),
        }
