# -*- coding: utf-8 -*-
"""build_pptx.py — dựng file PowerPoint sửa được từ story_arc.json, story_arc_forecast.json, story_arc_estimation.json
hoặc story_arc_scoring.json (gọi qua deck.py build), giống deck HTML của skill executive-deck-html 3.1: cùng bố cục, cùng
chữ, cùng chart.
Bản 2.0: bảng yếu tố ở slide nguyên nhân gốc, cột Bộ phận ở slide khuyến nghị, cover như HTML 2.0, và deck dự báo
(executive summary / phương pháp 4 cột, layout zones và plan, chart fan · gap · prep · capacity qua chart_svg).
Bản 2.1: deck ước tính và deck chấm điểm. Không thêm layout: chart mới (segments · hist · compare · quantile · buffer ·
lift · threshold · profit · calllist) là SVG của chart_svg, file này dịch sang shape như mọi chart khác.

Cách giữ giống bản HTML mà vẫn sửa được:
- Toạ độ từng khối lấy theo deck_style.css (slide 1280×720 px, 1 px = 9.525 EMU, cỡ chữ pt = px × 0,75).
- Chữ là text box thật, font Montserrat, textfit.py đo ngắt dòng để xếp chồng các khối như trình duyệt.
- Chart: chart_svg.py (cùng file với bản HTML) dựng SVG, file này dịch từng phần tử sang shape PowerPoint,
  gom trong một group. Số trên chart không tự cập nhật: sửa nhãn trực tiếp, hoặc sửa story_arc.json rồi build lại.
- Nền slide là ảnh chụp từ CSS (assets/bg_*.jpg), đặt làm background nên không kéo nhầm.
- Màu đọc từ khối :root của assets/deck_style.css.

Cần python-pptx và Pillow. Máy mở file cần font Montserrat để chữ đúng như HTML.
Phần vẽ cơ bản (text box theo baseline, shape, dịch SVG) chép từ skill PPTX của case UFM.
"""
import math
import re
from pathlib import Path
from xml.etree import ElementTree as ET

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

import tempfile

from PIL import Image, ImageDraw

import chart_svg
import deck_core as dc
import deck_visual as dv
import textfit

ASSETS = Path(__file__).resolve().parent.parent / "assets"
PX = 9525
W_SLIDE, H_SLIDE = 1280, 720
CX, CY, CW, CH = 70, 162, 1152, 506            # .content
BASE_K = 0.752          # PowerPoint (line spacing chính xác): baseline dòng đầu ≈ 0,752 × line height
LH_N = 1.219            # line-height: normal của Montserrat (ascent .968 + descent .251)
FACE = {300: ("Montserrat Light", False), 400: ("Montserrat", False), 500: ("Montserrat Medium", False),
        600: ("Montserrat SemiBold", False), 700: ("Montserrat", True)}
SYM = re.compile(r"([←→↑↓✓●])")
WARN = []


def _css_vars():
    css = (ASSETS / "deck_style.css").read_text(encoding="utf-8")
    root = re.search(r":root\{(.*?)\}", css, re.S).group(1)
    return {k: v.upper() for k, v in re.findall(r"--([\w-]+):\s*#([0-9A-Fa-f]{6})", root)}


C = _css_vars()
GLYPH = {"bad": "!", "good": "✓", "act": "→"}
DOT = {"bad": "accent", "good": "improve", "act": "primary"}


def warn(msg):
    WARN.append(msg)
    print("⚠ " + msg)


def E(px):
    return Emu(int(round(px * PX)))


# ── chữ ─────────────────────────────────────────────────────────────────────
def runs_of(text, base, bold=None, mark=None):
    """'**đậm** ==nhấn==' → [(chuỗi, style)]."""
    bold = bold or {"weight": 600, "color": C["ink"]}
    mark = mark or {"weight": 600, "color": C["primary"]}
    out = []
    pat = re.compile(r"\*\*(.+?)\*\*|==(.+?)==")
    s, pos = str(text), 0
    for m in pat.finditer(s):
        if m.start() > pos:
            out.append((s[pos:m.start()], base))
        out.append((m.group(1) if m.group(1) is not None else m.group(2), {**base, **(bold if m.group(1) is not None else mark)}))
        pos = m.end()
    if pos < len(s):
        out.append((s[pos:], base))
    return [(t, st) for t, st in out if t]


def st(size, weight=400, color="body", ls=0.0, **kw):
    return {"size": size, "weight": weight, "color": C.get(color, color), "ls": ls, **kw}


SLACK = 1.015      # trình duyệt dùng kerning nên chữ hẹp hơn PowerPoint khoảng 1,5%: text box rộng hơn khung CSS chừng đó


def n_lines(runs, size, width, ls=None):
    """Số dòng PowerPoint sẽ ngắt trong text box rộng width × SLACK (đo bằng Pillow, cùng cách PowerPoint không kerning)."""
    ls = runs[0][1].get("ls", 0) if ls is None and runs else (ls or 0)
    return len(textfit.wrap([(t, s.get("weight", 400)) for t, s in runs], size, width * SLACK, ls, safety=1.0))


def text_w(runs, size):
    return sum(textfit.width(t, size, s.get("weight", 400), s.get("ls", 0)) for t, s in runs)


def _srgb(hexv, alpha=1.0):
    el = etree.Element(qn("a:srgbClr"))
    el.set("val", hexv.upper())
    if alpha < 0.999:
        a = etree.SubElement(el, qn("a:alpha"))
        a.set("val", str(int(round(alpha * 100000))))
    return el


def _solid(hexv, alpha=1.0):
    f = etree.Element(qn("a:solidFill"))
    f.append(_srgb(hexv, alpha))
    return f


def _grad(stops, angle_deg):
    """stops: [(pos 0-1, hex, alpha)]. angle theo DrawingML: 0 = trái → phải, 90 = trên → dưới."""
    g = etree.Element(qn("a:gradFill"))
    g.set("rotWithShape", "1")
    lst = etree.SubElement(g, qn("a:gsLst"))
    for pos, hexv, alpha in stops:
        gs = etree.SubElement(lst, qn("a:gs"))
        gs.set("pos", str(int(round(pos * 100000))))
        gs.append(_srgb(hexv, alpha))
    lin = etree.SubElement(g, qn("a:lin"))
    lin.set("ang", str(int(round(angle_deg * 60000))))
    lin.set("scaled", "0")
    return g


def style_run(r, s):
    size = s.get("size", 14)
    weight = textfit.snap(s.get("weight", 400))
    name, bold = FACE[weight]
    f = r.font
    f.size = Pt(size * 0.75)
    f.name = name
    f.bold = bold
    f.italic = False
    rPr = r._r.get_or_add_rPr()
    for tag in ("a:solidFill", "a:gradFill", "a:effectLst"):
        for el in rPr.findall(qn(tag)):
            rPr.remove(el)
    fill = _grad([(0, s["grad"][0], 1), (1, s["grad"][1], 1)], 0) if s.get("grad") else _solid(s.get("color", C["ink"]), s.get("alpha", 1.0))
    latin = rPr.find(qn("a:latin"))
    if latin is not None:
        latin.addprevious(fill)
    else:
        rPr.append(fill)
    if s.get("halo"):
        eff = etree.Element(qn("a:effectLst"))
        glow = etree.SubElement(eff, qn("a:glow"))
        glow.set("rad", str(int(s.get("halo_px", 2.6) * PX)))
        glow.append(_srgb("FFFFFF", 1.0))
        fill.addnext(eff)
    ls = s.get("ls", 0)
    if ls:
        rPr.set("spc", str(int(round(ls * size * 0.75 * 100))))
    if latin is not None:
        for tag in ("a:ea", "a:cs"):
            if rPr.find(qn(tag)) is None:
                el = etree.Element(qn(tag))
                el.set("typeface", name)
                (rPr.find(qn("a:latin")) if tag == "a:ea" else rPr.find(qn("a:ea"))).addnext(el)


def text_box(cont, x, y, w, h, paras, anchor="t", wrap=True, rot=0.0, name=None):
    """paras: [{'runs': [(text, style)], 'align': 'l|c|r', 'lh': px}]"""
    tb = cont.add_textbox(E(x), E(y), E(max(w, 1)), E(max(h, 1)))
    tf = tb.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.word_wrap = wrap
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[para.get("align", "l")]
        p.line_spacing = Pt(para["lh"] * 0.75)
        for t, s in para["runs"]:
            for piece in SYM.split(t):
                if not piece:
                    continue
                r = p.add_run()
                r.text = piece
                style_run(r, s)
                if SYM.fullmatch(piece):
                    rPr = r._r.get_or_add_rPr()
                    for tag in ("a:latin", "a:ea", "a:cs"):
                        el = rPr.find(qn(tag))
                        if el is not None:
                            el.set("typeface", "Segoe UI Symbol")
    if rot:
        tb.rotation = rot
    if name:
        tb.name = name
    return tb


def block(cont, x, y_css, w, runs, size, lh, align="l", name=None, lines=None, upper=False):
    """Khối chữ đặt như CSS: y_css là mép trên line box đầu tiên. Trả về chiều cao CSS."""
    if upper:
        runs = [(t.upper(), s) for t, s in runs]
    L = size * lh
    n = lines if lines is not None else n_lines(runs, size, w)
    y = y_css - (BASE_K * L - (0.5 * L + 0.3585 * size))
    bw = w * SLACK + 2
    bx = x if align == "l" else (x - (bw - w) / 2 if align == "c" else x - (bw - w))
    text_box(cont, bx, y, bw, n * L + 2, [{"runs": runs, "align": align, "lh": L}], wrap=lines != 1, name=name)
    return n * L


