# 测试与过程记录

2026-12-14 至 2026-12-18 在 Windows 环境验证，项目已验证环境包括 Python 3.14.6、Django 5.2.20。当前 53 个测试方法全部通过；本轮检索、连续阅读和草稿功能另有 31 项浏览器检查通过。早期请求探针和编辑器检查保留在历史记录中。一个方法中可能包含多个输入组合，数量按测试方法统计。

## 结果与证据入口

| 阶段 | 结果 | 原始记录 |
|---|---|---|
| 核心功能 | 15/15 | [基础测试输出](evidence/stage3_basic/tests.txt) |
| 新增专项检查，修复前 | 16/22，6 项失败 | [逐项结果与断言堆栈](evidence/stage4_security/before/checks.jsonl) |
| 日志修复后，全部测试 | 37/37 | [完整复测](evidence/stage4_security/after/checks.jsonl) |
| 编辑页优化后，全部测试 | 37/37 | [最新功能复测](evidence/stage4_security/editor_v2/checks.jsonl) |
| 请求探针 | 6/6 | [状态码与数据摘要](evidence/stage4_security/probes/requests.jsonl) |
| 编辑页浏览器检查 | 10/10 | [交互与布局记录](evidence/editor_v2/browser_checks.jsonl) |

运行命令、起止时间、退出码和源文件校验值在各阶段 `summary.json` 或 `manifest.json` 中。历史校验值对应当次运行文件的实际字节，当前源文件的换行规范由 `.gitattributes` 统一。早期记录保留原样。

## 功能与权限检查

| 内容 | 实际行为 |
|---|---|
| 首页、详情与空列表 | 公开可读；空列表显示引导 |
| 时间顺序 | 按创建时间、编号依次升序 |
| 未登录访问写操作 | 跳转登录，文章不改变 |
| 正常发布与编辑 | 保存后跳转详情；作者和创建时间保持正确 |
| 伪造作者、其他用户编辑 | 作者字段由服务端决定；越权 GET/POST 返回 403，表单未绑定 |
| 空白或超长输入 | 显示错误，不新增或改写记录 |
| 不存在或已删除的文章 | 404 |
| 正文中的脚本标签 | 作为文本转义显示 |
| 注册、登录、退出 | 正常流程通过；重复用户名、错误密码和密码不一致被处理 |
| CSRF | 缺失、错误、登录前旧令牌和外站 Origin 被拒绝；有效令牌可保存 |
| 会话与跳转 | 登录轮换会话；退出后的旧会话不能写入；站外 next 地址被拒绝 |
| 构造保存异常 | 返回 500，记录脱敏堆栈，无新增文章 |

CSRF 用例显式启用 `enforce_csrf_checks=True`。普通客户端默认放宽 CSRF，因此同时保留有效令牌的正常路径和无效令牌的拒绝路径。

## 首轮失败、原因与修改

首轮 22 项专项检查中，文章权限、CSRF 和会话处理通过，6 项失败集中在日志：登录成功、失败和退出缺少事件；表单错误、权限拒绝和 CSRF 事件缺少定位字段；构造异常中的输入值进入堆栈。

修复时连接 Django 认证信号，复用日志上下文记录 method、route、用户和文章编号；表单错误只记录字段名；格式化消息与堆栈前替换已知敏感请求值。复测的 22 项专项检查全部通过，原有 15 项也通过。

[专项分析](docs/security_review.md)逐项列出首轮现象、修改和验证。堆栈用例通过 mock 故意抛出包含临时哨兵文本的异常，是构造故障对照，没有使用真实密码。

[探针事件日志](evidence/stage4_security/probes/events.jsonl)保留了实际拒绝事件和脱敏堆栈；请求状态与数据库内容摘要可以相互核对。

## 浏览器与本人操作

核心阶段由 Edge 自动执行后台建文、注册、发布和编辑，保留 [7 条检查及 1 条汇总](evidence/stage3_basic/browser_checks.jsonl)。之后又检查了长文自动高度、滚动保存栏、预览往返、HTML 文本预览、无效字段定位、900/390/320 像素布局和未保存提醒，见 [编辑页调整记录](docs/editor_review.md)。

本人使用 maiziding 账户完成注册、发布文章和保存正文修改，并提出编辑页优化意见、提交原始截图。注册、发布及修改的数据库核验信息保存在 [本人操作证据](evidence/stage6_manual/)，正文使用校验值记录。页面截图的角色、地址和采集方式见 [截图说明](docs/report_screenshots/README.md)。

后台演示建文、自动化测试、请求探针和自动截图由工具执行；它们与本人操作分开记录。

## 验证脚本的调试记录

第一次浏览器验证在后台保存文章后，数据库核对触发 `SynchronousOnlyOperation`。同步浏览器工具运行时，当前线程具有活动事件循环；Django 阻止在其中直接执行同步数据库查询。

