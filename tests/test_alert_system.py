#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""阶段 3：统一告警系统测试。

覆盖：Event→Alert 转换、去重冷却、截图保存、JSON 持久化、Flask Web API、
主程序集成，以及真实 YOLO+ByteTrack+EventEngine+AlertSystem 端到端测试。

CPU/GPU 真实推理均使用独立子进程，避免 Ultralytics CPU 模式污染 CUDA 环境。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import cv2
import numpy as np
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
    env.setdefault("PYTHONIOENCODING", "utf-8")  # 子进程输出统一为 UTF-8，避免 GBK 乱码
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


def _make_event(event_type="intrusion", track_ids=None, timestamp=100.0, bbox=(10, 10, 50, 50),
                region=None, confidence=0.9, description="测试事件"):
    from events.event_types import Event
    return Event(
        event_type=event_type,
        timestamp=timestamp,
        track_ids=track_ids if track_ids is not None else [1],
        confidence=confidence,
        description=description,
        bbox=bbox,
        region=region,
    )


def _make_config(tmp_path, cooldown=None, grid=50):
    from pathlib import Path
    base = Path(tmp_path)
    cfg = {
        "output_dir": str(base / "alerts"),
        "screenshots_subdir": "screenshots",
        "records_subdir": "records",
        "severity": {
            "violation_object": "high", "line_crossing": "medium",
            "intrusion": "high", "loitering": "low", "gathering": "high",
        },
        "default_severity": "medium",
        "cooldown_seconds": {
            "violation_object": 10, "line_crossing": 10, "intrusion": 15,
            "loitering": 30, "gathering": 20,
        },
        "default_cooldown_seconds": 10,
        "spatial_grid_px": grid,
        "max_queue_size": 100,
        "max_alerts": 1000,
    }
    if cooldown is not None:
        cfg["cooldown_seconds"] = {k: cooldown for k in cfg["cooldown_seconds"]}
        cfg["default_cooldown_seconds"] = cooldown
    return cfg


def _frame(w=640, h=480):
    return np.zeros((h, w, 3), dtype=np.uint8)


# =====================================================================
# Event -> Alert 转换
# =====================================================================

def test_alert_from_event_all_five_types():
    """五类 Event 均能转换为 Alert，字段与唯一 ID 正确，JSON 可序列化。"""
    from alerting.alert import Alert

    cases = {
        "violation_object": _make_event("violation_object", [1], bbox=(10, 10, 50, 50)),
        "line_crossing": _make_event("line_crossing", [2], bbox=(20, 20, 60, 60),
                                     region=[(0, 100), (100, 100)]),
        "intrusion": _make_event("intrusion", [3]),
        "loitering": _make_event("loitering", [4]),
        "gathering": _make_event("gathering", [1, 2, 3]),
    }
    ids = set()
    for etype, ev in cases.items():
        alert = Alert.from_event(ev, severity="medium")
        assert alert.event_type == etype
        assert alert.track_ids == ev.track_ids
        assert alert.confidence == pytest.approx(0.9)
        assert alert.description == "测试事件"
        assert alert.status == "open"
        ids.add(alert.alert_id)
        # JSON 序列化与反序列化
        data = alert.to_dict()
        json.dumps(data)  # 不抛异常即可
        restored = Alert.from_dict(data)
        assert restored.alert_id == alert.alert_id
        assert restored.event_type == etype
        assert restored.bbox == alert.bbox
        assert restored.region == alert.region
    assert len(ids) == 5, "alert_id 应唯一"


def test_alert_missing_fields_handled():
    """缺失字段（bbox/region/confidence）应合理处理，不伪造。"""
    from alerting.alert import Alert
    ev = _make_event("intrusion", [1], bbox=None, region=None, confidence=0.0)
    alert = Alert.from_event(ev, severity="high")
    assert alert.bbox is None
    assert alert.region is None
    assert alert.screenshot_path is None
    data = alert.to_dict()
    assert data["bbox"] is None and data["region"] is None


# =====================================================================
# 去重与冷却
# =====================================================================