def label(cont, x, y_base, runs, size, align="l", lh=1.2, rot=0.0, name=None):
    """Một dòng chữ đặt theo baseline (như <text> SVG). x là điểm neo trái/giữa/phải."""
    L = size * lh
    tw = text_w(runs, size) + 6
    x0 = x if align == "l" else x - tw / 2 if align == "c" else x - tw
    y0 = y_base - BASE_K * L
    if rot:
        cx0, cy0 = x0 + tw / 2, y0 + L / 2
        a = math.radians(rot)
        dx, dy = cx0 - x, cy0 - y_base
        x0 = x + dx * math.cos(a) - dy * math.sin(a) - tw / 2
        y0 = y_base + dx * math.sin(a) + dy * math.cos(a) - L / 2
    return text_box(cont, x0, y0, tw, L, [{"runs": runs, "align": align, "lh": L}], wrap=False, rot=rot, name=name)


def baseline(top, L, size):
    return top + 0.5 * L + 0.3585 * size


# ── hình ────────────────────────────────────────────────────────────────────
def _effects(shp, shadow=False):
    sp = shp._element.spPr
    for el in sp.findall(qn("a:effectLst")):
        sp.remove(el)
    eff = etree.SubElement(sp, qn("a:effectLst"))
    if shadow:
        sh = etree.SubElement(eff, qn("a:outerShdw"))
        sh.set("blurRad", str(int(40 * PX)))
        sh.set("dist", str(int(18 * PX)))
        sh.set("dir", "5400000")
        sh.set("algn", "t")
        sh.set("rotWithShape", "0")
        sh.append(_srgb("000000", 0.28))
    ln = sp.find(qn("a:ln"))
    if ln is not None:
        ln.addnext(eff)


def _set_fill(shp, fill, alpha=1.0, grad=None):
    spPr = shp._element.spPr
    for tag in ("a:solidFill", "a:gradFill", "a:noFill"):
        for el in spPr.findall(qn(tag)):
            spPr.remove(el)
    el = _grad(*grad) if grad else (etree.Element(qn("a:noFill")) if fill is None else _solid(fill, alpha))
    geom = spPr.find(qn("a:prstGeom"))
    if geom is None:
        geom = spPr.find(qn("a:custGeom"))
    geom.addnext(el)


def _set_line(shp, color=None, width=1.0, alpha=1.0, dash=None, cap=None, join=None):
    spPr = shp._element.spPr
    old = spPr.find(qn("a:ln"))
    if old is not None:
        spPr.remove(old)
    ln = etree.Element(qn("a:ln"))
    if color is None:
        etree.SubElement(ln, qn("a:noFill"))
    else:
        ln.set("w", str(int(round(width * PX))))
        if cap:
            ln.set("cap", cap)
        ln.append(_solid(color, alpha))
        if dash:
            cd = etree.SubElement(ln, qn("a:custDash"))
            ds = etree.SubElement(cd, qn("a:ds"))
            ds.set("d", str(int(round(dash[0] / max(width, .1) * 100000))))
            ds.set("sp", str(int(round(dash[1] / max(width, .1) * 100000))))
        if join == "round":
            etree.SubElement(ln, qn("a:round"))
    fill = None
    for tag in ("a:solidFill", "a:gradFill", "a:noFill"):
        el = spPr.find(qn(tag))
        if el is not None:
            fill = el
    if fill is not None:
        fill.addnext(ln)
    else:
        geom = spPr.find(qn("a:prstGeom"))
        if geom is None:
            geom = spPr.find(qn("a:custGeom"))
        geom.addnext(ln)


def rect(cont, x, y, w, h, fill=None, alpha=1.0, line=None, lw=1.0, line_alpha=1.0, r=0.0, grad=None,
         shape=None, name=None, shadow=False):
    kind = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if r > 0 else MSO_SHAPE.RECTANGLE)
    shp = cont.add_shape(kind, E(x), E(y), E(max(w, 0.5)), E(max(h, 0.5)))
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        shp.adjustments[0] = min(0.5, r / max(min(w, h), 0.1))
    _set_fill(shp, fill, alpha, grad)
    _set_line(shp, line, lw, line_alpha)
    _effects(shp, shadow)
    if shp.has_text_frame:
        shp.text_frame.text = ""
    if name:
        shp.name = name
    return shp


def oval(cont, cx, cy, r, fill=None, alpha=1.0, line=None, lw=1.0, line_alpha=1.0, name=None):
    return rect(cont, cx - r, cy - r, 2 * r, 2 * r, fill, alpha, line, lw, line_alpha, shape=MSO_SHAPE.OVAL, name=name)


def seg(cont, x1, y1, x2, y2, color, w=1.0, alpha=1.0, dash=None, cap=None):
    c = cont.add_connector(MSO_CONNECTOR.STRAIGHT, E(x1), E(y1), E(x2), E(y2))
    c.line.width = E(w)
    c.line.color.rgb = RGBColor.from_string(color.upper())
    lnel = c._element.spPr.find(qn("a:ln"))
    if alpha < 0.999:
        clr = lnel.find(qn("a:solidFill")).find(qn("a:srgbClr"))
        a = etree.SubElement(clr, qn("a:alpha"))
        a.set("val", str(int(alpha * 100000)))
    if cap:
        lnel.set("cap", cap)
    if dash:
        cd = etree.SubElement(lnel, qn("a:custDash"))
        ds = etree.SubElement(cd, qn("a:ds"))
        ds.set("d", str(int(round(dash[0] / max(w, .1) * 100000))))
        ds.set("sp", str(int(round(dash[1] / max(w, .1) * 100000))))
    lnel.addnext(etree.Element(qn("a:effectLst")))
    return c


def poly(cont, contours, fill=None, alpha=1.0, line=None, lw=1.0, line_alpha=1.0, dash=None, cap=None, join=None):
    """contours: [(points[(x,y)], closed)] toạ độ px trên slide."""
    pts0 = contours[0][0]
    fb = cont.build_freeform(E(pts0[0][0]), E(pts0[0][1]), scale=1.0)
    for i, (pts, closed) in enumerate(contours):
        if i:
            fb.move_to(E(pts[0][0]), E(pts[0][1]))
        fb.add_line_segments([(E(x), E(y)) for x, y in pts[1:]], close=closed)
    shp = fb.convert_to_shape()
    _set_fill(shp, fill, alpha)
    _set_line(shp, line, lw, line_alpha, dash, cap, join)
    _effects(shp)
    return shp


def set_background(slide, img):
    _, rid = slide.part.get_or_add_image_part(str(img))
    cSld = slide._element.cSld
    old = cSld.find(qn("p:bg"))
    if old is not None:
        cSld.remove(old)
    bg = etree.Element(qn("p:bg"))
    bgPr = etree.SubElement(bg, qn("p:bgPr"))
    bf = etree.SubElement(bgPr, qn("a:blipFill"))
    bf.set("dpi", "0")
    bf.set("rotWithShape", "1")
    blip = etree.SubElement(bf, qn("a:blip"))
    blip.set(qn("r:embed"), rid)
    etree.SubElement(etree.SubElement(bf, qn("a:stretch")), qn("a:fillRect"))
    etree.SubElement(bgPr, qn("a:effectLst"))
    cSld.insert(0, bg)


# ── chế độ có ảnh (bản 2.3): ghép ảnh + lớp phủ bằng Pillow, chèn như ảnh thường hoặc làm nền slide ─────
# Màu lớp phủ giống assets/deck_style_photos.css của bản HTML. Chữ vẫn là text box thật, sửa được.
GRAD_COVER = [(0, (1, 30, 105, .95)), (.40, (1, 45, 150, .88)), (.72, (1, 59, 172, .42)), (1, (1, 59, 172, .18))]
GRAD_GOV = [(0, (1, 30, 105, .95)), (.55, (1, 42, 140, .84)), (1, (1, 59, 172, .42))]
GRAD_BL = [(0, (1, 30, 105, .96)), (.5, (1, 42, 140, .86)), (1, (1, 59, 172, .3))]
GRAD_STRIP = [(0, (1, 40, 130, .62)), (1, (1, 59, 172, .12))]
PH_K = 2          # ảnh ghép dựng gấp 2 lần kích thước px trên slide cho nét
_TMP = []


def _tmp(name):
    if not _TMP:
        _TMP.append(Path(tempfile.mkdtemp(prefix="deck_pptx_")))
    return _TMP[0] / name


def _cover_crop(im, w, h, fy=0.5):
    s = max(w / im.width, h / im.height)
    im = im.resize((max(w, round(im.width * s)), max(h, round(im.height * s))), Image.LANCZOS)
    x, y = (im.width - w) // 2, int((im.height - h) * fy)
    return im.crop((x, y, x + w, y + h))


def _hgrad(w, h, stops):
    row = Image.new("RGBA", (w, 1))
    px = row.load()
    for x in range(w):
        t = x / max(w - 1, 1)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= t <= p1:
                f = (t - p0) / ((p1 - p0) or 1)
                c = [c0[i] + (c1[i] - c0[i]) * f for i in range(4)]
                px[x, 0] = (round(c[0]), round(c[1]), round(c[2]), round(c[3] * 255))
                break
    return row.resize((w, h))


