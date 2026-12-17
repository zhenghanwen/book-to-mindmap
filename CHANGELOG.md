# 更新日志

记录本项目所有重要变更。格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本（SemVer）。

当前版本：**v1.2.0**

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

[1.2.0]: https://github.com/zhenghanwen/book-to-mindmap/releases/tag/v1.2.0
[1.1.0]: https://github.com/zhenghanwen/book-to-mindmap/releases/tag/v1.1.0
[1.0.0]: https://github.com/zhenghanwen/book-to-mindmap/releases/tag/v1.0.0
