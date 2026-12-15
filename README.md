# book-to-mindmap

**English** | [中文](README-ZH.md)

An Agent Skill toolkit that distills an entire ebook (PDF / EPUB / DOCX / TXT) into a **clean, mind-map-ready Markdown (`.md`)** file.

It combines Microsoft's open-source [`markitdown`](https://github.com/microsoft/markitdown) for deterministic parsing and chunking with a **purpose-driven, two-pass AI extraction framework**. It solves the common pitfalls of AI-generated mind maps — mechanically copied tables of contents, front-loaded detail, and overly long nodes — and produces a standard outline file that imports directly into **XMind, Markmap, MindNode, and Obsidian**.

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
├── README.md                # English documentation
├── README-ZH.md             # Chinese documentation
├── SKILL.md                 # Core Agent Skill spec and two-pass extraction instructions
├── LICENSE                  # MIT License
├── .gitignore               # Ignore logs, intermediate files, and generated output
└── scripts/
    └── split_book.py        # EPUB/PDF parsing and chunking via markitdown
```

## Prerequisites

What you need depends on the route you choose. The core dependency chain is:

```text
Python (with pip) → markitdown → split_book.py chunking → .md mind map → XMind import
```

| Prerequisite | Details | When required |
| :--- | :--- | :--- |
| **Python 3 (3.10+ recommended, with pip)** | `markitdown` is a Python package installed via pip. Check "Add Python to PATH" during installation; pip comes bundled with Python | **Required for local route**; skippable with WorkBuddy |
| **markitdown** (by Microsoft) | Document-to-Markdown tool; install with `pip install markitdown` | **Required for local route**; skippable with WorkBuddy |
| **XMind desktop client** | For importing `.md` into a mind map (or use Markmap / MindNode / Obsidian instead) | Required for both routes |
| **An AI assistant** | One of WorkBuddy / Claude Code / Cursor / Codex, to load the Skill and process the book | Required |

Verify Python and pip are ready:

```bash
python --version
pip --version
```

> Which route to take:
> * **Route A (recommended, WorkBuddy)**: The assistant reads the ebook directly — no Python / pip / markitdown needed. Install the Skill, prepare XMind, and you are done.
> * **Route B (local chunking)**: Install Python → `pip install markitdown` → run `scripts/split_book.py`. Only this route needs the Python environment above.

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

### Step 2: Install the Microsoft Markdown Converter

The chunking script `scripts/split_book.py` relies on Microsoft's `markitdown` to parse ebooks into text and split by character count:

```bash
pip install markitdown
```

> Note: this step **requires a Python environment** (see Prerequisites above) — `markitdown` is a Python package installed via pip. If you use an AI assistant like WorkBuddy that can read ebooks directly, the assistant parses the file itself and you can skip Python / pip / markitdown entirely. You only need them for local chunking.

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
