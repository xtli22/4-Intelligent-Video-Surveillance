#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""逐帧目标检测评估（Recall / Precision / 按目标尺寸分组）。

用途：在真实视频上单独衡量 YOLOv8n 的人体检测能力，解释事件漏检的来源。
事件级指标与检测级指标必须分开报告，不能互相替代。

坐标约定：GT 与预测均为原始视频像素坐标的 xyxy 框。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

DEFAULT_HEIGHT_BINS = ((0, 40), (40, 60), (60, 80), (80, 10**9))


def iou_xyxy(b1: Sequence[float], b2: Sequence[float]) -> float:
    """两个 xyxy 框的 IoU。"""
    x1 = max(float(b1[0]), float(b2[0]))
    y1 = max(float(b1[1]), float(b2[1]))
    x2 = min(float(b1[2]), float(b2[2]))
    y2 = min(float(b1[3]), float(b2[3]))
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    a1 = max(0.0, float(b1[2]) - float(b1[0])) * max(0.0, float(b1[3]) - float(b1[1]))
    a2 = max(0.0, float(b2[2]) - float(b2[0])) * max(0.0, float(b2[3]) - float(b2[1]))
    union = a1 + a2 - inter
    return inter / union if union > 0 else 0.0


def match_boxes(
    gt_boxes: Sequence[Sequence[float]],
    pred_boxes: Sequence[Sequence[float]],
    iou_threshold: float = 0.5,
) -> Tuple[int, int, int, List[float]]:
    """一对一贪心匹配，返回 ``(tp, fp, fn, 每个 GT 的最佳 IoU)``。

    按 GT 顺序为每个 GT 选择尚未匹配、IoU 最高的预测框；
    IoU >= 阈值才算命中。该策略与事件评估器的「一对一」口径一致。
    """
    used = set()
    tp = 0
    best_ious: List[float] = []
    for gt in gt_boxes:
        best_iou = 0.0
        best_idx = -1
        for idx, pred in enumerate(pred_boxes):
            if idx in used:
                continue
            value = iou_xyxy(gt, pred)
            if value > best_iou:
                best_iou = value
                best_idx = idx
        best_ious.append(best_iou)
        if best_idx >= 0 and best_iou >= iou_threshold:
            used.add(best_idx)
            tp += 1
    fp = len(pred_boxes) - tp
    fn = len(gt_boxes) - tp
    return tp, fp, fn, best_ious


def _bin_label(low: int, high: int) -> str:
    return f">={low}" if high >= 10**9 else f"{low}-{high}"


def evaluate_frame_gt(
    frame_gt: Iterable[Dict[str, Any]],
    predictions_by_frame: Dict[int, List[Dict[str, Any]]],
    iou_threshold: float = 0.5,
    score_threshold: float = 0.0,
    height_bins: Sequence[Tuple[int, int]] = DEFAULT_HEIGHT_BINS,
    restrict_to_prediction_frames: bool = True,
) -> Dict[str, Any]:
    """对逐帧 GT 与逐帧预测计算检测指标。

    Args:
        frame_gt: ``[{"frame": 0, "objects": [{"bbox": [...], "height": 75}]}, ...]``
            或 ``objects`` 中直接带 ``bbox`` 的列表。
        predictions_by_frame: ``{frame: [{"bbox": [...], "confidence": 0.9}]}``。
        iou_threshold: 命中阈值。
        score_threshold: 预测置信度过滤。
        height_bins: GT 框高度分组，用于说明「小目标漏检」。
        restrict_to_prediction_frames: 只评估出现于 ``predictions_by_frame`` 的帧。
            采样评估时必须开启，否则未采样帧的 GT 会被错误计入 FN。
    """
    totals = {"tp": 0, "fp": 0, "fn": 0, "gt": 0, "pred": 0}
    bins = {
        _bin_label(low, high): {"gt": 0, "tp": 0}
        for low, high in height_bins
    }
    ious: List[float] = []
    frame_count = 0

    gt_by_frame = {int(item["frame"]): item for item in frame_gt}
    if restrict_to_prediction_frames:
        frames = [f for f in sorted(predictions_by_frame) if f in gt_by_frame]
    else:
        frames = sorted(gt_by_frame)

    for frame in frames:
        item = gt_by_frame[frame]
        frame_count += 1
        gt_objects = item.get("objects", [])
        gt_boxes: List[List[float]] = []
        gt_heights: List[float] = []
        for obj in gt_objects:
            bbox = obj.get("bbox")
            if not bbox or len(bbox) != 4:
                continue
            gt_boxes.append([float(v) for v in bbox])
            height = obj.get("height")
            if height is None:
                height = float(bbox[3]) - float(bbox[1])
            gt_heights.append(float(height))

        preds = [
            p for p in predictions_by_frame.get(frame, [])
            if float(p.get("confidence", 1.0)) >= score_threshold and p.get("bbox")
        ]
        pred_boxes = [[float(v) for v in p["bbox"]] for p in preds]

        tp, fp, fn, best_ious = match_boxes(gt_boxes, pred_boxes, iou_threshold)
        totals["tp"] += tp
        totals["fp"] += fp
        totals["fn"] += fn
        totals["gt"] += len(gt_boxes)
        totals["pred"] += len(pred_boxes)
        ious.extend(best_ious)

        for height, best in zip(gt_heights, best_ious):
            for low, high in height_bins:
                if low <= height < high:
                    label = _bin_label(low, high)
                    bins[label]["gt"] += 1
                    if best >= iou_threshold:
                        bins[label]["tp"] += 1
                    break

    tp = totals["tp"]
    gt = totals["gt"]
    pred = totals["pred"]
    return {
        "iou_threshold": iou_threshold,
        "score_threshold": score_threshold,
        "frames": frame_count,
        "gt_count": gt,
        "pred_count": pred,
        "tp": tp,
        "fp": totals["fp"],
        "fn": totals["fn"],
        "precision": round(tp / pred, 4) if pred else None,
        "recall": round(tp / gt, 4) if gt else None,
        "mean_best_iou": round(sum(ious) / len(ious), 4) if ious else None,
        "by_gt_height": {
            label: {
                "gt": data["gt"],
                "tp": data["tp"],
                "recall": round(data["tp"] / data["gt"], 4) if data["gt"] else None,
            }
            for label, data in bins.items()
        },
    }


