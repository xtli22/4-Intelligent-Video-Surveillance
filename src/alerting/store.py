#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""告警记录持久化（JSON）。

采用「每条告警一个 JSON 文件」的方案：
- 每笔写入独立且原子（先写临时文件再 os.replace），避免程序中断损坏整个记录；
- 重启时扫描 records 目录恢复历史记录；
- 线程安全（RLock 保护内存索引与磁盘写入）。
"""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any, Dict, List, Optional

from alerting.alert import Alert, AlertStatus

logger = logging.getLogger("AlertSystem.Store")


class AlertStore:
    """告警记录存储。"""

    def __init__(self, records_dir: str, max_alerts: int = 1000) -> None:
        self.records_dir = records_dir
        self.max_alerts = int(max_alerts)
        os.makedirs(records_dir, exist_ok=True)
        self._alerts: Dict[str, Alert] = {}
        self._lock = threading.RLock()
        self._load_existing()

    # ---- 磁盘持久化 ----

    def _record_path(self, alert_id: str) -> str:
        return os.path.join(self.records_dir, f"{alert_id}.json")

    def _load_existing(self) -> None:
        """重启后从 records 目录恢复历史记录。"""
        if not os.path.isdir(self.records_dir):
            return
        loaded = 0
        for name in sorted(os.listdir(self.records_dir)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(self.records_dir, name)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                alert = Alert.from_dict(data)
                self._alerts[alert.alert_id] = alert
                loaded += 1
            except Exception as exc:
                logger.error(f"读取告警记录失败 {path}: {exc}")
        if loaded:
            logger.info(f"从 {self.records_dir} 恢复 {loaded} 条历史告警")

    def _atomic_write(self, alert: Alert) -> bool:
        """原子写入单条告警 JSON（temp + replace）。"""
        path = self._record_path(alert.alert_id)
        tmp_path = path + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(alert.to_dict(), f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, path)
            return True
        except Exception as exc:
            logger.error(f"写入告警记录失败 {path}: {exc}")
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass
            return False

    # ---- 增删改查 ----

    def add(self, alert: Alert) -> None:
        """加入内存索引（不写磁盘）。"""
        with self._lock:
            self._alerts[alert.alert_id] = alert
            if len(self._alerts) > self.max_alerts:
                # 移除最旧的告警，避免无限增长
                oldest = sorted(self._alerts.values(), key=lambda a: a.timestamp)[: len(self._alerts) - self.max_alerts]
                for a in oldest:
                    self._alerts.pop(a.alert_id, None)

    def persist(self, alert: Alert) -> bool:
        """把告警写入磁盘记录（含截图路径等最终字段）。"""
        with self._lock:
            return self._atomic_write(alert)

    def get(self, alert_id: str) -> Optional[Alert]:
        with self._lock:
            return self._alerts.get(alert_id)

    def list(
        self,
        event_type: Optional[str] = None,
        start: Optional[float] = None,
        end: Optional[float] = None,
        track_id: Optional[int] = None,
        status: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Alert]:
        """按条件查询，返回按时间倒序的告警列表。"""
        with self._lock:
            result = list(self._alerts.values())
        if event_type is not None:
            result = [a for a in result if a.event_type == event_type]
        if start is not None:
            result = [a for a in result if a.timestamp >= start]
        if end is not None:
            result = [a for a in result if a.timestamp <= end]
        if track_id is not None:
            result = [a for a in result if track_id in a.track_ids]
        if status is not None:
            result = [a for a in result if a.status == status]
        result.sort(key=lambda a: a.timestamp, reverse=True)
        if limit is not None:
            result = result[: int(limit)]
        return result

    def update_status(self, alert_id: str, status: str) -> bool:
        """更新告警处理状态，并同步写回磁盘。"""
        if status not in {s.value for s in AlertStatus}:
            return False
        with self._lock:
            alert = self._alerts.get(alert_id)
            if alert is None:
                return False
            alert.status = status
            return self._atomic_write(alert)

    def stats(self) -> Dict[str, Any]:
        """告警统计。"""
        with self._lock:
            alerts = list(self._alerts.values())
        by_type: Dict[str, int] = {}
        by_severity: Dict[str, int] = {}
        by_status: Dict[str, int] = {}
        for a in alerts:
            by_type[a.event_type] = by_type.get(a.event_type, 0) + 1
            by_severity[a.severity] = by_severity.get(a.severity, 0) + 1
            by_status[a.status] = by_status.get(a.status, 0) + 1
        return {
            "total": len(alerts),
            "by_event_type": by_type,
            "by_severity": by_severity,
            "by_status": by_status,
        }

    def __len__(self) -> int:
        with self._lock:
            return len(self._alerts)
