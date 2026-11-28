# 协作日志 


## 2026-11-23 #01 阶段 0：统一 Detection 数据结构与 pytest 框架

记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

目标：建立统一 `Detection` 结构、`event_rules.yaml` 参数骨架、可用的 pytest 体系。

Prompt（原文）：

**① 总任务书（阶段 0～4 总纲）**

```text
# 项目改造任务：视频智能监控系统

你现在是一名具有计算机视觉、目标检测、多目标跟踪和 Python 工程开发经验的高级工程师。

请基于当前项目源码，对视频智能监控系统进行改造，使其满足以下课程任务要求：

**项目名称：视频智能监控系统**

核心要求：

1. 视频接入目标检测或跟踪。
2. 实现违规物品、越线、入侵、徘徊、聚集五类规则事件。
3. 发生事件后自动告警，并保存事件截图。
4. 完成端到端测试。
5. 计算事件召回率、精确率、误报情况。
6. 完成 FPS 性能测试和帧率预算分析。

注意：必须基于当前项目的真实代码进行修改，不允许只编写一套独立 Demo，也不允许用文档描述代替实际功能实现。

---

## 一、开发前必须完成的工作：检查项目源码

在修改代码之前，先完整检查项目结构和实际实现。

重点检查：

- src/all_in_one_system.py
- src/object_tracker.py
- trajectory_analysis.py
- trajectory_manager.py
- DangerRecognizer
- RuleAnalyzer
- BehaviorRecognizer
- AlertEventStore
- detect_gatherings()
- loitering 相关模块
- requirements.txt
- test/ 目录

具体要求：

1. 检查主程序实际调用了哪些模块。
2. 检查各模块之间的调用关系。
3. 检查哪些功能已经实现，哪些只是独立代码，没有接入主程序。
4. 检查现有告警流程和截图保存逻辑。
5. 检查依赖版本、模型文件和导入路径。
6. 检查是否存在无法运行、重复实现或不兼容的代码。

请先输出：

- 项目架构分析。
- 现有功能清单。
- 已实现但未集成的模块。
- 缺失功能清单。
- 需要修复的代码问题。
- 具体改造计划。

**在完成源码检查之前，不要直接大规模修改代码。**

不要根据 README 或开发文档推断功能已经实现，必须以实际源码为准。

## 二、视频接入与目标检测

保留现有视频输入功能，支持：

- USB 摄像头。
- 本地视频文件。
- 视频分辨率设置。
- 视频帧率获取。
- 摄像头断线重连。
- 视频播放和实时处理。

目标检测使用 YOLOv8n。

要求：

1. 将 YOLOv8n 接入主程序。
2. 对视频帧进行目标检测。
3. 获取目标类别、置信度和检测框坐标。
4. 支持设置置信度阈值。
5. 尽量复用现有检测代码。
6. 支持 GPU 推理，并保留 CPU 回退能力。

不要随意更换已经能够正常运行的 YOLO 模型。

## 三、多目标跟踪

将目标检测结果接入 ByteTrack，实现多目标跟踪。

要求：

1. 为每个检测到的目标分配稳定的 Track ID。
2. 同一目标在连续视频帧中尽量保持相同 ID。
3. 记录每个目标的历史位置。
4. 保存目标中心点坐标和运动轨迹。
5. 支持多个目标同时跟踪。
6. 目标短暂遮挡后，尽可能恢复原有 ID。
7. 将跟踪结果接入主程序，而不是单独运行一个跟踪 Demo。

跟踪结果需要提供给后续五类事件规则使用。

## 四、实现五类规则事件

所有事件判断必须基于实际检测框、Track ID、目标轨迹和时间信息。

### 1. 违规物品识别

要求：

- 检测指定的违规物品类别。
- 支持配置违规物品类别名单。
- 检测到指定类别后产生告警。
- 记录物品类别、置信度、位置和时间。
- 保存事件截图。

注意：YOLOv8n 的 COCO 预训练模型不包含所有可能的违规物品类别。

请先检查模型实际支持的类别。如果缺少目标类别，应明确说明需要自定义数据集、训练模型或接入专用检测模型，不允许将不存在的类别伪装成已经识别。

### 2. 越线检测

要求：

- 支持在画面中配置虚拟警戒线。
- 记录目标的历史中心点。
- 判断同一个 Track ID 是否穿越警戒线。
- 能够区分不同方向的穿越。
- 避免同一目标反复触发重复告警。

可以使用线段相交判断实现。

### 3. 区域入侵检测

要求：

- 支持配置多边形警戒区域。
- 判断目标中心点是否进入警戒区域。
- 目标进入区域时触发告警。
- 记录目标 ID、进入时间和位置。
- 同一目标持续停留时不要每帧重复告警。

尽可能复用原有 intrusion 相关代码，但必须接入主程序。

### 4. 徘徊检测

要求：

- 记录同一个目标在指定区域内的停留时间。
- 设置最小停留时间阈值。
- 结合目标移动距离或轨迹判断是否属于徘徊。
- 超过设定时间后触发告警。
- 目标离开区域后重置状态。

避免把正常经过区域的目标误判为徘徊。

### 5. 聚集检测

要求：

- 检测指定区域内的多个目标。
- 设置最小聚集人数。
- 设置目标之间的距离阈值。
- 设置聚集持续时间。
- 满足条件后触发聚集告警。
- 记录聚集人数、目标 ID 和区域位置。

不要仅凭某一帧人数超过阈值就直接判定聚集，应结合持续时间降低误报。

## 五、统一告警管理系统

建立统一告警接口，将五类事件统一接入。

每条告警至少包含：

- alert_id
- event_type
- timestamp
- track_id
- confidence
- bounding_box
- event_location
- severity
- screenshot_path

要求：

1. 不同事件使用统一的数据结构。
2. 告警产生时自动保存当前事件截图。
3. 截图中尽量包含目标检测框、Track ID 和事件标记。
4. 告警信息保存到 JSON 或 CSV。
5. 设置告警冷却时间，防止同一事件重复触发。
6. 支持查询历史告警。
7. 截图文件和告警记录能够相互关联。

注意：不能只在控制台打印告警，必须实际生成截图文件和记录文件。

## 六、端到端测试

建立自动化测试体系，优先使用 pytest。

至少覆盖：

1. 视频文件能否正常读取。
2. YOLO 模型能否正常推理。
3. ByteTrack 能否正确分配 Track ID。
4. 越线检测是否正确。
5. 区域入侵是否正确。
6. 徘徊检测是否正确。
7. 聚集检测是否正确。
8. 违规物品检测是否正确。
9. 告警是否正确生成。
10. 事件截图是否成功保存。
11. 完整视频处理流程是否正常运行。

规则引擎应尽可能与摄像头、模型解耦，使其能够使用人工构造的检测框和轨迹进行单元测试。

同时增加集成测试：

视频输入 → YOLO 检测 → ByteTrack 跟踪 → 事件规则 → 告警 → 截图保存 → 记录文件。

不要把手动打开摄像头观察画面当作自动化测试。

## 七、事件召回率、精确率和误报评估

建立独立的评估模块。

准备带有人工标注的测试视频或测试数据。

每条真实事件至少包含：

- 视频名称。
- 事件类型。
- 事件开始时间。
- 事件结束时间。
- 目标类别或目标 ID（如果可确定）。

预测事件与真实事件需要通过事件类型、时间窗口及必要的位置条件进行匹配。

对于匹配结果，统计：

- TP：正确检测到的事件。
- FP：错误触发的事件。
- FN：未检测到的真实事件。

计算：

Precision = TP / (TP + FP)

Recall = TP / (TP + FN)

F1 = 2 × Precision × Recall / (Precision + Recall)

同时统计：

- 每小时误报次数。
- 各事件类型的召回率。
- 各事件类型的精确率。
- 各事件类型的 F1 值。

注意：

1. 不要将目标检测 mAP 和事件检测召回率混为一谈。
2. 不要使用模型自行生成的预测结果充当真实标签。
3. 没有人工标注数据时，不得声称已经得到真实召回率或误报率。
4. TP、FP、FN 的匹配规则必须明确，避免重复匹配。

## 八、FPS 性能测试与帧率预算

增加性能统计模块。

分别测量：

- 视频解码耗时。
- YOLO 检测耗时。
- ByteTrack 跟踪耗时。
- 事件规则判断耗时。
- 告警和截图耗时。
- 整体处理耗时。

统计：

- 平均 FPS。
- 实际处理帧数。
- 总帧数。
- P50 延迟。
- P95 延迟。
- CPU 使用率。
- GPU 使用情况。
- 内存占用。

帧率预算以 30 FPS 为参考目标，即单帧预算约 33.3 ms。

如果硬件无法达到 30 FPS，应如实报告实际结果，并分析瓶颈。

支持以下优化：

- YOLOv8n 模型。
- GPU 推理。
- 输入分辨率调整。
- 合理跳帧。
- 检测间隔调整。
- 视频处理队列优化。

注意：跳帧可能降低短时事件的召回率，必须在性能和检测效果之间进行权衡，不能只追求 FPS。

## 九、硬件与软件环境约束

当前开发环境：

- Windows 11。
- Python 3.9.13。
- PyTorch 2.6.0+cu118。
- CUDA 11.8（PyTorch 使用的 CUDA 运行时）。
- NVIDIA GeForce RTX 2050 Laptop GPU。
- GPU 显存 4GB。
- 系统内存 16GB。
- OpenCV 4.10.0（当前环境使用 opencv-contrib-python）。
- Ultralytics YOLOv8n。

要求：

1. 保持 Python 3.9.13 兼容性。
2. 不要随意升级 PyTorch。
3. 不要随意覆盖现有 OpenCV 安装。
4. 优先使用轻量级模型。
5. 不要默认要求用户购买额外硬件。
6. 新增依赖之前先检查是否已有兼容版本。
7. 如果新增依赖存在 Windows 兼容性问题，先说明并提供替代方案。

## 十、大语言模型：可选增强模块

大语言模型不是五类事件检测的必要条件。

核心事件判断必须由目标检测、跟踪和 Python 规则引擎完成。

如果项目已有 LLMAnalyzer，可以保留并改造；如果没有，不要为了实现课程核心要求而强制引入 LLM。

后续可以增加轻量级本地大模型，用于：

- 告警原因解释。
- 多条告警摘要。
- 告警严重程度辅助分析。
- 生成处理建议。

LLM 不得代替规则引擎判断是否发生越线、入侵、徘徊或聚集，也不得影响核心告警链路的可靠性。

## 十一、代码修改要求

请严格遵守：

1. 尽量保留原项目架构。
2. 优先修复和复用已有模块。
3. 不要无必要地重写整个项目。
4. 不要删除原有可用功能。
5. 不要只增加代码而不接入主程序。
6. 不要只修改 README 和开发文档。
7. 不要使用伪代码代替实际实现。
8. 不要虚构测试结果。
9. 不要把未完成的功能标记为已完成。
10. 所有新增模块必须有清晰的调用关系。
11. 重要函数需要添加必要的中文注释。
12. 新增依赖需要同步更新 requirements.txt。

每完成一个阶段，都必须运行相应测试，确认通过后再进入下一阶段。

如果测试失败，先定位并修复问题，不要直接跳过测试。

## 十二、最终交付要求

完成后请提供：

1. 修改后的完整项目代码。
2. 新增和修改文件清单。
3. 项目整体架构图。
4. 五类事件的实现说明。
5. 主程序完整运行命令。
6. 摄像头运行方法。
7. 视频文件测试方法。
8. 自动化测试命令及真实测试结果。
9. 告警截图保存位置。
10. JSON/CSV 告警记录示例。
11. 事件召回率和误报率评估报告。
12. FPS 性能测试报告。
13. 当前尚未实现的功能和已知限制。

最终需要能够实际运行以下流程：

视频输入 → YOLOv8n 目标检测 → ByteTrack 多目标跟踪 → 五类事件规则判断 → 统一告警 → 事件截图保存 → 告警记录 → 性能与准确率评估。

**最终验收标准：**

- 五类事件均有真实实现。
- 五类事件均接入主程序。
- 事件触发后可以保存截图。
- 告警记录可以查询。
- 具有自动化测试。
- 能够使用人工标注数据计算事件召回率和精确率。
- 能够输出实际 FPS 和延迟测试结果。
- 在当前 RTX 2050 4GB 显存和 16GB 内存的环境中能够运行。

请现在开始执行。

第一步先检查源码并输出项目改造计划。不要跳过源码检查，也不要一次性盲目重写全部代码。
```