将核对查询交给独立线程后，完成后续验证，没有关闭 Django 的异步安全保护。此问题发生在外部验证脚本。异常文字来自当时终端输出摘录，首次完整堆栈没有另存。

## 重新验证

普通验证：

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test blogs accounts --verbosity 2
```

逐项保存结果时，使用新的输出目录：

```powershell
New-Item -ItemType Directory -Path evidence/my_security_run
$env:BLOG_TEST_EVIDENCE = (Join-Path (Get-Location) 'evidence/my_security_run/checks.jsonl')
.\.venv\Scripts\python.exe manage.py test blogs accounts --verbosity 2 --testrunner Blog.testing.EvidenceRunner
Remove-Item Env:BLOG_TEST_EVIDENCE
.\.venv\Scripts\python.exe tools/security_probe.py --out evidence/my_request_probes
```

测试和探针创建、销毁临时测试数据库。本机演示文章保持原样。后续新增表单字段时，需要同步检查日志脱敏范围；部署配置和并发使用情况仍需在实际部署环境验证。

## GitHub 全新环境复现

已完成新克隆、新环境和锁定依赖安装，37 项测试与 6 个请求探针通过。实际运行提交、命令输出和页面检查见 [复现证据](evidence/remote_reproduction_20261214/README.md)。

## 博客页面修订

- [最终37项复测](evidence/stage4_security/blog_revision_final/summary.json)
- [28项浏览器流程](evidence/blog_revision/summary.json)
- [长标题、长用户名与演示命令](evidence/blog_revision/stress-and-seed.json)
- [三篇示例内容修改与本人文章校验](evidence/blog_revision/content_changes.json)

第一轮结果为36/37：登录失败的页面已经显示正确错误，但旧测试仍在查找旧版提示语。修改为核对 `invalid_login`、具体错误文本、alert 区域和未登录状态后，37项通过。原始失败输出保留在 `evidence/stage4_security/blog_revision/`，没有删去失败用例。

## 阅读与提交改进（2026-12-17 至 18）

[41项测试](evidence/stage4_security/polish_20261217/summary.json)包括4项新增示例标记用例：默认普通文章、前台不能伪造/删除标记、首页详情标记一致、演示命令保留已有真实文章。

[32项浏览器检查](evidence/polish_20261218/summary.json)覆盖真实发布/编辑、错误后保留输入、预览、4种视口与200%放大；通过提交事件后的导航暂停，观察等待状态并尝试重复点击/快捷键/提交事件，释放后检查只有一个实际POST及一个新增记录。浏览器后退后表单可编辑。提交状态截图使用隔离测试库，正文是测试数据。

首次脚本将原生POST导航挂起后，再定位旧页面按钮，发生等待超时；首轮成功项保留在本地记录中。修改验证方式为暂停默认导航、检查提交事件和可见状态，再释放实际提交。应用代码未因该脚本超时调整。此测试说明当前页面的防连续提交，不覆盖跨标签页、独立客户端或HTTP重放幂等。

## 检索、连续阅读与本机草稿

[53项后端用例](evidence/stage4_security/reading_drafts_20261218/summary.json)包含原有41项及12项新增：标题/正文搜索、组合过滤、我的文章隔离、匿名登录提示、非法参数、搜索转义、时间与编号顺序、摘要边界，以及保存后的草稿清理标记。

[31项浏览器检查](evidence/reading_drafts_20261218/summary.json)覆盖真实发布/修改、恢复与删除草稿、清空/撤销输入、两个账号与不同文章隔离、服务器正文较新时的恢复选择、另一个标签页更新草稿时保存旧提交、存储失败、辅助脚本加载失败、关闭JavaScript后的原生发布、4种视口与200%放大。样例账户与新增测试文章均在独立数据库。

第一次浏览器脚本在等待损坏JSON草稿被新输入替换时，等待条件本身直接JSON.parse抛错；改为等待条件捕获解析错误，再完成后续检查。应用对损坏草稿的读取已捕获异常；没有把等待脚本异常当成应用错误，也没有隐去这次调试。

本机原有四篇文章含示例标记的快照，在任务开始和结束完全相同。图片为原始Edge浏览器截图，手机尺寸属于视口模拟。


## 2026-12-22 本轮收尾

70项后端测试通过（原53项加17项修改时间、签名版本、原子条件更新及删除回归），结果见`evidence/stage4_security/final_20261222_release`。24项独立实验库浏览器检查见`evidence/final_20261222/browser.jsonl`。原有成功编辑用例改为提交实际GET表单中的版本，不再绕过网页新增规则。

真实数据库只做0003迁移和读取核验：4篇文章的原字段哈希不变，修改时间均保持空值。测试发布/删除仅在独立实验库。截图中的report_admin/report_writer为独立测试账户，未提供密码或会话。视口检查不代替实体手机及完整无障碍审计。
