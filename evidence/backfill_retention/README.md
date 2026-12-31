# 跨页补录与最新版验收

48 篇原文按发布时间升序排列，每页 12 篇。读完第 2 页后在 R18 与 R19 之间补录 X，第 3 页仅看到提示，随后进入第 4 页。

| 提示实现 | 第 3 页未读 | 第 4 页未读 | 原文重复／遗漏 |
| --- | ---: | ---: | --- |
| 即时计算 | 1 | 0 | 0／0 |
| 跨页保留 | 1 | 1 | 0／0 |

新版打开 X 后的未读数为 0。可以在返回页定位 X，第 4 页的主列表仍以 R37 开始。[完整对照](comparison.json)

[触控模拟记录](mobile.json)使用 Edge、320 × 844 视口，并禁用 JavaScript。[第 3 页](page-3-unopened.png) · [第 4 页展开](page-4-expanded.png) · [详情返回](returned-mobile.png)。

[双浏览器记录](browser-accounts.json)验证同账号两篇草稿、发布后的续写、跨浏览器收藏及账号隔离。[后端测试输出](django-tests.txt) · [各阶段退出码](summary.json)。复跑命令见[项目 README](../../README.md#最新版验收)。
