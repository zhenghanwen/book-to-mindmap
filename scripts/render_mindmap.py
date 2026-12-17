#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render a markmap-style Markdown mind map into PNG / SVG / PDF with XMind-like styling.

PNG  : raster image (Pillow). Sharp at native resolution, blurs when scaled.
SVG  : TRUE vector (path/text/rect). Scales infinitely without blur; text stays
       selectable; no font embedding needed (uses system CJK font stack).
PDF  : TRUE vector (reportlab). Connectors are PDF path operators and glyphs are
       PDF text objects with an embedded CJK font subset — selectable, searchable
       and infinitely sharp at any zoom (no more blurry raster PDFs).

The style is intentionally fixed to the "XMind classic" look that was validated
against a reference image:

  * Level 1 (central topic): white rounded box, blue border, blue "+" badge.
  * Level 2 (main branches): low-saturation solid colour + white text.
  * Level 3 (children): pale tint background + dark text.
  * Level 4+ (leaves): no background, only a thin connector and text.

Design rules baked in (from XMind's official guidance):
  * Colour encodes branch membership only (one hue per main branch, all its
    descendants share that hue); low saturation, consistent lightness.
  * Visual weight balance: branches are split left/right by subtree weight,
    not by count.
  * Smooth Bezier curves, with connectors getting thinner and fainter per level.
  * Whitespace rhythm: tight within a group, generous between groups.

Usage
-----
    # single file -> png
    python render_mindmap.py book.md --format png --out-dir out

    # MULTIPLE formats at once (space- or comma-separated)
    python render_mindmap.py book.md --format md png --out-dir out
    python render_mindmap.py chapters/ --format md,png,pdf --out-dir out --merge

    # everything: md + png + pdf + one merged book pdf
    python render_mindmap.py chapters/ --format all --out-dir out --merge

Formats (multi-select)
----------------------
    --format accepts one or more of: md, png, svg, pdf, all
    Space-separated (--format md png) and comma-separated (--format md,png) both work.
    'all' is shorthand for md + png + svg + pdf.
    md   : copy/normalise the markdown (no rendering)
    png  : one high-resolution RASTER PNG per markdown file
    svg  : one TRUE-VECTOR SVG per markdown file (infinite zoom, no blur)
    pdf  : one single-page TRUE-VECTOR PDF per markdown file (paths + text objects)
    With --merge: all rendered pages are also combined into one vector book PDF.
"""

import argparse
import glob
import math
import os
import re
import subprocess
import sys

# Self-healing dependency: auto-install Pillow if missing (never crash on import).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ensure_deps import ensure  # noqa: E402

ensure("pillow")
from PIL import Image, ImageDraw, ImageFont  # noqa: E402


# ---------------------------------------------------------------------------
# Style tokens (low-saturation, consistent-lightness rainbow)
# ---------------------------------------------------------------------------
PALETTE = [
    ("#C9655C", "#F6E5E2"),  # red
    ("#D18E58", "#F8EBDF"),  # orange
    ("#C3A44C", "#F4EED9"),  # yellow
    ("#79A275", "#E7EFE5"),  # green
    ("#5A98A6", "#DFECF0"),  # teal
    ("#6886BA", "#E5EBF6"),  # blue
    ("#9476B2", "#EFE8F5"),  # purple
]
CENTER = "#5B86C4"
LINE_WIDTH = {1: 3.0, 2: 1.7, 3: 0.9, 4: 0.7}
LINE_OPACITY = {1: 0.95, 2: 0.50, 3: 0.42}
GROUP_GAP = 34   # between main branches (pull apart)
NODE_GAP = 7     # within one group (pull together)


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _blend_white(rgb, opacity):
    """Composite a colour over white by `opacity` -> opaque RGB."""
    r, g, b = rgb
    return tuple(int(255 * (1 - opacity) + c * opacity) for c in (r, g, b))


# ---------------------------------------------------------------------------
# Font discovery (cross-platform, prefers a CJK font)
# ---------------------------------------------------------------------------
_FONT_CACHE = {}
_FONT_OVERRIDE = None  # --font / BOOK_TO_MINDMAP_FONT, set in main()
_CJK_PROBE = "中文导图"
# On-demand fallback CJK font (Noto Sans SC, SIL OFL 1.1, TrueType outlines so
# reportlab can embed it). NOT bundled in the skill package (the zip must stay
# tiny): downloaded lazily into the per-user cache only when no local CJK font
# is usable, then reused on subsequent runs.
_FALLBACK_FONT_NAME = "NotoSansSC-Regular.ttf"
_FONT_CSS_URL = ("https://fonts.googleapis.com/css2?"
                 "family=Noto+Sans+SC:wght@400&display=swap")
_FONT_FALLBACK_URLS = (
    "https://fonts.gstatic.com/s/notosanssc/v37/"
    "k3kCo84MPvpLmixcA63oeAL7Iqp5IZJF9bmaG9_FnYxNbPzS5HE.ttf",
)
_FONT_MIN_BYTES = 1_000_000  # reject empty / HTML / truncated responses
_FONT_DOWNLOAD_FAILED = False
# File-name hints for CJK fonts found by scanning font directories. Needed on
# cloud/CI machines where fonts live in non-standard paths (the old hard-coded
# list missed them and the PDF silently fell back to Helvetica -> tofu boxes).
_CJK_NAME_HINTS = (
    "msyh", "simhei", "simsun", "deng", "pingfang", "hiragino", "heiti",
    "songti", "stxihei", "stsong", "stkaiti", "arial unicode",
    "notosanscjk", "notosanssc", "notoserifcjk", "sourcehansans",
    "sourcehanserif", "wqy", "wenquanyi", "droidsansfallback", "arphic",
    "uming", "ukai", "sarasa",
)


def _platform_font_dirs():
    dirs = []
    if sys.platform == "win32":
        dirs.append(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
        local = os.environ.get("LOCALAPPDATA")
        if local:
            dirs.append(os.path.join(local, "Microsoft", "Windows", "Fonts"))
    elif sys.platform == "darwin":
        dirs += ["/System/Library/Fonts", "/System/Library/Fonts/Supplemental",
                 "/Library/Fonts", os.path.expanduser("~/Library/Fonts")]
        # macOS 15+ ships downloadable fonts (PingFang etc.) as assets here
        # instead of /System/Library/Fonts.
        for ad in sorted(glob.glob("/System/Library/AssetsV2/com_apple_MobileAsset_Font*")):
            if os.path.isdir(ad):
                dirs.append(ad)
    else:
        dirs += ["/usr/share/fonts", "/usr/local/share/fonts",
                 os.path.expanduser("~/.fonts"),
                 os.path.expanduser("~/.local/share/fonts")]
    out, seen = [], set()
    for d in dirs:
        d = os.path.abspath(d)
        if d not in seen and os.path.isdir(d):
            seen.add(d)
            out.append(d)
    return out


def _candidate_font_paths(bold=False):
    """Existing CJK font files, most preferred first.

    Order: explicit override (--font / BOOK_TO_MINDMAP_FONT) -> well-known
    platform paths -> recursive scan of system/user font dirs for CJK-named
    files -> fontconfig's best Chinese match on Linux -> the on-demand font
    already sitting in the user cache (download is triggered separately by
    download_fallback_font() when nothing local is usable).
    """
    cands = []
    override = _FONT_OVERRIDE or os.environ.get("BOOK_TO_MINDMAP_FONT")
    if override:
        cands.append(os.path.expanduser(override))
    if sys.platform == "win32":
        names = ["msyhbd.ttc", "msyh.ttc"] if bold else ["msyh.ttc", "msyhbd.ttc"]
        names += ["simhei.ttf", "simsun.ttc", "Deng.ttf"]
        for d in _platform_font_dirs():
            for n in names:
                cands.append(os.path.join(d, n))
    elif sys.platform == "darwin":
        # PingFang.ttc / STHeiti*.ttc are CFF-outline collections: fine for PNG
        # (Pillow/FreeType) and SVG (system font stack), but reportlab cannot
        # embed CFF -> PDF skips them via _load_pdf_cjk_font() and uses the
        # TrueType Songti / Arial Unicode instead.
        cands += ["/System/Library/Fonts/PingFang.ttc",
                  "/System/Library/Fonts/STHeiti Medium.ttc",
                  "/System/Library/Fonts/STHeiti Light.ttc",
                  "/System/Library/Fonts/Hiragino Sans GB.ttc",
                  "/System/Library/Fonts/Supplemental/Songti.ttc",
                  "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
                  "/Library/Fonts/Arial Unicode.ttf"]
    else:
        cands += ["/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
                  "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
                  "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
                  "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                  "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
                  "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
                  "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc"]
    for d in _platform_font_dirs():
        try:
            for root, _dirs, files in os.walk(d):
                for fn in sorted(files):
                    low = fn.lower()
                    if low.endswith((".ttf", ".ttc", ".otf")) and any(
                            h in low for h in _CJK_NAME_HINTS):
                        cands.append(os.path.join(root, fn))
        except OSError:
            continue
    if sys.platform not in ("win32", "darwin"):
        try:
            r = subprocess.run(["fc-match", "-f", "%{file}\n", "sans:lang=zh-cn"],
                               capture_output=True, text=True, timeout=5)
            if r.returncode == 0:
                cands += [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
        except Exception:
            pass
    cached = _cached_font_path()
    if cached:
        cands.append(cached)
    out, seen = [], set()
    for p in cands:
        ap = os.path.abspath(p)
        if ap not in seen and os.path.isfile(ap):
            seen.add(ap)
            out.append(ap)
    return out


def _font_cache_dir():
    """Per-user cache directory for the on-demand fallback font."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "book-to-mindmap", "fonts")
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~/Library/Caches"),
                            "book-to-mindmap", "fonts")
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "book-to-mindmap", "fonts")


