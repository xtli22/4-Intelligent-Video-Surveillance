# BUG-004 `--process_scale < 1` 时处理线程首帧后崩溃

| 项 | 内容 |
|---|---|
| 编号 | BUG-004 |
| 发现时间 | 2026-11-25（PETS2009 帧率预算实验） |
| 引入阶段 | 阶段 1（主链路/可视化） |
| 来源 | **AI 引入**：用 `a or b` 选择 OpenCV 图像 |
| 严重级别 | 高（开启降采样后整条处理链路失效） |
| 状态 | 已修复 |
| 关联文件 | `src/all_in_one_system.py`（`process_thread_func`） |
| 回归测试 | `tests/test_e2e_cli.py`（`--process_scale 0.8`） |

---

## 1. 现象

使用 `--process_scale 0.8`（或任何 < 1 的值）运行完整系统时：

- 采集线程正常读完 795 帧，`frames_captured=795`；
- 处理线程只处理 **1 帧** 就退出，`frames_processed=1`；
- 不产生任何事件或告警；
- 日志中有一条 `视频处理线程出错: The truth value of an array with more than one element is ambiguous`。

## 2. 复现

```powershell
$env:PYTHONPATH="src"
venv\Scripts\python.exe -m all_in_one_system `
  --source data/evaluation/videos/PETS2009_S2L1_View001.mp4 `
  --process_scale 0.8333 --process_every 1 `
  --enable_tracking --track_device 0 --enable_events --headless `
  --output output/evaluation/pets2009/run_scale_test
```

`--process_scale 1.0` 时 `original_frame` 为 `None`，`None or process_frame`
返回 `process_frame`，所以旧逻辑不会报错；一旦开启降采样，
`original_frame` 变成非空 numpy 数组，`original_frame or process_frame`
就会触发 numpy 的「数组真值」异常。

## 3. 根因

```python
# 旧代码
vis_frame = self.visualize_frame(
    original_frame or process_frame, process_frame, ...)
```

numpy 数组不支持布尔求值，`or` 会调用 `bool(array)` 并抛出
`ValueError: The truth value of an array with more than one element is ambiguous`。
异常被处理线程的 `except` 捕获，线程直接结束。

## 4. 修复

改为显式判空：

```python
vis_frame = self.visualize_frame(
    original_frame if original_frame is not None else process_frame,
    process_frame, ...)
```

同文件内两处（正常处理分支、跳过帧分支）一并修正。

## 5. 验证

- 修复后同一命令：`frames_processed=741/795`，`drop_ratio=0.0314`，
  端到端 20.14 FPS，产生 62 条告警记录。
- `tests/test_e2e_cli.py` 以 `--process_scale 0.8` 启动真实 CLI，
  断言 `frames_processed >= 10`，可防止回归。
- 全量测试：**83 passed / 0 failed / 0 skipped**。
