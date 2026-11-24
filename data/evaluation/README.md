# 事件评估数据集（data/evaluation）

本目录用于存放**真实视频测试数据**与**人工标注**，供五类事件的效果评估
（Precision / Recall / F1 / FPR）使用。

> 重要：本目录当前**不包含任何真实监控视频或人工标注**。
> 阶段 5 只建立了目录结构、标注模板与评估流程，尚未获得可用于正式评估的
> 真实视频与人工标注。真实评估需由用户提供合规数据。

## 目录结构

```
data/evaluation/
├── videos/          # 真实测试视频（mp4/avi/mov）
├── annotations/     # 每个视频对应一个标注 JSON
├── predictions/     # 运行系统后导出的预测告警 JSON
├── metadata/        # 数据来源、许可、拍摄说明等元数据
└── README.md
```

## 数据要求

1. **视频来源**：优先自行录制或使用有明确研究许可的公开数据集。必须记录
   来源链接、下载日期、使用许可。
2. **不得使用来源不明的视频**作为正式实验数据。
3. **不得将临时测试视频**（如 `tests/fixtures/real_person_pan.avi`，
   该视频由 Ultralytics 自带图片 `zidane.jpg` 平移合成，仅用于流水线验证，
   非真实监控场景）混入正式测试集。
4. **不得伪造人工标注**，不得伪造 Precision / Recall / F1。

## 标注格式

每个视频对应一个标注 JSON，示例见 `annotations/annotation_template.json`，
详细说明见 `annotations/ANNOTATION_GUIDE.md`。

关键约定：
- 坐标均为**原始视频分辨率下的像素坐标**。
- 时间均为**视频时间轴秒数**（`frame_index / video_fps`），不使用系统运行时间。
- 同一真实事件只有一个 `event_id`。
- 没有 bbox 的事件允许 `bbox` 为空。

## 评估流程

```
真实视频 → 人工标注 JSON → 运行完整系统 → 导出预测 JSON
        → EventEvaluator 一对一匹配 → 每类事件指标 → 评估报告
```

评估器：`src/evaluation/event_evaluator.py`（一对一匹配、每类独立指标、
N/A 与「尚未评估」处理）。指标计算复用 `src/evaluation/metrics.py`。
