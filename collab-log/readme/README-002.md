# README-002 快速入门文档 QUICK_START.md 内容优化记录

| 项 | 值 |
| ---- | ---- |
| 编号 | README-002 |
| 发现时间 | 2026-11-26（阶段0 文档整理） |
| 引入阶段 | 阶段0（基础框架/文档整理） |
| 来源 | 文档维护：完善项目部署快速入门指南 |
| 严重级别 | 中（答辩材料完整性） |
| 状态 | 已完成 |
| 关联文件 | docs/QUICK_START.md、README.md |
| 关联提交 | - |
| 关联日志 | collab-log/shturl |

---

## 1. 现象
初始QUICK_START.md内容简略，缺少明确的软硬件环境要求、依赖版本锁定，部署命令不全，缺少启动测试命令和常见报错解决方案，在全新环境跟着文档部署容易出现版本冲突、视频流读取失败等问题。

## 2. 复现
打开原始快速入门文档：

```
docs/QUICK_START.md
```

复现部署操作命令：
```bash
conda create -n video-surv python=3.10
conda activate video-surv
pip install -r requirements.txt
```
无版本限制，容易出现pytorch、ultralytics版本不匹配，推理直接报错。

## 3. 假设
初稿只写了大致部署流程，没有锁定包版本，没有整理测试命令和报错排查方案，只适合开发本机使用，不适合陌生环境复现。

## 4. 证据
在干净Ubuntu环境按旧文档部署，两次测试均出现CUDA版本不匹配、YOLO模型加载失败，无法正常启动检测程序。

## 5. 修改
```bash
# 1. 创建虚拟环境
conda create -n video-surv python=3.10 -y
conda activate video-surv

# 2. 安装指定版本依赖
pip install torch==2.1.0 torchvision==0.16.0 torchaudio==2.1.0 --index-url [https://download.pytorch.org/whl/cu118](https://download.pytorch.org/whl/cu118)
pip install ultralytics==8.0.200 opencv-python==4.8.1.78 pyyaml==6.0.1

# 3. 本地视频检测启动
python src/main.py --config configs/default.yaml --input test_video.mp4

# 4. 摄像头实时检测启动
python src/main.py --config configs/default.yaml --input 0

# 5. 查看告警记录
cat output/alerts/records/latest.json
```
文档补充软硬件清单、分步安装命令、两种启动方式，增加FAQ板块：CUDA显存不足、RTSP地址连接失败处理办法。

## 6. 验证
验证测试命令：
```bash
conda activate video-surv
python src/main.py --config configs/default.yaml --input 0
```
执行命令后摄像头正常打开、目标检测推理正常，告警截图和告警JSON文件正常输出到output目录，FAQ方案可以解决对应部署报错。
