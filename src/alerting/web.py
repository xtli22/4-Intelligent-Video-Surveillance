#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""告警 Web API（Flask Blueprint）。

作为主程序现有 Web 服务的扩展，提供告警查询、详情、统计、状态更新与截图访问。
不影响原有 /stats、/control、/video_feed 等接口。
"""

from __future__ import annotations

import os
from typing import Optional

from flask import Blueprint, jsonify, request, send_file

from alerting.system import AlertManager


def create_alert_blueprint(manager: Optional[AlertManager]) -> Blueprint:
    """创建告警 API Blueprint。

    Args:
        manager: AlertManager 实例；为 None 时所有接口返回空/服务不可用。
    """
    bp = Blueprint("alerts_api", __name__)

    @bp.route("/api/alerts", methods=["GET"])
    def list_alerts():
        if manager is None:
            return jsonify({"alerts": [], "total": 0})
        event_type = request.args.get("event_type")
        track_id = request.args.get("track_id", type=int)
        status = request.args.get("status")
        limit = request.args.get("limit", default=100, type=int)
        try:
            start = request.args.get("start", type=float)
            end = request.args.get("end", type=float)
        except ValueError:
            return jsonify({"error": "start/end 必须为数值时间戳"}), 400

        # total 必须是筛选后的真实总数，不能被 limit 截断：
        # 首页“事件告警数”曾经用返回列表长度，导致超过 10 条后数字不再增长。
        matched = manager.list_alerts(
            event_type=event_type, track_id=track_id, status=status,
            start=start, end=end, limit=None)
        total = len(matched)
        alerts = matched if limit is None or limit < 0 else matched[:limit]
        return jsonify({"alerts": [a.to_dict() for a in alerts], "total": total})

    @bp.route("/api/alerts/stats", methods=["GET"])
    def alerts_stats():
        if manager is None:
            return jsonify({"alerts": {}, "counters": {}})
        return jsonify(manager.get_stats())

    @bp.route("/api/alerts/<alert_id>", methods=["GET"])
    def alert_detail(alert_id: str):
        if manager is None:
            return jsonify({"error": "告警系统未启用"}), 503
        alert = manager.get_alert(alert_id)
        if alert is None:
            return jsonify({"error": "告警不存在"}), 404
        return jsonify(alert.to_dict())

    @bp.route("/api/alerts/<alert_id>/status", methods=["POST"])
    def alert_status(alert_id: str):
        if manager is None:
            return jsonify({"error": "告警系统未启用"}), 503
        data = request.get_json(silent=True) or {}
        status = data.get("status")
        if not status:
            return jsonify({"error": "缺少 status 字段"}), 400
        ok = manager.update_status(alert_id, status)
        if not ok:
            return jsonify({"error": "告警不存在或状态非法"}), 404
        return jsonify({"alert_id": alert_id, "status": status})

    @bp.route("/api/alerts/<alert_id>/screenshot", methods=["GET"])
    def alert_screenshot(alert_id: str):
        if manager is None:
            return jsonify({"error": "告警系统未启用"}), 503
        alert = manager.get_alert(alert_id)
        if alert is None:
            return jsonify({"error": "告警不存在"}), 404
        path = alert.screenshot_path
        if not path or not os.path.exists(path):
            return jsonify({"error": "截图不存在"}), 404
        return send_file(path, mimetype="image/jpeg")

    return bp
