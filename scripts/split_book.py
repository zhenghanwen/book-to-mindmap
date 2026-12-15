import argparse
import os
from markitdown import MarkItDown


def book_to_chunks(file_path: str, chunk_size: int = 15000, out_dir: str = "chunks") -> None:
    md = MarkItDown()
    result = md.convert(file_path)
    text = result.text_content or ""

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

    print(f"Converted '{file_path}' into {idx - 1} chunks in '{out_dir}/'.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convert a book to text chunks using markitdown.")
    parser.add_argument("file_path", help="Path to PDF, EPUB, DOCX, or TXT book file.")
    parser.add_argument("--chunk-size", type=int, default=15000, help="Max characters per chunk.")
    parser.add_argument("--out-dir", default="chunks", help="Output directory for chunks.")
    args = parser.parse_args()
    book_to_chunks(args.file_path, chunk_size=args.chunk_size, out_dir=args.out_dir)
