# 首页归档对照

基线网站为 `9d8b6da`。新版将日期和正文分列，窄屏采用一列，每页最多显示 12 篇博文。三组实验分别运行于临时 SQLite 数据库，使用同一组短文、作者和按组固定的发布时间。

| 组别 | 首页排版 | 文章上限 |
|---|---|---:|
| 基线 | 旧版列表 | 一次显示全部 |
| 只改排版 | 新版日期栏、当前可见范围及适配 | 实验上限 10,000 |
| 完整改造 | 同一新版排版 | 12 |

测试规模为 0、12、13、48、192 篇。记录中的 HTML 字节数为 Django 响应体原始字节数，SQL 查询数包含计数与读取。`row_limit` 表示查询记录中出现 `LIMIT 12`。48 篇浏览器案例在关闭 JavaScript 时验证了筛选翻页和首页源码地址，没有计入后端 76 个用例。

```powershell
git worktree add --detach ../blog-archive-before 9d8b6da
.\.venv\Scripts\python.exe tools/measure_archive.py ../blog-archive-before before --out ../archive-before --browser
.\.venv\Scripts\python.exe tools/measure_archive.py . after --out ../archive-after --browser
.\.venv\Scripts\python.exe tools/measure_archive.py . after --layout-only --out ../archive-layout-only
.\.venv\Scripts\python.exe manage.py test blogs accounts
```

采用 Python 3.14.6、Django 5.2.20、Playwright 1.66.0 和本机 Edge。输出路径须为新目录。截图来自脚本生成的历史日期示例，不含用户私人文章。HTML 体积是输出规模指标，页面耗时和真实阅读效率需要单独测量。
