# BUG-002 每 3 帧检测导致检测框闪烁

| 项 | 值 |
|---|---|
| 编号 | BUG-002 |
| 发现时间 | 2026-11-23（阶段 4/5 真实视频联调） |
| 来源 | 改造中引入：降低检测频率（`process_every=3`）与可视化未解耦 |
| 严重级别 | 中（不影响告警，影响观感与录屏证据） |
| 状态 | 已修复 |
| 关联文件 | `src/all_in_one_system.py` |
| 关联提交 | `67d9429` |
| 关联日志 | `collab-log/LOG.md` #08 |

---

## 1. 现象

摄像头 / 视频窗口里，检测框和危险告警文字**每 3 帧出现一次，中间两帧完全消失**，
视觉上就是持续闪烁；用 `--save_video` 录出来的视频同样闪烁。

事件与告警本身正常（`process_every` 只影响处理频率，不影响规则语义）。

## 2. 复现

1. `run_all_in_one.bat` 中 `set PROCESS_EVERY=3`，等价命令行 `--process_every 3`；
2. 接入摄像头或 `real_person_pan.avi`；
3. 观察窗口：检测框以 3 帧为周期闪现。

## 3. 假设

1. 第 `N` 帧满足 `frame_id % 3 == 0` 才执行检测；
2. 可视化函数只接收**本帧**检测结果；
3. 跳过的帧传入 `object_detections=None`，于是不画框。

## 4. 证据

- `src/all_in_one_system.py` 第 576 行：`if frame_id % process_every == 0:` —— 只有该分支才检测；
- 同文件第 659–660 行：处理帧用 `object_detections` 绘制；
- 同文件第 663–666 行（修复后）：跳过的帧改用缓存结果绘制；
- 同文件第 147–148 行新增缓存字段：`_last_object_detections`、`_last_danger_alerts`。

## 5. 根因

性能优化（降低检测频率）改变了「显示数据来源」，但可视化仍假设「每帧都有检测结果」。
即：**检测降频与显示刷新被绑在了一起**。

`PROCESS_EVERY` 本身是合理优化（减少 YOLO 调用），错在显示层没有复用上一次结果。

## 6. 修复

`src/all_in_one_system.py`：

1. 处理帧结束后缓存 `self._last_object_detections = object_detections` 与 `_last_danger_alerts`；
2. 跳过的帧改为 `visualize_frame(..., None, self._last_danger_alerts, self._last_object_detections)`；
3. 检测频率、事件规则、告警逻辑均未改变，只是让显示复用最近一次结果。

## 7. 回归测试

- 肉眼验证摄像头与合成视频：检测框连续显示，不再闪烁；
- 全量 `pytest`：`71 passed / 0 failed / 0 skipped`；
- 端到端性能未回退（`end_to_end_fps 4.01`，处理 24/60 帧）。

**已知缺口**：可视化路径没有自动化断言（截图比对成本高），目前依赖人工观察。

## 8. 沉淀

1. 任何「跳帧/降频」优化都必须同时检查：显示、录制、事件时间戳是否仍连续。
2. 不能用调大 `PROCESS_EVERY` 来掩盖 FPS 问题 —— 本次修复没有这样做。
3. 若后续要自动化，可对连续帧做「检测框数量非零」的轻量断言。
