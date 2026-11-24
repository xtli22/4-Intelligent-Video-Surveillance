# BUG-001 告警队列满时，告警记录与截图一起丢失

| 项 | 值 |
|---|---|
| 编号 | BUG-001 |
| 发现时间 | 2026-11-23（阶段 4A 代码审查） |
| 引入阶段 | 阶段 3（统一告警系统） |
| 来源 | **AI 引入**：后台队列同时承担「记录持久化」与「截图」 |
| 严重级别 | 高（告警证据静默丢失） |
| 状态 | 已修复（阶段 4） |
| 关联文件 | `src/alerting/system.py` |
| 关联提交 | `c5963f9`（阶段 3）、`49f74c8` / `67d9429`（阶段 4） |
| 关联日志 | `collab-log/LOG.md` #05、#06 |

---

## 1. 现象

视频处理负载升高时，部分告警**既没有 JSON 记录，也没有截图**：

- 内存索引里有 Alert（`get_alert` 能查到）；
- 磁盘 `output/alerts/records/` 没有对应 JSON；
- `output/alerts/screenshots/` 没有图片；
- 程序重启后该告警彻底消失；
- 日志中只有一条「队列已满」，没有其他错误。

## 2. 复现

阶段 3 实现路径（审查报告原文）：

> `submit_event` 只 `store.add`（内存）再入队，队列满时元数据也不落盘。

复现条件：

1. 把 `alert_config.yaml` 的 `max_queue_size` 设为 `1`；
2. 让后台线程来不及消费（或直接把队列占满）；
3. 连续调用 `submit_event()`。

预期：告警记录应保存；实际（旧实现）：入队 `queue.Full` → 任务被丢弃，记录只在内存。

**当前代码**（已修复）用同一构造实测：

```text
alert_created      = True
record_files       = 1 ['alert_1795520993628_70e1420c.json']
queue_dropped      = 1
persist_saved      = 1
screenshots        = 0 []
record.event_type  = line_crossing
record.timestamp   = 1.0
record.shot_path   = None
告警队列已满，跳过截图（元数据已持久化）: alert_1795520993628_70e1420c
```

即：队列满 → 只丢截图，JSON 一定在盘上。

## 3. 假设

1. 后台队列容量有限，`put_nowait` 在满时抛 `queue.Full`；
2. 旧实现把「告警元数据 + 截图帧」打包成一个任务，满时整个任务丢弃；
3. 因此「记录」被当成了可丢弃数据，违反「告警元数据优先持久化」。

## 4. 证据

- 阶段 4A 审查报告表第 2 条：

  > 严重：队列满时告警既丢记录又丢截图 —— `submit_event` 只 `store.add`（内存）再入队，队列满时元数据也不落盘。

- 同表第 3 条：

  > 告警已创建但 JSON 未落盘的窗口 —— 元数据持久化依赖后台线程。

- 当前修复后的代码（`src/alerting/system.py` 第 104–122 行）：先 `self.store.persist(alert)`，
  再把**仅截图**放入队列；`queue.Full` 分支只累加 `queue_dropped` 并记 warning。
- 上述实测输出：`persist_saved=1`、`queue_dropped=1`、`screenshots=0`。

## 5. 根因

可靠性设计与性能优化耦合错了层次：

- 「截图」是重 I/O，适合异步、可降级；
- 「告警 JSON」很轻（KB 级、原子写），且是审计证据，**不可丢**；
- AI 把两者放进同一个有界队列，用同一个丢弃策略，等于把不可丢数据交给了可丢通道。

## 6. 修复

`src/alerting/system.py`：

1. `submit_event`：去重 → 构造 Alert → `store.add`（内存）→ **同步** `store.persist`（原子写）；
2. 后台队列只保留截图任务；
3. `queue.Full` 时：跳过截图、`queue_dropped += 1`、写 warning，元数据不受影响；
4. 截图成功后回写一次 `screenshot_path`（尽力而为，失败只记 warning）。

配套：`AlertManager.shutdown()` 先停线程再 `flush()`，退出时尽量排空截图队列。

## 7. 回归测试

- `tests/test_alert_system.py::test_alert_manager_submit_dedup_screenshot_persist`
  —— 覆盖「提交 → 去重 → 截图 → 持久化」主路径；
- 全量 `pytest`：`71 passed / 0 failed / 0 skipped`（236.27s）；
- 本次针对 `queue.Full` 的构造探针（见第 2 节输出）：记录在盘、截图降级、计数正确。

**已知缺口**：`tests/` 中还没有专门的「队列满」自动化断言。建议补一条用例
（`max_queue_size=1` + 停 worker + 连续提交，断言 JSON 数 = 告警数、`queue_dropped >= 1`）。

## 8. 沉淀

1. 原则：**审计类数据同步落盘，展示类/重 I/O 才异步可降级**。
2. `system.py` 模块 docstring 已写明该分工。
3. 本档案 + `LOG.md` #05/#06 记录了「AI 把全部流程异步化」这一错误决策。
4. 待办：补 `queue.Full` 回归测试（见第 7 节）。
