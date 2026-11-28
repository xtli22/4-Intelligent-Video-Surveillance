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
| 真实数据 | PETS2009 S2L1 端到端评估：检测召回、越线/入侵事件指标、帧率预算 |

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

> `requirements.txt` 只固定第三方库，**不固定 torch / ultralytics**，避免误升级已有环境。


## 安装

创建虚拟环境（三种终端相同）：

```text
python -m venv venv
```

按所用终端激活：

```bash
# Git Bash
source venv/Scripts/activate
```

```powershell
# PowerShell
.\venv\Scripts\Activate.ps1
```

```bat
:: cmd
venv\Scripts\activate.bat
```

激活后安装依赖（三种终端相同）：

```text
pip install -r requirements.txt
```

> PowerShell 提示“禁止运行脚本”时，先执行
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`（只影响当前窗口）。
> 不想激活也可以直接用解释器全路径：
> Git Bash `venv/Scripts/python.exe -m pip install -r requirements.txt`，
> PowerShell `.\venv\Scripts\python.exe -m pip install -r requirements.txt`。

确认模型权重在项目根目录：

```text
yolov8n.pt
```

## 快速开始

> 命令块均标注适用终端：**Git Bash**、**PowerShell** 或 **cmd**。
> 路径分隔符不要混用：Git Bash 用 `venv/Scripts/python.exe`，
> PowerShell / cmd 用 `venv\Scripts\python.exe`。

### 1. 双击启动（推荐）

直接双击 `run_all_in_one.bat`：

- 视频源：摄像头 `0`
- 分辨率：640×480
- 每 3 帧处理一次（`--process_every 3`）
- 自动检测 CUDA，可用则加 `--use_gpu`
- 启用 `--enable_tracking`（会自动开启事件与告警）
- 输出目录：`output/`

### 2. 命令行启动（Git Bash）

摄像头完整版：

```bash
venv/Scripts/python.exe src/all_in_one_system.py \
  --source 0 --enable_tracking --track_device auto \
  --process_every 3 --output output
```

> PowerShell 等价写法：把 `venv/Scripts/python.exe` 换成 `.\venv\Scripts\python.exe`，
> 路径分隔符改成 `\`，行尾续行符 `\` 换成反引号 `` ` ``。
> 未激活 venv 时，以下命令都按这个规则替换即可。

视频文件（无界面跑固定帧数）：

```bash
venv/Scripts/python.exe src/all_in_one_system.py \
  --source data/evaluation/videos/PETS2009_S2L1_View001.mp4 \
  --width 768 --height 576 --process_every 2 \
  --enable_tracking --track_device 0 \
  --headless --output output
```

> 该视频为公开数据集 PETS2009 S2L1 的 View_001，准备方法见
> `data/evaluation/README.md`；未准备时可把 `--source` 换成任意本地视频。

带 Web 界面：

```bash
venv/Scripts/python.exe src/all_in_one_system.py --source 0 --enable_tracking --web_interface --web_port 5000 --output output
```
然后访问 http://localhost:5000/ 

> `--enable_tracking` 会同时打开 `--enable_ai` 与 `--enable_events`。
> 只开 `--enable_events` 而没有跟踪时，事件规则拿不到轨迹，不会产生事件。
>
> 示例中的 `data/evaluation/videos/...` 与后续标注/预测 JSON 均为可复现路径；
> 若尚未准备数据，按 `data/evaluation/README.md` 的说明下载转换。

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

> 记录目录由告警配置的 `output_dir` 决定（默认 `output/alerts`），与 `--output` 无关。
> 例如 PETS2009 用的 `src/config/alert_config_pets2009.yaml` 指向
> `output/evaluation/pets2009/alerts`。

## Web 界面与 API

启动 `--web_interface` 后访问 `http://127.0.0.1:5000/`。页面展示 FPS、帧数、
告警数、最近告警（类型、级别、时间、Track ID、处理状态）。

> 必须通过 Flask 服务访问。直接双击打开 `templates/index.html`（`file://`）时
> 没有后端接口，页面会提示“视频流连接失败”；此时页面会直接给出正确访问方式。

启动示例（`all_in_one_system` 是 `src/` 下的模块，必须把 `src` 加入 `PYTHONPATH`）：

```powershell
# PowerShell
$env:PYTHONPATH = "src"
.\venv\Scripts\python.exe -m all_in_one_system --source 0 --web_interface --headless
```

```bash
# Git Bash
PYTHONPATH=src venv/Scripts/python.exe -m all_in_one_system --source 0 --web_interface --headless
```

