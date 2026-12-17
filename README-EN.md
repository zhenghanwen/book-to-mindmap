# book-to-mindmap

[中文](README.md) | **English** | [Changelog](CHANGELOG.md) (currently v1.2.0)

**book-to-mindmap turns a whole ebook (PDF / EPUB / DOCX / TXT) into a mind map — as an Agent Skill.** It generates **Markdown, raster PNG, true-vector SVG and vector PDF itself**, with no dependency on third-party mind-mapping software such as XMind.

- Four output formats, multi-select: `md` / `png` / `svg` / `pdf` (or `all`) — images and documents directly
- **SVG and PDF are TRUE vector**: bezier paths + real text objects, selectable text and infinitely sharp at any zoom; only PNG is a raster image
- Two scopes: one map for the whole book, or one map per chapter
- Fixed XMind-classic style: four visual levels, low-saturation palette, connectors tapering by depth, left/right visual-weight balance
- Clean Markdown (only `#` headings and `-` lists) that imports into XMind / Markmap / MindNode / Obsidian
- Dependencies just work: missing ones auto-install; never crashes on a missing import
- Purpose locked before extraction: Global Overview / Actionable SOP / Content Creation / Precision Knowledge Base — four modes, no mechanical TOC copying

## Quick Start

### 1. Install the Skill

Send this sentence to your AI assistant (WorkBuddy / Claude Code / Cursor / Codex) and it installs the skill for you:

> Install this skill for me: https://github.com/zhenghanwen/book-to-mindmap

That's it — you can use it right away.

<details>
<summary>Manual install (optional)</summary>

Clone the repo into your skills directory:

```bash
git clone https://github.com/zhenghanwen/book-to-mindmap.git ~/.workbuddy/skills/book-to-mindmap
```

Use `~/.claude/skills/book-to-mindmap` for Claude Code / Cursor / Codex. On Windows the WorkBuddy path is `C:\Users\<user>\.workbuddy\skills\book-to-mindmap`.

</details>

### 2. Ask the Agent for a mind map

Hand the book (upload or path) to the Agent and invoke `book-to-mindmap`. It first asks two questions:

- **Scope**: one map for the whole book, or one per chapter?
- **Format(s)**: `md` / `png` / `pdf` — multi-select

It then writes the Markdown and renders PNG / SVG / vector PDF as requested. For example:

```text
Use book-to-mindmap to turn this book into one mind map per chapter, as both SVG and vector PDF.
```

### 3. Use the scripts directly (optional)

```bash
# Render every Markdown under chapters/ to SVG + vector PDF and merge into one vector PDF
python scripts/render_mindmap.py chapters/ --format all --out-dir out --merge
```

Common options:

```text
--format   one or more of md, png, svg, pdf (space- or comma-separated); all = everything
           png=raster; svg/pdf=true vector (selectable text, no blur on zoom)
--out-dir  output directory
--merge    combine all pages into one multi-page PDF
--scale    PNG sharpness (default 2)
--dpi      kept for compatibility; ignored by vector PDF
```

Dependencies (`markitdown`, `pillow`, `pypdfium2`, `reportlab`) auto-install on first run — no manual setup. For an explicit pre-install (offline / CI): `python scripts/setup_deps.py`.

## Usage Examples

Upload a book or give its path in any Skill-capable AI assistant, and pick a mode:

- **Font fallback**: when no usable system CJK font is found, the renderer downloads Noto Sans SC (SIL OFL 1.1, ~10 MB) once into the user cache and uses it, so PDF/PNG never show tofu boxes without bloating the skill zip; override with `--font` / `BOOK_TO_MINDMAP_FONT`, or pre-fetch with `--fetch-font`.
- **Global overview**: `Use book-to-mindmap to build a global-overview mind map of this book, as vector PDF`
- **Actionable SOP**: `Use book-to-mindmap to extract this book's SOP as clean Markdown`
- **Content creation**: `Use book-to-mindmap to build a mind map for a book review, keeping key cases and quotes`

## Project Structure

```text
book-to-mindmap/
├── CHANGELOG.md            # Version changelog (since v1.0.0)
├── README.md                # Chinese docs (primary)
├── README-EN.md             # English docs
├── SKILL.md                 # Core Skill spec and two-pass extraction instructions
├── requirements.txt         # Third-party deps (markitdown + pillow + pypdfium2 + reportlab)
├── LICENSE                  # MIT License
├── .gitignore               # Ignore generated output (out/, dist/, __pycache__, etc.)
└── scripts/
    ├── ensure_deps.py       # Runtime dependency self-healing: auto-install + verify
    ├── split_book.py        # Ebook parsing and chunking
    ├── render_mindmap.py    # Render .md to PNG / vector SVG / vector PDF (XMind-classic style)
    ├── setup_deps.py        # Optional explicit pre-install / verify
    └── package_skill.py     # Package into a WorkBuddy marketplace upload zip (dist/)
```

## License

MIT
