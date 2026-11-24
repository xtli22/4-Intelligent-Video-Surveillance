#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""统一告警数据结构。

把阶段 2 的 Event 转换为可保存、可查询、可展示的 Alert。
Event 与 Alert 职责分离：
- Event：规则引擎检测到的事件（events.event_types.Event）；
- Alert：需要记录、展示与处理的告警。

坐标约定：bbox / region 均为原始视频帧像素坐标（与 Event 一致）。
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class AlertStatus(str, Enum):
    """告警处理状态。"""

    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


# 合法的告警级别
VALID_SEVERITIES = ("low", "medium", "high", "critical")


@dataclass
class Alert:
    """统一告警记录。

    Attributes:
        alert_id: 唯一告警 ID。
        event_type: 事件类型（violation_object/line_crossing/intrusion/loitering/gathering）。
        timestamp: 事件发生时间（epoch 秒，来自 Event.timestamp）。
        track_ids: 关联 Track ID 列表（聚集事件可多个）。
        confidence: 事件置信度或规则依据。
        description: 告警描述。
        severity: 告警级别（low/medium/high/critical）。
        status: 处理状态（open/acknowledged/resolved）。
        bbox: 目标框 (x1, y1, x2, y2)，可选。
        region: 事件区域（多边形顶点），可选。
        screenshot_path: 截图路径，可选（截图失败时为 None）。
        details: 其它结构化信息。
    """

    alert_id: str
    event_type: str
    timestamp: float
    track_ids: List[int]
    confidence: float
    description: str
    severity: str
    status: str = AlertStatus.OPEN.value
    bbox: Optional[Tuple[float, float, float, float]] = None
    region: Optional[List[Tuple[float, float]]] = None
    screenshot_path: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.timestamp = float(self.timestamp)
        self.track_ids = [int(t) for t in (self.track_ids or [])]
        self.confidence = float(self.confidence)
        self.description = str(self.description)
        self.severity = str(self.severity) if self.severity in VALID_SEVERITIES else "medium"
        if self.status not in {s.value for s in AlertStatus}:
            self.status = AlertStatus.OPEN.value

    @staticmethod
    def generate_id() -> str:
        """生成全局唯一告警 ID。"""
        return f"alert_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"

    @classmethod
    def from_event(
        cls,
        event: Any,
        severity: str,
        alert_id: Optional[str] = None,
    ) -> "Alert":
        """从 Event 构造 Alert，保留原始事件信息。

        Args:
            event: events.event_types.Event 实例（或其兼容对象）。
            severity: 告警级别。
            alert_id: 指定告警 ID；None 时自动生成。
        """
        return cls(
            alert_id=alert_id or cls.generate_id(),
            event_type=event.event_type,
            timestamp=event.timestamp,
            track_ids=list(event.track_ids or []),
            confidence=float(event.confidence),
            description=event.description,
            severity=severity,
            status=AlertStatus.OPEN.value,
            bbox=tuple(event.bbox) if getattr(event, "bbox", None) else None,
            region=[tuple(p) for p in event.region] if getattr(event, "region", None) else None,
            screenshot_path=None,
            details=dict(getattr(event, "details", None) or {}),
        )

    def to_dict(self) -> Dict[str, Any]:
        """转为可 JSON 序列化的字典。"""
        data: Dict[str, Any] = {
            "alert_id": self.alert_id,
            "event_type": self.event_type,
            "timestamp": self.timestamp,
            "datetime": datetime.fromtimestamp(self.timestamp).strftime("%Y-%m-%d %H:%M:%S"),
            "track_ids": list(self.track_ids),
            "confidence": self.confidence,
            "description": self.description,
            "severity": self.severity,
            "status": self.status,
            "bbox": list(self.bbox) if self.bbox is not None else None,
            "region": [list(p) for p in self.region] if self.region is not None else None,
            "screenshot_path": self.screenshot_path,
            "details": dict(self.details),
        }
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Alert":
        """从字典还原 Alert（用于读取持久化记录）。"""
        bbox = data.get("bbox")
        region = data.get("region")
        return cls(
            alert_id=data["alert_id"],
            event_type=data["event_type"],
            timestamp=data.get("timestamp", 0.0),
            track_ids=data.get("track_ids", []),
            confidence=data.get("confidence", 0.0),
            description=data.get("description", ""),
            severity=data.get("severity", "medium"),
            status=data.get("status", AlertStatus.OPEN.value),
            bbox=tuple(bbox) if bbox else None,
            region=[tuple(p) for p in region] if region else None,
            screenshot_path=data.get("screenshot_path"),
            details=data.get("details", {}),
        )