def _cached_font_path():
    p = os.path.join(_font_cache_dir(), _FALLBACK_FONT_NAME)
    return p if os.path.isfile(p) else None


def _resolve_font_url():
    """Ask Google Fonts CSS for the current TTF URL of Noto Sans SC Regular.

    The gstatic URL contains a version number that changes over time, so we
    resolve it dynamically (with a known static URL as fallback below).
    """
    import urllib.request
    req = urllib.request.Request(_FONT_CSS_URL,
                                 headers={"User-Agent": "Python-urllib/3.13"})
    with urllib.request.urlopen(req, timeout=15) as r:
        css = r.read().decode("utf-8", "ignore")
    m = re.search(r"url\((https://[^)]+\.ttf)\)\s*format\(['\"]truetype['\"]\)", css)
    return m.group(1) if m else None


def download_fallback_font(timeout=90):
    """Return the cached fallback CJK font, downloading it on demand if missing.

    Returns None if downloads are disabled (`BOOK_TO_MINDMAP_NO_DOWNLOAD=1`) or
    all sources fail; callers then continue with their own default font.
    """
    global _FONT_DOWNLOAD_FAILED
    cached = _cached_font_path()
    if cached:
        return cached
    if _FONT_DOWNLOAD_FAILED or os.environ.get("BOOK_TO_MINDMAP_NO_DOWNLOAD"):
        return None
    import urllib.request
    urls = []
    try:
        u = _resolve_font_url()
        if u:
            urls.append(u)
    except Exception:
        pass
    for u in _FONT_FALLBACK_URLS:
        if u not in urls:
            urls.append(u)
    print("Font: no usable local CJK font; downloading %s (SIL OFL 1.1, ~10 MB)..."
          % _FALLBACK_FONT_NAME, file=sys.stderr)
    for url in urls:
        tmp = None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            if len(data) < _FONT_MIN_BYTES or data[:4] not in (
                    b"\x00\x01\x00\x00", b"true", b"ttcf"):
                raise ValueError("response is not a TTF font (%d bytes)" % len(data))
            dst_dir = _font_cache_dir()
            os.makedirs(dst_dir, exist_ok=True)
            dst = os.path.join(dst_dir, _FALLBACK_FONT_NAME)
            tmp = dst + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            ImageFont.truetype(tmp, 16)  # smoke-test: make sure FreeType can parse it
            os.replace(tmp, dst)
            print("Font: cached at %s" % dst, file=sys.stderr)
            return dst
        except Exception as exc:
            if tmp and os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            print("Font: download failed from %s: %s" % (url, exc), file=sys.stderr)
            continue
    _FONT_DOWNLOAD_FAILED = True
    print("Font: all download sources failed; using default font instead.",
          file=sys.stderr)
    return None


