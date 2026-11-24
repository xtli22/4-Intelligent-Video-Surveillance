# 视频智能监控系统

基于 **YOLOv8n + ByteTrack** 的视频智能监控系统，支持五类监控事件检测、统一告警、
事件截图与持久化、Flask Web 展示、性能统计和事件效果评估。

```text
视频 / 摄像头
  → YOLOv8n 目标检测
  → ByteTrack 多目标跟踪
  → 五类事件规则（违规物品 / 越线 / 入侵 / 徘徊 / 聚集）
  → 统一告警（去重 + 冷却 + 截图 + JSON）
  → Flask Web 展示
```

## 功能特性

| 模块 | 能力 |
|---|---|
| 目标检测 | YOLOv8n，COCO-80 类别，支持 GPU / CPU |
| 多目标跟踪 | ByteTrack（Ultralytics `model.track`），Track ID 持续、短时遮挡恢复 |
| 事件规则 | 违规物品、越线、区域入侵、徘徊、人员聚集，参数全部走 YAML |
| 统一告警 | 单一入口 `submit_event()`；类型 + Track ID + 空间网格去重；按类型冷却 |
| 证据留存 | 原始帧截图（绘制框 / Track ID / 事件类型）+ 每条告警一个 JSON（原子写） |
| Web | 原视频流/控制接口保留；新增告警列表、统计、详情、状态更新、截图 API |
| 性能统计 | 分阶段 FPS、延迟均值/P50/P95、CPU/RAM/显存（三口径）、丢帧率 |
| 事件评估 | 一对一匹配、每类事件 TP/FP/FN、Precision/Recall/F1、单位时长误报 |

## 技术环境

| 项 | 版本 / 说明 |
|---|---|
| Python | 3.9.13 |
| PyTorch | 2.6.0+cu118 |
| Ultralytics | 8.3.0 |
| OpenCV | 4.10.0（`opencv-contrib-python`） |
| 跟踪依赖 | `lapx`（提供 ByteTrack 需要的 `lap`） |
| Web / 统计 | Flask、psutil |
| 测试 | pytest |
| 参考硬件 | RTX 2050 Laptop 4GB、16GB 内存、Windows 11 |

> `requirements.txt` 只固定第三方库，**不固定 torch / ultralytics**，避免误升级已有环境。

## 目录结构

```text
video-surveillance-ai-integration/
├── README.md
├── AGENTS.md                  # 协作与开发约定
├── pytest.ini                 # testpaths=tests
├── requirements.txt
├── run_all_in_one.bat         # 双击启动完整版（摄像头 + 跟踪）
├── yolov8n.pt                 # YOLOv8n 权重
│
├── src/
│   ├── all_in_one_system.py   # 主程序：采集 → 检测 → 跟踪 → 事件 → 告警 → 统计
│   ├── core/detection.py      # 统一 Detection 数据结构
│   ├── detection/             # YOLOv8n 检测封装
│   ├── tracking/              # ByteTrack 封装 + 轨迹历史
│   ├── events/                # EventEngine + 五类规则（rules/）
│   ├── alerting/              # Alert、去重冷却、截图、JSON 存储、Flask API
│   ├── monitoring/            # 分阶段 FPS / 延迟 / 资源统计
│   ├── evaluation/            # 事件评估、指标、报告生成
│   ├── config/                # event_rules.yaml、alert_config.yaml
│   ├── models/                # 旧模块（alert/behavior/motion/…），本期未重构、未删除
│   ├── utils/                 # 预处理、帧校验等工具
│   └── danger_recognizer.py   # 原有危险行为入口，保留
│
├── tests/                     # pytest 自动化测试
├── test/                      # 旧手工脚本（pytest 不收集）
├── templates/index.html       # Web 页面（含统一告警列表）
├── docs/                      # 使用/开发文档（部分为改造前文档）
├── data/evaluation/           # 标注、预测、视频、元数据模板
├── collab-log/                # 协作日志与 prompt / 会话导出
└── output/                    # 运行产物（被 .gitignore 忽略）
```

## 安装

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

确认模型权重在项目根目录：

