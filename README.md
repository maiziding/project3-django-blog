# 随手记 · Django 博客

一个可以公开阅读、登录后发布文章的博客。作者可以编辑自己的文章，其他账户可以阅读。首页按创建时间从早到晚展示，后台提供文章管理入口。

## 本机运行

建议使用 Python 3.12–3.14。以下命令在项目目录的 PowerShell 中执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

打开 http://127.0.0.1:8000/ 阅读文章或注册账户；后台地址为 http://127.0.0.1:8000/admin/ 。超级用户的名称和密码由你在终端交互设置，密码不会显示在屏幕上。

可以先通过后台新增两篇文章，也可以用自己的账户在前台发布。需要演示内容时，执行 `python manage.py seed_demo --username 你的用户名`。这个命令只添加缺少的演示文章，不覆盖已有内容，不创建账户或修改密码。

## 功能与结构

| 文件或目录 | 内容 |
|---|---|
| `Blog/` | 配置、总路由、日志格式与运行入口 |
| `blogs/` | 文章模型、表单、视图、后台、迁移和测试 |
| `accounts/` | 注册及 Django 登录、退出路由 |
| `templates/`、`static/` | 页面、错误提示和响应式样式 |
| `evidence/` | 选定运行的验证记录 |
| `logs/events.jsonl` | 本机生成的动作、拒绝事件及意外异常日志 |

文章包含标题、正文、创建时间和作者。标题最长 160 字符，正文最长 20,000 字符。作者由当前登录账户确定，编辑前会先核对归属；页面上隐藏按钮和服务端检查同时保留。

新建与编辑共用表单逻辑，空白和超长输入返回填写提示。文章正文按普通文本显示并保留换行。注销使用带 CSRF 令牌的 POST 表单。

## 检查

```powershell
python manage.py check
python manage.py test --verbosity 2
```

测试使用独立临时数据库。测试代码中的固定口令只用于临时测试账户，与本机账户无关。日志采用 UTC 时间，记录事件、用户编号与文章编号；不会主动记录密码、会话或表单正文。预期的权限拒绝也是测试证据，需要结合测试结果区分。

本机 SQLite 数据库、随机开发密钥、日志和缓存不上传。首次运行会生成本机开发密钥，保存在 `.local/secret_key`。`requirements.txt` 给出依赖范围，实际运行版本另存于 `requirements-lock.txt`。

默认配置用于本机开发。部署时应设置 `DJANGO_DEBUG=0`、独立的 `DJANGO_SECRET_KEY` 和正确的 `DJANGO_ALLOWED_HOSTS`，并另行完成 HTTPS、静态文件和服务配置。

## 页面与验证记录

![文章首页](docs/previews/home_desktop.png)

基础验证见 [TESTING.md](TESTING.md)。截图由自动化浏览器在本机采集。

实现依据：[Django 表单](https://docs.djangoproject.com/en/5.2/topics/forms/modelforms/)、[认证](https://docs.djangoproject.com/en/5.2/topics/auth/default/)、[CSRF](https://docs.djangoproject.com/en/5.2/ref/csrf/)。

## 权限与日志复核

37 项测试及 6 个独立请求探针已通过。登录、退出和失败事件会留下记录，表单错误记录字段名，权限拒绝记录请求方式、路由与编号。意外异常保留堆栈，并对本项目已知提交字段和令牌进行脱敏。首轮失败与修复见 [专项检查记录](docs/security_review.md)。

## 写作界面

正文随内容展开，顶部可随时保存，支持本地预览、字符计数及未保存提醒。使用 Ctrl + Enter 提交；预览按普通文本展示段落与换行。交互及布局检查见 [编辑页调整记录](docs/editor_review.md)。
