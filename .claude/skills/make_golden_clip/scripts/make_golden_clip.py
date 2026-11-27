"""make-golden-clip：从源视频剪出黄金测试片段，并生成标注/元数据骨架。

用法（项目根目录）：
python .claude/skills/make_golden_clip/scripts/make_golden_clip.py 源视频.mp4 --start 10 --end 25 --name golden1
"""
import argparse
import json
import os
import sys
import cv2



# 自动向上找项目根（以 pytest.ini 为标志）
ROOT = os.path.dirname(os.path.abspath(__file__))
for _ in range(8):
    if os.path.exists(os.path.join(ROOT, "pytest.ini")):
        break
    ROOT = os.path.dirname(ROOT)
else:
    print("错误：未找到 pytest.ini，请确认脚本位于项目内")
    sys.exit(2)
os.chdir(ROOT)


def main():
    ap = argparse.ArgumentParser(description="剪取视频片段并生成评估数据骨架")
    ap.add_argument("video", help="源视频路径")
    ap.add_argument("--start", type=float, required=True, help="开始时间（秒）")
    ap.add_argument("--end", type=float, required=True, help="结束时间（秒）")
    ap.add_argument("--name", default=None, help="片段名（默认：源文件名_片段）")
    args = ap.parse_args()

    if args.end <= args.start:
        print("错误：--end 必须大于 --start")
        sys.exit(2)
    name = args.name or os.path.splitext(os.path.basename(args.video))[0] + "_clip"

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        print(f"错误：无法打开视频 {args.video}")
        sys.exit(2)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total / fps if fps else 0.0
    if args.end > duration:
        print(f"警告：--end {args.end} 超出视频时长 {duration:.1f}s，已截断")
        args.end = max(duration - 0.1, args.start + 0.1)

    # ---- 剪片段（保持原帧率与分辨率）----
    out_dir = os.path.join("data", "evaluation", "videos")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, name + ".mp4")
    writer = cv2.VideoWriter(out_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    cap.set(cv2.CAP_PROP_POS_MSEC, args.start * 1000)
    n_frames = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if cap.get(cv2.CAP_PROP_POS_MSEC) > args.end * 1000:
            break
        writer.write(frame)
        n_frames += 1
    writer.release()
    cap.release()
    clip_duration = n_frames / fps if fps else 0.0
    print(f"[OK] 片段已保存: {out_path}（{n_frames} 帧, {clip_duration:.1f}s, {width}x{height}@{fps:.1f}fps）")

    # ---- 标注 JSON 骨架（字段与 annotations/annotation_template.json 一致）----
    ann_dir = os.path.join("data", "evaluation", "annotations")
    os.makedirs(ann_dir, exist_ok=True)
    ann_path = os.path.join(ann_dir, name + ".json")
    with open(ann_path, "w", encoding="utf-8") as f:
        json.dump({
            "video_name": os.path.basename(out_path),
            "video_fps": round(fps, 3),
            "video_width": width,
            "video_height": height,
            "annotations": [],  # 待人工标注，格式见 ANNOTATION_GUIDE.md
        }, f, ensure_ascii=False, indent=2)
    print(f"[OK] 标注骨架: {ann_path}（请按 annotations/ANNOTATION_GUIDE.md 填写）")

    # ---- 元数据骨架（字段与 metadata/video_metadata_template.json 一致）----
    meta_dir = os.path.join("data", "evaluation", "metadata")
    os.makedirs(meta_dir, exist_ok=True)
    meta_path = os.path.join(meta_dir, name + "_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({
            "video_name": os.path.basename(out_path),
            "dataset_name": "",
            "source_url": "",
            "download_date": "",
            "license": "",
            "resolution": [width, height],
            "fps": round(fps, 3),
            "total_frames": n_frames,
            "duration_seconds": round(clip_duration, 3),
            "used_segment": f"{args.start:.1f}-{args.end:.1f}s",
            "note": "",
        }, f, ensure_ascii=False, indent=2)
    print(f"[OK] 元数据骨架: {meta_path}（请补填 source_url / license 等）")

    print(f"\n完成。三件套：\n  视频:   {out_path}\n  标注:   {ann_path}\n  元数据: {meta_path}")

if __name__ == "__main__":
    main()

