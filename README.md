# book-to-mindmap

**中文** | [English](README-EN.md)

一个将整本电子书（PDF / EPUB / DOCX / TXT）提炼为**思维导图** 的 Agent Skill 工具包，可按需要输出 **Markdown（`.md`）、图片（`.png`）、PDF（`.pdf`）** 三种格式（或全部）。

它结合了微软开源的 [`markitdown`](https://github.com/microsoft/markitdown) 确定性拆书分块能力，以及**以终为始（Purpose-Driven）**的两步法 AI 提示词框架，解决传统 AI 读长书时“照搬目录、前深后浅、节点文字过长”的痛点。Markdown 输出可直接导入 **XMind、Markmap、MindNode、Obsidian**；图片/PDF 输出采用经过校准的 **XMind 经典样式**（低饱和配色、四层节点、线条渐细、左右视觉重量平衡），可直接翻阅或打印。

> 使用时，Skill 会先问你两个问题：① **范围**——整本书做成一张思维导图，还是每一章各做一张？② **格式**——md / png / pdf 可多选（或全部）。范围决定输出 1 张还是 N 张导图。

## 为什么做这个 Skill？

大多数“AI 生成思维导图”效果不佳，原因在于只写了“把这本书总结成导图”，却没有先定义**这张导图用来解决什么问题**。`book-to-mindmap` 强制在提炼前锁定导图作用，并按以下四种模式重构全书内容：

| 导图作用 | 适用书籍 | 信息取舍与结构特征 |
| :--- | :--- | :--- |
| **建立全局地图** | 社科、商业、通识类 | 剥离故事与修辞，按“核心问题 -> 主干论点 -> 因果逻辑”组织（3~4 层） |
| **提炼实操 SOP** | 工具书、方法论、教程 | 按“场景 -> 动词开头指令 -> 判断标准/避坑点”重组（4~5 层） |
| **二次创作 / 讲稿底稿** | 书评、教程、分享拆解 | 允许非对称深度，重点展开反常识洞见、经典案例与金句 |
| **精准知识库** | 教材、专业技术书籍 | 保留专有名词定义、模型要素与概念对比 |

## 项目结构

```text
book-to-mindmap/
├── README.md                # 中文说明文档（主）
├── README-EN.md             # 英文说明文档
├── SKILL.md                 # Agent Skill 核心规范与两步法提炼指令
├── requirements.txt         # 第三方依赖声明（markitdown + pillow + pypdfium2）
├── LICENSE                  # MIT 许可证
├── .gitignore               # 忽略日志、中间产物与生成物
└── scripts/
    ├── ensure_deps.py       # 运行时依赖自愈：缺失即自动安装并校验（核心）
    ├── split_book.py        # 基于 markitdown 的电子书解析与自动分块脚本
    ├── render_mindmap.py    # 把 .md 渲染为 PNG / PDF（XMind 经典样式）
    └── setup_deps.py        # 可选的显式预装/自检脚本（多源回退）
```

## 输出格式与渲染

生成 Markdown 后，可用 `scripts/render_mindmap.py` 渲染成图片或 PDF（样式固定为 XMind 经典风格，无需浏览器）：

```bash
# 单章 -> PNG
python scripts/render_mindmap.py chapters/第01章.md --format png --out-dir out_png

# 整本书目录 -> PNG + PDF + 合并成一本 PDF
python scripts/render_mindmap.py chapters/ --format all --out-dir out --merge
```

`--format` **支持多选**：可同时传 `md png pdf` 中的任意组合（空格或逗号分隔均可，如 `--format md png` 或 `--format md,png`），`all` 是三者全选的简写；`--scale` 控制 PNG 清晰度（默认 2）；`--dpi` 控制 PDF 分辨率（默认 150）；`--merge` 将所有页面等比居中合并为一个多页 PDF。

**范围选择（Skill 会先询问）：**
- **整本一张图**：全书写进一个 `<书名>_思维导图.md`，根结点是书名、各章作为分支，渲染出 1 张 PNG / 1 个 PDF。适合快速建立全局框架。
- **每章一张图**：每章各自一个 `# 第N章 章名` 的 `.md`（放在 `chapters/` 目录），渲染出 N 张 PNG / N 个 PDF，加 `--merge` 可再合成一本。适合教材与深度复习。

渲染样式四层规则：①中心主题白底蓝框＋蓝色圆标；②主干低饱和彩色实心＋白字；③子项浅色底＋深色字；④末梢无背景、仅连线＋文字。配色只编码"属于哪条分支"，线条随层级渐细渐淡，主干按子树重量左右平衡分布。

## 前置条件

根据你选择的路线，需要准备的东西不同。核心依赖链是：

```text
Python（含 pip） → markitdown → split_book.py 切块 → .md 思维导图 → XMind 导入
```

| 前置条件 | 说明 | 什么时候必需 |
| :--- | :--- | :--- |
| **Python 3（建议 3.10+，含 pip）** | 脚本运行依赖它；`markitdown`/`pillow`/`pypdfium2` 会在运行时按需自动安装 | **本地路线必需**；用 WorkBuddy 直接拆书可跳过 |
| **markitdown / pillow / pypdfium2** | 三个 Python 包由 `scripts/ensure_deps.py` 在**运行时自动安装**，无需手动操作 | 脚本路线会自动装；用 WorkBuddy 直接拆书可跳过 |
| **XMind 桌面客户端** | 用于把 `.md` 导入成思维导图（也可用 Markmap / MindNode / Obsidian 替代） | 两种路线都需要 |
| **AI 助手** | WorkBuddy / Claude Code / Cursor / Codex 之一，用于加载本 Skill 并拆书 | 必需 |

> 两条路线怎么选：
> * **路线 A（推荐，WorkBuddy）**：助手能直接读取电子书，无需 Python / pip，装好 Skill 就能拆书，只需准备 XMind。
> * **路线 B（本地手动切块）**：装好 Python → 直接运行 `scripts/split_book.py` 或 `scripts/render_mindmap.py`，缺的依赖会**自动安装**并继续，不会报错。

**依赖是自愈的（不会报缺依赖错误）**：`scripts/ensure_deps.py` 在脚本运行时检测依赖，缺失就用**运行脚本的同一个 Python 解释器**（`sys.executable -m pip`）按多源回退链自动安装（官方源优先，其次阿里/腾讯/豆瓣，每个源单独设超时），装完校验 import 后继续。已装则直接跳过，无重复开销。这套逻辑写在 Skill 内部，因此对任何 Agent、任何安装方式都生效——不需要在"安装 Skill"时做任何额外操作。`scripts/setup_deps.py` 仅作为**可选**的显式预装入口（离线准备/CI 用）。受管控机器可设 `BOOK_TO_MINDMAP_NO_AUTO_INSTALL=1` 关闭自动安装（此时缺依赖会给出清晰指引而非崩溃）。

## 使用流程：三步生成思维导图

**安装 Skill → 让 Skill 拆书生成 Markdown（依赖自动装好）→ 把 Markdown 导入 XMind / 或渲染成图片和 PDF。**

### 第 1 步：安装 Skill

本仓库遵循 Agent Skills 标准，可直接被 WorkBuddy、Claude Code、Cursor、Codex 等助手加载。

**WorkBuddy**：克隆到用户级技能目录。

```bash
git clone https://github.com/zhenghanwen/book-to-mindmap.git ~/.workbuddy/skills/book-to-mindmap
```

在 Windows 上对应 `C:\Users\<你的用户名>\.workbuddy\skills\book-to-mindmap`。

**Claude Code / Cursor / Codex**：克隆到各自的技能目录。

```bash
git clone https://github.com/zhenghanwen/book-to-mindmap.git ~/.claude/skills/book-to-mindmap
```

也可以只把 `SKILL.md` 与 `scripts/` 目录放到当前项目的 `.claude/skills/book-to-mindmap` 或 `.workbuddy/skills/book-to-mindmap` 下，即可自动生效。

### 第 2 步：依赖（通常无需操作，运行时自动装）

拆书/渲染脚本依赖 `markitdown`、`pillow`、`pypdfium2`，但它们会在**首次运行时由 `ensure_deps.py` 自动安装**，无需你手动执行任何命令。直接跑脚本即可，缺什么装什么，不会报错：

```bash
python scripts/split_book.py "<书文件>"
python scripts/render_mindmap.py chapters/ --format all --merge
```

如需**显式预装**（离线准备 / CI / 想提前装好），可运行一次：

```bash
python scripts/setup_deps.py          # 按多源回退安装全部依赖
python scripts/setup_deps.py --check  # 只校验，不安装
```

多 Python 环境下用绝对路径，确保安装与运行是同一解释器：`"/absolute/path/to/python.exe" scripts/setup_deps.py`。

> 说明：这一步**以 Python 环境为前提**（见「前置条件」）。如果用 WorkBuddy 这类能直接读取电子书的 AI 助手，助手会自行解析文件，Python / pip 都可以跳过；只有走本地脚本路线时才需要（且依赖会自动装）。

### 第 3 步：把 Markdown 导入 XMind

让 Skill 处理电子书，生成一份纯净的 `.md` 文件（见下方“使用示例”）。然后在 XMind 中导入：

**文件 → 导入 → Markdown**，选择生成的 `.md` 文件，即可自动生成思维导图。

导入前请准备：
* 安装 **XMind**（桌面客户端）；
* 产出文件是符合规范的 `.md`（只用 `#` 标题和 `-` 列表，不含表格、HTML 或分割线）——本 Skill 的输出已满足该要求。

### （可选）本地手动切块

如果你想先把电子书切成均匀文本块，再分批喂给网页版 AI：

```bash
python scripts/split_book.py "path/to/book.epub" --chunk-size 15000 --out-dir chunks
```

运行后会生成 `chunks/00_full_raw.md` 以及按 1.5 万字自动切分的 `chunks/part_01.txt`、`part_02.txt` 等文件。

## 使用示例

在支持 Skill 的 AI 助手中直接上传书籍或指定文件路径：

* **全局概览模式**：
  > 用 `book-to-mindmap` 把这本书转成一份用于**建立全局地图**的 Markdown 思维导图文件。
* **实操落地模式**：
  > 用 `book-to-mindmap` 提取这本书的**实操 SOP**，输出纯净 `.md` 文件，动作节点全部用动词开头。
* **内容拆解模式**：
  > 用 `book-to-mindmap` 帮我做一份适合写书评/做视频讲稿的思维导图 Markdown，保留核心案例和金句。

## 其他渲染方式

本 Skill 的产物是纯净 `.md` 文件，除 XMind 外还可以：

* **Markmap 一键出图**（支持导出 SVG / PNG）：
  ```bash
  npx markmap-cli 书名_思维导图.md
  ```
* **MindNode**：选择「导入 -> Markdown」直接生成导图；
* **Obsidian**：配合 Enhancing Mindmap 或 Markmap 插件直接在笔记库内预览。

## License

MIT
