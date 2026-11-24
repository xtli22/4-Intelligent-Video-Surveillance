#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""事件评估命令行入口。

用法：
    python -m evaluation.run_evaluation \
        --annotations data/evaluation/annotations/xxx.json \
        --predictions data/evaluation/predictions/xxx.json \
        --video-duration 10.0 \
        --output output/evaluation/xxx_metrics.json

把「人工标注 + 预测告警」转换为每类事件的 Precision/Recall/F1 报告。
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional

from evaluation.dataset_loader import load_annotation_events, load_predictions
from evaluation.event_evaluator import EventEvaluator


def _to_csv_rows(report: dict) -> str:
    """把每类事件指标输出为 CSV 文本。"""
    header = "event_type,tp,fp,fn,precision,recall,f1,status"
    rows = [header]
    for etype, per in report.get("per_event_type", {}).items():
        if per.get("status") != "evaluated":
            rows.append(f"{etype},,,,,,,not_evaluated")
            continue
        rows.append(
            f"{etype},{per['tp']},{per['fp']},{per['fn']},"
            f"{_fmt(per['precision'])},{_fmt(per['recall'])},{_fmt(per['f1'])},evaluated"
        )
    return "\n".join(rows)


def _fmt(value: Optional[float]) -> str:
    return "N/A" if value is None else f"{value:.4f}"


def run_evaluation(
    annotations_path: str,
    predictions_path: str,
    video_duration: Optional[float] = None,
    time_tolerance: float = 1.0,
    match_class: bool = True,
    spatial_iou_threshold: float = 0.0,
) -> dict:
    ground_truth = load_annotation_events(annotations_path)
    predictions = load_predictions(predictions_path)
    evaluator = EventEvaluator(
        time_tolerance=time_tolerance,
        match_class=match_class,
        spatial_iou_threshold=spatial_iou_threshold,
    )
    report = evaluator.evaluate(ground_truth, predictions, video_duration=video_duration)
    report["config"] = {
        "annotations_path": annotations_path,
        "predictions_path": predictions_path,
        "time_tolerance": time_tolerance,
        "match_class": match_class,
        "spatial_iou_threshold": spatial_iou_threshold,
        "ground_truth_count": len(ground_truth),
        "prediction_count": len(predictions),
    }
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="事件检测效果评估")
    parser.add_argument("--annotations", required=True, help="人工标注 JSON 路径")
    parser.add_argument("--predictions", required=True, help="预测告警 JSON 路径")
    parser.add_argument("--video-duration", type=float, default=None, help="视频时长（秒）")
    parser.add_argument("--time-tolerance", type=float, default=1.0, help="时间匹配容差（秒）")
    parser.add_argument("--match-class", action="store_true", default=True, help="启用类别匹配")
    parser.add_argument("--spatial-iou-threshold", type=float, default=0.0, help="空间 IoU 阈值（0 表示不启用）")
    parser.add_argument("--output", default=None, help="报告输出 JSON 路径")
    args = parser.parse_args(argv)

    report = run_evaluation(
        args.annotations,
        args.predictions,
        video_duration=args.video_duration,
        time_tolerance=args.time_tolerance,
        match_class=args.match_class,
        spatial_iou_threshold=args.spatial_iou_threshold,
    )

    print(_to_csv_rows(report))
    print()
    print(json.dumps(report, ensure_ascii=False, indent=2))

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"\n报告已保存到: {args.output}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
