# 阶段 1 任务书（原始 prompt，逐字）

> **来源与性质**
>
> - 由用户在 2026-11-24 的对话中完整提供，是阶段 1 的**原始任务书**。
> - 用户随后已确认阶段 0 与 CUDA 专项通过验收，并继续提供阶段 1 清理任务。
> - 以下为逐字原文。

---

阶段 0 和 CUDA 专项修复已经通过验收，现在开始阶段 1：YOLOv8n + ByteTrack 多目标跟踪。

请严格基于当前项目代码实施，不要重写整个项目。

一、开发目标

将当前主程序中的 YOLOv8n 单帧检测改造成 YOLOv8n + ByteTrack 多目标跟踪，使每个检测目标具有 Track ID，并将跟踪结果传递给后续事件规则模块。

二、技术约束

- Python 3.9.13
- PyTorch 2.6.0+cu118
- Ultralytics 8.3.0
- lapx 0.13.1
- YOLOv8n
- RTX 2050 4GB

优先使用 Ultralytics 8.3.0 的 model.track() 接口：

results = model.track(
    frame,
    persist=True,
    tracker="bytetrack.yaml",
    device=0,
    verbose=False
)

请先验证当前版本的实际 API，不要照搬其他版本代码。

三、具体开发任务

1. 新建 src/tracking/byte_tracker.py，实现跟踪封装。
2. 新建 src/detection/detection_pipeline.py，负责 YOLO 检测和跟踪结果转换。
3. 使用阶段 0 的统一 Detection 数据结构。
4. 每个目标至少包含：
   - bbox
   - class_name
   - confidence
   - track_id
5. 记录每个 Track ID 的历史中心点坐标和时间戳。
6. 支持多个目标同时跟踪。
7. 对短暂丢失、重新出现和轨迹清理设置合理处理机制。
8. 将跟踪结果接入 src/all_in_one_system.py 的实际视频处理主循环。
9. 保留原有视频接入、光流检测、Web 界面、画面显示和告警截图功能。
10. 保留原有 CLI 参数，并合理增加跟踪开关或配置参数。

四、性能要求

- 默认使用 RTX 2050 GPU。
- 支持 CPU 回退。
- 不要每帧重复加载 YOLO 模型。
- 不要每帧重新创建跟踪器。
- 不要在同一个持久跟踪流中随意重置跟踪状态。
- 合理控制检测频率。
- 记录检测和跟踪耗时。

五、自动化测试

增加以下 pytest 测试：

1. 跟踪模块能够正常导入。
2. YOLO 模型能够正常加载。
3. model.track() 能够在 GPU 上真实运行。
4. 模型输出能够转换为 Detection。
5. 多目标能够获得不同 Track ID。
6. 连续视频帧能够保持合理的 ID 连续性。
7. 短暂遮挡后能够测试跟踪恢复情况。
8. 轨迹历史记录正确。
9. 跟踪结果能够传递给主程序。

注意：不能只用 mock 代替真实 YOLO 和 ByteTrack 集成测试。纯规则测试可以使用人工构造的数据，但至少要有一项真实视频跟踪测试。

六、测试要求

使用现有 tests/ 测试体系。

CPU 和 GPU 推理仍然使用独立子进程，不能重新引入阶段 0 已修复的 CUDA 状态污染问题。

至少运行：

python -m pytest tests/test_tracking.py -v -s
python -m pytest -v -s

七、阶段 1 验收标准

- YOLOv8n 检测正常。
- ByteTrack 实际运行。
- 多目标获得 Track ID。
- 连续帧具有合理的 ID 连续性。
- 轨迹历史能够正常记录。
- 主程序真正调用跟踪模块。
- 原有视频显示和功能没有被破坏。
- GPU 推理仍然正常。
- 自动化测试全部通过。

完成后暂停，不要进入阶段 2。

请提供：
1. 修改和新增的文件清单。
2. 新的主程序调用链。
3. 真实视频测试结果。
4. Track ID 连续性测试结果。
5. GPU 推理结果。
6. FPS 和检测/跟踪耗时。
7. pytest 通过、失败、跳过数量。
8. 尚未解决的问题。

不要虚构检测效果或测试结果。如果测试视频没有实际包含多目标，就不能声称已经验证多目标跟踪效果。

---

## 落地对照（据会话摘要，非逐字记录）

| 任务书要求 | 实际交付 |
|---|---|
| 1. `src/tracking/byte_tracker.py` | `ByteTrackerWrapper`：`model.track(persist=True, tracker="bytetrack.yaml")` 封装，模型/Track 状态只初始化一次 |
| 2. `src/detection/detection_pipeline.py` | `DetectionPipeline`：YOLO 结果 → `Detection` 转换（bbox/class_name/confidence/track_id） |
| 3. 复用统一 Detection | 使用 `src/core/detection.py`（阶段 0） |
| 5. 历史中心点 + 时间戳 | `src/tracking/track_history.py` 的 `TrackHistoryManager`（含轨迹清理） |
| 6. 多目标 | 真实 2 人视频同时获得 `Track [1, 2]` |
| 7. 丢失/重现/清理 | 遮挡恢复测试通过；历史按最大长度/超时清理 |
| 8. 接入主循环 | `src/all_in_one_system.py` 新增 `_detect_and_track`，在处理线程内调用 |
| 9. 保留旧功能 | 视频接入、光流、Web、显示、截图均保留 |
| 10. CLI | 新增 `--enable_tracking`、`--track_device`，并与 `--enable_ai` 联动 |
| 四、性能 | 模型常驻、跟踪器常驻、`persist=True`；记录检测/跟踪耗时 |
| 五、测试 | `tests/test_tracking.py`，10 项（含真实视频跟踪） |
| 六、子进程隔离 | 沿用阶段 0 的 `_run_py` 子进程模式 |

### 实测记录（会话摘要，非本次重跑）

```text
真实 2 人视频：Track IDs = [1, 2]
连续性：30/30 帧，continuity = 1.0
遮挡后恢复：成功
GPU：RTX 2050，峰值显存约 46MB
tests/test_tracking.py：10 项通过
```
