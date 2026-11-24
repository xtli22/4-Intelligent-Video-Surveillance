#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""评估指标：TP/FP/FN/TN、Precision、Recall、F1、FPR。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


def safe_div(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator > 0 else 0.0


def precision(tp: int, fp: int) -> float:
    return safe_div(tp, tp + fp)


def recall(tp: int, fn: int) -> float:
    return safe_div(tp, tp + fn)


def f1(tp: int, fp: int, fn: int) -> float:
    p = precision(tp, fp)
    r = recall(tp, fn)
    return safe_div(2 * p * r, p + r)


def false_positive_rate(fp: int, tn: int) -> float:
    """二分类假阳性率 FPR = FP / (FP + TN)。"""
    return safe_div(fp, fp + tn)


@dataclass
class ConfusionMatrix:
    """混淆矩阵与派生指标。

    注意：TP/FP/FN/TN 必须与评估单位一致（如均为“事件”或均为“帧”），
    不能混用。对于事件检测，TN 通常无意义，需显式提供负样本数量才有意义。
    """

    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0

    @property
    def precision(self) -> float:
        return precision(self.tp, self.fp)

    @property
    def recall(self) -> float:
        return recall(self.tp, self.fn)

    @property
    def f1(self) -> float:
        return f1(self.tp, self.fp, self.fn)

    @property
    def fpr(self) -> float:
        return false_positive_rate(self.fp, self.tn)

    def to_dict(self) -> Dict:
        return {
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "tn": self.tn,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1": round(self.f1, 4),
            "fpr": round(self.fpr, 4),
        }
