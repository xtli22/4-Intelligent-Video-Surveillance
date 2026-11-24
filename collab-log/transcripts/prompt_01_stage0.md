# 阶段 0 任务书（原始 prompt，逐字）

> **来源与性质**
>
> - 由用户在 2026-11-24 的对话中完整提供，是阶段 0 的**原始任务书**。
> - 属于对总任务书（`prompt_00_project_task.md`）的阶段 0 细化 + 补充约束。
> - 以下为逐字原文。

---

我认可整体改造计划，请开始实施阶段 0：地基修复 + 测试框架搭建。

但请遵守以下补充要求：

1. 不要为了修复所有历史模块而进行无意义修改。只修复新架构需要调用的模块，以及会影响项目正常运行的错误。
2. 保留原有可用的视频接入、YOLOv8n 推理、光流检测、Web 界面和告警截图功能。
3. 先备份或使用 Git 创建独立分支，避免修改后无法恢复。
4. 检查当前环境中 lapx、pytest、psutil 的安装情况，已经安装的不要重复安装。
5. 以当前 Ultralytics 8.3.0 的真实 API 为准，不要使用其他版本的接口示例。
6. 统一 Detection 数据结构，明确 bbox、class_name、confidence、track_id 的数据类型和坐标格式。
7. 新建 event_rules.yaml，配置五类事件的参数，但不要在阶段 0 就实现所有事件逻辑。
8. 建立 pytest 测试框架，增加基础导入测试、环境测试和模型加载测试。
9. 测试 GPU 时必须确认 torch.cuda.is_available()，并使用实际 YOLO 推理验证 GPU，而不只是检查 CUDA 版本。
10. 每次修改后运行对应测试，不允许虚构测试结果。

阶段 0 完成后，请输出：
- 修改了哪些文件。
- 每个文件具体修改了什么。
- 新增了哪些依赖。
- 实际执行的测试命令。
- 测试通过和失败的数量。
- 当前遗留问题。

暂时不要进入阶段 1，等我检查阶段 0 的结果后再继续。

---

## 阶段 0 落地对照（据会话摘要，非逐字记录）

| 任务书要求 | 实际交付 | 验证 |
|---|---|---|
| 6. 统一 Detection 数据结构 | `src/core/detection.py`：`Detection` 含 `bbox`(xyxy, float)、`class_name`(str)、`confidence`(float)、`track_id`(Optional[int])，并提供 `scale()` | `tests/test_imports.py` 等 |
| 7. 新建 `event_rules.yaml` | `src/config/event_rules.yaml`（五类参数骨架，阶段 0 不实现逻辑） | 配置可加载 |
| 8. pytest 框架 | `pytest.ini`、`tests/conftest.py`、`tests/test_imports.py`、`tests/test_environment.py` | 全部通过 |
| 9. 真实 GPU 验证 | `tests/test_model_loading.py`：`torch.cuda.is_available()` + 实际 YOLO 推理（子进程隔离，因 Ultralytics 8.3.0 CPU 模式会设 `CUDA_VISIBLE_DEVICES=-1`） | 通过 |
| 3. 独立分支 | `refactor/stage0-foundation` | 存在（当时未提交，后已补 10 个提交） |
| 1/2/4/5/10 | 只改新架构调用链；保留视频/光流/Web/截图；未重复安装 lapx/pytest/psutil；按 Ultralytics 8.3.0 API | — |

> 已知与任务书的偏差：任务书第 3 条要求「使用 Git 创建独立分支，避免修改后无法恢复」——
> 分支已创建，但**阶段 0～5 的改动当时从未提交**，因此「无法恢复」的风险在改造期间
> 一直存在。**后续已补建 10 个提交，风险已消除**，详见 `git_history.md` 第 1.2 节。
