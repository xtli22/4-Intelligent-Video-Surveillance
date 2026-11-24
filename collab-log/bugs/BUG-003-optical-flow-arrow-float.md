# BUG-003 光流箭头坐标是浮点，OpenCV 绘制报错

| 项 | 值 |
|---|---|
| 编号 | BUG-003 |
| 发现时间 | 2026-11-23（阶段 4/5 光流可视化） |
| 来源 | 坐标类型不匹配（Farneback 输出 float32 → 直接用于绘图） |
| 严重级别 | 中（该帧可视化路径中断，日志报错） |
| 状态 | 已修复 |
| 关联文件 | `src/models/motion/motion_manager.py` |
| 关联提交 | `67d9429` |
| 关联日志 | `collab-log/LOG.md` #08 |

---

## 1. 现象

启用光流可视化时，绘制运动箭头的代码抛 OpenCV 参数错误，当前帧的可视化路径中断，
日志出现 `cv2.error`；画面上的光流箭头缺失。

## 2. 复现

最小复现（OpenCV 4.10.0，本机实测）：

```python
import numpy as np, cv2
img = np.zeros((100, 100, 3), np.uint8)
cv2.arrowedLine(img, (10.5, 10.5), (50.7, 60.2), (0, 255, 0), 1, tipLength=0.3)
```

输出：

```text
error : OpenCV(4.10.0) :-1: error: (-5:Bad argument) in function 'arrowedLine'
> Overload resolution failed:
>  - Can't parse 'pt1'. Sequence item with index 0 has a wrong type
>  - Can't parse 'pt1'. Sequence item with index 0 has a wrong type
```

## 3. 假设

1. `cv2.calcOpticalFlowFarneback` 返回 `float32` 位移场；
2. 坐标由 `x + fx`、`y + fy` 得到，仍是浮点；
3. `cv2.arrowedLine` / `cv2.line` / `cv2.circle` 只接受整型点，浮点直接报错。

## 4. 证据

- 上述最小复现：同一组浮点坐标必然报 `(-5:Bad argument)`；
- 当前代码已取整：
  - 第 346 行：`cv2.arrowedLine(..., (int(x + fx), int(y + fy)), ...)`
  - 第 358–359 行：`cv2.line` / `cv2.circle` 同样 `int(...)`；
- 光流本身仍按 `optical_flow_scale` 在降分辨率上计算，坐标按 `inv_scale` 还原。

## 5. 根因

数值来源是浮点场，绘图层要求整型点，中间缺少类型转换。
这是「算法层」与「显示层」之间的接口约定不一致，不是光流算法错误。

## 6. 修复

在 `src/models/motion/motion_manager.py` 的绘制分支统一取整：

- 箭头起点 `(int(x), int(y))`、终点 `(int(x + fx), int(y + fy))`；
- 线段端点、圆点同样 `int()`。

光流计算与阈值逻辑未改动。

## 7. 回归测试

- 光流可视化在真实视频上运行无 `cv2.error`，箭头正常显示；
- 全量 `pytest`：`71 passed / 0 failed / 0 skipped`；
- 性能未回退：光流均值 11.09 ms/帧（阶段 5 复测）。

**已知缺口**：没有针对「绘制不抛异常」的自动化用例；可视化仍靠运行验证。

## 8. 沉淀

1. 所有 `cv2.*` 绘图坐标在写入前统一转 `int`（或封装一个 `_pt()` 帮助函数）。
2. 光流的数据类型（float32）与坐标缩放规则，应在模块 docstring 中写明。
3. 这类错误不会被事件规则测试覆盖，联调时必须打开可视化跑一遍。
