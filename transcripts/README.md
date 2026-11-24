# transcripts —— 会话与 Git 修改记录导出

本目录是本次改造（阶段 0～5）的**可追溯记录**，包含 Git 现状、改动清单、
prompt 原文与关键输出原文。

## 文件索引

| 文件 | 内容 |
|---|---|
| `README.md` | 本索引与使用说明 |
| `git_history.md` | Git 历史、提交链与规模、原始项目历史、按修改时间的阶段推断 |
| `change_inventory.csv` | 改动文件清单（机器可读：路径/状态/字节数/最后修改时间；为补提交前快照） |
| `prompts.md` | 用户 prompt 原文（逐字）与不可得部分的声明 |
| `key_outputs.md` | 关键命令输出原文（git、pytest、性能、评估、冒烟） |
| `session_export.md` | 关键会话导出（提问 → 处理 → 结论） |
| `stage4_acceptance_report.md` | 阶段 4 验收报告原文（**助手输出**，由用户引用恢复；不是 prompt） |
| `prompt_00_project_task.md` | **总任务书原文**（用户提供，逐字，覆盖阶段 0～4） |
| `prompt_01_stage0.md` | 阶段 0 任务书原文（用户提供，逐字） |
| `prompt_02_stage0_cuda.md` | 阶段 0 CUDA 专项任务书（用户提供，逐字）+ 现有实现核对 |
| `prompt_03_stage1.md` | 阶段 1 任务书（用户提供，逐字） |
| `prompt_04_stage1_cleanup.md` | 阶段 1 清理任务书（用户提供，逐字）+ 未执行的风险评估 |
| `prompt_05_stage2.md` | 阶段 2 任务书（用户提供，逐字）+ 五类规则落地对照 |
| `prompt_06_stage3.md` | 阶段 3 任务书（用户提供，逐字）+ 告警系统落地对照 |
| `prompt_07_stage4.md` | 阶段 4 任务书（用户提供，逐字）+ 性能优化与评估落地对照 |

## 重要前提（请先读）

1. **阶段 0～5 的代码改动已全部提交，共 10 个提交，工作区干净。**
   - 分支：`refactor/stage0-foundation`（基线 `b25963a`，领先 10 个提交，未 push）
   - 提交链、每个提交的内容与改动规模：见 `git_history.md` 第 1.2 节。
   - 需要知道的两点：
     - 提交时间是**补提交的实际时间**（2026-11-24 11:06），不是代码编写时间；
     - 改造期间原本**没有任何提交**（`git reflog` 当时只有 `clone` 与
       `checkout`），这一点作为历史事实保留在 `git_history.md` 第 1.1 节。
   - `output/` 被 `.gitignore` 忽略，`output/evaluation/final/` 的最终报告**未入库**。

2. **阶段 0～4 的 prompt 已全部补全（共 8 份）。**
   - 总任务书（覆盖 0～4）：`prompt_00_project_task.md`（逐字）
   - 阶段 0 任务书：`prompt_01_stage0.md`（逐字）
   - 阶段 0 CUDA 专项：`prompt_02_stage0_cuda.md`（逐字）
   - 阶段 1 任务书：`prompt_03_stage1.md`（逐字）
   - 阶段 1 清理任务书：`prompt_04_stage1_cleanup.md`（逐字，未执行）
   - 阶段 2 任务书：`prompt_05_stage2.md`（逐字）
   - 阶段 3 任务书：`prompt_06_stage3.md`（逐字）
   - 阶段 4 任务书：`prompt_07_stage4.md`（逐字）
   - 阶段 4 的**验收报告（助手输出）**：`stage4_acceptance_report.md`（是输出，不是 prompt）。
   - 阶段 5 任务书与后续追问：本文件 `prompts.md`。

3. **本文档不修改任何代码**，只做记录与导出。

## Git 提交历史在哪里看

- 想看「10 个提交分别做了什么」→ `git_history.md` 第 1.2 节（哈希、时间、规模）
  与第五节（每个提交包含哪些路径）。
- 想看本机原始输出 → `git log --oneline --stat b25963a..HEAD`，
  或 `key_outputs.md`（提交前快照，未经改写）。
- 想恢复未提交时的视角 → `git_history.md` 第 1.1 节与第三节（明确标注为存档快照）。
