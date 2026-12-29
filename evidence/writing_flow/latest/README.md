# 写作流程对照验证

- 改进前为 `25e7bd4`，改进后的网站实现为 `b5164fc`。此目录所在的提交补齐 README、复验脚本和验证记录。
- [旧版浏览器结果](before.json) 和 [新版浏览器结果](after.json) 记录两份独立的临时 SQLite 空库。使用同一环境、输入、请求顺序和桌面视口，运行时间见各文件的 UTC 字段。
- [后端测试输出](test-output.txt) 记录新版 73 个用例的实测结果。浏览器记录与后端用例分别计数。

## 重跑方法

在仓库根目录执行以下命令，另外安装 Playwright 1.66.0，并使用本机 Edge。脚本为每次运行创建临时数据库、账号和日志，输出目录须为新路径。必要时使用 `--edge-path` 指定浏览器。

```powershell
.\.venv\Scripts\python.exe -m pip install playwright==1.66.0
git worktree add --detach ../blog-before 25e7bd4
.\.venv\Scripts\python.exe tools/verify_writing_flow.py ../blog-before before --out ../blog-proof-before
.\.venv\Scripts\python.exe tools/verify_writing_flow.py . after --out ../blog-proof-after
```

## 截图索引

| 证据 | 改进前 | 改进后 |
| --- | --- | --- |
| 同一篇文章触发 409 后的提示区 | [旧版，展开服务器正文](before-conflict.png) | [新版，同屏对照](after-conflict.png) |
| 同一表单重发后的搜索结果 | [旧版，两篇](before-repeated-posts.png) | [新版，一篇](after-repeated-posts.png) |
| 首页 | [旧版](before-home.png) | [新版](after-home.png) |

新版的[后台发文](after-admin.png)、[空标题提示](after-invalid.png)、[冲突处理后保存的正文](after-saved.png)和[手机宽度下的冲突页](after-conflict-mobile.png)同样来自实测页面。所有截图均使用临时账号和示例文章。
