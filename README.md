# 随手记 · Django 博客

一个可以公开阅读、登录后发布文章的博客。首页按创建时间从早到晚展示；作者可以编辑自己的文章，其他账户可以阅读。写作页支持长文输入、本地预览、字数统计和未保存提醒。

| 文章首页 | 写作界面 |
|:---:|:---:|
| ![文章首页](docs/previews/watercolor/home.png) | ![长文编辑界面](docs/previews/watercolor/editor.png) |

## 水彩日记设计

青绿水彩封面、暖纸底色、中文宋体与书签细节。视觉重心是首屏翻开的日记本：它先建立记录生活的氛围，「翻开日记」再把阅读带到真实文章。归档仍按创建时间从早到晚显示。阅读页、写作页、登录和异常页面保持同一套颜色与字体。

- 插画随项目保存在本地，WebP 约 451 KiB，无外部字体或付费服务依赖。
- 已检查 1440、900、390、320 像素宽度、200% 放大、图片慢加载/失败和长标题/用户名。
- 发布与修改在独立测试库中实际填写验证，现有 4 篇文章的内容、作者、创建时间哈希未改变。
- [设计约定](docs/design.md)、[检查与素材说明](docs/watercolor-review.md)、[浏览器检查记录](evidence/watercolor_design/browser_summary.json)。

## 本机运行

已验证环境：Windows、Python 3.14.6、Django 5.2.20。下面使用 PowerShell，全程通过项目内的 Python 执行，避免装到其他环境。

**1. 下载、安装和初始化数据库**

```powershell
git clone https://github.com/maiziding/project3-django-blog.git
cd project3-django-blog
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe manage.py migrate
```

**2. 创建自己的管理员账户**

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

按终端提示设置用户名和密码，等待命令完成。密码输入时不显示字符。

**3. 启动网站**

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

打开 [首页](http://127.0.0.1:8000/) 或 [管理后台](http://127.0.0.1:8000/admin/)。前台也可以注册普通账户。终端保持运行，结束时按 Ctrl + C。

首次运行的数据库为空。可以通过后台新增文章，或在前台登录后发布。需要两篇演示文章时，在另一个项目终端执行：

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo --username 你的用户名
```

这里填写已经创建的用户名。重复执行会跳过同一作者已有的同标题文章，不覆盖正文、不重置密码。截图中的本人文章是在网页中实际发布的，演示命令提供另外两篇短文。

`requirements-lock.txt` 记录验证使用的版本；`requirements.txt` 给出 Django 5.2 的依赖范围，便于后续更新。

## 功能与权限

文章模型 `BlogPost` 包含标题、正文、创建时间和作者。标题最多 160 字符，正文最多 20,000 字符。首页按创建时间升序排列，同一时间再按编号排序。

| 操作 | 访客 | 作者 | 其他已登录用户 |
|---|---|---|---|
| 阅读文章 | 允许 | 允许 | 允许 |
| 发布文章 | 跳转登录 | 允许 | 允许，以当前账户署名 |
| 编辑指定文章 | 跳转登录 | 允许 | 403 |

发布时由服务器设置作者。编辑时先检查归属，再处理表单，直接提交请求也遵循同一规则。超级用户通过 Django 后台管理文章，前台编辑入口仍按作者判断。

正文按普通文本保存并保留换行，预览也使用普通文本。修改后显示未保存状态，支持 Ctrl + Enter 提交；JavaScript 未启用时仍能使用原生表单保存。退出登录采用带 CSRF 令牌的 POST 表单。

## 项目结构

| 文件或目录 | 职责 |
|---|---|
| `Blog/` | 配置、总路由、日志格式和可选测试运行器 |
| `blogs/` | 文章模型、表单、视图、后台、迁移及测试 |
| `accounts/` | 注册、登录退出路由与认证事件记录 |
| `templates/`、`static/` | 页面、样式及编辑器交互 |
| `tools/security_probe.py` | 在临时测试数据库中记录关键请求和日志 |
| `docs/` | 页面截图、截图来源、错误分析和界面调整记录 |
| `evidence/` | 首轮失败、修复后测试和本人操作核验记录 |

## 测试与日志

在项目目录的新终端执行：

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test blogs accounts --verbosity 2
```

当前共 37 个测试方法，覆盖发布、编辑、账户、越权请求、CSRF、登录跳转、会话和日志。另有 6 个请求探针、10 项编辑器浏览器检查。具体结果及首轮 6 项失败的处理过程见 [TESTING.md](TESTING.md)。

探针输出目录需使用新名称：

```powershell
.\.venv\Scripts\python.exe tools/security_probe.py --out evidence/my_request_probes
```

测试和探针使用临时数据库，不修改本机文章。测试代码中的固定口令用于临时账户。

运行日志保存在 `logs/events.jsonl`，采用 UTC 时间，包含事件名、用户和文章编号、请求方式与路由；表单错误记录字段名。意外异常保留调用堆栈，并对本项目已知提交字段、Cookie 和认证令牌进行脱敏。预期的 403 是权限处理结果，需结合测试判定查看。

[报告截图](docs/report_screenshots/README.md)记录了实际页面、账户角色、HTTP 状态和采集方式；[本人原始截图](docs/manual_screenshots/)单独保存。自动化采集和本人操作分别标注。

## 本地文件与配置

数据库、账户凭据、运行环境、随机开发密钥和日常运行日志由本机生成，已在 `.gitignore` 中排除。选定的测试证据另存于 `evidence/`。首次启动生成的开发密钥位于 `.local/secret_key`。

默认配置用于本机开发。正式部署时需设置 `DJANGO_DEBUG=0`、独立的 `DJANGO_SECRET_KEY` 和 `DJANGO_ALLOWED_HOSTS`，并配置 HTTPS、静态文件和应用服务。

实现依据：[Django 表单](https://docs.djangoproject.com/en/5.2/topics/forms/modelforms/)、[认证](https://docs.djangoproject.com/en/5.2/topics/auth/default/)、[CSRF](https://docs.djangoproject.com/en/5.2/ref/csrf/)、[测试客户端](https://docs.djangoproject.com/en/5.2/topics/testing/tools/)。

## 远端全新环境复现

2026-12-14 从 GitHub 重新克隆，在新环境安装依赖后完成数据库初始化、37 项测试、6 个请求探针和 7 个页面／资源检查。演示数据重复初始化新增 0 篇。完整命令与输出见 [远端复现记录](evidence/remote_reproduction_20261214/README.md)。

## 免费公网部署准备

提供 PythonAnywhere Beginner 免费账户部署说明：[操作步骤](docs/pythonanywhere.md)。上线配置和 HTTPS 流程已在本机检查，实际公网发布需在自己的平台账户中完成。密钥在服务器端生成，配置与 WSGI 路径由工具准备；本机文章和密码不上传。
