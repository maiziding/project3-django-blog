# 随手记 · Django 博客

一个可以公开阅读、登录后发布文章的博客。首页按创建时间从早到晚展示；作者可以编辑自己的文章，其他账户可以阅读。写作页支持长文输入、本地预览、字数统计和未保存提醒。

| 文章首页 | 写作界面 |
|:---:|:---:|
| ![文章首页](docs/previews/final_20261222/home-1440.png) | ![长文编辑界面](docs/previews/reading_drafts_20261218/editor.png) |

## 博客页面与实验要求

首页直接展示博文：同一天的文章共用日期标题，短文显示全文，长文显示开头。文章按发布时间从早到晚排列。阅读页、新建和编辑页、登录注册页面使用同一套样式。

| 实验要求 | 项目中的实现 |
| --- | --- |
| Django 项目 Blog、应用 blogs | `Blog/`、`blogs/` |
| BlogPost 标题、正文、发布时间 | `title`、`text`、`date_added`，另含作者 `owner` |
| 超级管理员与后台发布 | `/admin/`，已通过后台发布、修改示例博文 |
| 主页展示全部博文 | `/`，按 `date_added`、`pk` 升序 |
| 新建、编辑表单 | `/posts/new/`、`/posts/<pk>/edit/` |
| 19-5：公开阅读、登录后写作、仅作者可从前台编辑 | 先检查作者，再绑定表单 |
| 校验表单正常 | 必填、长度、作者权限、CSRF、成功保存均已验证 |

历史版本 25e7bd4 的 70 项后端测试和 24 项浏览器检查见下方链接。三篇原示例内容已在本机后台改为简短的博客操作记录，保留作者和发布时间；本人发布的文章原文未改。

[阅读与提交改进](docs/polish_20261218.md) · [修改与实验核对记录](docs/blog-review.md) · [设计约定](docs/design.md) · [本轮浏览器实测](evidence/reading_drafts_20261218/summary.json)。旧版页面与证据保留在历史目录，当前页面不加载旧封面或纸纹。

## 修改时间、编辑冲突与删除

- 真正编辑后在详情显示最后修改时间，发布时间保持不变；旧文章不回填推测的修改时间。
- 前台编辑提交使用签名版本和数据库条件更新。旧页面不能覆盖已保存的新内容，冲突时并排显示最新正文和刚提交的输入，可核对、在原页面整理并确认保存。确认绑定显示的版本，若再次发生修改，仍会返回冲突。后台保存也会使旧前台表单失效；后台自身不提供并发合并。
- 作者可以进入删除确认页，核对并勾选后删除。GET、取消、其他作者、无CSRF或旧版本确认均不会删除。删除无法恢复。
- **从旧版更新：先备份数据库，执行`python manage.py migrate`，再重启服务。** 0003 增加文章修订字段，0004 新增发布请求表。

[本轮修改及验证](docs/final_20261222.md) · [70项后端结果](evidence/stage4_security/final_20261222_release/summary.json) · [24项浏览器检查](evidence/final_20261222/summary.json)

## 搜索、连续阅读与本机草稿

- 首页支持标题/正文关键词搜索，可组合“普通博文／实验示例”筛选；登录后可选择“我的文章”。条件保留在网址和表单中，无结果时可以清除。
- 默认仍展示全部文章，按发布时间、编号升序。详情页的上一篇/下一篇按全站相同顺序定位；时间相同时顺序稳定。
- 长文摘要优先在完整段落或句子处结束，短文显示全文。首页增加明确的写文章入口。
- 写作页600ms防抖保存本机草稿，按账号和文章分开；恢复前由用户选择，不直接替换服务器正文。浏览器离页前补存最后输入，成功保存后只删除与服务器内容一致的草稿。
- 本机草稿保存在当前浏览器，不跨设备同步；同一账号、同一篇文章（包括新建文章）共用一份草稿，多个标签页按最近保存为准。清理浏览器数据会清除草稿。存储受限时会明确反馈，普通表单仍能发布。

[功能与验证说明](docs/reading_drafts_20261218.md) · [草稿恢复实拍](docs/previews/reading_drafts_20261218/restore.png)

## 阅读与提交细节

- 首页和详情用“实验示例”标记演示文章；普通文章默认不标记。后台可以勾选，前台表单不接受这一字段。
- 标题保留宋体，正文使用系统无衬线字体，作者与时间在手机上至少12px；文章间距适当收紧。
- 原生校验通过后，按钮显示“正在发布…”或“正在保存…”。等待期间锁定输入，阻止当前页面连续点击、重复提交事件与 Ctrl+Enter；后退恢复表单时解除锁定。服务端校验错误保留输入。页面生成的发布编号按账号登记，同一次发布重复提交会返回原文章。无编号的旧表单或调用按新的请求处理。

已有项目更新代码后执行 `.\.venv\Scripts\python.exe manage.py migrate`。`is_demo` 是默认False的新增字段，不重写原文。新生成的演示文章自动标记；以前创建的示例可在后台勾选，`seed_demo` 仍不会修改已有文章。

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

以本次运行 `manage.py test` 的实际输出为准。早期结果和首轮失败记录见 [TESTING.md](TESTING.md)。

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

历史复现：2026-12-14 从 GitHub 重新克隆，在新环境安装依赖后完成数据库初始化、37 项测试、6 个请求探针和 7 个页面／资源检查。演示数据重复初始化新增 0 篇。完整命令与输出见 [远端复现记录](evidence/remote_reproduction_20261214/README.md)。

## 免费公网部署准备

提供 PythonAnywhere Beginner 免费账户部署说明：[操作步骤](docs/pythonanywhere.md)。上线配置和 HTTPS 流程已在本机检查，实际公网发布需在自己的平台账户中完成。密钥在服务器端生成，配置与 WSGI 路径由工具准备；本机文章和密码不上传。
