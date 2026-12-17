#!/usr/bin/env python3
"""Install and verify third-party dependencies at skill setup time.

Run once after installing the skill:

    python scripts/setup_deps.py

Design goals (fixes the three setup pitfalls):
  1. Resolve the CURRENT interpreter via sys.executable, so `python -m pip`
     always installs into the same environment that will run the script.
  2. Fall back across package sources with a per-source timeout. PyPI official
     is first (fastest); Tsinghua is deliberately excluded because it returns
     "no matching distribution" for markitdown.
  3. Stream pip output directly (no pipe / no `tail`) so progress stays visible.
"""

import argparse
import importlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIREMENTS = HERE.parent / "requirements.txt"
SETUP_SCRIPT = Path(__file__).resolve()

# (label, index-url, timeout-seconds). Ordered by measured reliability.
SOURCES = [
    ("PyPI official", "https://pypi.org/simple", 180),
    ("Aliyun", "https://mirrors.aliyun.com/pypi/simple/", 90),
    ("Tencent", "https://mirrors.cloud.tencent.com/pypi/simple/", 90),
    ("Douban", "https://pypi.douban.com/simple/", 90),
]

# (import module name, pip distribution name)
# Optional explicit pre-install; at runtime scripts self-heal via ensure_deps.py.
MODULES = [
    ("markitdown", "markitdown"),
    ("PIL", "pillow"),
    ("pypdfium2", "pypdfium2"),
    ("reportlab", "reportlab"),
]


def show_interpreter() -> None:
    """Make it explicit which Python will be used."""
    print("=== book-to-mindmap dependency setup ===")
    print(f"Python executable : {sys.executable}")
    print(f"Python version    : {sys.version.split()[0]}")
    print(f"pip command       : \"{sys.executable}\" -m pip")
    print(f"requirements      : {REQUIREMENTS}")
    print()


def verify() -> list:
    """Import each module and report failures. Returns failed (module, reason) pairs."""
    failed = []
    for module, _dist in MODULES:
        try:
            mod = importlib.import_module(module)
            version = getattr(mod, "__version__", "unknown version")
            print(f"  [OK]      {module} ({version})")
        except Exception as exc:  # noqa: BLE001 - report any import problem
            print(f"  [MISSING] {module}: {exc}")
            failed.append((module, str(exc)))
    return failed


def fix_command() -> str:
    return (
        f'"{sys.executable}" -m pip install -r "{REQUIREMENTS}" '
        f"-i https://pypi.org/simple"
    )


def install_with_fallback() -> bool:
    if not REQUIREMENTS.exists():
        print(f"ERROR: requirements file not found: {REQUIREMENTS}")
        return False

    for label, url, timeout in SOURCES:
        print(f"\n>>> Source: {label}  ({url})  timeout={timeout}s")
        cmd = [
            sys.executable, "-m", "pip", "install",
            "-r", str(REQUIREMENTS),
            "--index-url", url,
            "--disable-pip-version-check",
            "--timeout", "15",
        ]
        try:
            # No capture_output / no pipe: pip progress is printed live.
            subprocess.run(cmd, check=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            print(f"!!! {label} timed out after {timeout}s. Trying next source.")
            continue
        except subprocess.CalledProcessError as exc:
            print(f"!!! {label} failed (exit {exc.returncode}). Trying next source.")
            continue
        else:
            print(f"<<< Installed via {label}.")
            return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Install and verify book-to-mindmap dependencies."
    )
    parser.add_argument(
        "--check", action="store_true",
        help="only verify dependencies, do not install (safe for startup checks)",
    )
    args = parser.parse_args()

    show_interpreter()

    if args.check:
        print("Verifying dependencies:")
        failed = verify()
        if failed:
            print("\nDependencies missing. Run one of:")
            print(f'  "{sys.executable}" "{SETUP_SCRIPT}"')
            print(f"  {fix_command()}")
            sys.exit(1)
        print("\nAll dependencies present. Ready to use.")
        return

    installed = install_with_fallback()
    print("\nVerifying dependencies:")
    failed = verify()
    if not installed or failed:
        print("\nSetup incomplete. Manual fix command:")
        print(f"  {fix_command()}")
        sys.exit(1)
    print("\nSetup complete. Ready to use.")


if __name__ == "__main__":
    main()
