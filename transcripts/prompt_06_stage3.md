# 阶段 3 任务书（原始 prompt，逐字）

> **来源与性质**
>
> - 由用户在 2026-11-24 的对话中完整提供，是阶段 3 的**原始任务书**。
> - 以下为逐字原文。

---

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

---

## 落地对照（据会话摘要，非逐字记录）

### 关键决策：为什么没有改 `src/models/alert/`

任务书建议「完善 AlertEventStore / AlertSystem」，并「优先检查现有实现」。
实际检查结论：旧 `src/models/alert/` 的字段模型与阶段 2 的 `Event` **不兼容**，
且该目录带有用户未提交修改。因此：

- **保留旧模块不动**（满足「不删除用户已有未提交修改」「不随意覆盖现有 AlertSystem」）；
- 新建独立包 `src/alerting/`，职责与任务书一致，但不破坏旧代码。

### 新增文件

```text
src/alerting/
├── __init__.py
├── alert.py           # Alert 数据结构（alert_id/event_type/timestamp/track_ids/
│                      #   confidence/description/bbox/region/screenshot_path/
│                      #   severity/status/details）
├── deduplicator.py    # 去重 + 冷却（键 = event_type + sorted(track_ids) + 空间网格）
├── screenshot.py      # 在原帧副本上绘制 bbox/Track ID/事件类型并保存 JPG
├── store.py           # 每条告警独立 JSON + 原子写（temp + os.replace）
├── system.py          # AlertManager：统一 submit_event(event, frame) + 后台队列
└── web.py             # Flask Blueprint（/api/alerts ...）

src/config/alert_config.yaml   # severity 映射、冷却、空间网格、队列容量、输出目录
```

### 与任务书的差异（如实记录）

| 任务书建议 | 实际实现 | 原因 |
|---|---|---|
| 完善既有 `AlertSystem` / `AlertEventStore` | 新建 `src/alerting/`，旧的保持不动 | 旧字段模型不兼容，且有用户未提交修改 |
| JSON 或 SQLite 二选一 | 每条告警一个 JSON 文件 + 原子写 | 避免引入数据库依赖；重启可读；写入不损坏 |
| 队列满时 | 阶段 3 实现为入队；**阶段 4 修复为元数据同步落盘、仅截图可降级** | 阶段 3 原实现队列满会丢记录（阶段 4 审查发现） |

### 主程序调用链

```text
process_thread_func()
  → DetectionPipeline.detect_and_track()
  → EventEngine.process_frame()  → List[Event]
  → AlertManager.submit_event(event, original_frame)
      → Deduplicator（冷却）→ Alert 构造 → severity 映射
      → 截图（后台队列）→ JSON 落盘
  → PerformanceMonitor.add_sample("alert", ...)
```

### 实测（会话摘要，非本次重跑）

```text
真实 E2E：3 条告警 JSON + 3 张截图，文件名一一对应
tests/test_alert_system.py：13 项通过
```
