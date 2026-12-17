# 更新日志

记录本项目所有重要变更。格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本（SemVer）。

当前版本：**v1.3.0**

## [1.3.0] - 2026-12-17

### 修复
- **云电脑/容器导出的矢量 PDF 中文全部变成空心方块**：`_pdf_setup` 的 CID 兜底写成 `pdfmetrics.UnicodeCIDFont("STSong-Light")`，但该类实际位于 `reportlab.pdfbase.cidfonts`，`AttributeError` 被静默吞掉，兜底从未生效；云电脑上硬编码的 5 个字体路径又都不存在，最终 `fontname` 保持 `Helvetica`，所有中文被 reportlab 映射为 ZapfDingbats 方块且无任何警告。
- 字体发现重写为「显式覆盖（`--font` / `BOOK_TO_MINDMAP_FONT`）→ 常见路径 → 递归扫描系统/用户字体目录（按 CJK 字体名匹配）→ Linux `fc-match sans:lang=zh-cn`」，覆盖非标准字体布局。
- PDF 选字前校验字体可被 reportlab 解析（TrueType 轮廓，跳过 CFF/OTF）且包含中文字形；PDF 布局测宽改为使用同一份将嵌入的字体文件，避免测量字体与嵌入字体不一致导致文字溢出色块。
- 找不到可用中文字体时：先尝试 `STSong-Light` 并打印警告；仍不可用则抛出明确错误拒绝生成，不再静默产出全是方块的 PDF。

### 新增
- `render_mindmap.py --font <path>` 参数与环境变量 `BOOK_TO_MINDMAP_FONT`，可指定渲染用 CJK `.ttf`/`.ttc`。
- 字体解析顺序确认为「显式指定（`--font` / `BOOK_TO_MINDMAP_FONT`）→ 常见路径 → 递归扫描 → `fc-match` → 默认字体」：`--font` 路径不存在时不再直接报错退出，而是打印警告继续自动发现；PNG 测宽字体在指定路径失效时也会继续尝试自动发现，最后才落到 Pillow 默认字体。
- 兜底中文字体改为**运行时按需下载**（不随技能包分发，保持 zip 很小）：系统找不到可用中文字体时，`render_mindmap.py` 自动把 Noto Sans SC Regular（SIL OFL 1.1，TrueType，约 10 MB）下载到用户缓存目录（Windows `%LOCALAPPDATA%\book-to-mindmap\fonts`、macOS `~/Library/Caches/book-to-mindmap/fonts`、Linux `~/.cache/book-to-mindmap/fonts`），校验后原子写入并复用；下载源通过 Google Fonts CSS 动态解析当前 TTF 地址并带静态 URL 兜底。支持 `--fetch-font` 预下载、`BOOK_TO_MINDMAP_NO_DOWNLOAD=1` 禁用下载；下载失败则继续降级到 STSong-Light / 默认字体。字体按 SIL OFL 1.1 许可（Noto Sans SC，© 2014-2021 Adobe，Reserved Font Name 'Source'），不随包分发。
- macOS 字体候选补全：STHeiti Light、Supplemental 下的 `Arial Unicode.ttf`、`/Library/Fonts/Arial Unicode.ttf`、以及 macOS 15+ 的 `AssetsV2/com_apple_MobileAsset_Font*` 资产目录扫描（PingFang 在新系统中移到了这里）。PingFang/STHeiti 为 CFF 集合，PDF 会自动跳过并改用可嵌入的 Songti/Arial Unicode。

### 变更
- SKILL.md 与中英 README 版本号 1.2.0 → 1.3.0。

## [1.2.0] - 2026-12-17

