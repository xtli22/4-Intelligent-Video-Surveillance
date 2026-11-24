# 阶段 4 验收报告（原文存档）

> **来源与性质说明（重要）**
>
> - 本文是**助手（AI）输出的验收报告**，不是用户 prompt。
> - 它由用户在 2026-11-24 的对话中**整段引用**而恢复，因此是阶段 0～4 中
>   目前唯一可逐字还原的原始输出。
> - 原始会话在阶段 4 结束时被压缩为摘要，除此之外的阶段 0～3 prompt 与输出
>   仍不可得。**不要**把本文当作 prompt 使用。
>
> 对应 prompt：阶段 4 的用户任务书原文已不可得，仅存摘要
> （见 `prompts.md` 最后一节）。

---

## 原文（逐字）

全量 68/68 通过（36 既有 + 13 告警 + 9 性能 + 10 评估）。清理临时产物。

阶段 4 完成。以下是完整验收报告。

# 阶段 4 报告：性能优化与综合评估

## 4A 代码审查结论（先于优化输出）

| # | 问题 | 文件 | 原因与建议 | 处理 |
|---|---|---|---|---|
| 1 | 光流是头号瓶颈：Farneback 光流在全分辨率灰度上计算，~38ms/帧 | `src/models/motion/motion_manager.py` | `calcOpticalFlowFarneback` + `cartToPolar` + `np.mean/max` + Python 逐点循环，占完整系统耗时大头 | ✅ 降分辨率（`optical_flow_scale=0.5`） |
| 2 | 严重：队列满时告警既丢记录又丢截图 | `src/alerting/system.py` | `submit_event` 只 `store.add`（内存）再入队，队列满时元数据也不落盘 | ✅ 元数据同步落盘，截图异步降级 |
| 3 | 告警已创建但 JSON 未落盘的窗口 | `src/alerting/system.py` | 元数据持久化依赖后台线程 | ✅ 随 #2 修复 |
| 4 | 光流结果未被消费：`extract_features` 返回 dict，`DangerRecognizer` 期望对象列表（`.magnitude` 等） | `motion_manager.py` ↔ `danger_recognizer.py` | 语义错配，光流实际未被 `DangerRecognizer` 使用，仅用于可视化 | ⚠️ 记录为已知问题，未改（避免动旧模块） |
| 5 | 帧队列双向丢帧 + 处理线程每帧 `qsize()>5` 丢帧 | `all_in_one_system.py` | 采集/处理双线程 + GIL，端到端受队列调度限制 | ⚠️ 记录，未重构（超出本阶段最小改动） |

## 1. 修改和新增文件清单

### 新增

| 文件 | 职责 |
|---|---|
| `src/monitoring/metrics.py` | `LatencyStats`（均值/P50/P95/最大）、`compute_fps`、`percentile`、`Timer`。 |
| `src/monitoring/performance_monitor.py` | 分阶段 FPS/延迟/帧计数（采集/光流/检测/跟踪/事件/告警/端到端）。 |
| `src/monitoring/resource_monitor.py` | psutil CPU/RAM + PyTorch CUDA 显存采样（GPU 不可用时不崩溃）。 |
| `src/monitoring/__init__.py` | 包导出。 |
| `src/evaluation/metrics.py` | `ConfusionMatrix`、Precision/Recall/F1/FPR。 |
| `src/evaluation/dataset_loader.py` | 标注/预测加载 + Alert/Event→预测记录转换。 |
| `src/evaluation/event_evaluator.py` | 一对一事件匹配 + 每类事件 TP/FP/FN/Precision/Recall/F1 + 单位时长误报率。 |
| `src/evaluation/__init__.py` | 包导出。 |
| `tests/test_performance.py` | 9 项性能监控测试。 |
| `tests/test_evaluation.py` | 10 项评估测试。 |

### 修改

| 文件 | 改动 |
|---|---|
| `src/models/motion/motion_manager.py` | 新增 `optical_flow_scale` 参数，光流在降分辨率灰度上计算（坐标按比例还原），无功能删除。 |
| `src/alerting/system.py` | 告警元数据同步落盘，截图异步执行，队列满时降级跳过截图。 |
| `src/all_in_one_system.py` | 集成 `PerformanceMonitor`/`ResourceMonitor`；分阶段计时（跳过首帧预热）；丢帧计数；报告新增「性能统计」段。 |

## 2. 性能优化前后对比（真实测量）

组件级基准（`real_person_pan.avi` 640×360，GPU，60 帧，同一脚本前后对比）：

| 指标 | 优化前 | 优化后 | 说明 |
|---|---:|---:|---|
| 光流耗时（均值） | 38.15 ms/帧 | 9.50 ms/帧 | 降分辨率，约 4 倍提速 |
| YOLO 检测耗时 | ~11.1 ms/帧 | ~8.7 ms/帧 | 未改动（噪声波动） |
| 事件规则耗时 | ~0.04 ms | ~0.03 ms | 未改动 |
| 告警提交耗时 | ~1.2 ms | ~1.4 ms | 新增同步落盘（可控） |

主程序 headless 端到端（60 帧，GPU，`--process_every 1`）：

| 指标 | 优化前 | 优化后 |
|---|---:|---:|
| 处理帧数 | 6/60（10%） | 24/60（40%） |
| 丢帧率 | ~90% | ~42% |
| 光流延迟 P50 | — | 10.25 ms |
| 检测延迟 P50 | — | 7.71 ms |
| 跟踪延迟 P50 | — | 9.55 ms |
| 事件延迟 | — | 0.033 ms |
| 告警延迟 | — | 1.37 ms |