```text
yolov8n.pt
```

## 快速开始

### 1. 双击启动（推荐）

直接双击 `run_all_in_one.bat`：

- 视频源：摄像头 `0`
- 分辨率：640×480
- 每 3 帧处理一次（`--process_every 3`）
- 自动检测 CUDA，可用则加 `--use_gpu`
- 启用 `--enable_tracking`（会自动开启事件与告警）
- 输出目录：`output/`

### 2. 命令行启动

摄像头完整版：

```bash
venv\Scripts\python.exe src\all_in_one_system.py ^
  --source 0 --enable_tracking --track_device auto ^
  --process_every 3 --output output
```

视频文件（无界面跑固定帧数）：

```bash
venv\Scripts\python.exe src\all_in_one_system.py ^
  --source data\demo.mp4 --enable_tracking --track_device cpu ^
  --headless --max_frames 300 --output output
```

带 Web 界面：

```bash
venv\Scripts\python.exe src\all_in_one_system.py ^
  --source 0 --enable_tracking --web_interface --web_port 5000 --output output
```

> `--enable_tracking` 会同时打开 `--enable_ai` 与 `--enable_events`。
> 只开 `--enable_events` 而没有跟踪时，事件规则拿不到轨迹，不会产生事件。
>
> 示例中的 `data\demo.mp4`、标注/预测 JSON 均为占位路径，运行时替换为实际文件。

### 3. 主要命令行参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `--source` | `0` | 摄像头编号或视频文件路径 |
| `--enable_tracking` | 关 | 启用 YOLOv8n + ByteTrack，并自动开启事件/告警 |
| `--tracker` | `bytetrack.yaml` | 跟踪器配置 |
| `--track_device` | `auto` | `auto` / `cpu` / `0` |
| `--track_interval` | `1` | 每个处理帧都跟踪；>1 表示隔帧 |
| `--track_classes` | 空 | 只跟踪指定类别，如 `person,knife` |
| `--process_every` | `3` | 每 N 个采集帧处理 1 帧 |
| `--process_scale` | `1.0` | 处理分辨率缩放（事件坐标会映射回原始帧） |
| `--event_rules` | `src/config/event_rules.yaml` | 事件规则配置 |
| `--alert_config` | `src/config/alert_config.yaml` | 告警配置 |
| `--headless` | 关 | 不显示窗口 |
| `--max_frames` | `0` | 最大采集帧数，0 不限制 |
| `--web_interface` / `--web_port` | 关 / `5000` | 启用 Web 与端口 |
| `--output` | `system_output` | 输出目录（bat 中改为 `output`） |
| `--record` | 关 | 录制处理后的视频 |
| `--save_alerts` | 关 | 保存危险行为识别器的告警帧 |

## 五类事件规则

配置文件：`src/config/event_rules.yaml`。坐标为**原始视频分辨率的像素坐标**。

| 事件 | `event_type` | 关键参数 | 默认值 |
|---|---|---|---|
| 违规物品 | `violation_object` | `classes`、`min_confidence` | `knife, scissors, bottle`；0.5 |
| 越线 | `line_crossing` | `line`、`direction` | `[[100,300],[540,300]]`；`both` |
| 区域入侵 | `intrusion` | `polygon`、`allow_classes` | 100,100–540,380 矩形；空 |
| 徘徊 | `loitering` | `min_duration_seconds`、`max_move_distance_px` | 10s；150px |
| 人员聚集 | `gathering` | `min_count`、`max_distance_px`、`min_duration_seconds` | 5 人；80px；3s |

**类别边界（必须知道）**：

- YOLOv8n 是 COCO-80 模型，可直接输出 `knife`、`scissors`、`bottle`、
  `backpack`、`suitcase`、`handbag` 等。
- `gun`、`fire`、`smoke` **不在 COCO-80 中**，本项目未训练对应模型，
  配置里明确列为 `unsupported_classes`，不会伪装成已支持。

## 统一告警

配置文件：`src/config/alert_config.yaml`。

