#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""最终验收报告生成。

把功能清单、事件评估、性能统计、测试结果汇总为最终报告，
输出到 output/evaluation/final/。

生成文件：
- final_test_report.json   功能完成情况 + 事件评估 + 性能汇总
- event_metrics.csv        每类事件指标（无数据标记「尚未评估」/ N/A）
- performance_summary.csv  性能指标
- system_test_report.json  自动化测试结果
- experiment_config.json   实验配置
- README.md                说明
"""

from __future__ import annotations

import csv
import io
import json
import os
from typing import Any, Dict, List, Optional


def _fmt(value: Optional[float]) -> str:
    return "N/A" if value is None else f"{value:.4f}"


def build_event_metrics_csv(eval_report: Dict[str, Any]) -> str:
    """把每类事件指标写成 CSV 文本。"""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["event_type", "tp", "fp", "fn", "precision", "recall", "f1", "status"])
    for etype, per in eval_report.get("per_event_type", {}).items():
        if per.get("status") != "evaluated":
            w.writerow([etype, "", "", "", "", "", "", "尚未评估"])
            continue
        w.writerow([
            etype, per["tp"], per["fp"], per["fn"],
            _fmt(per["precision"]), _fmt(per["recall"]), _fmt(per["f1"]), "evaluated",
        ])
    return buf.getvalue()


def build_performance_csv(perf: Dict[str, Any], resources: Optional[Dict[str, Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["metric", "value"])
    rows = [
        ("frames_captured", perf.get("frames_captured")),
        ("frames_processed", perf.get("frames_processed")),
        ("frames_dropped", perf.get("frames_dropped")),
        ("drop_ratio", perf.get("drop_ratio")),
        ("capture_fps", perf.get("capture_fps")),
        ("motion_fps", perf.get("motion_fps")),
        ("detection_fps", perf.get("detection_fps")),
        ("tracking_fps", perf.get("tracking_fps")),
        ("event_fps", perf.get("event_fps")),
        ("alert_fps", perf.get("alert_fps")),
        ("end_to_end_fps", perf.get("end_to_end_fps")),
    ]
    lat = perf.get("latency", {})
    for stage, label in (("motion", "光流"), ("detection", "检测"),
                         ("tracking", "跟踪"), ("event", "事件"), ("alert", "告警")):
        s = lat.get(stage, {})
        if s.get("count", 0) > 0:
            rows.append((f"{label}_mean_ms", s["mean_ms"]))
            rows.append((f"{label}_p50_ms", s["p50_ms"]))
            rows.append((f"{label}_p95_ms", s["p95_ms"]))
    if resources:
        rows.append(("cpu_percent_avg", resources.get("cpu_percent_avg")))
        rows.append(("process_rss_mb_avg", resources.get("process_rss_mb_avg")))
        rows.append(("gpu_allocated_mb_avg", resources.get("gpu_allocated_mb_avg")))
        rows.append(("gpu_allocated_mb_peak", resources.get("gpu_allocated_mb_peak")))
        rows.append(("gpu_reserved_mb_avg", resources.get("gpu_reserved_mb_avg")))
        rows.append(("nvidia_smi_used_mb", resources.get("nvidia_smi_used_mb")))
    for row in rows:
        w.writerow(row)
    return buf.getvalue()


def build_final_report(
    functionality: Dict[str, Any],
    eval_report: Dict[str, Any],
    perf: Dict[str, Any],
    resources: Optional[Dict[str, Any]],
    experiment_config: Dict[str, Any],
    test_results: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "functionality": functionality,
        "event_evaluation": eval_report,
        "performance": perf,
        "resources": resources,
        "experiment_config": experiment_config,
        "test_results": test_results,
    }


def write_final_report(output_dir: str, report: Dict[str, Any]) -> None:
    os.makedirs(output_dir, exist_ok=True)

    # 1. final_test_report.json
    with open(os.path.join(output_dir, "final_test_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # 2. event_metrics.csv
    with open(os.path.join(output_dir, "event_metrics.csv"), "w", encoding="utf-8", newline="") as f:
        f.write(build_event_metrics_csv(report["event_evaluation"]))

    # 3. performance_summary.csv
    with open(os.path.join(output_dir, "performance_summary.csv"), "w", encoding="utf-8", newline="") as f:
        f.write(build_performance_csv(report["performance"], report.get("resources")))

    # 4. system_test_report.json
    with open(os.path.join(output_dir, "system_test_report.json"), "w", encoding="utf-8") as f:
        json.dump(report["test_results"], f, ensure_ascii=False, indent=2)

    # 5. experiment_config.json
    with open(os.path.join(output_dir, "experiment_config.json"), "w", encoding="utf-8") as f:
        json.dump(report["experiment_config"], f, ensure_ascii=False, indent=2)

    # 6. README.md
    with open(os.path.join(output_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write(_build_readme(report))


def _build_readme(report: Dict[str, Any]) -> str:
    ev = report["event_evaluation"]
    per = ev.get("per_event_type", {})
    lines = [
        "# 最终验收报告",
        "",
        "本报告由 `src/evaluation/final_report.py` 自动生成。",
        "",
        "## 事件评估",
        "",
        f"- 是否有人工标注: {ev.get('has_ground_truth', False)}",
    ]
    overall = ev.get("overall") or {}
    if overall:
        lines.append(
            f"- 总体: TP={overall.get('tp')} FP={overall.get('fp')} FN={overall.get('fn')} "
            f"P={_fmt(overall.get('precision'))} R={_fmt(overall.get('recall'))} "
            f"F1={_fmt(overall.get('f1'))}"
        )
    if ev.get("fp_per_second") is not None:
        lines.append(f"- 单位时长误报: {ev['fp_per_second']} 次/秒")
    if ev.get("avg_detection_delay_seconds") is not None:
        lines.append(f"- 平均检测延迟: {ev['avg_detection_delay_seconds']} 秒")

    lines += [
        "",
        "| 事件类型 | TP | FP | FN | Precision | Recall | F1 | 状态 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for etype, data in per.items():
        if data.get("status") != "evaluated":
            lines.append(f"| {etype} | - | - | - | - | - | - | 未评估 |")
            continue
        lines.append(
            f"| {etype} | {data['tp']} | {data['fp']} | {data['fn']} | "
            f"{_fmt(data['precision'])} | {_fmt(data['recall'])} | {_fmt(data['f1'])} | evaluated |"
        )

    lines += [
        "",
        "> 说明：未评估表示该数据集没有对应的事件级标注，或本次运行未产生可匹配的",
        "> 预测，**不伪造指标**。检测级召回与事件级指标必须分开解读。",
        "",
        "## 性能",
        "",
    ]
    perf = report.get("performance") or {}
    if perf:
        for key, label in (
            ("end_to_end_fps", "端到端 FPS"),
            ("detection_fps", "检测 FPS"),
            ("tracking_fps", "跟踪 FPS"),
            ("event_fps", "事件 FPS"),
            ("frames_processed", "处理帧数"),
            ("drop_ratio", "丢帧率"),
        ):
            if key in perf:
                lines.append(f"- {label}: {perf[key]}")
    else:
        lines.append("- 无性能数据")

    lines += [
        "",
        "## 文件说明",
        "",
        "- `final_test_report.json`：功能完成情况 + 事件评估 + 性能汇总",
        "- `event_metrics.csv`：每类事件指标（未评估 / N/A）",
        "- `performance_summary.csv`：性能指标",
        "- `system_test_report.json`：自动化测试结果",
        "- `experiment_config.json`：实验配置",
    ]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    """命令行入口：汇总评估与性能结果，生成最终报告目录。"""
    import argparse

    parser = argparse.ArgumentParser(description="生成最终验收报告")
    parser.add_argument("--event-metrics", required=True, help="run_evaluation 输出的 JSON")
    parser.add_argument("--performance", required=True, help="all_in_one_system 的 performance.json")
    parser.add_argument("--output-dir", default="output/evaluation/final")
    parser.add_argument("--functionality", default=None, help="功能清单 JSON（可选）")
    parser.add_argument("--test-results", default=None, help="自动化测试结果 JSON（可选）")
    parser.add_argument("--experiment-config", default=None, help="实验配置 JSON（可选）")
    args = parser.parse_args(argv)

    def _load(path, default):
        if not path:
            return default
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    with open(args.event_metrics, "r", encoding="utf-8") as f:
        eval_report = json.load(f)
    with open(args.performance, "r", encoding="utf-8") as f:
        perf = json.load(f)

    report = build_final_report(
        functionality=_load(args.functionality, {}),
        eval_report=eval_report,
        perf=perf,
        resources=perf.get("resources"),
        experiment_config=_load(args.experiment_config, {}),
        test_results=_load(args.test_results, {}),
    )
    write_final_report(args.output_dir, report)
    print(f"最终报告已生成: {args.output_dir}")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