优化后分阶段 FPS（主程序 headless 报告）：

```text
光流 FPS: 95.88   检测 FPS: 115.45   跟踪 FPS: 102.29
事件 FPS: 29858   告警 FPS: 731.85   端到端 FPS: ~4-10
CPU: 10.4%  进程内存: 994 MB  GPU 显存: 20.22 MB（峰值 46.06 MB）
```

诚实说明：端到端 FPS 仍受「采集线程 30fps 节流 + 帧队列丢帧调度 + GIL 竞争 +
每帧可视化开销」限制，而非纯计算瓶颈。优化后计算已降到 ~10ms/帧，但端到端吞吐
仍约 10 FPS。不把独立检测 FPS（~100）冒充完整系统 FPS。`optical_flow_scale=0.5`
仅影响光流分辨率，不影响五类事件规则（事件规则使用 YOLO 检测与 Track 轨迹，
不使用光流），已通过全量事件测试回归确认。

## 3. 事件评估结果

未伪造任何真实视频评估指标。当前项目没有人工标注视频，因此：

| 事件类型 | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| violation_object | — | — | — | 尚未进行真实视频评估 | | |
| line_crossing | — | — | — | 尚未进行真实视频评估 | | |
| intrusion | — | — | — | 尚未进行真实视频评估 | | |
| loitering | — | — | — | 尚未进行真实视频评估 | | |
| gathering | — | — | — | 尚未进行真实视频评估 | | |

已交付：评估工具（`EventEvaluator` 一对一匹配 + 每类事件指标）、标注格式
（`dataset_loader` 文档）、合成测试数据（10 项单元测试验证匹配与指标计算正确）。
真实视频评估需获得人工标注后进行，届时用 `load_annotations` +
`prediction_from_alert` 直接接入。

## 4. 自动化测试结果

```text
python -m pytest -v     # 68 passed
```

| 项 | 数值 |
|---|---:|
| 新增测试 | 19（性能 9 + 评估 10） |
| 全量通过 | 68 |
| 失败 | 0 |
| 跳过 | 0 |
| 测试耗时 | ~173s |
| 真实 GPU 测试 | 通过（跟踪/事件/告警端到端均在子进程真实 GPU 运行） |

## 5. 系统功能回归确认

- ✅ 视频文件接入正常；摄像头接入逻辑未改动（未破坏）。
- ✅ YOLOv8n 检测、ByteTrack 跟踪正常（Track ID 连续性测试通过）。
- ✅ 五类事件规则正常（12 项事件规则测试通过）。
- ✅ 告警去重/冷却正常（13 项告警测试通过，含可靠性修复后回归）。
- ✅ 截图保存、JSON 持久化正常（元数据同步落盘后记录更可靠）。
- ✅ Flask API 正常（Web API 测试通过）。
- ✅ Web 页面正常（前端仅新增告警展示，原接口保留）。
- ✅ 程序正常停止并释放资源（`stop()` 关闭告警系统、排空队列）。

## 6. 已知问题

1. **端到端 FPS 仍受队列调度 + GIL 限制**：计算已优化到 ~10ms/帧，但采集/处理
   双线程 + 双向丢帧导致端到端约 10 FPS。进一步优化需改为「latest-frame-wins」
   单帧队列、headless 下跳过可视化等（属后续工作，本阶段最小改动）。
2. **光流结果与 `DangerRecognizer` 语义错配**：`motion_manager` 返回 dict，
   `DangerRecognizer` 期望对象列表，光流实际未被消费（仅可视化）。属既有代码问题，
   未在本阶段改动（避免动旧模块）。
3. **采集 FPS 指标含义**：`capture_fps = 采集帧数 / 总运行时长`，会被处理线程
   排空队列的时间拉低，不代表采集线程真实速率（真实约 30fps 节流）。
4. **`validate_config` 校验禁用规则参数（阶段 2 遗留）**：禁用某规则仍需提供
   合法 `polygon` 等字段。
5. **事件评估无真实标注数据**：指标计算与匹配逻辑已就绪并测试，真实召回率/
   精确率需人工标注视频后再评估。
6. **告警级别映射为配置示例**，非经验证的风险评估模型（阶段 3 已说明）。

## 边界确认

- ✅ 未接入 LLM、未更换 YOLO 模型、未重写 ByteTrack、未重写五类事件规则。
- ✅ 未删除旧模块、未删除用户已有修改、未执行 `git reset/checkout/clean`。
- ✅ 光流优化为「降分辨率」并明确记录配置，未删除光流功能；未降低检测置信度、
  未通过大量跳帧掩盖问题、未关闭告警系统。
- ✅ 所有性能数据均为实际测量，无理论值冒充；评估未伪造指标。
- 本次运行产生的临时基准脚本、临时配置、日志、截图、记录、fixture 视频、缓存已清理。

阶段 4 完成，暂停等待验收。

---

## 与当前状态的差异（阅读提示）

本报告写于阶段 4，阶段 5 之后以下事实已发生变化：

| 项目 | 阶段 4 报告 | 当前（阶段 5 完成） |
|---|---|---|
| 测试数 | 68 passed | 71 passed（评估测试 10 → 13） |
| 预测时间戳 | wall-clock | 视频时间轴秒数（`frame_index / video_fps`） |
| GPU 显存口径 | 仅 allocated | allocated / reserved / nvidia-smi 三口径 |
| 评估器 | 无数据类输出 0 | 「尚未评估」+ N/A |
| 数据集目录 | 不存在 | `data/evaluation/` 已建立（无真实数据） |
| Git 提交 | 0 | 仍为 0（全部未提交） |
