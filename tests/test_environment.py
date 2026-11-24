#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""环境测试：核对依赖版本、GPU 可用性、视频读取能力。"""

import cv2
import numpy as np
import pytest
import torch
import ultralytics


def test_python_and_core_versions():
    """核对项目约定的核心依赖版本（不做强制升级）。"""
    import sys

    assert sys.version_info[:2] == (3, 9), f"当前 Python 版本: {sys.version}"
    assert cv2.__version__.startswith("4.10"), f"OpenCV: {cv2.__version__}"
    assert torch.__version__.startswith("2.6.0"), f"PyTorch: {torch.__version__}"
    assert ultralytics.__version__.startswith("8.3.0"), f"Ultralytics: {ultralytics.__version__}"


def test_bytetrack_dependency_available():
    """ByteTrack（Ultralytics 内置）所需的 lap 模块必须可用。"""
    import lap  # noqa: F401

    from ultralytics.trackers.byte_tracker import BYTETracker

    assert BYTETracker is not None


def test_video_file_can_be_read(sample_video_path):
    """视频文件能否正常读取（要求 1）。"""
    cap = cv2.VideoCapture(str(sample_video_path))
    assert cap.isOpened(), f"无法打开测试视频: {sample_video_path}"

    frame_count = 0
    first_frame = None
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if first_frame is None:
            first_frame = frame
        frame_count += 1
    cap.release()

    assert frame_count >= 25, f"读取帧数过少: {frame_count}"
    assert first_frame is not None and first_frame.shape == (240, 320, 3)


@pytest.mark.gpu
def test_cuda_available_and_gpu_capable():
    """确认 CUDA 可用（GPU 上将用真实 YOLO 推理进一步验证，见 test_model_loading）。"""
    available = torch.cuda.is_available()
    assert available is True, "当前环境 torch.cuda.is_available() 为 False"
    print(f"GPU: {torch.cuda.get_device_name(0)}")
    print(f"显存总量: {torch.cuda.get_device_properties(0).total_memory / 1024**2:.0f} MB")
