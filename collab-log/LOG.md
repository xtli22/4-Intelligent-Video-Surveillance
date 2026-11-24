# 协作日志 · video-surveillance-ai-integration

> **过程记录**：从第一天开始记，作为汇报的原材料。
>
> - 记录人：**李晓婷**
> - 工具 / 模型：**OpenCode / DeepSeek V4.1 Flash**
> - 项目：基于 YOLOv8 + ByteTrack 的视频智能监控系统（阶段 0～5）
> - 分支：`refactor/stage0-foundation`
>
> **真实性声明**：本日志中的 commit 哈希、测试数量、性能数字均来自本仓库的
> `git log`、`pytest` 实际输出与 `output/` 下的真实报告；被否决的方案也照实记录。
> prompt 原文见 `collab-log/transcripts/prompt_00` ～ `prompt_07` 与 `prompts.md`，
> 关键命令输出见 `key_outputs.md`。日志与 git 历史不一致时，以 git 与原始输出为准。
>
> **规模**：10 条记录（要求 ≥8）；Bug 档案 3 份（要求 ≥2），其中 `BUG-001` 为
> AI 引入的缺陷（要求至少 1 个）。

---

## 索引

| # | 日期 | 标题 | 关联提交 | 关联档案 |
|---|---|---|---|---|
| 01 | 2026-11-23 | 阶段 0：统一 Detection 数据结构与 pytest 框架 | `62a6e7d` | — |
| 02 | 2026-11-23 | 阶段 0 CUDA 专项：CPU 模式污染 `CUDA_VISIBLE_DEVICES` | `62a6e7d` | — |
| 03 | 2026-11-23 | 阶段 1：YOLOv8n + ByteTrack 接入 | `537cf6b` | — |
| 04 | 2026-11-23 | 阶段 2：五类事件规则引擎 | `a3cb0b8` | — |
| 05 | 2026-11-23 | 阶段 3：统一告警（AI 引入队列丢记录缺陷） | `c5963f9` | `BUG-001` |
| 06 | 2026-11-23 | 阶段 4A：审查与光流优化 | `49f74c8`、`67d9429` | `BUG-001` |
| 07 | 2026-11-23 | 阶段 4B/5：评估体系，无标注不编数 | `270766b` | — |
| 08 | 2026-11-23 | 阶段 5：视频时间戳、检测框闪烁、显存三口径 | `67d9429` | `BUG-002`、`BUG-003` |
| 09 | 2026-11-24 | 补建 Git 历史 + 清理 + 全量验证 | `6a76330`…`33ad796`、`fcb73aa` | — |
| 10 | 2026-11-24 | `AGENTS.md` 与 `collab-log/` 整理 | `1a6e8d4`、`c133f18` | — |

---

## 2026-11-23 #01 阶段 0：统一 Detection 数据结构与 pytest 框架

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：建立统一 `Detection` 结构、`event_rules.yaml` 参数骨架、可用的 pytest 体系。

Prompt（原文）：

> 我认可整体改造计划，请开始实施阶段 0：地基修复 + 测试框架搭建。
>
> 1. 不要为了修复所有历史模块而进行无意义修改。只修复新架构需要调用的模块……
> 6. 统一 Detection 数据结构，明确 bbox、class_name、confidence、track_id 的数据类型和坐标格式。
> 7. 新建 event_rules.yaml，配置五类事件的参数，但不要在阶段 0 就实现所有事件逻辑。
> 8. 建立 pytest 测试框架，增加基础导入测试、环境测试和模型加载测试。

用到的：`tools:read/edit/write/shell` · `pytest` · `git`

过程：

1. 先核对 `src/models/` 与主程序调用点，确认旧模块字段不兼容，且带用户未提交修改。
2. 新建 `src/core/detection.py`：`bbox` 用 xyxy 浮点、`class_name`、`confidence`、`track_id`，提供 `scale()`。
3. 直接跑 `pytest` 时把 `test/` 下 45 个旧手工脚本当成测试收集 → 新增 `pytest.ini`（`testpaths=tests`）排除。
4. 被否决：为「修复所有历史模块」大改 `src/models/` —— 违反「只修新链路需要的模块」。

验证证据：阶段 0 验收时基础测试通过；最终全量 `71 passed / 0 failed / 0 skipped`（236.27s）／提交 `62a6e7d`。

反思：AI 首版没意识到仓库里有两套测试目录，`pytest` 默认会全量收集；prompt 里也没写「新旧测试边界」。

沉淀：`pytest.ini` 固化 `testpaths=tests`；`AGENTS.md` 第 3 节注明 `test/` 不被 pytest 收集。

---

