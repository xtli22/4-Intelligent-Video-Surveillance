# AGENTS.md

## 1. 项目介绍

本项目是基于 YOLOv8 和 ByteTrack 的视频智能监控系统。

主链路：

```text
视频/摄像头 → YOLOv8n 检测 → ByteTrack 跟踪 → 五类事件规则 → 统一告警
→ 截图 + JSON 持久化 → Flask Web 展示
```

## 2. 技术环境

- Python 3.9.13
- PyTorch 2.6.0
- Ultralytics 8.3.0
- OpenCV 4.10.0

其它：pytest、psutil、lapx（ByteTrack 依赖）、Flask。

## 3. 项目结构

> 以下为**当前仓库的真实结构**，仅作说明。
> 不要为了对齐示例结构而移动、重命名或删除任何目录/文件。

```text
video-surveillance-ai-integration/
├── AGENTS.md                  # 本文件：项目说明与开发约定
├── README.md
├── pytest.ini                 # testpaths=tests，排除 test/ 下的旧手工脚本
├── requirements.txt
├── run_all_in_one.bat         # 双击启动完整版（摄像头 + 跟踪）
├── yolov8n.pt                 # YOLOv8n 权重
│
├── src/
│   ├── all_in_one_system.py   # 主程序：采集 → 检测 → 跟踪 → 事件 → 告警 → 性能统计
│   ├── core/                  # 统一 Detection 数据结构
│   ├── detection/             # YOLOv8n 目标检测
│   ├── tracking/              # ByteTrack 跟踪 + 轨迹历史
│   ├── events/                # 五类事件规则引擎（rules/ 为各规则实现）
│   ├── alerting/              # 统一告警：去重/冷却/截图/JSON 持久化/Flask API
│   ├── monitoring/            # 分阶段 FPS、延迟、CPU/RAM/显存统计
│   ├── evaluation/            # 事件评估、指标、报告生成
│   ├── config/                # event_rules.yaml、alert_config.yaml 等配置
│   ├── models/                # 旧有模块（alert/behavior/motion/object_detection/
│   │                          #   trajectory/video/visual_language），保持不动
│   ├── utils/                 # 通用工具（预处理、帧校验、运动工具）
│   └── danger_recognizer.py   # 原有危险识别入口，保留
│
├── tests/                     # pytest 自动化测试（含 fixtures/）
├── test/                      # 旧手工脚本，pytest 不收集
├── templates/                 # Flask 页面
│
├── docs/                      # 使用与开发文档
├── data/
│   └── evaluation/            # 评估数据模板：annotations/ metadata/ predictions/ videos/
├── collab-log/                # 协作日志
│   ├── transcripts/           # 会话导出、prompt 原文、Git 历史
│   └── bugs/                  # 每个 bug 一份档案
└── output/                    # 运行产物（已在 .gitignore 中忽略）
    ├── alerts/                # screenshots/ + records/
    ├── evaluation/final/      # 最终验收报告
    └── performance.json
```

### 模块职责

- `src/detection`：目标检测
- `src/tracking`：目标跟踪
- `src/events`：事件检测
- `src/alerting`：告警管理
- `src/evaluation`：效果评估
- `src/monitoring`：性能与资源监控
- `src/models`：改造前的旧模块，**只读保留**

`transcripts/` 已归档到 `collab-log/transcripts/`，不是仓库根目录。

## 4. 开发规范

- 不随意修改已有模块接口
- 不删除用户已有文件
- 修改后运行 pytest
- 不编造测试结果

## 5. 测试命令

```bash
pytest -q
```

指定文件或目录：

```bash
pytest tests/test_event_rules.py -q
```