> `--web_port` 可改端口（默认 5000）。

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

以下为真实公开视频 **PETS2009 S2L1 View_001**（768×576、25 FPS、795 帧、31.8s）
在 RTX 2050 4GB 上的实测值（GPU，`yolov8n.pt`，`imgsz=640`）。
三种常用配置各跑完整段视频：

| 配置 | 处理分辨率 | process_every | 端到端 FPS | 丢帧率 | 检测均值/P95 | 跟踪均值/P95 | 事件均值/P95 |
|---|---|---:|---:|---:|---:|---:|---:|
| 原生 768×576 | 768×576 | 1 | 17.2 | 14.1% | 18.6 / 27.5 ms | 21.1 / 27.1 ms | 0.05 / 0.07 ms |
| 降采样 640×480 | 640×480 | 1 | 20.1 | 3.1% | 15.9 / 22.0 ms | 18.6 / 23.1 ms | 0.06 / 0.08 ms |
| 720p 输入降采样 | 640×360 | 1 | 18.7 | 3.1% | 15.5 / 22.2 ms | 18.5 / 22.5 ms | 0.06 / 0.08 ms |

资源占用（640×480 配置）：CPU 24.6%、进程内存 879 MB、
PyTorch 显存 allocated 峰值 46 MB（reserved 58 MB，nvidia-smi 146 MB）。
光流均值 14.9 ms，告警提交均值 1.6 ms。

说明：

- 25 FPS 源在 768×576、`process_every=1` 下处理不过来，会丢约 14% 帧；
  改为 `process_every=2` 或降采样到 640×480 后丢帧率降到约 3%。
- 端到端 FPS 受采集节流、有界队列丢帧、GIL 与可视化开销限制，
  **不能把模块 FPS（检测/跟踪）当作端到端 FPS**。
- 显存分 `allocated` / `reserved` / `nvidia-smi` 三口径报告，避免混用。
- 小样本冒烟视频 `tests/fixtures/real_person_pan.avi` 仅用于流水线验证，
  不再作为性能依据。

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

`evaluation` 是 `src/` 下的包，必须先把 `src/` 加入 `PYTHONPATH`。

```powershell
# PowerShell
$env:PYTHONPATH = "src"
.\venv\Scripts\python.exe -m evaluation.run_evaluation `
  --annotations data/evaluation/annotations/PETS2009_S2L1.json `
  --predictions data/evaluation/predictions/PETS2009_S2L1.json `
  --video-duration 31.8 --time-tolerance 1.0 `
  --output output/evaluation/pets2009/event_metrics.json
```

```bash
# Git Bash
PYTHONPATH=src venv/Scripts/python.exe -m evaluation.run_evaluation \
  --annotations data/evaluation/annotations/PETS2009_S2L1.json \
  --predictions data/evaluation/predictions/PETS2009_S2L1.json \
  --video-duration 31.8 --time-tolerance 1.0 \
  --output output/evaluation/pets2009/event_metrics.json
```

```bat
:: cmd
set PYTHONPATH=src
venv\Scripts\python.exe -m evaluation.run_evaluation ^
  --annotations data/evaluation/annotations/PETS2009_S2L1.json ^
  --predictions data/evaluation/predictions/PETS2009_S2L1.json ^
  --video-duration 31.8 --time-tolerance 1.0 ^
  --output output/evaluation/pets2009/event_metrics.json
```

匹配规则：类型一致 + 时间窗重叠（可配容差）+ 可选类别 / 空间 IoU；
严格一对一，一个真实事件不会被多个预测重复匹配。
**不使用 Track ID 跨标注匹配**（模型 ID 与人工 ID 不是同一体系）。

### 已接入的公开数据集

| 数据集 | 内容 | 用途 |
|---|---|---|
| PETS2009 S2L1 View_001 | 795 帧、25 FPS、768×576，CVML 逐帧人体框 | 越线 / 入侵端到端指标、检测召回、帧率预算 |
| CAVIAR | 5 段室内视频，XML 轨迹 | 徘徊 / 聚集规则级诊断 |

PETS2009 视频来自公开镜像 `github.com/neohanju/OnlineMCMTT`
（`PETS2009.S2.L1.zip` 分卷），下载、合并、解压与编码步骤见
`data/evaluation/README.md`。原始分卷和 `annotations/raw/` 体积较大，
已在 `.gitignore` 中排除；编码后的
`data/evaluation/videos/PETS2009_S2L1_View001.mp4`（约 15 MB）与
转换后的标注、预测 JSON 一起入库，克隆后可直接复现评估。

