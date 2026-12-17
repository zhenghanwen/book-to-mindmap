---
name: book-to-mindmap
display_name: 电子书转思维导图
display_name_en: Book to Mindmap
description: Convert a book, PDF, EPUB, or long reading material into a mind map, delivered as Markdown (.md), PNG image, true-vector SVG, and/or vector PDF. Use when the user asks to turn a book into a mind map (思维导图), generate a book knowledge framework, extract an outline for XMind/Markmap/MindNode/Obsidian, or produce image/vector mind maps from reading material.
description_zh: 把整本电子书（PDF/EPUB/DOCX/TXT）转成思维导图，可输出 Markdown、PNG 图片、真矢量 SVG、矢量 PDF（可选中、无限放大不糊），支持整本一张或每章一张。
description_en: Turn an ebook (PDF/EPUB/DOCX/TXT) into a mind map, delivered as Markdown, PNG image, true-vector SVG and/or vector PDF (selectable text, infinitely sharp) — one map for the whole book or one per chapter.
examples_zh:
  - 用 book-to-mindmap 把这本书做成每章一张思维导图，输出 SVG 和 PDF
  - 用 book-to-mindmap 把这本书整理成一份建立全局地图的思维导图 Markdown
  - 用 book-to-mindmap 输出放大不模糊的矢量 PDF 思维导图
examples_en:
  - Turn this book into one mind map per chapter as SVG and vector PDF
  - Build a global-overview mind map of this book as Markdown
  - Export a vector PDF mind map with infinitely sharp, selectable text
version: 1.2.0
author: zhenghanwen
---
# Book to Mindmap

Turn a book into a high-signal mind map and deliver it in the format the user wants: **Markdown**, **PNG image**, **true-vector SVG**, **vector PDF**, or all of them. Parsing is deterministic (`markitdown`, or `pypdfium2` for very large PDFs), restructuring is purpose-driven (two-pass extraction), and rendering uses a fixed, polished XMind-like style.

Rendering backends: `png` is a raster image (sharp at native size only); `svg` and `pdf` are TRUE vector — connectors are bezier paths and text is real glyph objects, so they stay crisp at any zoom and text is selectable/searchable. Prefer `svg`/`pdf` when the user wants print-quality or zoomable output; keep `png` for quick previews or platforms that only accept bitmaps.

## When to Use

- Turn an uploaded book (PDF, EPUB, DOCX, TXT) or a known book title into a mind map.
- Produce a structured book breakdown, reading framework, or actionable SOP.
- Deliver the result as Markdown (for XMind/Markmap/MindNode/Obsidian), as images, or as a PDF (single chapter or a merged book).

## Dependencies (self-healing — no manual setup needed)

**You do NOT need to install anything before using this skill.** The four dependencies (`markitdown`, `pillow`, `pypdfium2`, `reportlab`) are auto-installed at runtime by `scripts/ensure_deps.py` the first time a script needs them, using the exact Python interpreter that runs the script. A present dependency is a no-op, so there is no repeated cost. This is intentional: it works for every Agent and every install method, because the logic lives inside the skill, not in any host's install hook.

- `split_book.py` calls `ensure("markitdown")` + `ensure("pypdfium2")` before parsing.
- `render_mindmap.py` calls `ensure("pillow")` for PNG, and `ensure("reportlab")` lazily only when vector PDF is requested (SVG needs no extra dependency).

Optional explicit pre-install (e.g. offline preparation, CI, or an air-gapped machine) — run once in the skill directory:

```bash
python scripts/setup_deps.py
python scripts/setup_deps.py --check   # verify only (ALL four deps)
```

Preflight checks by stage (all auto-install missing deps, none crash):

```bash
python scripts/ensure_deps.py          # verify ALL four deps (markitdown, pillow, pypdfium2, reportlab)
python scripts/split_book.py --check   # parsing stage: markitdown + pypdfium2
python scripts/render_mindmap.py --check  # render stage: pillow + reportlab
```

The four runtime dependencies map to two stages: parsing (`split_book.py`) uses `markitdown` + `pypdfium2`; rendering (`render_mindmap.py`) uses `pillow` (PNG + text measurement) + `reportlab` (vector PDF). All four are listed in `DEPS` (ensure_deps.py), `MODULES` (setup_deps.py) and `requirements.txt` — keep the three lists in sync when adding a dependency.

Both use a multi-source fallback chain (PyPI official → Aliyun → Tencent → Douban) and the absolute interpreter path, so nothing lands in the wrong Python. **Never fail a task because of a missing dependency:** if an auto-install is blocked by policy, `ensure_deps.py` raises a clear actionable error. Set `BOOK_TO_MINDMAP_NO_AUTO_INSTALL=1` to disable auto-install on a controlled machine (a clear error is then raised instead).

## Steps

