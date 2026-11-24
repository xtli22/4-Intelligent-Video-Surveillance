#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""阶段 1：YOLOv8n + ByteTrack 多目标跟踪测试。

所有真实推理都在独立子进程中执行，避免 Ultralytics 8.3.0 在 CPU 模式下
设置 CUDA_VISIBLE_DEVICES="-1" 污染 pytest 主进程（阶段 0 已确认的问题）。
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

TRACKING_TIMEOUT = 600


def _gpu_env() -> dict:
    """构造 GPU 子进程环境：不复用被污染的 CUDA_VISIBLE_DEVICES。"""
    env = os.environ.copy()
    if env.get("CUDA_VISIBLE_DEVICES") in ("-1", ""):
        env.pop("CUDA_VISIBLE_DEVICES", None)
    return env


def _run_py(code: str, *, env: dict | None = None, timeout: int = TRACKING_TIMEOUT) -> subprocess.CompletedProcess:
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


def test_tracking_modules_import():
    """跟踪模块、检测流水线与轨迹历史模块可正常导入。"""
    from tracking.byte_tracker import ByteTrackerWrapper, resolve_tracking_device
    from tracking.track_history import TrackHistory, TrackHistoryManager, TrackPoint
    from detection.detection_pipeline import DetectionPipeline, parse_classes

    assert ByteTrackerWrapper is not None
    assert DetectionPipeline is not None
    assert TrackHistoryManager is not None
    assert TrackPoint is not None
    assert TrackHistory is not None
    assert resolve_tracking_device("cpu") == "cpu"
    assert parse_classes("person, knife,3") == ["person", "knife", "3"]
    assert parse_classes("") is None


def test_yolo_model_loads(yolov8n_path):
    """YOLO 模型可加载，且具备 COCO-80 类别表。"""
    code = f"""
    import json
    from ultralytics import YOLO
    model = YOLO(r"{yolov8n_path}")
    print(json.dumps({{"classes": len(model.names), "has_person": "person" in model.names.values()}}))
    """
    proc = _run_py(code)
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)
    assert data["classes"] == 80
    assert data["has_person"] is True


@pytest.mark.gpu
def test_model_track_gpu_real(real_person_video_path, yolov8n_path):
    """model.track() 在 GPU 上真实运行，输出带 Track ID。

    说明（Ultralytics 8.3.0 实测行为）：track 模式下 ByteTrack 在 CPU 上完成
    数据关联，返回的 Results.boxes 会被复制到 CPU；因此这里通过
    model/predictor 的设备、参数位置、GPU 显存分配以及一次 predict 输出张量
    来验证推理确实发生在 CUDA，而不是仅检查 torch.cuda.is_available()。
    """
    code = f"""
    import cv2, json
    import torch
    from ultralytics import YOLO

    cap = cv2.VideoCapture(r"{real_person_video_path}")
    frames = []
    while len(frames) < 8:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    assert frames, "无法读取真实人物测试视频"

    model = YOLO(r"{yolov8n_path}")
    model.to("cuda")
    param = next(model.model.parameters())

    # 先执行普通 predict，验证检测输出张量位于 CUDA
    # （track 模式下 ByteTrack 会把结果复制到 CPU，故 predict 需在 track 之前执行）
    pred = model.predict(frames[0], device=0, verbose=False)[0]

    torch.cuda.reset_peak_memory_stats()
    alloc_before = torch.cuda.memory_allocated()

    frames_out = []
    for frame in frames:
        result = model.track(frame, persist=True, tracker="bytetrack.yaml",
                             device=0, conf=0.4, verbose=False)[0]
        ids = [] if result.boxes.id is None else [int(v) for v in result.boxes.id.tolist()]
        frames_out.append({{
            "ids": ids,
            "num_boxes": len(result.boxes),
            "classes": [result.names[int(c)] for c in result.boxes.cls.tolist()],
        }})

    alloc_delta_mb = (torch.cuda.memory_allocated() - alloc_before) / (1024 ** 2)
    peak_mb = torch.cuda.max_memory_allocated() / (1024 ** 2)

    print(json.dumps({{
        "cuda_available": torch.cuda.is_available(),
        "device_count": torch.cuda.device_count(),
        "gpu_name": torch.cuda.get_device_name(0),
        "param_is_cuda": bool(param.is_cuda),
        "param_device": str(param.device),
        "model_device": str(model.device),
        "predictor_device": str(model.predictor.device),
        "alloc_delta_mb": alloc_delta_mb,
        "peak_mb": peak_mb,
        "predict_boxes_is_cuda": bool(pred.boxes.xyxy.is_cuda),
        "predict_boxes_device": str(pred.boxes.xyxy.device),
        "frames": frames_out,
    }}))
    """
    proc = _run_py(code, env=_gpu_env())
    print("model.track GPU STDOUT:\n", proc.stdout)
    if proc.stderr:
        print("STDERR:\n", proc.stderr[-1500:])
    assert proc.returncode == 0, f"GPU 跟踪子进程失败:\n{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    assert data["cuda_available"] is True
    assert data["device_count"] >= 1
    assert data["gpu_name"] == "NVIDIA GeForce RTX 2050"
    assert data["param_is_cuda"] is True
    assert data["param_device"].startswith("cuda")
    assert data["model_device"].startswith("cuda")
    assert data["predictor_device"].startswith("cuda")
    assert data["peak_mb"] > 0, "GPU 推理期间没有检测到 CUDA 显存使用"
    assert data["predict_boxes_is_cuda"] is True, "检测输出张量不在 CUDA"
    assert data["predict_boxes_device"].startswith("cuda")
    assert any(f["ids"] for f in data["frames"]), "所有帧都没有 Track ID"
    assert max(len(f["ids"]) for f in data["frames"]) >= 2, "未检测到多目标"