### 真实数据评估结果（PETS2009 S2L1）

数据来源：PETS2009 S2L1 View_001（768×576、25 FPS、795 帧、31.8s），
逐帧人体框标注来自公开的 `PETS2009-S2L1.xml`（CVML 格式）。
越线 / 入侵的事件级 GT 由人工轨迹按**与规则完全相同的几何定义**推导
（`src/evaluation/pets_adapter.py`），不使用模型预测反推标注。

| 事件类型 | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| line_crossing | 22 | 1 | 9 | 0.9565 | 0.7097 | 0.8148 |
| intrusion | 30 | 9 | 4 | 0.7692 | 0.8824 | 0.8219 |
| **合计** | **52** | **10** | **13** | **0.8387** | **0.8000** | **0.8189** |

- 单位时长误报：0.3145 次/秒；平均检测延迟 0.125 s。
- 检测级（单独评估 YOLOv8n，不经过事件规则）：conf=0.4、IoU=0.5 时
  Precision 0.9326、Recall 0.9236；人体框高度 ≥80px 时召回 0.9156。
- 越线漏检主要来自视频起始约 5s 的预热/丢帧，以及两人几乎同时越线时
  一对一匹配只能计一次；入侵漏检集中在首尾边界帧。

复现命令（PowerShell）：

```powershell
$env:PYTHONPATH="src"
# 1) 生成事件 GT（越线 + 入侵）
venv\Scripts\python.exe -m evaluation.pets_adapter `
  --xml data/evaluation/annotations/raw/PETS/PETS2009-S2L1.xml --fps 25 `
  --line "400,120,400,500" `
  --polygon "300,180;520,180;520,420;300,420" `
  --video-name PETS2009_S2L1_View001.mp4 `
  --output data/evaluation/annotations/PETS2009_S2L1.json

# 2) 端到端跑完整 CLI（真实视频）
venv\Scripts\python.exe -m all_in_one_system `
  --source data/evaluation/videos/PETS2009_S2L1_View001.mp4 --width 768 --height 576 `
  --process_every 2 --enable_tracking --track_device 0 --enable_events `
  --event_rules src/config/event_rules_pets2009.yaml `
  --alert_config src/config/alert_config_pets2009.yaml `
  --headless --output output/evaluation/pets2009/run

# 3) 告警记录 → 预测 JSON → 指标
venv\Scripts\python.exe -m evaluation.export_predictions `
  --records output/evaluation/pets2009/alerts/records `
  --output data/evaluation/predictions/PETS2009_S2L1.json
venv\Scripts\python.exe -m evaluation.run_evaluation `
  --annotations data/evaluation/annotations/PETS2009_S2L1.json `
  --predictions data/evaluation/predictions/PETS2009_S2L1.json `
  --video-duration 31.8 --time-tolerance 1.0 `
  --output output/evaluation/pets2009/event_metrics.json
```

