# 随手记 · Django 博客

随手记可以公开阅读，注册后可以发布文章，登录作者可以编辑自己的文章。首页按首次发布时间从早到晚分组，每页至多 12 篇。读者可以按标题、正文、月份和文章类型查找，翻页会沿用当前筛选。默认使用连续翻页，保留显示页码的普通分页入口。从搜索结果打开文章后，可以回到原结果与文章位置。首页标题旁有「项目源码 · GitHub」，可直接打开[本仓库](https://github.com/maiziding/project3-django-blog)。

当前界面使用深蓝页眉、折页徽标和青绿色补录提示。下面的移动端截图取自新版页面实际运行，图中的文章是实验数据。

![新版界面的移动端补录提示](evidence/reading_continuity/current-interface.png)

| 手机月份查找 | 编辑冲突 |
| --- | --- |
| ![手机宽度下按月份查找](evidence/reading_continuity/new-month.png) | ![同页核对两份文字](evidence/writing_flow/latest/after-conflict.png) |

## 筛选与分享

归档结果会显示正在使用的关键词、月份、文章类型与作者范围。点击任一筛选项的 ×，会取消该项并从第 1 页读取其余结果。公开筛选可在「分享筛选」展开后复制链接。链接记录筛选条件，接收者从第 1 页查阅。「我的文章」按当前登录账号筛选，因此只显示筛选项。

使用键盘时，归档页提供「跳到文章列表」入口。从详情返回后，焦点停在原来的文章或补录条目，可按 Tab 继续阅读。通过详情页的「上一篇」或「下一篇」连读后，仍可回到最初打开文章的筛选结果与位置。

## 跨设备草稿

在「写文章」填写标题或正文，点「保存到账号」。换浏览器或设备用同一账号登录，在「写文章」点「查看账号草稿列表」。每个账号可保留多篇草稿，列表显示标题和最后保存时间，只有作者可以查看与操作。发布一篇后，其他草稿仍可继续编辑。较早打开的页面提交时会保留输入并提醒核对更新。文章发布后进入公开归档，重新提交同一次发布会打开已生成的文章。

已有数据库需先执行 `manage.py migrate`，0006 迁移创建账号草稿表，0008 迁移解除单篇限制并保留已有草稿。

已在 Edge 和 Chrome 的独立登录会话验证同时保存两篇、发布一篇后续写另一篇以及不同账号隔离。[移动端列表实拍](evidence/account_drafts/draft-list-mobile.png) · [验收结果](evidence/account_drafts/observations.json)

## 稍后读

登录后，在文章详情选择「加入稍后读」，从页眉的「稍后读」可以查看和移除自己的收藏。换浏览器登录同一账号后，列表会继续显示已收藏的文章。同一账号重复收藏同一篇文章会保留一条，公开文章的访问方式沿用原来的详情入口。已有数据库先运行 `manage.py migrate`，0007 迁移会创建收藏表。

Edge 与 Chrome 的独立会话已实测跨浏览器收藏同步、不同账号隔离和重复收藏。可查看[验收结果](evidence/read_later/observations.json)与[Chrome 收藏列表实拍](evidence/read_later/read-later-chrome.png)。

## 课程验收路线

按「本机运行」启动服务并创建超级管理员后，可在浏览器中按下列顺序检查。建议使用测试文章和两个普通账户 A、B。

| 要求 | 操作 | 应观察到的结果 |
| --- | --- | --- |
| 19-1 后台发文 | 用超级管理员进入后台，在「文章」中添加两篇短文，给它们填写不同的补录发布时间。 | 游客打开首页和两篇详情，按发布时间从早到晚看到文章。 |
| 19-1 前台表单 | 用 A 注册并登录，从「写文章」发文，再用该文的编辑入口修改标题和正文。 | 发布后能打开详情，编辑后同一篇文章显示更新后的内容。 |
| 19-5 登录限制 | 退出后继续阅读文章，再点「写文章」或访问刚才保存的编辑地址。 | 阅读可用，写入入口跳转登录。 |
| 19-5 作者权限 | 登录 B，访问 A 的编辑地址，然后重新打开文章详情。 | 编辑地址返回 403，原文仍可公开阅读。直接提交编辑请求的拒绝行为由后端测试覆盖。 |
| 补录后的重新搜索 | 保留关键词和月份，翻到下一页后点「重新搜索当前条件」。 | 回到该组筛选的第 1 页，可重新翻页查阅后补入已读区的文章。 |

## 最新版验收

先按「本机运行」克隆并安装锁定依赖，在项目根目录执行以下命令。浏览器验收另需安装 Microsoft Edge 和 Google Chrome。

```powershell
.\.venv\Scripts\python.exe -m pip install playwright==1.66.0
.\.venv\Scripts\python.exe -X utf8 tools/verify_submission.py --out .\submission-check --browser
```

去掉 `--browser` 可运行迁移一致性检查、102 项 Django 测试、27 组分页对照与 48 篇跨页反例。完整命令还会跑 320 × 844 模拟触屏验收，以及 Edge、Chrome 独立会话中的草稿和收藏验收。脚本使用临时数据库，输出每步日志、原始 JSON 和浏览器截图。任一步失败时返回非零退出码。再次运行请使用新的输出目录。

48 篇反例中，读完第 2 页后于 R18、R19 之间补录 X。跳过第 3 页的提示后，第 4 页的未读补录数从旧版的 0 变为新版的 1。两种模式的主列表均完整返回原有 48 篇。打开 X 后返回原位，X 从未读计数中移除。同一筛选和浏览器会话可保留未打开的补录，新查阅另计。升级已有数据库时，先执行 `manage.py migrate` 应用 0009。见[实测证据](evidence/backfill_retention/README.md)。

## 作业复验（历史基线）

下面的命令在 Windows PowerShell 下运行，使用 Python 3.14.6。从尚未包含 `blog-review` 的目录开始。

```powershell
git clone https://github.com/maiziding/project3-django-blog.git blog-review
if ($LASTEXITCODE) { throw "克隆失败，请检查 GitHub 连接。" }
cd blog-review
git checkout --detach cef318eb8ea2ffe28dfab5d887ec4bd0e2446f6c
if ($LASTEXITCODE) { throw "没有切换到指定提交。" }
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
if ($LASTEXITCODE) { throw "依赖安装失败。" }
.\.venv\Scripts\python.exe manage.py test blogs accounts --verbosity 1
if ($LASTEXITCODE) { throw "后端测试未通过。" }
.\.venv\Scripts\python.exe -X utf8 tools/verify_reading_continuity.py . backfill --out .\backfill-run
```

预期后端输出 `Ran 87 tests` 和 `OK`。分页脚本输出 `All 27 cases passed`，完整结果保存在 `backfill-run/observations.json`。命令使用临时 SQLite，不需要先建管理员或准备本机博客数据。再次复跑时，将输出目录换成一个新名字。

手机部分需要本机安装 Microsoft Edge，并在同一虚拟环境执行 `python -m pip install playwright==1.66.0`。使用虚拟环境中的 Python 将最后一条命令的 `backfill --out .\backfill-run` 改成 `backfill-mobile --out .\backfill-mobile-run`，目录内会生成四张截图及 `observations.json`，记录是否回到原文及主列表是否保持一致。

## 本机运行

本次实验使用 Windows、Python 3.14.6、Django 5.2.20 和 SQLite。以下命令适用于 PowerShell。

```powershell
git clone https://github.com/maiziding/project3-django-blog.git
cd project3-django-blog
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

打开 [博客首页](http://127.0.0.1:8000/) 或 [管理后台](http://127.0.0.1:8000/admin/)。首次迁移生成空库。可以在后台新增短文，也可以在前台注册后发布。需要示例数据时，在另一个终端运行以下命令，把“你的用户名”换成已创建的用户名。重复执行会跳过该作者已有的同名示例。

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo --username 你的用户名
```

升级已有项目时，先备份 SQLite 文件，再执行迁移并重启本机服务。迁移 0004 新增发布请求表，0005 使管理员可在新增文章时填写原发布时间。仓库中的演示截图使用实验账号。

## 实验要求与实现

| 要求 | 实现 |
| --- | --- |
| 19-1 博客 | 项目 Blog、应用 blogs、模型 BlogPost，包含标题、正文、发布时间 |
| 后台发布与按时阅读 | 管理员可发文。公开首页以发布时间、主键升序展示全部文章 |
| 新建和编辑 | 两个页面复用 Django ModelForm，保存后跳转到详情。输入错误会回填表单 |
| 19-5 保护博客 | 每篇文章有作者。匿名读者可以浏览，发布要求登录，编辑视图在绑定表单前检查作者归属 |

编辑表单携带文章版本。遇到 409 时，可以在同页比较服务器已存正文和刚提交的文字，整理后按所核对的版本再次保存。确认期间如有新的修改，仍会返回冲突。发布表单的请求编号按作者登记，同一编号重发时返回已创建的文章。

浏览器草稿可以在刷新后找回，范围限于当前浏览器和账号。关闭 JavaScript 时仍可提交原生表单。详情页支持按时间翻阅和查看最后修改时间。

## 复验旧文补录

管理员在 Django 后台新增文章时，可选填“补录发布时间”。留空时以当前时间发布，编辑已有文章时发布时间固定。前台默认按发布时间和主键连续翻页。查阅开始后新增且落入已读范围的匹配记录，可以从前向翻页时的“查看补录”入口打开。收起补录后继续当前列表。连续翻页时可点「重新搜索当前条件」，沿用关键词、月份、文章类型和作者范围，从第 1 页重读。普通分页入口保留用于对照。

使用同一关键词、升序排序及每页 12 篇，比较普通分页、游标分页、带补录提示的游标分页。9 个增删条件共 27 组，普通分页在 1 个条件重复 R12、在 2 个条件漏读 R13。两种游标方案都避免了这些错位，只有提示方案能从当前查阅流程找到前置补录 X。结论适用于保留原排序键的受控用例。

```powershell
.\.venv\Scripts\python.exe manage.py test blogs accounts
.\.venv\Scripts\python.exe -X utf8 tools/verify_reading_continuity.py . backfill --out .\backfill-run
```

复验程序生成 24 篇实验文章，在临时 SQLite 库中执行，不影响本机博客的数据。输出目录须为新目录。87 项后端测试通过，其中包含第二页旧文补录直达及返回用例。逐页编号、SQL 查询计数和浏览器步骤见[旧文补录实验](evidence/backfill_notice/README.md)。旧版和新版的手机旧文返回对照见[连续阅读复验](evidence/reading_continuity/README.md)。

## 补录直达验收

36 篇用例从 R01 到 R36 按发布时间读取。读完第 2 页后，在 R18 与 R19 之间补录文章 X。进入第 3 页时，主列表仍从 R25 开始，点击「查看补录」可以直接打开 X。从详情返回会定位到补录中的 X，关闭补录后继续读同一批主列表。用例同时检查关键词与月份的保留。

提示覆盖首批边界以前的本次新增旧文，也覆盖上一页读取后插入到当前已翻过范围内的文章。后者应在下一页查看。需要回查更早的旧文时，可以用「重新搜索当前条件」。

使用本机运行所建的虚拟环境，另外安装 Playwright，并确保 Microsoft Edge 可用。在 PowerShell 中执行：

```powershell
.\.venv\Scripts\python.exe -m pip install playwright==1.66.0
.\.venv\Scripts\python.exe -X utf8 tools/verify_reading_continuity.py . backfill-direct-mobile --out .\backfill-direct-mobile-run
```

脚本使用 320 × 844 触控模拟并关闭 JavaScript，输出四张截图和 `observations.json`。已存在的输出目录应换一个新名字。可查看[移动端验收结果与实拍截图](evidence/backfill_notice/README.md#36-篇补录直达复验)。

## 手机查找与动态翻页（上一阶段）

移动浏览器的核验任务是搜索旧文、打开第二页的一篇文章，再从详情返回。新版保留结果与原文章锚点，增加月份查找。游标按发布时间和文章主键继续取下一段。普通分页对照仍可在首页切换。

24 篇的动态对照中，前置补录让普通分页重复 R12，删除已读文章让普通分页漏掉 R13。游标分页在这些用例中均未重复或漏读原有且仍存活的文章。共 80 项后端测试通过。步骤、原始序列和移动截图见 [连续阅读复验](evidence/reading_continuity/README.md)。

## 归档验证（上一阶段）

固定同一批文章，比较旧版、只改排版、每页 12 篇三种方案。192 篇时，完整改造的首页响应由 82,639 字节降至 7,446 字节，文章节点由 192 减到 12，SQL 查询由 1 次增至 2 次。48 篇跨四页按顺序全部可达。该阶段 76 项后端测试通过。完整数据、截图和运行方法见 [首页归档对照](evidence/archive_study/README.md)。

## 写作流程验证

以 `25e7bd4` 为对照，前后版本分别在临时空库启动，执行相同的发文、两标签页编辑和重复提交步骤。

| 检查 | 改进前 | 改进后 |
| --- | --- | --- |
| 旧页提交 | 409，已存正文和本次输入均保留，须重开编辑页 | 409，同页核对两份正文并继续保存 |
| 同一表单顺序提交两次 | 两次均 302，新增两篇 | 两次均 302，新增一篇并跳转到同一详情 |
| 空标题、他人编辑 | 服务端拒绝保存 | 空标题保留输入，他人编辑返回 403，数据库记录不变 |

该阶段 73 项后端测试通过。浏览器另核对了后台发布、公开排序、草稿恢复、四种视口及关闭 JavaScript 后的发布。完整结果、截图和重跑步骤见 [本轮验证记录](evidence/writing_flow/latest/README.md)，历史检查见 [TESTING.md](TESTING.md)。

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test blogs accounts
```

发布重试试验使用两次顺序请求，结论限于带相同编号的表单。后台编辑自身没有并发合并功能。本次测试沿用了已安装的锁定依赖。

## 代码位置

| 路径 | 内容 |
| --- | --- |
| [Blog/](Blog/) | Django 配置和总路由 |
| [blogs/](blogs/) | 文章、表单、权限、写入规则和测试 |
| [accounts/](accounts/) | 登录、注册和退出 |
| [templates/](templates/) 与 [static/](static/) | 阅读页、写作页、预览和本地草稿 |
| [tools/verify_reading_continuity.py](tools/verify_reading_continuity.py) | 复验查找、返回与三种分页 |
| [tools/verify_writing_flow.py](tools/verify_writing_flow.py) | 使用临时数据库运行浏览器用例 |

本地数据库、虚拟环境、运行日志和开发密钥由运行环境生成。README 中的运行方式适用于本机开发。
