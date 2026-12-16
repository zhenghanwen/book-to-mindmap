# book-to-mindmap

[中文](README.md) | **English**

An Agent Skill toolkit that distills an entire ebook (PDF / EPUB / DOCX / TXT) into a **mind map**, deliverable as **Markdown (`.md`), PNG images, PDF, or all of them**.

It combines Microsoft's open-source [`markitdown`](https://github.com/microsoft/markitdown) for deterministic parsing and chunking with a **purpose-driven, two-pass AI extraction framework**. It solves the common pitfalls of AI-generated mind maps — mechanically copied tables of contents, front-loaded detail, and overly long nodes — and produces a standard Markdown outline that imports directly into **XMind, Markmap, MindNode, and Obsidian**. Image/PDF output uses a calibrated **XMind-like style** (low-saturation palette, four visual levels, tapering connectors, left/right visual-weight balance), ready to read or print.

> The Skill first asks two questions: (1) **Scope** — one mind map for the whole book, or one per chapter; (2) **Format(s)** — md / png / pdf, multi-select. Scope decides whether you get 1 map or N maps.

## Why This Skill?

Most "AI-generated mind maps" fail because the prompt only says "summarize this book into a map", without defining **what the map is for**. `book-to-mindmap` locks down the purpose before extraction, then restructures the whole book into one of four modes:

| Purpose | Best for | Information & structure |
| :--- | :--- | :--- |
| **Global Overview** | Social science, business, general reading | Strip anecdotes and rhetoric; organize as "core question -> main arguments -> causal logic" (3–4 levels) |
| **Actionable SOP** | How-to books, methodologies, tutorials | Reorganize as "scenario -> verb-first action -> criteria / pitfalls" (4–5 levels) |
| **Content Creation / Talk Notes** | Reviews, tutorials, talk breakdowns | Asymmetric depth; expand counter-intuitive insights, classic cases, and quotes |
| **Precision Knowledge Base** | Textbooks, technical books | Preserve exact terminology, model elements, and concept comparisons |

## Project Structure

```text
book-to-mindmap/
├── README.md                # Chinese documentation (primary)
├── README-EN.md             # English documentation
├── SKILL.md                 # Core Agent Skill spec and two-pass extraction instructions
├── requirements.txt         # Third-party deps (markitdown + pillow + pypdfium2)
├── LICENSE                  # MIT License
├── .gitignore               # Ignore logs, intermediate files, and generated output
└── scripts/
    ├── ensure_deps.py       # Runtime dependency self-healing: auto-install missing deps (core)
    ├── split_book.py        # EPUB/PDF parsing and chunking via markitdown
    ├── render_mindmap.py    # Render .md to PNG/PDF in XMind-like style
    └── setup_deps.py        # Optional explicit pre-install/verify with source fallback
```

## Rendering to images or PDF

After producing the Markdown, render it with `scripts/render_mindmap.py` (fixed XMind-like style, no browser needed):

```bash
python scripts/render_mindmap.py chapters/ --format all --out-dir out --merge
```

`--format` is **multi-select**: pass any combination of `md png pdf` (space- or comma-separated, e.g. `--format md png` or `--format md,png`), with `all` as shorthand for all three. `--scale` sets PNG sharpness (default 2); `--dpi` sets PDF resolution (default 150); `--merge` combines all pages into one book PDF.

**Scope (asked by the Skill up front):**
- **Whole book** — one `<book>_思维导图.md` rooted at the book title, chapters as branches → 1 PNG / 1 PDF. Best for a quick global framework.
- **Per chapter** — one `.md` per chapter (`# 第N章 章名`) under `chapters/` → N PNGs / N PDFs; add `--merge` for one combined book. Best for textbooks and detailed study. The style has four fixed levels: (1) central topic in a white blue-bordered box with a "+" badge; (2) main branches as low-saturation solid colour + white text; (3) children as pale tint + dark text; (4) leaves with no background, only a thin connector and text. Colour encodes branch membership only, connectors taper with depth, and branches are balanced left/right by visual weight.

## Prerequisites

What you need depends on the route you choose. The core dependency chain is:

```text
Python (with pip) → markitdown → split_book.py chunking → .md mind map → XMind import
```

| Prerequisite | Details | When required |
| :--- | :--- | :--- |
| **Python 3 (3.10+ recommended, with pip)** | Needed to run the scripts; `markitdown`/`pillow`/`pypdfium2` are auto-installed at runtime. Check "Add Python to PATH"; pip comes bundled | **Required for local route**; skippable with WorkBuddy |
| **markitdown / pillow / pypdfium2** | Auto-installed at runtime by `scripts/ensure_deps.py`, no manual action needed | Auto-installed on script route; skippable with WorkBuddy |
| **XMind desktop client** | For importing `.md` into a mind map (or use Markmap / MindNode / Obsidian instead) | Required for both routes |
| **An AI assistant** | One of WorkBuddy / Claude Code / Cursor / Codex, to load the Skill and process the book | Required |

