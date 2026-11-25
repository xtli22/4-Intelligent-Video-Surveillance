# BUG-005 Web 首页 500（TemplateNotFound），页面提示视频流连接失败

| 项 | 内容 |
|---|---|
| 编号 | BUG-005 |
| 发现时间 | 2026-11-25（用户反馈打开 index.html 显示“视频流连接失败”） |
| 引入阶段 | Web 界面初始化 |
| 来源 | **AI 引入**：Flask `template_folder` 使用相对路径 |
| 严重级别 | 高（Web 首页完全不可用） |
| 状态 | 已修复 |
| 关联文件 | `src/all_in_one_system.py`、`templates/index.html` |
| 回归测试 | `tests/test_e2e_cli.py::test_web_template_dir_resolves_and_renders` |

---

## 1. 现象

启动 `--web_interface` 后：

- 浏览器访问 `http://127.0.0.1:5000/` 返回 **500 Internal Server Error**；
- `/stats`、`/api/alerts` 正常，说明服务本身已启动；
- 如果直接双击打开 `templates/index.html`，页面显示“视频流连接失败，请检查系统状态”。

日志：

```text
jinja2.exceptions.TemplateNotFound: index.html
127.0.0.1 - - "GET / HTTP/1.1" 500 -
```

## 2. 根因

```python
self.app = Flask(__name__, template_folder='templates')
```

Flask 的 `template_folder` 相对路径按**模块目录**解析。以
`python -m all_in_one_system` 启动时模块目录是 `src/`，于是 Flask 去找
`src/templates/index.html`，而模板实际在项目根目录 `templates/`。

同时，`templates/index.html` 里的 `<img src="{{ url_for('video_feed') }}">`
只有经过 Jinja 渲染才有效；直接以 `file://` 打开时既没有渲染后的地址，
也没有后端服务，必然显示连接失败。

## 3. 修复

1. 新增 `resolve_template_dir()`，以 `__file__` 为基准返回项目根目录的
   `templates/` 绝对路径，并在 `init_web_server()` 中使用；
2. `index.html` 检测 `window.location.protocol === 'file:'`，直接提示
   “请先启动系统，然后访问 http://localhost:5000/”，不再反复请求后端。

## 4. 验证

最终代码实测（端口 5056）：

```text
GET /            => 200, len=15599, src="/video_feed" 渲染正确
GET /video_feed  => 200, multipart/x-mixed-replace, 4s 收到 6.3 MB JPEG 帧
```

回归测试同时校验模板目录存在、Jinja 能渲染出 `/video_feed` 地址、
页面包含 `file://` 提示逻辑。