### 新增
- **真矢量 SVG 输出**（`--format svg`）：贝塞尔路径 + 文字元素，`viewBox` 自适应，无限缩放不模糊，文字可选中，无额外依赖。
- **矢量 PDF 输出**（`--format pdf`，现为默认）：基于 reportlab，连线为 PDF 路径指令、文字为 PDF 文字对象并内嵌 CJK 字体子集（simhei）。文字可选中、可搜索，任意缩放保持锐利——取代此前把位图塞进 PDF 的做法，彻底解决"缩放后字体发虚"。
- `--format` 扩展为 `md png svg pdf all`（`all` 含全部四种）；`--merge` 输出矢量合订本 PDF。
- `reportlab>=4.0.0` 依赖，纳入运行时自愈安装（多镜像回退）。
- `render_mindmap.py --check` 预检入口（检查 pillow + reportlab），与 `split_book.py --check` 对称。

### 变更
- PNG 位图后端保留（供快速预览 / 仅接受位图的平台）；SVG 与 PDF 改为真矢量，三者共用同一份 layout 数据与贝塞尔几何。
- `--dpi` 保留兼容但矢量 PDF 忽略；`--scale` 仅影响 PNG。
- SKILL.md 与中英 README 同步四种格式说明、预检入口清单，以及"阶段 → 依赖"映射（解析阶段：markitdown + pypdfium2；渲染阶段：pillow + reportlab）。
- README 项目结构与实际 git 跟踪文件核对一致（补全 `package_skill.py`、`.gitignore`）。
- SKILL.md 版本号 1.1.0 → 1.2.0。

## [1.1.0] - 2026-12-17

### 修复
- 修复渲染器 root 连接线的坐标缩放缺陷：中心节点坐标被重复乘以 scale，导致分支连线起点跑出画布、形成横贯全图的巨大弧线并在页边被裁切。
- 统一子节点间距规则：空间预留（`sub_h`）与实际绘制（`place`）改用同一套间距计算，消除画布高度与实际树高不一致。
- root 文本框宽度改为按标题实测宽度自适应，修复长书名溢出边框、与 "+" 徽章及首个分支重叠的问题（ padding 定为标题宽 + 88px）。

### 新增
- `parse_md` 支持 `##` / `###` 等标题作为分支节点，并去除 `**加粗**` 标记（此前 `##` 章节行会被静默丢弃）。
- 超大 PDF 自动降级：超过 markitdown 字节上限（默认 120 MiB）或解析失败时，改用 pypdfium2 逐页提取文本（`[P1]`、`[P2]` 前缀），避免超限硬失败。
- `.gitignore` 忽略生成产物目录（`out/`、`mindmap_out/`、`dist/`）。

### 变更
- SKILL.md 补充标题层级支持与四层视觉层级的说明。
- 正式标注版本号 1.1.0。

## [1.0.0] - 2026-12-16

首个正式发布版本。

### 新增
- 电子书解析与分块：通过 markitdown 将 PDF / EPUB / DOCX / TXT 转为文本，按 15000 字切分为统一分块。
- 两遍提取法：先锁定全局骨架，再逐块填充节点，避免"前详后略"与机械照搬目录。
- Markdown 思维导图输出：仅用 `#` 标题与 `-` 列表，可导入 XMind / Markmap / MindNode / Obsidian。
- 渲染器：用 Pillow 将 Markdown 渲染为 PNG / PDF，固化 XMind 经典样式（四层视觉层级、低饱和配色、连线随层级渐细渐淡、左右按子树重量平衡）。
- 格式多选（`md png pdf` / `all`）与范围选择（整本一张 / 每章一张）；`--merge` 合并多页 PDF。
- 依赖运行时自愈：缺失依赖自动用当前 Python 解释器安装，多镜像回退，不会因缺依赖报错。
- 双语文档（README.md 中文主 / README-EN.md 英文）与三步工作流说明。
- WorkBuddy 市场 frontmatter 字段与打包脚本 `package_skill.py`（生成 `dist/<name>.zip`）。

[1.3.0]: https://github.com/zhenghanwen/book-to-mindmap/releases/tag/v1.3.0
[1.2.0]: https://github.com/zhenghanwen/book-to-mindmap/releases/tag/v1.2.0
[1.1.0]: https://github.com/zhenghanwen/book-to-mindmap/releases/tag/v1.1.0
[1.0.0]: https://github.com/zhenghanwen/book-to-mindmap/releases/tag/v1.0.0
