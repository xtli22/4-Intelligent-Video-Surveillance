# 数据元数据说明

每份真实视频必须在 `metadata/` 下登记元数据（JSON 或 Markdown），至少包含：

- 数据集名称
- 官方来源链接
- 下载日期
- 使用许可
- 视频名称
- 实际使用的片段时间范围
- 视频分辨率 / FPS / 总帧数 / 时长

示例（`metadata/video_metadata_template.json`）：

```json
{
  "video_name": "example.mp4",
  "dataset_name": "自录 / 公开数据集名称",
  "source_url": "https://...",
  "download_date": "YYYY-MM-DD",
  "license": "许可说明",
  "resolution": [640, 360],
  "fps": 30,
  "total_frames": 300,
  "duration_seconds": 10.0,
  "used_segment": "0:00 - 0:10",
  "note": "拍摄场景与说明"
}
```

来源不明或无法确认许可的视频**不得**作为正式实验数据。
