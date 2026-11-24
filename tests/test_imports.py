#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""基础导入测试：验证阶段 0 修复后的关键模块可被正常导入。"""

import importlib


def test_core_detection_import():
    """统一 Detection 数据结构应可导入，并包含要求的字段。"""
    module = importlib.import_module("core.detection")
    detection = module.Detection(
        bbox=(10.0, 20.0, 30.0, 40.0),
        class_name="person",
        confidence=0.9,
        track_id=1,
    )
    assert detection.center == (20.0, 30.0)
    assert detection.track_id == 1
    assert detection.bbox_int == (10, 20, 30, 40)


def test_main_pipeline_modules_import():
    """当前主程序使用的模块仍需保持可导入（回归保护）。"""
    importlib.import_module("models.motion.motion_manager")
    importlib.import_module("danger_recognizer")


def test_alert_package_import():
    """阶段 3 需要复用的告警包应可整包导入（阶段 0 已修复路径）。"""
    alert_pkg = importlib.import_module("models.alert")
    assert hasattr(alert_pkg, "AlertSystem")
    assert hasattr(alert_pkg, "AlertEventStore")
    assert hasattr(alert_pkg, "AlertNotifier")


def test_trajectory_package_import():
    """阶段 2 需要复用的轨迹包应可整包导入（阶段 0 已修复路径）。"""
    traj_pkg = importlib.import_module("models.trajectory")
    assert hasattr(traj_pkg, "ObjectTrajectory")
    assert hasattr(traj_pkg, "TrajectoryManager")
    assert hasattr(traj_pkg, "InteractionDetector")


def test_event_rules_config_exists_and_parses():
    """五类事件配置文件应存在且可被 YAML 解析，阶段 0 仅验证结构。"""
    from pathlib import Path
    import yaml

    config_path = Path("src/config/event_rules.yaml")
    assert config_path.exists(), "缺少 event_rules.yaml"

    with config_path.open("r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    for key in ["global", "violation_object", "line_crossing",
                "intrusion", "loitering", "gathering"]:
        assert key in config, f"配置缺少 {key} 段"
