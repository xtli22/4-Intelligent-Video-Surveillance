# README-003 项目配置说明文档 config.md 优化记录

| 项 | 值 |
| ---- | ---- |
| 编号 | README-003 |
| 发现时间 | 2026-11-26（阶段0 文档整理） |
| 引入阶段 | 阶段0（基础框架/文档整理） |
| 来源 | 文档维护：新增配置参数说明文档，补充yaml注释 |
| 严重级别 | 中（答辩材料完整性） |
| 状态 | 已完成 |
| 关联文件 | docs/config.md、configs/default.yaml |
| 关联提交 | - |
| 关联日志 | collab-log/shturl |

---

## 1. 现象
原始yaml配置文件没有注释，没有独立的参数说明文档，置信度、告警队列上限、保存路径等参数含义不清楚，调试时随意修改容易造成告警丢失、内存溢出、程序崩溃。

## 2. 复现
打开配置目录：

```
configs/
```

查看原始无注释配置文件：
```yaml
conf_thresh: 0.6
queue_max_size: 30
save_screenshot: true
alert_dir: "output/alerts"
frame_interval: 1
```
不清楚每个参数的作用和合理取值范围，调试风险高。

## 3. 假设
开发阶段优先保证代码读取配置，没有同步写参数说明和注释，仅开发者自己知道参数含义。

## 4. 证据
测试人员修改`queue_max_size`为200，长时间运行后内存持续上涨，程序异常退出。

## 5. 修改
```yaml
# 检测置信度阈值，大于该值才认定目标有效
conf_thresh: 0.6
# 告警缓存队列最大数量，超出后丢弃最早告警记录
queue_max_size: 30
# 是否开启告警截图保存
save_screenshot: true
# 告警记录、截图输出文件夹
alert_dir: "output/alerts"
# 视频抽帧间隔，数值越大推理越快，实时性越差
frame_interval: 1
```
新增docs/config.md文档，逐条解释参数含义、推荐取值、修改风险，给yaml配置文件加上行内注释。

## 6. 验证
验证测试命令：
```bash
python src/main.py --config configs/default.yaml --input test_video.mp4
```
修改配置参数后重新运行程序，程序运行稳定，能够按照配置的参数逻辑执行检测和告警。
```
文件路径：collab-log/readme/README-003.md
