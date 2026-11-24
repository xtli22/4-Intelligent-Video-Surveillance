# 阶段 1 · 清理任务书（原始 prompt，逐字）

> **来源与性质**
>
> - 由用户在 2026-11-24 的对话中完整提供，是阶段 1 完成后的**清理任务书**。
> - **未直接执行**：该任务书写于阶段 1 状态，当前工作区已推进到阶段 5，
>   机械执行会删除阶段 3～5 的交付物与用户运行数据。风险评估见文末。
> - 以下为逐字原文。

---

请对当前项目进行一次阶段 1 完成后的清理工作。

**一、清理目标**

清理临时探针、一次性调试脚本、临时基准测试脚本以及运行产生的临时文件。

重点检查：
- 临时 GPU/CUDA 探针脚本。
- 一次性 YOLO/ByteTrack 调试脚本。
- 临时 FPS benchmark 脚本。
- 测试运行产生的视频、截图和输出目录。
- 临时 JSON、日志、缓存文件。
- 不再使用的临时报告和中间产物。

**二、必须保留**

以下内容不得删除：

1. `src/` 下正式源码，包括 Detection、Tracking、DetectionPipeline 和主程序。
2. `tests/` 下正式 pytest 测试文件。
3. `tests/conftest.py` 中可复现的测试素材生成逻辑。
4. `src/config/event_rules.yaml`。
5. `pytest.ini`。
6. `requirements.txt`。
7. 项目正常运行所需的模型、配置和必要资源。
8. 阶段 0 和阶段 1 的正式功能代码。

**三、测试素材处理**

检查 `tests/fixtures/`：

- 如果视频是由测试 fixture 自动生成的，不必保留重复的运行产物。
- 保留真实测试素材生成逻辑。
- 不要删除测试运行所需的静态素材。
- 将临时 E2E 输出放在独立临时目录，不要污染正式测试素材目录。

**四、清理后检查**

1. 检查 Git 工作区，确认没有误删正式源码。
2. 检查 `.gitignore`，合理忽略测试输出、缓存和临时文件。
3. 重新运行：

`python -m pytest tests/test_tracking.py -v`

`python -m pytest -v`

4. 确认阶段 0 和阶段 1 测试仍然全部通过。
5. 检查主程序仍然可以正常导入，跟踪模块仍然可以加载。

**五、执行限制**

- 不修改阶段 1 的核心算法。
- 不修改检测、跟踪参数来追求测试通过。
- 不进入阶段 2。
- 不删除已有未提交的用户修改。
- 不执行 Git reset、checkout、clean 等可能丢失工作区内容的操作。
- 不要为了清理而删除可复现测试所需的文件。

最后输出清理前后的文件变化、删除文件清单、保留文件清单、pytest 结果和主程序导入检查结果。

---

## 为什么没有直接执行

该任务书的前提是「项目刚完成阶段 1」。当前工作区实际状态是**阶段 5 已完成**，
按原文字面清理 `output/` 会删掉：

- `output/evaluation/final/`：阶段 5 的 6 个最终验收报告（交付物）；
- `output/alerts/`：可能是用户自己双击 bat 运行时产生的告警截图与 JSON；
- `output/report_*.txt`：历次真实运行报告（性能证据）。

这些都属于「运行产生的输出」，但**不是阶段 1 的临时垃圾**。任务书自身也要求
「不删除已有未提交的用户修改」，字面执行会与之冲突。

## 当前实际产物盘点（只读检查，2026-11-24）

| 路径 | 数量 | 性质 | 建议 |
|---|---:|---|---|
| `tests/fixtures/*.avi` | 2（`real_person_pan.avi`、`sample_video.avi`） | `conftest.py` 可自动重建 | ✅ 可删 |
| `__pycache__/` | 14 个目录 | Python 缓存，`.gitignore` 已忽略 | ✅ 可删 |
| `.pytest_cache/` | 1 | pytest 缓存，已忽略 | ✅ 可删 |
| `output/report_*.txt` | 6 | 运行报告（性能/验收证据） | ⚠️ 需确认 |
| `output/performance.json` | 1 | 最近一次性能数据 | ⚠️ 需确认 |
| `output/alerts/` | 目录（截图+JSON） | 用户运行产生的告警数据 | ❌ 不建议删 |
| `output/evaluation/final/` | 6 个文件 | 阶段 5 交付物 | ❌ 不得删 |
| `data/evaluation/` | 目录结构+模板 | 阶段 5 交付物 | ❌ 不得删 |
| `transcripts/` | 7 个文件 | 本次会话/任务书存档 | ❌ 不得删 |

## 安全清理方案（待确认）

只删除确定可再生、且不属于任何交付物的内容：

```powershell
# 1. 测试素材（conftest.py 会按需重建）
Remove-Item tests\fixtures\*.avi -Force

# 2. Python / pytest 缓存
Get-ChildItem -Recurse -Directory -Filter __pycache__ |
  Where-Object { $_.FullName -notmatch '\\venv\\' } | Remove-Item -Recurse -Force
Remove-Item .pytest_cache -Recurse -Force
```

不触碰：`output/evaluation/final/`、`data/evaluation/`、`output/alerts/`、
`transcripts/`、`src/`、`tests/*.py`、`tests/conftest.py`、模型权重。

清理后按任务书要求执行：

```bash
python -m pytest tests/test_tracking.py -v
python -m pytest -v
```
