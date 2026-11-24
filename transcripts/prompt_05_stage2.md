# 阶段 2 任务书（原始 prompt，逐字）

> **来源与性质**
>
> - 由用户在 2026-11-24 的对话中完整提供，是阶段 2 的**原始任务书**。
> - 以下为逐字原文。

---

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

---

## 落地对照（据会话摘要，非逐字记录）

### 新增文件（与任务书建议一致）

```text
src/events/
├── __init__.py
├── event_types.py          # 事件数据结构
├── event_engine.py         # 规则调度 + validate_config
├── geometry.py             # 线段相交 / 点在多边形内
└── rules/
    ├── __init__.py
    ├── base_rule.py
    ├── violation_object_rule.py
    ├── line_crossing_rule.py
    ├── intrusion_rule.py
    ├── loitering_rule.py
    └── gathering_rule.py
```

### 各规则实现要点

| 规则 | 实现要点 |
|---|---|
| 违规物品 | 仅对配置中 `supported_classes`（knife/scissors/bottle/backpack/suitcase/handbag）生效；`unsupported_classes`（gun/fire/smoke）明确声明需自训练模型，不伪造 |
| 越线 | 同一 Track ID 相邻轨迹点与线段做**线段相交**判定；支持 `direction: both/forward/reverse`；冷却防重复 |
| 入侵 | 中心点 + 多边形（射线法）；`allow_classes` 白名单；按 Track ID 记忆「已在区域内」，避免逐帧重复 |
| 徘徊 | 按 Track ID 累计区域内停留时长，叠加 `max_move_distance_px` 判定移动幅度；离开区域重置 |
| 聚集 | 区域内 person 中心点两两距离 < `max_distance_px` 形成簇；`min_count` + `min_duration_seconds` 连续满足才触发 |

### 配置（`src/config/event_rules.yaml`，version 2）

```yaml
version: 2
coordinate_system: pixel        # 统一原始视频像素坐标
global:
  frame_width: 640
  frame_height: 360
violation_object:
  enabled: true
  classes: [knife, scissors, bottle]
  supported_classes: [knife, scissors, bottle, backpack, suitcase, handbag]
  unsupported_classes: [gun, fire, smoke]
  min_confidence: 0.5
  cooldown_seconds: 5
line_crossing:
  enabled: true
  line: [[320, 0], [320, 360]]
  direction: both
  target_classes: [person]
  min_confidence: 0.4
  cooldown_seconds: 1.0
intrusion:
  enabled: true
  polygon: [[0, 0], [640, 0], [640, 360], [0, 360]]
  target_classes: [person]
  allow_classes: []
  min_confidence: 0.4
  cooldown_seconds: 5
loitering:
  enabled: true
  polygon: [[0, 0], [640, 0], [640, 360], [0, 360]]
  target_classes: [person]
  min_duration_seconds: 10.0
  max_move_distance_px: 150.0
  cooldown_seconds: 10
gathering:
  enabled: true
  polygon: [[0, 0], [640, 0], [640, 360], [0, 360]]
  target_classes: [person]
  min_count: 5
  max_distance_px: 80.0
  min_duration_seconds: 3.0
  cooldown_seconds: 10
```

### 主程序集成

```text
帧 → DetectionPipeline.detect_and_track()
   → Detection 列表 + TrackHistoryManager
   → EventEngine.process(detections, track_history, timestamp, frame_size)
   → List[Event]
   → 控制台 logger.info("[事件] ...")
   → PerformanceMonitor.add_sample("event", ...)
```

### 测试与实测（会话摘要，非本次重跑）

```text
tests/test_event_rules.py  12 项通过
真实 E2E：合成视频触发越线事件，输出 [事件] 日志
全量 pytest（阶段 2 时）    通过
```

### 已知限制

1. `validate_config` 会校验**已禁用**规则的参数（禁用 loitering/gathering 仍需合法 `polygon`）。
2. 五类事件的真实视频证据仅覆盖越线、入侵；违规物品/徘徊/聚集在阶段 2 只有单元测试。
3. 事件时间戳当时仍为 wall-clock，阶段 5 才改为视频时间轴秒数。
