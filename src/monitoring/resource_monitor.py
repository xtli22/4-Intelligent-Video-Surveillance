#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""资源占用统计：CPU、内存、GPU 显存。

GPU 不可用时返回空指标，不抛异常，保证 CPU 环境可正常运行。
"""

from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional

import psutil


class ResourceMonitor:
    """采样 CPU / 内存 / GPU 显存占用。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._process = psutil.Process()
        self._samples: List[Dict[str, Any]] = []
        # 首次调用 psutil.cpu_percent 返回 0，这里预热一次
        try:
            psutil.cpu_percent(interval=None)
        except Exception:
            pass

    def sample(self) -> Dict[str, Any]:
        """采集一次资源占用快照。"""
        sample: Dict[str, Any] = {}
        try:
            sample["cpu_percent"] = psutil.cpu_percent(interval=None)
        except Exception:
            sample["cpu_percent"] = None
        try:
            vm = psutil.virtual_memory()
            sample["ram_used_mb"] = round((vm.total - vm.available) / (1024 ** 2), 2)
            sample["ram_percent"] = vm.percent
        except Exception:
            sample["ram_used_mb"] = None
            sample["ram_percent"] = None
        try:
            sample["process_rss_mb"] = round(self._process.memory_info().rss / (1024 ** 2), 2)
        except Exception:
            sample["process_rss_mb"] = None

        sample["gpu"] = self._gpu_sample()

        with self._lock:
            self._samples.append(sample)
        return sample

    def _gpu_sample(self) -> Dict[str, Any]:
        gpu: Dict[str, Any] = {}
        try:
            import torch
            if torch.cuda.is_available():
                gpu["device"] = torch.cuda.get_device_name(0)
                # PyTorch 已分配显存（当前张量占用）
                gpu["allocated_mb"] = round(torch.cuda.memory_allocated() / (1024 ** 2), 2)
                gpu["peak_allocated_mb"] = round(torch.cuda.max_memory_allocated() / (1024 ** 2), 2)
                # PyTorch 缓存保留显存（allocator 预留，不等于实际占用）
                gpu["reserved_mb"] = round(torch.cuda.memory_reserved() / (1024 ** 2), 2)
                gpu["peak_reserved_mb"] = round(torch.cuda.max_memory_reserved() / (1024 ** 2), 2)
        except Exception:
            gpu["available"] = False

        # 设备级显存（nvidia-smi，尽力而为；不可用时返回 None）
        gpu["nvidia_smi_used_mb"] = self._nvidia_smi_used_mb()
        return gpu

    @staticmethod
    def _nvidia_smi_used_mb() -> Optional[float]:
        """通过 nvidia-smi 查询设备级显存占用（MB）；不可用时返回 None。"""
        try:
            import subprocess
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5, check=False)
            if out.returncode == 0 and out.stdout.strip():
                return round(float(out.stdout.strip().splitlines()[0]), 2)
        except Exception:
            pass
        return None

    def summary(self) -> Dict[str, Any]:
        """返回 CPU/RAM/VRAM 的平均值与峰值。"""
        with self._lock:
            samples = list(self._samples)
        if not samples:
            return {"samples": 0}

        def _avg(key: str) -> Optional[float]:
            vals = [s.get(key) for s in samples if s.get(key) is not None]
            return round(sum(vals) / len(vals), 2) if vals else None

        def _max(key: str) -> Optional[float]:
            vals = [s.get(key) for s in samples if s.get(key) is not None]
            return round(max(vals), 2) if vals else None

        vram_vals = [s["gpu"].get("allocated_mb") for s in samples
                     if isinstance(s.get("gpu"), dict) and s["gpu"].get("allocated_mb") is not None]
        reserved_vals = [s["gpu"].get("reserved_mb") for s in samples
                         if isinstance(s.get("gpu"), dict) and s["gpu"].get("reserved_mb") is not None]
        vram_peak_vals = [s["gpu"].get("peak_allocated_mb") for s in samples
                          if isinstance(s.get("gpu"), dict) and s["gpu"].get("peak_allocated_mb") is not None]
        smi_vals = [s["gpu"].get("nvidia_smi_used_mb") for s in samples
                    if isinstance(s.get("gpu"), dict) and s["gpu"].get("nvidia_smi_used_mb") is not None]

        return {
            "samples": len(samples),
            "cpu_percent_avg": _avg("cpu_percent"),
            "cpu_percent_max": _max("cpu_percent"),
            "ram_used_mb_avg": _avg("ram_used_mb"),
            "ram_used_mb_max": _max("ram_used_mb"),
            "process_rss_mb_avg": _avg("process_rss_mb"),
            "process_rss_mb_max": _max("process_rss_mb"),
            "gpu_allocated_mb_avg": round(sum(vram_vals) / len(vram_vals), 2) if vram_vals else None,
            "gpu_allocated_mb_peak": max(vram_peak_vals) if vram_peak_vals else None,
            "gpu_reserved_mb_avg": round(sum(reserved_vals) / len(reserved_vals), 2) if reserved_vals else None,
            "nvidia_smi_used_mb": (smi_vals[-1] if smi_vals else None),
            "gpu_available": bool(vram_vals),
        }

    def reset(self) -> None:
        with self._lock:
            self._samples.clear()
