#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""标注与预测数据加载。

标注格式（JSON，每个视频对应一个标注文件）：
{
  "video_name": "test_line_crossing.mp4",
  "video_fps": 30,
  "video_width": 640,
  "video_height": 360,
  "annotations": [
    {
      "event_id": "event_001",          # 唯一编号
      "event_type": "line_crossing",    # 五类之一
      "start_time": 2.5,                # 事件开始时间（视频时间轴秒数）
      "end_time": 3.2,                  # 事件结束时间（视频时间轴秒数）
      "class_name": "person",           # 可选
      "bbox": [100, 100, 200, 300],     # 可选，原始视频像素坐标 xyxy
      "region": null,                   # 可选，多边形顶点
      "description": "人员从一侧穿越到另一侧"
    }
  ]
}

坐标约定：bbox/region 均为原始视频分辨率下的像素坐标。
时间约定：start_time/end_time 为视频时间轴秒数（frame_index / video_fps），
不使用系统运行时间。

预测格式（JSON 列表，通常来自 AlertManager 输出）：
[
  {"event_type": "line_crossing", "timestamp": 2.8, "track_ids": [1],
   "class_name": "person", "bbox": [...], "confidence": 0.9}
]
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional


def load_annotations(path) -> Dict[str, Any]:
    """加载人工标注文件（JSON 字典）。"""
    p = Path(path)
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"标注文件格式错误: {path}")
    return data


def load_annotation_events(path) -> List[Dict[str, Any]]:
    """加载标注文件中的事件列表（兼容 annotations / events 两种键名）。"""
    data = load_annotations(path)
    events = data.get("annotations", data.get("events"))
    if not isinstance(events, list):
        raise ValueError(f"标注文件缺少 annotations 列表: {path}")
    return events


def load_predictions(path) -> List[Dict[str, Any]]:
    """加载预测事件（JSON 列表）。"""
    p = Path(path)
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"预测文件应为 JSON 列表: {path}")
    return data


def prediction_from_alert(alert) -> Dict[str, Any]:
    """从 Alert 对象构造预测记录（保留时间与空间信息）。"""
    return {
        "event_type": alert.event_type,
        "timestamp": alert.timestamp,
        "track_ids": list(getattr(alert, "track_ids", []) or []),
        "class_name": (getattr(alert, "details", None) or {}).get("class_name"),
        "bbox": list(alert.bbox) if getattr(alert, "bbox", None) else None,
        "region": [list(p) for p in alert.region] if getattr(alert, "region", None) else None,
        "confidence": getattr(alert, "confidence", 0.0),
    }


def prediction_from_event(event) -> Dict[str, Any]:
    """从 Event 对象构造预测记录。"""
    return {
        "event_type": event.event_type,
        "timestamp": event.timestamp,
        "track_ids": list(getattr(event, "track_ids", []) or []),
        "class_name": (getattr(event, "details", None) or {}).get("class_name"),
        "bbox": list(event.bbox) if getattr(event, "bbox", None) else None,
        "region": [list(p) for p in event.region] if getattr(event, "region", None) else None,
        "confidence": getattr(event, "confidence", 0.0),
    }
