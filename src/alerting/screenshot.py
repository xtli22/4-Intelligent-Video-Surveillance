#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""事件截图保存。

在原始视频帧的副本上绘制目标框 / Track ID / 事件类型，保存为 JPG。
不修改原始输入帧；保存失败返回 None 并记录日志，不影响调用方。
"""

from __future__ import annotations

import logging
import os
from typing import Optional, Tuple

import cv2

logger = logging.getLogger("AlertSystem.Screenshot")

# 各事件类型的标注颜色（BGR）
EVENT_COLORS = {
    "violation_object": (0, 0, 255),   # 红
    "line_crossing": (0, 165, 255),    # 橙
    "intrusion": (0, 0, 255),          # 红
    "loitering": (0, 255, 255),        # 黄
    "gathering": (255, 0, 255),        # 品红
}
DEFAULT_COLOR = (0, 255, 0)            # 绿


class ScreenshotSaver:
    """把告警对应的原始帧保存为截图。"""

    def __init__(self, output_dir: str) -> None:
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def save(self, frame, alert) -> Optional[str]:
        """保存告警截图。

        Args:
            frame: 触发事件时的原始视频帧（BGR）。
            alert: Alert 对象（用于取 alert_id / event_type / bbox / track_ids）。

        Returns:
            截图文件绝对路径；失败返回 None。
        """
        if frame is None:
            logger.warning(f"告警 {alert.alert_id} 无帧，跳过截图")
            return None

        # 在副本上绘制，不修改原始帧
        vis = frame.copy()
        color = EVENT_COLORS.get(alert.event_type, DEFAULT_COLOR)

        bbox = getattr(alert, "bbox", None)
        if bbox:
            x1, y1, x2, y2 = (int(round(v)) for v in bbox)
            cv2.rectangle(vis, (x1, y1), (x2, y2), color, 2)

        label = f"{alert.event_type} {alert.severity}"
        if getattr(alert, "track_ids", None):
            label += f" ID:{','.join(str(t) for t in alert.track_ids)}"
        h, _ = vis.shape[:2]
        x1, y1, _, y2 = (bbox if bbox else (10, 10, 10, 10))
        cv2.putText(vis, label, (int(x1), max(15, int(y1) - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        filename = f"{alert.alert_id}.jpg"
        path = os.path.join(self.output_dir, filename)
        try:
            ok = cv2.imwrite(path, vis)
            if not ok:
                logger.error(f"截图写入失败: {path}")
                return None
            return path
        except Exception as exc:
            logger.error(f"保存截图异常 {alert.alert_id}: {exc}")
            return None
