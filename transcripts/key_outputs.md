# 关键输出原文

> **时效说明（2026-11-24 更新）**
>
> 本文件中的 **Git 输出（第 1 节）是补提交前的快照**，当时显示大量 `M`/`??`。
> 这些改动现已全部进入 10 个提交（`6a76330` … `33ad796`），当前 `git status` 为空。
> 提交后的历史请看 `git_history.md` 第 1.2 节；本节内容作为「提交前证据」保留，未改写。

> 标注说明：
> - 「实测输出」= 本次会话中命令真实返回的内容，逐字摘录。
> - 「会话摘要记录」= 早期阶段（0～4）被压缩进摘要的数据，**不是当前可直接复核的
>   命令输出**，仅作追溯。

---

## 1. Git 状态（阶段 5 开始与本次导出时，实测输出）

### 1.1 阶段 5 开始时

```text
 M requirements.txt
 M run_all_in_one.bat
 M src/all_in_one_system.py
 M src/models/alert/__init__.py
 M src/models/alert/alert_event.py
 M src/models/alert/alert_plugins.py
 M src/models/alert/alert_system.py
 M src/models/motion/motion_manager.py
 M src/models/trajectory/__init__.py
 M src/models/trajectory/trajectory_analysis.py
 M templates/index.html
?? .gitignore
?? pytest.ini
?? src/alerting/
?? src/config/alert_config.yaml
?? src/config/event_rules.yaml
?? src/core/
?? src/detection/
?? src/evaluation/
?? src/events/
?? src/monitoring/
?? src/tracking/
?? tests/
?? yolov8n.pt
----- 分支 -----
refactor/stage0-foundation
----- data/ 是否存在 -----
data/ 不存在
----- output/evaluation 是否存在 -----
output/evaluation 不存在
```

### 1.2 本次导出时（`git log` / `reflog` / `status`）

```text
b25963a first commit
efa5e91 first commit
cba8090 first commit
37d9eb8 first commit
e01ab1e first commit
cbb7554 first commit

  main                       b25963a [origin/main] first commit
* refactor/stage0-foundation b25963a first commit

b25963a HEAD@{0}: checkout: moving from main to refactor/stage0-foundation
b25963a HEAD@{1}: clone: from github.com:zhaoyangpp/video-surveillance-ai-integration.git

（git stash list 为空）
```

### 1.3 工作区改动规模（实测输出）

```text
requirements.txt                             |  12 +-
run_all_in_one.bat                           | Bin 2416 -> 1357 bytes
src/all_in_one_system.py                     | 730 ++++++++++++++++++++++-----
src/models/alert/__init__.py                 |   7 +-
src/models/alert/alert_event.py              |   2 +-
src/models/alert/alert_plugins.py            |   4 +-
src/models/alert/alert_system.py             |   8 +-
src/models/motion/motion_manager.py          |  37 +-
src/models/trajectory/__init__.py            |   7 +-
src/models/trajectory/trajectory_analysis.py |   6 +-
templates/index.html                         |  68 ++-
11 files changed, 711 insertions(+), 170 deletions(-)
```

未跟踪文件数：`57`（不含本次新增的 `transcripts/`）。

---

## 2. 全量测试（实测输出）

```text
tests/test_tracking.py::test_track_id_continuity PASSED                  [ 95%]
tests/test_tracking.py::test_short_occlusion_recovery PASSED             [ 97%]
tests/test_tracking.py::test_track_history_records_correctly PASSED      [ 98%]
tests/test_tracking.py::test_main_program_wires_tracking PASSED          [100%]
================= 71 passed, 14 warnings in 145.92s (0:02:25) =================
```

### 2.1 测试用例分布（实测统计）

```text
test_alert_system.py  13
test_environment.py  4
test_evaluation.py  13
test_event_rules.py  12
test_imports.py  5
test_model_loading.py  5
test_performance.py  9
test_tracking.py  10
```

合计 71 项。

### 2.2 阶段 4 时的测试结果（会话摘要记录）

```text
68 passed / 0 failed / 0 skipped，耗时约 173s
```

---

## 3. 性能报告（实测输出，`output/evaluation/final/performance_summary.csv`）

