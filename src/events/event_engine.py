#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""五类事件规则引擎。

职责：
- 加载并校验 event_rules.yaml；
- 实例化启用的规则；
- 提供统一入口 process_frame()：输入 Detection 列表 + TrackHistoryManager +
  时间戳 + 原始帧尺寸，输出统一 Event 列表；
- 记录事件计数，供主程序报告 / 调试使用。

坐标系统：所有坐标（Detections 的 bbox/center、轨迹历史、配置中的 line/polygon）
均为原始视频帧分辨率下的像素坐标，原点在画面左上角。
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import yaml

from events.event_types import Event
from events.rules import (
    GatheringRule,
    IntrusionRule,
    LineCrossingRule,
    LoiteringRule,
    ViolationObjectRule,
)
from events.rules.base_rule import BaseRule

logger = logging.getLogger("EventEngine")

RULE_CLASSES = {
    "violation_object": ViolationObjectRule,
    "line_crossing": LineCrossingRule,
    "intrusion": IntrusionRule,
    "loitering": LoiteringRule,
    "gathering": GatheringRule,
}


def load_event_config(config_path: Union[str, Path]) -> Dict[str, Any]:
    """加载 YAML 配置并做基本校验。"""
    path = Path(config_path)
    with path.open("r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    if not isinstance(config, dict):
        raise ValueError(f"事件配置格式错误: {path}")
    validate_config(config)
    return config


def validate_config(config: Dict[str, Any]) -> None:
    """校验事件配置参数合法性（不改变任何规则行为，仅做参数范围检查）。"""
    missing = [k for k in RULE_CLASSES if k not in config]
    if missing:
        raise ValueError(f"事件配置缺少段: {missing}")

    def _num(value: Any, key: str, minimum: Optional[float] = None) -> None:
        if value is None:
            raise ValueError(f"{key} 未配置")
        if not isinstance(value, (int, float)):
            raise ValueError(f"{key} 必须为数值，实际: {value!r}")
        if minimum is not None and value < minimum:
            raise ValueError(f"{key} 必须 >= {minimum}，实际: {value}")

    # violation_object
    vo = config["violation_object"]
    classes = vo.get("classes", [])
    if not isinstance(classes, list) or not classes:
        raise ValueError("violation_object.classes 必须为非空列表")
    _num(vo.get("min_confidence", 0.5), "violation_object.min_confidence", 0.0)
    _num(vo.get("cooldown_seconds", 5), "violation_object.cooldown_seconds", 0.0)

    # line_crossing
    lc = config["line_crossing"]
    line = lc.get("line")
    if not isinstance(line, list) or len(line) != 2:
        raise ValueError("line_crossing.line 必须是两个端点")
    if lc.get("direction", "both") not in ("both", "forward", "backward"):
        raise ValueError("line_crossing.direction 非法")
    _num(lc.get("min_confidence", 0.5), "line_crossing.min_confidence", 0.0)
    _num(lc.get("cooldown_seconds", 5), "line_crossing.cooldown_seconds", 0.0)

    # intrusion / loitering 多边形
    for key, label in (("intrusion", "intrusion"), ("loitering", "loitering")):
        poly = config[key].get("polygon")
        if not isinstance(poly, list) or len(poly) < 3:
            raise ValueError(f"{label}.polygon 至少需要 3 个顶点")

    _num(config["intrusion"].get("cooldown_seconds", 5), "intrusion.cooldown_seconds", 0.0)
    _num(config["loitering"].get("min_duration_seconds", 10), "loitering.min_duration_seconds", 0.0)
    _num(config["loitering"].get("max_move_distance_px", 150), "loitering.max_move_distance_px", 0.0)

    # gathering
    g = config["gathering"]
    _num(g.get("min_count", 5), "gathering.min_count", 1)
    _num(g.get("max_distance_px", 80), "gathering.max_distance_px", 0.0)
    _num(g.get("min_duration_seconds", 3), "gathering.min_duration_seconds", 0.0)
    _num(g.get("cooldown_seconds", 10), "gathering.cooldown_seconds", 0.0)


class EventEngine:
    """五类事件规则引擎。"""

    def __init__(
        self,
        config_path: Optional[Union[str, Path]] = None,
        config: Optional[Dict[str, Any]] = None,
    ) -> None:
        if config is None:
            if config_path is None:
                raise ValueError("EventEngine 需要 config_path 或 config")
            config = load_event_config(config_path)
        self.config = config
        self.rules: List[BaseRule] = []
        for key, cls in RULE_CLASSES.items():
            rule_cfg = config.get(key, {})
            if rule_cfg.get("enabled", True):
                self.rules.append(cls(rule_cfg))

        self.event_counts: Dict[str, int] = {k: 0 for k in RULE_CLASSES}
        self._recent_events: List[Event] = []
        self._max_recent = 100

    @property
    def enabled_rule_types(self) -> List[str]:
        return [r.rule_type for r in self.rules]

    def process_frame(
        self,
        detections: List[Any],
        history: Optional[Any] = None,
        timestamp: Optional[float] = None,
        frame_size: Optional[Tuple[int, int]] = None,
    ) -> List[Event]:
        """处理一帧，返回触发的统一事件列表。

        Args:
            detections: 当前帧 Detection 列表（原始视频帧坐标）。
            history: TrackHistoryManager（原始视频帧坐标）。
            timestamp: 当前帧时间戳（秒），None 时使用 wall-clock。
            frame_size: 原始帧 (width, height)，仅作记录用。
        """
        ts = time.time() if timestamp is None else float(timestamp)
        events: List[Event] = []
        for rule in self.rules:
            try:
                triggered = rule.process(detections, history, ts, frame_size)
            except Exception as exc:  # 单条规则异常不应影响其它规则
                logger.error(f"规则 {rule.rule_type} 处理出错: {exc}", exc_info=True)
                continue
            if triggered:
                for event in triggered:
                    self.event_counts[event.event_type] = (
                        self.event_counts.get(event.event_type, 0) + 1
                    )
                events.extend(triggered)

        self._recent_events.extend(events)
        if len(self._recent_events) > self._max_recent:
            self._recent_events = self._recent_events[-self._max_recent:]
        return events

    def recent_events(self, n: int = 100) -> List[Event]:
        return list(self._recent_events[-n:])

    def get_stats(self) -> Dict[str, Any]:
        return {
            "event_counts": dict(self.event_counts),
            "enabled_rules": self.enabled_rule_types,
        }

    def reset(self) -> None:
        for rule in self.rules:
            rule.reset()
        self.event_counts = {k: 0 for k in RULE_CLASSES}
        self._recent_events.clear()