def test_cpu_fallback_tracking(real_person_video_path, yolov8n_path):
    """设备设为 cpu 时，跟踪仍可运行（CPU 回退能力）。"""
    code = f"""
    import cv2, json, sys
    sys.path.insert(0, r"{SRC_DIR}")
    from detection.detection_pipeline import DetectionPipeline

    cap = cv2.VideoCapture(r"{real_person_video_path}")
    pipe = DetectionPipeline(model_path=r"{yolov8n_path}", device="cpu", conf=0.4)
    frames = []
    for i in range(5):
        ok, frame = cap.read()
        if not ok:
            break
        dets = pipe.process_frame(frame, timestamp=float(i))
        frames.append([{{"class": d.class_name, "track_id": d.track_id}} for d in dets])
    cap.release()
    print(json.dumps({{"device": pipe.get_stats()["device"], "frames": frames}}))
    """
    proc = _run_py(code)
    print("CPU 回退 STDOUT:\n", proc.stdout)
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)
    assert data["device"] == "cpu"
    assert any(f for f in data["frames"]), "CPU 回退未产生检测结果"
    assert any(d["track_id"] is not None for f in data["frames"] for d in f), "CPU 回退未分配 Track ID"


def test_pipeline_outputs_detection_objects(real_person_video_path, yolov8n_path):
    """流水线输出可转换为统一 Detection，并同步记录轨迹历史。"""
    code = f"""
    import cv2, json, sys
    sys.path.insert(0, r"{SRC_DIR}")
    from detection.detection_pipeline import DetectionPipeline

    cap = cv2.VideoCapture(r"{real_person_video_path}")
    pipe = DetectionPipeline(model_path=r"{yolov8n_path}", device=0, conf=0.4)
    out = []
    for i in range(5):
        ok, frame = cap.read()
        if not ok:
            break
        dets = pipe.process_frame(frame, timestamp=100.0 + i * 0.04)
        out.extend([d.to_dict() for d in dets])
    cap.release()

    first_id = next((d["track_id"] for d in out if d["track_id"] is not None), None)
    history = [] if first_id is None else [p.to_dict() for p in pipe.get_history(first_id)]
    print(json.dumps({{"detections": out, "history": history, "stats": pipe.get_stats()}}))
    """
    proc = _run_py(code)
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    assert data["detections"], "没有检测结果"
    tracked = [d for d in data["detections"] if d["track_id"] is not None]
    assert tracked, "没有任何目标获得 Track ID"
    for det in data["detections"]:
        assert len(det["bbox"]) == 4
        assert isinstance(det["class_name"], str)
        assert 0.0 <= det["confidence"] <= 1.0
        assert det["track_id"] is None or isinstance(det["track_id"], int)

    assert data["history"], "轨迹历史为空"
    timestamps = [p["timestamp"] for p in data["history"]]
    assert timestamps == sorted(timestamps), "轨迹时间戳未递增"
    for p in data["history"]:
        assert len(p["center"]) == 2
        assert len(p["bbox"]) == 4


