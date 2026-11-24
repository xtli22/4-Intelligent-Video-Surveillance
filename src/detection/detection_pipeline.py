#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""检测与跟踪流水线。

把 YOLOv8n 检测 + ByteTrack 跟踪封装为主程序可直接调用的单帧接口：

    pipeline = DetectionPipeline(model_path="yolov8n.pt", device="auto")
    detections = pipeline.process_frame(frame, frame_scale=(sx, sy))

返回的 `Detection` 已包含 bbox / class_name / confidence / track_id，
并同步更新按 Track ID 组织的轨迹历史。
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional, Sequence, Tuple, Union

try:
    from core.detection import Detection
    from tracking.byte_tracker import ByteTrackerWrapper, resolve_tracking_device
    from tracking.track_history import TrackPoint
except ImportError:  # 兼容从 src 目录直接运行脚本的场景
    from ..core.detection import Detection  # type: ignore
    from ..tracking.byte_tracker import ByteTrackerWrapper, resolve_tracking_device  # type: ignore
    from ..tracking.track_history import TrackPoint  # type: ignore


def parse_classes(spec: Optional[Union[str, Sequence[Union[str, int]]]]) -> Optional[List[Union[str, int]]]:
    """解析 CLI 的类别过滤参数。

    支持 `"person,knife"`、`"0,1"` 或混合形式；空值返回 None（不过滤）。
    """
    if spec is None:
        return None
    if isinstance(spec, str):
        items = [item.strip() for item in spec.split(",") if item.strip()]
        return items or None
    return list(spec) or None


class DetectionPipeline:
    """YOLOv8n + ByteTrack 的单帧检测跟踪流水线。"""

    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        tracker_config: str = "bytetrack.yaml",
        device: Union[str, int] = "auto",
        conf: float = 0.25,
        iou: float = 0.5,
        classes: Optional[Sequence[Union[str, int]]] = None,
        max_history_points: int = 300,
        history_ttl_seconds: float = 300.0,
        verbose: bool = False,
    ) -> None:
        self.tracker = ByteTrackerWrapper(
            model_path=model_path,
            tracker_config=tracker_config,
            device=device,
            conf=conf,
            iou=iou,
            classes=classes,
            max_history_points=max_history_points,
            history_ttl_seconds=history_ttl_seconds,
            verbose=verbose,
        )
        self.last_process_ms = 0.0

    @property
    def model(self):
        """底层 YOLO 模型（只加载一次，供主程序复用/查询类别）。"""
        return self.tracker.model

    @property
    def device(self) -> Union[str, int]:
        return self.tracker.device

    @property
    def history(self):
        return self.tracker.history

    @property
    def active_track_ids(self) -> List[int]:
        return self.tracker.active_track_ids

    def process_frame(
        self,
        frame,
        timestamp: Optional[float] = None,
        frame_scale: Tuple[float, float] = (1.0, 1.0),
    ) -> List[Detection]:
        """处理一帧并返回带 Track ID 的检测结果。

        Args:
            frame: BGR 图像帧（处理分辨率）。
            timestamp: 帧时间戳（秒）。
            frame_scale: 处理帧 -> 原始视频帧的坐标缩放比例。
        """
        t0 = time.perf_counter()
        detections = self.tracker.update(frame, timestamp=timestamp, frame_scale=frame_scale)
        self.last_process_ms = (time.perf_counter() - t0) * 1000.0
        return detections

    def get_history(self, track_id: int) -> List[TrackPoint]:
        """获取指定 Track ID 的历史轨迹点（原始视频坐标）。"""
        return self.tracker.get_history(track_id)

    def reset(self) -> None:
        """重置跟踪状态（仅用于新开独立视频流）。"""
        self.tracker.reset()

    def get_stats(self) -> Dict:
        """获取检测/跟踪耗时与轨迹统计。"""
        stats = self.tracker.get_stats()
        stats["pipeline_process_ms"] = round(self.last_process_ms, 2)
        return stats

    @staticmethod
    def to_legacy_dicts(detections: Sequence[Detection]) -> List[Dict]:
        """转换为旧版检测字典格式。

        旧版 DangerRecognizer / 可视化代码使用 `bbox/class/confidence` 字段；
        这里保留这些字段，并额外提供 `track_id`，不破坏既有逻辑。
        """
        legacy: List[Dict] = []
        for det in detections:
            legacy.append({
                "bbox": [int(round(v)) for v in det.bbox],
                "class": det.class_name,
                "confidence": float(det.confidence),
                "track_id": det.track_id,
            })
        return legacy
