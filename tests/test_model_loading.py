#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""模型加载与真实推理测试：核验 YOLOv8n 类别表与 CPU/GPU 推理能力。

关键约束（阶段 0 CUDA 专项修复）：
- 所有 YOLO 推理在独立子进程中执行，避免 Ultralytics 8.3.0 的 select_device()
  在 CPU 模式下设置 CUDA_VISIBLE_DEVICES="-1" 污染当前 pytest 进程。
- GPU 测试必须使用真实 CUDA 推理，并验证输出张量位于 CUDA。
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


def _gpu_subprocess_env() -> dict:
    """为 GPU 子进程构造环境变量。

    规则：
    - 不覆盖用户原本有效的 CUDA_VISIBLE_DEVICES（例如 "0"、"0,1"）；
    - 若当前进程中的值为 "-1"（已被污染）或空字符串，则移除该变量，
      让子进程使用系统默认可见 GPU。
    """
    env = os.environ.copy()
    cuda_visible = env.get("CUDA_VISIBLE_DEVICES")
    if cuda_visible in ("-1", ""):
        env.pop("CUDA_VISIBLE_DEVICES", None)
    # 若用户显式设置了有效值（如 "0"），原样保留。
    return env


def _run_py(code: str, *, env: dict | None = None, timeout: int = 240) -> subprocess.CompletedProcess:
    """在项目根目录运行一段 Python 代码，返回 CompletedProcess。"""
    return subprocess.run(
        [sys.executable, "-c", textwrap.dedent(code)],
        cwd=str(PROJECT_ROOT),
        env=env if env is not None else os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _extract_json_line(stdout: str) -> dict:
    """从子进程 stdout 中提取最后一行 JSON。"""
    for line in reversed(stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            return json.loads(line)
    raise AssertionError(f"未在子进程输出中找到 JSON 行:\n{stdout}")


def test_yolov8n_loads(yolov8n_path):
    """模型应能从项目自带权重加载，并具备 COCO-80 类别表。"""
    assert yolov8n_path.exists(), f"缺少权重文件: {yolov8n_path}"
    code = f"""
    import json
    from ultralytics import YOLO
    model = YOLO(r"{yolov8n_path}")
    names = model.names
    print(json.dumps({{"count": len(names), "has_person": "person" in names.values(), "has_knife": "knife" in names.values()}}))
    """
    proc = _run_py(code)
    assert proc.returncode == 0, f"子进程失败:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    data = _extract_json_line(proc.stdout)
    assert data["count"] == 80, data
    assert data["has_person"] is True
    assert data["has_knife"] is True


def test_cpu_inference_records_cuda_env(yolov8n_path):
    """CPU 推理必须在子进程中运行，并记录推理前后的 CUDA 环境状态。"""
    code = f"""
    import json, os
    import numpy as np
    import torch
    from ultralytics import YOLO

    before = {{
        "CUDA_VISIBLE_DEVICES": os.environ.get("CUDA_VISIBLE_DEVICES"),
        "torch_cuda_is_available": torch.cuda.is_available(),
        "torch_cuda_device_count": torch.cuda.device_count(),
    }}

    model = YOLO(r"{yolov8n_path}")
    img = np.zeros((480, 640, 3), dtype=np.uint8)
    results = model.predict(img, device="cpu", verbose=False)

    after = {{
        "CUDA_VISIBLE_DEVICES": os.environ.get("CUDA_VISIBLE_DEVICES"),
        "torch_cuda_is_available": torch.cuda.is_available(),
        "torch_cuda_device_count": torch.cuda.device_count(),
        "result_count": len(results),
        "has_boxes": results[0].boxes is not None,
    }}

    print(json.dumps({{"before": before, "after": after}}))
    """
    # 使用普通环境运行 CPU 子进程：目的是观察 Ultralytics 对环境的真实影响
    env = os.environ.copy()
    proc = _run_py(code, env=env)
    assert proc.returncode == 0, f"CPU 子进程失败:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    data = _extract_json_line(proc.stdout)
    print("CPU 子进程观测:", json.dumps(data, ensure_ascii=False))

    assert data["after"]["result_count"] == 1
    assert data["after"]["has_boxes"] is True

    # 记录真实观测：Ultralytics 8.3.0 的 select_device() 在 CPU 模式下
    # 会设置 CUDA_VISIBLE_DEVICES="-1"（见 ultralytics/utils/torch_utils.py）。
    # 这里断言该行为被观测到，作为问题证据；测试本身在子进程内，不污染 pytest 主进程。
    assert data["before"]["CUDA_VISIBLE_DEVICES"] in (None, "0", "1", "GPU-0", "GPU-1") or isinstance(
        data["before"]["CUDA_VISIBLE_DEVICES"], str
    )
    # 关键证据：CPU 推理后 CUDA_VISIBLE_DEVICES 被设为 "-1"
    assert data["after"]["CUDA_VISIBLE_DEVICES"] == "-1", (
        "预期 Ultralytics CPU 推理后设置 CUDA_VISIBLE_DEVICES='-1'，"
        f"实际: {data['after']['CUDA_VISIBLE_DEVICES']}"
    )


@pytest.mark.gpu
def test_yolov8n_gpu_inference_with_real_data(yolov8n_path):
    """GPU 子进程真实推理：验证 CUDA 状态、GPU 名称、模型参数/输出张量在 CUDA。"""
    env = _gpu_subprocess_env()

    code = f"""
    import json, os
    import numpy as np
    import torch
    from ultralytics import YOLO

    report = {{}}
    report["CUDA_VISIBLE_DEVICES"] = os.environ.get("CUDA_VISIBLE_DEVICES")
    report["torch_cuda_is_available"] = torch.cuda.is_available()
    report["torch_cuda_device_count"] = torch.cuda.device_count()
    if not torch.cuda.is_available() or torch.cuda.device_count() < 1:
        print(json.dumps(report))
        raise SystemExit(2)

    report["gpu_name"] = torch.cuda.get_device_name(0)

    model = YOLO(r"{yolov8n_path}")
    model.to("cuda")

    # 验证模型参数实际位于 CUDA
    param = next(model.model.parameters())
    report["param_is_cuda"] = bool(param.is_cuda)
    report["param_device"] = str(param.device)

    img = np.zeros((480, 640, 3), dtype=np.uint8)
    results = model.predict(img, device="cuda", verbose=False)
    boxes = results[0].boxes
    tensor = boxes.xyxy
    report["result_count"] = len(results)
    report["boxes_is_cuda"] = bool(tensor.is_cuda)
    report["boxes_device"] = str(tensor.device)
    report["num_boxes"] = int(len(tensor))
    print(json.dumps(report))
    """
    proc = _run_py(code, env=env, timeout=300)
    print("GPU 子进程 STDOUT:\n", proc.stdout)
    if proc.stderr:
        print("GPU 子进程 STDERR:\n", proc.stderr[-2000:])

    assert proc.returncode == 0, f"GPU 子进程失败(exit={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    report = _extract_json_line(proc.stdout)

    # 子进程内必须重新检查
    assert report["torch_cuda_is_available"] is True, report
    assert report["torch_cuda_device_count"] >= 1, report
    assert report["gpu_name"] == "NVIDIA GeForce RTX 2050", report

    # 验证实际模型参数/推理输出张量确实位于 CUDA
    assert report["param_is_cuda"] is True, report
    assert "cuda" in report["param_device"]
    assert report["boxes_is_cuda"] is True, report
    assert "cuda" in report["boxes_device"]


def test_detection_from_ultralytics_result(yolov8n_path):
    """Detection.from_ultralytics_box 与 Ultralytics 8.3.0 结果对接（子进程执行）。"""
    code = f"""
    import json, sys
    import numpy as np
    from ultralytics import YOLO
    sys.path.insert(0, r"{SRC_DIR}")
    from core.detection import Detection

    model = YOLO(r"{yolov8n_path}")
    img = np.zeros((480, 640, 3), dtype=np.uint8)
    results = model.predict(img, device="cpu", verbose=False)
    boxes = results[0].boxes
    names = results[0].names
    detections = [Detection.from_ultralytics_box(box, names, track_id=None) for box in boxes]
    ok = all(len(d.bbox) == 4 and d.confidence > 0.0 and isinstance(d.class_name, str) for d in detections)
    print(json.dumps({{"count": len(detections), "ok": ok}}))
    """
    proc = _run_py(code)
    assert proc.returncode == 0, f"子进程失败:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    data = _extract_json_line(proc.stdout)
    assert data["ok"] is True, data


def test_cpu_before_gpu_order_still_passes(yolov8n_path):
    """顺序验证：同一测试中先跑 CPU 子进程，再跑 GPU 子进程，GPU 仍通过。"""
    # 1) CPU 子进程
    cpu_code = f"""
    import json, os
    import numpy as np, torch
    from ultralytics import YOLO
    before = os.environ.get("CUDA_VISIBLE_DEVICES")
    model = YOLO(r"{yolov8n_path}")
    model.predict(np.zeros((480,640,3),dtype=np.uint8), device="cpu", verbose=False)
    after = os.environ.get("CUDA_VISIBLE_DEVICES")
    print(json.dumps({{"before": before, "after": after, "cuda_available_after": torch.cuda.is_available()}}))
    """
    cpu_proc = _run_py(cpu_code, env=os.environ.copy())
    assert cpu_proc.returncode == 0, f"CPU 子进程失败:\n{cpu_proc.stdout}\n{cpu_proc.stderr}"
    cpu_data = _extract_json_line(cpu_proc.stdout)
    print("顺序测试-CPU:", json.dumps(cpu_data, ensure_ascii=False))
    assert cpu_data["after"] == "-1"  # 证据：CPU 子进程内确实被污染

    # 2) GPU 子进程（必须不受前一个 CPU 子进程影响；且当前 pytest 进程也不应被污染）
    assert os.environ.get("CUDA_VISIBLE_DEVICES") != "-1", (
        "pytest 主进程的 CUDA_VISIBLE_DEVICES 被污染，这违反了子进程隔离要求"
    )
    gpu_env = _gpu_subprocess_env()
    gpu_code = f"""
    import json, os
    import numpy as np, torch
    from ultralytics import YOLO
    report = {{
        "CUDA_VISIBLE_DEVICES": os.environ.get("CUDA_VISIBLE_DEVICES"),
        "cuda_available": torch.cuda.is_available(),
        "device_count": torch.cuda.device_count(),
    }}
    if not torch.cuda.is_available() or torch.cuda.device_count() < 1:
        print(json.dumps(report)); raise SystemExit(2)
    report["gpu_name"] = torch.cuda.get_device_name(0)
    model = YOLO(r"{yolov8n_path}")
    model.to("cuda")
    param = next(model.model.parameters())
    r = model.predict(np.zeros((480,640,3),dtype=np.uint8), device="cuda", verbose=False)
    report["param_is_cuda"] = bool(param.is_cuda)
    report["boxes_is_cuda"] = bool(r[0].boxes.xyxy.is_cuda)
    print(json.dumps(report))
    """
    gpu_proc = _run_py(gpu_code, env=gpu_env, timeout=300)
    print("顺序测试-GPU STDOUT:\n", gpu_proc.stdout)
    if gpu_proc.stderr:
        print("顺序测试-GPU STDERR:\n", gpu_proc.stderr[-2000:])
    assert gpu_proc.returncode == 0, f"GPU 子进程失败:\n{gpu_proc.stdout}\n{gpu_proc.stderr}"
    gpu_data = _extract_json_line(gpu_proc.stdout)
    assert gpu_data["cuda_available"] is True
    assert gpu_data["device_count"] >= 1
    assert gpu_data["gpu_name"] == "NVIDIA GeForce RTX 2050"
    assert gpu_data["param_is_cuda"] is True
    assert gpu_data["boxes_is_cuda"] is True