### 1. Ask the user two upfront questions (before doing any work)

**Ask both questions before parsing or summarising. Do not silently assume.**

**Question A — Scope: one map for the whole book, or one map per chapter?**

- **Whole book (single map)** — ONE mind map rooted at the book title; chapters become Level-2/3 branches. Best for a global overview or a compact framework. Produces **1** Markdown file → 1 image / 1 PDF.
- **Per chapter (map series)** — ONE mind map per chapter, each rooted at the chapter title (`# 第N章 章名`). Best for detailed study, a textbook, or reference material. Produces **N** Markdown files (one per chapter) → N images / N PDFs; with `--merge`, also one combined book PDF.

Decide from the book: a short book with no clear chapters → whole book; a textbook or multi-chapter book → ask, and lean toward **per chapter** if the user wants detail, **whole book** if they want an overview. This choice determines the skeleton in Step 4 and the output layout in Steps 5–6 — so lock it first.

**Question B — Output format(s) [multi-select]**

- **Markdown (`.md`)** — clean, parser-ready text for XMind / Markmap / MindNode / Obsidian.
- **PNG (`.png`)** — one high-resolution RASTER image per mind map; sharp at native size, blurs when zoomed. Good for quick previews and bitmap-only platforms.
- **SVG (`.svg`)** — one TRUE-VECTOR file per mind map (bezier paths + text). Infinite zoom with no blur; no extra dependency. Best for web and further editing.
- **PDF (`.pdf`)** — one single-page VECTOR PDF per mind map (PDF path operators + selectable text objects with an embedded CJK font subset), or one merged vector book PDF. Stays crisp at any zoom and text is selectable/searchable. This is the default PDF — no more blurry image-based PDFs.
- **All** — shorthand for Markdown + PNG + SVG + PDF.

The user may pick any combination, e.g. "md + pdf" or "svg + pdf" — pass all chosen formats to `--format` in one command (space- or comma-separated; see Step 6). If the user does not specify, propose **Markdown + PDF (vector)** as the default (editable source + zoom-safe deliverable) and mention the other options. For a per-chapter scope, also ask whether they want individual chapter files, one merged book, or both (`--merge` covers "both").

### 2. Parse and Chunk the Book

When given a local book file (PDF, EPUB, DOCX, TXT), run `scripts/split_book.py` to convert the book via `markitdown` and split it into uniform chunks (`chunks/part_01.txt`, `part_02.txt`, ...).

```bash
python scripts/split_book.py "<book_file_path>" --chunk-size 15000 --out-dir chunks
```

**Large PDF fallback (automatic):** `markitdown` enforces a 128 MiB byte cap and fails on very large PDFs (e.g. 400 MB) with `ResourceLimitExceeded: PDF input byte limit exceeded`. `split_book.py` handles this for you: PDFs above `--max-markitdown-bytes` (default 120 MiB; pass `0` to disable) skip `markitdown`, and any PDF conversion failure (byte cap, character cap, parse error) also falls back — in both cases text is pulled page by page with `pypdfium2` (`[P1]`, `[P2]`, ... prefixed per page) and chunked by the same 15000-char logic. The chosen extractor is printed on completion (`extractor: markitdown|pypdfium2`).

If you need to do it manually instead, the equivalent is:

```python
import pypdfium2 as pdfium
doc = pdfium.PdfDocument(path)
text = "\n\n".join(f"[P{i+1}]\n" + doc[i].get_textpage().get_text_range()
                   for i in range(len(doc)))
```

Most scanned/text-layer PDFs work with this. (`pypdfium2` is installed as a `markitdown[pdf]` dependency; if absent, `pip install pypdfium2`.)

Dependencies are self-healing at runtime (see "Dependencies" above): `split_book.py` auto-installs `markitdown`/`pypdfium2` if missing, never crashing on an import. If you skip local chunking entirely, an AI assistant with file-reading ability can parse the book directly section by section — Python/`markitdown` are then unnecessary.

### 3. Lock the Mind Map's Purpose

Before summarizing, determine what job the mind map serves, because purpose dictates what to keep, drop, and how to group nodes. If unspecified, ask briefly or pick the best fit:

- **Global Overview (建立全局地图)**: Core problem, main arguments, and causal logic across 3-4 balanced levels. Strip anecdotes and fluff.
- **Actionable SOP (实操落地指南)**: Reorganize scattered advice into "Scenario -> Verb-first Action -> Criteria or Pitfall" across 4-5 levels.
- **Content Creation / Feynman Notes (二次创作与讲稿)**: Asymmetric depth. Expand counter-intuitive insights, classic cases, and quotes deeply while compressing filler chapters.
- **Precision Knowledge Base (教材与专业体系)**: Preserve exact terminology, model elements, and concept comparisons.

