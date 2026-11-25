#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""完整 CLI 端到端测试。

与 tests/test_performance.py 中直接调用组件的测试不同，这里真正启动
``python -m all_in_one_system``：采集线程 → 处理线程 → YOLOv8n + ByteTrack
→ 事件规则 → 告警落盘，验证命令行参数、线程收尾与性能报告都能跑通。

使用 CPU 推理以适配无 GPU 环境；帧数刻意限制在 20 帧以内。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


ALERT_CONFIG = """version: 1
output_dir: {output_dir}
screenshots_subdir: screenshots
records_subdir: records
severity:
  violation_object: high
  line_crossing: medium
  intrusion: high
  loitering: low
  gathering: high
default_severity: medium
cooldown_seconds:
  violation_object: 10
  line_crossing: 10
  intrusion: 15
  loitering: 30
  gathering: 20
default_cooldown_seconds: 10
spatial_grid_px: 50
max_queue_size: 20
max_alerts: 100
"""


def test_web_template_dir_resolves_and_renders():
    """首页模板必须按项目根目录解析，否则 Flask 会 500（TemplateNotFound）。"""
    from flask import Flask, render_template

    from all_in_one_system import resolve_template_dir

    template_dir = Path(resolve_template_dir())
    assert (template_dir / "index.html").is_file()

    app = Flask("web_template_test", template_folder=str(template_dir))

    @app.route("/video_feed")
    def video_feed():  # pragma: no cover - 仅用于 url_for
        return ""

    with app.test_request_context("/"):
        html = render_template("index.html")

    assert 'src="/video_feed"' in html
    assert "isFileProtocol" in html


def test_cli_headless_runs_full_pipeline(project_root: Path, real_person_video_path: Path, tmp_path: Path):
    output_dir = tmp_path / "run"
    alert_cfg = tmp_path / "alert_config.yaml"
    alert_cfg.write_text(ALERT_CONFIG.format(output_dir=(tmp_path / "alerts").as_posix()), encoding="utf-8")

    env = os.environ.copy()
    env["PYTHONPATH"] = str(project_root / "src")

    cmd = [
        sys.executable, "-m", "all_in_one_system",
        "--source", str(real_person_video_path),
        "--width", "640", "--height", "360",
        "--process_every", "1",
        "--process_scale", "0.8",
        "--max_frames", "20",
        "--max_fps", "2",
        "--enable_tracking",
        "--track_device", "cpu",
        "--enable_events",
        "--event_rules", "src/config/event_rules.yaml",
        "--alert_config", str(alert_cfg),
        "--headless",
        "--output", str(output_dir),
    ]
    completed = subprocess.run(
        cmd,
        cwd=str(project_root),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=600,
    )
    text = completed.stdout.decode("utf-8", errors="replace")
    assert completed.returncode == 0, text[-3000:]

    perf_path = output_dir / "performance.json"
    assert perf_path.exists(), text[-3000:]
    perf = json.loads(perf_path.read_text(encoding="utf-8"))

    assert perf["frames_captured"] >= 20
    assert perf["frames_processed"] >= 10
    # process_scale < 1 时历史上会因 numpy 真值判断崩溃，这里确保处理线程真的跑完
    assert perf["frames_dropped"] <= perf["frames_captured"]

    records_dir = tmp_path / "alerts" / "records"
    assert records_dir.is_dir()
    assert perf["end_to_end_fps"] >= 0
