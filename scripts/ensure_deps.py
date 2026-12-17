#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Runtime dependency self-healing for book-to-mindmap.

Goal: never crash with an ImportError because a dependency was not installed
at skill-install time. Any script can call ``ensure("pillow")`` / ``ensure_all()``
before importing a third-party module; if the module is missing, this module
installs it automatically (using the SAME Python interpreter that is running),
then verifies the import. Works for every Agent that runs the script, because
the logic lives in the skill, not in any particular agent.

Design:
  * Idempotent: a present module is a no-op.
  * Interpreter-safe: installs via ``sys.executable -m pip`` (the exact
    interpreter running the script), so nothing lands in the wrong env.
  * Multi-source fallback: PyPI official first, then CN mirrors.
  * Opt-out: set BOOK_TO_MINDMAP_NO_AUTO_INSTALL=1 to disable auto-install
    (useful for air-gapped or policy-controlled machines). Missing deps then
    raise a clear, actionable error instead of a raw ImportError.
"""

import importlib
import importlib.util
import os
import subprocess
import sys

# (import name, pip spec). Import name differs from distribution name for Pillow.
DEPS = {
    "markitdown": ("markitdown", "markitdown[pdf]>=0.1.0"),
    "pillow": ("PIL", "pillow>=10.0.0"),
    "pypdfium2": ("pypdfium2", "pypdfium2>=4.0.0"),
    "reportlab": ("reportlab", "reportlab>=4.0.0"),
}

SOURCES = [
    ("PyPI official", "https://pypi.org/simple", 180),
    ("Aliyun", "https://mirrors.aliyun.com/pypi/simple/", 90),
    ("Tencent", "https://mirrors.cloud.tencent.com/pypi/simple/", 90),
    ("Douban", "https://pypi.douban.com/simple/", 90),
]

_DISABLED = "BOOK_TO_MINDMAP_NO_AUTO_INSTALL"


def _log(msg):
    print(f"[deps] {msg}", file=sys.stderr)


def is_available(module):
    """True if `module` can be found/imported in the current interpreter."""
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def _pip_install(spec):
    """Install `spec` via multi-source fallback. Returns True on success."""
    for label, url, timeout in SOURCES:
        cmd = [
            sys.executable, "-m", "pip", "install", spec,
            "--index-url", url, "--disable-pip-version-check", "--timeout", "15",
        ]
        _log(f"installing {spec!r} via {label} ...")
        try:
            subprocess.run(
                cmd, check=True, timeout=timeout,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired:
            _log(f"  {label} timed out; trying next source")
            continue
        except subprocess.CalledProcessError:
            _log(f"  {label} failed; trying next source")
            continue
        else:
            _log(f"  installed via {label}")
            return True
    return False


def ensure(key):
    """Ensure one dependency is importable, installing it if needed.

    `key` is a key in DEPS ("markitdown" / "pillow" / "pypdfium2"), or an
    arbitrary (import_name, pip_spec) tuple. Returns the imported module.
    Raises RuntimeError if it cannot be made available.
    """
    if isinstance(key, tuple):
        module, spec = key
    else:
        if key not in DEPS:
            raise KeyError(f"unknown dependency key: {key!r}")
        module, spec = DEPS[key]

    if not is_available(module):
        if os.environ.get(_DISABLED) == "1":
            raise RuntimeError(
                f"dependency {spec!r} is missing and auto-install is disabled "
                f"({_DISABLED}=1). Install it with: "
                f'"{sys.executable}" -m pip install "{spec}"'
            )
        _log(f"{module!r} not found, auto-installing")
        if not _pip_install(spec):
            raise RuntimeError(
                f"could not auto-install {spec!r} from any source. "
                f'Install manually: "{sys.executable}" -m pip install "{spec}"'
            )
        importlib.invalidate_caches()

    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise RuntimeError(
            f"dependency {module!r} still not importable after install: {exc}"
        ) from exc


def ensure_all(keys=None):
    """Ensure several dependencies. `keys` defaults to all in DEPS."""
    keys = list(keys) if keys is not None else list(DEPS)
    for key in keys:
        ensure(key)


if __name__ == "__main__":
    args = sys.argv[1:]
    ensure_all(args or None)
    print("all dependencies ready:", ", ".join(args) if args else ", ".join(DEPS))
