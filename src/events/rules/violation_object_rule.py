#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""违规物品检测规则。

基于 YOLOv8n（COCO-80）实际可识别的类别判断是否出现违规物品。
明确区分：
- COCO-80 支持的类别（模型可直接输出）；
- 需要自定义训练模型才能识别的类别（如 gun/fire/smoke），本规则不识别、
  也不伪装，配置中单独列出并拒绝当作可检测类别。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from events.event_types import Event
from events.rules.base_rule import BaseRule

logger = logging.getLogger("EventEngine.ViolationObject")

# COCO-80 完整类别名（YOLOv8n 实际输出空间）
COCO80_CLASSES = frozenset([
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck",
    "boat", "traffic light", "fire hydrant", "stop sign", "parking meter", "bench",
    "bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra",
    "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove",
    "skateboard", "surfboard", "tennis racket", "bottle", "wine glass", "cup",
    "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich", "orange",
    "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse",
    "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
])


class ViolationObjectRule(BaseRule):
    """违规物品检测。"""

    rule_type = "violation_object"

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        self.classes = set(config.get("classes", []))
        self.supported_classes = set(config.get("supported_classes", [])) or set(
            self.classes
        )
        self.unsupported_classes = set(config.get("unsupported_classes", []))

        # 配置合法性校验：要检测的类别必须在 COCO-80 内，否则视为“需自定义模型”。
        unknown = [c for c in self.classes if c not in COCO80_CLASSES]
        if unknown:
            raise ValueError(
                f"违规物品类别 {unknown} 不在 COCO-80 内，YOLOv8n 无法识别，"
                f"需自定义训练模型。已配置不支持类别: {sorted(self.unsupported_classes)}"
            )

    @staticmethod
    def is_supported_class(class_name: str) -> bool:
        """判断某类别是否为 COCO-80 支持的类别。"""
        return class_name in COCO80_CLASSES

    def process(
        self,
        detections: List[Any],
        history: Optional[Any],
        timestamp: float,
        frame_size: Optional[Tuple[int, int]] = None,
    ) -> List[Event]:
        events: List[Event] = []
        for det in detections:
            cls = det.class_name
            if cls not in self.classes:
                continue
            if det.confidence < self.min_confidence:
                continue
            # 冷却去重：按 (类别, Track ID) 维度
            key = (cls, det.track_id if det.track_id is not None else -1)
            if not self._cooled_down(key, timestamp, self.cooldown):
                continue
            events.append(Event(
                event_type=self.rule_type,
                timestamp=timestamp,
                track_ids=[det.track_id] if det.track_id is not None else [],
                confidence=det.confidence,
                description=f"检测到违规物品 {cls}（置信度 {det.confidence:.2f}）",
                bbox=det.bbox,
                details={"class_name": cls, "detection_confidence": det.confidence},
            ))
            self._mark_emit(key, timestamp)
        return events