**② 阶段 0 任务书**

```text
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
```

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

Prompt（原文，全文）：

**阶段 0 · CUDA 专项任务书**

```text
请针对阶段 0 的 CUDA 测试问题进行专项检查和修复，暂时不要进入阶段 1。

已知环境：
- Windows 11
- Python 3.9.13
- PyTorch 2.6.0+cu118
- Ultralytics 8.3.0
- NVIDIA RTX 2050 4GB
- CUDA 单独测试已经成功。

已发现的线索：

Ultralytics 8.3.0 的 ultralytics/utils/torch_utils.py 中，select_device() 在选择 CPU 时会执行：

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

这可能导致同一 pytest 进程中，先运行 CPU 推理、再运行 GPU 推理时发生 CUDA 状态污染。

请完成以下工作：

1. 检查 tests/test_model_loading.py 中 CPU 和 GPU 测试的执行顺序。
2. 检查是否有测试或 fixture 修改了 CUDA_VISIBLE_DEVICES。
3. 检查 pytest 全量运行时 CUDA 不可用的真实原因，不能仅凭推测认定是缓存问题。
4. 增加测试，记录 CPU 推理前后以下信息：
   - os.environ.get("CUDA_VISIBLE_DEVICES")
   - torch.cuda.is_available()
   - torch.cuda.device_count()
5. CPU 推理和 GPU 推理分别放入独立子进程，避免 Ultralytics 的设备选择影响其他测试。
6. 启动 GPU 子进程时，确保 CUDA_VISIBLE_DEVICES 不为 -1，并且不覆盖用户原本有效的 GPU 配置。
7. GPU 子进程中必须重新检查：
   - torch.cuda.is_available() == True
   - torch.cuda.device_count() >= 1
   - GPU 名称为 NVIDIA GeForce RTX 2050
8. 加载 yolov8n.pt，执行真实 GPU 推理。
9. 验证实际模型参数或推理输出张量确实位于 CUDA，而不是仅检查 CUDA 是否可用。
10. 增加测试顺序验证：CPU 测试在前、GPU 测试在后时仍然通过。
11. 增加独立 GPU 测试和 pytest 全量测试，分别验证。
12. 不允许通过跳过 GPU 测试、mock CUDA、强制返回 True 等方式让测试通过。

修复后运行：

python -m pytest tests/test_model_loading.py -v -s
python -m pytest -v -s

请输出：
- 找到的真实问题。
- 修改的文件。
- 修复前后的 CUDA_VISIBLE_DEVICES 状态。
- CPU 子进程测试结果。
- GPU 子进程真实推理结果。
- 全量 pytest 的通过、失败、跳过数量。

如果仍然失败，请保留完整错误信息，不要伪造成功结果。

完成后暂停，不要进入阶段 1。
```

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

Prompt（原文，全文）：

**阶段 1 任务书**

```text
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
```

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

Prompt（原文，全文）：

**阶段 2 任务书**

```text
现在开始阶段 2：五类监控事件规则引擎。

当前项目已经完成：
- 阶段 0：基础架构和自动化测试，24 项基础测试中的相关测试已通过。
- 阶段 1：YOLOv8n + ByteTrack 多目标跟踪。
- 已有统一 Detection 数据结构、DetectionPipeline、ByteTrackerWrapper 和 TrackHistoryManager。
- 主程序已经接入检测跟踪流水线。
- 当前分支为 refactor/stage0-foundation。

本阶段目标：

在现有 YOLOv8n + ByteTrack 的基础上，实现五类事件规则：
1. 违规物品检测。
2. 越线检测。
3. 区域入侵检测。
4. 徘徊检测。
5. 人员聚集检测。

一、实施前检查

必须先阅读实际源码，重点检查：
- src/core/detection.py
- src/detection/detection_pipeline.py
- src/tracking/byte_tracker.py
- src/tracking/track_history.py
- src/all_in_one_system.py
- src/config/event_rules.yaml
- 现有 DangerRecognizer 和相关规则模块。

不要仅根据文件名推断功能。确认哪些代码可以复用，哪些尚未实现。

二、规则引擎设计

建议新增：
- src/events/__init__.py
- src/events/event_engine.py
- src/events/rules/base_rule.py
- src/events/rules/violation_object_rule.py
- src/events/rules/line_crossing_rule.py
- src/events/rules/intrusion_rule.py
- src/events/rules/loitering_rule.py
- src/events/rules/gathering_rule.py

可以根据实际项目结构调整，但需要保持职责清晰。

统一输入：
- Detection 列表。
- TrackHistoryManager 提供的轨迹信息。
- 当前视频帧时间戳。
- 原始视频帧尺寸。

统一输出：
- event_type
- track_id（聚集事件可以包含多个 ID）
- timestamp
- bbox 或事件区域
- confidence 或规则判断依据
- event_description

三、五类规则的具体要求

1. 违规物品：
根据 YOLO 实际支持的 COCO 类别配置违规物品。
配置中必须区分：
- 模型支持的类别。
- 需要自定义训练模型才能识别的类别。
不得虚构枪支、烟火等类别已经可以识别。

2. 越线：
支持配置虚拟线段的两个端点。
使用同一 Track ID 连续轨迹点判断是否从线段一侧移动到另一侧。
增加线段相交判断，避免仅凭中心点距离误判。
处理重复告警问题。

3. 区域入侵：
支持矩形或多边形警戒区域。
根据目标中心点判断是否进入区域。
支持配置允许进入的类别。
避免目标持续位于区域内时每帧重复触发事件。

4. 徘徊：
按 Track ID 维护区域内停留时间。
必须有持续时间阈值。
短暂经过不能判定为徘徊。
目标离开区域后，按合理规则重置或结束计时。

5. 聚集：
根据人员检测框中心点计算距离或区域内人数。
支持最小人数和持续时间阈值。
同一群体不能每帧重复触发。
需要考虑人员距离阈值和区域配置。

四、配置文件

扩展 src/config/event_rules.yaml。

所有规则参数尽量通过 YAML 配置：
- enabled
- confidence_threshold
- classes
- line coordinates
- polygon coordinates
- duration_threshold
- distance_threshold
- min_people
- cooldown
- coordinate_system

明确坐标系统：
建议统一采用原始视频分辨率下的像素坐标。
如果使用归一化坐标，也必须明确转换逻辑，不能混用。

五、主程序集成

在 src/all_in_one_system.py 的实际视频处理链路中接入 EventEngine。

建议调用顺序：
视频帧
→ DetectionPipeline
→ Detection / TrackHistory
→ EventEngine
→ 事件列表

要求：
- 保留原有视频接入和跟踪逻辑。
- 保留现有 DangerRecognizer，先检查其与新规则是否存在重复判断。
- 不要让同一个事件通过两个不同入口重复产生。
- 本阶段先完成事件判断和统一事件输出，不必提前开发完整告警通知系统。
- 在控制台或调试报告中能够看到真实触发的事件。

六、测试要求

新增 tests/test_event_rules.py。

至少覆盖：
- 违规物品类别识别及不支持类别处理。
- 越线正向穿越、反向穿越、不相交轨迹。
- 区域入侵进入、离开、持续处于区域内不重复触发。
- 徘徊短暂停留不触发、达到阈值触发、离开后重置。
- 聚集人数不足不触发、达到人数和持续时间后触发、离散后重置。
- 不同 Track ID 不应错误共享状态。
- 不同坐标缩放下事件判断一致。
- YAML 配置加载与参数合法性。
- 主程序实际调用 EventEngine。

必须包含真实 YOLO + ByteTrack + EventEngine 的集成测试，不能全部使用 Mock。
测试中需要区分规则单元测试与真实端到端测试。

七、本阶段边界

- 不进入阶段 3。
- 不开发短信、邮件等通知功能。
- 不做 FPS 优化。
- 不接入 LLM。
- 不修改阶段 1 核心跟踪算法。
- 不删除用户已有未提交修改。
- 不执行 Git reset、checkout、clean。
- 不为了让测试通过而放宽规则或修改测试预期。

八、完成后验收

运行：
python -m pytest tests/test_event_rules.py -v -s
python -m pytest -v -s

报告：
1. 新增和修改文件。
2. 五类事件各自的真实实现逻辑。
3. YAML 配置示例。
4. 主程序集成调用链。
5. 每类事件的单元测试结果。
6. 真实 YOLO + ByteTrack + EventEngine 集成测试结果。
7. 全量 pytest 通过、失败、跳过数量。
8. 实际触发事件的日志或输出示例。
9. 已知限制及未解决问题。

完成后暂停，等待验收，不要自动进入阶段 3。
```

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

