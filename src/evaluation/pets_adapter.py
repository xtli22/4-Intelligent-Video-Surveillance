#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""PETS2009 标注适配器。

PETS2009 S2L1 的标注文件采用 CVML 格式：

.. code-block:: xml

    <dataset>
      <frame number="0">
        <objectlist>
          <object id="9"><box h="75.17" w="31.03" xc="514.71" yc="195.27"/></object>
        </objectlist>
      </frame>
    </dataset>

其中 ``(xc, yc)`` 为框中心，``w/h`` 为宽高，坐标对应 View_001 的
768×576 原始分辨率。

本模块提供两类能力：

1. ``load_pets_xml`` / ``tracks_from_pets``：把逐帧框整理成轨迹；
2. ``derive_line_crossing_events`` / ``derive_intrusion_events``：用与
   ``src/events/rules`` 完全相同的几何定义，从**人工轨迹**推导事件级 GT。

第 2 点是「规则级 GT」：它绕过检测器，只检验事件规则本身；与端到端
（检测+跟踪+规则）指标分开报告，不能混为一谈。
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from events.geometry import point_in_polygon, point_line_side, segments_intersect


def load_pets_xml(path: str) -> Dict[int, List[Dict[str, Any]]]:
    """解析 PETS2009 CVML XML，返回 ``{frame: [{id, bbox, center, height}]}``。"""
    root = ET.parse(path).getroot()
    frames: Dict[int, List[Dict[str, Any]]] = {}
    for frame_el in root.findall("frame"):
        number = int(frame_el.get("number"))
        objects: List[Dict[str, Any]] = []
        for obj in frame_el.findall("./objectlist/object"):
            box = obj.find("box")
            if box is None:
                continue
            xc = float(box.get("xc"))
            yc = float(box.get("yc"))
            w = float(box.get("w"))
            h = float(box.get("h"))
            objects.append(
                {
                    "id": int(obj.get("id")),
                    "bbox": [round(xc - w / 2, 2), round(yc - h / 2, 2), round(xc + w / 2, 2), round(yc + h / 2, 2)],
                    "center": (round(xc, 2), round(yc, 2)),
                    "height": round(h, 2),
                }
            )
        frames[number] = objects
    return frames


def tracks_from_pets(
    frames: Dict[int, List[Dict[str, Any]]],
    max_frame: Optional[int] = None,
) -> Dict[int, List[Tuple[int, Tuple[float, float]]]]:
    """把逐帧框整理成 ``{track_id: [(frame, center), ...]}``（按帧排序）。"""
    tracks: Dict[int, List[Tuple[int, Tuple[float, float]]]] = {}
    for frame in sorted(frames):
        if max_frame is not None and frame >= max_frame:
            continue
        for obj in frames[frame]:
            tracks.setdefault(obj["id"], []).append((frame, obj["center"]))
    return tracks


def derive_line_crossing_events(
    tracks: Dict[int, List[Tuple[int, Tuple[float, float]]]],
    line: Sequence[Sequence[float]],
    fps: float,
    direction: str = "both",
) -> List[Dict[str, Any]]:
    """从轨迹推导越线事件（与 ``LineCrossingRule`` 同一定义）。

    取相邻两帧中心点，若位于线段两侧且两段实际相交，则记一次越线。
    """
    a = (float(line[0][0]), float(line[0][1]))
    b = (float(line[1][0]), float(line[1][1]))
    events: List[Dict[str, Any]] = []
    for tid, points in tracks.items():
        for (f0, p0), (f1, p1) in zip(points, points[1:]):
            if f1 != f0 + 1:
                continue
            s0 = point_line_side(p0, a, b)
            s1 = point_line_side(p1, a, b)
            if s0 == 0 or s1 == 0 or (s0 > 0) == (s1 > 0):
                continue
            if not segments_intersect(p0, p1, a, b):
                continue
            forward = s0 < 0 and s1 > 0
            if direction == "forward" and not forward:
                continue
            if direction == "backward" and forward:
                continue
            ts = round(f1 / fps, 4)
            events.append(
                {
                    "event_id": f"lc_{tid}_{f1}",
                    "event_type": "line_crossing",
                    "start_time": ts,
                    "end_time": ts,
                    "class_name": "person",
                    "track_id": tid,
                    "description": f"PETS2009 track {tid} 越线（frame {f0}->{f1}）",
                }
            )
    events.sort(key=lambda e: (e["start_time"], e["event_id"]))
    return events


