#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""事件检测评估器：预测事件与人工标注事件的一对一匹配 + 指标统计。

匹配规则（明确的一对一）：
- 事件类型必须一致；
- 目标类别一致（可选，仅当双方都提供 class_name 时生效）；
- bbox 空间关联（可选，配置 spatial_iou_threshold > 0 时生效）；
- 预测事件时间戳落在人工标注时间窗口内（前后各留 time_tolerance 误差）；
- 每个真实事件最多匹配一个预测事件，每个预测事件最多匹配一个真实事件；
- 贪心匹配：按真实事件时间顺序，取时间窗口内时间最接近的预测事件。

单位：TP/FP/FN 均以“事件”为单位，不混用帧级单位。

Track ID 说明：模型 Track ID 与人工标注 ID 不是同一编号体系，不能直接匹配；
本评估器不使用 Track ID 做跨视频/跨标注匹配。
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

EVENT_TYPES = ("violation_object", "line_crossing", "intrusion", "loitering", "gathering")


def _ratio(num: int, den: int) -> Optional[float]:
    """比值；分母为零时返回 None（表示 N/A），不把空数据当作 0 或 100%。"""
    if den <= 0:
        return None
    return round(num / den, 4)


def _iou(b1: List[float], b2: List[float]) -> float:
    """两个 xyxy 框的 IoU。"""
    x1 = max(b1[0], b2[0])
    y1 = max(b1[1], b2[1])
    x2 = min(b1[2], b2[2])
    y2 = min(b1[3], b2[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    a1 = (b1[2] - b1[0]) * (b1[3] - b1[1])
    a2 = (b2[2] - b2[0]) * (b2[3] - b2[1])
    union = a1 + a2 - inter
    return inter / union if union > 0 else 0.0


class EventEvaluator:
    """五类事件的一对一匹配评估。"""

    def __init__(
        self,
        time_tolerance: float = 1.0,
        match_class: bool = True,
        spatial_iou_threshold: float = 0.0,
    ) -> None:
        self.time_tolerance = float(time_tolerance)
        self.match_class = bool(match_class)
        self.spatial_iou_threshold = float(spatial_iou_threshold)

    def evaluate(
        self,
        ground_truth: List[Dict[str, Any]],
        predictions: List[Dict[str, Any]],
        video_duration: Optional[float] = None,
    ) -> Dict[str, Any]:
        """计算每类事件与总体的 TP/FP/FN/Precision/Recall/F1。

        返回：
        - has_ground_truth：是否有人工标注。
        - per_event_type：每类事件，无数据标记 "not_evaluated"，有数据给出指标
          （分母为零的指标为 None，即 N/A）。
        - overall：总体汇总（仅在有可评估数据时输出）。
        - fp_per_second：单位时长误报次数（可选）。
        - avg_detection_delay_seconds：匹配成功事件的平均检测延迟（可选）。
        """
        gt_by_type: Dict[str, List[Dict]] = {t: [] for t in EVENT_TYPES}
        pred_by_type: Dict[str, List[Dict]] = {t: [] for t in EVENT_TYPES}
        for g in ground_truth:
            t = g.get("event_type")
            if t in gt_by_type:
                gt_by_type[t].append(g)
        for p in predictions:
            t = p.get("event_type")
            if t in pred_by_type:
                pred_by_type[t].append(p)

        per_type: Dict[str, Dict[str, Any]] = {}
        total_tp = total_fp = total_fn = 0
        evaluated_types = 0
        all_delays: List[float] = []

        for t in EVENT_TYPES:
            gts = gt_by_type[t]
            preds = pred_by_type[t]
            if not gts and not preds:
                per_type[t] = {"status": "not_evaluated"}
                continue

            tp, fp, fn, delays = self._match(gts, preds)
            total_tp += tp
            total_fp += fp
            total_fn += fn
            evaluated_types += 1
            all_delays.extend(delays)

            p = _ratio(tp, tp + fp)
            r = _ratio(tp, tp + fn)
            per_type[t] = {
                "status": "evaluated",
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": p,
                "recall": r,
                "f1": _f1(p, r),
            }

        overall: Dict[str, Any] = {}
        if evaluated_types > 0:
            op = _ratio(total_tp, total_tp + total_fp)
            orr = _ratio(total_tp, total_tp + total_fn)
            overall = {
                "tp": total_tp,
                "fp": total_fp,
                "fn": total_fn,
                "precision": op,
                "recall": orr,
                "f1": _f1(op, orr),
            }

        result: Dict[str, Any] = {
            "has_ground_truth": bool(ground_truth),
            "per_event_type": per_type,
            "overall": overall,
        }
        if video_duration is not None and video_duration > 0:
            result["fp_per_second"] = round(total_fp / video_duration, 4)
        if all_delays:
            result["avg_detection_delay_seconds"] = round(sum(all_delays) / len(all_delays), 3)
        return result

    def _compatible(self, gt: Dict, pred: Dict) -> bool:
        """类别与空间关联过滤。"""
        if self.match_class:
            gc = gt.get("class_name")
            pc = pred.get("class_name")
            if gc and pc and gc != pc:
                return False
        if self.spatial_iou_threshold > 0:
            gb = gt.get("bbox")
            pb = pred.get("bbox")
            if gb and pb and len(gb) == 4 and len(pb) == 4:
                if _iou(gb, pb) < self.spatial_iou_threshold:
                    return False
        return True

    def _in_time_window(self, gt: Dict, pred: Dict) -> bool:
        start = gt.get("start_time")
        end = gt.get("end_time", start)
        if start is None:
            return False
        ts = pred.get("timestamp")
        if ts is None:
            return False
        return (start - self.time_tolerance) <= ts <= (end + self.time_tolerance)

    def _match(self, gts: List[Dict], preds: List[Dict]) -> Tuple[int, int, int, List[float]]:
        """贪心一对一匹配，返回 (tp, fp, fn, 匹配延迟列表)。"""
        gts = sorted(gts, key=lambda g: g.get("start_time", math.inf))
        unmatched = list(preds)
        matched: set = set()
        tp = 0
        delays: List[float] = []

        for gt in gts:
            best_idx = -1
            best_dist = math.inf
            for idx, pred in enumerate(unmatched):
                if idx in matched:
                    continue
                if not self._compatible(gt, pred):
                    continue
                if not self._in_time_window(gt, pred):
                    continue
                dist = abs(pred.get("timestamp", math.inf) - gt.get("start_time", math.inf))
                if dist < best_dist:
                    best_dist = dist
                    best_idx = idx
            if best_idx >= 0:
                matched.add(best_idx)
                tp += 1
                pred = unmatched[best_idx]
                delays.append(pred.get("timestamp", 0.0) - gt.get("start_time", 0.0))

        fp = len(preds) - tp
        fn = len(gts) - tp
        return tp, fp, fn, delays


def _f1(p: Optional[float], r: Optional[float]) -> Optional[float]:
    if p is None or r is None or (p + r) == 0:
        return None
    return round(2 * p * r / (p + r), 4)