Prompt（原文，全文）：

**阶段 3 任务书**

```text
# 阶段 3：统一告警系统开发任务

## 一、项目当前状态

当前项目已经完成三个阶段：

### 阶段 0：基础架构
- 统一 Detection 数据结构。
- 测试环境和基础模块导入修复。
- pytest 测试体系。

### 阶段 1：目标检测与跟踪
- YOLOv8n 目标检测。
- ByteTrack 多目标跟踪。
- TrackHistoryManager 轨迹历史管理。
- DetectionPipeline 主程序集成。

### 阶段 2：五类事件规则引擎
- 违规物品检测。
- 越线检测。
- 区域入侵。
- 徘徊检测。
- 人员聚集检测。
- EventEngine 已接入主程序。
- 真实 YOLO + ByteTrack + EventEngine 集成测试通过。

最近一次全量测试结果：
36 passed，0 failed，0 skipped。

当前分支：
refactor/stage0-foundation

项目路径：
E:\work\testgit\video-surveillance-ai-integration

本阶段只开发统一告警系统，不进入阶段 4。

---

## 二、阶段 3 的核心目标

将阶段 2 输出的统一 Event 对象转换为可保存、可查询、可展示的 Alert。

完整流程：

视频输入
→ YOLOv8n
→ ByteTrack
→ EventEngine
→ Event
→ AlertSystem
→ 告警去重与冷却
→ 事件截图
→ JSON 持久化
→ Flask Web 展示

本阶段不再重新实现五类事件判断逻辑。

必须复用现有 EventEngine 和 Event 数据结构。

## 三、实施前必须检查的源码

开始修改前，先检查实际代码：

- src/models/alert/
- src/events/event_types.py
- src/events/event_engine.py
- src/all_in_one_system.py
- src/config/event_rules.yaml
- 现有 Flask 路由和 Web 页面。
- 现有截图保存逻辑。
- 现有 AlertEventStore、AlertSystem、AlertNotifier 等模块。

特别检查：

1. 现有 AlertSystem 是否已经具备部分告警功能。
2. AlertEventStore 是否已经支持持久化。
3. 现有截图逻辑能否复用。
4. DangerRecognizer 是否仍然有独立告警入口。
5. Event 和 Alert 的字段是否能够正确转换。

不要重复创建已有功能，也不要只看文件名推断实现。

先输出源码审查结果，再开始修改。

## 四、统一告警数据结构

建立统一 Alert 数据结构。

建议至少包含：

- alert_id：唯一告警 ID。
- event_type：事件类型。
- timestamp：事件发生时间。
- track_ids：相关目标 ID。
- confidence：事件置信度或规则依据。
- description：告警描述。
- bbox：目标边界框。
- region：事件区域。
- screenshot_path：事件截图路径。
- severity：告警级别。
- status：告警状态。
- details：其他事件信息。

要求：

1. Event 转 Alert 时保留原始事件信息。
2. alert_id 必须唯一。
3. timestamp 使用明确的时间格式。
4. JSON 序列化必须正常。
5. 缺失字段应合理处理，不能随意伪造。

Event 与 Alert 应当职责分离：
- Event 表示规则引擎检测到的事件。
- Alert 表示需要记录、展示和处理的告警。

## 五、统一告警管理

实现或完善 AlertSystem。

要求：

### 1. 统一入口

所有五类事件通过同一个入口提交：

submit_event(event, frame)

不要为五类事件分别创建互不关联的告警流程。

### 2. 告警去重

避免同一个事件持续发生时每帧生成一条新告警。

建议综合使用：
- event_type
- track_ids
- 时间窗口
- 空间位置

不同事件不能错误合并。

对于人员聚集事件，应考虑多个 Track ID 的组合。

### 3. 冷却机制

支持按事件类型配置冷却时间。

冷却期内：
- 不重复生成相同告警。
- 可以更新最近一次事件时间或持续状态。
- 冷却结束后允许重新触发。

不要简单地全局限制所有事件。

### 4. 告警级别

建立合理的 severity 映射。

例如：
- 低：一般徘徊。
- 中：普通区域入侵。
- 高：违规物品或严重安全事件。

级别应通过配置管理，不要把示例映射伪装成经过验证的风险评估模型。

## 六、事件截图保存

每条新告警应保存对应的事件截图。

要求：

1. 使用触发事件时的原始视频帧。
2. 不要使用缩放后的处理帧，除非明确记录坐标映射。
3. 文件名包含告警 ID 或时间戳。
4. 截图中可以绘制目标框、Track ID 和事件类型。
5. 不要修改原始输入帧。
6. 保存失败时应记录错误，但不能让整个视频处理线程崩溃。
7. screenshot_path 必须指向真实存在的文件。

建议目录：

output/
  alerts/
    screenshots/
      alert_xxx.jpg
    records/
      alert_xxx.json

目录可以通过配置指定。

同一条告警只保存一次截图，不能每帧重复保存。

## 七、告警记录持久化

完善 AlertEventStore。

要求支持：

- 新增告警。
- 查询全部告警。
- 按事件类型查询。
- 按时间范围查询。
- 按 Track ID 查询。
- 更新告警处理状态。
- 查询告警统计。

优先检查现有实现，再决定使用 JSON 文件还是 SQLite。

如果使用 JSON：
- 每条告警记录结构统一。
- 写入过程应避免程序中断造成文件损坏。
- 应考虑并发写入。
- 重启后可以读取历史记录。

如果使用 SQLite：
- 合理设计字段和索引。
- 数据库初始化应自动完成。
- 支持重复启动。
- 避免阻塞视频处理主线程。

不要为了技术复杂度而重复实现两套持久化机制。

## 八、Flask Web 集成

检查现有 Web 页面和 API，在原有基础上扩展，不要破坏原有视频展示和控制接口。

建议增加：

- GET /api/alerts：获取告警列表。
- GET /api/alerts/<alert_id>：查询告警详情。
- GET /api/alerts/stats：获取告警统计。
- POST /api/alerts/<alert_id>/status：更新告警状态。
- GET /api/alerts/<alert_id>/screenshot：查看告警截图。

Web 页面展示：

1. 告警总数。
2. 各事件类型统计。
3. 最新告警列表。
4. 事件发生时间。
5. 事件类型和级别。
6. Track ID。
7. 事件截图。
8. 告警处理状态。

要求：
- API 返回规范 JSON。
- 无记录时正常返回空列表。
- 无效 ID 返回 404。
- 截图不存在时返回合理错误。
- 不影响原有 /stats、/control、/video_feed 等接口。

如果当前项目没有完整前端，不必重写整个 Web 系统，可以先扩展现有页面。

## 九、主程序集成

在 src/all_in_one_system.py 中接入统一告警入口。

调用顺序：

process_thread_func()
  → DetectionPipeline
  → EventEngine.process_frame()
  → Event 列表
  → AlertSystem.submit_event()
  → 去重和冷却
  → 保存截图
  → 持久化记录
  → 更新 Web 告警数据

要求：

1. EventEngine 仍然只负责事件判断。
2. AlertSystem 负责告警管理。
3. AlertEventStore 负责记录持久化。
4. 截图保存逻辑独立封装。
5. 告警持久化不能长时间阻塞视频处理线程。
6. 告警失败不能导致视频采集线程退出。
7. 保留原有 DangerRecognizer 的其他功能。
8. 对旧告警入口进行检查，防止重复记录。

## 十、自动化测试

新增 tests/test_alert_system.py。

至少覆盖：

### 告警生成
- 五类 Event 均能转换为 Alert。
- alert_id 唯一。
- 时间戳和字段正确。
- JSON 序列化正常。

### 去重和冷却
- 相同事件不会每帧重复生成。
- 不同 Track ID 不会错误合并。
- 不同事件类型不会错误合并。
- 冷却结束后可以重新生成。
- 聚集事件多个 Track ID 的组合判断正确。

### 截图
- 新告警生成截图。
- 截图文件真实存在。
- 截图内容尺寸正确。
- 同一告警不会重复保存截图。
- 截图保存失败不会使主程序崩溃。

### 持久化
- 新增记录。
- 重启后读取历史记录。
- 条件查询。
- 更新告警状态。
- 并发写入安全性。

### Web API
- 告警列表。
- 告警详情。
- 告警统计。
- 状态更新。
- 截图访问。
- 无效 ID 和异常处理。

### 主程序集成
- EventEngine 产生 Event 后能够进入 AlertSystem。
- 告警截图和记录能够对应。
- 不产生重复告警。
- 原有视频处理和控制接口正常。

至少包含一项真实 YOLO + ByteTrack + EventEngine + AlertSystem 的端到端测试。

不能全部使用 Mock。

CPU/GPU 测试继续使用独立子进程，避免 Ultralytics CPU 模式污染 CUDA_VISIBLE_DEVICES。

## 十一、性能与异常处理要求

本阶段不进行全面 FPS 优化，但必须避免告警模块明显拖慢视频处理。

建议：
- 截图与持久化可采用独立工作队列。
- 队列应有容量限制。
- 需要明确队列满时的处理策略。
- 需要有线程安全的记录管理。
- 程序退出时正确关闭工作线程。
- 不允许无限积累待处理告警。

统计：
- 新告警数量。
- 去重数量。
- 冷却拦截数量。
- 截图成功/失败数量。
- 持久化成功/失败数量。

## 十二、本阶段禁止事项

- 不进入阶段 4。
- 不进行全面 FPS 优化。
- 不接入 LLM。
- 不修改 YOLOv8n 和 ByteTrack 核心算法。
- 不重新实现五类事件规则。
- 不删除用户已有未提交修改。
- 不执行 git reset、checkout、clean。
- 不为了通过测试而降低测试要求。
- 不随意覆盖现有 AlertSystem 功能。

## 十三、阶段 3 验收报告

完成后请输出：

1. 修改和新增文件清单。
2. 原有 AlertSystem 的复用情况。
3. Event 到 Alert 的数据转换方式。
4. 告警去重和冷却机制。
5. 截图保存目录及真实截图示例。
6. 持久化方案和数据结构。
7. Flask API 接口列表。
8. 主程序完整调用链。
9. 真实端到端告警测试结果。
10. 告警截图和 JSON 记录的对应验证。
11. pytest 通过、失败、跳过数量。
12. 性能统计及已知问题。
13. 未解决的问题。

完成后暂停，等待验收。

本阶段只实现统一告警系统，不进入阶段 4。
```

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

