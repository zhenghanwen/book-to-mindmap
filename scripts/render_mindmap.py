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


def load_font(size, bold=False):
    key = (int(size), bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = []
    if sys.platform == "win32":
        candidates += [
            r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\simsun.ttc",
        ]
    elif sys.platform == "darwin":
        candidates += [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Medium.ttc",
        ]
    else:
        candidates += [
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold
            else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for path in candidates:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, int(size))
                _FONT_CACHE[key] = f
                return f
            except Exception:
                continue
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
def layout(root, scale=1.0):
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
    rfont = load_font(20 * scale, bold=True)
    RW = max(260, int(text_w(probe, root["t"], rfont) / max(scale, 1e-6) + 88))
    RH = 66
    nodes, edges = [], []

    def place(node, d, side, edge_x, yc, ci, parent):
        fs = {1: 16, 2: 13, 3: 12}.get(d, 12)
        hgt = _node_h(d)
        font = load_font(fs * scale, bold=(d == 1))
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


def _pdf_setup():
    if _PDF_STATE.get("ready"):
        return _PDF_STATE
    ensure("reportlab")
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    fontname = "Helvetica"
    candidates = [
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                pdfmetrics.registerFont(TTFont("MindCJK", p))
                fontname = "MindCJK"
                break
            except Exception:
                continue
    if fontname == "Helvetica":
        try:
            pdfmetrics.registerFont(pdfmetrics.UnicodeCIDFont("STSong-Light"))
            fontname = "STSong-Light"
        except Exception:
            pass
    _PDF_STATE.update(ready=True, canvas=canvas, pdfmetrics=pdfmetrics,
                      fontname=fontname)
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
    layouts = [layout(r, scale=1.0) for r in roots]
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
    ap.add_argument("--check", action="store_true",
                    help="Only check render dependencies (pillow, reportlab), then exit.")
    args = ap.parse_args()

    if args.check:
        check_dependencies()
        return

    if not args.input:
        ap.error("input is required unless --check is used")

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
