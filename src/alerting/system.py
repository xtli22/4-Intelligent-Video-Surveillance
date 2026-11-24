#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""统一告警管理入口。

EventEngine 只负责事件判断；AlertManager 负责把 Event 转成 Alert，
并进行去重冷却、截图保存与持久化。

submit_event(event, frame) 为五类事件唯一的告警入口：
- 去重冷却（同步，很快）；
- 新建告警对象并加入内存索引（立即可查询）；
- 告警元数据同步落盘（保证记录不丢失）；
- 截图放入有界后台队列异步执行（队列满时降级跳过截图，不影响记录）。
"""

from __future__ import annotations

import logging
import queue
import threading
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from alerting.alert import Alert, VALID_SEVERITIES
from alerting.deduplicator import AlertDeduplicator
from alerting.screenshot import ScreenshotSaver
from alerting.store import AlertStore

logger = logging.getLogger("AlertSystem")


def load_alert_config(config_path=None) -> Dict[str, Any]:
    """加载告警配置（YAML），返回配置字典。"""
    if config_path and Path(config_path).exists():
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


class AlertManager:
    """统一告警管理器。"""

    def __init__(self, config_path: Optional[str] = None, config: Optional[Dict[str, Any]] = None) -> None:
        cfg = config if config is not None else load_alert_config(config_path)
        self.config = cfg

        output_dir = cfg.get("output_dir", "output/alerts")
        screenshots_dir = str(Path(output_dir) / cfg.get("screenshots_subdir", "screenshots"))
        records_dir = str(Path(output_dir) / cfg.get("records_subdir", "records"))

        self.severity_map = dict(cfg.get("severity", {}))
        self.default_severity = cfg.get("default_severity", "medium")
        cooldowns = cfg.get("cooldown_seconds", {})
        default_cooldown = cfg.get("default_cooldown_seconds", 10.0)
        grid = cfg.get("spatial_grid_px", 50.0)
        max_queue_size = int(cfg.get("max_queue_size", 100))
        max_alerts = int(cfg.get("max_alerts", 1000))

        self.store = AlertStore(records_dir, max_alerts=max_alerts)
        self.deduplicator = AlertDeduplicator(cooldowns, default_cooldown, grid)
        self.screenshot_saver = ScreenshotSaver(screenshots_dir)

        # 后台队列：截图 + 持久化
        self._queue: "queue.Queue[tuple]" = queue.Queue(maxsize=max_queue_size)
        self._stop = threading.Event()
        self._worker = threading.Thread(target=self._worker_loop, name="alert-worker", daemon=True)

        # 统计计数
        self._stats_lock = threading.Lock()
        self._stats = {
            "submitted": 0,
            "created": 0,
            "deduplicated": 0,
            "screenshot_saved": 0,
            "screenshot_failed": 0,
            "persist_saved": 0,
            "persist_failed": 0,
            "queue_dropped": 0,
        }

        self._worker.start()
        logger.info(f"告警系统已初始化: 截图目录={screenshots_dir}, 记录目录={records_dir}")

    def _severity(self, event_type: str) -> str:
        sev = self.severity_map.get(event_type, self.default_severity)
        return sev if sev in VALID_SEVERITIES else self.default_severity

    def submit_event(self, event: Any, frame=None) -> Optional[Alert]:
        """提交一个事件，返回新建的 Alert；被去重则返回 None。

        Args:
            event: events.event_types.Event 实例。
            frame: 触发事件时的原始视频帧（用于截图），可为 None。
        """
        with self._stats_lock:
            self._stats["submitted"] += 1

        if not self.deduplicator.should_create(event, event.timestamp):
            with self._stats_lock:
                self._stats["deduplicated"] += 1
            return None

        alert = Alert.from_event(event, self._severity(event.event_type))
        self.store.add(alert)  # 立即可查询

        # 告警元数据同步落盘（JSON 写盘很快，保证不因队列满/崩溃丢失记录）
        if self.store.persist(alert):
            with self._stats_lock:
                self._stats["persist_saved"] += 1
        else:
            with self._stats_lock:
                self._stats["persist_failed"] += 1

        # 截图异步执行；队列满时降级跳过截图，不影响元数据持久化
        try:
            frame_copy = frame.copy() if frame is not None else None
            self._queue.put_nowait((alert, frame_copy))
        except queue.Full:
            with self._stats_lock:
                self._stats["queue_dropped"] += 1
            logger.warning("告警队列已满，跳过截图（元数据已持久化）: %s", alert.alert_id)

        with self._stats_lock:
            self._stats["created"] += 1
        return alert

    # ---- 后台处理 ----

    def _process_one(self, item) -> None:
        alert, frame = item
        path = self.screenshot_saver.save(frame, alert)
        if path:
            alert.screenshot_path = path
            with self._stats_lock:
                self._stats["screenshot_saved"] += 1
            # 截图成功后回写一次，把 screenshot_path 更新进磁盘记录（尽力而为）
            if not self.store.persist(alert):
                logger.warning("更新截图路径失败: %s", alert.alert_id)
        else:
            with self._stats_lock:
                self._stats["screenshot_failed"] += 1

    def _worker_loop(self) -> None:
        while not self._stop.is_set():
            try:
                item = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self._process_one(item)
            except Exception as exc:  # 单条处理失败不影响其它
                logger.error("处理告警任务失败: %s", exc)
            finally:
                self._queue.task_done()

    def flush(self, timeout: float = 10.0) -> None:
        """同步排空队列（测试与退出时使用）。"""
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                break
            try:
                self._process_one(item)
            except Exception as exc:
                logger.error("排空队列处理失败: %s", exc)

    def shutdown(self) -> None:
        """停止后台线程并排空队列。"""
        self._stop.set()
        self.flush()
        if self._worker.is_alive():
            self._worker.join(timeout=5.0)
        logger.info("告警系统已关闭")

    # ---- 查询 / 统计 ----

    def get_alert(self, alert_id: str) -> Optional[Alert]:
        return self.store.get(alert_id)

    def list_alerts(self, **kwargs) -> list:
        return self.store.list(**kwargs)

    def update_status(self, alert_id: str, status: str) -> bool:
        return self.store.update_status(alert_id, status)

    def get_stats(self) -> Dict[str, Any]:
        with self._stats_lock:
            counters = dict(self._stats)
        result = {
            "counters": counters,
            "alerts": self.store.stats(),
            "pending_queue": self._queue.qsize(),
        }
        return result