> Which route to take:
> * **Route A (recommended, WorkBuddy)**: The assistant reads the ebook directly — no Python / pip needed. Install the Skill, prepare XMind, and you are done.
> * **Route B (local chunking)**: Install Python → just run `scripts/split_book.py` or `scripts/render_mindmap.py`; missing dependencies are **auto-installed** on first use and the script continues — no errors.

**Dependencies are self-healing (never a missing-dependency error).** `scripts/ensure_deps.py` checks each dependency at runtime and, if missing, auto-installs it via the **same interpreter that runs the script** (`sys.executable -m pip`) through a multi-source fallback chain (PyPI official first, then Aliyun / Tencent / Douban with per-source timeouts), then verifies the import. A present dependency is a no-op. This logic lives inside the Skill, so it works for every Agent and install method — nothing extra is needed at "skill install" time. `scripts/setup_deps.py` is an **optional** explicit pre-install entry point (offline prep / CI). On controlled machines set `BOOK_TO_MINDMAP_NO_AUTO_INSTALL=1` to disable auto-install (a clear error is then raised instead of a crash).

## Workflow: Generate a Mind Map in 3 Steps

**Install the Skill → Install the Markdown converter → Import the Markdown into XMind.**

### Step 1: Install the Skill

This repo follows the Agent Skills standard and can be loaded by WorkBuddy, Claude Code, Cursor, Codex, and others.

**WorkBuddy**: clone into the user-level skills directory.

```bash
git clone https://github.com/zhenghanwen/book-to-mindmap.git ~/.workbuddy/skills/book-to-mindmap
```

On Windows this is `C:\Users\<your-username>\.workbuddy\skills\book-to-mindmap`.

**Claude Code / Cursor / Codex**: clone into their respective skills directories.

```bash
git clone https://github.com/zhenghanwen/book-to-mindmap.git ~/.claude/skills/book-to-mindmap
```

Alternatively, just place `SKILL.md` and `scripts/` under `.claude/skills/book-to-mindmap` or `.workbuddy/skills/book-to-mindmap` in your project — it will be picked up automatically.

### Step 2: Dependencies (normally nothing to do — auto-installed at runtime)

The chunking/rendering scripts rely on `markitdown`, `pillow`, and `pypdfium2`, but on **first run `ensure_deps.py` installs any missing ones automatically** — just run the script, no manual command needed:

```bash
python scripts/split_book.py "<book>"
python scripts/render_mindmap.py chapters/ --format all --merge
```

For an **explicit pre-install** (offline prep / CI), run once:

```bash
python scripts/setup_deps.py          # install all deps via fallback sources
python scripts/setup_deps.py --check  # verify only
```

With multiple Python versions, use the absolute interpreter path so install and runtime share one environment: `"/absolute/path/to/python.exe" scripts/setup_deps.py`.

> Note: this **requires a Python environment** (see Prerequisites). If you use an AI assistant like WorkBuddy that can read ebooks directly, the assistant parses the file itself and you can skip Python / pip entirely; only the local script route needs it (and dependencies auto-install there too).

### Step 3: Import the Markdown into XMind

Let the Skill process the ebook and produce a clean `.md` file (see Usage Examples below). Then import it into XMind:

**File → Import → Markdown**, select the generated `.md` file, and the mind map is created automatically.

Before importing:
* Install **XMind** (desktop client);
* Ensure the output is a well-formed `.md` (only `#` headings and `-` lists, no tables, HTML, or horizontal rules) — this Skill's output already meets that requirement.

### (Optional) Manual Local Chunking

If you want to split the ebook into uniform text chunks first and feed them to a web-based AI in batches:

```bash
python scripts/split_book.py "path/to/book.epub" --chunk-size 15000 --out-dir chunks
```

This produces `chunks/00_full_raw.md` plus `chunks/part_01.txt`, `part_02.txt`, etc., split at roughly 15,000 characters.

## Usage Examples

In a Skill-enabled AI assistant, upload the book or specify its file path:

* **Global overview**:
  > Use `book-to-mindmap` to turn this book into a Markdown mind map for a **global overview**.
* **Actionable SOP**:
  > Use `book-to-mindmap` to extract an **actionable SOP** from this book, output a clean `.md` file, and start every action node with a verb.
* **Content breakdown**:
  > Use `book-to-mindmap` to make a mind map for a book review / video script, keeping the core cases and quotes.

## Other Rendering Options

The Skill outputs clean `.md` files, which besides XMind can also be used with:

* **Markmap** one-click rendering (export to SVG / PNG):
  ```bash
  npx markmap-cli book_mindmap.md
  ```
* **MindNode**: choose "Import -> Markdown" to generate the map directly;
* **Obsidian**: preview inside your vault with the Enhancing Mindmap or Markmap plugin.

## License

MIT
