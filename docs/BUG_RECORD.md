Bug 修复与引入过程记录

&#x20;一、项目基本信息

\- 项目名称：Intelligent Video Surveillance

\- 项目地址：https://github.com/xtli22/Intelligent-Video-Surveillance

\- 主要任务：在现有视频监控 AI 集成系统中，修复一个已有 Bug，并借助 AI 设计和引入一个新 Bug，完成复现、分析、修复和回归测试。

\- 开发环境：Windows、Python 3.9.9、PyTorch CPU 环境、pytest。



&#x20;二、Bug 1：Flask 模板路径配置问题

&#x20;2.1 问题现象

项目运行过程中，网页端无法正常显示摄像头视频画面，曾出现黑屏以及“视频流连接失败，请检查系统状态”的提示。修改后，摄像头画面恢复正常。

&#x20;2.2 问题定位与原因分析

检查 Web 服务初始化代码，发现 Flask 使用相对路径配置模板目录：



```python

Flask(\_\_name\_\_, template\_folder='templates')

```



相对路径可能受到程序启动位置影响，导致 Flask 无法稳定定位项目中的模板目录。



项目实际模板目录位于项目根目录下的 `templates` 文件夹，因此将其修改为基于当前 Python 文件位置计算的绝对路径。



说明：本次修改解决了模板目录定位问题。由于没有完整保留修改前的运行环境和请求日志，尚不能单独证明模板路径问题就是原始视频流失败的唯一根因。



2.3 修复方案

修改文件：`src/all\_in\_one\_system.py`

将原来的相对路径配置修改为：

```python

def init\_web\_server(self):

&#x20;   """初始化Web服务器"""

&#x20;   self.app = Flask(

&#x20;       \_\_name\_\_,

&#x20;       template\_folder=os.path.abspath(

&#x20;           os.path.join(os.path.dirname(\_\_file\_\_), '..', 'templates')

&#x20;       )

&#x20;   )

```

&#x20;2.4 测试与验证

\- 使用 Python 编译检查验证代码语法，检查通过。

\- 启动系统后，网页及相关接口能够正常响应。

\- `/`、`/video\_feed`、`/stats`、`/api/alerts?limit=10` 均返回 HTTP 200。

\- 运行期间记录到总帧数 2208、处理帧数 736、帧率约 19.38 FPS。

\- 本次测试关闭了 AI 检测（`enable\_ai=False`），因此主要验证摄像头采集和 Web 展示链路，不代表 YOLO 检测功能已经完成验证。



2.5 Git 提交记录

\- 分支：`bugfix/flask-template-path`

\- Commit：`7420893`

\- 提交说明：`Fix Flask template path resolution`



三、Bug 2：告警去重冷却时间边界错误

&#x20;3.1 问题设计

本次借助 AI 协助设计一个新的边界条件 Bug，放在告警去重模块中。

告警去重机制需要判断同一事件距离上一次记录是否已经达到冷却时间。如果尚未达到冷却时间，则抑制重复告警；达到冷却时间后，则允许再次创建告警。



&#x20;3.2 原始正确逻辑

修改前的判断条件为：

```python

if last is not None and (now - last) < cooldown:

```



这里使用严格小于号 `<`，表示只有间隔小于冷却时间时才抑制告警。



&#x20;3.3 人为引入 Bug

将判断条件中的 `<` 改为 `<=`：

```python

if last is not None and (now - last) <= cooldown:

```

这样会导致事件间隔恰好等于冷却时间时，仍然被错误地抑制。



3.4 Bug 复现过程

设置冷却时间为 10 秒，使用同一事件进行测试：



| 时间戳 | 操作 | 正确逻辑预期 |

|---|---|---|

| 100.0 | 第一次触发 | True，允许创建 |

| 105.0 | 5 秒后再次触发 | False，抑制重复告警 |

| 115.0 | 距最近一次被抑制的尝试达到 10 秒 | True，允许再次创建 |



在错误逻辑 `<=` 下，第三次调用返回 False，与预期不符。

因此，该测试能够稳定复现冷却时间边界错误。



&#x20;3.5 错误原因分析

问题在于边界条件判断符号使用错误。