def load_font(size, bold=False, path=None):
    """Resolve a font for Pillow: explicit `path` first, then auto-discovery,
    then Pillow's built-in default as the very last resort."""
    key = (int(size), bold, path)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    paths = []
    if path:
        paths.append(path)
    paths += [p for p in _candidate_font_paths(bold) if p != path]
    for cand in paths:
        try:
            f = ImageFont.truetype(cand, int(size))
            _FONT_CACHE[key] = f
            return f
        except Exception:
            continue
    dl = download_fallback_font()
    if dl:
        try:
            f = ImageFont.truetype(dl, int(size))
            _FONT_CACHE[key] = f
            return f
        except Exception:
            pass
    f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def text_w(draw, text, font):
    try:
        b = draw.textbbox((0, 0), text, font=font)
        return b[2] - b[0]
    except Exception:
        return len(text) * font.size


# ---------------------------------------------------------------------------
# Markdown parsing
# ---------------------------------------------------------------------------
def parse_md(path):
    root = {"t": "", "c": []}
    stack = [(-1, root)]
    heading_key = 0  # key of the most recent non-root heading
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.rstrip("\n")
            stripped = s.strip()
            if not stripped:
                continue
            # Headings: '#' is the root, '##'..'######' become branches.
            if stripped.startswith("#"):
                level = len(stripped) - len(stripped.lstrip("#"))
                text = stripped[level:].strip().replace("**", "")
                if level == 1 and not root["t"]:
                    root["t"] = text
                    heading_key = 0
                    continue
                node = {"t": text, "c": []}
                key = level * 1000
                while len(stack) > 1 and stack[-1][0] >= key:
                    stack.pop()
                stack[-1][1]["c"].append(node)
                stack.append((key, node))
                heading_key = key
            elif stripped.startswith("- "):
                ind = len(s) - len(s.lstrip())
                node = {"t": stripped[2:].strip().replace("**", ""), "c": []}
                key = heading_key + ind + 1
                while len(stack) > 1 and stack[-1][0] >= key:
                    stack.pop()
                stack[-1][1]["c"].append(node)
                stack.append((key, node))
    if not root["t"]:
        root["t"] = os.path.splitext(os.path.basename(path))[0]
    return root


def _child_gap(d):
    """Vertical gap between the children of a node at depth d.

    One rule used by BOTH sub_h (space reservation) and place (drawing),
    otherwise the drawn tree is taller/shorter than the computed canvas.
    """
    return GROUP_GAP if d <= 1 else NODE_GAP


def _node_h(d):
    return {1: 42, 2: 30, 3: 26}.get(d, 24)