- **入口**：所有事件都走 `AlertManager.submit_event(event, frame)`。
- **去重**：`event_type` + `sorted(track_ids)` + 目标中心所在空间网格（默认 50px）。
- **冷却**：按事件类型配置秒数，冷却期内不重复生成，但会更新最近事件时间。
- **级别**：`low / medium / high / critical`，由配置映射（示例映射，非风险评估模型）。
- **状态**：`open / acknowledged / resolved`。
- **截图**：原始帧副本上绘制框、Track ID、事件类型，保存为 JPG。
- **持久化**：每条告警一个 JSON，临时文件 + `os.replace` 原子写，重启可读。
- **队列策略**：
  - 告警元数据**同步落盘**，不因队列满而丢失；
  - 截图异步执行；队列满时**只降级跳过截图**，并累加 `queue_dropped`。

输出结构：

```text
output/alerts/
├── records/      alert_<毫秒时间戳>_<短ID>.json
└── screenshots/  alert_<毫秒时间戳>_<短ID>.jpg
```

## Web 界面与 API

启动 `--web_interface` 后访问 `http://127.0.0.1:5000/`。页面展示 FPS、帧数、
告警数、最近告警（类型、级别、时间、Track ID、处理状态）。

原有接口保持不变，新增告警接口：

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/alerts` | 告警列表；支持 `event_type`、`track_id`、`status`、`start`、`end`、`limit` |
| GET | `/api/alerts/stats` | 告警总数、各类型统计、运行计数、待处理队列长度 |
| GET | `/api/alerts/<alert_id>` | 告警详情；不存在返回 404 |
| POST | `/api/alerts/<alert_id>/status` | 更新状态，body：`{"status": "acknowledged"}` |
| GET | `/api/alerts/<alert_id>/screenshot` | 返回截图；无截图返回 404 |
| GET | `/`、`/video_feed`、`/stats`、`/control` | 原有页面、视频流、统计、控制 |

## 输出文件

| 路径 | 内容 |
|---|---|
| `output/alerts/records/*.json` | 告警记录（含 `screenshot_path`、`details`） |
| `output/alerts/screenshots/*.jpg` | 告警截图 |
| `output/performance.json` | 分阶段 FPS、延迟、资源、帧计数 |
| `output/report_<时间>.txt` | 本次运行的文本报告 |
| `output/evaluation/final/` | 最终验收报告（6 个文件，由评估模块生成） |

> `output/` 已在 `.gitignore` 中忽略，运行产物不会进入 Git。

## 性能

最近一次 60 帧实测（`--process_every 1`，GPU，合成视频 `real_person_pan.avi` 640×360，
由 `zidane.jpg` 平移合成，仅用于流水线验证，非真实监控场景）：

| 指标 | 实测值 |
|---|---:|
| 采集 / 处理 / 丢弃帧 | 60 / 24 / 26 |
| 丢帧率 | 0.4333 |
| 采集 FPS | 10.02 |
| 端到端 FPS | 4.01 |
| 光流耗时（均值） | 11.09 ms |
| 检测耗时（均值） | 10.43 ms |
| 跟踪耗时（均值） | 10.48 ms |
| 事件规则耗时（均值） | 0.066 ms |
| 告警提交耗时（均值） | 1.13 ms |
| CPU / 进程内存 | 9.75% / 995 MB |
| 显存（allocated 均值/峰值、reserved、nvidia-smi） | 20.22 / 46.06 / 60 / 213 MB |

说明：

- 光流已改为 `optical_flow_scale=0.5`，由约 38 ms/帧降到约 10 ms/帧。
- 端到端 FPS 受采集节流、有界队列丢帧、GIL 与可视化开销限制，
  **不能把模块 FPS（检测/跟踪）当作端到端 FPS**。
- 显存分 `allocated` / `reserved` / `nvidia-smi` 三口径报告，避免混用。

## 事件效果评估

评估工具在 `src/evaluation/`，不依赖标注时不会生成任何指标。

### 标注格式

`data/evaluation/annotations/*.json`：

```json
{
  "video_name": "demo.mp4",
  "video_fps": 30,
  "video_width": 640,
  "video_height": 360,
  "annotations": [
    {
      "event_id": "event_001",
      "event_type": "line_crossing",
      "start_time": 2.5,
      "end_time": 3.2,
      "class_name": "person",
      "bbox": [100, 100, 200, 300],
      "region": null,
      "description": "人员穿越警戒线"
    }
  ]
}
```

时间使用**视频时间轴秒数**；`bbox`/`region` 使用原始像素坐标。
详细约定见 `data/evaluation/annotations/ANNOTATION_GUIDE.md`。

### 运行评估

```bash
:: 在项目根目录（cmd）
set PYTHONPATH=src
venv\Scripts\python.exe -m evaluation.run_evaluation ^
  --annotations data/evaluation/annotations/demo.json ^
  --predictions data/evaluation/predictions/demo.json ^
  --video-duration 60 --time-tolerance 1.0 ^
  --output output/evaluation/report_demo.json
```

> PowerShell 用 `$env:PYTHONPATH="src"`；
> `evaluation` 是包名，必须让 `src/` 在 `PYTHONPATH` 中。

匹配规则：类型一致 + 时间窗重叠（可配容差）+ 可选类别 / 空间 IoU；
严格一对一，一个真实事件不会被多个预测重复匹配。
**不使用 Track ID 跨标注匹配**（模型 ID 与人工 ID 不是同一体系）。

### 无标注时

- 没有人工标注的类别输出 `not_evaluated`（「尚未评估」）；
- 分母为 0 的指标输出 `N/A`，不填 0 冒充；
- 当前 `output/evaluation/final/` 中，违规物品 / 徘徊 / 聚集为「尚未评估」，
  越线、入侵因无 GT 只产生 FP（FP=1 / FP=2），单位时长误报 1.25 次/秒。

> 真实 Precision / Recall / F1 需要人工标注视频，当前**没有**，因此未提供。

## 自动化测试

```bash
pytest -q
```

- 只收集 `tests/`（`pytest.ini` 已设 `testpaths`），不会误跑 `test/` 下的旧手工脚本。
- 最近一次全量：**71 passed / 0 failed / 0 skipped**（约 236s）。
- 真实 GPU 测试在**独立子进程**运行：Ultralytics 8.3.0 的 CPU 模式会设置
  `CUDA_VISIBLE_DEVICES=-1`，同进程会污染后续 GPU 测试。

按文件运行：

```bash
pytest tests/test_event_rules.py -q
pytest tests/test_tracking.py -q
pytest tests/test_alert_system.py -q
```

## 已知限制

1. **没有人工标注的真实监控视频**：五类事件的真实 Precision/Recall/F1 尚不可得，
   报告中标记为「尚未评估」，未伪造指标。
2. **模型类别限制**：YOLOv8n（COCO-80）检测不到枪支、火焰、烟雾，需自训练模型。
3. **端到端 FPS 约 4～10**：主要受采集线程节流、帧队列调度、GIL 和可视化影响，
   计算本身已降到约 10 ms/帧。
4. **光流结果与旧 `DangerRecognizer` 接口不一致**：旧模块期望对象列表，
   当前 `MotionFeatureManager` 返回 dict，光流主要用于可视化；未改动旧模块。
5. **Web 页面不直接内嵌截图**：列表展示告警信息，截图通过
   `/api/alerts/<id>/screenshot` 单独访问。
6. `output/` 整体被 `.gitignore` 忽略，最终报告不进入 Git。

## 文档

| 文档 | 说明 |
|---|---|
| `docs/QUICK_START.md` | 快速入门（部分为改造前内容） |
| `docs/API_REFERENCE.md` | 接口参考（部分为改造前内容） |
| `docs/DEVELOPER_GUIDE.md` | 开发者指南（部分为改造前内容） |
| `docs/AI_INTEGRATION_GUIDE.md` | 视觉/语言模型集成设想；**本期未接入 LLM** |
| `AGENTS.md` | 项目结构、开发规范、测试命令 |
| `collab-log/LOG.md` | 协作日志（含各阶段 prompt 原文） |
| `collab-log/transcripts/` | 会话导出、Git 历史、关键输出原文 |

## 许可证

本项目采用 MIT 许可证。