### 4. Two-Pass Extraction (Skeleton First, Then Chunks)

Never copy the book's marketing or literary table of contents mechanically.

- **Pass 1 (Global Skeleton)**: Depends on the scope chosen in Question A:
  - **Whole-book scope**: review the overview/early chunks; set Level-1 root to `# Book Title`, define 3-7 logical Level-2 branches (`## Branch`) aligned with the purpose, and mount each chapter as a Level-3 node (`### 第N章 章名`). One skeleton for the entire book.
  - **Per-chapter scope**: build a separate skeleton for EACH chapter — root `# 第N章 章名` (per-chapter book title may be added as a `- 归属：书名` line), 3-7 Level-2 branches from that chapter's sections, no cross-chapter content. Repeat for all chapters.
- **Pass 2 (Chunk Population)**: Process each `part_XX.txt` sequentially and mount Level 3-5 child nodes under the fixed Level 2 branches:
  - Keep each leaf node concise (under 20 Chinese characters or 12 English words).
  - Put the core claim in the parent node and attach examples or quotes as child nodes prefixed with `[案例]` or `[金句]`.
  - Start SOP action nodes with concrete verbs.
  - High-signal source for textbooks: each chapter's "本章小结" (summary) section;补读被图注截断的段落.

### 5. Write the Markdown file(s) (always)

Regardless of the final format, produce clean `.md` file(s) first — they are the single source of truth for rendering and for user revision. The layout follows the scope from Question A:

- **Whole-book scope**: ONE file `<book_title>_思维导图.md` containing the whole book's skeleton.
- **Per-chapter scope**: a `chapters/` directory with ONE file per chapter, e.g. `chapters/第01章_组织学绪论.md`, `chapters/第02章_上皮组织.md`, ... Each has its own root and 3-7 branches. Also write a single combined `<book_title>_思维导图.md` if the user wants a global file.
- Use `#` for the root title; nest branches with `##`/`###` headings or indented `-` bullets (both parse identically; `**bold**` markers are stripped). Avoid tables, code blocks, HTML tags, or `---` horizontal rules inside the output `.md`, as they break mind map parsers.
- The renderer has 4 visual tiers: root (`#`) → main branches (solid colour) → children (pale tint) → leaves (plain text + thin connector); deeper levels render as leaves, so keep hierarchy to 4 levels where possible.

### 6. Render to the chosen format(s)

Use `scripts/render_mindmap.py`. It renders with a fixed, polished XMind-like style (see "Rendering Style" below) and needs no browser. PNG uses Pillow; SVG is plain vector markup; vector PDF uses reportlab (auto-installed on first PDF request).

Match the command to the scope from Question A:

```bash
# --- Whole-book scope: render the single global file ---
python scripts/render_mindmap.py "<book_title>_思维导图.md" --format md svg pdf --out-dir out

# --- Per-chapter scope: render one file / a whole directory ---
# single chapter -> vector SVG / vector PDF
python scripts/render_mindmap.py chapters/第01章_组织学绪论.md --format svg --out-dir out_svg
python scripts/render_mindmap.py chapters/第01章_组织学绪论.md --format pdf --out-dir out_pdf

# MULTIPLE formats in one command (space- or comma-separated)
python scripts/render_mindmap.py chapters/ --format md pdf --out-dir out
python scripts/render_mindmap.py chapters/ --format md,svg,pdf --out-dir out

# all chapter maps -> all four formats + one merged vector book PDF
python scripts/render_mindmap.py chapters/ --format all --out-dir out --merge
```

Options:
- `--format` is **multi-select**: pass one or more of `md png svg pdf`, or `all` (shorthand for all four). Space- or comma-separated both work. Default `pdf` (vector). `md` only copies/normalises the source.
- `--out-dir <dir>` output directory.
- `--scale <float>` PNG raster render scale, default `2.0` (higher = sharper). Does not affect SVG/PDF (they are resolution-independent).
- `--dpi <float>` kept for backward compatibility; vector PDF ignores it.
- `--merge` combine all rendered pages into one vector book PDF (needs 2+ inputs).
- `--font <path>` use a specific CJK `.ttf`/`.ttc` font (same as env `BOOK_TO_MINDMAP_FONT`); overrides auto-discovery.
- `--fetch-font` download the fallback CJK font (Noto Sans SC, OFL) into the user cache, print its path and exit; render also does this automatically when needed.
- `pdf` and `svg` are TRUE vector: text is selectable/searchable and stays sharp at any zoom. Only `png` is a raster image.

After rendering, **present the files** to the user with the file-preview tool. To verify a vector PDF, use `pypdfium2`: page count, `get_textpage().get_text_range()` should return non-empty text (proves text objects, not an image), and render page 1 to an image to eyeball it. For SVG, confirm `<path>`/`<text>` tags exist and no `<image>` tag is present.