def sub_h(node, d):
    base = _node_h(d)
    if node["c"]:
        gap = _child_gap(d)
        total = sum(sub_h(c, d + 1) for c in node["c"]) + gap * (len(node["c"]) - 1)
        return max(base, total)
    return base


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
def layout(root, scale=1.0, font_path=None):
    tops = root["c"]
    # Rule 1: split by subtree weight (height), greedily balance both sides.
    weighted = sorted([(sub_h(t, 1), i, t) for i, t in enumerate(tops)],
                      key=lambda x: -x[0])
    L, R, lh, rh = [], [], 0, 0
    for h, i, t in weighted:
        if lh <= rh:
            L.append((i, t)); lh += h + GROUP_GAP
        else:
            R.append((i, t)); rh += h + GROUP_GAP
    L.sort()
    R.sort()

    V = int(max(lh, rh) + 220)
    V = max(V, 680)
    CX, CY = 2000.0, V / 2.0
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    # Root box must fit the title: size it from the measured title width
    # (a fixed 260px box made long book titles spill over the border and
    # collide with the "+" badge / first branch). +88 leaves room on both
    # sides for the badge.
    rfont = load_font(20 * scale, bold=True, path=font_path)
    RW = max(260, int(text_w(probe, root["t"], rfont) / max(scale, 1e-6) + 88))
    RH = 66
    nodes, edges = [], []

    def place(node, d, side, edge_x, yc, ci, parent):
        fs = {1: 16, 2: 13, 3: 12}.get(d, 12)
        hgt = _node_h(d)
        font = load_font(fs * scale, bold=(d == 1), path=font_path)
        w = int(text_w(probe, node["t"], font) / scale + 32)
        wdt = w
        x = edge_x if side == "R" else edge_x - wdt
        idx = len(nodes)
        nodes.append({"x": x, "y": yc - hgt / 2, "w": wdt, "h": hgt,
                      "t": node["t"], "d": d, "ci": ci, "side": side, "fs": fs})
        edges.append((parent, idx, side))
        kids = node["c"]
        if kids:
            gap = _child_gap(d)
            total = sum(sub_h(k, d + 1) for k in kids) + gap * (len(kids) - 1)
            ky = yc - total / 2
            cedge = x + wdt + 62 if side == "R" else x - 62
            for k in kids:
                kh = sub_h(k, d + 1)
                place(k, d + 1, side, cedge, ky + kh / 2, ci, idx)
                ky += kh + gap

    ly = CY - lh / 2
    for i, t in L:
        th = sub_h(t, 1)
        place(t, 1, "L", CX - RW / 2 - 110, ly + th / 2, i, -1)
        ly += th + GROUP_GAP
    ry = CY - rh / 2
    for i, t in R:
        th = sub_h(t, 1)
        place(t, 1, "R", CX + RW / 2 + 110, ry + th / 2, i, -1)
        ry += th + GROUP_GAP

    PAD = 64
    xs = [n["x"] for n in nodes] + [CX - RW / 2]
    xe = [n["x"] + n["w"] for n in nodes] + [CX + RW / 2]
    ys = [n["y"] for n in nodes] + [CY - RH / 2]
    ye = [n["y"] + n["h"] for n in nodes] + [CY + RH / 2]
    dx, dy = PAD - min(xs), PAD - min(ys)
    W = int(max(xe) - min(xs) + 2 * PAD)
    H = int(max(ye) - min(ys) + 2 * PAD)
    CX += dx; CY += dy
    for n in nodes:
        n["x"] += dx; n["y"] += dy

    return {"nodes": nodes, "edges": edges, "CX": CX, "CY": CY,
            "W": W, "H": H, "RW": RW, "RH": RH, "title": root["t"]}


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------
def _bezier(p0, p1, p2, p3, steps=28):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def render(root, scale=2.0):
    L = layout(root, scale)
    W, H = int(L["W"] * scale), int(L["H"] * scale)
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    # NOTE: keep *logical* coordinates here; P() applies `scale` once.
    # (Previously CX/CY/RW/RH were pre-multiplied by scale here and then
    #  multiplied AGAIN inside P() for root edges, pushing every branch
    #  connector's start point off-canvas -> huge arcs across the map.)
    CX, CY = L["CX"], L["CY"]
    RW, RH = L["RW"], L["RH"]

    def P(x, y):
        return (x * scale, y * scale)

    # Rule 2: smooth curves, thinner + fainter by level.
    for pi, ci_i, side in L["edges"]:
        c = L["nodes"][ci_i]
        dpt = c["d"]
        col = _hex(PALETTE[c["ci"] % len(PALETTE)][0])
        op = LINE_OPACITY.get(dpt, 0.38)
        colour = _blend_white(col, op)
        sw = max(1, int(LINE_WIDTH.get(dpt, 0.7) * scale))
        if pi == -1:
            x1 = CX + RW / 2 if side == "R" else CX - RW / 2
            y1 = CY
        else:
            par = L["nodes"][pi]
            x1 = par["x"] + par["w"] if side == "R" else par["x"]
            y1 = par["y"] + par["h"] / 2
        x2 = c["x"] if side == "R" else c["x"] + c["w"]
        y2 = c["y"] + c["h"] / 2
        dx2 = max(30, abs(x2 - x1) * 0.58)
        c1 = (x1 + dx2, y1) if side == "R" else (x1 - dx2, y1)
        c2 = (x2 - dx2, y2) if side == "R" else (x2 + dx2, y2)
        pts = _bezier(P(x1, y1), P(*c1), P(*c2), P(x2, y2))
        d.line(pts, fill=colour, width=sw, joint="curve")

    # Nodes: solid / pale / none by depth.
    for n in L["nodes"]:
        dpt, ci = n["d"], n["ci"]
        fs = n["fs"]
        font = load_font(fs * scale, bold=(dpt == 1))
        x0, y0 = n["x"] * scale, n["y"] * scale
        x1, y1 = (n["x"] + n["w"]) * scale, (n["y"] + n["h"]) * scale
        cy = (y0 + y1) / 2
        if dpt == 1:
            fill = _hex(PALETTE[ci % len(PALETTE)][0])
            d.rounded_rectangle([x0, y0, x1, y1], radius=9 * scale, fill=fill)
            d.text(((x0 + x1) / 2, cy), n["t"], font=font, fill=(255, 255, 255), anchor="mm")
        elif dpt == 2:
            fill = _hex(PALETTE[ci % len(PALETTE)][1])
            d.rounded_rectangle([x0, y0, x1, y1], radius=7 * scale, fill=fill)
            d.text(((x0 + x1) / 2, cy), n["t"], font=font, fill=(55, 66, 76), anchor="mm")
        else:
            tc = (91, 103, 115)
            if n["side"] == "R":
                d.text((x0 + 6 * scale, cy), n["t"], font=font, fill=tc, anchor="lm")
            else:
                d.text((x1 - 6 * scale, cy), n["t"], font=font, fill=tc, anchor="rm")

    # Central topic: white box, blue border, blue "+" badge.
    cx, cy = CX * scale, CY * scale
    rw, rh = RW * scale, RH * scale
    d.rounded_rectangle([cx - rw / 2, cy - rh / 2, cx + rw / 2, cy + rh / 2],
                        radius=12 * scale, fill=(255, 255, 255),
                        outline=_hex(CENTER), width=max(2, int(2.5 * scale)))
    r = 12 * scale
    d.ellipse([cx - rw / 2 - r, cy - r, cx - rw / 2 + r, cy + r], fill=_hex(CENTER))
    d.text((cx - rw / 2, cy), "+", font=load_font(14 * scale), fill=(255, 255, 255), anchor="mm")
    d.text((cx, cy), L["title"], font=load_font(20 * scale, bold=True),
           fill=_hex(CENTER), anchor="mm")
    return img


