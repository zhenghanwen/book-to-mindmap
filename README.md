# book-to-mindmap

**中文** | [English](README-EN.md) | [更新日志](CHANGELOG.md)（当前 v1.3.0）

**book-to-mindmap 是一个把整本电子书（PDF / EPUB / DOCX / TXT）变成思维导图的 Agent Skill。** 它自己就能生成 **Markdown、PNG 图片、矢量 SVG、矢量 PDF** 四种格式，不再依赖 XMind 等第三方软件。

- 四种格式任意多选：`md` / `png` / `svg` / `pdf`（或 `all`），直接出图、出文档
- **SVG 与 PDF 为真矢量**：贝塞尔曲线 + 真实文字对象，文字可选中、任意缩放不模糊；只有 PNG 是位图
- 两种范围可选：整本书一张图，或每一章一张图
- 固定 XMind 经典样式：四个视觉层级、低饱和配色、线条随层级渐细、左右按视觉重量平衡
- 生成的 Markdown 纯净（仅 `#` 标题与 `-` 列表），可导入 XMind / Markmap / MindNode / Obsidian
- 依赖开箱即用：缺什么自动装，不会因缺依赖报错
- 先锁定用途再提炼：全局地图 / 实操 SOP / 二次创作 / 精准知识库，四种模式，避免机械照搬目录

## Quick Start

### 1. 安装 Skill

把下面这句话发给你的 AI 助手（WorkBuddy / Claude Code / Cursor / Codex），它会帮你装好：

> 帮我安装这个 skill：https://github.com/zhenghanwen/book-to-mindmap

装好后就能直接用，无需其他操作。

<details>
<summary>手动安装（可选）</summary>

把仓库克隆到对应 skills 目录即可：

```bash
git clone https://github.com/zhenghanwen/book-to-mindmap.git ~/.workbuddy/skills/book-to-mindmap
```

Claude Code / Cursor / Codex 用 `~/.claude/skills/book-to-mindmap`。Windows 下 WorkBuddy 路径为 `C:\Users\<用户名>\.workbuddy\skills\book-to-mindmap`。

</details>

### 2. 让 Agent 生成思维导图

把书（上传文件或给路径）交给 Agent，并调用 `book-to-mindmap`。它会先问你两个问题：

- **范围**：整本书一张图，还是每章各一张？
- **格式**：`md` / `png` / `pdf` 要哪些（可多选）

然后生成 Markdown，并按需渲染成 PNG / SVG / 矢量 PDF。例如：

```text
用 book-to-mindmap 把这本书做成每章一张思维导图，同时输出 SVG 和矢量 PDF。
```

### 3. 直接用脚本（可选）

```bash
# 把 chapters/ 下所有 Markdown 渲染为 SVG + 矢量 PDF，并合并成一本矢量 PDF
python scripts/render_mindmap.py chapters/ --format all --out-dir out --merge
```

常用参数：

```text
--format   md | png | svg | pdf 多选（空格或逗号分隔），all = 全部
           png=位图；svg / pdf=真矢量（文字可选中、放大不糊）
--out-dir  输出目录
--merge    把所有页面合并成一个多页 PDF
--scale    PNG 清晰度（默认 2）
--dpi      兼容旧参数；矢量 PDF 忽略此值
```

依赖（`markitdown`、`pillow`、`pypdfium2`、`reportlab`）在首次运行时自动安装，无需手动 setup。如需显式预装（离线 / CI）：`python scripts/setup_deps.py`。

## 使用示例

在支持 Skill 的 AI 助手中上传书或指定文件路径，按目的选用以下模式：

- **字体兜底**：系统找不到可用中文字体时，渲染器会自动把 Noto Sans SC（SIL OFL 1.1，约 10 MB）下载到用户缓存目录（下次直接复用）再渲染；字体不随技能包分发，保持 zip 体积很小。也可用 `--font` / `BOOK_TO_MINDMAP_FONT` 指定字体，或 `--fetch-font` 预先下载。
- **建立全局地图**：`用 book-to-mindmap 把这本书转成建立全局地图的思维导图，输出矢量 PDF`
- **提炼实操 SOP**：`用 book-to-mindmap 提取这本书的实操 SOP，输出纯净 Markdown`
- **二次创作 / 讲稿**：`用 book-to-mindmap 做一份适合写书评的思维导图，保留核心案例和金句`

## 项目结构

```text
book-to-mindmap/
├── CHANGELOG.md            # 版本更新日志（v1.0.0 起）
├── README.md                # 中文说明文档（主）
├── README-EN.md             # 英文说明文档
├── SKILL.md                 # Agent Skill 核心规范与两步法提炼指令
├── requirements.txt         # 第三方依赖（markitdown + pillow + pypdfium2 + reportlab）
├── LICENSE                  # MIT 许可证
├── .gitignore               # 忽略生成产物（out/、dist/、__pycache__ 等）
└── scripts/
    ├── ensure_deps.py       # 运行时依赖自愈：缺失即自动安装并校验
    ├── split_book.py        # 电子书解析与自动分块
    ├── render_mindmap.py    # 把 .md 渲染为 PNG / 矢量 SVG / 矢量 PDF（XMind 经典样式）
    ├── setup_deps.py        # 可选的显式预装 / 自检脚本
    └── package_skill.py     # 打包为 WorkBuddy 市场上传用 zip（dist/）
```

## License

MIT
