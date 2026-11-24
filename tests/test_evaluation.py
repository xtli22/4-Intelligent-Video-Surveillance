#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""阶段 4：事件评估模块测试。

覆盖：TP/FP/FN/TN、Precision/Recall/F1/FPR 计算、一对一事件匹配、
每类事件独立评估、无人工标注时不伪造指标。
"""

from __future__ import annotations

import pytest


# =====================================================================
# 基础指标
# =====================================================================

def test_confusion_matrix_metrics():
    from evaluation.metrics import ConfusionMatrix
    cm = ConfusionMatrix(tp=3, fp=1, fn=2, tn=4)
    assert cm.precision == pytest.approx(3 / 4)
    assert cm.recall == pytest.approx(3 / 5)
    assert cm.f1 == pytest.approx(2 * 0.75 * 0.6 / (0.75 + 0.6))
    assert cm.fpr == pytest.approx(1 / 5)


def test_metric_functions_zero_denominator():
    from evaluation.metrics import precision, recall, f1, false_positive_rate
    assert precision(0, 0) == 0.0
    assert recall(0, 0) == 0.0
    assert f1(0, 0, 0) == 0.0
    assert false_positive_rate(0, 0) == 0.0


def test_f1_known_value():
    """F1 已知值校验：tp=2, fp=1, fn=1 => P=2/3, R=2/3, F1=2/3。"""
    from evaluation.metrics import f1
    assert f1(2, 1, 1) == pytest.approx(2 / 3)


# =====================================================================
# 事件匹配与评估
# =====================================================================

def _gt(event_type, start, end, track_id=None):
    return {"event_type": event_type, "start_time": start, "end_time": end, "track_id": track_id}


def _pred(event_type, timestamp, track_ids=None):
    return {"event_type": event_type, "timestamp": timestamp, "track_ids": track_ids or []}


def test_one_to_one_matching_no_double_count():
    """一对一匹配：一个真实事件不会匹配多个预测事件，反之亦然。"""
    from evaluation.event_evaluator import EventEvaluator
    ev = EventEvaluator(time_tolerance=1.0)
    gt = [_gt("intrusion", 1.0, 2.0)]
    preds = [_pred("intrusion", 1.1), _pred("intrusion", 1.2), _pred("intrusion", 1.3)]
    result = ev.evaluate(gt, preds)
    per = result["per_event_type"]["intrusion"]
    # 三个预测只能匹配一个真实事件 => tp=1, fp=2, fn=0
    assert per["tp"] == 1
    assert per["fp"] == 2
    assert per["fn"] == 0


def test_matching_time_tolerance_and_type():
    """事件类型必须一致，时间需在容差窗口内；正确区分 FP 与 FN。"""
    from evaluation.event_evaluator import EventEvaluator
    ev = EventEvaluator(time_tolerance=1.0)
    gt = [
        _gt("intrusion", 10.0, 12.0),      # 匹配 10.5
        _gt("intrusion", 50.0, 52.0),      # 无预测匹配 → FN
        _gt("line_crossing", 20.0, 21.0),  # 匹配 20.5
    ]
    preds = [
        _pred("intrusion", 10.5),      # TP
        _pred("intrusion", 100.0),     # 时间远超窗口 → FP
        _pred("gathering", 10.5),      # 类型不同 → FP (gathering)
        _pred("line_crossing", 20.5),  # TP
    ]
    result = ev.evaluate(gt, preds)
    intrusion = result["per_event_type"]["intrusion"]
    assert intrusion["tp"] == 1
    assert intrusion["fp"] == 1   # 100.0
    assert intrusion["fn"] == 1   # 50.0 未匹配
    assert result["per_event_type"]["line_crossing"]["tp"] == 1
    assert result["per_event_type"]["gathering"]["fp"] == 1


def test_per_event_type_outputs():
    """五类事件分别输出评估结果。"""
    from evaluation.event_evaluator import EventEvaluator, EVENT_TYPES
    ev = EventEvaluator()
    gt = [
        _gt("violation_object", 1, 2), _gt("line_crossing", 3, 4),
        _gt("intrusion", 5, 6), _gt("loitering", 7, 8), _gt("gathering", 9, 10),
    ]
    preds = [
        _pred("violation_object", 1.5), _pred("line_crossing", 3.5),
        _pred("intrusion", 5.5), _pred("loitering", 7.5), _pred("gathering", 9.5),
    ]
    result = ev.evaluate(gt, preds)
    for etype in EVENT_TYPES:
        per = result["per_event_type"][etype]
        assert per["tp"] == 1 and per["fp"] == 0 and per["fn"] == 0
        assert per["precision"] == pytest.approx(1.0)
        assert per["recall"] == pytest.approx(1.0)
        assert per["f1"] == pytest.approx(1.0)


def test_no_ground_truth_predictions_count_as_fp():
    """无人工标注但有预测：预测计入 FP，Recall 显示 N/A（不伪造满分）。"""
    from evaluation.event_evaluator import EventEvaluator
    ev = EventEvaluator()
    result = ev.evaluate([], [_pred("intrusion", 1.0)])
    assert result["has_ground_truth"] is False
    intrusion = result["per_event_type"]["intrusion"]
    assert intrusion["status"] == "evaluated"
    assert intrusion["tp"] == 0 and intrusion["fp"] == 1 and intrusion["fn"] == 0
    assert intrusion["precision"] == 0.0  # 0/(0+1)
    assert intrusion["recall"] is None     # 分母为零 → N/A


def test_no_data_type_marked_not_evaluated():
    """某类事件既无标注也无预测 → 标记为 not_evaluated，不输出虚假指标。"""
    from evaluation.event_evaluator import EventEvaluator, EVENT_TYPES
    ev = EventEvaluator()
    gt = [_gt("intrusion", 1.0, 2.0)]
    preds = [_pred("intrusion", 1.5)]
    result = ev.evaluate(gt, preds)
    assert result["per_event_type"]["intrusion"]["status"] == "evaluated"
    for etype in EVENT_TYPES:
        if etype != "intrusion":
            assert result["per_event_type"][etype] == {"status": "not_evaluated"}


def test_gt_without_prediction_precision_na():
    """有真实标注但没有预测：TP=0, FP=0, FN=N, Recall=0, Precision=N/A。"""
    from evaluation.event_evaluator import EventEvaluator
    ev = EventEvaluator()
    gt = [_gt("loitering", 1.0, 3.0), _gt("loitering", 5.0, 6.0)]
    result = ev.evaluate(gt, [])
    per = result["per_event_type"]["loitering"]
    assert per["tp"] == 0 and per["fp"] == 0 and per["fn"] == 2
    assert per["recall"] == 0.0
    assert per["precision"] is None  # 分母为零 → N/A
    assert per["f1"] is None


def test_class_name_matching():
    """目标类别一致才匹配（适用时）。"""
    from evaluation.event_evaluator import EventEvaluator
    ev = EventEvaluator(time_tolerance=1.0, match_class=True)
    gt = [_gt("intrusion", 1.0, 2.0)]
    gt[0]["class_name"] = "person"
    # 类别不一致的预测不匹配 → FP，FN
    preds = [_pred("intrusion", 1.5)]
    preds[0]["class_name"] = "car"
    result = ev.evaluate(gt, preds)
    per = result["per_event_type"]["intrusion"]
    assert per["tp"] == 0 and per["fp"] == 1 and per["fn"] == 1


def test_fp_per_second():
    """单位时长误报次数（事件级），不使用帧级 FPR。"""
    from evaluation.event_evaluator import EventEvaluator
    ev = EventEvaluator()
    gt = [_gt("intrusion", 1, 2)]
    preds = [_pred("intrusion", 1.5), _pred("intrusion", 5.0)]  # 1 TP + 1 FP
    result = ev.evaluate(gt, preds, video_duration=10.0)
    assert result["fp_per_second"] == pytest.approx(1 / 10)


def test_precision_recall_partial():
    """部分匹配场景：precision/recall/f1 正确。"""
    from evaluation.event_evaluator import EventEvaluator
    ev = EventEvaluator()
    gt = [_gt("intrusion", 1, 2), _gt("intrusion", 3, 4)]
    preds = [_pred("intrusion", 1.5), _pred("intrusion", 2.5)]  # 2 TP + 0 FP, 0 FN
    result = ev.evaluate(gt, preds)
    per = result["per_event_type"]["intrusion"]
    assert per["tp"] == 2 and per["fp"] == 0 and per["fn"] == 0


def test_prediction_from_alert_and_event():
    """从 Alert / Event 构造预测记录。"""
    from evaluation.dataset_loader import prediction_from_event

    class _E:
        event_type = "intrusion"
        timestamp = 1.5
        track_ids = [1]
        bbox = (10, 10, 50, 50)
        confidence = 0.9

    p = prediction_from_event(_E())
    assert p["event_type"] == "intrusion"
    assert p["timestamp"] == 1.5
    assert p["track_ids"] == [1]
    assert p["bbox"] == [10, 10, 50, 50]