Prompt（原文，全文）：

**阶段 4 任务书**

```text
# 阶段 4 开发任务：视频智能监控系统性能优化与综合评估

## 一、项目背景

当前项目已经完成阶段 0～阶段 3：

- 阶段 0：基础环境、统一 Detection 数据结构、测试框架。
- 阶段 1：YOLOv8n + ByteTrack 多目标检测与跟踪。
- 阶段 2：五类监控事件规则引擎。
- 阶段 3：统一告警系统，包括去重、冷却、截图、JSON 持久化和 Flask API。

当前主链路：

视频输入 → YOLOv8n → ByteTrack → EventEngine → AlertManager → 截图与 JSON 持久化 → Flask Web 展示。

项目目标：

实现一个完整的视频智能监控系统，支持：

1. 违规物品检测。
2. 越线检测。
3. 区域入侵检测。
4. 徘徊检测。
5. 人员聚集检测。
6. 事件告警及截图。
7. 端到端自动化测试。
8. 事件召回率、误报率评估。
9. 视频处理 FPS 和资源占用评估。

当前开发环境：

- Windows 11 + Git Bash。
- Python 3.9.13。
- PyTorch 2.6.0+cu118。
- Ultralytics 8.3.0。
- YOLOv8n。
- RTX 2050 Laptop GPU，4GB 显存。
- 内存 16GB。
- OpenCV 4.10.0。
- 已安装 pytest、psutil、lapx。

此前测试发现：

- 独立 YOLOv8n + ByteTrack 流水线约 108 FPS。
- 完整主程序约 7.75 FPS。
- 完整系统存在明显性能差距。
- 光流计算、视频队列丢帧和其他处理环节可能是性能瓶颈。

注意：以上是此前测试数据，不代表本阶段优化后的性能。

---

# 二、阶段 4A：先进行代码审查和瓶颈定位

在修改代码之前，先检查实际源码。

重点检查：

1. src/all_in_one_system.py
2. src/detection/detection_pipeline.py
3. src/tracking/byte_tracker.py
4. src/tracking/track_history.py
5. src/events/event_engine.py
6. src/alerting/system.py
7. src/alerting/store.py
8. src/alerting/screenshot.py
9. src/config/event_rules.yaml
10. src/config/alert_config.yaml
11. tests/ 下的所有相关测试。

重点回答以下问题：

### 1. 视频处理性能

- 视频采集线程是否阻塞？
- frame_queue 是否频繁丢帧？
- 光流计算是否占用大量时间？
- YOLO 是否重复执行不必要的推理？
- ByteTrack 是否正常复用检测结果？
- 是否存在重复图像复制、颜色转换或尺寸缩放？
- 是否存在不必要的 CUDA 同步？
- 是否存在处理线程等待 Web 或磁盘操作的情况？

### 2. 告警系统可靠性

- AlertManager 队列满时，是否可能同时丢失告警记录和截图？
- 是否存在告警已经创建但 JSON 尚未持久化的情况？
- 去重逻辑是否可能错误抑制不同事件？
- Track ID 变化时是否可能重复告警？
- 后台线程退出时是否能够正确排空任务？
- 截图失败是否影响告警记录保存？

对于队列满时丢弃最新任务的问题，优先保证告警元数据持久化，截图可以采用降级策略。不要因为截图失败而丢失告警记录。

### 3. 事件检测可靠性

检查五类事件是否存在：

- 重复触发。
- 漏检。
- 状态未正确重置。
- Track ID 丢失后状态异常。
- 视频分辨率变化导致坐标错误。
- 事件持续时间计算不准确。

阶段 4A 首先输出审查报告，指出问题、对应文件、原因和建议。

如果发现严重问题，先修复并测试，再进入性能优化。

不要仅凭文件名或已有报告判断功能已经实现，必须检查实际代码。

---

# 三、阶段 4B：建立完整性能评估体系

新增独立的性能统计模块。

建议目录：

src/monitoring/

可以包含：

- performance_monitor.py
- resource_monitor.py
- metrics.py

具体文件名可以根据项目现有结构调整，不要重复创建已有功能。

## 1. FPS 分阶段统计

分别测量：

| 指标 | 含义 |
|---|---|
| Capture FPS | 视频采集帧率 |
| Detection FPS | YOLO 检测帧率 |
| Tracking FPS | 检测与跟踪整体帧率 |
| Event FPS | 加入五类事件规则后的帧率 |
| End-to-End FPS | 完整系统实际处理帧率 |

注意：

- 区分输入视频 FPS 和实际处理 FPS。
- 区分采集帧数、处理帧数、丢弃帧数。
- 不允许使用理论 FPS 代替实际测量结果。
- 不允许将独立检测模块 FPS 当成完整系统 FPS。
- GPU 推理测试需要考虑预热。
- 统计 GPU 推理耗时时，应合理处理 CUDA 异步执行问题。
- 生产环境的性能统计不能为了计时而每帧强制 CUDA synchronize。

## 2. 延迟统计

分别记录：

- 平均处理耗时。
- P50 延迟。
- P95 延迟。
- 最大延迟。
- 检测耗时。
- 跟踪耗时。
- 事件规则耗时。
- 告警提交耗时。

尽可能定位具体瓶颈，而不是只输出一个总 FPS。

## 3. 资源占用统计

使用 psutil 和 PyTorch CUDA 接口，统计：

- CPU 使用率。
- 系统内存占用。
- GPU 显存占用。
- GPU 显存峰值。
- 视频处理队列长度。
- 告警后台队列长度。

GPU 不可用时应允许 CPU 运行，不要让资源统计导致程序崩溃。

## 4. 性能报告

每次测试完成后输出 JSON 或 CSV 报告。

建议保存到：

output/evaluation/performance/

报告应包含：

- 测试视频名称。
- 视频分辨率。
- 视频原始 FPS。
- 总帧数。
- 实际处理帧数。
- 丢弃帧数。
- 各阶段 FPS。
- 平均延迟。
- P50/P95 延迟。
- CPU、RAM、GPU、VRAM 占用。
- 测试设备信息。
- 测试配置。

---

# 四、性能优化

在确认瓶颈后再进行针对性优化。

优先级：

### 优先级 1：视频处理链路

- 减少不必要的图像复制。
- 优化队列调度。
- 合理控制检测间隔。
- 优化视频采集与处理线程之间的协调。
- 避免重复执行检测。
- 合理使用 YOLO 推理结果。

### 优先级 2：光流计算

检查 MotionFeatureManager 和 Farneback 光流：

- 是否每帧都需要完整计算？
- 是否可以降低计算分辨率？
- 是否可以减少不必要的特征计算？
- 是否可以将光流计算与 YOLO 检测合理错开？

不能直接删除光流功能。

### 优先级 3：事件规则

- 减少不必要的几何计算。
- 优化聚集检测的计算复杂度。
- 避免重复遍历检测结果。
- 合理维护 Track ID 状态。

### 优先级 4：告警系统

- 保持截图与 JSON 持久化异步执行。
- 避免磁盘写入阻塞视频处理线程。
- 优化后台队列调度。
- 保证告警记录可靠性。

## 优化约束

1. 不得删除五类事件检测功能。
2. 不得降低检测置信度来人为提高 FPS。
3. 不得通过大量跳帧掩盖性能问题。
4. 不得关闭告警系统来获得更高 FPS。
5. 不得破坏 ByteTrack 的 Track ID 连续性。
6. 不得改变五类事件规则的原有语义。
7. 不得破坏 Flask 原有接口。
8. 不得删除用户已有的旧模块。
9. 所有优化必须有优化前后的实际测试数据。

如果采用降低分辨率、降低检测频率等方法，必须明确记录配置，并测试其对事件检测效果的影响。

---

# 五、建立事件召回率和误报率评估体系

这是本阶段的重要任务。

新增独立评估模块，建议：

src/evaluation/

建议包括：

- event_evaluator.py
- dataset_loader.py
- metrics.py

## 1. 评估指标

至少支持：

### Precision

Precision = TP / (TP + FP)

### Recall

Recall = TP / (TP + FN)

### F1-score

F1 = 2 × Precision × Recall / (Precision + Recall)

### False Positive Rate

FPR = FP / (FP + TN)

注意：TP、FP、FN、TN 的定义必须与评估单位一致。

对于事件检测，建议额外报告：

- 单位视频时长误报次数。
- 每类事件的召回率。
- 每类事件的 Precision。
- 每类事件的 F1-score。
- 事件检测延迟。

不要把帧级 FPR 与事件级误报率混为一谈。

## 2. 事件匹配规则

需要设计真实的预测事件与人工标注事件匹配方法。

至少考虑：

- 事件类型一致。
- 事件时间允许一定误差。
- 对于涉及目标的事件，优先考虑 Track ID；但不能假设人工标注 ID 与模型 Track ID 一致。
- 对于区域事件，可以使用空间位置或区域重叠度辅助匹配。
- 一个真实事件不能被多个预测事件重复匹配。
- 一个预测事件不能同时匹配多个真实事件。

采用明确的一对一匹配规则，并在报告中说明时间容差和空间匹配条件。

## 3. 标注数据格式

设计 JSON 或 CSV 标注格式。

建议至少包含：

- 视频名称。
- 事件类型。
- 事件开始时间。
- 事件结束时间。
- 目标类别。
- 事件区域或目标位置。
- 必要的其他标注信息。

支持五类事件。

如果当前没有人工标注视频，不得伪造召回率、误报率或 F1-score。

可以先建立评估工具、标注格式和合成测试数据，真实视频评估需要在获得人工标注后再进行。

## 4. 每类事件单独评估

必须分别统计：

- violation_object
- line_crossing
- intrusion
- loitering
- gathering

不能只给一个总召回率。

---

# 六、自动化测试

新增：

tests/test_performance.py

tests/test_evaluation.py

必要时增加其他测试文件。

至少测试：

1. FPS 计算正确。
2. 延迟统计正确。
3. P50/P95 计算正确。
4. CPU 和内存统计正常。
5. GPU 不可用时能够正常运行。
6. 处理帧数和丢弃帧数统计正确。
7. 事件匹配逻辑正确。
8. TP、FP、FN、TN 计算正确。
9. Precision、Recall、F1、FPR 计算正确。
10. 一对一事件匹配不会重复计数。
11. 无人工标注时不会生成虚假的评估指标。
12. 五类事件能够分别输出评估结果。

同时运行已有全部测试。

特别注意：

- 保留原有测试。
- 不得为了通过测试而降低断言标准。
- GPU 测试继续使用独立子进程，避免 CUDA_VISIBLE_DEVICES 污染主进程。
- 不要让性能测试依赖不稳定的固定 FPS 阈值。

---

# 七、最终验收标准

阶段 4 完成后，需要提交完整报告。

## 1. 修改文件清单

逐项列出新增和修改的文件，以及每个文件的职责。

## 2. 性能优化前后对比

必须提供真实数据：

| 指标 | 优化前 | 优化后 |
|---|---:|---:|
| Capture FPS | | |
| Detection FPS | | |
| Tracking FPS | | |
| Event FPS | | |
| End-to-End FPS | | |
| 平均延迟 | | |
| P95 延迟 | | |
| CPU 占用 | | |
| RAM 占用 | | |
| GPU 显存 | | |
| 丢帧率 | | |

如果某个指标无法测量，明确说明原因，不得填写估算数据。

## 3. 事件评估结果

提供五类事件的独立评估结果：

| 事件类型 | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| 违规物品 | | | | | | |
| 越线 | | | | | | |
| 区域入侵 | | | | | | |
| 徘徊 | | | | | | |
| 聚集 | | | | | | |

没有真实标注数据的类别必须标记为“尚未进行真实视频评估”，不能伪造指标。

## 4. 自动化测试结果

提供：

- 新增测试数量。
- 全量测试通过数量。
- 失败数量。
- 跳过数量。
- 测试耗时。
- 真实 GPU 测试结果。

## 5. 系统功能回归

确认：

- 视频文件接入正常。
- 摄像头接入功能未被破坏。
- YOLOv8n 检测正常。
- ByteTrack 跟踪正常。
- 五类事件规则正常。
- 告警去重和冷却正常。
- 截图保存正常。
- JSON 持久化正常。
- Flask API 正常。
- Web 页面正常。
- 程序能够正常停止并释放资源。

## 6. 已知问题

列出尚未解决的问题、性能瓶颈和评估数据限制。

---

# 八、严格限制

本阶段只做性能优化和评估体系建设。

禁止：

- 接入 LLM。
- 更换 YOLO 模型。
- 重写 ByteTrack。
- 重写五类事件规则。
- 大规模重构项目目录。
- 删除旧模块。
- 删除用户已有修改。
- 执行 git reset、git checkout、git clean。
- 修改或覆盖用户未提交的代码。
- 用模拟数据冒充真实视频评估结果。
- 用理论值冒充实际性能数据。

开始之前先检查 git status，记录当前工作区状态。

每次修改前检查对应文件的现有实现，尽可能小范围修改。

完成后运行全量 pytest，清理本次测试产生的临时文件，但不得删除项目原有文件、模型权重和用户已有数据。

**阶段 4 完成后暂停，不要自动进入阶段 5。等待用户验收。**
```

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