## Rendering Style (fixed, do not reinvent)

The renderer hard-codes the "XMind classic" look validated against a reference image. Preserve it when editing:

1. **Level 1 — central topic**: white rounded box, blue border, blue circular "+" badge on the left, blue bold title.
2. **Level 2 — main branches**: low-saturation solid colour + white text. One hue per branch; left and right branches use a consistent colour order.
3. **Level 3 — children**: pale tint background of the branch hue + dark text.
4. **Level 4+ — leaves**: **no background**, only a thin connector and grey text (left-aligned on the right side, right-aligned on the left side, hugging the connector).

Design rules baked in (from XMind's official guidance):

- **Colour encodes membership only** — one hue per main branch shared by all descendants; never encode importance with colour. Palette is low-saturation, consistent-lightness red/orange/yellow/green/teal/blue/purple.
- **Visual weight balance** — branches are split left/right by subtree height (greedy balance), not by count.
- **Smooth Bezier curves**, with connectors getting thinner (`3.0 / 1.7 / 0.9 / 0.7 px`) and fainter (`0.95 / 0.50 / 0.42`) as depth increases.
- **Whitespace rhythm** — tight within a group (`7 px`), generous between branches (`34 px`).

## Gotchas

- **Table-of-contents trap**: Chapter titles often obscure the real logic. Always re-group content by the target mind map purpose.
- **Front-heavy bias**: Long books summarized in one shot get detailed early chapters and vague endings. Always fix the Level 1-2 skeleton first, then fill chunk by chunk.
- **Wall-of-text nodes**: Long sentences ruin mind map readability. Split dense ideas into a short parent node plus crisp child bullets.
- **Large PDF**: use the `pypdfium2` fallback above; `markitdown` will hard-fail on the byte cap.
- **Font for CJK**: the renderer auto-discovers a Chinese font for PNG/SVG/PDF — explicit override, well-known paths per OS, then a scan of the system/user font dirs for CJK font files, then fontconfig (`fc-match sans:lang=zh-cn`) on Linux. If nothing local is usable it downloads **Noto Sans SC** (SIL OFL 1.1, TrueType, ~10 MB) on demand into the per-user cache (`%LOCALAPPDATA%\book-to-mindmap\fonts`, `~/Library/Caches/book-to-mindmap/fonts`, `~/.cache/book-to-mindmap/fonts`) and reuses it next time — the font is NOT bundled, keeping the skill zip tiny. `--fetch-font` pre-downloads it and prints the path; `BOOK_TO_MINDMAP_NO_DOWNLOAD=1` disables downloads. On a bare machine just run the render (or `--fetch-font` first to pre-seed) and the script fetches the font itself. For PDF it only accepts a TrueType-outline font that actually contains Chinese glyphs and embeds it as a subset; if none is found it falls back to non-embedded `STSong-Light` with a warning, and if even that fails it raises instead of writing a PDF full of tofu boxes. On an unfamiliar machine (cloud PC, container) install a CJK font (e.g. `apt install fonts-wqy-zenhei`) or pass `--font /path/to/font.ttf` / set `BOOK_TO_MINDMAP_FONT`. Remember reportlab cannot embed CFF/OTF fonts: Linux `NotoSansCJK*.ttc` and macOS `PingFang.ttc` / `STHeiti*.ttc` are CFF collections, so the PDF path skips them automatically and embeds a TrueType fallback instead (Windows: SimHei / Microsoft YaHei; macOS: Songti.ttc / Arial Unicode.ttf; Linux: WenQuanYi). PNG/SVG still use PingFang via Pillow / the system font stack. On macOS 15+ PingFang moved to `/System/Library/AssetsV2/com_apple_MobileAsset_Font*` (the scan covers it).
- **Raster PDF blurs on zoom (FIXED since v1.2)**: older versions saved a Pillow PNG into the PDF, so text went soft when the viewer zoomed out/in. PDF is now vector (reportlab paths + embedded-font text objects) — selectable and infinitely sharp. Always generate PDF with the current script; do not post-process it back to an image. SVG is vector for the same reason. Only `png` is expected to blur when scaled.
- **Vector PDF needs `reportlab`**: auto-installed on first `--format pdf` request via `ensure("reportlab")`; a CJK TTF/TTC is embedded as a subset so text renders correctly and stays selectable. If no embeddable CJK TTF exists, it warns and falls back to the non-embedded STSong-Light CID font (some viewers may still show boxes), and raises a clear error if even that is unavailable — never silently emit Helvetica/tofu.
- **Chromium/Edge printing** (only if choosing to rasterise an HTML instead of using `render_mindmap.py`): `--print-to-pdf` will NOT overwrite an existing PDF and will reuse a running instance — output to a fresh temp name with `--headless=new --user-data-dir=<unique>` then copy over.