> 以上是 PowerShell（续行用反引号）。Git Bash 等价写法：把 `$env:PYTHONPATH = "src"`
> 改成行首 `PYTHONPATH=src`，续行符换成 `\`，路径分隔符换成 `/`。

### 五类事件的覆盖情况

| 事件类型 | 真实数据端到端 | 说明 |
|---|---|---|
| violation_object | 未评估 | 公开数据集中没有「违规物品」事件级标注；仅有合成视频与规则单元测试 |
| line_crossing | 已评估 | PETS2009，见上表 |
| intrusion | 已评估 | PETS2009，见上表 |
| loitering | 规则级诊断 | CAVIAR，绕过检测、用人工轨迹验证规则（P 0.231 / R 1.0） |
| gathering | 规则级诊断 | CAVIAR（P 0.5 / R 0.8） |

> CAVIAR 只用于规则级诊断：系统默认 conf=0.4 时检测召回仅 0.6%–14.4%，
> 端到端事件 Recall 为 0，不能作为五类事件的正式 KPI。

### 无标注时

- 没有人工标注的类别输出 `not_evaluated`（「尚未评估」）；
- 分母为 0 的指标输出 `N/A`，不填 0 冒充。

## 自动化测试

在项目根目录运行。已激活 venv 时 `pytest -q` 在 Git Bash / PowerShell / cmd 都能用；
未激活时用解释器全路径（下面三种写法等价）：

```powershell
# PowerShell
.\venv\Scripts\python.exe -m pytest -q
```

```bash
# Git Bash
venv/Scripts/python.exe -m pytest -q
```

```bat
:: cmd
venv\Scripts\python.exe -m pytest -q
```

- 只收集 `tests/`（`pytest.ini` 已设 `testpaths`），不会误跑 `test/` 下的旧手工脚本。
- 最近一次全量（2026-11-28）：**85 passed / 0 failed / 0 skipped**（实测 179 s）。
- 真实 GPU 测试在**独立子进程**运行：Ultralytics 8.3.0 的 CPU 模式会设置
  `CUDA_VISIBLE_DEVICES=-1`，同进程会污染后续 GPU 测试。
- `tests/test_e2e_cli.py` 会真正启动 `python -m all_in_one_system`（CPU、20 帧、
  `--process_scale 0.8`），覆盖采集线程 → 检测/跟踪 → 事件 → 告警落盘 → 性能报告
  整条链路，同时作为 `process_scale < 1` 的回归（BUG-004）。

按文件运行（venv 已激活；未激活时用上面的解释器全路径替换 `pytest`）：

```bash
# Git Bash；同样的 pytest 命令在 PowerShell / cmd 也能用
pytest tests/test_event_rules.py -q
pytest tests/test_tracking.py -q
pytest tests/test_alert_system.py -q
```

### 冷却边界测试（`<` vs `<=`）

冷却判断在 `src/alerting/deduplicator.py`：

```python
if last is not None and (now - last) < cooldown:
```

恰好等于冷却时间（差值 10 s）时应放行。把它改成 `<=` 会把边界也拦掉，是典型的变异测试用例。

只跑边界这一条：

```powershell
# PowerShell
.\venv\Scripts\python.exe -m pytest tests/test_alert_system.py::test_deduplicator_allows_event_at_exact_cooldown_boundary -v
```

```bash
# Git Bash
venv/Scripts/python.exe -m pytest tests/test_alert_system.py::test_deduplicator_allows_event_at_exact_cooldown_boundary -v
```

跑全部去重测试（7 条，需先激活 venv，三种终端通用）：

```bash
pytest tests/test_alert_system.py -q -k dedup
```

把 `<` 改成 `<=` 后再跑：边界这条失败（`assert False is True`，卡在 115 s），
其余 6 条仍通过；还原后 7 条全过。撤销改动（Git Bash / PowerShell 通用）：

```bash
git checkout -- src/alerting/deduplicator.py
```

> 演示口径是固定窗口：100 s 允许、105 s 拦截、110 s 允许、115 s 允许。
> 代码是滑动窗口，105 s 被拦截会刷新计时，所以真实调用在 110 s 仍拦截、115 s 才放行；
> 单测因此只断言 100 / 105 / 115 三个点。

## 已知限制

1. **事件级标注不完整**：PETS2009 只覆盖越线 / 入侵；违规物品、徘徊、聚集
   仍缺少真实事件级标注（徘徊 / 聚集仅用 CAVIAR 做规则级诊断），
   报告中标记为「尚未评估」，未伪造指标。
2. **模型类别限制**：YOLOv8n（COCO-80）检测不到枪支、火焰、烟雾，需自训练模型。
3. **端到端 FPS 约 17～20（640×480 / 768×576，GPU）**：25 FPS 源在
   768×576、`process_every=1` 下会丢帧，需降采样或每 2 帧处理一次；
   瓶颈在采集节流、帧队列调度、GIL 和可视化。
4. **光流结果与旧 `DangerRecognizer` 接口不一致**：旧模块期望对象列表，
   当前 `MotionFeatureManager` 返回 dict，光流主要用于可视化；未改动旧模块。
5. **Web 页面不直接内嵌截图**：列表展示告警信息，截图通过
   `/api/alerts/<id>/screenshot` 单独访问。
6. `output/`、`data/evaluation/annotations/raw/` 被 `.gitignore` 忽略：
   运行产物与原始分卷不进入 Git；`data/evaluation/videos/` 下只入库
   已编码的 PETS2009 S2L1 片段（约 15 MB）。

## 文档

| 文档 | 说明 |
|---|---|
| `docs/SPEC.md` | 需求与验收标准初稿 |
| `README.md` | 快速入门 |
| `docs/BUG_RECORD.md` | Bug 修复过程记录（含人为注入 Bug 与回归） |
| `docs/REVIEW.md` | 只读 reviewer 子智能体的评审记录 |
| `data/evaluation/README.md` | PETS2009 / CAVIAR 数据准备与转换步骤 |
| `AGENTS.md` | 项目结构、开发规范、测试命令 |
| `collab-log/LOG.md` | 协作日志 |
| `collab-log/transcripts/` | 会话导出、Git 历史、关键输出原文 |

## 许可证

本项目采用 MIT 许可证。