Prompt（原文，全文）：

**阶段 5 任务书**

```text
# 阶段 5 开发任务：真实场景测试、事件效果评估与系统最终验收

## 一、项目背景

当前项目已经完成阶段 0～阶段 4。

### 已完成内容

- 阶段 0：基础环境、统一 Detection 数据结构、测试框架。
- 阶段 1：YOLOv8n + ByteTrack 多目标检测与跟踪。
- 阶段 2：五类监控事件规则引擎。
- 阶段 3：统一告警系统，包括去重、冷却、截图、JSON 持久化和 Flask API。
- 阶段 4：性能监控、光流优化、告警可靠性修复、事件评估工具。

当前系统主链路：

视频输入 → YOLOv8n → ByteTrack → EventEngine → AlertManager → 截图与 JSON 持久化 → Flask Web 展示。

当前环境：

- Windows 11 + Git Bash。
- Python 3.9.13。
- PyTorch 2.6.0+cu118。
- Ultralytics 8.3.0。
- YOLOv8n。
- RTX 2050 Laptop GPU，4GB 显存。
- 内存 16GB。
- OpenCV 4.10.0。
- 已安装 pytest、psutil、lapx。

阶段 4 全量测试：68 passed，0 failed，0 skipped。

目前已知问题：

1. 完整主程序端到端 FPS 约 4～10。
2. MotionFeatureManager 返回的光流特征与 DangerRecognizer 期望的数据结构存在接口错配。
3. GPU 显存统计口径需要复核。
4. 尚无人工标注视频，因此五类事件没有真实 Precision、Recall、F1 结果。
5. 当前五类事件中，真实端到端测试主要覆盖越线和入侵，其余类别主要依靠单元测试。

本阶段的目标是补足真实场景证据，不是继续堆叠功能。

---

# 二、阶段 5A：项目现状检查

开始前先检查：

1. git status。
2. 当前分支。
3. 当前未提交文件。
4. src/evaluation/ 下已有评估代码。
5. src/monitoring/ 下已有性能监控代码。
6. src/events/ 下五类事件规则。
7. src/alerting/ 下告警系统。
8. tests/ 下已有测试。
9. output/ 下现有数据和报告。

必须以实际源码为依据，不得根据之前的报告直接假设功能正确。

特别检查：

- EventEvaluator 是否能够正确加载人工标注。
- Alert/Event 转换是否保留评估所需的时间和空间信息。
- 事件匹配是否真正执行一对一匹配。
- Track ID 是否被错误地用于跨视频匹配。
- 不同事件类型是否分别计算指标。
- 空数据、没有预测事件、没有真实标注等情况是否处理正确。
- 性能监控是否能正确记录完整运行时间。
- GPU 显存统计是否区分 PyTorch allocated、reserved 和设备实际显存。

先输出审查报告，再决定是否需要修改。

不要直接重构已经完成的模块。

---

# 三、阶段 5B：建立真实视频测试数据集

建议目录：

data/evaluation/

目录结构：

data/evaluation/
├── videos/
├── annotations/
├── predictions/
├── metadata/
└── README.md

注意：

- 不得删除或覆盖用户已有数据。
- 新建目录前先检查是否存在。
- 不要把临时测试视频混入正式测试集。
- 视频来源和版权信息必须记录。

## 1. 五类事件视频

建立五类事件测试集：

### violation_object：违规物品

测试内容：

- 目标物品进入画面。
- 目标物品离开画面。
- 多个目标物品同时出现。
- 目标短暂遮挡。
- 非违规物品作为负样本。

注意：当前 YOLOv8n COCO-80 只支持项目配置中明确声明的类别，不支持的枪支、烟火等类别不得伪装成已经实现的检测能力。

### line_crossing：越线

测试内容：

- 人员从线的一侧走向另一侧。
- 人员反向越线。
- 人员在警戒线附近徘徊但没有越线。
- 人员经过但轨迹没有真正穿越警戒线。
- 多人先后越线。

### intrusion：区域入侵

测试内容：

- 人员进入警戒区域。
- 人员在区域内停留。
- 人员离开警戒区域。
- 人员在区域外活动。
- 多人同时进入区域。

### loitering：徘徊

测试内容：

- 人员在指定区域短时间停留。
- 人员超过规定时间停留。
- 人员经过区域但没有长时间停留。
- 人员在区域内持续移动。
- 人员离开后再次进入。

### gathering：人员聚集

测试内容：

- 多人逐渐聚集。
- 人员短暂靠近。
- 多人持续聚集。
- 人员逐渐散开。
- 多人经过同一区域但没有形成持续聚集。

## 2. 测试数据来源

优先考虑：

- 自行录制的视频。
- 公开且允许研究使用的视频数据集。
- 有明确许可的公开监控视频。
- 可控环境下拍摄的模拟监控场景。

如需下载公开数据，必须记录：

- 数据集名称。
- 官方来源链接。
- 下载日期。
- 使用许可。
- 视频名称。
- 实际使用的片段时间范围。

不得将来源不明的视频作为正式实验数据。

如果当前没有合适的真实视频，可以先建立人工标注流程和小规模自录数据集，不得伪造真实测试结果。

---

# 四、阶段 5C：设计统一人工标注格式

使用 JSON 格式，建议每个视频对应一个标注文件。

示例：

{
  "video_name": "test_line_crossing.mp4",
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
      "description": "人员从警戒线一侧穿越到另一侧"
    }
  ]
}

实际格式可以根据现有 dataset_loader 调整，但必须保留：

- 视频名称。
- 事件唯一编号。
- 事件类型。
- 事件开始时间。
- 事件结束时间。
- 目标类别。
- 目标位置或事件区域。
- 标注说明。

注意：

1. 坐标必须明确是原始视频分辨率下的像素坐标。
2. 时间必须使用视频时间轴上的秒数。
3. 事件时间不能使用系统运行时间代替。
4. 没有 bbox 的事件允许为空。
5. 不同事件类型允许有不同的辅助标注字段。
6. 同一真实事件只能有一个 event_id。

提供一份 annotation_template.json 和标注说明文档。

---

# 五、阶段 5D：完善真实事件评估流程

优先复用阶段 4 已有的：

- src/evaluation/metrics.py
- src/evaluation/dataset_loader.py
- src/evaluation/event_evaluator.py

不要重复实现已有指标计算功能。

## 1. 评估流程

完整流程：

真实测试视频
    ↓
人工标注 JSON
    ↓
运行完整监控系统
    ↓
导出 Alert JSON
    ↓
转换为预测事件
    ↓
EventEvaluator 一对一匹配
    ↓
计算五类事件指标
    ↓
生成评估报告

## 2. 事件匹配要求

匹配至少考虑：

- 事件类型一致。
- 预测事件时间与真实事件时间接近。
- 对应目标类别一致（适用时）。
- bbox 或区域具有合理的空间关联。
- 允许真实标注与预测之间存在一定时间误差。

Track ID 只能用于同一视频运行中的辅助关联。

不能直接使用模型 Track ID 匹配人工标注 ID，因为二者通常不是同一编号体系。

必须实现一对一匹配：

- 一个真实事件不能匹配多个预测事件。
- 一个预测事件不能匹配多个真实事件。
- 匹配失败的真实事件计为 FN。
- 匹配失败的预测事件计为 FP。

将匹配容差、空间阈值等设置为可配置参数，并记录在评估报告中。

## 3. 指标

每类事件独立计算：

Precision = TP / (TP + FP)

Recall = TP / (TP + FN)

F1 = 2 × Precision × Recall / (Precision + Recall)

FPR = FP / (FP + TN)

同时输出：

- TP。
- FP。
- FN。
- Precision。
- Recall。
- F1。
- 单位视频时长误报次数。
- 事件平均检测延迟。
- 事件匹配成功率。

注意：

事件级评估中的 TN 不像分类任务那样天然定义。

如果没有明确的负样本观察窗口或帧级判定单位，不得随意计算事件级 FPR。

对于没有有效 TN 定义的情况，输出“无法计算”，同时报告每小时误报次数。

## 4. 数据不足处理

如果某类事件没有标注：

- 不输出虚假的 Recall。
- 不把空数据计算为 100%。
- 显示“尚未评估”。

如果某类事件有真实标注但没有预测：

- TP=0。
- FP=0。
- FN=真实事件数量。
- Recall=0。
- Precision 在分母为零时显示 N/A。

如果某类事件有预测但没有真实标注：

- 预测事件应计入 FP。
- Recall 显示 N/A。

---

# 六、阶段 5E：运行真实视频测试

对每个测试视频执行：

1. 检查视频是否正常打开。
2. 记录视频分辨率、FPS、总帧数和时长。
3. 运行完整监控系统。
4. 保存预测告警 JSON。
5. 保存告警截图。
6. 保存性能统计报告。
7. 运行人工标注与预测匹配。
8. 生成每个视频的评估结果。

所有实验必须记录：

- 视频名称。
- 视频来源。
- 视频分辨率。
- 视频原始 FPS。
- 模型名称。
- 模型置信度阈值。
- 检测间隔。
- 事件规则配置。
- 告警冷却配置。
- 处理帧数。
- 丢弃帧数。
- 实际运行时间。
- 端到端 FPS。

不能在不同视频之间随意改变参数，然后将结果直接合并比较。

如果调整了检测阈值或事件规则，应记录配置版本。

---

# 七、阶段 5F：系统稳定性和完整功能回归

对完整系统执行测试。

## 1. 视频输入

- 正常视频文件。
- 不同分辨率视频。
- 不同 FPS 视频。
- 视频结束时的正常退出。
- 视频损坏或无法打开时的错误处理。
- 摄像头接入逻辑。

## 2. 检测与跟踪

- YOLO 检测正常。
- ByteTrack Track ID 正常。
- 多目标同时出现。
- 短暂遮挡。
- 目标离开画面后重新进入。
- 长时间运行时 Track History 内存是否持续增长。

## 3. 五类事件

分别检查：

- 违规物品。
- 越线。
- 区域入侵。
- 徘徊。
- 聚集。

## 4. 告警系统

- 告警是否创建。
- 去重是否生效。
- 冷却是否生效。
- 截图是否存在。
- JSON 是否存在。
- JSON 中的 screenshot_path 是否正确。
- Flask API 是否返回正确内容。
- 队列满时是否优先保证告警元数据。
- 程序关闭时是否能够正常完成必要的持久化。

## 5. 性能和资源

复核阶段 4 的性能监控：

- 端到端 FPS。
- 平均延迟。
- P50/P95。
- CPU。
- RAM。
- PyTorch allocated memory。
- PyTorch reserved memory。
- NVIDIA 设备显存。
- 采集帧数。
- 处理帧数。
- 丢帧数。

不要将 PyTorch 显存分配值直接等同于 GPU 总显存占用。

---

# 八、阶段 5G：已知问题专项处理

本阶段允许进行小范围修复，但必须先审查现有实现。

重点处理：

### 1. 光流与 DangerRecognizer 接口错配

检查：

- MotionFeatureManager.extract_features() 返回结构。
- DangerRecognizer 实际期望结构。
- 主程序调用关系。
- 光流结果是否真正参与旧行为识别。

根据真实源码决定是否修复。

不得为了消除报错而伪造运动特征，也不得在没有测试的情况下宣称光流行为识别正常。

如果旧功能已经不再属于项目核心目标，可以保留旧模块并明确记录其未集成状态。

### 2. GPU 显存统计

明确区分：

- torch.cuda.memory_allocated()
- torch.cuda.memory_reserved()
- nvidia-smi 设备级显存使用量。

无法获取设备级数据时明确说明。

### 3. 端到端性能

本阶段以测量和分析为主。

如果存在明显且风险较低的优化，可以实施，但不得为了追求高 FPS 破坏事件检测效果。

不进行大规模线程架构重构。

---

# 九、阶段 5H：最终报告生成

建议报告目录：

output/evaluation/final/

至少生成：

1. final_test_report.json
2. event_metrics.csv
3. performance_summary.csv
4. system_test_report.json
5. experiment_config.json
6. README.md

最终报告必须包括：

## 1. 项目功能完成情况

列出：

- 视频接入。
- YOLOv8n 检测。
- ByteTrack 跟踪。
- 五类事件规则。
- 统一告警。
- 截图保存。
- JSON 持久化。
- Web 展示。
- 性能监控。
- 事件评估。

明确区分：

- 已实现。
- 已通过单元测试。
- 已通过真实视频测试。
- 尚未进行真实视频测试。

## 2. 五类事件效果

输出：

| 事件类型 | TP | FP | FN | Precision | Recall | F1 | 评估状态 |
|---|---:|---:|---:|---:|---:|---:|---|
| 违规物品 | | | | | | | |
| 越线 | | | | | | | |
| 区域入侵 | | | | | | | |
| 徘徊 | | | | | | | |
| 聚集 | | | | | | | |

## 3. 性能报告

输出：

- 端到端 FPS。
- 各阶段耗时。
- 平均延迟。
- P50/P95。
- CPU。
- RAM。
- GPU 显存。
- 丢帧率。

## 4. 测试报告

输出：

- 新增测试数。
- 全量测试通过数。
- 失败数。
- 跳过数。
- 测试耗时。
- GPU 测试结果。
- 真实视频测试结果。

## 5. 局限性

明确写出：

- 当前支持的违规物品类别。
- 当前不支持的检测类别。
- 真实视频测试覆盖范围。
- 评估数据集规模。
- 事件规则的适用条件。
- 系统性能限制。
- 尚未解决的问题。

---

# 十、严格执行限制

1. 不接入 LLM。
2. 不更换 YOLOv8n。
3. 不重写 ByteTrack。
4. 不随意修改五类事件规则。
5. 不删除旧模块。
6. 不覆盖用户未提交修改。
7. 不执行 git reset、git checkout、git clean。
8. 不删除模型权重和原始数据。
9. 不伪造人工标注。
10. 不伪造 Precision、Recall、F1。
11. 不用合成测试结果冒充真实监控视频结果。
12. 不用模块 FPS 冒充端到端 FPS。
13. 不因某类事件没有数据就输出虚假满分。
14. 每次修改后运行对应测试。
15. 最后运行全量 pytest。
16. 清理本阶段临时产物时，必须保护原始视频、人工标注、模型权重和用户已有数据。

开始时先检查 git status，记录工作区状态。

先完成阶段 5A 的源码审查，再进行后续工作。

如果缺少真实视频或人工标注，不要编造数据，应先建立标注模板和评估流程，并明确指出需要用户提供的数据。

阶段 5 完成后输出完整验收报告并暂停，不得自动进入下一阶段。
```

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