## 2026-11-23 #02 阶段 0 CUDA 专项：CPU 模式污染 CUDA_VISIBLE_DEVICES

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：解决同一 pytest 进程里「先 CPU 推理、后 GPU 推理」导致 CUDA 不可用的问题。

Prompt（原文）：

> Ultralytics 8.3.0 的 ultralytics/utils/torch_utils.py 中，select_device() 在选择 CPU 时会执行：
>
> os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
>
> 这可能导致同一 pytest 进程中，先运行 CPU 推理、再运行 GPU 推理时发生 CUDA 状态污染。

用到的：`tools:read/edit/write/shell` · `pytest` · `torch.cuda`

过程：

1. 复现：同进程先跑 CPU 推理，再查 `torch.cuda.is_available()` → False。
2. AI 首次方案：测试里 `try/finally` 还原环境变量 —— 被否决。Ultralytics 内部多处修改进程环境，靠单点还原不可靠。
3. 改为：所有真实推理测试（含 CPU 回退、GPU 跟踪）都放到独立子进程，主进程不设置该变量。

验证证据：`tests/test_tracking.py::test_model_track_gpu_real`、`test_model_loading.py` 均通过；提交 `62a6e7d`。

反思：这是第三方库的进程级副作用，不是业务 bug；但测试设计必须隔离进程级状态。

沉淀：测试约定写入 `tests/` 实现说明；后续所有 GPU 测试沿用子进程。

---

## 2026-11-23 #03 阶段 1：YOLOv8n + ByteTrack 接入

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：把单帧检测改成「检测 + Track ID」，并把轨迹交给后续事件模块。

Prompt（原文）：

> 将当前主程序中的 YOLOv8n 单帧检测改造成 YOLOv8n + ByteTrack 多目标跟踪，
> 使每个检测目标具有 Track ID，并将跟踪结果传递给后续事件规则模块。
>
> 优先使用 Ultralytics 8.3.0 的 model.track() 接口。

用到的：`tools:read/edit/write/shell` · `ultralytics model.track` · `lapx` · `pytest`

过程：

1. 用 `model.track(persist=True)` 封装 `ByteTrackerWrapper`，模型与跟踪器常驻，避免每帧重建。
2. 新建 `TrackHistoryManager`，按原始视频坐标记录中心点/时间戳并清理过期轨迹。
3. 被否决：每次调用重新加载 YOLO —— 会丢跟踪状态，Track ID 必然跳变。
4. 用合成视频验证 ID 连续性、短时遮挡恢复、多目标 ID 不串。

验证证据：`tests/test_tracking.py` 10 项通过／提交 `537cf6b`。

反思：Track ID 的稳定性只能靠「真实视频 + 遮挡场景」验证，纯 mock 测不出来。

沉淀：`tests/test_tracking.py::test_short_occlusion_recovery` 作为回归基线。

---

## 2026-11-23 #04 阶段 2：五类事件规则引擎

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：在检测/跟踪之上实现违规物品、越线、入侵、徘徊、聚集五类规则。

Prompt（原文）：

> 在现有 YOLOv8n + ByteTrack 的基础上，实现五类事件规则：
> 1. 违规物品检测。2. 越线检测。3. 区域入侵检测。4. 徘徊检测。5. 人员聚集检测。
>
> 必须复用现有 EventEngine 和 Event 数据结构。

用到的：`tools:read/edit/write/shell` · `shapely 式几何` · `pytest`

过程：

1. 先查旧 `rules.json`、`src/models/alert/`、`DangerRecognizer` 的告警入口，确认不能直接复用。
2. 新建 `src/events/`：`Event`、`EventEngine`、`geometry`、`rules/` 五个规则；参数全部进 `event_rules.yaml`（像素坐标）。
3. 明确写清 YOLOv8n 只支持 COCO 类别，违规物品只对「已支持类别」判定，不伪报枪支/烟火。
4. 被否决：把事件直接塞进旧 `DangerRecognizer` 告警链 —— 会与阶段 3 的统一告警重复记录。

验证证据：`tests/test_event_rules.py` 12 项通过（复跑 28.50s）／提交 `a3cb0b8`。

反思：prompt 没写「模型类别边界」，若不主动核实，很容易写出永远触发不了的规则。

沉淀：YAML 内注释标注支持类别；文档写明「需自训练才能覆盖的类别」。

---

## 2026-11-23 #05 阶段 3：统一告警（AI 引入队列丢记录缺陷）

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：把五类 `Event` 统一转成可保存、可查询、可展示的 `Alert`。

Prompt（原文）：

> 将阶段 2 输出的统一 Event 对象转换为可保存、可查询、可展示的 Alert。
>
> 所有五类事件通过同一个入口提交：submit_event(event, frame)