def test_deduplicator_same_event_not_repeated():
    """相同事件（同类型 + 同 Track ID + 同位置）在冷却期内不重复生成。"""
    from alerting.deduplicator import AlertDeduplicator
    dedup = AlertDeduplicator(cooldowns={"intrusion": 10.0}, default_cooldown=10.0, spatial_grid_px=50)

    ev1 = _make_event("intrusion", [1], timestamp=100.0, bbox=(10, 10, 50, 50))
    ev2 = _make_event("intrusion", [1], timestamp=101.0, bbox=(11, 11, 51, 51))
    assert dedup.should_create(ev1, ev1.timestamp) is True
    assert dedup.should_create(ev2, ev2.timestamp) is False


def test_deduplicator_different_track_and_type_not_merged():
    """不同 Track ID、不同事件类型不应被错误合并。"""
    from alerting.deduplicator import AlertDeduplicator
    dedup = AlertDeduplicator(cooldowns={"intrusion": 10.0}, default_cooldown=10.0, spatial_grid_px=50)

    ev_a = _make_event("intrusion", [1], timestamp=100.0, bbox=(10, 10, 50, 50))
    ev_b = _make_event("intrusion", [2], timestamp=100.0, bbox=(10, 10, 50, 50))  # 不同 Track
    ev_c = _make_event("line_crossing", [1], timestamp=100.0, bbox=(10, 10, 50, 50))  # 不同类型
    assert dedup.should_create(ev_a, 100.0) is True
    assert dedup.should_create(ev_b, 100.0) is True
    assert dedup.should_create(ev_c, 100.0) is True


def test_deduplicator_cooldown_expiry_recreates():
    """冷却结束后允许重新触发。"""
    from alerting.deduplicator import AlertDeduplicator
    dedup = AlertDeduplicator(cooldowns={"intrusion": 5.0}, default_cooldown=5.0, spatial_grid_px=50)

    ev1 = _make_event("intrusion", [1], timestamp=100.0)
    ev2 = _make_event("intrusion", [1], timestamp=106.0)  # 超过 5s 冷却
    assert dedup.should_create(ev1, 100.0) is True
    assert dedup.should_create(ev2, 106.0) is True


def test_deduplicator_gathering_track_combination():
    """聚集事件：多个 Track ID 组合参与去重判断，成员变化视为不同群体。"""
    from alerting.deduplicator import AlertDeduplicator
    dedup = AlertDeduplicator(cooldowns={"gathering": 10.0}, default_cooldown=10.0, spatial_grid_px=50)

    g1 = _make_event("gathering", [1, 2, 3], timestamp=100.0)
    g2 = _make_event("gathering", [1, 2, 3], timestamp=101.0)  # 同群体
    g3 = _make_event("gathering", [1, 2], timestamp=101.0)     # 成员变化
    assert dedup.should_create(g1, 100.0) is True
    assert dedup.should_create(g2, 101.0) is False
    assert dedup.should_create(g3, 101.0) is True


def test_deduplicator_spatial_distinction():
    """空间位置不同（不同网格）的同类事件不合并。"""
    from alerting.deduplicator import AlertDeduplicator
    dedup = AlertDeduplicator(cooldowns={"intrusion": 10.0}, default_cooldown=10.0, spatial_grid_px=50)

    near = _make_event("intrusion", [1], timestamp=100.0, bbox=(10, 10, 50, 50))
    far = _make_event("intrusion", [1], timestamp=100.0, bbox=(300, 300, 340, 340))
    assert dedup.should_create(near, 100.0) is True
    assert dedup.should_create(far, 100.0) is True


#hxy20040924新增部分
def test_deduplicator_allows_event_at_exact_cooldown_boundary():
    """恰好达到冷却时间时，应允许再次创建告警。"""
    from alerting.deduplicator import AlertDeduplicator

    dedup = AlertDeduplicator(
        cooldowns={"intrusion": 10.0},
        default_cooldown=10.0,
        spatial_grid_px=50
    )

    ev = _make_event("intrusion", [1], timestamp=100.0)

    assert dedup.should_create(ev, 100.0) is True
    assert dedup.should_create(ev, 105.0) is False
    assert dedup.should_create(ev, 115.0) is True



# =====================================================================
# 截图与持久化（AlertManager）
# =====================================================================