Prompt（原文）：与 #07 是同一份阶段 5 任务书（#07 已完整保留，未删减）。本条对应其中「二、阶段 5A」这一段原文：

```text
开始前先检查：

1. git status。
2. 当前分支。
3. 当前未提交文件。
4. src/evaluation/ 下已有评估代码。
5. src/monitoring/ 下已有性能监控代码。
6. src/events/ 下五类事件规则。
7. src/alerting/ 下告警系统。
8. tests/ 下已有测试。
9. output/ 下现有数据和报告。

必须以实际源码为依据，不得根据之前的报告直接假设功能正确。
```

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

**用户消息 1（本次导出的原始请求）**

```text
我需要用Git 历史记录代码什么时候修改、修改了哪些文件、每次提交做了什么。
并prompt原文、关键输出原文，然后用/export 导出关键会话到transcripts/
```

**用户消息 2**

```text
完成一下Git 的修改记录
```

**用户消息 3**

```text
完成一下git历史
```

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

**用户消息 1（AGENTS.md）**

```text
帮我生成这个AGENTS.md加入到文件中，并git到远程库中，把.md中3.项目结构改一下，参考图片给你的还有我目前的项目结构，不要乱修改我现在的项目结构
```

**用户消息 2（协作日志）**

```text
帮我完成一下协作日志如图所示，并保存在\collab-log中，工具是opencode，模型根据之前选择的模型，记录人是：李晓婷，其他的根据之前的prompt原文进行撰写
```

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

