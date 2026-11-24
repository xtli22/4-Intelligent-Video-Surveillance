# Git 历史与改动记录

> 数据来源：本机实际执行 `git log` / `git reflog` / `git status` / `git diff --stat` /
> `git ls-files --others` 与文件系统 `LastWriteTime`。
> 采集时间：2026-11-24（工作区状态截至采集时刻）。

---

## 一、核心结论

**阶段 0～5 的改动已全部提交，共 10 个提交，工作区干净。**

补充说明（历史事实）：在上述提交创建之前，改造期间**没有任何提交**，
`git reflog` 仅有 `clone` 与 `checkout` 两条记录。本节记录的是补提交之后的状态；
第 1.1 节保留了补提交前的原始证据。

### 1.1 补提交前的事实（存档）

| 检查项 | 当时结果 |
|---|---|
| 当前分支 | `refactor/stage0-foundation` |
| 分支指向 | `b25963a first commit`（与 `main` 相同） |
| 提交数量 | 6 个，全部为 2025-04-03 原始导入，信息均为 `first commit` |
| `git stash list` | 空 |
| 未提交改动 | 已跟踪修改 11 个，未跟踪 57 个 |

因此当时：

- 「代码什么时候修改」→ 只能靠文件 mtime 推断；
- 「每次提交做了什么」→ 无数据。

### 1.2 补提交后的提交链

| # | 提交 | 时间 | 说明 | 改动 |
|---|---|---|---:|---:|
| 1 | `6a76330` | 2026-11-24 11:06 | chore: 添加 pytest 配置与 .gitignore | 2 文件 +35 |
| 2 | `62a6e7d` | 2026-11-24 11:06 | feat(stage0): 统一 Detection 数据结构与测试框架 | 7 文件 +630 |
| 3 | `537cf6b` | 2026-11-24 11:06 | feat(stage1): 接入 YOLOv8n 检测与 ByteTrack 跟踪 | 6 文件 +1087 |
| 4 | `a3cb0b8` | 2026-11-24 11:06 | feat(stage2): 实现五类监控事件规则引擎 | 13 文件 +1556 |
| 5 | `c5963f9` | 2026-11-24 11:06 | feat(stage3): 统一告警系统（去重/冷却/截图/JSON/Flask） | 10 文件 +1411 −2 |
| 6 | `49f74c8` | 2026-11-24 11:06 | feat(stage4): 新增性能监控与指标工具 | 6 文件 +541 |
| 7 | `270766b` | 2026-11-24 11:06 | feat(stage5): 事件评估流程、标注模板与报告生成 | 13 文件 +954 |
| 8 | `67d9429` | 2026-11-24 11:06 | feat(integration): 主程序接入全链路与双击启动 | 10 文件 +645 −168 |
| 9 | `4262899` | 2026-11-24 11:06 | docs: 添加改造记录、prompt 存档与 Git 历史说明 | 15 文件 +3892 |
| 10 | `33ad796` | 2026-11-24 11:06 | chore: 添加 YOLOv8n 权重 | 1 文件（二进制） |

> 提交时间是**补提交的实际时间**（2026-11-24 11:06），不是代码编写时间。
> 代码真实修改时间见第四节的文件 mtime 时间线。
> 如需要，可用 `GIT_AUTHOR_DATE`/`GIT_COMMITTER_DATE` 回填到真实编写时间，
> 但本次未做，以免制造「历史当时就提交了」的假象。

---

## 二、原始项目历史（2025-04-03，6 个提交）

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

## 三、当时的工作区改动清单（现已全部提交）

> 本节内容为补提交前的快照，用于追溯「改了哪些文件、改了多少」。
> 现在已经全部进入第一节的 10 个提交，工作区为空。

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

## 五、已执行的提交划分

已按阶段创建 10 个提交（哈希与规模见 1.2 节），实际分组如下：

| # | 提交内容 | 包含路径 |
|---|---|---|
| 1 | pytest 配置与忽略规则 | `.gitignore`、`pytest.ini` |
| 2 | 阶段 0 数据结构与测试框架 | `src/core/`、`tests/__init__.py`、`tests/conftest.py`、`tests/test_environment.py`、`tests/test_imports.py`、`tests/test_model_loading.py` |
| 3 | 阶段 1 检测与跟踪 | `src/detection/`、`src/tracking/`、`tests/test_tracking.py` |
| 4 | 阶段 2 五类事件 | `src/events/`、`src/config/event_rules.yaml`、`tests/test_event_rules.py` |
| 5 | 阶段 3 告警系统 | `src/alerting/`、`src/config/alert_config.yaml`、`templates/index.html`、`tests/test_alert_system.py` |
| 6 | 阶段 4 性能监控与指标 | `src/monitoring/`、`src/evaluation/metrics.py`、`tests/test_performance.py` |
| 7 | 阶段 5 评估流程与数据集 | `src/evaluation/`（其余文件）、`data/evaluation/`、`tests/test_evaluation.py` |
| 8 | 集成与启动 | `src/all_in_one_system.py`、`src/models/motion/motion_manager.py`、`run_all_in_one.bat`、`requirements.txt`、`src/models/alert/`、`src/models/trajectory/` |
| 9 | 文档记录 | `transcripts/` |
| 10 | 模型权重 | `yolov8n.pt` |

注意事项（如实记录）：

1. **第 8 个提交包含改造前就存在的用户修改**（`src/models/alert/`、
   `src/models/trajectory/`、`requirements.txt`、`run_all_in_one.bat`）。
   工作区无法区分这些行由谁写入，因此一并入库。
2. **第 5 个提交包含 `templates/index.html` 的改造前改动**，不只是阶段 3 的前端告警展示。
3. `output/` 被 `.gitignore` 忽略，`output/evaluation/final/` 的 6 份最终报告
   **没有进入 Git**。如需入库，需在 `.gitignore` 中加 `!output/evaluation/final/`。
4. 提交时间统一为 2026-11-24 11:06（补提交时间），未回填到真实编写时间。
5. 未执行 `git reset` / `git checkout` / `git clean`，未改写任何历史提交。
6. 提交后 `git status` 为空，工作区干净。