冷却时间的要求是：时间间隔小于冷却时间时抑制重复告警；当时间间隔恰好达到冷却时间时，应允许再次创建告警。

使用 `<=` 会把等于冷却时间的情况也纳入抑制范围，因此产生边界错误。



&#x20;3.6 修复方案

修改文件：`src/alerting/deduplicator.py`

将错误的 `<=` 恢复为正确的 `<`，保持原有冷却时间判断逻辑。

同时，在 `tests/test\_alert\_system.py` 中新增边界回归测试：

```python

def test\_deduplicator\_allows\_event\_at\_exact\_cooldown\_boundary():

&#x20;   """恰好达到冷却时间时，应允许再次创建告警。"""

&#x20;   from alerting.deduplicator import AlertDeduplicator



&#x20;   dedup = AlertDeduplicator(

&#x20;       cooldowns={"intrusion": 10.0},

&#x20;       default\_cooldown=10.0,

&#x20;       spatial\_grid\_px=50

&#x20;   )



&#x20;   ev = \_make\_event("intrusion", \[1], timestamp=100.0)



&#x20;   assert dedup.should\_create(ev, 100.0) is True

&#x20;   assert dedup.should\_create(ev, 105.0) is False

&#x20;   assert dedup.should\_create(ev, 115.0) is True

```

3.7 测试与验证

（1）错误状态下的反向验证\*\*

在保留错误条件 `<=` 时运行新增测试，测试失败：

\- 100.0 时返回 True；

\- 105.0 时返回 False；

\- 115.0 时仍返回 False，与预期 True 不一致。

这证明新增测试能够捕获人为引入的 Bug。



（2）修复后的回归测试\*\*

恢复正确条件 `<` 后，执行：

```powershell

.\\venv\\Scripts\\python.exe -m pytest .\\tests\\test\_alert\_system.py -q -k deduplicator

```



结果：`6 passed, 8 deselected`。

随后执行：

```powershell

.\\venv\\Scripts\\python.exe -m pytest .\\tests\\test\_alert\_system.py -q -k "not real\_yolo\_bytetrack\_event\_engine\_alert\_system"

```

结果：`13 passed, 1 deselected`。

说明新增边界测试及其他相关告警测试均通过。



（3）测试环境限制\*\*

完整运行告警测试时，有一个 YOLO/ByteTrack 集成测试因环境中安装的是 CPU 版 PyTorch，而测试指定了 `device=0`（CUDA 设备）而失败。

当前环境不具备 CUDA，因此该失败属于测试环境与设备配置不匹配，不能据此判断告警去重逻辑存在问题。本次没有将其作为第二个 Bug，也没有通过修改测试来掩盖该问题。



&#x20;3.8 Git 提交记录

\- 分支：`bug/ai-introduced-bug`

\- Commit：`4f1f67f`

\- 提交说明：`Add cooldown boundary regression test`



四、Git 分支与提交关系

本次工作形成以下提交关系：

```text

refactor/stage0-foundation

&#x20;       |

&#x20;       | 7420893

&#x20;       | Fix Flask template path resolution

&#x20;       v

bugfix/flask-template-path

&#x20;       |

&#x20;       | 4f1f67f

&#x20;       | Add cooldown boundary regression test

&#x20;       v

bug/ai-introduced-bug

```

两个分支均已推送到 GitHub。第二个分支基于第一个分支创建，因此第二个 PR 中包含两个 Commit。



五、总结

&#x20;     本次任务围绕视频监控 AI 集成项目完成了一个已有问题的修复，以及一个由 AI 协助设计、人工引入的新 Bug 的复现与修复。

&#x20;      第一个 Bug 主要涉及 Flask 模板目录路径配置，通过绝对路径方式提高模板定位的稳定性，并对 Web 服务及视频流接口进行了验证。

&#x20;      第二个 Bug 涉及告警去重冷却时间的边界判断，通过将 `<` 错误改为 `<=` 人为引入问题，再通过边界测试复现并定位，最终恢复正确逻辑，并新增自动化回归测试。

&#x20;     整个过程包含问题分析、代码修改、测试验证、Git 分支管理、Commit 和 GitHub 推送，为后续项目维护和问题排查留下了记录。