def _predict_frames(
    video_path: str,
    model_path: str,
    sample_step: int,
    conf: float,
    imgsz: int,
    device: Optional[str],
    max_frames: Optional[int],
    class_id: int = 0,
) -> Dict[int, List[Dict[str, Any]]]:
    """用 Ultralytics 模型对采样帧推理，返回 ``{frame: [ {bbox, confidence} ]}``。"""
    import cv2
    from ultralytics import YOLO

    model = YOLO(model_path)
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"无法打开视频: {video_path}")

    predictions: Dict[int, List[Dict[str, Any]]] = {}
    frame = 0
    try:
        while True:
            ok, image = cap.read()
            if not ok:
                break
            if max_frames is not None and frame >= max_frames:
                break
            if frame % sample_step == 0:
                result = model.predict(image, imgsz=imgsz, conf=conf, verbose=False, device=device)[0]
                boxes = []
                for bbox, cls, score in zip(
                    result.boxes.xyxy.cpu().numpy(),
                    result.boxes.cls.cpu().numpy(),
                    result.boxes.conf.cpu().numpy(),
                ):
                    if int(cls) != class_id:
                        continue
                    boxes.append({"bbox": [float(v) for v in bbox], "confidence": float(score)})
                predictions[frame] = boxes
            frame += 1
    finally:
        cap.release()
    return predictions


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="逐帧人体检测评估")
    parser.add_argument("--video", required=True)
    parser.add_argument("--gt", required=True, help="含 frame_gt 的标注 JSON")
    parser.add_argument("--model", default="yolov8n.pt")
    parser.add_argument("--sample-step", type=int, default=10)
    parser.add_argument("--conf", type=float, default=0.4)
    parser.add_argument("--iou", type=float, default=0.5)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="0")
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--output", default=None)
    args = parser.parse_args(argv)

    with open(args.gt, "r", encoding="utf-8") as f:
        data = json.load(f)
    frame_gt = data.get("frame_gt")
    if not frame_gt:
        raise SystemExit("标注 JSON 缺少 frame_gt，无法做检测评估")

    predictions = _predict_frames(
        args.video,
        args.model,
        sample_step=max(1, args.sample_step),
        conf=args.conf,
        imgsz=args.imgsz,
        device=args.device,
        max_frames=args.max_frames,
    )
    report = evaluate_frame_gt(
        frame_gt,
        predictions,
        iou_threshold=args.iou,
        score_threshold=args.conf,
    )
    report["config"] = {
        "video": args.video,
        "model": args.model,
        "sample_step": args.sample_step,
        "conf": args.conf,
        "imgsz": args.imgsz,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"报告已保存到: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
