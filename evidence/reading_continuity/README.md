# 手机旧文查找与动态归档实验

基线为 `3f5e999`。移动任务在 Edge 159 的 390 × 844 视口和触控模拟下运行，关闭 JavaScript。用同一份示例数据搜索“河岸”，打开第二页的《石桥边的旧路牌》，再点击详情页的返回链接。旧版回到归档首页，新版保留筛选及游标，并通过文章锚点回到原位置。月份定位单独测试，12 月有两页，每页 12 篇。该实验记录流程功能和取证截图，没有招募真实用户，也没有估算用户耗时。

动态实验每次从 24 篇文章开始。读取前 12 篇后，在测试库插入或删除一条，再按页面链接继续读到末页。重复指出现多次的文章编号，漏读指开场已存在、变化后仍存活但从未读到的编号。新插入项是否可见单独记录。前置插入使用更早的发布时间，模拟补录。普通新发在时间升序的队尾。

| 变化 | 普通分页 | 游标分页 |
| --- | --- | --- |
| 前置补录 | 重复 R12 | 原文章无重复、无漏读 |
| 删除已读 R02 或页界 R12 | 两组都漏 R13 | 原文章无重复、无漏读 |
| 无变化、队尾发布、删除未读 R16 | 其余原文章均读到，无重复 | 同左 |

[移动基线](mobile-before.json)、[移动新版](mobile-after.json)、[动态实测原始序列](mutations.json)和[后端测试](test-output.txt)分别保存。移动图使用临时示例文章。

## 重跑

在仓库根目录使用相同的锁定依赖和已安装的 Playwright，测试创建临时 SQLite 数据库。输出目录须为新目录。

```powershell
git worktree add --detach ../blog-reading-before 3f5e999
.\.venv\Scripts\python.exe tools/verify_reading_continuity.py ../blog-reading-before mobile-before --out ../reading-before
.\.venv\Scripts\python.exe tools/verify_reading_continuity.py . mobile-after --out ../reading-after
.\.venv\Scripts\python.exe tools/verify_reading_continuity.py . mutations --out ../reading-mutations
.\.venv\Scripts\python.exe manage.py test blogs accounts
```

游标面向从当前排序位置继续的实时列表。向已读区补录的文章可以从归档开头再浏览。普通分页提供页码。实验期间固定存量文章的排序键，筛选字段或排序键被编辑的情形留作后续验证。