```csv
metric,value
frames_captured,60
frames_processed,24
frames_dropped,26
drop_ratio,0.4333
capture_fps,10.02
motion_fps,90.18
detection_fps,95.85
tracking_fps,95.42
event_fps,15058.35
alert_fps,881.55
end_to_end_fps,4.01
光流_mean_ms,11.089
光流_p50_ms,10.766
光流_p95_ms,14.561
检测_mean_ms,10.433
检测_p50_ms,9.768
检测_p95_ms,18.378
跟踪_mean_ms,10.48
跟踪_p50_ms,9.441
跟踪_p95_ms,16.086
事件_mean_ms,0.066
事件_p50_ms,0.065
事件_p95_ms,0.084
告警_mean_ms,1.134
告警_p50_ms,1.154
告警_p95_ms,1.3
cpu_percent_avg,9.75
process_rss_mb_avg,995.2
gpu_allocated_mb_avg,20.22
gpu_allocated_mb_peak,46.06
gpu_reserved_mb_avg,60.0
nvidia_smi_used_mb,213.0
```

显存三种口径（实测）：

```json
{
  "gpu_allocated_mb_avg": 20.22,
  "gpu_allocated_mb_peak": 46.06,
  "gpu_reserved_mb_avg": 60.0,
  "nvidia_smi_used_mb": 213.0,
  "gpu_available": true
}
```

### 3.1 阶段 4 优化前后（会话摘要记录）

```text
光流: 38.15 ms/帧 → 9.50 ms/帧
主程序处理帧数: 6/60 (10%) → 24/60 (40%)
丢帧率: ~90% → ~42%
```

---

## 4. 事件评估结果（实测输出）

`event_metrics.csv`：

```csv
event_type,tp,fp,fn,precision,recall,f1,status
violation_object,,,,,,,尚未评估
line_crossing,0,1,0,0.0000,N/A,N/A,evaluated
intrusion,0,2,0,0.0000,N/A,N/A,evaluated
loitering,,,,,,,尚未评估
gathering,,,,,,,尚未评估
```

评估 JSON：

```json
{
  "has_ground_truth": false,
  "per_event_type": {
    "violation_object": { "status": "not_evaluated" },
    "line_crossing": {
      "status": "evaluated", "tp": 0, "fp": 1, "fn": 0,
      "precision": 0.0, "recall": null, "f1": null
    },
    "intrusion": {
      "status": "evaluated", "tp": 0, "fp": 2, "fn": 0,
      "precision": 0.0, "recall": null, "f1": null
    },
    "loitering": { "status": "not_evaluated" },
    "gathering": { "status": "not_evaluated" }
  },
  "overall": { "tp": 0, "fp": 3, "fn": 0, "precision": 0.0, "recall": null, "f1": null },
  "fp_per_second": 1.25
}
```

---

## 5. 端到端告警验证（实测输出）

告警时间戳已使用**视频时间轴秒数**：

```text
intrusion 0.04
intrusion 0.04
line_crossing 1.56
```

生成物：

```text
===== 告警记录 =====
alert_1795442765965_4ec10fbb.json
alert_1795442765965_85f6f4e3.json
alert_1795442765992_84204886.json
===== 截图 =====
alert_1795442765965_4ec10fbb.jpg
alert_1795442765965_85f6f4e3.jpg
alert_1795442765992_84204886.jpg
```

---

## 6. 编译与冒烟测试（实测输出）

```text
COMPILE OK
```

```text
SMOKE OK, processed= 3 frames_dropped= 22
```

修复光流箭头坐标前出现的错误（实测输出，已修复）：

```text
ERROR - 可视化特征出错 OpenCV(4.10.0) :-1: error: (-5:Bad argument) in function 'arrowedLine'
```

修复后同一冒烟测试输出：

```text
SMOKE OK, processed= 3
```

---

## 7. 阶段 1 真实跟踪证据（会话摘要记录）

```text
真实 2 人视频 Track IDs = [1, 2]
30/30 帧连续，continuity = 1.0
遮挡后恢复成功
GPU: RTX 2050，峰值显存约 46MB
```

---

## 8. 最终报告文件（实测输出）

```text
output/evaluation/final:
event_metrics.csv
experiment_config.json
final_test_report.json
performance_summary.csv
README.md
system_test_report.json
```

`system_test_report.json`：

```json
{
  "total_passed": 71,
  "failed": 0,
  "skipped": 0,
  "test_files": [
    "test_environment", "test_imports", "test_model_loading",
    "test_tracking", "test_event_rules", "test_alert_system",
    "test_performance", "test_evaluation"
  ],
  "gpu_tests": "通过（检测/跟踪/事件/告警端到端均在独立子进程真实 GPU 运行）",
  "real_video_pipeline_test": "通过（合成平移视频端到端：越线+入侵告警+截图+JSON）",
  "note": "全量 pytest 结果，2026-11-23 运行"
}
```
