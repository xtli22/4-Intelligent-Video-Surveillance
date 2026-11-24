#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""事件规则用到的几何工具函数（纯 Python，无 OpenCV 依赖，便于单元测试）。"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

Point = Tuple[float, float]


def distance(p1: Point, p2: Point) -> float:
    """两点欧氏距离。"""
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def point_line_side(point: Point, a: Point, b: Point) -> float:
    """点相对有向线段 a->b 的叉积。

    Returns:
        >0 表示点在 a->b 方向左侧，<0 表示右侧，==0 表示共线。
    """
    return (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])


def _orientation(a: Point, b: Point, c: Point) -> int:
    """三点方向：1 逆时针，-1 顺时针，0 共线。"""
    val = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if abs(val) < 1e-9:
        return 0
    return 1 if val > 0 else -1


def _on_segment(a: Point, b: Point, c: Point) -> bool:
    """点 c 是否落在线段 ab 的包围盒内（用于共线情况）。"""
    return (
        min(a[0], b[0]) - 1e-9 <= c[0] <= max(a[0], b[0]) + 1e-9
        and min(a[1], b[1]) - 1e-9 <= c[1] <= max(a[1], b[1]) + 1e-9
    )


def segments_intersect(p1: Point, p2: Point, p3: Point, p4: Point) -> bool:
    """线段 p1p2 与线段 p3p4 是否相交（含端点、共线重叠）。"""
    o1 = _orientation(p1, p2, p3)
    o2 = _orientation(p1, p2, p4)
    o3 = _orientation(p3, p4, p1)
    o4 = _orientation(p3, p4, p2)

    if o1 != o2 and o3 != o4:
        return True

    if o1 == 0 and _on_segment(p1, p2, p3):
        return True
    if o2 == 0 and _on_segment(p1, p2, p4):
        return True
    if o3 == 0 and _on_segment(p3, p4, p1):
        return True
    if o4 == 0 and _on_segment(p3, p4, p2):
        return True
    return False


def point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    """射线法判断点是否在多边形内部（不含边界，简单多边形）。"""
    x, y = point
    n = len(polygon)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if (yi > y) != (yj > y) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def bbox_of_points(points: Sequence[Point]) -> Tuple[float, float, float, float]:
    """一组点的最小包围框 (x1, y1, x2, y2)。"""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def cluster_by_distance(items: Sequence, max_distance: float) -> List[List]:
    """按距离阈值聚类（并查集）。

    每个 item 需提供 `.center` 属性（(cx, cy) 元组）。
    任意两个中心距离 <= max_distance 的目标归入同一簇。
    """
    n = len(items)
    if n == 0:
        return []
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    for i in range(n):
        for j in range(i + 1, n):
            if distance(items[i].center, items[j].center) <= max_distance:
                union(i, j)

    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(items[i])
    return list(groups.values())
