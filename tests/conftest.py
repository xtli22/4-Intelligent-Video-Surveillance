#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""pytest 全局配置：确保 src 在 sys.path 中，并提供轻量级夹具。"""

import os
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"

# 统一将 src 加入路径，与当前项目的运行方式保持一致
src_str = str(SRC_DIR)
if src_str not in sys.path:
    sys.path.insert(0, src_str)

# 将工作目录固定为项目根，避免相对路径（如 yolov8n.pt）解析失败
os.chdir(PROJECT_ROOT)


@pytest.fixture(scope="session")
def project_root() -> Path:
    """返回项目根目录。"""
    return PROJECT_ROOT


@pytest.fixture(scope="session")
def yolov8n_path(project_root: Path) -> Path:
    """返回项目自带的 yolov8n.pt 路径。"""
    return project_root / "yolov8n.pt"


@pytest.fixture(scope="session")
def sample_video_path(project_root: Path) -> Path:
    """生成一个极短的测试视频（仅在测试时创建），供视频读取测试使用。"""
    fixtures_dir = project_root / "tests" / "fixtures"
    fixtures_dir.mkdir(parents=True, exist_ok=True)
    video_path = fixtures_dir / "sample_video.avi"

    if not video_path.exists():
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        writer = cv2.VideoWriter(str(video_path), fourcc, 10.0, (320, 240))
        if not writer.isOpened():
            raise RuntimeError("无法创建测试视频，请检查 OpenCV VideoWriter 支持")
        for i in range(30):
            frame = np.zeros((240, 320, 3), dtype=np.uint8)
            # 画一个移动矩形，保证有内容且帧间有变化
            x = 20 + i * 5
            cv2.rectangle(frame, (x, 80), (x + 60, 140), (0, 200, 255), -1)
            cv2.putText(frame, f"f{i}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            writer.write(frame)
        writer.release()

    return video_path


@pytest.fixture(scope="session")
def zidane_image_path() -> Path:
    """返回 Ultralytics 自带的真实人物图片（2 人）路径。"""
    import ultralytics

    image_path = Path(ultralytics.__file__).resolve().parent / "assets" / "zidane.jpg"
    if not image_path.exists():
        raise RuntimeError(f"缺少真实人物测试图片: {image_path}")
    return image_path


@pytest.fixture(scope="session")
def real_person_video_path(project_root: Path, zidane_image_path: Path) -> Path:
    """生成包含真实人物的连续视频，供真实 YOLO + ByteTrack 测试使用。

    素材为 Ultralytics 自带的 zidane.jpg（含 2 个真实人物），
    通过水平平移形成连续帧，不使用纯几何图形冒充“多目标”。
    """
    fixtures_dir = project_root / "tests" / "fixtures"
    fixtures_dir.mkdir(parents=True, exist_ok=True)
    video_path = fixtures_dir / "real_person_pan.avi"

    image = cv2.imread(str(zidane_image_path))
    if image is None:
        raise RuntimeError(f"无法读取人物图片: {zidane_image_path}")
    frame = cv2.resize(image, (640, 360))
    h, w = frame.shape[:2]
    canvas_w = w + 60

    if not video_path.exists():
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        writer = cv2.VideoWriter(str(video_path), fourcc, 25.0, (w, h))
        if not writer.isOpened():
            raise RuntimeError("无法创建真实人物测试视频")
        for i in range(60):
            canvas = np.zeros((h, canvas_w, 3), dtype=np.uint8)
            shift = min(i, 60)
            canvas[:, shift:shift + w] = frame
            writer.write(canvas[:, :w])
        writer.release()

    return video_path
