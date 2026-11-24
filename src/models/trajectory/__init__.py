#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
视频监控系统 - 轨迹分析模块
用于分析和预测运动轨迹
"""

from .trajectory import ObjectTrajectory
# 兼容旧代码中的 Trajectory 名称（实际类名为 ObjectTrajectory）
Trajectory = ObjectTrajectory
from .trajectory_manager import TrajectoryManager
from .interaction_detector import InteractionDetector

__all__ = [
    'ObjectTrajectory',
    'Trajectory',
    'TrajectoryManager',
    'InteractionDetector'
] 