def test_multi_target_distinct_track_ids(real_person_video_path, yolov8n_path):
    """真实视频中多个目标获得不同 Track ID。"""
    code = f"""
    import cv2, json, sys
    sys.path.insert(0, r"{SRC_DIR}")
    from detection.detection_pipeline import DetectionPipeline

    cap = cv2.VideoCapture(r"{real_person_video_path}")
    pipe = DetectionPipeline(model_path=r"{yolov8n_path}", device=0, conf=0.4)
    per_frame = []
    for i in range(20):
        ok, frame = cap.read()
        if not ok:
            break
        dets = pipe.process_frame(frame, timestamp=float(i))
        persons = [d.track_id for d in dets if d.class_name == "person" and d.track_id is not None]
        per_frame.append(persons)
    cap.release()

    max_simultaneous = max((len(set(p)) for p in per_frame), default=0)
    all_ids = sorted({{tid for p in per_frame for tid in p}})
    print(json.dumps({{"per_frame": per_frame, "max_simultaneous": max_simultaneous, "all_ids": all_ids}}))
    """
    proc = _run_py(code)
    print("多目标 ID STDOUT:\n", proc.stdout)
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    assert data["max_simultaneous"] >= 2, f"未验证到多目标同时跟踪: {data}"
    assert len(data["all_ids"]) >= 2


def test_track_id_continuity(real_person_video_path, yolov8n_path):
    """连续视频帧中同一目标保持合理稳定的 Track ID。"""
    code = f"""
    import cv2, json, sys
    sys.path.insert(0, r"{SRC_DIR}")
    from detection.detection_pipeline import DetectionPipeline

    cap = cv2.VideoCapture(r"{real_person_video_path}")
    pipe = DetectionPipeline(model_path=r"{yolov8n_path}", device=0, conf=0.4)
    per_frame = []
    for i in range(30):
        ok, frame = cap.read()
        if not ok:
            break
        dets = pipe.process_frame(frame, timestamp=float(i))
        per_frame.append(sorted({{d.track_id for d in dets if d.class_name == "person" and d.track_id is not None}}))
    cap.release()

    base = set(per_frame[0]) if per_frame else set()
    stable = sum(1 for ids in per_frame if set(ids) == base)
    history_points = len(pipe.get_history(next(iter(base)))) if base else 0
    print(json.dumps({{
        "per_frame": per_frame,
        "base_ids": sorted(base),
        "last_ids": per_frame[-1] if per_frame else [],
        "stable_frames": stable,
        "total_frames": len(per_frame),
        "continuity_ratio": stable / max(1, len(per_frame)),
        "history_points": history_points,
    }}))
    """
    proc = _run_py(code)
    print("ID 连续性 STDOUT:\n", proc.stdout)
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    assert len(data["base_ids"]) >= 2, f"首帧未出现多目标: {data}"
    assert data["continuity_ratio"] >= 0.8, f"ID 连续性不足: {data}"
    assert set(data["base_ids"]) == set(data["last_ids"]), f"首末帧 Track ID 不一致: {data}"
    assert data["history_points"] >= 25, f"轨迹历史点数不足: {data['history_points']}"


def test_short_occlusion_recovery(zidane_image_path, yolov8n_path):
    """真实人物被短暂人工遮挡后，跟踪 ID 能够恢复。

    说明：遮挡块由测试程序绘制，YOLO 与 ByteTrack 均为真实运行；
    本测试验证的是跟踪器在目标短暂消失后的 ID 恢复能力。
    """
    code = f"""
    import cv2, json, numpy as np
    from ultralytics import YOLO

    image = cv2.imread(r"{zidane_image_path}")
    h, w = image.shape[:2]
    model = YOLO(r"{yolov8n_path}")

    first = model.track(image, persist=True, tracker="bytetrack.yaml",
                        device=0, conf=0.4, verbose=False)[0]
    boxes = first.boxes.xyxy.tolist()
    ids = [int(v) for v in first.boxes.id.tolist()]
    right_idx = max(range(len(boxes)), key=lambda k: boxes[k][0])
    target_id = ids[right_idx]
    x1, y1, x2, y2 = [int(v) for v in boxes[right_idx]]

    canvas_w = w + 80
    seq = []
    for i in range(45):
        canvas = np.zeros((h, canvas_w, 3), dtype=np.uint8)
        shift = min(i * 2, 80)
        canvas[:, shift:shift + w] = image
        frame = canvas[:, :w].copy()
        # 第 10~29 帧完全遮挡右侧人物
        if 10 <= i < 30:
            cv2.rectangle(frame,
                          (max(0, x1 - shift + 5), max(0, y1 + 5)),
                          (min(w, x2 - shift - 5), min(h, y2 - 5)),
                          (0, 0, 0), -1)
        result = model.track(frame, persist=True, tracker="bytetrack.yaml",
                             device=0, conf=0.4, verbose=False)[0]
        cur = [] if result.boxes.id is None else [int(v) for v in result.boxes.id.tolist()]
        seq.append(cur)

    print(json.dumps({{
        "target_id": target_id,
        "before": seq[9],
        "during_middle": seq[20],
        "right_after": seq[30],
        "after": seq[-1],
        "seq": seq,
    }}))
    """
    proc = _run_py(code, env=_gpu_env())
    print("遮挡恢复 STDOUT:\n", proc.stdout)
    if proc.stderr:
        print("STDERR:\n", proc.stderr[-1500:])
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    target = data["target_id"]
    assert target in data["before"], f"遮挡前未跟踪到目标: {data}"
    assert target not in data["during_middle"], f"遮挡期间目标未消失: {data}"
    assert target in data["after"], f"遮挡结束后目标 ID 未恢复: {data}"