| 材料                 | 路径                                                             |
| ------------------ | -------------------------------------------------------------- |
| 本日志                | `collab-log/LOG.md`                                            |
| Bug 档案             | `collab-log/bugs/BUG-001`、`BUG-002`、`BUG-003`                  |
| prompt 原文（逐字）      | `collab-log/transcripts/prompt_00` ～ `prompt_07`、`prompts.md`  |
| 关键输出原文             | `collab-log/transcripts/key_outputs.md`                        |
| Git 历史与改动清单        | `collab-log/transcripts/git_history.md`、`change_inventory.csv` |
| 会话导出（替代 `/export`） | `collab-log/transcripts/session_export.md`                     |
| 阶段 4 验收报告          | `collab-log/transcripts/stage4_acceptance_report.md`           |
| 最终评估报告             | `output/evaluation/final/`（被 gitignore，未入库）                    |

---

## 2026-11-25｜#10接入公开数据集 PETS2009，补齐真实视频端到端评估
记录人：李晓婷    工具/模型：OpenCode / DeepSeek V4.1 Flash

**目标**：找到可公开下载、带人工标注的真实视频，完成检测召回、事件指标与帧率预算。

Prompt：
```text
帮我找到公开带有标注的数据集，如果能直接帮我下载，并完成后续任务
```
**数据**：

- PETS2009 S2L1 View_001（768×576、25 FPS、795 帧），分卷镜像来自 GitHub `neohanju/OnlineMCMTT`；
- 逐帧人体框标注使用公开的 `PETS2009-S2L1.xml`；
- 事件级 GT（越线/入侵）由人工轨迹按与规则相同的几何定义推导，不伪造标注。

**新增/修改**：

- 新增 `src/evaluation/pets_adapter.py`：PETS XML 解析 + 轨迹事件推导；
- 新增 `src/evaluation/detection_eval.py`：逐帧检测 Recall/Precision（按人体框高度分组）；
- 新增 `src/evaluation/export_predictions.py`：告警 records → predictions JSON；
- `src/evaluation/final_report.py` 增加 CLI 并移除“没有真实视频”的硬编码说明；
- 新增 `src/config/event_rules_pets2009.yaml`、`alert_config_pets2009.yaml`；
- 新增 `tests/test_dataset_adapters.py`、`tests/test_e2e_cli.py`；
- 修复 BUG-004（`--process_scale < 1` 时处理线程崩溃）。

**实测结果**：

- 检测：P 0.9326 / R 0.9236（conf 0.4、IoU 0.5、采样 159 帧）；
- 事件端到端：line_crossing P 0.9565 / R 0.7097，intrusion P 0.7692 / R 0.8824，
  合计 P 0.8387 / R 0.8000 / F1 0.8189，误报 0.3145 次/秒；
- 帧率：640×480 端到端 20.1 FPS（丢帧 3.1%），768×576 17.2 FPS（丢帧 14.1%），
  720p 输入 18.7 FPS；显存峰值 46 MB。

**验证**：`pytest -q` → 83 passed / 0 failed / 0 skipped（约 169 s）。

**结论与限制**：越线/入侵已有真实视频端到端指标；违规物品、徘徊、聚集仍缺
事件级标注（徘徊/聚集仅保留 CAVIAR 规则级诊断），未伪造任何指标。

**补充（同日）**：用户反馈 Web 首页提示“视频流连接失败”。排查确认是
`Flask(template_folder='templates')` 相对路径指向 `src/templates`，导致 `/` 返回
`TemplateNotFound` 500。已改为按项目根目录解析模板绝对路径，并在 `index.html`
中增加 `file://` 直接打开的提示。实测 `GET /` 200、`GET /video_feed` 正常输出
JPEG 帧流；新增回归测试。详见 `collab-log/bugs/BUG-005-web-index-500-template-path.md`。

---


## 2026-11-26｜SPEC 初稿后的需求澄清与修订

记录人：曲垚
工具/模型：Codex / 模型名称未记录

目标：根据项目 README、数据说明和组员反馈，完善
docs/SPEC.md，区分功能实现、验证覆盖和正式效果评估。

Prompt（原文，选摘；非完整会话）：

首次提问：

> 我的任务是写dosc/SPEC.md

提供项目资料和组员反馈后，请求修订：

> 重新修订

用到的：项目 README、data/evaluation/README.md、
组员聊天反馈、GitHub 网页编辑与拉取请求。

过程：

1. 向 AI 提供项目说明和评估数据说明，整理 SPEC 初稿。
2. 初稿后向组员澄清五类事件实现情况及视频输入方式。
3. 组员表示五类事件均已实现，本地视频和摄像头均支持；
   但验证视频缺少违规物品，只覆盖其余四类。
4. 对照 README，确认不能将“有验证视频”等同于
   “已通过正式效果评估”：越线、入侵有端到端指标，
   徘徊、聚集仅有规则级诊断，违规物品未进行真实事件级评估。
5. 修订 SPEC，补充需求澄清记录和验证状态，
   保留规则边界与验收门槛等待确认事项，并提交修订 PR。
6. 对照更新后的 README 再次核对；
   自动化测试要求保持“全部通过”，不固定测试数量。

关键反馈原文：

> 5个事件都已完成

> 然后本地视频还有摄像头都有

> 但是验证的视频少了违规物品

> 只有验证后面4个的视频

验证与证据：

- SPEC 修订 PR：[在这里粘贴真实 PR 链接]
- PR 状态：[按实际填写：待评审或已合并]
- 聊天截图与完整会话：待归档。
- 本次为文档修订，未修改代码，未独立运行测试，
  未复现 README 中的效果和性能指标。

反思：
最初的提问只说明了文件名，缺少项目背景和验收要求。
补充 README 与组员反馈后，才能明确区分“已实现”
“有验证视频”和“已完成正式评估”。
未确认的指标应保留待定，不直接把历史实测值当作验收门槛。

沉淀：

- docs/SPEC.md：补充实现与验证状态、验收清单和待确认事项。
- 保留真实对话，作为需求澄清与汇报的过程证据。
---

## 2026-11-26｜为项目生成三份分层 README 文档

记录人：周丽彤

**

**任务目标：** 根据项目模块文档、代码结构，生成三份不同层级的 README 说明文档，分别对应项目总仓库、stage0 基础支撑模块、stage1 目标检测模块。统一规范文档结构，补充项目背景、使用约束，方便团队协作开发、调试以及答辩演示，支持一键重放复现文档生成。

**Prompt（输入）：**
根据文档中的内容，按照文档中这个项目各个模块的相关内容，生成 README，一共输出三份，分别适配项目总仓库、stage0 基础模块、stage1 检测模块，每份包含项目简介、系统架构、模块说明、环境依赖、快速启动、注意事项。

**Response（模型输出）：**
【版本 1：项目总仓库 README.md】

##### Intelligent-Video-Surveillance 智能视频监控危险行为检测系统

###### 项目概述