def test_alert_manager_submit_dedup_screenshot_persist(tmp_path):
    """AlertManager：提交、去重计数、截图、JSON 记录。"""
    from alerting.system import AlertManager

    cfg = _make_config(tmp_path, cooldown=10.0)
    mgr = AlertManager(config=cfg)
    try:
        ev = _make_event("intrusion", [1], timestamp=100.0)
        a1 = mgr.submit_event(ev, _frame())
        assert a1 is not None

        # 同事件（冷却期内）被去重
        ev2 = _make_event("intrusion", [1], timestamp=100.5)
        a2 = mgr.submit_event(ev2, _frame())
        assert a2 is None

        mgr.shutdown()

        stats = mgr.get_stats()
        assert stats["counters"]["created"] == 1
        assert stats["counters"]["deduplicated"] == 1
        assert stats["alerts"]["total"] == 1

        # 截图真实存在，尺寸正确
        assert a1.screenshot_path is not None
        assert os.path.exists(a1.screenshot_path)
        img = cv2.imread(a1.screenshot_path)
        assert img is not None and img.shape[:2] == (480, 640)

        # JSON 记录存在且可读
        record = Path(cfg["output_dir"]) / "records" / f"{a1.alert_id}.json"
        assert record.exists()
        with open(record, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["alert_id"] == a1.alert_id
        assert data["screenshot_path"] == a1.screenshot_path
    finally:
        mgr.shutdown()


def test_screenshot_not_repeated_for_same_alert(tmp_path):
    """同一条告警只保存一次截图。"""
    from alerting.system import AlertManager

    cfg = _make_config(tmp_path)
    mgr = AlertManager(config=cfg)
    try:
        ev = _make_event("violation_object", [1], timestamp=200.0)
        a = mgr.submit_event(ev, _frame())
        assert a is not None
        mgr.flush()
        mgr.shutdown()

        screenshots_dir = Path(cfg["output_dir"]) / "screenshots"
        files = list(screenshots_dir.glob(f"{a.alert_id}*"))
        assert len(files) == 1
    finally:
        mgr.shutdown()


def test_persistence_reload_and_queries(tmp_path):
    """持久化：重启后读取历史记录、条件查询、状态更新。"""
    from alerting.store import AlertStore
    from alerting.alert import Alert

    records_dir = Path(tmp_path) / "records"
    store = AlertStore(str(records_dir))

    alerts = [
        Alert.from_event(_make_event("intrusion", [1], timestamp=100.0), "high"),
        Alert.from_event(_make_event("line_crossing", [2], timestamp=200.0), "medium"),
        Alert.from_event(_make_event("intrusion", [1], timestamp=300.0), "high"),
    ]
    for a in alerts:
        store.add(a)
        store.persist(a)

    # 重启：新建 store 实例从磁盘恢复
    store2 = AlertStore(str(records_dir))
    assert len(store2) == 3

    # 按类型查询
    intrusion = store2.list(event_type="intrusion")
    assert len(intrusion) == 2
    # 按 Track ID 查询
    t1 = store2.list(track_id=1)
    assert len(t1) == 2
    # 按时间范围查询
    ranged = store2.list(start=150.0, end=250.0)
    assert [a.event_type for a in ranged] == ["line_crossing"]

    # 更新状态
    aid = alerts[0].alert_id
    assert store2.update_status(aid, "acknowledged") is True
    assert store2.get(aid).status == "acknowledged"
    # 非法状态返回 False
    assert store2.update_status(aid, "bogus") is False

    # 统计
    stats = store2.stats()
    assert stats["total"] == 3
    assert stats["by_event_type"]["intrusion"] == 2


# =====================================================================
# Flask Web API
# =====================================================================

def test_web_api(tmp_path):
    """告警 Web API：列表、详情、统计、状态更新、截图访问、异常处理。"""
    from flask import Flask
    from alerting.system import AlertManager
    from alerting.web import create_alert_blueprint

    cfg = _make_config(tmp_path, cooldown=0.0)  # 冷却 0 便于多告警
    mgr = AlertManager(config=cfg)
    try:
        app = Flask(__name__)
        app.register_blueprint(create_alert_blueprint(mgr))
        client = app.test_client()

        # 无记录时返回空列表
        r = client.get("/api/alerts")
        assert r.status_code == 200
        assert r.get_json()["alerts"] == []

        # 提交告警
        ev = _make_event("intrusion", [1], timestamp=100.0)
        a = mgr.submit_event(ev, _frame())
        mgr.flush()

        # 列表
        r = client.get("/api/alerts")
        data = r.get_json()
        assert data["total"] == 1
        assert data["alerts"][0]["alert_id"] == a.alert_id

        # 详情
        r = client.get(f"/api/alerts/{a.alert_id}")
        assert r.status_code == 200
        assert r.get_json()["event_type"] == "intrusion"

        # 统计
        r = client.get("/api/alerts/stats")
        assert r.status_code == 200
        assert r.get_json()["alerts"]["total"] == 1

        # 状态更新
        r = client.post(f"/api/alerts/{a.alert_id}/status", json={"status": "resolved"})
        assert r.status_code == 200
        assert r.get_json()["status"] == "resolved"

        # 截图访问
        r = client.get(f"/api/alerts/{a.alert_id}/screenshot")
        assert r.status_code == 200
        assert r.mimetype == "image/jpeg"

        # 无效 ID → 404
        assert client.get("/api/alerts/alert_nonexistent").status_code == 404
        assert client.get("/api/alerts/alert_nonexistent/screenshot").status_code == 404
        assert client.post("/api/alerts/alert_nonexistent/status", json={"status": "open"}).status_code == 404
        # 缺 status 字段 → 400
        assert client.post(f"/api/alerts/{a.alert_id}/status", json={}).status_code == 400

        # limit 只截断返回列表，total 必须是真实总数
        # 回归：首页“事件告警数”曾用列表长度，超过 10 条后数字不再增长
        for i in range(2, 13):
            mgr.submit_event(_make_event("intrusion", [i], timestamp=100.0 + i), _frame())
        mgr.flush()
        data = client.get("/api/alerts?limit=10").get_json()
        assert len(data["alerts"]) == 10
        assert data["total"] == 12
    finally:
        mgr.shutdown()


# =====================================================================
# 主程序集成（子进程）
# =====================================================================

def test_main_program_wires_alert_system(tmp_path):
    """主程序实际初始化并调用 AlertSystem。"""
    code = f"""
    import json, os, sys, cv2, numpy as np, yaml
    sys.path.insert(0, r"{SRC_DIR}")
    from all_in_one_system import AllInOneSystem, parse_args

    # 写一份隔离的临时告警配置（避免污染共享 output/alerts）
    alert_cfg = {{
        "output_dir": os.path.join(r"{tmp_path}", "alerts"),
        "screenshots_subdir": "screenshots",
        "records_subdir": "records",
        "severity": {{"violation_object": "high"}},
        "default_severity": "medium",
        "cooldown_seconds": {{"violation_object": 10}},
        "default_cooldown_seconds": 10,
        "spatial_grid_px": 50,
        "max_queue_size": 100,
        "max_alerts": 1000,
    }}
    cfg_path = os.path.join(r"{tmp_path}", "alert_config.yaml")
    with open(cfg_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(alert_cfg, f, allow_unicode=True)

    args = parse_args([
        "--enable_tracking", "--track_device", "cpu",
        "--output", r"{tmp_path}",
        "--alert_config", cfg_path,
    ])
    system = AllInOneSystem(args)
    assert system.alert_manager is not None, "AlertManager 未初始化"

    from events.event_types import Event
    ev = Event(event_type="violation_object", timestamp=100.0, track_ids=[7],
               confidence=0.8, description="检测到违规物品 knife",
               bbox=(100, 100, 200, 200))
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    alert = system.alert_manager.submit_event(ev, frame)
    system.alert_manager.flush()

    stats = system.alert_manager.get_stats()
    print(json.dumps({{
        "manager_enabled": True,
        "created": stats["counters"]["created"],
        "total": stats["alerts"]["total"],
        "has_screenshot": bool(alert.screenshot_path) if alert else False,
        "screenshot_exists": (alert.screenshot_path is not None and
                              os.path.exists(alert.screenshot_path)) if alert else False,
        "alert_event_type": alert.event_type if alert else None,
    }}))
    system.alert_manager.shutdown()
    """
    proc = _run_py(code, timeout=300)
    if proc.stderr:
        print("STDERR:\n", proc.stderr[-2000:])
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    assert data["manager_enabled"] is True
    assert data["created"] == 1
    assert data["total"] == 1
    assert data["has_screenshot"] is True
    assert data["screenshot_exists"] is True
    assert data["alert_event_type"] == "violation_object"


# =====================================================================
# 真实端到端（子进程，GPU）
# =====================================================================

def test_real_yolo_bytetrack_event_engine_alert_system(real_person_video_path, yolov8n_path, tmp_path):
    """真实 YOLO + ByteTrack + EventEngine + AlertSystem 端到端。"""
    code = f"""
    import cv2, json, os, sys
    sys.path.insert(0, r"{SRC_DIR}")
    from detection.detection_pipeline import DetectionPipeline
    from events.event_engine import EventEngine
    from alerting.system import AlertManager

    event_config = {{
        "violation_object": {{"enabled": False}},
        "line_crossing": {{"enabled": True, "line": [[320, 0], [320, 360]],
                           "direction": "both", "target_classes": ["person"],
                           "min_confidence": 0.4, "cooldown_seconds": 1.0}},
        "intrusion": {{"enabled": False}},
        "loitering": {{"enabled": False}},
        "gathering": {{"enabled": False}},
    }}
    alert_config = {{
        "output_dir": r"{tmp_path}" + "\\\\alerts",
        "screenshots_subdir": "screenshots",
        "records_subdir": "records",
        "severity": {{"line_crossing": "medium"}},
        "default_severity": "medium",
        "cooldown_seconds": {{"line_crossing": 1.0}},
        "default_cooldown_seconds": 1.0,
        "spatial_grid_px": 50,
        "max_queue_size": 100,
        "max_alerts": 1000,
    }}

    engine = EventEngine(config=event_config)
    mgr = AlertManager(config=alert_config)
    pipe = DetectionPipeline(model_path=r"{yolov8n_path}", device=0, conf=0.4)

    cap = cv2.VideoCapture(r"{real_person_video_path}")
    seen_ids = set()
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        dets = pipe.process_frame(frame, timestamp=i / 25.0)
        seen_ids.update(d.track_id for d in dets if d.track_id is not None)
        evs = engine.process_frame(dets, pipe.history, i / 25.0, (frame.shape[1], frame.shape[0]))
        for ev in evs:
            mgr.submit_event(ev, frame)
        i += 1
    cap.release()
    mgr.shutdown()

    alerts = mgr.list_alerts()
    stats = mgr.get_stats()
    screenshots = [a.screenshot_path for a in alerts if a.screenshot_path]
    records = []
    rec_dir = r"{tmp_path}" + "\\\\alerts\\\\records"
    if os.path.isdir(rec_dir):
        records = [f for f in os.listdir(rec_dir) if f.endswith('.json')]

    print(json.dumps({{
        "track_ids_seen": sorted(seen_ids),
        "created": stats["counters"]["created"],
        "deduplicated": stats["counters"]["deduplicated"],
        "total": stats["alerts"]["total"],
        "event_types": sorted({{a.event_type for a in alerts}}),
        "screenshot_count": len([s for s in screenshots if os.path.exists(s)]),
        "record_count": len(records),
        "screenshot_ok": stats["counters"]["screenshot_saved"],
        "persist_ok": stats["counters"]["persist_saved"],
    }}))
    """
    proc = _run_py(code, env=_gpu_env())
    print("E2E STDOUT:\n", proc.stdout)
    if proc.stderr:
        print("E2E STDERR:\n", proc.stderr[-1500:])
    assert proc.returncode == 0, f"E2E 失败:\n{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    assert {1, 2}.issubset(set(data["track_ids_seen"])), f"未跟踪到两个人物: {data['track_ids_seen']}"
    assert data["created"] >= 1, f"未生成告警: {data}"
    assert data["total"] >= 1
    assert "line_crossing" in data["event_types"], f"未产生越线告警: {data}"
    assert data["screenshot_ok"] >= 1, "截图未成功保存"
    assert data["persist_ok"] >= 1, "记录未成功持久化"
    assert data["screenshot_count"] == data["screenshot_ok"], "截图文件与统计不一致"
    assert data["record_count"] >= 1, "无 JSON 记录文件"