# ---------------------------------------------------------------------------
# Vector geometry (shared by SVG and PDF) — logical coordinates, no scale.
# ---------------------------------------------------------------------------
def _rgb_hex(rgb):
    return "#%02X%02X%02X" % tuple(int(v) for v in rgb)


def edge_geometry(L):
    """Return every connector as a cubic bezier in logical coordinates.

    Mirrors the PNG renderer's geometry so all backends look identical.
    Colour is pre-blended over white (same as PNG) so no alpha support is
    required in SVG/PDF viewers.
    """
    CX, CY = L["CX"], L["CY"]
    RW = L["RW"]
    out = []
    for pi, ci_i, side in L["edges"]:
        c = L["nodes"][ci_i]
        d = c["d"]
        col = _hex(PALETTE[c["ci"] % len(PALETTE)][0])
        colour = _blend_white(col, LINE_OPACITY.get(d, 0.38))
        sw = LINE_WIDTH.get(d, 0.7)
        if pi == -1:
            x1 = CX + RW / 2 if side == "R" else CX - RW / 2
            y1 = CY
        else:
            par = L["nodes"][pi]
            x1 = par["x"] + par["w"] if side == "R" else par["x"]
            y1 = par["y"] + par["h"] / 2
        x2 = c["x"] if side == "R" else c["x"] + c["w"]
        y2 = c["y"] + c["h"] / 2
        dx2 = max(30, abs(x2 - x1) * 0.58)
        c1 = (x1 + dx2, y1) if side == "R" else (x1 - dx2, y1)
        c2 = (x2 - dx2, y2) if side == "R" else (x2 + dx2, y2)
        out.append({"p0": (x1, y1), "c1": c1, "c2": c2, "p3": (x2, y2),
                    "colour": colour, "sw": sw, "d": d, "side": side})
    return out


