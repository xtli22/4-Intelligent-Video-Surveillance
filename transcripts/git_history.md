# Git 历史与改动记录

> 数据来源：本机实际执行 `git log` / `git reflog` / `git status` / `git diff --stat` /
> `git ls-files --others` 与文件系统 `LastWriteTime`。
> 采集时间：2026-11-24（工作区状态截至采集时刻）。

---

## 一、核心结论

**阶段 0～5 的全部代码改动都没有提交。**

证据：

| 检查项 | 实际结果 |
|---|---|
| 当前分支 | `refactor/stage0-foundation` |
| 分支指向 | `b25963a first commit`（与 `main` 完全相同） |
| 提交数量（本分支） | 6 个，全部是 2025-04-03 的原始项目导入，提交信息均为 `first commit` |
| `git reflog` | 只有 2 条：`clone` → `checkout: moving from main to refactor/stage0-foundation` |
| `git stash list` | 空 |
| 未提交改动 | 已跟踪文件修改 11 个，未跟踪文件 57 个 |

因此：

- 「代码什么时候修改」→ 只能用**文件最后修改时间**（工作区 mtime）推断，不是提交时间。
- 「修改了哪些文件」→ 可以完整列出（见第三节）。
- 「每次提交做了什么」→ **无数据**，改造期间没有任何提交。

---

## 二、现有 Git 历史（全部为原始项目，与阶段 0～5 无关）

| 提交 | 时间 | 作者 | 说明 | 改动 |
|---|---|---|---|---|
| `b25963a` | 2025-04-03 17:05:28 +0800 | Zhao Yang | first commit | `README.md` −9 |
| `efa5e91` | 2025-04-03 17:04:11 +0800 | Zhao Yang | first commit | `README.md` +3 −41 |
| `cba8090` | 2025-04-03 17:00:50 +0800 | Zhao Yang | first commit | `README.md` +41 −3 |
| `37d9eb8` | 2025-04-03 16:56:38 +0800 | Zhao Yang | first commit | `README.md` +22 −737，`docs/README.md` −22 |
| `e01ab1e` | 2025-04-03 16:53:32 +0800 | Zhao Yang | first commit | `README.md` +22 −19，新增 `docs/images/ai_architecture.md`(+47)、`ai_architecture_alt.md`(+39) |
| `cbb7554` | 2025-04-03 16:45:51 +0800 | Zhao Yang | first commit | 初始导入 98 个文件，+23028 行（含 `src/`、`test/`、`templates/`、`docs/`） |

> 结论：这 6 个提交是仓库建立过程（README 反复改写 + 首次全量导入），
> **不含** YOLOv8n 接入、ByteTrack、五类事件、告警系统、性能监控、评估体系中的任何一行。

---

## 三、工作区改动清单（未提交）

### 3.1 已跟踪文件的修改（11 个，合计 +711 / −170 行）

| 文件 | 字节 | 最后修改 | 变更行数（+/- 合计，来自 `git diff --stat`） |
|---|---:|---|---:|
| `src/all_in_one_system.py` | 50939 | 2026-11-23 22:33 | 730（主集成点，跨阶段累计） |
| `src/models/motion/motion_manager.py` | 19405 | 2026-11-23 22:35 | 37（光流降分辨率 + 箭头坐标取整） |
| `templates/index.html` | 16282 | 2026-11-23 20:49 | 68（告警展示） |
| `run_all_in_one.bat` | 1416 | 2026-11-23 22:32 | 二进制：2416 → 1357 字节（blob，LF 归一化后） |
| `requirements.txt` | 665 | 2026-11-23 16:56 | 12 |
| `src/models/alert/alert_system.py` | 12605 | 2026-11-23 16:43 | 8 |
| `src/models/alert/alert_plugins.py` | 14771 | 2026-11-23 16:43 | 4 |
| `src/models/alert/alert_event.py` | 10563 | 2026-11-23 16:43 | 2 |
| `src/models/alert/__init__.py` | 646 | 2026-11-23 16:56 | 7 |
| `src/models/trajectory/trajectory_analysis.py` | 560 | 2026-11-23 16:45 | 6 |
| `src/models/trajectory/__init__.py` | 512 | 2026-11-23 16:44 | 7 |

> `run_all_in_one.bat` 在工作区为 1416 字节（CRLF），Git 以 LF 归一化后的 blob
> 为 1357 字节，因此 `git diff` 显示 `2416 -> 1357 bytes`。

> 说明：`git diff --stat` 输出为
> `11 files changed, 711 insertions(+), 170 deletions(-)`。
> 其中 `src/models/alert/*`、`src/models/trajectory/*`、`requirements.txt` 等
> 属于**改造开始前就已存在的修改**（本阶段按要求保留，未回滚、未覆盖）。

### 3.2 未跟踪的新增文件（57 个）

主要目录与文件：

| 目录 / 文件 | 内容 |
|---|---|
| `src/core/` | 统一 `Detection` 数据结构（含 `scale()`） |
| `src/detection/` | `DetectionPipeline`（YOLOv8n 封装） |
| `src/tracking/` | `ByteTrackerWrapper`、`TrackHistoryManager` |
| `src/events/` | 五类规则 + `EventEngine` + 几何工具 + 配置校验 |
| `src/alerting/` | `Alert`、去重、截图、JSON 存储、后台队列、Flask Blueprint |
| `src/monitoring/` | `metrics`、`performance_monitor`、`resource_monitor` |
| `src/evaluation/` | `metrics`、`dataset_loader`、`event_evaluator`、`run_evaluation`、`final_report` |
| `src/config/event_rules.yaml` | 五类事件规则配置（pixel 坐标，version 2） |
| `src/config/alert_config.yaml` | 告警级别/冷却/空间网格/队列容量 |
| `tests/` | 8 个测试文件 + `conftest.py`（71 项测试） |
| `data/evaluation/` | 真实视频测试集目录结构、标注模板、标注指南、元数据模板 |
| `pytest.ini`、`.gitignore` | 测试与忽略配置 |
| `yolov8n.pt` | 模型权重（6.5 MB） |

