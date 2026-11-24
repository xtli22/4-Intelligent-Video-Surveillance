#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""目标检测与跟踪流水线模块。"""

from .detection_pipeline import DetectionPipeline, parse_classes

__all__ = ["DetectionPipeline", "parse_classes"]