用到的：`tools:read/edit/write/shell` · `Flask test_client` · `pytest`

过程：

1. 审查 `src/models/alert/`：字段模型与 `Event` 不兼容，且存在用户未提交修改 → 不复用、不覆盖。
2. 新建 `src/alerting/`：`Alert`、去重冷却（类型 + `sorted(track_ids)` + 空间网格）、截图、每条一个 JSON（临时文件 + `os.replace` 原子写）、Flask Blueprint。
3. **AI 引入缺陷**：初版把「告警记录 + 截图」整体丢进有界后台队列，队列满时两者一起丢（详见 `BUG-001`）。
4. 被否决：为兼容旧模块而改造 `AlertEventStore` —— 会破坏用户未提交代码。

验证证据：`tests/test_alert_system.py` 13 项通过；真实 E2E 生成 3 条告警 JSON + 3 张截图，文件名一一对应／提交 `c5963f9`。

反思：AI 把「异步」理解成「全部异步」，忽略了告警记录属于不可丢数据；这是本阶段最贵的教训。

沉淀：`BUG-001` 档案；阶段 4 改为「元数据同步落盘、截图异步降级」。

---

## 2026-11-23 #06 阶段 4A：审查与光流优化

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：先定位瓶颈与可靠性问题，再做最小优化。

Prompt（原文）：

> 在修改代码之前，先检查实际源码。
>
> 对于队列满时丢弃最新任务的问题，优先保证告警元数据持久化，截图可以采用降级策略。
> 不要因为截图失败而丢失告警记录。

用到的：`tools:read/edit/write/shell` · `psutil` · `torch.cuda` · `pytest`

过程：

1. 输出 5 个问题：光流 ~38ms/帧、队列满丢记录与截图、JSON 落盘窗口、光流结果与 `DangerRecognizer` 结构错配、帧队列双向丢帧。
2. 先修可靠性：`submit_event` 内同步 `persist()`，队列只放截图，满则降级并计数（见 `BUG-001`）。
3. 再优化光流：`optical_flow_scale=0.5`，在降分辨率灰度上算 Farneback，坐标按比例还原。
4. 被否决：降置信度 / 全局降分辨率 / 关闭告警来换 FPS —— 违反任务书约束，且改变事件语义。

验证证据：光流 38.15 → 9.50 ms/帧；主程序处理 6/60（10%）→ 24/60（40%）；丢帧 ~90% → ~42%／提交 `49f74c8`、`67d9429`。

反思：审查发现的第 2、3 条都是 AI 自己在阶段 3 的设计缺陷，不是既有代码问题。

沉淀：`BUG-001`；性能报告 `output/evaluation/final/performance_summary.csv`。

---

## 2026-11-23 #07 阶段 4B/5：评估体系，无标注不编数

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：建立可复用的事件评估工具，并在没有标注时如实标注「未评估」。

Prompt（原文）：

> 如果当前没有人工标注视频，不得伪造召回率、误报率或 F1-score。
>
> 可以先建立评估工具、标注格式和合成测试数据，真实视频评估需要在获得人工标注后再进行。

用到的：`tools:read/edit/write/shell` · `pytest` · `csv/json`

过程：

1. 新建 `src/evaluation/`：`metrics`、`dataset_loader`、`event_evaluator`、`run_evaluation`、`final_report`。
2. 匹配采用一对一贪心：类型必配 + 时间窗，可选 `class_name` 与 bbox IoU；一个 GT 只配一个预测。
3. 被否决：用 Track ID 跨标注匹配 —— 人工标注 ID 与模型 Track ID 不是同一体系。
4. 无 GT 的类型输出 `not_evaluated`，分母为 0 输出 `N/A`，不填 0 冒充指标。

验证证据：`tests/test_evaluation.py` 13 项通过；`event_metrics.csv` 中违规物品/徘徊/聚集为「尚未评估」，越线 FP=1、入侵 FP=2、单位时长误报 1.25 次/秒／提交 `270766b`。

反思：真实指标缺的是标注数据，不是代码；用合成数据凑指标属于造假。

沉淀：`data/evaluation/ANNOTATION_GUIDE.md` + `output/evaluation/final/` 报告。

---

## 2026-11-23 #08 阶段 5：视频时间戳、检测框闪烁、显存三口径

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：修复真实运行时才暴露的问题，让报告数字可信。

Prompt（原文）：

> 必须以实际源码为依据，不得根据之前的报告直接假设功能正确。
>
> 本阶段的目标是补足真实场景证据，不是继续堆叠功能。

用到的：`tools:read/edit/write/shell` · `OpenCV 4.10` · `pytest`

过程：