def test_track_history_records_correctly():
    """使用人工构造检测验证轨迹历史：坐标、时间戳、路径长度、TTL 清理。"""
    from core.detection import Detection
    from tracking.track_history import TrackHistoryManager

    manager = TrackHistoryManager(max_points_per_track=5, ttl_seconds=10.0)
    detections = [
        Detection(bbox=(8.0, 8.0, 12.0, 12.0), class_name="person", confidence=0.9, track_id=7),
        Detection(bbox=(11.0, 12.0, 15.0, 16.0), class_name="person", confidence=0.9, track_id=7),
        Detection(bbox=(11.0, 12.0, 15.0, 16.0), class_name="person", confidence=0.9, track_id=7),
        Detection(bbox=(0.0, 0.0, 1.0, 1.0), class_name="person", confidence=0.9, track_id=None),
    ]
    updated = manager.update(detections, timestamp=100.0)
    assert updated == {7}

    history = manager.get(7)
    assert history is not None
    assert len(history.positions) == 3
    assert history.centers == [(10.0, 10.0), (13.0, 14.0), (13.0, 14.0)]
    assert history.timestamps == [100.0, 100.0, 100.0]
    assert history.path_length() == pytest.approx(5.0)
    assert history.displacement() == pytest.approx(5.0)

    # max_points 生效
    for i in range(10):
        manager.update([Detection(bbox=(i, i, i + 1, i + 1), class_name="person",
                                  confidence=0.9, track_id=7)], timestamp=100.0 + i)
    assert len(manager.get(7).positions) <= 5

    # track_id 为 None 的目标不写入历史
    assert manager.get(999) is None

    # TTL 清理
    removed = manager.cleanup(now=1000.0)
    assert 7 in removed
    assert manager.get(7) is None


def test_main_program_wires_tracking(real_person_video_path, tmp_path):
    """主程序能够初始化跟踪流水线并通过 _detect_and_track 返回带 ID 的检测。"""
    code = f"""
    import cv2, json, sys
    sys.path.insert(0, r"{SRC_DIR}")
    from all_in_one_system import AllInOneSystem, parse_args

    args = parse_args([
        "--enable_ai", "--enable_tracking", "--track_device", "0",
        "--output", r"{tmp_path}", "--ai_confidence", "0.4",
    ])
    system = AllInOneSystem(args)

    cap = cv2.VideoCapture(r"{real_person_video_path}")
    ok, frame = cap.read()
    cap.release()
    assert ok, "无法读取测试帧"

    detections, legacy = system._detect_and_track(frame, timestamp=1.0, frame_scale=(1.0, 1.0))
    print(json.dumps({{
        "pipeline_enabled": system.detection_pipeline is not None,
        "same_model_object": system.ai_model is system.detection_pipeline.model if system.detection_pipeline else False,
        "detection_count": len(detections or []),
        "track_ids": [d.track_id for d in (detections or [])],
        "legacy": legacy,
    }}))
    """
    proc = _run_py(code, env=_gpu_env(), timeout=300)
    print("主程序集成 STDOUT:\n", proc.stdout)
    if proc.stderr:
        print("STDERR:\n", proc.stderr[-2000:])
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    data = _extract_json(proc.stdout)

    assert data["pipeline_enabled"] is True
    assert data["same_model_object"] is True, "主程序与流水线应复用同一 YOLO 实例"
    assert data["detection_count"] >= 1
    assert [tid for tid in data["track_ids"] if tid is not None], "主程序未收到 Track ID"
    assert data["legacy"], "未转换为旧版检测字典"
    for det in data["legacy"]:
        assert set(["bbox", "class", "confidence", "track_id"]).issubset(det.keys())
