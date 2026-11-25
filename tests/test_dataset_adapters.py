#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""公开数据集适配器与检测评估的单元测试。

覆盖：
- PETS2009 CVML XML 解析与轨迹整理；
- 从人工轨迹推导越线 / 入侵事件（与规则同一定义）；
- 逐帧检测评估的一对一匹配与尺寸分组召回；
- 告警记录导出为预测 JSON。
"""

from __future__ import annotations

import json

import pytest


PETS_XML = """<?xml version="1.0" encoding="utf-8"?>
<dataset>
  <frame number="0">
    <objectlist>
      <object id="1"><box h="80.0" w="30.0" xc="100.0" yc="50.0"/></object>
      <object id="2"><box h="40.0" w="15.0" xc="300.0" yc="200.0"/></object>
    </objectlist>
  </frame>
  <frame number="1">
    <objectlist>
      <object id="1"><box h="80.0" w="30.0" xc="100.0" yc="150.0"/></object>
    </objectlist>
  </frame>
</dataset>
"""


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


# =====================================================================
# PETS2009 适配器
# =====================================================================

def test_load_pets_xml_boxes_and_centers(tmp_path):
    from evaluation.pets_adapter import load_pets_xml

    frames = load_pets_xml(_write(tmp_path, "pets.xml", PETS_XML))
    assert sorted(frames) == [0, 1]
    first = frames[0][0]
    assert first["id"] == 1
    assert first["bbox"] == [85.0, 10.0, 115.0, 90.0]
    assert first["center"] == (100.0, 50.0)


def test_tracks_from_pets_sorted_by_frame(tmp_path):
    from evaluation.pets_adapter import load_pets_xml, tracks_from_pets

    frames = load_pets_xml(_write(tmp_path, "pets.xml", PETS_XML))
    tracks = tracks_from_pets(frames)
    assert set(tracks) == {1, 2}
    assert tracks[1] == [(0, (100.0, 50.0)), (1, (100.0, 150.0))]


def test_derive_line_crossing_matches_rule_geometry(tmp_path):
    from evaluation.pets_adapter import load_pets_xml, tracks_from_pets, derive_line_crossing_events

    frames = load_pets_xml(_write(tmp_path, "pets.xml", PETS_XML))
    tracks = tracks_from_pets(frames)
    events = derive_line_crossing_events(tracks, [[0, 100], [200, 100]], fps=10.0)

    # track 1 从 y=50 到 y=150，在 frame 1 越线；track 2 只有一帧，不产生事件
    assert len(events) == 1
    assert events[0]["event_type"] == "line_crossing"
    assert events[0]["track_id"] == 1
    assert events[0]["start_time"] == pytest.approx(0.1)


def test_derive_line_crossing_direction_filter(tmp_path):
    from evaluation.pets_adapter import load_pets_xml, tracks_from_pets, derive_line_crossing_events

    frames = load_pets_xml(_write(tmp_path, "pets.xml", PETS_XML))
    tracks = tracks_from_pets(frames)
    line = [[0, 100], [200, 100]]
    assert derive_line_crossing_events(tracks, line, 10.0, direction="backward") == []
    assert len(derive_line_crossing_events(tracks, line, 10.0, direction="forward")) == 1


def test_derive_intrusion_only_on_entry(tmp_path):
    from evaluation.pets_adapter import load_pets_xml, tracks_from_pets, derive_intrusion_events

    frames = load_pets_xml(_write(tmp_path, "pets.xml", PETS_XML))
    tracks = tracks_from_pets(frames)
    polygon = [[0, 100], [200, 100], [200, 300], [0, 300]]
    events = derive_intrusion_events(tracks, polygon, fps=10.0)

    # track 1 在 frame 1 从区域外进入；track 2 坐标为 (300, 200)，在两区域之外
    track_ids = sorted(e["track_id"] for e in events)
    assert track_ids == [1]
    assert [e["start_time"] for e in events] == [pytest.approx(0.1)]


def test_build_annotations_contains_frame_gt(tmp_path):
    from evaluation.pets_adapter import build_annotations

    data = build_annotations(
        _write(tmp_path, "pets.xml", PETS_XML),
        fps=25.0,
        line=[[0, 100], [200, 100]],
        polygon=[[0, 100], [200, 100], [200, 300], [0, 300]],
    )
    assert data["video_fps"] == 25.0
    assert data["video_width"] == 768 and data["video_height"] == 576
    assert len(data["frame_gt"]) == 2
    assert data["frame_gt"][0]["objects"][0]["track_id"] == 1
    assert {a["event_type"] for a in data["annotations"]} == {"line_crossing", "intrusion"}


# =====================================================================
# 逐帧检测评估
# =====================================================================

def test_match_boxes_one_to_one():
    from evaluation.detection_eval import match_boxes

    gt = [[0, 0, 10, 10], [20, 20, 30, 30]]
    pred = [[0, 0, 10, 10], [0, 0, 10, 10]]
    tp, fp, fn, ious = match_boxes(gt, pred, iou_threshold=0.5)
    assert (tp, fp, fn) == (1, 1, 1)
    assert ious[0] == pytest.approx(1.0)
    assert ious[1] == pytest.approx(0.0)


def test_evaluate_frame_gt_by_height_bins():
    from evaluation.detection_eval import evaluate_frame_gt

    frame_gt = [
        {
            "frame": 0,
            "objects": [
                {"bbox": [0, 0, 10, 30], "height": 30},
                {"bbox": [50, 0, 80, 90], "height": 90},
            ],
        }
    ]
    predictions = {0: [{"bbox": [50, 0, 80, 90], "confidence": 0.9}]}
    report = evaluate_frame_gt(frame_gt, predictions, iou_threshold=0.5)

    assert report["tp"] == 1 and report["fp"] == 0 and report["fn"] == 1
    assert report["recall"] == pytest.approx(0.5)
    assert report["by_gt_height"]["0-40"]["recall"] == 0.0
    assert report["by_gt_height"][">=80"]["recall"] == 1.0


def test_evaluate_frame_gt_empty_gt_is_na():
    from evaluation.detection_eval import evaluate_frame_gt

    report = evaluate_frame_gt([{"frame": 0, "objects": []}], {0: []})
    assert report["recall"] is None
    assert report["precision"] is None


def test_evaluate_frame_gt_sampling_only_counts_sampled_frames():
    """采样评估时，未采样帧的 GT 不应计入 FN。"""
    from evaluation.detection_eval import evaluate_frame_gt

    frame_gt = [
        {"frame": 0, "objects": [{"bbox": [0, 0, 10, 10], "height": 50}]},
        {"frame": 1, "objects": [{"bbox": [0, 0, 10, 10], "height": 50}]},
    ]
    predictions = {0: [{"bbox": [0, 0, 10, 10], "confidence": 0.9}]}
    report = evaluate_frame_gt(frame_gt, predictions)
    assert report["frames"] == 1
    assert report["gt_count"] == 1
    assert report["recall"] == 1.0


# =====================================================================
# 告警记录导出
# =====================================================================

def test_export_predictions_from_records(tmp_path):
    from evaluation.export_predictions import load_record_predictions

    records = tmp_path / "records"
    records.mkdir()
    (records / "a.json").write_text(
        json.dumps(
            {
                "alert_id": "a",
                "event_type": "line_crossing",
                "timestamp": 2.0,
                "track_ids": [3],
                "confidence": 0.8,
                "bbox": [1, 2, 3, 4],
                "details": {"class_name": "person"},
            }
        ),
        encoding="utf-8",
    )
    (records / "b.json").write_text(
        json.dumps(
            {
                "alert_id": "b",
                "event_type": "intrusion",
                "timestamp": 5.0,
                "track_ids": [4],
                "confidence": 0.7,
                "bbox": None,
                "details": {},
            }
        ),
        encoding="utf-8",
    )

    predictions = load_record_predictions(str(records))
    assert [p["event_type"] for p in predictions] == ["line_crossing", "intrusion"]
    assert predictions[0]["class_name"] == "person"
    assert predictions[1]["bbox"] is None

    only = load_record_predictions(str(records), event_types=["intrusion"])
    assert len(only) == 1 and only[0]["event_type"] == "intrusion"
