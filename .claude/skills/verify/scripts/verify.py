"""verify：一键验收。自动识别有无 GPU，选择对应测试基线并冒烟。"""
import subprocess, sys, os

# ---- 1. 自动向上找项目根（以 pytest.ini 为标志）----
ROOT = os.path.dirname(os.path.abspath(__file__))
for _ in range(8):
    if os.path.exists(os.path.join(ROOT, "pytest.ini")):
        break
    ROOT = os.path.dirname(ROOT)
else:
    print("错误：向上 8 层都没找到 pytest.ini，请确认 verify.py 放在项目内")
    sys.exit(2)
print("ROOT =", ROOT)
os.chdir(ROOT)
# 优先使用项目 venv 的 Python（调用方可能未激活 venv）
VENV_PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
PY = VENV_PY if os.path.exists(VENV_PY) else PY
print("使用 Python:", PY)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def run(cmd, timeout=600):
    r = subprocess.run(cmd, capture_output=True, text=True, shell=True,
                       timeout=timeout, encoding="utf-8", errors="replace")
    tail = (r.stdout or "")[-1200:]
    print(tail, r.stderr[-400:] if r.returncode else "")
    return r.returncode == 0, tail

# ---- 2. GPU 探测 ----
r = subprocess.run([PY, "-c", "import torch; print(torch.cuda.is_available())"],
                   capture_output=True, text=True)
has_gpu = r.stdout.strip() == "True"
print(f"GPU 可用: {has_gpu}")

checks = []
# ---- 3. pytest 基线 ----
pytest_cmd = f'"{PY}" -m pytest tests/ -q -m "not gpu"'
if not has_gpu:
    pytest_cmd += (' -k "not test_pipeline_outputs_detection_objects '
                   'and not test_multi_target_distinct_track_ids '
                   'and not test_track_id_continuity '
                   'and not test_short_occlusion_recovery '
                   'and not test_main_program_wires_tracking '
                   'and not test_real_yolo_bytetrack_event_engine '
                   'and not test_real_yolo_bytetrack_event_engine_alert_system '
                   'and not test_cpu_before_gpu_order_still_passes '
                   'and not test_python_and_core_versions"')
ok, tail = run(pytest_cmd)
checks.append(("pytest 基线通过" + ("（CPU 基线）" if not has_gpu else "（全量）"), ok, tail))

# ---- 4. 核心模块导入冒烟 ----
ok, tail = run(f'"{PY}" -c "import sys; sys.path.insert(0,\'src\'); '
               'import detection.detection_pipeline, tracking.byte_tracker, '
               'events.event_engine, alerting.system; print(\'SMOKE OK\')"')
checks.append(("核心模块导入冒烟", ok, tail))

# ---- 5. 验收清单 ----
print("\n===== 验收清单 =====")
all_ok = True
for name, ok, _ in checks:
    print(("[PASS] " if ok else "[FAIL] ") + name)
    all_ok = all_ok and ok
print("\n结论:", "验收通过 " if all_ok else "验收未通过 （看上方输出定位）")
sys.exit(0 if all_ok else 1)
