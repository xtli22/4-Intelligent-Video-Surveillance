# 阶段 0 · CUDA 测试专项任务书（原始 prompt，逐字）

> **来源与性质**
>
> - 由用户在 2026-11-24 的对话中完整提供，是阶段 0 的**专项修复任务书**。
> - 用户随后确认「阶段 0 和 CUDA 专项修复已经通过验收」，故本文只做存档，
>   未重新执行测试。
> - 以下为逐字原文。

---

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

---

## 当前实现核对（只读检查，未重跑）

对照 `tests/test_model_loading.py` 的实际源码：

| 要求 | 实现位置 | 状态 |
|---|---|---|
| 1. 检查 CPU/GPU 执行顺序 | `test_cpu_before_gpu_order_still_passes`（216 行） | ✅ |
| 2. 检查谁改了 `CUDA_VISIBLE_DEVICES` | `_gpu_subprocess_env()` 显式处理 `-1`/空值（27–40 行） | ✅ |
| 3. 定位真实原因（不猜缓存） | 注释明确指向 Ultralytics `select_device()`，并用测试**断言** `after == "-1"` 作为证据（126–130 行） | ✅ |
| 4. 记录 CPU 前后三项状态 | `test_cpu_inference_records_cuda_env`（82–130 行）：`CUDA_VISIBLE_DEVICES` / `torch.cuda.is_available()` / `torch.cuda.device_count()` | ✅ |
| 5. CPU/GPU 各自独立子进程 | 所有推理经 `_run_py()` → `subprocess.run([sys.executable, "-c", ...])`（43–52 行） | ✅ |
| 6. GPU 子进程保证不为 `-1` 且不覆盖有效配置 | `_gpu_subprocess_env()`：仅当值为 `-1`/空才 pop，否则保留 `0`/`0,1` | ✅ |
| 7. 子进程内复查可用性/数量/GPU 名称 | 181–183 行断言 `is_available is True`、`device_count >= 1`、`gpu_name == "NVIDIA GeForce RTX 2050"` | ✅ |
| 8. 加载 yolov8n.pt 真实 GPU 推理 | `model.to("cuda")` + `model.predict(..., device="cuda")`（154–163 行） | ✅ |
| 9. 验证张量真在 CUDA | `param.is_cuda`、`boxes.xyxy.is_cuda`（159、167 行） | ✅ |
| 10. CPU 在前、GPU 在后的顺序测试 | `test_cpu_before_gpu_order_still_passes`（216–270 行） | ✅ |
| 11. 独立 GPU 测试 + 全量 pytest | `@pytest.mark.gpu` 独立用例 + 全量运行 | ✅ |
| 12. 不跳过 / 不 mock / 不强制 True | `pytest.ini` 仅声明 `gpu` marker，**无 skip 逻辑**；CUDA 状态来自真实子进程 JSON | ✅ |

### 两点如实说明

1. `test_cpu_inference_records_cuda_env` 第 123–125 行的断言是**恒真式**：

```python
assert data["before"]["CUDA_VISIBLE_DEVICES"] in (None, "0", "1", "GPU-0", "GPU-1") or isinstance(
    data["before"]["CUDA_VISIBLE_DEVICES"], str
)
```

`before` 为 `None` 时第一个 `in` 已成立，为字符串时第二个条件成立，因此该行永远通过，
**不具备校验价值**（不影响其他断言的有效性）。属可清理的冗余，不是功能缺陷。

2. 该测试**主动断言** `after == "-1"`，即把 Ultralytics 8.3.0 的污染行为固化为预期。
好处是能证明问题真实存在；代价是若将来升级 Ultralytics 改变了该行为，测试会失败。
当前版本锁定 8.3.0，可接受。

### 实测记录（会话摘要，非本次重跑）

```text
tests/test_model_loading.py  5 项通过
全量 pytest                  71 passed / 0 failed / 0 skipped
```