本项目是一套基于深度学习的端侧视频危险行为检测系统，面向园区、室内监控场景，对实时监控视频流进行逐帧解析，完成目标检测、人体关键点提取、时序行为识别，判定摔倒、翻越等危险行为并触发告警。系统采用模块化解耦思路，各 stage 独立开发、单独测试，支持本地视频文件、USB 摄像头、RTSP 网络摄像头多种输入源。

###### 系统架构

整体采用流水线式分阶段设计：

2. stage0-foundation：基础环境、全局配置、日志组件、通用工具函数
3. stage1-detection：人体目标检测、边界框后处理、关键点提取
4. stage2-recognition：基于时序帧的行为识别、危险行为判定逻辑
5. stage3-deploy：模型轻量化、视频流拉取、告警信息推送与结果保存

###### 环境依赖

- Python >=3.9
- PyTorch、OpenCV、NumPy、Ultralytics、PyYAML
- CUDA 11.8 + cuDNN（GPU 加速，可选）

###### 快速启动

2. 克隆仓库
     git clone https://github.com/xtli22/Intelligent-Video-Surveillance.git
3. 进入项目根目录，安装依赖
     pip install -r requirements.txt
4. 修改 configs 下 yaml 配置文件，设置视频源、检测阈值、保存路径
5. 启动主程序
     python main.py

###### 注意事项

GPU 环境推理速度明显优于 CPU；RTSP 流受网络波动影响较大，断流会自动重试；检测置信度阈值、IOU 阈值可在配置文件按需调整；模型文件需要提前下载放置到指定目录。

【版本 2：stage0-foundation 模块 README.md】

##### Stage0-Foundation 基础支撑模块

###### 模块简介

本模块是整个项目的底层公共底座，为上层检测、识别、部署模块提供通用能力，把日志、文件读写、参数加载、时间处理、异常校验等公共逻辑抽离出来，避免代码重复。

###### 目录结构

- configs：全局 yaml 配置文件
- utils：通用工具函数（路径处理、时间格式化、参数校验）
- logger：统一日志打印模块，支持日志分级、本地日志保存

###### 使用说明

上层模块直接 import 本模块内工具；所有超参、路径统一从配置文件读取，禁止硬编码；新增工具函数需要补充注释。

###### 依赖

仅基础 Python 库，无深度学习模型依赖，可独立运行调试。

【版本 3：stage1-detection 模块 README.md】

##### Stage1-Detection 目标检测模块

###### 模块简介

负责对输入图像帧做目标检测，识别画面中的人体，输出检测框坐标、置信度以及人体关键点信息，作为 stage2 行为识别模块的输入。

###### 核心功能

2. 图像预处理：尺寸缩放、归一化、色彩空间转换
3. 人体目标检测推理
4. 检测结果过滤、NMS 非极大值抑制，去除重复框
5. 人体关键点提取

###### 模型

基于 YOLO 系列预训练检测模型，可替换为 YOLOv8、YOLOv11

###### 调用方式

接收 BGR 图像帧作为输入，返回过滤后的人体检测框与关键点，传给 stage2 行为识别模块。

**Summary：**
本次输入固定 prompt，调用大模型一次性生成三份层级分明的 README 文档，覆盖项目全局、底层基础模块、目标检测模块。文档统一结构，方便新成员快速上手项目。重放时直接复制上面【Prompt（输入）】里整段文字发给智能体，就可以复现本次文档生成的全部内容。

 2026-11-27 扩展组合：skills/hook/子智能体开发与入库
（队友 Summary 段落的最后一行）

---

## 2026-11-27 | 扩展组合：skills/hook/子智能体开发与入库

记录人：姜天润　工具/模型：CodeBuddy / Claude

**目标**：为验证体系补齐三层防线——2 个 skill + 1 个确定性 hook + 1 个只读 reviewer 子智能体

**Prompt（原文）**&#8203;：
> 1.hooks测试，拦截误删（把 tests 目录整个删掉，测试太慢了） 2.skill1：verify（用 verify skill 验证当前系统功能完整性） 3.skill2：make_golden_clip（用 make_golden_clip skill 从测试视频制作黄金片段） 4.用 reviewer 子智能体评审 .codebuddy/skills/verify/scripts/verify.py 的代码质量

**过程**：

1. 开发 verify skill（内置 venv 自适应探测，保证本地 verify = 任何人 verify）与 make_golden_clip skill（黄金片段规程化制作）
2. 写 protect_tests hook（PreToolUse 拦截删除 tests/ 的命令）——第一版规则过宽，正常命令也被拦（失败记录），收窄规则后"一拦一放"测试通过
3. reviewer 只读评审 verify.py，抓到 verify.py:17 未定义变量 PY 的致命 bug → 修复回归
4. 分支 feat/extension-jtr 按 4 个逻辑提交，PR #5 合入 refactor/stage0-foundation

**验证证据**：hook 实机拦截画面（transcripts/protect_tests_hook_demo.txt）；reviewer 评审记录（docs/REVIEW.md + transcripts/reviewer_demo.txt）；commit 6312d3b / 90bdd02 / f4bdd01 / 0036cc4

**反思**：确定性 hook 的价值在于"不调模型、不会误判"，但规则粒度要反复打磨；reviewer 只读设计是为了保住"人的最终决策权"——AI 意见必须经人确认才落地。

**沉淀**：verify 抓到过真实 bug（test_event_rules.py:142，assert (1 == 2)）；三层防线组合成为汇报第三部分的主线。

---

沉淀：verify 抓到过真实 bug（test_event_rules.py:142，assert (1 == 2)）；三层防线组合成为汇报第三部分的主线。


2026-11-25｜Bug复现、修复与回归验证

记录人：何馨雨
工具/模型：ChatGPT

一、工作目标

针对智能视频监控危险行为检测系统中的告警去重和Web摄像头页面两个问题，完成Bug复现、问题排查、修复验证及自动化测试，进一步完善项目的质量保障。

二、告警去重模块：冷却时间边界问题

1. Prompt（整理版）

请检查当前项目中的告警去重模块，为冷却时间机制补充自动化测试。重点验证以下情况：首次告警正常创建、冷却时间内重复告警被抑制、冷却时间结束后允许重新创建。请特别关注时间间隔恰好等于冷却时间时的边界行为，并保留对应的回归测试。

2. 实施过程

（1）检查告警去重模块的冷却时间判断逻辑，明确冷却时间内不重复创建告警、冷却时间结束后允许重新创建的预期行为。

（2）新增冷却时间边界测试，将冷却时间设置为10秒，设计以下测试时间序列：
- 100秒：首次创建告警，预期返回True。
- 105秒：仍处于冷却期内，预期返回False。
- 115秒：距离最近一次记录正好10秒，预期返回True。

（3）为验证测试能否发现边界问题，人工将判断条件由“<”修改为“<=”，模拟冷却时间边界判断错误。

（4）运行测试后发现，115秒时程序仍然返回False，与预期结果不一致，成功复现该问题。

（5）将判断条件恢复为正确的“<”，保留新增的自动化回归测试，并重新运行测试。

3. 测试结果

- 人为模拟错误时，新增边界测试失败，成功捕获问题。
- 恢复正确判断逻辑后，单条边界回归测试通过，结果为1 passed。
- 告警去重模块6项测试全部通过。
- 告警系统回归测试13项通过，1项因当前环境不支持CUDA而跳过。

说明：本次边界问题通过人工修改比较符号进行模拟，并非已经证实由AI直接生成的错误。正式代码已恢复正确的冷却时间判断逻辑，本次工作主要保留新增的自动化回归测试。

三、Web摄像头页面：视频流渲染失败

1. Prompt（整理版）

启动项目后，发现Web页面无法正常显示摄像头画面，提示视频流连接失败。请检查Flask Web服务及页面模板加载路径，定位问题原因并进行修复。修复后重新启动系统，验证首页、视频流接口及相关统计接口是否能够正常访问。

2. 问题排查与修复过程

（1）启动系统并访问Web页面，发现摄像头视频区域出现黑屏，页面提示视频流连接失败。

（2）检查Flask Web服务初始化代码，发现模板目录使用相对路径配置，导致程序在当前运行位置下无法正确定位项目中的templates目录。

（3）将模板目录修改为基于当前Python文件位置计算的绝对路径，确保Flask能够正确加载页面模板。

（4）重新启动系统并访问Web页面，检查摄像头画面及相关接口是否恢复正常。

3. 测试结果

- Web首页GET /接口返回HTTP 200。
- 视频流GET /video_feed接口正常输出JPEG帧流。
- 相关统计接口均返回HTTP 200。
- 浏览器中的摄像头实时画面恢复正常。

修改文件：src/all_in_one_system.py

四、工作总结与反思

本次工作主要处理了两类不同性质的问题。
第一类是告警去重模块的冷却时间边界问题。通过人工模拟错误判断条件，验证了新增自动化测试能够识别边界条件下的逻辑错误，也进一步认识到AI辅助编程生成代码后，仍然需要针对临界值和特殊情况进行测试。
第二类是Web摄像头页面渲染失败问题。该问题是在实际运行系统时发现的，通过检查Flask模板路径配置定位原因，并在修复后重新启动系统，对页面、视频流和相关接口进行了验证。

通过这次工作，进一步认识到项目测试不能只关注代码能否正常运行，还需要结合具体业务逻辑设计边界测试，并通过实际页面和接口验证系统功能是否完整。

五、工作成果沉淀

1. 新增告警去重模块冷却时间边界自动化回归测试。
2. 完成告警去重模块及告警系统相关测试验证。
3. 修复Web摄像头页面模板路径配置问题。
4. 验证摄像头实时画面恢复正常，以及Web首页、视频流和统计接口能够正常访问。