1. 事件时间戳原用系统时间 → 改为视频时间轴 `frame_index / video_fps`；无 FPS 才回退系统时间。
2. 每 3 帧检测导致中间帧框消失、画面闪烁 → 缓存 `_last_object_detections`，跳帧继续绘制（见 `BUG-002`）。
3. 光流箭头坐标是浮点，`cv2.arrowedLine` 直接报错 → 绘制前 `int()` 取整（见 `BUG-003`）。
4. 显存报告改为 `allocated` / `reserved` / `nvidia-smi` 三口径，不再混用。
5. 被否决：继续调大 `PROCESS_EVERY` 掩盖 FPS —— 属于「跳帧掩盖性能问题」，任务书禁止。

验证证据：端到端 60 帧采集、24 帧处理、丢帧率 0.4333；`end_to_end_fps 4.01`，光流 11.09ms、检测 10.43ms、事件 0.066ms、告警 1.13ms／提交 `67d9429`。

反思：闪烁这类问题单元测试测不出来，只能靠肉眼 + 真实视频；报告里必须写清「端到端 4～10 FPS 受队列/GIL 限制」。

沉淀：`BUG-002`、`BUG-003`；`performance_summary.csv` 固定三口径显存字段。

---

## 2026-11-24 #09 补建 Git 历史 + 清理 + 全量验证

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：让「什么时候改、改了哪些文件、每次提交做了什么」有据可查。

Prompt（原文）：

> 完成一下Git 的修改记录
>
> 完成一下git历史

用到的：`tools:read/edit/write/shell` · `git` · `pytest`

过程：

1. 先如实记录：改造期间**没有任何提交**，`git reflog` 只有 `clone` 与 `checkout`。
2. 按阶段补建 10 个提交（配置 → 阶段 0～5 → 集成 → 文档 → 权重），提交信息用 UTF-8 临时文件写入。
3. 被否决：把提交时间回填成真实编写时间 —— 会制造「当时就提交了」的假历史。
4. 二次清理 18 项临时产物（fixture 视频、日志、14 个 `__pycache__`、`.pytest_cache`），保留 `output/` 交付物与用户数据。

验证证据：10 个提交 `6a76330`…`33ad796`；`71 passed / 0 failed / 0 skipped`（236.27s）；导入检查 `IMPORT OK`；`git status` 为空；`.gitignore` 逐项 `git check-ignore` 通过。

反思：最大流程问题是改造全过程没有提交，导致只能事后补建、无法区分作者。

沉淀：`collab-log/transcripts/git_history.md`（1.1 存档 + 1.2 提交链）、`change_inventory.csv`。

---

## 2026-11-24 #10 AGENTS.md 与 collab-log 整理

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：给后续协作者一份与真实仓库一致的项目说明，并把过程材料集中到 `collab-log/`。

Prompt（原文）：

> 帮我生成这个AGENTS.md加入到文件中，并git到远程库中，把.md中3.项目结构改一下，
> 参考图片给你的还有我目前的项目结构，不要乱修改我现在的项目结构

用到的：`tools:read/edit/write/shell` · `git push`

过程：

1. 按真实目录写 `AGENTS.md` 第 3 节（含 `core`、`monitoring`、`config`、`collab-log` 等示例图没有的目录）。
2. 被否决：照示例图新增 `.claude/`、`.mcp.json` —— 用户明确要求不乱改现有结构。
3. 用户随后自行精简第 3 节注释并提交 `c133f18`；本次只补日志，不再改动结构说明。
4. `transcripts/` 已迁到 `collab-log/transcripts/`，本日志与 `bugs/` 同目录存放。

验证证据：`AGENTS.md` 提交 `1a6e8d4`；结构精简提交 `c133f18`；推送 `xtli22/refactor/stage0-foundation`。

反思：AI 写的结构说明偏长，用户要的是「够用且不误导」；文档也应先问清篇幅。

沉淀：`AGENTS.md`；`collab-log/LOG.md`；`collab-log/bugs/`。

---

## 附：材料位置

| 材料 | 路径 |
|---|---|
| 本日志 | `collab-log/LOG.md` |
| Bug 档案 | `collab-log/bugs/BUG-001`、`BUG-002`、`BUG-003` |
| prompt 原文（逐字） | `collab-log/transcripts/prompt_00` ～ `prompt_07`、`prompts.md` |
| 关键输出原文 | `collab-log/transcripts/key_outputs.md` |
| Git 历史与改动清单 | `collab-log/transcripts/git_history.md`、`change_inventory.csv` |
| 会话导出（替代 `/export`） | `collab-log/transcripts/session_export.md` |
| 阶段 4 验收报告 | `collab-log/transcripts/stage4_acceptance_report.md` |
| 最终评估报告 | `output/evaluation/final/`（被 gitignore，未入库） |