def photo_panel(pid, w, h, stops=None, r=0, fy=0.5, name="ph"):
    """Ảnh cắt vừa khung w×h px, phủ gradient ngang, bo góc r px (PNG trong suốt) hoặc vuông (JPEG)."""
    W, H = round(w * PH_K), round(h * PH_K)
    im = _cover_crop(Image.open(dv.photo_path(pid)).convert("RGB"), W, H, fy).convert("RGBA")
    if stops:
        im = Image.alpha_composite(im, _hgrad(W, H, stops))
    if r:
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, W - 1, H - 1), round(r * PH_K), fill=255)
        im.putalpha(m)
        f = _tmp(f"{name}_{pid}_{W}x{H}.png")
        im.save(f)
    else:
        f = _tmp(f"{name}_{pid}_{W}x{H}.jpg")
        im.convert("RGB").save(f, quality=86)
    return f


def bg_watermark(bg, pid):
    """Nền slide nội dung + ảnh chìm góc phải trên (CSS .phx-wm: 660×460, right −70, top −90, đậm 26%, mờ dần tròn)."""
    base = Image.open(ASSETS / f"bg_{bg}.jpg").convert("RGB")
    k = base.width / W_SLIDE
    w, h = round(660 * k), round(460 * k)
    ph = _cover_crop(Image.open(dv.photo_path(pid)).convert("RGB"), w, h)
    sw, sh_ = 132, 92
    small = Image.new("L", (sw, sh_), 0)
    sp = small.load()
    R = min(sw, sh_) / 2
    for yy in range(sh_):
        for xx in range(sw):
            d = math.hypot(xx + .5 - sw / 2, yy + .5 - sh_ / 2) / R
            a = 1.0 if d <= .3 else max(0.0, 1 - (d - .3) / .7)
            sp[xx, yy] = round(255 * .26 * a)
    base.paste(ph, (round(690 * k), round(-90 * k)), small.resize((w, h), Image.BILINEAR))
    f = _tmp(f"bg_{bg}_{pid}.jpg")
    base.save(f, quality=86)
    return f


def pic(cont, path, x, y, w, h, name=None):
    p = cont.add_picture(str(path), E(x), E(y), E(w), E(h))
    if name:
        p.name = name
    return p


# ── SVG → shape ─────────────────────────────────────────────────────────────
_NUM = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")


