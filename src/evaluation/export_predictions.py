#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 AlertManager 落盘的告警记录导出为评估用 predictions JSON。

用法：
    python -m evaluation.export_predictions \
        --records output/alerts/records \
        --output data/evaluation/predictions/xxx.json \
        [--event-types line_crossing,intrusion]

输入：AlertStore 的「每条告警一个 JSON」目录（见 alerting/store.py）。
输出：dataset_loader.load_predictions() 可直接读取的 JSON 列表。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


def alert_record_to_prediction(data: Dict[str, Any]) -> Dict[str, Any]:
    """把一条告警记录字典转换为预测事件字典。"""
    details = data.get("details") or {}
    return {
        "event_type": data.get("event_type"),
        "timestamp": float(data.get("timestamp", 0.0)),
        "track_ids": list(data.get("track_ids") or []),
        "class_name": details.get("class_name"),
        "bbox": list(data["bbox"]) if data.get("bbox") else None,
        "region": [list(p) for p in data["region"]] if data.get("region") else None,
        "confidence": float(data.get("confidence", 0.0)),
        "alert_id": data.get("alert_id"),
    }


def load_record_predictions(
    records_dir: str,
    event_types: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    """读取告警记录目录，返回按时间升序排列的预测事件列表。"""
    root = Path(records_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"告警记录目录不存在: {records_dir}")

    wanted = set(event_types) if event_types else None
    predictions: List[Dict[str, Any]] = []
    for path in sorted(root.glob("*.json")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict) or "event_type" not in data:
            continue
        if wanted is not None and data["event_type"] not in wanted:
            continue
        predictions.append(alert_record_to_prediction(data))

    predictions.sort(key=lambda p: p["timestamp"])
    return predictions


def export_predictions(
    records_dir: str,
    output_path: str,
    event_types: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    """导出并写盘，返回预测列表。"""
    predictions = load_record_predictions(records_dir, event_types=event_types)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(predictions, f, ensure_ascii=False, indent=2)
    return predictions


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="导出告警记录为评估预测 JSON")
    parser.add_argument("--records", required=True, help="告警记录目录（AlertStore records）")
    parser.add_argument("--output", required=True, help="输出 predictions JSON 路径")
    parser.add_argument(
        "--event-types",
        default="",
        help="只导出指定事件类型，逗号分隔；留空导出全部",
    )
    args = parser.parse_args(argv)

    event_types = [t.strip() for t in args.event_types.split(",") if t.strip()]
    predictions = export_predictions(
        args.records,
        args.output,
        event_types=event_types or None,
    )
    print(f"已导出 {len(predictions)} 条预测事件 -> {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