def derive_intrusion_events(
    tracks: Dict[int, List[Tuple[int, Tuple[float, float]]]],
    polygon: Sequence[Sequence[float]],
    fps: float,
) -> List[Dict[str, Any]]:
    """从轨迹推导区域入侵事件（与 ``IntrusionRule`` 同一定义）。

    仅在「区域外 → 区域内」的瞬间记一次事件。
    """
    poly = [(float(p[0]), float(p[1])) for p in polygon]
    events: List[Dict[str, Any]] = []
    for tid, points in tracks.items():
        was_inside = False
        for frame, center in points:
            inside = point_in_polygon(center, poly)
            if inside and not was_inside:
                ts = round(frame / fps, 4)
                events.append(
                    {
                        "event_id": f"in_{tid}_{frame}",
                        "event_type": "intrusion",
                        "start_time": ts,
                        "end_time": ts,
                        "class_name": "person",
                        "track_id": tid,
                        "description": f"PETS2009 track {tid} 进入警戒区域（frame {frame}）",
                    }
                )
            was_inside = inside
    events.sort(key=lambda e: (e["start_time"], e["event_id"]))
    return events


def build_annotations(
    xml_path: str,
    fps: float,
    line: Optional[Sequence[Sequence[float]]] = None,
    polygon: Optional[Sequence[Sequence[float]]] = None,
    direction: str = "both",
    max_frame: Optional[int] = None,
    video_name: Optional[str] = None,
    video_size: Optional[Tuple[int, int]] = None,
) -> Dict[str, Any]:
    """生成评估标注 JSON（事件 GT + 逐帧人体框 GT）。"""
    frames = load_pets_xml(xml_path)
    tracks = tracks_from_pets(frames, max_frame=max_frame)

    annotations: List[Dict[str, Any]] = []
    if line is not None:
        annotations.extend(derive_line_crossing_events(tracks, line, fps, direction=direction))
    if polygon is not None:
        annotations.extend(derive_intrusion_events(tracks, polygon, fps))
    annotations.sort(key=lambda e: e["start_time"])

    frame_gt = []
    for frame in sorted(frames):
        if max_frame is not None and frame >= max_frame:
            continue
        frame_gt.append(
            {
                "frame": frame,
                "objects": [
                    {"track_id": o["id"], "bbox": o["bbox"], "height": o["height"]}
                    for o in frames[frame]
                ],
            }
        )

    width, height = video_size if video_size else (768, 576)
    return {
        "video_name": video_name or Path(xml_path).name,
        "video_fps": fps,
        "video_width": width,
        "video_height": height,
        "source": "PETS2009 S2L1 (CVML annotations)",
        "annotations": annotations,
        "frame_gt": frame_gt,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="PETS2009 标注转换为评估格式")
    parser.add_argument("--xml", required=True, help="PETS2009 CVML XML")
    parser.add_argument("--fps", type=float, default=25.0, help="视频帧率")
    parser.add_argument("--line", default=None, help="越线：x1,y1,x2,y2")
    parser.add_argument("--polygon", default=None, help="入侵区域：x1,y1;x2,y2;...")
    parser.add_argument("--direction", default="both", choices=["both", "forward", "backward"])
    parser.add_argument("--max-frame", type=int, default=None)
    parser.add_argument("--video-name", default=None)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    line = None
    if args.line:
        vals = [float(v) for v in args.line.split(",")]
        if len(vals) != 4:
            raise ValueError("--line 需要 4 个数：x1,y1,x2,y2")
        line = [[vals[0], vals[1]], [vals[2], vals[3]]]

    polygon = None
    if args.polygon:
        polygon = [[float(v) for v in pt.split(",")] for pt in args.polygon.split(";") if pt.strip()]

    data = build_annotations(
        args.xml,
        fps=args.fps,
        line=line,
        polygon=polygon,
        direction=args.direction,
        max_frame=args.max_frame,
        video_name=args.video_name,
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    counts: Dict[str, int] = {}
    for a in data["annotations"]:
        counts[a["event_type"]] = counts.get(a["event_type"], 0) + 1
    print(f"事件 GT: {counts}，逐帧 GT {len(data['frame_gt'])} 帧 -> {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
