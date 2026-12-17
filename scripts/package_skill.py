#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Package this skill into a WorkBuddy marketplace upload zip.

Validates the required SKILL.md frontmatter fields first, then produces
`dist/<name>.zip` whose single top-level folder is the skill directory
(WorkBuddy rejects archives with an extra nesting level).

Usage:
    python scripts/package_skill.py
"""

import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_MD = os.path.join(ROOT, "SKILL.md")
OUT_DIR = os.path.join(ROOT, "dist")

# Required by the WorkBuddy Open Platform skill spec.
REQUIRED = [
    "name", "display_name", "display_name_en", "description",
    "description_zh", "description_en", "version", "author",
]
OPTIONAL = ["examples_zh", "examples_en", "allowed-tools"]

# Files/dirs to include in the zip (SKILL.md is the entry point).
INCLUDE_FILES = ["SKILL.md", "README.md", "README-EN.md", "CHANGELOG.md", "requirements.txt", "LICENSE"]
INCLUDE_DIRS = ["scripts"]
EXCLUDE_PATTERNS = ("__pycache__", ".pyc", ".pyo")


def read_frontmatter(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        raise SystemExit("SKILL.md has no YAML frontmatter")
    fm = {}
    cur_key = None
    for line in m.group(1).splitlines():
        if re.match(r"^\s+-\s+", line) and cur_key:
            fm.setdefault(cur_key, []).append(line.split("-", 1)[1].strip().strip('"'))
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            cur_key = k
            fm[k] = v if v else []
    return fm


def validate(fm):
    missing = [k for k in REQUIRED if not fm.get(k)]
    if missing:
        raise SystemExit(f"SKILL.md frontmatter missing required fields: {', '.join(missing)}")
    zh = fm.get("examples_zh") or []
    en = fm.get("examples_en") or []
    if zh and en and len(zh) != len(en):
        print("WARN: examples_zh and examples_en counts differ "
              f"({len(zh)} vs {len(en)}); the platform expects them aligned", file=sys.stderr)
    print("frontmatter OK:", ", ".join(f"{k}={fm[k]!r}" if not isinstance(fm[k], list) else f"{k}=[{len(fm[k])}]"
                                         for k in REQUIRED + OPTIONAL if k in fm))


def collect():
    items = []
    for f in INCLUDE_FILES:
        p = os.path.join(ROOT, f)
        if os.path.isfile(p):
            items.append((p, f))
    for d in INCLUDE_DIRS:
        base = os.path.join(ROOT, d)
        for dp, _, fns in os.walk(base):
            if any(x in dp for x in EXCLUDE_PATTERNS):
                continue
            for fn in fns:
                if fn.endswith(EXCLUDE_PATTERNS):
                    continue
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, ROOT).replace("\\", "/")
                items.append((p, rel))
    return items


def main():
    fm = read_frontmatter(SKILL_MD)
    validate(fm)
    name = fm["name"]
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f"{name}.zip")
    items = collect()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, rel in items:
            zf.write(path, f"{name}/{rel}")
    print(f"\nWrote {out}")
    print(f"  {len(items)} files, top-level folder: {name}/")
    for _, rel in items:
        print(f"    {name}/{rel}")


if __name__ == "__main__":
    main()
