import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ensure_deps import ensure, is_available  # noqa: E402

# markitdown caps PDF input at 128 MiB (and also caps extracted characters).
# Stay a bit below that so big books go straight to the pypdfium2 fallback.
DEFAULT_MAX_MARKITDOWN_BYTES = 120 * 1024 * 1024


def check_dependency() -> None:
    """Self-healing: auto-install markitdown + pypdfium2 if missing, never crash."""
    ensure("markitdown")
    ensure("pypdfium2")


def _is_pdf(file_path: str) -> bool:
    return os.path.splitext(file_path)[1].lower() == ".pdf"


def _fmt_size(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.0f} MiB"
    if n >= 1024:
        return f"{n / 1024:.0f} KiB"
    return f"{n} bytes"


def _extract_with_pypdfium2(file_path: str) -> str:
    """Large-PDF fallback: pull text page by page with pypdfium2."""
    import pypdfium2 as pdfium  # noqa: E402

    with pdfium.PdfDocument(file_path) as doc:
        parts = []
        for i in range(len(doc)):
            page = doc[i]
            try:
                textpage = page.get_textpage()
                try:
                    text = textpage.get_text_range() or ""
                finally:
                    textpage.close()
            finally:
                page.close()
            parts.append(f"[P{i + 1}]\n{text}")
        return "\n\n".join(parts)


def extract_text(file_path: str, max_markitdown_bytes: int = DEFAULT_MAX_MARKITDOWN_BYTES) -> tuple[str, str]:
    """Return (text, extractor_name).

    PDFs above `max_markitdown_bytes` skip markitdown entirely; if markitdown
    still fails on a PDF (byte cap, character cap, parse error), fall back to
    pypdfium2 instead of hard-failing. Other formats keep markitdown's errors.
    """
    is_pdf = _is_pdf(file_path)
    size = os.path.getsize(file_path)
    reason = None
    if is_pdf and max_markitdown_bytes and size > max_markitdown_bytes:
        reason = (
            f"{size / (1024 * 1024):.1f} MB exceeds the markitdown threshold "
            f"({_fmt_size(max_markitdown_bytes)})"
        )
    if reason is None:
        from markitdown import MarkItDown  # noqa: E402

        try:
            text = MarkItDown().convert(file_path).text_content or ""
            return text, "markitdown"
        except Exception as exc:  # ResourceLimitExceeded, parse failures, ...
            if not is_pdf:
                raise
            reason = f"markitdown failed ({type(exc).__name__}: {exc})"

    print(f"[fallback] {reason}; extracting text with pypdfium2 ...", file=sys.stderr)
    return _extract_with_pypdfium2(file_path), "pypdfium2"


def book_to_chunks(
    file_path: str,
    chunk_size: int = 15000,
    out_dir: str = "chunks",
    max_markitdown_bytes: int = DEFAULT_MAX_MARKITDOWN_BYTES,
) -> None:
    check_dependency()

    text, extractor = extract_text(file_path, max_markitdown_bytes=max_markitdown_bytes)

    os.makedirs(out_dir, exist_ok=True)
    full_path = os.path.join(out_dir, "00_full_raw.md")
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(text)

    start, idx = 0, 1
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            newline_pos = text.rfind("\n", start, end)
            if newline_pos > start + chunk_size // 2:
                end = newline_pos
        chunk = text[start:end].strip()
        if chunk:
            chunk_path = os.path.join(out_dir, f"part_{idx:02d}.txt")
            with open(chunk_path, "w", encoding="utf-8") as f:
                f.write(chunk)
            idx += 1
        start = end

    print(f"Converted '{file_path}' into {idx - 1} chunks in '{out_dir}/' (extractor: {extractor}).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convert a book to text chunks using markitdown.")
    parser.add_argument("file_path", nargs="?", help="Path to PDF, EPUB, DOCX, or TXT book file.")
    parser.add_argument("--chunk-size", type=int, default=15000, help="Max characters per chunk.")
    parser.add_argument("--out-dir", default="chunks", help="Output directory for chunks.")
    parser.add_argument(
        "--max-markitdown-bytes",
        type=int,
        default=DEFAULT_MAX_MARKITDOWN_BYTES,
        help="PDFs larger than this skip markitdown and use pypdfium2 (default: 120 MiB; 0 disables).",
    )
    parser.add_argument("--check", action="store_true", help="Only check dependencies, then exit.")
    args = parser.parse_args()

    if args.check:
        check_dependency()
        print("OK: markitdown and pypdfium2 are available (auto-installed if missing).")
        sys.exit(0)

    if not args.file_path:
        parser.error("file_path is required unless --check is used")

    book_to_chunks(
        args.file_path,
        chunk_size=args.chunk_size,
        out_dir=args.out_dir,
        max_markitdown_bytes=args.max_markitdown_bytes,
    )