# ---------------------------------------------------------------------------
# TRUE-VECTOR SVG backend (viewBox in logical coords -> infinite zoom)
# ---------------------------------------------------------------------------
def render_svg(root):
    from xml.sax.saxutils import escape

    L = layout(root, scale=1.0)
    W, H = L["W"], L["H"]
    CX, CY, RW, RH = L["CX"], L["CY"], L["RW"], L["RH"]
    fam = "Microsoft YaHei, SimHei, PingFang SC, Noto Sans CJK SC, sans-serif"
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}">',
        f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>',
        f'<g font-family="{fam}">',
    ]
    for e in edge_geometry(L):
        p0, c1, c2, p3 = e["p0"], e["c1"], e["c2"], e["p3"]
        s.append(
            f'<path d="M{p0[0]:.1f},{p0[1]:.1f} '
            f'C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p3[0]:.1f},{p3[1]:.1f}" '
            f'fill="none" stroke="{_rgb_hex(e["colour"])}" '
            f'stroke-width="{e["sw"]:.2f}" stroke-linecap="round"/>'
        )
    for n in L["nodes"]:
        d, ci = n["d"], n["ci"]
        fs = n["fs"]
        x0, y0 = n["x"], n["y"]
        x1, y1 = n["x"] + n["w"], n["y"] + n["h"]
        cy = (y0 + y1) / 2
        txt = escape(n["t"])
        if d == 1:
            fill = PALETTE[ci % len(PALETTE)][0]
            s.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{n["w"]:.1f}" '
                     f'height="{n["h"]:.1f}" rx="9" fill="{fill}"/>')
            s.append(f'<text x="{(x0+x1)/2:.1f}" y="{cy:.1f}" fill="#FFFFFF" '
                     f'font-size="{fs}" font-weight="600" text-anchor="middle" '
                     f'dominant-baseline="central">{txt}</text>')
        elif d == 2:
            fill = PALETTE[ci % len(PALETTE)][1]
            s.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{n["w"]:.1f}" '
                     f'height="{n["h"]:.1f}" rx="7" fill="{fill}"/>')
            s.append(f'<text x="{(x0+x1)/2:.1f}" y="{cy:.1f}" fill="#37424C" '
                     f'font-size="{fs}" text-anchor="middle" '
                     f'dominant-baseline="central">{txt}</text>')
        else:
            anchor = "start" if n["side"] == "R" else "end"
            tx = x0 + 6 if n["side"] == "R" else x1 - 6
            s.append(f'<text x="{tx:.1f}" y="{cy:.1f}" fill="#5B6773" '
                     f'font-size="{fs}" text-anchor="{anchor}" '
                     f'dominant-baseline="central">{txt}</text>')
    s.append(f'<rect x="{CX-RW/2:.1f}" y="{CY-RH/2:.1f}" width="{RW:.1f}" '
             f'height="{RH:.1f}" rx="12" fill="#FFFFFF" stroke="{CENTER}" '
             f'stroke-width="2.5"/>')
    s.append(f'<circle cx="{CX-RW/2:.1f}" cy="{CY:.1f}" r="12" fill="{CENTER}"/>')
    s.append(f'<text x="{CX-RW/2:.1f}" y="{CY:.1f}" fill="#FFFFFF" '
             f'font-size="14" text-anchor="middle" dominant-baseline="central">+</text>')
    s.append(f'<text x="{CX:.1f}" y="{CY:.1f}" fill="{CENTER}" '
             f'font-size="20" font-weight="600" text-anchor="middle" '
             f'dominant-baseline="central">{escape(L["title"])}</text>')
    s.append('</g></svg>')
    return "\n".join(s)


