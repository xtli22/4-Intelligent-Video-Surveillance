#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""统一的目标检测 / 跟踪结果数据结构。

阶段 0 建立。后续所有模块（YOLO 检测流水线、ByteTrack 跟踪、五类事件规则、
告警管理、可视化）统一使用本结构交换目标信息，避免各模块字段定义不一致。
"""

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple


@dataclass
class Detection:
    """单个目标在单帧中的检测结果。

    坐标格式约定（重要，所有模块必须遵守）：
    - bbox 为 (x1, y1, x2, y2)，float 类型，xyxy 格式；
    - (x1, y1) 为目标框左上角像素坐标，(x2, y2) 为右下角像素坐标；
    - 原点在图像左上角，x 轴向右增大，y 轴向下增大；
    - 坐标系必须与送入 YOLO 推理的那一帧一致；若推理前做过缩放
      （如 --process_scale），调用方必须把 bbox 还原到原图分辨率后再构造 Detection。

    字段类型：
    - bbox: Tuple[float, float, float, float]
    - class_name: str，COCO 类别名（如 person / knife）
    - confidence: float，取值范围 [0.0, 1.0]
    - track_id: Optional[int]，None 表示尚未分配跟踪 ID（如检测后、跟踪前）
    """

    bbox: Tuple[float, float, float, float]
    class_name: str
    confidence: float
    track_id: Optional[int] = None

    def __post_init__(self) -> None:
        """归一化字段类型，避免下游模块因类型不一致出错。"""
        self.bbox = (
            float(self.bbox[0]),
            float(self.bbox[1]),
            float(self.bbox[2]),
            float(self.bbox[3]),
        )
        self.class_name = str(self.class_name)
        self.confidence = float(self.confidence)
        if self.track_id is not None:
            self.track_id = int(self.track_id)

    @property
    def center(self) -> Tuple[float, float]:
        """目标框中心点 (cx, cy)，像素坐标。"""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    @property
    def width(self) -> float:
        """目标框宽度（像素）。"""
        return self.bbox[2] - self.bbox[0]

    @property
    def height(self) -> float:
        """目标框高度（像素）。"""
        return self.bbox[3] - self.bbox[1]

    @property
    def area(self) -> float:
        """目标框面积（像素平方）。"""
        return max(0.0, self.width) * max(0.0, self.height)

    @property
    def bbox_int(self) -> Tuple[int, int, int, int]:
        """取整后的 bbox，供 OpenCV 绘图直接使用。"""
        return tuple(int(round(v)) for v in self.bbox)

    def scale(self, sx: float, sy: float) -> "Detection":
        """返回按 (sx, sy) 缩放 bbox 后的新 Detection。

        用于在“处理帧坐标”和“原始视频帧坐标”之间转换。
        不修改原对象，避免同一检测结果被多处共享时互相影响。
        """
        x1, y1, x2, y2 = self.bbox
        return Detection(
            bbox=(x1 * sx, y1 * sy, x2 * sx, y2 * sy),
            class_name=self.class_name,
            confidence=self.confidence,
            track_id=self.track_id,
        )

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典，字段顺序与告警记录保持一致。"""
        return {
            "bbox": list(self.bbox),
            "class_name": self.class_name,
            "confidence": self.confidence,
            "track_id": self.track_id,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Detection":
        """从字典还原 Detection（用于读取标注 / 告警记录）。"""
        return cls(
            bbox=tuple(data["bbox"]),
            class_name=data["class_name"],
            confidence=data.get("confidence", 0.0),
            track_id=data.get("track_id"),
        )

    @classmethod
    def from_ultralytics_box(cls, box: Any, names: Dict[int, str],
                             track_id: Optional[int] = None) -> "Detection":
        """从 Ultralytics 8.3.0 的 Results.boxes 单个元素构造 Detection。

        依据当前环境 Ultralytics 8.3.0 的真实 API：
        - box.xyxy[0] 为 [x1, y1, x2, y2] 的张量；
        - box.cls 为类别 ID 张量，需 .item() 取值；
        - box.conf 为置信度张量，需 .item() 取值；
        - names 为 Results.names，即 {类别ID: 类别名} 字典。

        Args:
            box: Results.boxes 中的单个元素。
            names: Results.names 类别名映射。
            track_id: 已分配的跟踪 ID（检测阶段为 None）。

        Returns:
            Detection 实例。
        """
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        cls_id = int(box.cls.item())
        confidence = float(box.conf.item())
        class_name = names.get(cls_id, f"class_{cls_id}")
        return cls(
            bbox=(x1, y1, x2, y2),
            class_name=class_name,
            confidence=confidence,
            track_id=track_id,
        )