def _style(el):
    d = {}
    for part in (el.get("style") or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            d[k.strip()] = v.strip()
    return d


def _hex(v):
    if not v or v == "none":
        return None
    v = v.strip()
    m = re.fullmatch(r"var\(--([\w-]+)\)", v)
    if m:
        return C.get(m.group(1))
    if v.startswith("#"):
        v = v[1:]
        return (("".join(c * 2 for c in v)) if len(v) == 3 else v).upper()
    return {"white": "FFFFFF", "black": "000000"}.get(v)


def _arc(x0, y0, rx, ry, phi, large, sweep, x, y):
    """Cung SVG (endpoint) → danh sách điểm."""
    if rx == 0 or ry == 0:
        return [(x, y)]
    phi = math.radians(phi)
    cp, sp = math.cos(phi), math.sin(phi)
    dx, dy = (x0 - x) / 2, (y0 - y) / 2
    x1 = cp * dx + sp * dy
    y1 = -sp * dx + cp * dy
    rx, ry = abs(rx), abs(ry)
    lam = x1 * x1 / (rx * rx) + y1 * y1 / (ry * ry)
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1
    den = rx * rx * y1 * y1 + ry * ry * x1 * x1
    co = math.sqrt(max(0, num / den)) if den else 0
    if large == sweep:
        co = -co
    cx1, cy1 = co * rx * y1 / ry, -co * ry * x1 / rx
    cx = cp * cx1 - sp * cy1 + (x0 + x) / 2
    cy = sp * cx1 + cp * cy1 + (y0 + y) / 2
    ang = lambda ux, uy, vx, vy: math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
    t1 = ang(1, 0, (x1 - cx1) / rx, (y1 - cy1) / ry)
    dt = ang((x1 - cx1) / rx, (y1 - cy1) / ry, (-x1 - cx1) / rx, (-y1 - cy1) / ry)
    if not sweep and dt > 0:
        dt -= 2 * math.pi
    elif sweep and dt < 0:
        dt += 2 * math.pi
    n = max(4, int(abs(dt) / (math.pi / 12)))
    out = []
    for k in range(1, n + 1):
        t = t1 + dt * k / n
        px, py = rx * math.cos(t), ry * math.sin(t)
        out.append((cp * px - sp * py + cx, sp * px + cp * py + cy))
    return out


def path_contours(d):
    """Path SVG (M L H V C S Q T A Z, tuyệt đối và tương đối) → [(points, closed)]. Đường cong xấp xỉ bằng đoạn thẳng."""
    toks = re.findall(r"[MLHVCSQTAZmlhvcsqtaz]|" + _NUM.pattern, d)
    out, pts, cur, start, cmd, i = [], [], (0.0, 0.0), (0.0, 0.0), None, 0
    last_c = None

    def take(k):
        nonlocal i
        vals = [float(t) for t in toks[i:i + k]]
        i += k
        return vals

    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd in "Zz":
                if pts:
                    out.append((pts, True))
                pts, cur = [], start
                continue
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = cur if rel else (0.0, 0.0)
        if c == "M":
            x, y = take(2)
            x, y = x + ox, y + oy
            if len(pts) > 1:
                out.append((pts, False))
            pts, cur, start = [(x, y)], (x, y), (x, y)
            cmd = "l" if rel else "L"
            last_c = None
            continue
        if c == "L":
            x, y = take(2)
            cur = (x + ox, y + oy)
            pts.append(cur)
        elif c == "H":
            (x,) = take(1)
            cur = (x + ox, cur[1])
            pts.append(cur)
        elif c == "V":
            (y,) = take(1)
            cur = (cur[0], y + oy)
            pts.append(cur)
        elif c in "CS":
            if c == "C":
                x1, y1, x2, y2, x, y = take(6)
                x1, y1 = x1 + ox, y1 + oy
            else:
                x2, y2, x, y = take(4)
                x1, y1 = (2 * cur[0] - last_c[0], 2 * cur[1] - last_c[1]) if last_c else cur
            x2, y2, x, y = x2 + ox, y2 + oy, x + ox, y + oy
            x0, y0 = cur
            for k in range(1, 9):
                tt = k / 8
                a, b_, c_, d_ = (1 - tt) ** 3, 3 * (1 - tt) ** 2 * tt, 3 * (1 - tt) * tt ** 2, tt ** 3
                pts.append((a * x0 + b_ * x1 + c_ * x2 + d_ * x, a * y0 + b_ * y1 + c_ * y2 + d_ * y))
            cur, last_c = (x, y), (x2, y2)
            continue
        elif c in "QT":
            if c == "Q":
                qx, qy, x, y = take(4)
                qx, qy = qx + ox, qy + oy
            else:
                x, y = take(2)
                qx, qy = cur
            x, y = x + ox, y + oy
            x0, y0 = cur
            for k in range(1, 7):
                tt = k / 6
                pts.append(((1 - tt) ** 2 * x0 + 2 * (1 - tt) * tt * qx + tt ** 2 * x,
                            (1 - tt) ** 2 * y0 + 2 * (1 - tt) * tt * qy + tt ** 2 * y))
            cur = (x, y)
        elif c == "A":
            rx, ry, phi, large, sweep, x, y = take(7)
            x, y = x + ox, y + oy
            pts += _arc(cur[0], cur[1], rx, ry, phi, int(large), int(sweep), x, y)
            cur = (x, y)
        else:
            i += 1
        last_c = None
    if len(pts) > 1:
        out.append((pts, False))
    return out


def svg_to_shapes(cont, svg, ox, oy, s):
    """Dịch SVG của chart_svg sang shape. ox, oy: góc trên trái trên slide (px). s: tỉ lệ."""
    svg = re.sub(r"&(?!#?\w+;)", "&amp;", svg)
    root = ET.fromstring(svg)
    P = lambda x, y: (ox + float(x) * s, oy + float(y) * s)

    def walk(el, inh):
        tag = el.tag.split("}")[-1]
        sty = _style(el)
        a = dict(inh)
        for k in ("fill", "stroke", "stroke-width", "stroke-dasharray"):
            if el.get(k) is not None:
                a[k] = el.get(k)
            if k in sty:
                a[k] = sty[k]
        fill = _hex(a.get("fill", "#000" if tag not in ("line", "polyline") else "none"))
        stroke = _hex(a.get("stroke"))
        sw = float(str(a.get("stroke-width", 1)).replace("px", "")) * s
        dash = None
        if a.get("stroke-dasharray"):
            v = [float(x) * s for x in _NUM.findall(a["stroke-dasharray"])]
            dash = (v[0], v[1] if len(v) > 1 else v[0])
        if tag in ("svg", "g"):
            for ch in el:
                walk(ch, a)
            return
        if tag == "line":
            x1, y1 = P(el.get("x1"), el.get("y1"))
            x2, y2 = P(el.get("x2"), el.get("y2"))
            seg(cont, x1, y1, x2, y2, stroke or C["ink"], sw, 1.0, dash)
        elif tag == "rect":
            x, y = P(el.get("x"), el.get("y"))
            w, h = float(el.get("width")) * s, float(el.get("height")) * s
            rect(cont, x, y, w, h, fill, 1.0, stroke, sw, r=float(el.get("rx", 0)) * s)
        elif tag == "circle":
            cx, cy = P(el.get("cx"), el.get("cy"))
            oval(cont, cx, cy, float(el.get("r")) * s, fill, 1.0, stroke, sw)
        elif tag == "polyline":
            nums = [float(x) for x in _NUM.findall(el.get("points"))]
            pts = [P(nums[k], nums[k + 1]) for k in range(0, len(nums), 2)]
            poly(cont, [(pts, False)], None if a.get("fill", "none") == "none" else fill, 1.0, stroke, sw, 1.0, dash,
                 cap="rnd", join="round")
        elif tag == "path":
            cs = [([P(x, y) for x, y in pts], closed) for pts, closed in path_contours(el.get("d"))]
            if cs:
                filled = a.get("fill", "#000") != "none"
                poly(cont, cs, fill if filled else None, 1.0, stroke, sw, 1.0, dash,
                     cap="rnd" if not filled else None, join="round" if not filled else None)
        elif tag == "text":
            txt = "".join(el.itertext())
            if not txt:
                return
            size = float(sty.get("font-size", "14px").replace("px", "")) * s
            weight = int(float(sty.get("font-weight", 400)))
            color = _hex(sty.get("fill")) or C["ink"]
            ls = float(sty["letter-spacing"].replace("em", "")) if sty.get("letter-spacing", "").endswith("em") else 0.0
            run = {"size": size, "weight": weight, "color": color, "ls": ls, "halo": "paint-order" in sty,
                   "halo_px": 2.0 * s + 0.6}
            x, y = P(el.get("x"), el.get("y"))
            anchor = {"start": "l", "middle": "c", "end": "r"}[el.get("text-anchor", "start")]
            m = re.match(r"rotate\(\s*([-\d.]+)", el.get("transform", ""))
            label(cont, x, y, [(txt, run)], size, anchor, rot=float(m.group(1)) if m else 0.0)

    walk(root, {})


def svg_size(svg):
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    return vb[2], vb[3]


def chart(slide, svg, x, y, w, h, name):
    """Đặt SVG vừa khung (x, y, w, h) như CSS width:100% trong cột flex: thu nhỏ khi cao quá, căn giữa ngang."""
    W, H = svg_size(svg)
    s = min(w / W, h / H)
    grp = slide.shapes.add_group_shape()
    grp.name = name
    svg_to_shapes(grp.shapes, svg, x + (w - W * s) / 2, y, s)
    return H * s


def icon(cont, name, x, y, size, color, width=1.6):
    """Icon Lucide (lưới 24) → shape nét, góc trên trái (x, y)."""
    body = chart_svg.ICONS.get(name, chart_svg.ICONS["chart-column"])
    svg = (f'<svg viewBox="0 0 24 24" style="fill:none;stroke:#{color};stroke-width:{width}">{body}</svg>')
    grp = cont.add_group_shape()
    grp.name = f"Icon · {name}"
    svg_to_shapes(grp.shapes, svg, x, y, size / 24)
    return grp


# ── mảnh chung ──────────────────────────────────────────────────────────────
class Builder:
    def __init__(self, story, visual=None):
        self.source = story.get("source", "")
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = E(W_SLIDE), E(H_SLIDE)
        self.layout = self.prs.slide_layouts[6]
        self.vis = visual            # chế độ có ảnh (bản 2.3): nội dung reports/visual.json
        self._bgs = {}

    def new(self, bg):
        sl = self.prs.slides.add_slide(self.layout)
        if self.vis and bg != "cover":
            if bg not in self._bgs:
                self._bgs[bg] = bg_watermark(bg, self.vis["photos"].get("watermark", dv.WATERMARK))
            set_background(sl, self._bgs[bg])
        else:
            set_background(sl, ASSETS / f"bg_{bg}.jpg")
        return sl

    def frame(self, s, bg):
        sl = self.new(bg)
        sh = sl.shapes
        k = s.get("kicker") or ["", ""]
        base = st(11, 600, "primary", 0.18)
        block(sh, 70, 48, 1000, [(str(k[0]).upper(), base), (" · ", {**base, "color": C["mute"]}), (str(k[1]).upper(), base)],
              11, 1.0, lines=1, name="Kicker")
        title = s.get("title", "")
        plain = dc.plain(title)
        tw = textfit.width(plain, 25, 700, -0.02)
        if tw > CW * SLACK:
            warn(f"slide {s['n']:02d}: title rộng {tw:.0f}px, quá khung {CW}px. Viết gọn lại: {plain[:50]}…")
        block(sh, 70, 78, CW + 40, runs_of(title, st(25, 700, "ink", -0.02), mark={"color": C["primary"]}), 25, 1.35,
              lines=1, name="Title")
        rect(sh, 70, 138, CW, 1, C["rule2"], name="Rule")
        fb = st(9.5, 500, "mute", 0.08)
        y = 700 - 9.5 * LH_N
        block(sh, 70, y, 900, [(self.source.upper(), fb)], 9.5, LH_N, lines=1, name="Footer source")
        block(sh, CX + CW - 120, y, 120, [(f"{s['n']:02d} / {s['total']}", fb)], 9.5, LH_N, align="r", lines=1, name="Page")
        if s.get("title"):
            sl.notes_slide.notes_text_frame.text = plain
        return sl, sh

    @staticmethod
    def card(sh, x, y, w, h, kind="card", name=None):
        if kind == "chart":
            return rect(sh, x, y, w, h, "FFFFFF", 0.8, C["rule"], 1, r=16, name=name)
        if kind == "soft":
            return rect(sh, x, y, w, h, C["soft"], 0.9, C["ink"], 1, 0.06, r=16, name=name)
        return rect(sh, x, y, w, h, "FFFFFF", 0.72, C["rule"], 1, r=16, name=name)

    @staticmethod
    def exhibit(sh, x, y, s):
        base = st(10, 500, "sub", 0.12)
        block(sh, x, y, 700 if s["layout"] != "diagnosis" else 1100,
              [(f"EXHIBIT {s['ex_no']:02d}", {**base, "weight": 700, "color": C["primary"]}),
               (" · " + str(s.get("exhibit", "")).upper(), base)], 10, LH_N, lines=1, name="Exhibit")
        return 10 * LH_N

    # ── insight / matrix ──
    def insight(self, s):
        sl, sh = self.frame(s, "chart")
        cw = CW - 420 - 24
        self.card(sh, CX, CY, cw, CH, "chart", "Chart card")
        y = CY + 1 + 18
        y += self.exhibit(sh, CX + 25, y, s) + 12
        chart(sl, s["svg"], CX + 25, y, cw - 50, CY + CH - 15 - y, f"Chart · {s['chart']['kind']}")
        self.reading(sh, s, CX + cw + 24)
        return sl

    matrix = insight

    def reading(self, sh, s, x):
        r = s.get("read") or {}
        self.card(sh, x, CY, 420, CH, "soft", "Reading column")
        ix, iw = x + 25, 370
        y = CY + 1 + 22
        y += block(sh, ix, y, iw, [(r.get("eyebrow", ""), st(10, 700, "primary", 0.16))], 10, LH_N, upper=True) + 10
        y += block(sh, ix, y, iw, [(r.get("head", ""), st(17, 600, "ink", -0.005))], 17, 1.42) + 12
        y += block(sh, ix, y, iw + 40, [(r.get("stat", ""), st(10.5, 700, "accent", 0.1))], 10.5, LH_N, lines=1, upper=True) + 12
        body = runs_of(r.get("body", ""), st(14, 400, "body"))
        bh = block(sh, ix, y, iw, body, 14, 1.6, name="Body")
        kpis = s.get("kpis") or []
        kw = (iw - 12) / 2
        lab = [[(str(k.get("l", "")).upper(), st(9.5, 600, "sub", 0.1))] for k in kpis]
        nl = max([n_lines(l, 9.5, kw - 30) for l in lab] or [1])
        kh = 1 + 10 + 30 + 3 + nl * 9.5 * LH_N + 10 + 1
        bottom = CY + CH - 1 - 22
        ktop = bottom - kh
        if y + bh > ktop - 17:
            warn(f"slide {s['n']:02d}: read.body dài, chạm khối KPI. Rút gọn body")
        rect(sh, ix, ktop - 17, iw, 1, C["rule2"], name="KPI rule")
        for j, k in enumerate(kpis):
            kx = ix + j * (kw + 12)
            rect(sh, kx, ktop, kw, kh, "FFFFFF", 1, C["rule"], 1, r=10, name=f"KPI {j + 1}")
            block(sh, kx + 15, ktop + 11, kw - 28, [(str(k.get("v", "")), st(24, 600, "ink", -0.01))], 24, 1.25, lines=1)
            block(sh, kx + 15, ktop + 11 + 30 + 3, kw - 30, lab[j], 9.5, LH_N)

    # ── executive summary ──
    def exec_summary(self, s):
        sl, sh = self.frame(s, "text")
        if self.vis:   # nền ảnh phủ xanh, chữ trắng
            gb, gbold, gmark, glab = (st(17, 400, "FFFFFF", alpha=0.88), {"weight": 700, "color": "FFFFFF"},
                                      {"weight": 600, "color": "99D5EE"}, "99D5EE")
        else:
            gb, gbold, gmark, glab = (st(17, 400, "body"), {"weight": 700, "color": C["ink"]},
                                      {"weight": 600, "color": C["primary"]}, "accent")
        gov = runs_of(s.get("governing", ""), gb, bold=gbold, mark=gmark)
        gl = n_lines(gov, 17, CW - 88)
        gh = 34 + 10 * LH_N + 10 + gl * 17 * 1.7 + 34
        if self.vis:
            pic(sh, photo_panel(self.vis["photos"]["gov"], CW, gh, GRAD_GOV, r=24, name="gov"), CX, CY, CW, gh,
                "Governing thought")
        else:
            rect(sh, CX, CY, CW, gh, C["tint"], r=24, name="Governing thought")
        block(sh, CX + 44, CY + 34, 400, [("GOVERNING THOUGHT", st(10, 700, glab, 0.18))], 10, LH_N, lines=1)
        block(sh, CX + 44, CY + 34 + 10 * LH_N + 10, CW - 88, gov, 17, 1.7, lines=gl, name="Governing text")
        top = CY + gh + 22
        h = CY + CH - top
        pills = (s.get("pillars") or [])[:4]
        four = len(pills) == 4
        gap, pad = (14, 18) if four else (18, 22)
        n = 4 if four else 3
        w = (CW - gap * (n - 1)) / n
        lsz, hsz, tsz, tlh, vsz = (9.5, 15, 13, 1.55, 22) if four else (10, 16.5, 14, 1.6, 24)
        for i, p in enumerate(pills[:n]):
            x = CX + i * (w + gap)
            self.card(sh, x, top, w, h, name=f"Pillar {i + 1}")
            ix, iw = x + pad + 1, w - 2 * pad - 2
            role = p.get("role", "act")
            cy = top + pad - 1 + 13
            if role == "act":
                oval(sh, ix + 13, cy, 13, None, 1, C["primary"], 1, 0.4)
                gcol = C["primary"]
            else:
                oval(sh, ix + 13, cy, 13, C["accent"] if role == "bad" else C["improve"])
                gcol = "FFFFFF"
            label(sh, ix + 13, baseline(cy - 13 * LH_N / 2, 13 * LH_N, 13), [(GLYPH[role], st(13, 700, gcol))], 13, "c", lh=LH_N)
            lab = str(p.get("label") or f"INSIGHT {i + 1:02d}").upper()
            label(sh, ix + 36, baseline(cy - lsz * LH_N / 2, lsz * LH_N, lsz), [(lab, st(lsz, 700, "mute", 0.12 if four else 0.16))],
                  lsz, lh=LH_N)
            y = top + pad - 1 + 26 + (12 if four else 14)
            y += block(sh, ix, y, iw, [(p.get("head", ""), st(hsz, 600, "ink"))], hsz, 1.4) + 8
            block(sh, ix, y, iw, runs_of(p.get("text", ""), st(tsz, 400, "body")), tsz, tlh)
            vtop = top + h - 1 - 18 - 30
            rect(sh, ix, vtop - 12 - 1, iw, 1, C["rule2"])
            v = [(str(p.get("value", "")), st(vsz, 600, "ink", -0.01))]
            label(sh, ix, baseline(vtop, 30, vsz), v, vsz, lh=1.25)
            vx = ix + text_w(v, vsz) + 12
            vl = [(str(p.get("value_label", "")).upper(), st(9.5, 600, "sub", 0.1))]
            vw = ix + iw - vx
            nl = n_lines(vl, 9.5, vw)
            if nl > 1:
                block(sh, vx, vtop + 15 - nl * 9.5 * LH_N / 2, vw, vl, 9.5, LH_N, lines=nl)
            else:
                label(sh, vx, baseline(vtop, 30, vsz), vl, 9.5, lh=LH_N)
        return sl

    # ── framework ──
    def framework(self, s):
        sl, sh = self.frame(s, "text")
        defs = s.get("definitions") or []
        bottom = CY + CH
        if defs:
            cw = (CW - 2 - 48 - 22 * 3) / 4
            hs = []
            for d in defs[:4]:
                hh = n_lines([(d.get("head", ""), st(12.5, 600, "ink"))], 12.5, cw) * 12.5 * LH_N
                th = n_lines(runs_of(d.get("text", ""), st(13, 400, "body")), 13, cw) * 13 * 1.55
                hs.append(hh + 4 + th)
            dh = 1 + 18 + 10 * LH_N + 10 + max(hs) + 18 + 1
            dtop = bottom - dh
            self.card(sh, CX, dtop, CW, dh, "soft", "Definitions")
            block(sh, CX + 25, dtop + 19, 400, [(s.get("definitions_label", "Mẫu số đã chốt").upper(), st(10, 700, "primary", 0.16))],
                  10, LH_N, lines=1)
            for j, d in enumerate(defs[:4]):
                dx = CX + 25 + j * (cw + 22)
                dy = dtop + 19 + 10 * LH_N + 10
                dy += block(sh, dx, dy, cw, [(d.get("head", ""), st(12.5, 600, "ink"))], 12.5, LH_N) + 4
                block(sh, dx, dy, cw, runs_of(d.get("text", ""), st(13, 400, "body")), 13, 1.55)
            bottom = dtop - 18
        cols = (s.get("columns") or [])[:4]
        four = len(cols) == 4
        n = 4 if four else 3
        gap = 14 if four else 18
        if defs:
            ns, hz, tz, tlh, hmt, tmt = 42, 16.5, 14, 1.6, 0, 10
            px, py = (24, 26) if four else (26, 24)
        elif four:
            ns, hz, tz, tlh, hmt, tmt, px, py = 46, 18, 14.5, 1.65, 6, 16, 24, 26
        else:
            ns, hz, tz, tlh, hmt, tmt, px, py = 56, 21, 16.5, 1.75, 6, 16, 34, 34
        w = (CW - gap * (n - 1)) / n
        for i, c in enumerate(cols[:n]):
            x = CX + i * (w + gap)
            self.card(sh, x, CY, w, bottom - CY, name=f"Column {i + 1}")
            ix, iw = x + px + 1, w - 2 * px - 2
            if self.vis:   # dải ảnh trên đầu cột, số thứ tự trắng nằm trên ảnh (HTML .fw-col.ph-col)
                ph = self.vis["photos"]["method"]
                pic(sh, photo_panel(ph[i % len(ph)], w - 26, 84, GRAD_STRIP, r=10, name="fw"), x + 13, CY + 13, w - 26, 84,
                    f"Photo {i + 1}")
                block(sh, x + 29, CY + 45, iw, [(f"{i + 1:02d}", st(40, 400, "FFFFFF", -0.02))], 40, 1.0, lines=1)
                y = CY + 1 + 112
            else:
                block(sh, ix, CY + py + 1, iw, [(f"{i + 1:02d}", st(ns, 300, "primary", -0.02))], ns, 1.0, lines=1)
                rect(sh, ix, CY + py + 1 + ns + 14, 26, 3, C["primary"])
                y = CY + py + 1 + ns + 14 + 3 + 16 + hmt
            y += block(sh, ix, y, iw, [(c.get("head", ""), st(hz, 600, "ink"))], hz, 1.35) + tmt
            block(sh, ix, y, iw, runs_of(c.get("text", ""), st(tz, 400, "sub")), tz, tlh)
            block(sh, ix, bottom - 1 - 22 - 10 * LH_N, iw, [(str(c.get("go", "")).upper(), st(10, 700, "primary", 0.14))],
                  10, LH_N, lines=1)
        return sl

    # ── diagnosis ──
    def diagnosis(self, s):
        if s.get("factors"):
            return self.factors(s)
        sl, sh = self.frame(s, "chart")
        w = (CW - 32) / 3
        for i, p in enumerate((s.get("steps") or [])[:3]):
            x = CX + i * (w + 16)
            self.card(sh, x, CY, w, 136, name=f"Step {i + 1}")
            y = CY + 17
            y += block(sh, x + 23, y, w - 46, [(str(p.get("label", "")).upper(), st(10, 700, "primary", 0.14))], 10, LH_N, lines=1) + 8
            block(sh, x + 23, y, w - 46, runs_of(p.get("text", ""), st(13.5, 400, "body")), 13.5, 1.55)
        gtop = CY + 142
        W, H = svg_size(s["svg"])
        gh = 1 + 14 + 10 * LH_N + 6 + H * (CW - 42) / W + 8 + 1
        self.card(sh, CX, gtop, CW, gh, "chart", "Chart card")
        y = gtop + 15
        y += self.exhibit(sh, CX + 21, y, s) + 6
        chart(sl, s["svg"], CX + 21, y, CW - 42, H * (CW - 42) / W, "Chart · gun")
        cause = s.get("cause") or {}
        txt = runs_of(cause.get("text", ""), st(14.5, 400, "body"), bold={"weight": 700, "color": C["ink"]})
        nl = n_lines(txt, 14.5, CW - 52)
        rh = 16 + 10 * LH_N + 6 + nl * 14.5 * 1.55 + 16
        rtop = CY + CH - rh
        if rtop < gtop + gh:
            warn(f"slide {s['n']:02d}: cause.text dài, chồng lên chart. Rút gọn")
        rect(sh, CX, rtop, CW, rh, C["tint"], r=16, name="Root cause")
        block(sh, CX + 26, rtop + 16, 600, [(cause.get("label", "Nguyên nhân gốc · cần xác nhận").upper(), st(10, 700, "improve", 0.16))],
              10, LH_N, lines=1)
        block(sh, CX + 26, rtop + 16 + 10 * LH_N + 6, CW - 52, txt, 14.5, 1.55, lines=nl)
        return sl

    # ── takeaways ──
    def takeaways(self, s):
        sl, sh = self.frame(s, "text")
        w, h = (CW - 18) / 2, (CH - 18) / 2
        for i, c in enumerate((s.get("cards") or [])[:4]):
            x, y = CX + (i % 2) * (w + 18), CY + (i // 2) * (h + 18)
            self.card(sh, x, y, w, h, name=f"Takeaway {i + 1}")
            ix, iw = x + 31, w - 62
            oval(sh, ix + 4.5, y + 27 + 20, 4.5, C[DOT.get(c.get("role"), "primary")])
            block(sh, ix + 9 + 14, y + 27, 200, [(f"{i + 1:02d}", st(40, 300, "primary", -0.02))], 40, 1.0, lines=1)
            hr = [(c.get("head", ""), st(17, 600, "ink"))]
            br = runs_of(c.get("text", ""), st(14.5, 400, "body"))
            hh = n_lines(hr, 17, iw) * 17 * 1.36
            bh = n_lines(br, 14.5, iw) * 14.5 * 1.6
            ty = y + h - 1 - 26 - (hh + 8 + bh)
            block(sh, ix, ty, iw, hr, 17, 1.36)
            block(sh, ix, ty + hh + 8, iw, br, 14.5, 1.6)
        return sl

    # ── diagnosis dạng bảng yếu tố (HTML 2.0) ──
    TAG = {"main": ("Nguyên nhân chính", "accent", "FFFFFF"), "part": ("Góp phần", "primary", "FFFFFF"),
           "check": ("Cần xác nhận", "p3", "accent"), "watch": ("Theo dõi", "tint", "primary"),
           "offset": ("Bù lại", "tint", "primary"), "out": ("Đã loại", "rule", "sub")}

    def factors(self, s):
        sl, sh = self.frame(s, "text")
        x0 = CX + 4
        cf, cv, ct = 190, 150, 150
        c2 = x0 + cf + 18
        c4 = CX + CW - 4 - ct
        c3 = c4 - 18 - cv
        tw = c3 - 18 - c2
        hs = st(10, 700, "sub", 0.16)
        for x, t in ((x0, "YẾU TỐ"), (c2, "PHÁT HIỆN"), (c3, "MỨC ĐỔI"), (c4, "KẾT LUẬN")):
            block(sh, x, CY, 200, [(t, hs)], 10, LH_N, lines=1)
        y = CY + 10 * LH_N + 8
        rect(sh, CX, y, CW, 1, C["rule2"])
        y += 1
        for j, f in enumerate(s.get("factors") or []):
            fr = [(f.get("factor", ""), st(13.5, 600, "ink"))]
            tr = runs_of(f.get("text", ""), st(13, 400, "body"))
            nf, nt = n_lines(fr, 13.5, cf), n_lines(tr, 13, tw)
            name, bg, ink = self.TAG.get(f.get("verdict"), self.TAG["check"])
            name = f.get("verdict_text") or name
            pr = [(name, st(10.5, 700, ink, 0.04))]
            ph = 4 + 10.5 * LH_N + 4
            ch = max(nf * 13.5 * 1.42, nt * 13 * 1.42, ph)
            mid = y + 7 + ch / 2
            block(sh, x0, mid - nf * 13.5 * 1.42 / 2, cf, fr, 13.5, 1.42, lines=nf, name=f"Factor {j + 1}")
            block(sh, c2, mid - nt * 13 * 1.42 / 2, tw, tr, 13, 1.42, lines=nt)
            block(sh, c3, mid - 13 * 1.42 / 2, cv + 10, [(f.get("value", ""), st(13, 600, "ink"))], 13, 1.42, lines=1)
            pw = text_w(pr, 10.5) + 22
            rect(sh, c4, mid - ph / 2, pw, ph, C[bg], r=ph / 2)
            label(sh, c4 + pw / 2, baseline(mid - 10.5 * LH_N / 2, 10.5 * LH_N, 10.5), pr, 10.5, "c", lh=LH_N)
            y += 7 + ch + 7
            rect(sh, CX, y, CW, 1, C["rule"])
            y += 1
        cause = s.get("cause") or {}
        txt = runs_of(cause.get("text", ""), st(13.5, 400, "body"), bold={"weight": 700, "color": C["ink"]})
        nl = n_lines(txt, 13.5, CW - 48)
        rh = 12 + 10 * LH_N + 4 + nl * 13.5 * 1.55 + 12
        rtop = CY + CH - rh
        if rtop < y:
            warn(f"slide {s['n']:02d}: bảng yếu tố chồng lên khối nguyên nhân gốc. Rút gọn chữ")
        rect(sh, CX, rtop, CW, rh, C["tint"], r=16, name="Root cause")
        block(sh, CX + 24, rtop + 12, 600, [(cause.get("label", "Nguyên nhân gốc · cần xác nhận").upper(), st(10, 700, "improve", 0.16))],
              10, LH_N, lines=1)
        block(sh, CX + 24, rtop + 12 + 10 * LH_N + 4, CW - 48, txt, 13.5, 1.55, lines=nl)
        return sl

    # ── recommendations ──
    def recs(self, s):
        sl, sh = self.frame(s, "text")
        x0 = CX + 4
        c2 = x0 + 56 + 18
        c4 = CX + CW - 4 - 150
        c3 = c4 - 18 - 200
        tw = c3 - 18 - c2
        hs = st(10, 700, "sub", 0.16)
        for x, t in ((x0, "#"), (c2, "KHUYẾN NGHỊ"), (c3, "BỘ PHẬN PHỤ TRÁCH"), (c4, "ƯU TIÊN · HẠN")):
            block(sh, x, CY, 220, [(t, hs)], 10, LH_N, lines=1)
        y = CY + 10 * LH_N + 10
        rect(sh, CX, y, CW, 1, C["rule2"])
        y += 1
        L = 14 * 1.48
        for i, r in enumerate((s.get("rows") or [])[:5], 1):
            hr = [(r.get("head", ""), st(14, 600, "ink"))]
            tr = runs_of(r.get("text", ""), st(14, 400, "body"))
            nh, nt = n_lines(hr, 14, tw), (n_lines(tr, 14, tw) if r.get("text") else 0)
            orr = [(r.get("owner", ""), st(13.5, 600, "primary"))]
            no = n_lines(orr, 13.5, 200) if r.get("owner") else 0
            pill_h = 11 * 1.5 + 10
            th = nh * L + (2 + nt * L if nt else 0)
            ch = max(th, no * 13.5 * 1.4, pill_h + 3)
            mid = y + 11 + ch / 2
            block(sh, x0, mid - 15 * 1.48 / 2, 50, [(f"R{i}", st(15, 600, "primary"))], 15, 1.48, lines=1)
            ty = mid - th / 2
            block(sh, c2, ty, tw, hr, 14, 1.48, lines=nh, name=f"R{i}")
            if nt:
                block(sh, c2, ty + nh * L + 2, tw, tr, 14, 1.48, lines=nt)
            if no:
                block(sh, c3, mid - no * 13.5 * 1.4 / 2, 200, orr, 13.5, 1.4, lines=no, name=f"Owner R{i}")
            pr = r.get("priority", "P2")
            pl = pr + (f" · {r['due']}" if r.get("due") else "")
            prun = [(pl, st(11, 700, "white" if pr != "P3" else "accent", 0.06))]
            pw = text_w(prun, 11) + 24
            fill = {"P1": C["accent"], "P2": C["primary"], "P3": C["p3"]}.get(pr, C["primary"])
            rect(sh, c4, mid - pill_h / 2, pw, pill_h, fill, r=pill_h / 2, name=f"Pill R{i}")
            label(sh, c4 + pw / 2, baseline(mid - 11 * LH_N / 2, 11 * LH_N, 11), prun, 11, "c", lh=LH_N)
            y += 11 + ch + 11
            rect(sh, CX, y, CW, 1, C["rule"])
            y += 1
        bl = runs_of(s.get("bottomline", ""), st(15, 400, "white"), bold={"weight": 700, "color": "FFFFFF"},
                     mark={"weight": 600, "color": C["onblue1"]})
        nl = n_lines(bl, 15, CW - 64)
        bh = 18 + 10 * LH_N + 5 + nl * 15 * 1.55 + 18
        btop = CY + CH - bh
        if btop < y:
            warn(f"slide {s['n']:02d}: bảng khuyến nghị chồng lên bottom line. Rút gọn chữ")
        rect(sh, CX, btop, CW, bh, C["dark"], r=16, name="Bottom line")
        if self.vis:
            pic(sh, photo_panel(self.vis["photos"]["bottomline"], CW, bh, GRAD_BL, r=16, fy=0.4, name="bl"), CX, btop, CW, bh,
                "Bottom line photo")
        block(sh, CX + 32, btop + 18, 300, [("BOTTOM LINE", st(10, 700, "onblue2", 0.18))], 10, LH_N, lines=1)
        block(sh, CX + 32, btop + 18 + 10 * LH_N + 5, CW - 64, bl, 15, 1.55, lines=nl)
        return sl

    # ── deck dự báo: kịch bản × vùng thời gian ──
    ZONE = {"đã chốt": ("Đã chốt", "rule", "sub", "E8E8E8", 0.35), "còn chỉnh": ("Còn chỉnh", "p3", "accent", "CCDEF5", 0.28),
            "còn mở": ("Còn mở", "primary", "FFFFFF", None, 0)}

    def chip(self, sh, x, y, zone, align="l"):
        name, bg, ink, _, _ = self.ZONE.get(zone, ("", "rule", "sub", None, 0))
        r = [(name.upper(), st(10, 700, ink, 0.1))]
        w, h = text_w(r, 10) + 22, 4 + 10 * LH_N + 4
        x0 = x if align == "l" else x - w
        rect(sh, x0, y, w, h, C.get(bg, bg), r=h / 2)
        label(sh, x0 + w / 2, baseline(y + 4, 10 * LH_N, 10), r, 10, "c", lh=LH_N)
        return h

    def zones(self, s):
        sl, sh = self.frame(s, "text")
        t = s.get("table") or {}
        zs = s.get("zones") or []
        y = CY
        if zs:
            w = (CW - 28) / 3
            th = []
            for z in zs[:3]:
                th.append(n_lines(runs_of(z.get("text", ""), st(13.5, 400, "body")), 13.5, w - 42) * 13.5 * 1.55)
            ch = max(150, 1 + 16 + 20.2 + 10 + 15.5 * LH_N + 6 + max(th) + 16 + 1)
            for k, z in enumerate(zs[:3]):
                x = CX + k * (w + 14)
                self.card(sh, x, y, w, ch, name=f"Zone {k + 1}")
                ix = x + 21
                hh = self.chip(sh, ix, y + 17, z.get("zone"))
                yy = y + 17 + hh + 10
                yy += block(sh, ix, yy, w - 42, [(z.get("head", ""), st(15.5, 600, "ink"))], 15.5, LH_N, lines=1) + 6
                block(sh, ix, yy, w - 42, runs_of(z.get("text", ""), st(13.5, 400, "body")), 13.5, 1.55)
            y += ch + 16
        cols = t.get("cols") or []
        n = max(len(cols), 1)
        lw = 150
        cw = (CW - lw) / n
        only = not zs
        rhs = (13 + 15 * LH_N + 13) if only else (9 + 14 * LH_N + 9)
        fs = 15 if only else 14
        hh = 4 + 13 * LH_N + 5 + 20.2 + 9
        dls = [c.get("deadlines") or [] for c in cols]
        dl_h = 0
        if any(dls):
            dl_h = 9 + max(sum(n_lines([(x, st(11.5, 500, "sub"))], 11.5, cw - 20) for x in d) for d in dls) * 11.5 * 1.45 + 9
        total = hh + 1 + 3 * (rhs + 1) + (dl_h + 1 if dl_h else 0)
        for k, c in enumerate(cols):
            zc = self.ZONE.get(c.get("zone"))
            if zc and zc[3]:
                rect(sh, CX + lw + k * cw, y, cw, total, zc[3], zc[4])
        block(sh, CX + 6, y + hh / 2 - 10 * LH_N / 2, lw - 10, [(str(t.get("unit", "")).upper(), st(10, 700, "sub", 0.14))], 10, LH_N, lines=1)
        for k, c in enumerate(cols):
            xr = CX + lw + (k + 1) * cw - 10
            block(sh, xr - cw + 20, y + 4, cw - 20, [(c["label"], st(13, 700, "ink"))], 13, LH_N, align="r", lines=1)
            if c.get("zone"):
                self.chip(sh, xr, y + 4 + 13 * LH_N + 5, c["zone"], align="r")
        y += hh
        rect(sh, CX, y, CW, 1, C["rule2"])
        y += 1
        for key, lab, sty in (("high", "CAO · P90", st(fs, 500, "body")), ("mid", "GIỮA · P50", st(fs + 1, 700, "primary")),
                              ("low", "THẤP · P10", st(fs, 500, "body"))):
            block(sh, CX + 6, y + rhs / 2 - 10 * LH_N / 2, lw - 10, [(lab, st(10, 700, "sub", 0.14))], 10, LH_N, lines=1)
            for k, c in enumerate(cols):
                xr = CX + lw + (k + 1) * cw - 10
                block(sh, xr - cw + 20, y + rhs / 2 - sty["size"] * LH_N / 2, cw - 20, [(c[key], sty)], sty["size"], LH_N,
                      align="r", lines=1)
            y += rhs
            rect(sh, CX, y, CW, 1, C["rule"])
            y += 1
        if dl_h:
            block(sh, CX + 6, y + dl_h / 2 - 10 * LH_N / 2, lw - 10, [("HẠN CHỐT", st(10, 700, "sub", 0.14))], 10, LH_N, lines=1)
            for k, d in enumerate(dls):
                if not d:
                    continue
                xr = CX + lw + (k + 1) * cw - 10
                paras = [{"runs": [(x, st(11.5, 500, "sub"))], "align": "r", "lh": 11.5 * 1.45} for x in d]
                L = 11.5 * 1.45
                nl = sum(n_lines([(x, st(11.5, 500, "sub"))], 11.5, cw - 20) for x in d)
                text_box(sh, xr - cw + 20, y + 9 - (BASE_K * L - (0.5 * L + 0.3585 * 11.5)), (cw - 20) * SLACK + 2, nl * L + 2, paras)
            y += dl_h
            rect(sh, CX, y, CW, 1, C["rule"])
        return sl

    # ── deck dự báo: việc theo vùng thời gian ──
    def plan(self, s):
        sl, sh = self.frame(s, "text")
        t = s.get("table") or {}
        pc = t.get("plan_cols") or []
        n = max(len(pc), 1)
        sw, gap = 200, 28
        x0 = CX + 4
        cw = (CW - 8 - sw - gap * n) / n
        xs = [x0 + sw + gap + k * (cw + gap) for k in range(n)]
        chip_h = 20.2
        hh = chip_h + 6 + 13 * LH_N
        block(sh, x0, CY + hh - 10 * LH_N, sw, [("MẢNG VIỆC · BỘ PHẬN", st(10, 700, "sub", 0.16))], 10, LH_N, lines=1)
        for k, c in enumerate(pc):
            self.chip(sh, xs[k], CY, c["zone"])
            block(sh, xs[k], CY + chip_h + 6, cw, [(c["span"], st(13, 700, "ink"))], 13, LH_N, lines=1)
        y = CY + hh + 10
        rect(sh, CX, y, CW, 1, C["rule2"])
        y += 1
        rows = (s.get("rows") or [])[:5]
        need = []
        for r in rows:
            sn = n_lines([(r.get("stream", ""), st(16, 600, "ink"))], 16, sw)
            cn = max([n_lines(runs_of(x, st(15, 400, "body")), 15, cw) for x in r.get("cells") or []] + [1])
            need.append(max(sn * 16 * LH_N + 3 + 12 * LH_N, cn * 15 * 1.5) + 22)
        avail = CY + CH - y - len(rows)
        rh = [max(h, min(150, avail / max(len(rows), 1))) for h in need]
        for r, h in zip(rows, rh):
            mid = y + h / 2
            sr = [(r.get("stream", ""), st(16, 600, "ink"))]
            sn = n_lines(sr, 16, sw)
            sh_ = sn * 16 * LH_N + 3 + 12 * LH_N
            block(sh, x0, mid - sh_ / 2, sw, sr, 16, LH_N, lines=sn)
            block(sh, x0, mid - sh_ / 2 + sn * 16 * LH_N + 3, sw, [(r.get("owner", ""), st(12, 600, "primary"))], 12, LH_N, lines=1)
            for k, x in enumerate((r.get("cells") or [])[:n]):
                cr = runs_of(x, st(15, 400, "body"))
                cn = n_lines(cr, 15, cw)
                block(sh, xs[k], mid - cn * 15 * 1.5 / 2, cw, cr, 15, 1.5, lines=cn)
            y += h
            rect(sh, CX, y, CW, 1, C["rule"])
            y += 1
        return sl

    # ── appendix ──
    def appendix(self, s):
        sl, sh = self.frame(s, "appx")
        y = CY
        for i, t in enumerate(s.get("notes") or [], 1):
            pad = 0 if i == 1 else 8.5
            runs = runs_of(t, st(14.5, 400, "body"), bold={"weight": 600, "color": C["accent"]})
            nl = n_lines(runs, 14.5, CW - 76)
            block(sh, CX, y + pad + 3, 60, [(f"N-{i:02d}", st(11, 600, "mute", 0.08))], 11, LH_N, lines=1)
            block(sh, CX + 76, y + pad, CW - 76, runs, 14.5, 1.5, lines=nl)
            y += pad + nl * 14.5 * 1.5 + 8.5
            rect(sh, CX, y, CW, 1, C["rule"])
            y += 1
        tr = runs_of(s.get("trace", ""), st(10.5, 400, "sub"), bold={"weight": 600, "color": C["ink"]})
        nl = n_lines(tr, 10.5, CW - 40)
        th = 12 + nl * 10.5 * 1.9 + 12
        if CY + CH - th < y:
            warn(f"slide {s['n']:02d}: danh sách lưu ý dài, chồng lên khối trace. Bớt lưu ý hoặc rút gọn")
        rect(sh, CX, CY + CH - th, CW, th, C["soft"], r=12, name="Trace")
        block(sh, CX + 20, CY + CH - th + 12, CW - 40, tr, 10.5, 1.9, lines=nl)
        return sl

    # ── cover ──
    def cover(self, s):
        sl = self.new("cover")
        if self.vis:   # ảnh tràn cả bìa, phủ xanh đậm bên trái nhạt dần sang phải
            set_background(sl, photo_panel(self.vis["photos"]["cover"], W_SLIDE, H_SLIDE, GRAD_COVER, name="cover"))
        sh = sl.shapes
        white = "FFFFFF"
        # brand
        d = 11
        dg = sh.add_shape(MSO_SHAPE.DIAMOND, E(70 + d / 2 - d * 0.707), E(46 + 9.14 - d * 0.707), E(d * 1.414), E(d * 1.414))
        _set_fill(dg, None)
        _set_line(dg, C["onblue1"], 1.6)
        _effects(dg)
        block(sh, 93, 46, 900, [(s.get("brand", ""), st(15, 600, white))], 15, LH_N, lines=1, name="Brand")
        # tag
        if s.get("tag"):
            tr = [(str(s["tag"]).upper(), st(10, 600, white, 0.16))]
            tw = 1 + 14 + 6 + 9 + text_w(tr, 10) + 14 + 1
            th = 7 + 10 * LH_N + 7 + 2
            rect(sh, 70, 160, tw, th, white, 0.08, white, 1, 0.18, r=th / 2, name="Tag")
            oval(sh, 70 + 1 + 14 + 3, 160 + th / 2, 3, C["onblue1"])
            label(sh, 70 + 1 + 14 + 6 + 9, baseline(160 + th / 2 - 10 * LH_N / 2, 10 * LH_N, 10), tr, 10, lh=LH_N)
        # report name
        name = str(s.get("report_name", "")).replace("\\n", "\n")
        paras = []
        for ln in name.split("\n"):
            runs = runs_of(ln, st(44, 600, white, -0.02), mark={"color": "B8E2F3"})   # giữa gradient #99D5EE → trắng
            paras.append({"runs": runs, "align": "l", "lh": 44 * 1.22})
        L = 44 * 1.22
        nl = sum(n_lines(p["runs"], 44, 680) for p in paras)
        y0 = 212 - (BASE_K * L - (0.5 * L + 0.3585 * 44))
        text_box(sh, 70, y0, 690, L * nl + 4, paras, name="Report name")
        # sub: chảy ngay dưới tên, cách 24 px (HTML 2.0: .cv-text flex column gap 24)
        block(sh, 70, 212 + nl * L + 24, 520, runs_of(s.get("sub", ""), st(16, 400, "E6F0FF", alpha=0.85),
                                                       bold={"weight": 600, "color": white}), 16, 1.6, name="Sub")
        # rule + meta: flex, mỗi mục rộng bằng chữ dài nhất của nó, cách nhau 64 px
        rect(sh, 70, 604, CW, 1, white, 0.18, name="Cover rule")
        x = 70
        for m in (s.get("meta") or [])[:4]:
            lr = [(str(m.get("label", "")).upper(), st(9, 600, "onblue1", 0.16))]
            vr = [(str(m.get("value", "")), st(13.5, 400, white))]
            w = max(text_w(lr, 9), text_w(vr, 13.5))
            block(sh, x, 644, w + 10, lr, 9, LH_N, lines=1)
            block(sh, x, 644 + 9 * LH_N + 6, w + 10, vr, 13.5, LH_N, lines=1)
            x += w + 64
        block(sh, CX + CW - 120, 644 + 20, 120, [(f"{s['n']:02d} / {s['total']}", st(9.5, 500, white, 0.08, alpha=0.6))],
              9.5, LH_N, align="r", lines=1, name="Page")
        glass = ([(0, white, 0.16), (1, white, 0.05)], 60)
        pn = s.get("panel")
        if pn:
            rect(sh, 770, 96, 210, 420, None, 1, white, 1, 0.2, r=30, grad=glass, name="Phone", shadow=True)
            rect(sh, 782, 108, 186, 396, None, r=22, grad=([(0, "165DBA", 1), (1, C["accent"], 1)], 90), name="Screen")
            br = [("● " + str(pn.get("badge", "")), st(9, 700, "primary", 0.08))]
            bw = text_w(br, 9) + 14
            rect(sh, 794, 120, bw, 17, C["onblue1"], r=6, name="Badge")
            label(sh, 794 + bw / 2, baseline(120 + 3, 9 * LH_N, 9), br, 9, "c", lh=LH_N)
            vr = [(str(pn.get("badge_right", "")), st(10, 600, white))]
            vw = text_w(vr, 10) + 14
            rect(sh, 956 - vw, 119.5, vw, 18.2, white, 0.12, r=6)
            label(sh, 956 - vw / 2, baseline(119.5 + 3, 10 * LH_N, 10), vr, 10, "c", lh=LH_N)
            oval(sh, 875, 234, 62, white, 0.16, name="Icon disc")
            icon(sh, pn.get("icon", "chart-column"), 875 - 28, 234 - 28, 56, C["onblue1"])
            label(sh, 875, baseline(308, 9 * LH_N, 9), [(str(pn.get("caption", "")).upper(), st(9, 600, "onblue1", 0.14))], 9, "c", lh=LH_N)
            rows = (pn.get("rows") or [])[:3]
            nh = 6 + 9.5 * LH_N + 6
            ny = 444 - (len(rows) * nh + max(len(rows) - 1, 0) * 6)
            for r in rows:
                rect(sh, 794, ny, 162, nh, white, 0.14, r=10)
                b = baseline(ny + 6, 9.5 * LH_N, 9.5)
                label(sh, 804, b, [(str(r.get("label", "")), st(9.5, 500, white))], 9.5, lh=LH_N)
                label(sh, 946, b, [(str(r.get("value", "")), st(9.5, 700, "onblue2"))], 9.5, "r", lh=LH_N)
                ny += nh + 6
            rect(sh, 794, 456, 162, 34, None, r=17, grad=([(0, C["onblue2"], 1), (1, white, 1)], 0), name="CTA")
            label(sh, 875, baseline(456 + 17 - 10.5 * LH_N / 2, 10.5 * LH_N, 10.5),
                  [(str(pn.get("cta", "")).upper(), st(10.5, 700, "primary", 0.12))], 10.5, "c", lh=LH_N)
        for i, stt in enumerate((s.get("stats") or [])[:2]):
            top = 250 if i == 0 else 420
            x, iw = 1000, 220 - 34
            h = 1 + 16
            if stt.get("icon"):
                h += 30 + 8
            lab = [(str(stt.get("label", "")).upper(), st(9, 600, "onblue1", 0.14))]
            ln_ = n_lines(lab, 9, iw)
            h += ln_ * 9 * 1.5
            side = [x_ for x_ in str(stt.get("side", "")).replace("\\n", "\n").split("\n") if x_]
            vh = 28 * 1.2 if side else 26 * 1.2
            h += 4 + max(vh, len(side) * 9 * 1.55 + 4) + 4 + 10.5 * LH_N + 16 + 1
            rect(sh, x, top, 220, h, None, 1, white, 1, 0.2, r=18, grad=glass, name=f"Stat {i + 1}", shadow=True)
            y = top + 1 + 16
            if stt.get("icon"):
                icon(sh, stt["icon"], x + 17, y, 30, C["onblue1"])
                y += 30 + 8
            y += block(sh, x + 17, y, iw, lab, 9, 1.5) + 4
            if side:
                v = [(str(stt.get("value", "")), st(28, 600, "onblue1", -0.01))]
                block(sh, x + 17, y, 140, v, 28, 1.2, lines=1)
                sx = x + 17 + text_w(v, 28) + 12
                L = 9 * 1.55
                ty = y + vh / 2 - len(side) * L / 2 + 2
                text_box(sh, sx, ty - (BASE_K * L - (0.5 * L + 0.3585 * 9)), 220 - (sx - x) - 4, len(side) * L + 2,
                         [{"runs": [(t, st(9, 400, "E6F0FF", alpha=0.85))], "align": "l", "lh": L} for t in side],
                         wrap=False, name="Stat side")
                y += max(vh, len(side) * L + 4)
            else:
                y += block(sh, x + 17, y, iw, [(str(stt.get("value", "")), st(26, 600, white, -0.01))], 26, 1.2, lines=1)
            block(sh, x + 17, y + 4, iw, [(str(stt.get("note", "")), st(10.5, 400, "E6F0FF", alpha=0.85))], 10.5, LH_N)
        return sl


def build(story, docs, out, visual=None):
    """visual: nội dung reports/visual.json (deck_visual.load). None = dựng như bản 2.2."""
    del WARN[:]
    if not textfit.available():
        raise dc.DeckError("Thiếu Pillow hoặc thiếu font trong assets/fonts. Chạy: pip install pillow")
    if visual:
        story = dv.prepare_story(story)
    slides, _ = dc.prepare(story, docs)
    b = Builder(story, visual)
    for s in slides:
        getattr(b, s["layout"])(s)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    b.prs.save(str(out))
    return out, len(slides)


def selfcheck(path):
    """Mở lại file vừa ghi và kiểm chữ hiển thị. Trả về list lỗi."""
    prs = Presentation(str(path))
    errs = []
    texts = []

    def walk(shapes):
        for shp in shapes:
            if shp.shape_type == 6:
                walk(shp.shapes)
            elif shp.has_text_frame:
                texts.append(shp.text_frame.text)
    for sl in prs.slides:
        walk(sl.shapes)
    allt = "\n".join(texts)
    errs += [f"còn '{t}' trong chữ" for t in ("**", "==", "—", ";", "TODO") if t in allt]
    errs += [f"⚠ {w}" for w in WARN]
    return errs
