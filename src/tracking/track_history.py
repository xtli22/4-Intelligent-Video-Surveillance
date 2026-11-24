#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""轨迹历史记录模块。

按 Track ID 保存目标中心点、检测框、类别与时间戳，供后续五类事件规则
（越线、入侵、徘徊、聚集）直接使用。

坐标约定：进入 TrackHistoryManager 的 Detection 必须使用原始视频帧坐标，
而不是缩放后的处理帧坐标；调用方负责在写入前完成坐标还原。
"""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, Iterable, List, Optional, Set, Tuple


@dataclass
class TrackPoint:
    """单个轨迹点。"""

    timestamp: float
    center: Tuple[float, float]
    bbox: Tuple[float, float, float, float]
    class_name: str

    def to_dict(self) -> Dict:
        return {
            "timestamp": self.timestamp,
            "center": [self.center[0], self.center[1]],
            "bbox": list(self.bbox),
            "class_name": self.class_name,
        }


@dataclass
class TrackHistory:
    """单个 Track ID 的历史轨迹。"""

    track_id: int
    class_name: str
    max_points: int = 300
    positions: Deque[TrackPoint] = field(default_factory=deque)
    first_seen: float = 0.0
    last_seen: float = 0.0
    frame_count: int = 0

    def __post_init__(self) -> None:
        # deque 需要 maxlen，dataclass 默认工厂无法直接传参，这里重新绑定
        if self.positions.maxlen != self.max_points:
            self.positions = deque(self.positions, maxlen=self.max_points)

    def add(self, timestamp: float, center: Tuple[float, float],
            bbox: Tuple[float, float, float, float], class_name: str) -> None:
        """追加一个轨迹点，并更新首末时间。"""
        if not self.positions:
            self.first_seen = timestamp
        self.positions.append(TrackPoint(timestamp, center, bbox, class_name))
        self.last_seen = timestamp
        self.frame_count += 1
        self.class_name = class_name

    @property
    def centers(self) -> List[Tuple[float, float]]:
        return [p.center for p in self.positions]

    @property
    def timestamps(self) -> List[float]:
        return [p.timestamp for p in self.positions]

    def duration(self, now: Optional[float] = None) -> float:
        """目标在轨迹中可见的总时长（秒）。"""
        if not self.positions:
            return 0.0
        end = now if now is not None else self.last_seen
        return max(0.0, end - self.first_seen)

    def path_length(self) -> float:
        """轨迹累计移动距离（像素）。"""
        total = 0.0
        pts = self.centers
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            total += math.hypot(x2 - x1, y2 - y1)
        return total

    def displacement(self) -> float:
        """首末点的直线位移（像素）。"""
        if len(self.positions) < 2:
            return 0.0
        (x1, y1), (x2, y2) = self.positions[0].center, self.positions[-1].center
        return math.hypot(x2 - x1, y2 - y1)

    def to_dict(self, include_positions: bool = True) -> Dict:
        data = {
            "track_id": self.track_id,
            "class_name": self.class_name,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "frame_count": self.frame_count,
            "duration": self.duration(),
            "path_length": self.path_length(),
            "displacement": self.displacement(),
        }
        if include_positions:
            data["positions"] = [p.to_dict() for p in self.positions]
        return data


class TrackHistoryManager:
    """管理所有 Track ID 的轨迹历史。

    - 同一 Track ID 跨帧追加轨迹点；
    - 目标短暂丢失后 ByteTrack 恢复同一 ID 时，轨迹会继续追加（不打断）；
    - `cleanup()` 清理超过 TTL 未更新的轨迹，避免内存无限增长。
    """

    def __init__(self, max_points_per_track: int = 300,
                 ttl_seconds: float = 300.0) -> None:
        self.max_points_per_track = int(max_points_per_track)
        self.ttl_seconds = float(ttl_seconds)
        self._tracks: Dict[int, TrackHistory] = {}

    def update(self, detections: Iterable, timestamp: Optional[float] = None) -> Set[int]:
        """用当前帧检测结果更新轨迹。

        Args:
            detections: Detection 可迭代对象；track_id 为 None 的目标会被忽略。
            timestamp: 当前帧时间戳（秒）；None 时使用 time.time()。

        Returns:
            本帧更新的 Track ID 集合。
        """
        ts = time.time() if timestamp is None else float(timestamp)
        updated: Set[int] = set()

        for det in detections:
            track_id = getattr(det, "track_id", None)
            if track_id is None:
                continue
            track_id = int(track_id)
            if track_id not in self._tracks:
                self._tracks[track_id] = TrackHistory(
                    track_id=track_id,
                    class_name=getattr(det, "class_name", "unknown"),
                    max_points=self.max_points_per_track,
                )
            self._tracks[track_id].add(
                timestamp=ts,
                center=det.center,
                bbox=det.bbox,
                class_name=getattr(det, "class_name", "unknown"),
            )
            updated.add(track_id)

        return updated

    def cleanup(self, now: Optional[float] = None) -> List[int]:
        """清理超过 TTL 未更新的轨迹，返回被清理的 Track ID 列表。"""
        ts = time.time() if now is None else float(now)
        expired = [
            tid for tid, hist in self._tracks.items()
            if (ts - hist.last_seen) > self.ttl_seconds
        ]
        for tid in expired:
            del self._tracks[tid]
        return expired

    def get(self, track_id: int) -> Optional[TrackHistory]:
        return self._tracks.get(int(track_id))

    def get_history(self, track_id: int) -> List[TrackPoint]:
        hist = self.get(track_id)
        return list(hist.positions) if hist else []

    def active_tracks(self, now: Optional[float] = None) -> List[TrackHistory]:
        """返回 TTL 内仍活跃的轨迹。"""
        ts = time.time() if now is None else float(now)
        return [h for h in self._tracks.values() if (ts - h.last_seen) <= self.ttl_seconds]

    def track_ids(self) -> List[int]:
        return sorted(self._tracks.keys())

    def clear(self) -> None:
        self._tracks.clear()

    def __len__(self) -> int:
        return len(self._tracks)

    def to_dict(self, include_positions: bool = False) -> Dict:
        return {
            str(tid): hist.to_dict(include_positions=include_positions)
            for tid, hist in sorted(self._tracks.items())
        }
