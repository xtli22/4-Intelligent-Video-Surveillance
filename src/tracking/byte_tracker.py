#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ByteTrack 跟踪封装。

基于 Ultralytics 8.3.0 的 `model.track(..., persist=True, tracker="bytetrack.yaml")`
实现。模块只负责“一帧输入 -> 带 Track ID 的 Detection 列表”以及轨迹历史记录，
不包含事件规则判断，便于后续规则引擎与主程序解耦。

依赖说明：
- Ultralytics 内置 ByteTrack（`ultralytics.trackers.byte_tracker.BYTETracker`）；
- 线性分配依赖 `lap`（由 `lapx` 提供）。
"""

from __future__ import annotations

import logging
import time
from typing import Dict, Iterable, List, Optional, Sequence, Tuple, Union

from ultralytics import YOLO

try:
    from core.detection import Detection
    from tracking.track_history import TrackHistoryManager, TrackPoint
except ImportError:  # 兼容从 src 目录直接运行脚本的场景
    from ..core.detection import Detection  # type: ignore
    from .track_history import TrackHistoryManager, TrackPoint  # type: ignore

logger = logging.getLogger("ByteTracker")


def resolve_tracking_device(device: Union[str, int, None]) -> Union[str, int]:
    """把 'auto' 解析为实际设备。

    返回：
    - GPU 可用时返回 0（Ultralytics 使用 cuda:0）；
    - 否则返回 'cpu'，保证 CPU 回退可用。
    """
    if device is None:
        device = "auto"
    if isinstance(device, str) and device.strip().lower() == "auto":
        try:
            import torch
            return 0 if torch.cuda.is_available() else "cpu"
        except Exception:
            return "cpu"
    return device


def _resolve_class_filter(classes: Optional[Sequence[Union[str, int]]],
                          names: Dict[int, str]) -> Optional[List[int]]:
    """把类别名称/ID 混合列表统一解析为 Ultralytics 需要的类别 ID 列表。"""
    if not classes:
        return None
    name_to_id = {name: cid for cid, name in names.items()}
    resolved: List[int] = []
    for item in classes:
        if isinstance(item, str) and not item.strip().isdigit():
            key = item.strip()
            if key not in name_to_id:
                raise ValueError(f"未知类别名: {key}，可用类别: {sorted(name_to_id)[:20]}...")
            resolved.append(int(name_to_id[key]))
        else:
            resolved.append(int(item))
    return sorted(set(resolved))


class ByteTrackerWrapper:
    """YOLOv8n + ByteTrack 的单实例封装。

    使用要求：
    - 同一个视频流只创建一个实例，逐帧调用 `update()`；
    - 不要每帧重新构造 YOLO 或 tracker；
    - 需要重新开始一条独立跟踪流时显式调用 `reset()`。
    """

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
        self.model_path = model_path
        self.tracker_config = tracker_config
        self.device = resolve_tracking_device(device)
        self.conf = float(conf)
        self.iou = float(iou)
        self.verbose = bool(verbose)

        # 只加载一次模型；后续所有帧复用该实例。
        self.model = YOLO(model_path)
        self.classes = _resolve_class_filter(classes, self.model.names)

        self.history = TrackHistoryManager(
            max_points_per_track=max_history_points,
            ttl_seconds=history_ttl_seconds,
        )

        self.frame_count = 0
        self.last_detections: List[Detection] = []
        self.last_speed: Dict = {}

        # 耗时统计（毫秒）。首帧包含模型/tracker 预热，不计入平均值。
        self.last_total_ms = 0.0
        self.last_detection_ms = 0.0
        self.last_tracking_ms = 0.0
        self._sum_total_ms = 0.0
        self._sum_detection_ms = 0.0
        self._sum_tracking_ms = 0.0
        self._timed_frames = 0
        self._timed_detection_frames = 0

    @property
    def active_track_ids(self) -> List[int]:
        """最近一帧中出现的 Track ID（去重排序）。"""
        return sorted({d.track_id for d in self.last_detections if d.track_id is not None})

    def update(
        self,
        frame,
        timestamp: Optional[float] = None,
        frame_scale: Tuple[float, float] = (1.0, 1.0),
    ) -> List[Detection]:
        """处理一帧，返回带 Track ID 的 Detection 列表。

        Args:
            frame: BGR 图像帧（通常为处理分辨率）。
            timestamp: 当前帧时间戳（秒）；None 时使用 time.time()。
            frame_scale: (sx, sy)，把处理帧坐标还原到原始视频帧坐标的比例。
                轨迹历史按原始坐标保存，便于后续事件规则使用配置坐标。

        Returns:
            Detection 列表，bbox 位于 `frame` 的坐标系。
        """
        t0 = time.perf_counter()
        results = self.model.track(
            frame,
            persist=True,
            tracker=self.tracker_config,
            device=self.device,
            conf=self.conf,
            iou=self.iou,
            classes=self.classes,
            verbose=self.verbose,
        )
        total_ms = (time.perf_counter() - t0) * 1000.0

        detections: List[Detection] = []
        detection_ms = 0.0
        speed: Dict = {}
        if results:
            result = results[0]
            detections = self._convert_result(result)
            speed = dict(getattr(result, "speed", None) or {})
            detection_ms = self._extract_detection_ms(result)

        tracking_ms = max(0.0, total_ms - detection_ms) if detection_ms > 0 else 0.0

        # 轨迹历史使用原始视频帧坐标
        hist_detections = detections
        if frame_scale != (1.0, 1.0):
            sx, sy = frame_scale
            hist_detections = [d.scale(sx, sy) for d in detections]
        ts = time.time() if timestamp is None else float(timestamp)
        self.history.update(hist_detections, timestamp=ts)
        self.history.cleanup(now=ts)

        self.frame_count += 1
        self.last_detections = detections
        self.last_speed = speed
        self.last_total_ms = total_ms
        self.last_detection_ms = detection_ms
        self.last_tracking_ms = tracking_ms
        # 第一帧包含模型与 tracker 预热，不纳入平均值，避免统计失真
        if self.frame_count > 1:
            self._sum_total_ms += total_ms
            self._timed_frames += 1
            if detection_ms > 0:
                self._sum_detection_ms += detection_ms
                self._sum_tracking_ms += tracking_ms
                self._timed_detection_frames += 1

        return detections

    def _convert_result(self, result) -> List[Detection]:
        """把 Ultralytics Results 转为统一 Detection 列表。"""
        boxes = getattr(result, "boxes", None)
        if boxes is None or len(boxes) == 0:
            return []

        names = result.names
        track_ids = getattr(boxes, "id", None)  # Tensor | None
        detections: List[Detection] = []
        for idx, box in enumerate(boxes):
            track_id = None
            if track_ids is not None:
                track_id = int(track_ids[idx].item())
            detections.append(Detection.from_ultralytics_box(box, names, track_id=track_id))
        return detections

    @staticmethod
    def _extract_detection_ms(result) -> float:
        """从 Results.speed 提取 YOLO 检测阶段耗时（毫秒）。

        CUDA 异步执行时 Ultralytics 的细分耗时可能为 0，此时返回 0，
        表示该帧无法可靠拆分检测/跟踪耗时；总耗时仍然可用。
        """
        speed = getattr(result, "speed", None)
        if not isinstance(speed, dict):
            return 0.0
        return sum(
            float(speed.get(key, 0.0) or 0.0)
            for key in ("preprocess", "inference", "postprocess")
        )

    def get_history(self, track_id: int) -> List[TrackPoint]:
        """返回指定 Track ID 的轨迹点列表（原始视频坐标）。"""
        return self.history.get_history(track_id)

    def reset(self) -> None:
        """显式重置跟踪状态。

        仅在新开独立跟踪流时调用；不要在处理同一视频流的过程中随意调用，
        否则 Track ID 会重新从 1 开始。
        """
        predictor = getattr(self.model, "predictor", None)
        trackers = getattr(predictor, "trackers", None) if predictor is not None else None
        if trackers:
            for tracker in trackers:
                reset_fn = getattr(tracker, "reset", None)
                if callable(reset_fn):
                    reset_fn()
        self.history.clear()
        self.last_detections = []
        self.frame_count = 0
        self.last_speed = {}
        self.last_total_ms = 0.0
        self.last_detection_ms = 0.0
        self.last_tracking_ms = 0.0
        self._sum_total_ms = 0.0
        self._sum_detection_ms = 0.0
        self._sum_tracking_ms = 0.0
        self._timed_frames = 0
        self._timed_detection_frames = 0

    def get_stats(self) -> Dict:
        """返回跟踪统计信息，供主程序报告 / Web 状态接口使用。

        `avg_total_ms` 为排除首帧预热后的总耗时；
        `avg_detection_ms` / `avg_tracking_ms` 仅在 Ultralytics 提供
        细分耗时的帧上统计（CUDA 异步时可能少于总帧数）。
        """
        total_frames = max(1, self._timed_frames)
        detection_frames = max(1, self._timed_detection_frames)
        return {
            "device": str(self.device),
            "tracker": self.tracker_config,
            "frame_count": self.frame_count,
            "timed_frames": self._timed_frames,
            "timed_detection_frames": self._timed_detection_frames,
            "tracked_targets": len(self.last_detections),
            "active_track_ids": self.active_track_ids,
            "history_tracks": len(self.history),
            "last_detection_ms": round(self.last_detection_ms, 2),
            "last_tracking_ms": round(self.last_tracking_ms, 2),
            "last_total_ms": round(self.last_total_ms, 2),
            "avg_detection_ms": round(self._sum_detection_ms / detection_frames, 2),
            "avg_tracking_ms": round(self._sum_tracking_ms / detection_frames, 2),
            "avg_total_ms": round(self._sum_total_ms / total_frames, 2),
        }
