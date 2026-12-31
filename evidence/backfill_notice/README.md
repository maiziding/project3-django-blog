# 旧文补录实验

固定关键词“河岸”及 (date_added, pk) 升序。每组重建 24 篇文章，先读取 R01–R12，再操作临时库，沿实际“下一页”链接读到最后。漏读只计实验开始时存在、结束时仍存活并始终未被返回的原记录。普通分页不改代码逻辑，纯游标通过测试设置关闭提示，与默认游标加提示对照。

- [27 组逐页序列](observations.json) 包含重复、漏读、新文是否走主列表、是否可从提示打开并返回，以及各主列表请求的 SQL 数。
- [移动视口记录](mobile-observations.json) 使用本机 Edge、390 × 844、模拟触控、关闭 JavaScript。截图依次为 [入口](notice-mobile.png)、[展开](expanded-mobile.png)、[详情](detail-mobile.png) 和[返回](returned-mobile.png)。
- [终端原始输出](terminal.txt) 记录后端测试和对照复验的真实运行结果。

在已装好 README 所列锁定依赖和 Edge 的环境中执行后台测试与对照命令。需要重跑手机任务时，额外安装 Playwright，再运行以下命令，输出目录应不存在。

```powershell
.\.venv\Scripts\python.exe -m pip install playwright==1.66.0
.\.venv\Scripts\python.exe -X utf8 tools/verify_reading_continuity.py . backfill-mobile --out .\backfill-mobile-run
```

以下为报告提交 `cef318e` 的原始边界记录。该提交的提示时间范围固定在首批文章末尾，移动的主游标照常向前读。这样，第二页已读到的新文不会在第三页被误报为补录。此机制没有为每位读者保存长期阅读状态，也不捕捉之后插入到第二页或更后已跨过区间的文章。

## 第二批之后的覆盖边界

独立回归使用 36 篇原文，每页 12 篇。读完第 2 页，在 R18 和 R19 之间补入符合搜索的 X。第 3 页仍从 R25 开始，列表没有 X，提示为 0。重新搜索后翻到第 2 页，可以读到 X。案例计入后端测试，不计入上面的 27 组对照。

```powershell
.\.venv\Scripts\python.exe manage.py test blogs.tests_archive_backfill.BackfillNoticeTests.test_second_page_backfill_requires_restarting_the_search --verbosity 2
```

[旧版单项运行输出](second-page-boundary.txt)

## 36 篇补录直达复验

在当前实现中，读完第 2 页后于 R18 和 R19 之间补入 X，第 3 页仍从 R25 开始。点击「查看补录」即可进入 X 的详情，返回时定位到 X，收起提示后主列表顺序一致。320 × 844 的 Edge 触控视口在关闭 JavaScript 时完成了这条路径，页面无横向溢出。

- [结构化验收结果](direct-mobile-observations.json)
- [展开补录截图](direct-mobile-expanded.png)
- [详情返回截图](direct-mobile-returned.png)
