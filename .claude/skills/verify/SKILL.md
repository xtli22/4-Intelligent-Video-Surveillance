---
name: verify
description: 一键验收当前项目：自动探测 GPU、跑对应基线的 pytest（CPU 基线 59 项 / GPU 全量）、核心模块导入冒烟，输出 PASS/FAIL 验收清单。当用户要求"验收/检查系统状态/跑 verify"时使用。
---

# verify 验收流程

1. 运行 `python .claude/skills/verify/scripts/verify.py`（在项目根目录）。
2. 全部 PASS：输出验收结论（日期、基线类型、通过数）。
3. 有 FAIL：读取上方 pytest 输出，定位失败测试并给出修复建议；区分"环境限制"（GPU 依赖）与"代码缺陷"。
4. 注意：本机为 CPU 环境（torch 2.15.0+cpu，Python 3.11），与原 68/68 验收环境（Python 3.9 + torch 2.6.0+cu118）不同，CPU 基线为 59 项。

