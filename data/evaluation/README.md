# 事件评估数据集（data/evaluation）

本目录用于存放**真实视频测试数据**与**人工标注**，供五类事件的效果评估
（Precision / Recall / F1 / FPR）使用。

> 当前状态：已接入公开数据集 **PETS2009 S2L1**（View_001，795 帧，25 FPS），
> 其逐帧人体框标注来自公开 XML；越线 / 入侵的事件级 GT 由人工轨迹按
> 与规则相同的几何定义推导。违规物品、徘徊、聚集仍无真实事件级标注。

## 已接入数据

| 数据 | 位置 | 用途 |
|---|---|---|
| PETS2009 S2L1 View_001 | `videos/PETS2009_S2L1_View001.mp4` | 越线 / 入侵端到端评估、帧率预算 |
| PETS2009 CVML 标注 | `annotations/raw/PETS/PETS2009-S2L1.xml` | 逐帧人体框 GT |
| 转换后标注 | `annotations/PETS2009_S2L1.json` | 事件 GT + `frame_gt` |
| CAVIAR | `annotations/raw/CAVIAR/` | 徘徊 / 聚集规则级诊断 |

PETS2009 原始数据来自公开镜像
`https://github.com/neohanju/OnlineMCMTT`（`PETS2009.S2.L1.zip` 分卷），
解压后取 `View_001` 帧序列编码为 mp4。`annotations/raw/` 与
`videos/*.mp4` 体积较大，不进入 Git。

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