def save_svg(root, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write(render_svg(root))


# ---------------------------------------------------------------------------
# TRUE-VECTOR PDF backend (reportlab: path operators + text objects).
# Glyphs use an embedded CJK font subset -> selectable, searchable, infinitely
# sharp. No raster image is placed on the page.
# ---------------------------------------------------------------------------
_PDF_STATE = {}


def check_dependencies():
    """Preflight: ensure the render-stage dependencies are importable.

    PNG/SVG need pillow (already ensured at import time); vector PDF needs
    reportlab. Auto-installs anything missing — never raises on a missing dep.
    """
    ensure("pillow")
    ensure("reportlab")
    print("OK: pillow and reportlab are available (auto-installed if missing).")


def _load_pdf_cjk_font(path):
    """Return a reportlab TTFont for `path` if it has TrueType outlines + CJK glyphs.

    reportlab can only embed TrueType outlines (not CFF/OTF), and a font
    without Chinese glyphs would still render tofu — so both are rejected here.
    """
    from reportlab.pdfbase.ttfonts import TTFont
    try:
        font = TTFont("MindCJK", path)
    except Exception:
        return None
    cmap = getattr(font.face, "charToGlyph", {})
    if not all(ord(ch) in cmap for ch in _CJK_PROBE):
        return None
    return font


def _pdf_setup():
    if _PDF_STATE.get("ready"):
        return _PDF_STATE
    ensure("reportlab")
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    fontname = None
    fontpath = None
    for p in _candidate_font_paths():
        font = _load_pdf_cjk_font(p)
        if font is None:
            continue
        try:
            pdfmetrics.registerFont(font)
        except Exception:
            continue
        fontname = "MindCJK"
        fontpath = p
        break
    if fontname is None:
        # Nothing local is embeddable -> try the on-demand downloaded font
        # (Noto Sans SC, TrueType) before falling back to the non-embedded CID.
        dl = download_fallback_font()
        if dl:
            font = _load_pdf_cjk_font(dl)
            if font is not None:
                try:
                    pdfmetrics.registerFont(font)
                    fontname = "MindCJK"
                    fontpath = dl
                except Exception:
                    pass
    if fontname is None:
        # Last resort: non-embedded CID font. Works in Acrobat / CJK systems but
        # is not guaranteed by every viewer, so say so loudly instead of
        # pretending everything is fine. NOTE: UnicodeCIDFont lives in
        # reportlab.pdfbase.cidfonts, NOT pdfmetrics (the old
        # `pdfmetrics.UnicodeCIDFont` call always raised AttributeError and was
        # swallowed, so this fallback never actually ran).
        try:
            from reportlab.pdfbase.cidfonts import UnicodeCIDFont
            pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
            fontname = "STSong-Light"
            print("WARNING: no embeddable CJK TrueType font found; using non-embedded "
                  "STSong-Light. Text may show as boxes in some viewers. Install a CJK "
                  "font (e.g. `apt install fonts-wqy-zenhei`) or set "
                  "BOOK_TO_MINDMAP_FONT / --font to a .ttf/.ttc file.", file=sys.stderr)
        except Exception:
            pass
    if fontname is None:
        raise RuntimeError(
            "No usable CJK font found for vector PDF. Install a TrueType CJK font "
            "(Windows: SimHei/Microsoft YaHei; macOS: PingFang; Linux: fonts-wqy-zenhei), "
            "or point BOOK_TO_MINDMAP_FONT / --font at a .ttf/.ttc file. "
            "Refusing to emit a PDF whose text would render as boxes.")
    _PDF_STATE.update(ready=True, canvas=canvas, pdfmetrics=pdfmetrics,
                      fontname=fontname, fontpath=fontpath)
    return _PDF_STATE


def _draw_map_pdf(c, L, ox, oy_bottom, fontname):
    """Draw one map at offset (ox, oy_bottom) on a reportlab canvas.

    Logical coords have origin top-left; PDF has origin bottom-left, so a point
    (x, y) on a page of height LH maps to (ox + x, oy_bottom + (LH - y)).
    """
    LH = L["H"]
    CX, CY, RW, RH = L["CX"], L["CY"], L["RW"], L["RH"]

    def Y(y):
        return oy_bottom + (LH - y)

    def rgb(colour):
        return tuple(v / 255.0 for v in colour)

    for e in edge_geometry(L):
        p0, c1, c2, p3 = e["p0"], e["c1"], e["c2"], e["p3"]
        c.setStrokeColorRGB(*rgb(e["colour"]))
        c.setLineWidth(e["sw"])
        path = c.beginPath()
        path.moveTo(ox + p0[0], Y(p0[1]))
        path.curveTo(ox + c1[0], Y(c1[1]), ox + c2[0], Y(c2[1]),
                     ox + p3[0], Y(p3[1]))
        c.drawPath(path, stroke=1, fill=0)

    for n in L["nodes"]:
        d, ci = n["d"], n["ci"]
        fs = n["fs"]
        x0, y0 = n["x"], n["y"]
        x1, y1 = n["x"] + n["w"], n["y"] + n["h"]
        cy = (y0 + y1) / 2
        baseline = Y(cy) - fs * 0.35
        c.setFont(fontname, fs)
        if d == 1:
            c.setFillColorRGB(*rgb(_hex(PALETTE[ci % len(PALETTE)][0])))
            c.roundRect(ox + x0, Y(y1), n["w"], n["h"], 9, stroke=0, fill=1)
            c.setFillColorRGB(1, 1, 1)
            c.drawCentredString(ox + (x0 + x1) / 2, baseline, n["t"])
        elif d == 2:
            c.setFillColorRGB(*rgb(_hex(PALETTE[ci % len(PALETTE)][1])))
            c.roundRect(ox + x0, Y(y1), n["w"], n["h"], 7, stroke=0, fill=1)
            c.setFillColorRGB(55 / 255.0, 66 / 255.0, 76 / 255.0)
            c.drawCentredString(ox + (x0 + x1) / 2, baseline, n["t"])
        else:
            c.setFillColorRGB(91 / 255.0, 103 / 255.0, 115 / 255.0)
            if n["side"] == "R":
                c.drawString(ox + x0 + 6, baseline, n["t"])
            else:
                c.drawRightString(ox + x1 - 6, baseline, n["t"])

    c.setFillColorRGB(1, 1, 1)
    c.setStrokeColorRGB(*rgb(_hex(CENTER)))
    c.setLineWidth(2.5)
    c.roundRect(ox + CX - RW / 2, Y(CY + RH / 2), RW, RH, 12, stroke=1, fill=1)
    c.setFillColorRGB(*rgb(_hex(CENTER)))
    c.circle(ox + CX - RW / 2, Y(CY), 12, stroke=0, fill=1)
    c.setFillColorRGB(1, 1, 1)
    c.setFont(fontname, 14)
    c.drawCentredString(ox + CX - RW / 2, Y(CY) - 5, "+")
    c.setFillColorRGB(*rgb(_hex(CENTER)))
    c.setFont(fontname, 20)
    c.drawCentredString(ox + CX, Y(CY) - 7, L["title"])


def save_pdf_vector(roots, path, margin=40):
    """Write one or more maps into a single-page-per-map vector PDF."""
    st = _pdf_setup()
    canvas = st["canvas"]
    fontname = st["fontname"]
    # Measure node widths with the SAME font file that gets embedded, otherwise
    # a narrow measurement font + a wider embedded font makes labels overflow
    # their boxes.
    fp = st.get("fontpath")
    layouts = [layout(r, scale=1.0, font_path=fp) for r in roots]
    PW = max(L["W"] for L in layouts) + 2 * margin
    PH = max(L["H"] for L in layouts) + 2 * margin
    c = canvas.Canvas(path, pagesize=(PW, PH))
    for L in layouts:
        ox = (PW - L["W"]) / 2
        oy = (PH - L["H"]) / 2
        _draw_map_pdf(c, L, ox, oy, fontname)
        c.showPage()
    c.save()


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------
def save_png(img, path):
    img.save(path, "PNG")


def save_pdf_single(img, path, dpi=150.0):
    img.save(path, "PDF", resolution=dpi)


def merge_to_pdf(images, path, dpi=150.0, margin=40):
    """Place each image等比 centred on one shared canvas, then save a multi-page PDF."""
    if not images:
        return
    maxw = max(im.width for im in images)
    maxh = max(im.height for im in images)
    CW, CH = maxw + 2 * margin, maxh + 2 * margin
    pages = []
    for im in images:
        canvas = Image.new("RGB", (CW, CH), (255, 255, 255))
        r = min((CW - 2 * margin) / im.width, (CH - 2 * margin) / im.height)
        nw, nh = int(im.width * r), int(im.height * r)
        res = im.resize((nw, nh), Image.LANCZOS)
        canvas.paste(res, ((CW - nw) // 2, (CH - nh) // 2))
        pages.append(canvas)
    pages[0].save(path, "PDF", resolution=dpi, save_all=True, append_images=pages[1:])


def collect_md(input_path):
    if os.path.isdir(input_path):
        return sorted(glob.glob(os.path.join(input_path, "*.md")))
    return [input_path]


def _parse_formats(tokens):
    """Accept multiple formats: space-separated and/or comma-separated.

    e.g. --format md png   /   --format md,png   /   --format all
    Returns an ordered list of canonical format names.
    """
    valid = {"md", "png", "svg", "pdf", "all"}
    out = []
    for token in tokens:
        for part in token.split(","):
            part = part.strip().lower()
            if not part:
                continue
            if part not in valid:
                raise ValueError(f"invalid format: {part!r} (choose from md, png, svg, pdf, all)")
            if part == "all":
                return ["md", "png", "svg", "pdf"]
            if part not in out:
                out.append(part)
    return out or ["pdf"]


def main():
    ap = argparse.ArgumentParser(description="Render Markdown mind maps to PNG/SVG/vector PDF with XMind styling.")
    ap.add_argument("input", nargs="?", help="A .md file or a directory of .md files")
    ap.add_argument("--format", nargs="+", default=["pdf"], metavar="FMT",
                    help="Output format(s), selectable: md png svg pdf (or 'all'). "
                         "png=raster, svg & pdf=true vector. "
                         "Multiple allowed, space- or comma-separated. (default: pdf)")
    ap.add_argument("--out-dir", default="mindmap_out", help="Output directory")
    ap.add_argument("--scale", type=float, default=2.0, help="Render scale for PNG (default: 2)")
    ap.add_argument("--dpi", type=float, default=150.0, help="PDF resolution (default: 150)")
    ap.add_argument("--merge", action="store_true",
                    help="Also merge all pages into one book PDF (needs 2+ inputs)")
    ap.add_argument("--font", default=None,
                    help="Path to a CJK .ttf/.ttc font to use for rendering "
                         "(overrides auto-discovery; env BOOK_TO_MINDMAP_FONT also works)")
    ap.add_argument("--fetch-font", action="store_true",
                    help="Download the on-demand fallback CJK font (Noto Sans SC, "
                         "SIL OFL) to the per-user cache, print its path and exit. "
                         "Rendering does this automatically when no local CJK font "
                         "is usable.")
    ap.add_argument("--check", action="store_true",
                    help="Only check render dependencies (pillow, reportlab), then exit.")
    args = ap.parse_args()

    if args.font:
        global _FONT_OVERRIDE
        font_path = os.path.abspath(os.path.expanduser(args.font))
        if os.path.isfile(font_path):
            _FONT_OVERRIDE = font_path
        else:
            # Don't abort: fall through to auto-discovery, and only if that
            # finds nothing use the default font.
            print(f"WARNING: --font file not found: {font_path}; "
                  "falling back to font auto-discovery.", file=sys.stderr)

    if args.check:
        check_dependencies()
        return

    if args.fetch_font:
        dl = download_fallback_font()
        if not dl:
            raise SystemExit("ERROR: could not download the fallback font "
                             "(offline, or BOOK_TO_MINDMAP_NO_DOWNLOAD is set).")
        print(dl)
        return

    if not args.input:
        ap.error("input is required unless --check or --fetch-font is used")

    try:
        formats = _parse_formats(args.format)
    except ValueError as exc:
        ap.error(str(exc))
    need_md = "md" in formats
    need_png = "png" in formats
    need_svg = "svg" in formats
    need_pdf = "pdf" in formats

    files = collect_md(args.input)
    if not files:
        print("No .md files found.", file=sys.stderr)
        sys.exit(1)
    os.makedirs(args.out_dir, exist_ok=True)
    print("Formats:", "+".join(formats))

    # Vector PDFs are written per-file below; collect roots only for --merge.
    roots_for_merge = []
    for f in files:
        base = os.path.splitext(os.path.basename(f))[0]
        if need_md:
            dst = os.path.join(args.out_dir, base + ".md")
            with open(dst, "w", encoding="utf-8") as fo:
                fo.write(open(f, encoding="utf-8").read())
            print("MD  ", dst)

        if not (need_png or need_svg or need_pdf):
            continue
        root = parse_md(f)
        if need_png:
            img = render(root, scale=args.scale)
            p = os.path.join(args.out_dir, base + ".png")
            save_png(img, p)
            print("PNG ", p, img.size)
        if need_svg:
            p = os.path.join(args.out_dir, base + ".svg")
            save_svg(root, p)
            print("SVG ", p, "(vector)")
        if need_pdf:
            p = os.path.join(args.out_dir, base + ".pdf")
            save_pdf_vector([root], p)
            print("PDF ", p, "(vector)")
        if args.merge:
            roots_for_merge.append(root)

    if args.merge and len(roots_for_merge) >= 2:
        book = os.path.join(args.out_dir, "_mindmap_book.pdf")
        save_pdf_vector(roots_for_merge, book)
        print("BOOK", book, f"({len(roots_for_merge)} pages, vector)")


if __name__ == "__main__":
    main()
