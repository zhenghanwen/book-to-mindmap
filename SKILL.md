---
name: book-to-mindmap
description: Convert a book, PDF, EPUB, or long reading material into a clean, mind-map-ready Markdown (.md) file using Microsoft markitdown for parsing and purpose-driven two-pass extraction. Use when the user asks to turn a book into Markdown, generate a book mind map (思维导图), extract a book's knowledge framework, or prepare a book outline for XMind, Markmap, MindNode, or Obsidian.
---
# Book to Mindmap

Convert a book into a pure, high-signal `.md` mind map file by pairing deterministic parsing (`markitdown`) with purpose-driven, two-pass AI restructuring.

## When to Use

- The user wants to turn an uploaded book (PDF, EPUB, DOCX, TXT) or a known book title into a mind-map-ready Markdown file.
- The user wants a structured book breakdown, reading framework, or actionable SOP ready for XMind, Markmap, MindNode, or Obsidian.

## Setup (do once, before first use)

Dependencies are installed at setup time, not on first run. In the skill directory:

```bash
python scripts/setup_deps.py
```

This resolves the current interpreter, installs `requirements.txt` through a source-fallback chain (PyPI official first), and verifies imports. Confirm with `python scripts/setup_deps.py --check`. Use the same interpreter for setup and running scripts — an absolute path such as `"C:\path\to\python.exe" -m pip install -r requirements.txt` avoids installing into the wrong Python when several are present.

## Steps

### 1. Parse and Chunk the Book with `markitdown`

When given a local book file (PDF, EPUB, DOCX, TXT), run `scripts/split_book.py` to convert the book via Microsoft `markitdown` and split it into uniform chunks (`chunks/part_01.txt`, `part_02.txt`, ...).

```bash
python scripts/split_book.py "<book_file_path>" --chunk-size 15000 --out-dir chunks
```

**Dependency is provisioned at skill setup time, not on first run.** Third-party dependencies are pinned in `requirements.txt` and installed when the skill is set up, by running `scripts/setup_deps.py` (multi-source fallback + import verification). At runtime `split_book.py` only performs a fast check; if the dependency is missing or mismatched it prints a ready-to-copy fix command using the absolute interpreter path — e.g. `"<absolute-python>" -m pip install -r requirements.txt` — instead of crashing on `import`. Verify anytime with `"<absolute-python>" scripts/setup_deps.py --check`.

If you skip local chunking entirely, an AI assistant with file-reading ability can parse the book directly and process it section by section — Python/`markitdown` are then unnecessary, and Python's standard library (`zipfile` + `re` for EPUB) is always available as a fallback.

### 2. Lock the Mind Map's Purpose

Before summarizing, determine what job the mind map serves, because purpose dictates what to keep, drop, and how to group nodes. If unspecified, ask briefly or pick the best fit:

- **Global Overview (建立全局地图)**: Core problem, main arguments, and causal logic across 3-4 balanced levels. Strip anecdotes and fluff.
- **Actionable SOP (实操落地指南)**: Reorganize scattered advice into "Scenario -> Verb-first Action -> Criteria or Pitfall" across 4-5 levels.
- **Content Creation / Feynman Notes (二次创作与讲稿)**: Asymmetric depth. Expand counter-intuitive insights, classic cases, and quotes deeply while compressing filler chapters.
- **Precision Knowledge Base (教材与专业体系)**: Preserve exact terminology, model elements, and concept comparisons.

### 3. Two-Pass Extraction (Skeleton First, Then Chunks)

Never copy the book's marketing or literary table of contents mechanically.

- **Pass 1 (Global Skeleton)**: Review the book overview or early chunks to define the Level 1 root (`# Book Title`) and 3-7 logical Level 2 branches (`## Branch`) aligned with the chosen purpose.
- **Pass 2 (Chunk Population)**: Process each `part_XX.txt` sequentially and mount Level 3-5 child nodes under the fixed Level 2 branches:
  - Keep each leaf node concise (under 20 Chinese characters or 12 English words).
  - Put the core claim in the parent node and attach examples or quotes as child nodes prefixed with `[案例]` or `[金句]`.
  - Start SOP action nodes with concrete verbs.

### 4. Output a Pure Markdown File

- Merge all branches into a single clean `.md` file (e.g., `<book_title>_思维导图.md`) and present it to the user.
- Use strictly `#` headings and `-` bullet lists (plus `**bold**` only when needed). Avoid tables, code blocks, HTML tags, or `---` horizontal rules inside the output `.md`, as they break mind map parsers.

## Gotchas

- **Table-of-contents trap**: Chapter titles often obscure the real logic. Always re-group content by the target mind map purpose.
- **Front-heavy bias**: Long books summarized in one shot get detailed early chapters and vague endings. Always fix the Level 1-2 skeleton first, then fill chunk by chunk.
- **Wall-of-text nodes**: Long sentences ruin mind map readability. Split dense ideas into a short parent node plus crisp child bullets.
