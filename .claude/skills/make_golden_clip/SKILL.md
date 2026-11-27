\---

name: make\_golden\_clip

description: 从源监控视频剪取指定时间段的黄金测试片段，并在 data/evaluation 下自动生成配套的标注 JSON 骨架与元数据骨架（字段与仓库标注模板一致）。当用户要求"剪视频片段/做黄金片段/生成评测数据/截取测试视频"时使用。

\---



\# make-golden-clip 流程



1\. 在项目根目录运行：

&#x20;  `python .claude/skills/make\_golden\_clip/scripts/make\_golden\_clip.py <源视频> --start <秒> --end <秒> --name <片段名>`

2\. 脚本输出三件套：`data/evaluation/videos/<name>.mp4`、`annotations/<name>.json`、`metadata/<name>\_metadata.json`。

3\. 提醒用户：

&#x20;  - 标注 JSON 的 `annotations` 数组需按 `data/evaluation/annotations/ANNOTATION\_GUIDE.md` 人工填写（不得伪造标注）；

&#x20;  - 元数据的 `source\_url` / `license` / `download\_date` 必须补填（来源合规要求）。

4\. 验证：确认输出文件存在、片段帧数/时长合理、JSON 字段完整。



