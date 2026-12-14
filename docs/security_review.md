# 权限、异常与日志专项检查

检查日期：2026-12-14。使用 Python 3.14.6、Django 5.2.20。

## 结果

首轮新增 22 项检查：16 项通过、6 项失败。修复后运行全部 37 项，全部通过，包含原有 15 项基础检查和 22 项专项检查。另有 6 个临时数据库请求探针，均通过。

| 检查组 | 实际行为 |
|---|---|
| 他人直接访问或提交编辑 | 403；表单构造函数未调用，原记录保持不变 |
| 缺失、错误或登录前的旧 CSRF 令牌 | 403；不创建或修改文章 |
| 合法作者与有效 CSRF 令牌 | 正常保存并跳转 |
| 外站 Origin 携带有效令牌 | 403 |
| 退出登录 | GET 返回 405；无 CSRF 的 POST 返回 403；有效 POST 才退出 |
| 退出后复用旧会话 | 跳转登录，文章保持不变 |
| 登录跳转到站外地址 | 回到本站首页 |
| 登录后访问他人的编辑页 | 仍为 403，登录不会改变文章归属 |
| 重复用户名、两次密码不同 | 表单报错，不创建新账户 |
| 登录会话固定 | 登录后会话编号发生变化 |
| 页面已删除后提交旧表单 | 404，未进入表单处理 |
| 故意构造存储异常 | 500；DEBUG=False 时显示通用页面；无新增记录；日志保留脱敏堆栈 |

CSRF 用例显式使用 `Client(enforce_csrf_checks=True)`，合法令牌用例也同时执行，避免只验证拒绝而未验证正常路径。

## 首轮失败与修复

| 真实失败项 | 首轮观察 | 修改 | 修复后证据 |
|---|---|---|---|
| CSRF 拒绝日志 | 有事件和状态，缺少请求方式与路由 | 统一记录 method、route | 对应专项检查通过 |
| 登录失败日志 | 捕获不到失败事件 | 连接 Django user_login_failed 信号，不记录认证凭据 | 错误口令被拒绝，审计事件存在 |
| 表单错误日志 | 不知道哪个字段有问题 | 只写 invalid_fields 字段名列表 | 空标题记录为 title，不含正文 |
| 登录及退出日志 | 缺少对应事件 | 连接 Django 登录、退出信号 | 两种事件均存在 |
| 编辑拒绝日志 | 缺少 GET/POST 区分和路由 | 复用统一日志上下文 | 包含用户、文章编号和请求方式 |
| 异常堆栈脱敏 | 构造异常中的正文和口令哨兵出现在堆栈 | 对已知表单字段、Cookie、Authorization 值及常见转义形式脱敏 | 保留 RuntimeError 与调用位置，哨兵被替换 |

首轮权限拦截本身通过，失败主要涉及日志可追踪性及异常信息处理。异常堆栈用例通过 mock 故意令保存函数抛出包含临时哨兵文本的 RuntimeError；这是构造的故障对照，未使用真实密码，也不是已经发生的生产数据泄露。

## 错误机理与改进

原格式化器直接保存异常堆栈。异常消息一旦引用输入值，即使平时的动作日志只写编号，也可能把内容带入错误日志。修复后格式化器取得本次请求的已知敏感值，在序列化消息和堆栈前替换；不序列化 request 对象，也不输出 POST 字典。

另一个问题是记录粒度不足：只有 post.form_invalid 时，无法区分空标题和正文过长。补入字段名后可以定位失败位置，而无需保存文章内容。method 和 route 则用于区分直接打开编辑页与提交修改。

CSRF 失败通常不表示文章权限判断有误。用户切换账户后，Django 会轮换令牌，旧页面中的令牌可能被拒绝。页面提示返回刷新；正常提交应获取当前页面的新令牌。不要关闭 CSRF 中间件来绕过这种错误。

后续增加新表单字段时，应同步检查敏感字段集合。短输入的替换可能遮蔽堆栈中的局部字符；可以继续补充稳定的错误代码辅助定位。本次验证覆盖既定场景，部署前还需设置正式密钥、域名、HTTPS 和运行配置。

## 原始证据

- `evidence/stage4_security/before/checks.jsonl`：22 项首轮记录，保留 6 项断言失败堆栈。
- `evidence/stage4_security/before/stderr.txt`：Django 原始测试输出。
- `evidence/stage4_security/after/checks.jsonl`：37 项完整复测记录。
- `evidence/stage4_security/after/summary.json`：命令、起止时间、退出码和运行源文件校验值。
- `evidence/stage4_security/probes/requests.jsonl`：6 个请求的实测状态码及修改前后数据摘要。
- `evidence/stage4_security/probes/events.jsonl`：对应结构化事件和脱敏异常堆栈。
- `evidence/stage4_security/probes/summary.json`：临时数据库与哨兵检查汇总。

以上由自动化测试或探针执行；不作为学生手动运行的记录。探针使用 Django 请求测试客户端，浏览器实际 HTTP 操作见上一阶段记录。

## 复现

普通复测：`python manage.py test blogs accounts --verbosity 2`。

逐项保存结果（PowerShell，选择一个尚不存在的目录名）：

```powershell
New-Item -ItemType Directory -Path evidence/my_security_run
$env:BLOG_TEST_EVIDENCE = (Join-Path (Get-Location) 'evidence/my_security_run/checks.jsonl')
python manage.py test blogs accounts --verbosity 2 --testrunner Blog.testing.EvidenceRunner
Remove-Item Env:BLOG_TEST_EVIDENCE
python tools/security_probe.py --out evidence/my_request_probes
```

探针创建并销毁临时测试数据库；不会修改演示文章。输出目录已存在时停止，避免覆盖证据。

依据：Django 官方测试客户端文档 https://docs.djangoproject.com/en/5.2/topics/testing/tools/ ，认证文档 https://docs.djangoproject.com/en/5.2/topics/auth/default/ 。
