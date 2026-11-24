# 人工标注说明（ANNOTATION_GUIDE）

每个视频对应一个 JSON 标注文件，字段说明如下。

## 顶层字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `video_name` | string | 是 | 视频文件名 |
| `video_fps` | number | 是 | 视频原始帧率 |
| `video_width` | number | 是 | 原始视频宽度（像素） |
| `video_height` | number | 是 | 原始视频高度（像素） |
| `annotations` | array | 是 | 事件列表（可为空数组） |

## 单个事件（annotations 数组元素）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `event_id` | string | 是 | 事件唯一编号，同一事件只出现一次 |
| `event_type` | string | 是 | 五类之一：`violation_object` / `line_crossing` / `intrusion` / `loitering` / `gathering` |
| `start_time` | number | 是 | 事件开始时间（视频时间轴秒数） |
| `end_time` | number | 是 | 事件结束时间（视频时间轴秒数） |
| `class_name` | string | 否 | 目标类别（如 `person`） |
| `bbox` | array | 否 | 目标框 `[x1, y1, x2, y2]`，原始像素坐标；无 bbox 可为 `null` |
| `region` | array | 否 | 事件区域（多边形顶点列表），可为 `null` |
| `description` | string | 否 | 标注说明 |

## 完整示例

```json
{
  "video_name": "test_line_crossing.mp4",
  "video_fps": 30,
  "video_width": 640,
  "video_height": 360,
  "annotations": [
    {
      "event_id": "event_001",
      "event_type": "line_crossing",
      "start_time": 2.5,
      "end_time": 3.2,
      "class_name": "person",
      "bbox": [100, 100, 200, 300],
      "region": null,
      "description": "人员从警戒线一侧穿越到另一侧"
    }
  ]
}
```

## 硬性约定

1. **坐标**：`bbox` / `region` 均为原始视频分辨率下的像素坐标，原点左上角。
2. **时间**：`start_time` / `end_time` 为视频时间轴秒数
   （`frame_index / video_fps`），**不使用系统运行时间**。
3. 没有 bbox 的事件允许 `bbox` 为 `null`。
4. 不同事件类型允许有不同的辅助字段，但上表字段必须保留。
5. 同一真实事件只能有一个 `event_id`。
6. **不得伪造标注**；无法确认的事件不要标注。

## 评估匹配规则

- 事件类型一致。
- 预测时间戳落在 `[start_time - tol, end_time + tol]`（`tol` 为可配置容差）。
- 类别一致（双方都提供 `class_name` 时）。
- bbox 空间关联（配置 `spatial_iou_threshold > 0` 时）。
- 一对一匹配：一个真实事件不匹配多个预测，反之亦然。
- 模型 Track ID 与标注 ID 不是同一编号体系，不用于跨视频匹配。
