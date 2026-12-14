# 随手记 · 水彩版检查与素材说明

## 功能检查

项目仍为 `Blog`，应用仍为 `blogs`，`BlogPost` 保留 `title`、`text`、`date_added` 和 `owner`。主页按时间升序，详情公开，只有登录作者可以发布或编辑自己的文章。没有修改模型、迁移、原有账号和文章正文。

改版前 37/37 项测试通过；改版后重新运行 37/37 项测试。记录分别见 `evidence/stage4_security/design_baseline` 和 `watercolor_final`。

## 网页设计检查

34 个不同的浏览器检查项通过。记录见 `evidence/watercolor_design/browser_summary.json`，原始截图、逐项记录与校验哈希保存在同一目录。

覆盖：后台发布两篇短文，普通账户注册、标题必填与长度校验、输入保留、错误摘要跳转、真实发布与修改、纯文本预览、长文自动增高、字数统计、滚动时可保存、离页未保存提醒、其他作者 403、缺失文章 404、匿名写作转登录。

布局检查包含 1440×900、900×900、390×844、320×780、200% 放大、127 字符用户名与156字符标题。插画加载前后保留470像素位置，图片失败时文章和阅读入口仍可用。主要文字/背景和输入边界按实际颜色计算对比度，减少动态效果偏好下取消过渡。

原有4篇文章的编号、标题、正文、作者和创建时间在最终检查前后组成相同 SHA-256：`0b29f08cc2a22e90d2ddb345c142d8a7367d22a79af675fa25eae9e9e88c2725`。发布/编辑测试使用独立数据库，不向真实博客增加测试文章。

| Before | After | Why |
| --- | --- | --- |
| 蓝灰底色和普通表单，视觉层次主要依赖字号 | 青绿水彩封面、暖纸材质、宋体标题与阅读区 | 用日记本和自然景色表达个人记录；文章正文仍保持稳定底色 |
| 图片边缘有清楚的矩形接缝 | 四边柔和融入纸张，插画独立本地保存 | 保留手绘纸本感，避免把一张截图贴在页面上 |
| 辅助文字对比度4.44:1 | 调深灰绿色，达到普通文字4.5:1要求 | 小字号提示也需要容易辨认 |
| 错误摘要定位输入框后，发布地址残留 `#id_title` | 表单提交显式指向当前路由，正确返回文章地址 | 浏览器会继承重定向片段，必须实测错误恢复流程 |
| 127字符用户名令手机编辑区横向撑到786px | 作者信息允许连续字符换行，390px页面不溢出 | 用实际极端输入核验，避免只看正常内容截图 |

最初测试超时与锚点复现实拍、长用户名溢出诊断都保留；修复后重新检查。归档锚点的实际位置为52px，来自28px页面滚动留白与24px章节留白，测试阈值调整为80px，不改动可用的页面。浏览器表单发送 CRLF 换行，数据库验收按 CRLF/LF 等价比较；没有改写存储内容以迎合测试。

验证工具为桌面 Microsoft Edge 的无界面模式，手机尺寸为浏览器模拟，未进行实体 iOS/Android 设备测试；未宣称完整的无障碍认证。`sources.json` 记录最终源文件指纹与截图原始文件哈希，诊断截图属于修复前历史，不当作最终页面。

## 使用的设计 Skill

- 新安装并使用：[frontend-design-direction](https://github.com/affaan-m/ECC/tree/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/frontend-design-direction)。核对固定提交，读取说明并审阅本地 `scripts/check-evidence.js`，该检查器只读取本地证据；不连接可选外部付费研究服务。
- 已安装并使用：frontend-design（视觉方向、字体层级、实拍自检）、UI/UX Pro Max（本地检索和交互规范）、emil-design-eng（按钮与焦点、减少动态效果、细节检查）。没有重复安装。
- UI/UX Pro Max 的检索类别匹配 Diary & Journal App，但通用 Soft UI/英文手写字体/营销式滚动章节不适合这里；不直接套用，艺术方向以用户水彩参考为准。
- 没有把 shadcn/React 作为 Django 的新依赖；其余榜单名称未作为本次必要工具安装。榜单星数不作为安全性或质量证明，不宣称已经使用全部10种。

## 插画来源与保存

使用内置 image_gen 工具新生成，未调用付费部署服务或额外API；参考图只用于理解艺术方向。源图 `exec-521b2782-fad2-4b44-a331-6490310ef049.png` 保留在本机生成目录，并附于交付目录；网页素材是 `static/images/diary-watercolor.webp`（1536×1024，461832字节）。只转为 WebP，未以脚本重画插画。纸纹与植物线稿为项目内原生 SVG 装饰。

完整提示词：

> Create an original wide landscape watercolor illustration for a Chinese personal diary website. NOT a screenshot, NOT a website mockup. Fine art hand painted on visible warm ivory cotton paper, transparent watercolor washes with soft dry brush edges and subtle pigment granulation. A quiet lakeside garden with layered pale blue-green mountains and jade green trees; foreground lower right an open blank notebook, a small ceramic tea cup, a sprig of leaves and a single pale pink camellia, arranged like an elegant travel journal still life. Distant small pavilion beside water, morning mist and delicate reflections, calm airy poetic Chinese landscape sensibility mixed with a handmade illustrated journal. Colors celadon, mist blue, forest jade, warm parchment, tiny dusty rose accents. Landscape 3:2 composition; strongest detail in center and right, feathered painted edges blending into warm ivory paper on all sides, especially left. Beautiful tactile rich painterly detail rather than flat vector graphics. No text, letters, words, logos, UI, buttons, borders or watermarks. This is the hero art to accompany real HTML typography.

## 本机查看

运行中的地址：[http://127.0.0.1:8000/](http://127.0.0.1:8000/)。浏览器刷新后查看新版；已有登录仍沿用原本地密钥。代码包不包含本地数据库、账号密码或运行密钥，新环境按 README 初始化。