完整逐文件清单见 `change_inventory.csv`。

---

## 四、按「最后修改时间」的阶段推断

> 重要限制：文件 mtime 只保留**最后一次写入时间**。同一文件被多个阶段修改时，
> 只显示最后阶段的时间（例如 `src/all_in_one_system.py` 只显示 22:33）。
> 下表为「按时间窗与文件归属的**推断**」，不是提交记录。

| 时间窗（2026-11-23） | 文件（最后写入） | 推断阶段 |
|---|---|---|
| 16:42–16:45 | `src/core/__init__.py`、`pytest.ini`、`src/models/alert/*`、`src/models/trajectory/*` | 阶段 0 起点（含改造前已有修改） |
| 16:55–16:56 | `tests/__init__.py`、`tests/test_imports.py`、`tests/test_environment.py`、`requirements.txt`、`src/models/alert/__init__.py` | 阶段 0 测试框架 |
| 17:15 | `tests/test_model_loading.py` | 阶段 0/1 环境与模型加载测试 |
| 17:34–17:45 | `src/core/detection.py`、`src/detection/*`、`src/tracking/track_history.py`、`src/tracking/byte_tracker.py` | 阶段 1 检测与跟踪 |
| 17:37 | `tests/conftest.py` | 阶段 1 测试夹具 |
| 18:25 | `.gitignore` | 阶段 1/2 之间 |
| 20:18–20:20 | `src/events/*`、`src/config/event_rules.yaml` | 阶段 2 五类事件规则 |
| 20:45–20:47 | `src/alerting/*`、`src/config/alert_config.yaml` | 阶段 3 统一告警 |
| 20:49 | `templates/index.html` | 阶段 3 前端告警展示 |
| 20:53–20:54 | `tests/test_tracking.py`、`tests/test_event_rules.py`、`tests/test_alert_system.py` | 阶段 1–3 测试 |
| 21:14–21:26 | `src/monitoring/*`、`src/evaluation/metrics.py`、`tests/test_performance.py` | 阶段 4 性能监控与评估工具 |
| 22:00–22:06 | `src/evaluation/dataset_loader.py`、`event_evaluator.py`、`run_evaluation.py`、`final_report.py`、`tests/test_evaluation.py` | 阶段 5 评估流程完善 |
| 22:04 | `data/evaluation/*`（README/模板/指南/.gitkeep） | 阶段 5 数据集目录与标注格式 |
| 22:10 | `output/evaluation/final/*`（6 个报告文件） | 阶段 5H 最终报告 |
| 22:32–22:35 | `run_all_in_one.bat`、`src/all_in_one_system.py`、`src/models/motion/motion_manager.py` | 阶段 5 之后：双击启动改造、框闪烁缓存、光流箭头修复 |

---

## 五、建议的提交划分（尚未执行，需确认）

若要让 Git 历史真实反映阶段成果，可按以下顺序提交（**会把用户原有未提交修改
一并纳入**，因为无法从工作区中区分哪些行由谁写入）：

```bash
# 0. 基线与忽略规则
git add .gitignore pytest.ini
git commit -m "chore(stage0): 添加 pytest 配置与 gitignore"

# 1. 阶段 0：统一数据结构
git add src/core tests/__init__.py tests/conftest.py tests/test_environment.py tests/test_imports.py tests/test_model_loading.py
git commit -m "feat(stage0): 统一 Detection 数据结构与测试框架"

# 2. 阶段 1：检测与跟踪
git add src/detection src/tracking tests/test_tracking.py
git commit -m "feat(stage1): 接入 YOLOv8n + ByteTrack 跟踪"

# 3. 阶段 2：五类事件
git add src/events src/config/event_rules.yaml tests/test_event_rules.py
git commit -m "feat(stage2): 实现五类监控事件规则引擎"

# 4. 阶段 3：告警系统
git add src/alerting src/config/alert_config.yaml templates/index.html tests/test_alert_system.py
git commit -m "feat(stage3): 统一告警（去重/冷却/截图/JSON/Flask）"

# 5. 阶段 4：性能与评估工具
git add src/monitoring src/evaluation/metrics.py src/evaluation/__init__.py
git commit -m "feat(stage4): 性能监控与评估指标工具"

# 6. 阶段 5：评估流程与数据集
git add src/evaluation data/evaluation
git commit -m "feat(stage5): 事件评估流程、标注模板与最终报告"

# 7. 集成与启动脚本（含用户原有修改）
git add src/all_in_one_system.py src/models/motion/motion_manager.py run_all_in_one.bat requirements.txt src/models/alert src/models/trajectory
git commit -m "feat(integration): 主程序集成、双击启动与光流优化"

# 8. 模型权重（如需入库；也可保留不跟踪）
git add yolov8n.pt
git commit -m "chore: 添加 yolov8n 权重"
```

注意：

- 第 7 步包含**改造前就存在的用户修改**，提交前应先确认这些改动是否要一起入库。
- `output/` 已被 `.gitignore` 忽略，最终报告不会被提交。
- 本文件只是建议，**未执行任何 `git add` / `git commit`**。
