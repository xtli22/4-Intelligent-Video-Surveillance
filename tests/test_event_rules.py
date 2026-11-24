#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""阶段 2：五类监控事件规则引擎测试。

分为两部分：
- 规则单元测试：使用人工构造的 Detection / TrackHistory 验证每条规则逻辑；
- 真实端到端测试：真实 YOLOv8n + ByteTrack + EventEngine 在子进程内运行，
  避免 CUDA_VISIBLE_DEVICES 污染主进程（阶段 0 已确认的问题）。

坐标约定：所有输入（Detection 的 bbox/center、轨迹历史、配置 line/polygon）
均为原始视频帧像素坐标。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"

EVENT_TIMEOUT = 600


def _gpu_env() -> dict:
    env = os.environ.copy()
    if env.get("CUDA_VISIBLE_DEVICES") in ("-1", ""):
        env.pop("CUDA_VISIBLE_DEVICES", None)
    return env


def _run_py(code: str, *, env: dict | None = None, timeout: int = EVENT_TIMEOUT) -> subprocess.CompletedProcess:
    if env is None:
        env = os.environ.copy()
    env = dict(env)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return subprocess.run(
        [sys.executable, "-c", textwrap.dedent(code)],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def _extract_json(stdout: str) -> dict:
    for line in reversed(stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            return json.loads(line)
    raise AssertionError(f"未找到 JSON 输出:\n{stdout}")


# ---- 构造辅助 ----

def _det(cls: str, cx: float, cy: float, conf: float = 0.9, tid: int = 1, s: float = 10.0):
    """构造中心点为 (cx, cy) 的 Detection。"""
    from core.detection import Detection
    return Detection((cx - s, cy - s, cx + s, cy + s), cls, conf, tid)


def _history(centers, cls="person", tid=1, conf=0.9, t0=0.0, dt=0.1):
    """用一串中心点构造轨迹历史，返回 (TrackHistoryManager, [(det, ts), ...])。"""
    from tracking.track_history import TrackHistoryManager
    m = TrackHistoryManager()
    steps = []
    for i, (cx, cy) in enumerate(centers):
        d = _det(cls, cx, cy, conf, tid)
        ts = t0 + i * dt
        m.update([d], timestamp=ts)
        steps.append((d, ts))
    return m, steps


# =====================================================================
# 规则单元测试
# =====================================================================

def test_violation_object_supported_and_unsupported():
    """违规物品：支持类别可识别，不支持类别被拒绝而非伪装。"""
    from events.rules.violation_object_rule import (
        ViolationObjectRule,
    )

    # 不支持类别校验
    assert ViolationObjectRule.is_supported_class("knife") is True
    assert ViolationObjectRule.is_supported_class("gun") is False
    assert ViolationObjectRule.is_supported_class("fire") is False

    # 配置不支持类别时应报错，而非静默伪装
    with pytest.raises(ValueError):
        ViolationObjectRule({
            "enabled": True, "classes": ["gun"], "min_confidence": 0.5,
            "cooldown_seconds": 0, "unsupported_classes": ["gun", "fire", "smoke"],
        })

    # 支持类别正常触发
    rule = ViolationObjectRule({
        "enabled": True, "classes": ["knife", "scissors"],
        "min_confidence": 0.5, "cooldown_seconds": 0,
    })
    detections = [
        _det("knife", 100, 100, conf=0.8, tid=1),
        _det("person", 50, 50, conf=0.9, tid=2),
        _det("scissors", 200, 200, conf=0.3, tid=3),  # 低于置信度阈值
    ]
    events = rule.process(detections, None, 0.0, (640, 480))
    assert [e.event_type for e in events] == ["violation_object"]
    assert events[0].track_ids == [1]
    assert events[0].bbox == (90.0, 90.0, 110.0, 110.0)


def test_line_crossing_forward_backward_no_intersect():
    """越线：正向穿越、反向穿越、同侧不相交轨迹均正确。"""
    from events.rules.line_crossing_rule import LineCrossingRule

    line = [[0, 100], [100, 100]]  # 水平线 y=100，x∈[0,100]

    # 正向（从上到下）：(50,80)->(50,120)
    rule_fwd = LineCrossingRule({"enabled": True, "line": line, "direction": "forward",
                                 "target_classes": ["person"], "min_confidence": 0.5,
                                 "cooldown_seconds": 0})
    m, steps = _history([(50, 80), (50, 120)], tid=1)
    evs = rule_fwd.process([steps[-1][0]], m, steps[-1][1])
    assert len(evs) == 1 and evs[0].details["direction"] == "forward"

    # 反向（从下到上）：(50,120)->(50,80)
    rule_bwd = LineCrossingRule({"enabled": True, "line": line, "direction": "backward",
                                 "target_classes": ["person"], "min_confidence": 0.5,
                                 "cooldown_seconds": 0})
    m2, steps2 = _history([(50, 120), (50, 80)], tid=1)
    evs2 = rule_bwd.process([steps2[-1][0]], m2, steps2[-1][1])
    assert len(evs2) == 1 and evs2[0].details["direction"] == "backward"

    # 方向过滤：正向规则对反向穿越不触发
    evs3 = rule_fwd.process([steps2[-1][0]], m2, steps2[-1][1])
    assert evs3 == []

    # 同侧移动（不相交）：(50,60)->(50,90)，始终在线段同一侧
    m3, steps3 = _history([(50, 60), (50, 90)], tid=1)
    rule_both = LineCrossingRule({"enabled": True, "line": line, "direction": "both",
                                  "target_classes": ["person"], "min_confidence": 0.5,
                                  "cooldown_seconds": 0})
    assert rule_both.process([steps3[-1][0]], m3, steps3[-1][1]) == []

    # 跨越无限直线但不与线段相交：(200,80)->(200,120)，x=200 超出线段 [0,100]
    m4, steps4 = _history([(200, 80), (200, 120)], tid=1)
    assert rule_both.process([steps4[-1][0]], m4, steps4[-1][1]) == []


def test_intrusion_enter_leave_stay():
    """区域入侵：进入触发、持续处于区域内不重复、离开后再进入再次触发。"""
    from events.rules.intrusion_rule import IntrusionRule

    polygon = [[100, 100], [200, 100], [200, 200], [100, 200]]
    rule = IntrusionRule({"enabled": True, "polygon": polygon,
                          "target_classes": ["person"], "allow_classes": [],
                          "min_confidence": 0.5, "cooldown_seconds": 0})

    fired = []
    # 帧1：区域外
    fired += rule.process([_det("person", 50, 50, tid=1)], None, 0.0)
    # 帧2：进入
    fired += rule.process([_det("person", 150, 150, tid=1)], None, 0.1)
    # 帧3~4：持续位于区域内
    fired += rule.process([_det("person", 150, 150, tid=1)], None, 0.2)
    fired += rule.process([_det("person", 150, 150, tid=1)], None, 0.3)
    # 帧5：离开
    fired += rule.process([_det("person", 50, 50, tid=1)], None, 0.4)
    # 帧6：再次进入
    fired += rule.process([_det("person", 150, 150, tid=1)], None, 0.5)

    assert [e.event_type for e in fired] == ["intrusion", "intrusion"]

    # 允许进入的类别不触发
    rule_allow = IntrusionRule({"enabled": True, "polygon": polygon,
                                "target_classes": ["person"], "allow_classes": ["staff"],
                                "min_confidence": 0.5, "cooldown_seconds": 0})
    assert rule_allow.process([_det("staff", 150, 150, tid=1)], None, 0.0) == []


def test_loitering_short_threshold_reset():
    """徘徊：短暂停留不触发、达到阈值触发、离开后重置计时。"""
    from events.rules.loitering_rule import LoiteringRule

    polygon = [[100, 100], [200, 100], [200, 200], [100, 200]]
    rule = LoiteringRule({"enabled": True, "polygon": polygon,
                          "target_classes": ["person"], "min_confidence": 0.5,
                          "min_duration_seconds": 5.0, "max_move_distance_px": 100.0,
                          "cooldown_seconds": 0})

    fired = []
    # 进入并在区域内停留 2s（未达 5s 阈值，位移小）
    fired += rule.process([_det("person", 150, 150, tid=1)], None, 0.0)
    fired += rule.process([_det("person", 151, 151, tid=1)], None, 2.0)
    assert fired == []

    # 持续停留到 5s 达到阈值
    fired += rule.process([_det("person", 152, 152, tid=1)], None, 5.0)
    assert len(fired) == 1
    assert fired[0].event_type == "loitering"
    assert fired[0].details["duration_seconds"] >= 5.0

    # 离开区域 → 重置
    fired += rule.process([_det("person", 50, 50, tid=1)], None, 6.0)
    # 重新进入只停留 1s，不应触发（计时已重置）
    fired2 = []
    fired2 += rule.process([_det("person", 150, 150, tid=1)], None, 10.0)
    fired2 += rule.process([_det("person", 150, 150, tid=1)], None, 11.0)
    assert fired2 == []


def test_loitering_moving_through_not_triggered():
    """徘徊：区域内位移超过阈值视为正常经过，不触发。"""
    from events.rules.loitering_rule import LoiteringRule

    polygon = [[0, 0], [400, 0], [400, 400], [0, 400]]
    rule = LoiteringRule({"enabled": True, "polygon": polygon,
                          "target_classes": ["person"], "min_confidence": 0.5,
                          "min_duration_seconds": 1.0, "max_move_distance_px": 50.0,
                          "cooldown_seconds": 0})

    fired = []
    fired += rule.process([_det("person", 0, 200, tid=1)], None, 0.0)
    fired += rule.process([_det("person", 200, 200, tid=1)], None, 3.0)  # 位移 200 > 50
    fired += rule.process([_det("person", 300, 200, tid=1)], None, 6.0)
    assert fired == []


def test_gathering_min_count_duration_reset():
    """聚集：人数不足不触发、达到人数和持续时间触发、离散后重置。"""
    from events.rules.gathering_rule import GatheringRule

    rule = GatheringRule({"enabled": True, "polygon": [[0, 0], [640, 0], [640, 480], [0, 480]],
                          "target_classes": ["person"], "min_confidence": 0.5,
                          "min_count": 3, "max_distance_px": 50.0,
                          "min_duration_seconds": 2.0, "cooldown_seconds": 0})

    fired = []
    # 帧1 (t=0)：2 人，不足 3 → 不触发
    fired += rule.process([_det("person", 100, 100, tid=1), _det("person", 110, 100, tid=2)], None, 0.0)
    assert fired == []
    # 帧2 (t=1)：3 人聚集，但持续时间 < 2s → 不触发
    three = [_det("person", 100, 100, tid=1), _det("person", 110, 100, tid=2),
             _det("person", 120, 100, tid=3)]
    fired += rule.process(three, None, 1.0)
    assert fired == []
    # 帧3 (t=3)：仍 3 人，持续 2s → 触发
    fired += rule.process(three, None, 3.0)
    assert len(fired) == 1
    assert fired[0].event_type == "gathering"
    assert set(fired[0].track_ids) == {1, 2, 3}

    # 离散（人数降至 2）→ 重置
    fired += rule.process([_det("person", 100, 100, tid=1), _det("person", 400, 400, tid=2)], None, 4.0)
    # 重新聚集到 3 人但只持续 1s → 不触发（已重置）
    fired2 = []
    fired2 += rule.process(three, None, 10.0)
    fired2 += rule.process(three, None, 11.0)
    assert fired2 == []


def test_track_ids_do_not_share_state():
    """不同 Track ID 不应错误共享越线/入侵状态。"""
    from events.rules.line_crossing_rule import LineCrossingRule
    from events.rules.intrusion_rule import IntrusionRule

    line = [[0, 100], [100, 100]]
    rule = LineCrossingRule({"enabled": True, "line": line, "direction": "both",
                             "target_classes": ["person"], "min_confidence": 0.5,
                             "cooldown_seconds": 0})

    m1, s1 = _history([(50, 80), (50, 120)], tid=1)
    m2, s2 = _history([(50, 80), (50, 90)], tid=2)  # 未穿越

    evs = rule.process([s1[-1][0], s2[-1][0]], m1, s1[-1][1])
    # 只有 track 1 触发；但注意 history 只含 track1，这里单独用两个 history 验证
    evs_track2 = rule.process([s2[-1][0]], m2, s2[-1][1])
    assert len(evs) == 1 and evs[0].track_ids == [1]
    assert evs_track2 == []

    # 入侵状态隔离
    poly = [[100, 100], [200, 100], [200, 200], [100, 200]]
    irule = IntrusionRule({"enabled": True, "polygon": poly,
                           "target_classes": ["person"], "min_confidence": 0.5,
                           "cooldown_seconds": 0})
    assert irule.process([_det("person", 50, 50, tid=9)], None, 0.0) == []
    assert irule.process([_det("person", 150, 150, tid=9)], None, 0.1) != []
    # track 10 从未进入，不应受影响
    assert irule.process([_det("person", 50, 50, tid=10)], None, 0.2) == []


def test_coordinate_scaling_consistency():
    """不同坐标缩放下（原图 vs 缩小一半）事件判断结果一致。"""
    from events.rules.intrusion_rule import IntrusionRule

    def run(scale):
        poly = [[100 * scale, 100 * scale], [200 * scale, 100 * scale],
                [200 * scale, 200 * scale], [100 * scale, 200 * scale]]
        rule = IntrusionRule({"enabled": True, "polygon": poly,
                              "target_classes": ["person"], "min_confidence": 0.5,
                              "cooldown_seconds": 0})
        out = rule.process([_det("person", 50 * scale, 50 * scale, tid=1)], None, 0.0)
        out += rule.process([_det("person", 150 * scale, 150 * scale, tid=1)], None, 0.1)
        return [(e.event_type, e.track_ids) for e in out]

    assert run(1.0) == run(0.5) == [("intrusion", [1])]


# =====================================================================
# 配置加载与校验
# =====================================================================

def test_yaml_config_load_and_validation():
    """YAML 配置加载与参数合法性校验。"""
    from events.event_engine import load_event_config, validate_config

    config = load_event_config(PROJECT_ROOT / "src" / "config" / "event_rules.yaml")
    for key in ["global", "violation_object", "line_crossing",
                "intrusion", "loitering", "gathering"]:
        assert key in config
    assert config.get("coordinate_system") == "pixel"

    # 合法配置通过
    validate_config(config)

    # 非法参数应抛错
    bad_min_count = json.loads(json.dumps(config))
    bad_min_count["gathering"]["min_count"] = 0
    with pytest.raises(ValueError):
        validate_config(bad_min_count)

    bad_line = json.loads(json.dumps(config))
    bad_line["line_crossing"]["line"] = [[0, 0], [1, 1], [2, 2]]
    with pytest.raises(ValueError):
        validate_config(bad_line)

    bad_direction = json.loads(json.dumps(config))
    bad_direction["line_crossing"]["direction"] = "sideways"
    with pytest.raises(ValueError):
        validate_config(bad_direction)

    bad_polygon = json.loads(json.dumps(config))
    bad_polygon["intrusion"]["polygon"] = [[0, 0], [1, 1]]
    with pytest.raises(ValueError):
        validate_config(bad_polygon)


def test_event_engine_dispatch_and_counts():
    """EventEngine 统一输出、规则分发与事件计数。"""
    from events.event_engine import EventEngine
    from events.event_types import Event

    config = {
        "violation_object": {"enabled": True, "classes": ["knife"],
                             "min_confidence": 0.5, "cooldown_seconds": 0},
        "line_crossing": {"enabled": True, "line": [[0, 100], [100, 100]],
                          "direction": "both", "target_classes": ["person"],
                          "min_confidence": 0.5, "cooldown_seconds": 0},
        "intrusion": {"enabled": True, "polygon": [[100, 100], [200, 100], [200, 200], [100, 200]],
                      "target_classes": ["person"], "allow_classes": [],
                      "min_confidence": 0.5, "cooldown_seconds": 0},
        "loitering": {"enabled": False},
        "gathering": {"enabled": False},
    }
    engine = EventEngine(config=config)
    assert set(engine.enabled_rule_types) == {"violation_object", "line_crossing", "intrusion"}

    from tracking.track_history import TrackHistoryManager
    m = TrackHistoryManager()
    m.update([_det("person", 50, 80, tid=1)], timestamp=0.0)
    m.update([_det("person", 50, 120, tid=1)], timestamp=0.1)

    dets = [
        _det("knife", 150, 150, conf=0.8, tid=2),   # 违规物品
        _det("person", 50, 120, tid=1),             # 越线（轨迹在 history 中）
        _det("person", 150, 150, tid=3),            # 入侵（进入多边形）
    ]
    events = engine.process_frame(dets, m, 0.1, (640, 480))

    types = [e.event_type for e in events]
    assert "violation_object" in types
    assert "line_crossing" in types
    assert "intrusion" in types
    assert all(isinstance(e, Event) for e in events)
    assert engine.get_stats()["event_counts"]["violation_object"] == 1


# =====================================================================
# 真实端到端测试（子进程）
# =====================================================================

def test_real_yolo_bytetrack_event_engine(real_person_video_path, yolov8n_path):
    """真实 YOLOv8n + ByteTrack + EventEngine 集成：真实人物平移视频触发越线事件。"""
    code = f"""
    import cv2, json, sys
    sys.path.insert(0, r"{SRC_DIR}")
    from detection.detection_pipeline import DetectionPipeline
    from events.event_engine import EventEngine

    config = {{
        "violation_object": {{"enabled": False}},
        "line_crossing": {{"enabled": True, "line": [[320, 0], [320, 360]],
                           "direction": "both", "target_classes": ["person"],
                           "min_confidence": 0.4, "cooldown_seconds": 1.0}},
        "intrusion": {{"enabled": False}},
        "loitering": {{"enabled": False}},
        "gathering": {{"enabled": False}},
    }}
    engine = EventEngine(config=config)
    pipe = DetectionPipeline(model_path=r"{yolov8n_path}", device=0, conf=0.4)

    cap = cv2.VideoCapture(r"{real_person_video_path}")
    seen_ids = set()
    events = []
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        dets = pipe.process_frame(frame, timestamp=i / 25.0)
        seen_ids.update(d.track_id for d in dets if d.track_id is not None)
        evs = engine.process_frame(dets, pipe.history, i / 25.0,
                                   (frame.shape[1], frame.shape[0]))
        events.extend(e.to_dict() for e in evs)
        i += 1
    cap.release()

    print(json.dumps({{
        "track_ids_seen": sorted(seen_ids),
        "event_types": sorted({{e["event_type"] for e in events}}),
        "line_crossing_events": [e for e in events if e["event_type"] == "line_crossing"],
    }}))
    """
    proc = _run_py(code, env=_gpu_env())
    print("E2E STDOUT:\n", proc.stdout)
    if proc.stderr:
        print("E2E STDERR:\n", proc.stderr[-1500:])
    assert proc.returncode == 0, f"E2E 子进程失败:\n{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    assert {1, 2}.issubset(set(data["track_ids_seen"])), \
        f"真实视频未跟踪到两个人物: {data['track_ids_seen']}"
    assert "line_crossing" in data["event_types"], \
        f"未触发真实越线事件: {data}"
    # 每个越线事件应带有效 Track ID
    for ev in data["line_crossing_events"]:
        assert ev["track_ids"], f"越线事件缺少 track_id: {ev}"


def test_main_program_wires_event_engine(tmp_path):
    """主程序实际初始化并调用 EventEngine。"""
    code = f"""
    import json, sys
    sys.path.insert(0, r"{SRC_DIR}")
    from all_in_one_system import AllInOneSystem, parse_args
    from core.detection import Detection

    args = parse_args([
        "--enable_tracking", "--track_device", "cpu",
        "--output", r"{tmp_path}",
        "--ai_confidence", "0.4",
    ])
    system = AllInOneSystem(args)

    # 主程序应已初始化事件引擎，并包含五类规则
    assert system.event_engine is not None, "EventEngine 未初始化"
    engine_types = system.event_engine.enabled_rule_types

    # 通过主程序持有的引擎实际触发一条违规物品事件
    dets = [Detection((100, 100, 200, 200), "knife", 0.8, 5)]
    events = system.event_engine.process_frame(
        [d.scale(1.0, 1.0) for d in dets],
        history=None, timestamp=1.0, frame_size=(640, 480))

    print(json.dumps({{
        "enabled_rule_types": engine_types,
        "event_types": [e.event_type for e in events],
    }}))
    """
    proc = _run_py(code, timeout=300)
    print("主程序集成 STDOUT:\n", proc.stdout)
    if proc.stderr:
        print("STDERR:\n", proc.stderr[-2000:])
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    assert set(data["enabled_rule_types"]) == {
        "violation_object", "line_crossing", "intrusion", "loitering", "gathering"}
    assert data["event_types"] == ["violation_object"]
