#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_report.py - analysis-report-html v2.

Dựng MỘT trang HTML tự chứa từ bốn file của skill `kpi-driver-analysis`:

    python scripts/build_report.py --project <project> [--out reports/<tên>.html]

Đọc   <project>/analysis/framing.json, descriptive.json, diagnostic.json, findings.json
Ghi   <project>/reports/<tên thư mục project>_report.html (mặc định)

Nguyên tắc
----------
* Không tính chỉ số mới. Mọi con số lấy từ analysis/*.json, script chỉ định dạng (kiểu Việt Nam)
  và chọn cột cần tô màu.
* Không có code riêng cho một case. Nhãn, đơn vị, kỳ lấy từ framing.json và descriptive.meta.
* Chữ do script tự viết theo references/business-report-voice.md: không gạch dài, không chấm phẩy,
  tiêu đề là kết luận kèm số.
* Một view lạ hoặc dữ liệu thiếu không làm hỏng trang: view đó thành bảng thường hoặc dòng "chưa có dữ liệu".

Chỉ dùng thư viện chuẩn của Python 3.9+.
"""
import argparse
import html
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHELL = HERE.parent / "assets" / "shell.html"
MINUS = "−"

CERT = {
    "da_kiem_chung": ("Đã kiểm chứng", "v-yes"),
    "gan_nhu_chac_chan": ("Gần như chắc chắn", "v-yes"),
    "rat_co_kha_nang": ("Rất có khả năng", "v-yes"),
    "nhieu_kha_nang": ("Nhiều khả năng", "v-part"),
    "kha_nang_ngang_nhau": ("Khả năng ngang nhau", "v-part"),
    "it_kha_nang": ("Ít khả năng", "v-no"),
    "chua_du_du_lieu": ("Chưa đủ dữ liệu để kết luận", "v-no"),
}
HYP = {"supported": ("Ủng hộ", "v-yes"), "partial": ("Một phần", "v-part"),
       "rejected": ("Bác", "v-no"), "untested": ("Chưa kiểm", "v-no")}
BIAS = {"over": ("Ước tính cao", "b-over"), "under": ("Ước tính thấp", "b-under"),
        "none": ("Không lệch", "b-none"), "low_confidence": ("Độ tin cậy thấp", "b-low")}
CONFIRM = {"real": ("Thay đổi thật", "v-yes"), "within_noise": ("Trong dải dao động", "v-no"),
           "data_issue": ("Dữ liệu thiếu", "v-warn"), "insufficient_history": ("Chưa đủ lịch sử", "v-part")}
FLAG_ACTION = {"include": "Giữ, tính như mọi dòng", "exclude": "Loại khỏi mọi phép tính",
               "separate": "Vẫn tính, kiểm thêm khi bỏ ra"}
PRIO_ORDER = {"P1": 0, "P2": 1, "P3": 2}
LOW_CERT = {"nhieu_kha_nang", "kha_nang_ngang_nhau", "it_kha_nang", "chua_du_du_lieu"}
FIXED_IDS = {"top", "tom-tat", "ket-qua", "xac-nhan", "co-lap", "khuyen-nghi", "du-lieu"}


class ReportError(Exception):
    pass


# =========================================================================== số kiểu Việt Nam
def vn(x, dec=0):
    """1.234.567,8 với dấu trừ thật."""
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "n/a"
    s = "{:,.{d}f}".format(abs(x), d=dec).replace(",", "_").replace(".", ",").replace("_", ".")
    return (MINUS + s) if x < 0 and s.strip("0,.") else s


def sg(x, dec=1):
    if x is None:
        return "n/a"
    s = vn(abs(x), dec)
    if not s.strip("0,."):
        return s
    return ("+" if x > 0 else MINUS) + s


def num(v):
    """Số không có đơn vị: số nguyên giữ nguyên, số lẻ 1 hoặc 2 chữ số thập phân."""
    if v is None:
        return "n/a"
    if float(v).is_integer():
        return vn(v, 0)
    return vn(v, 0 if abs(v) >= 1000 else (1 if abs(v) >= 100 else 2))


def dec_for(v, unit):
    if v is None:
        return 0
    a = abs(v)
    if unit == "pct":
        return 2
    if unit in ("currency", "number"):
        return 0 if a >= 1000 else (1 if a >= 10 else 2)
    if unit == "count":
        return 0 if float(v).is_integer() or a >= 1000 else 2
    if unit == "days":
        return 1
    return 2


def fv(v, unit):
    """Giá trị của một chỉ số theo đơn vị của nó."""
    if v is None:
        return "n/a"
    return vn(v, dec_for(v, unit)) + ("%" if unit == "pct" else "")


def fdelta(v, unit):
    """Mức thay đổi tuyệt đối có dấu. Chỉ số % đổi theo điểm."""
    if v is None:
        return "n/a"
    if unit == "pct":
        return sg(v, 2) + " điểm"
    return sg(v, dec_for(v, unit))


def scaled(values, unit, signed=False):
    """Hàm định dạng dùng chung số chữ số thập phân cho cả một dãy (bảng, trục), theo giá trị lớn nhất."""
    vals = [abs(v) for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
    m = max(vals) if vals else 0
    if unit == "pct":
        return (lambda v: (sg(v, 2) + " điểm") if v is not None else "n/a") if signed else (lambda v: fv(v, "pct"))
    d = 0 if m >= 100 else (1 if m >= 10 else 2)
    if unit == "count" and all(float(v).is_integer() for v in vals):
        d = 0
    return (lambda v: sg(v, d) if v is not None else "n/a") if signed else (lambda v: vn(v, d))


def chg(blk, unit):
    """Thay đổi tương đối có dấu: −5,9% hoặc −1,14 điểm."""
    if not blk:
        return "n/a"
    if unit == "pct" and blk.get("delta_pts") is not None:
        return sg(blk["delta_pts"], 2) + " điểm"
    if blk.get("delta_pct") is not None:
        return sg(blk["delta_pct"], 1) + "%"
    return "n/a"


def delta_of(blk, unit):
    if not blk:
        return None
    if unit == "pct" and blk.get("delta_pts") is not None:
        return blk["delta_pts"]
    return blk.get("delta_pct") if blk.get("delta_pct") is not None else blk.get("delta")


def verb(d):
    if d is None or d == 0:
        return "không đổi"
    return "giảm" if d < 0 else "tăng"


def chg_phrase(blk, unit):
    """'giảm 5,9%' hoặc 'giảm 1,14 điểm'."""
    d = delta_of(blk, unit)
    if d is None:
        return "chưa có số so sánh"
    if d == 0:
        return "không đổi"
    if unit == "pct" and blk.get("delta_pts") is not None:
        return "%s %s điểm" % (verb(d), vn(abs(d), 2))
    return "%s %s%%" % (verb(d), vn(abs(d), 1))


def lc(label):
    """Chữ thường ở đầu nhãn khi đứng giữa câu. Giữ nguyên từ viết tắt (GMV, AOV)."""
    if not label:
        return ""
    if len(label) > 1 and label[:2].isupper():
        return label
    return label[0].lower() + label[1:]


def join_vi(items):
    items = [str(i) for i in items]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " và " + items[-1]


def month_label(m):
    try:
        y, mo = str(m).split("-")[:2]
        return "T%d/%s" % (int(mo), y[2:])
    except ValueError:
        return str(m)


def date_vn(d):
    try:
        y, m, dd = str(d)[:10].split("-")
        return "%s/%s/%s" % (dd, m, y)
    except ValueError:
        return str(d)


def week_label(d):
    try:
        y, m, dd = str(d)[:10].split("-")
        return "%s/%s" % (dd, m)
    except ValueError:
        return str(d)


def month_vn(m):
    try:
        y, mo = str(m).split("-")[:2]
        return "%s/%s" % (mo, y)
    except ValueError:
        return str(m)


def e(s):
    return html.escape("" if s is None else str(s), quote=False)


def first_sentence(t):
    t = (t or "").strip()
    m = re.search(r"(.+?[.!?])(\s|$)", t)
    return m.group(1) if m else t


# =========================================================================== đọc dữ liệu
def load(path, required=True):
    if not path.exists():
        if required:
            raise ReportError("Thiếu %s. Chạy skill kpi-driver-analysis trước." % path)
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def resolve(ref, docs):
    parts = str(ref or "").split(".")
    if not parts or parts[0] not in docs:
        return None
    cur = docs[parts[0]]
    for p in parts[1:]:
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        elif isinstance(cur, list) and p.isdigit() and int(p) < len(cur):
            cur = cur[int(p)]
        else:
            return None
    return cur


class Ctx:
    """Mọi thứ các khối cần: dữ liệu, nhãn, đơn vị, kỳ."""

    def __init__(self, project):
        a = Path(project) / "analysis"
        self.project = Path(project)
        self.fr = load(a / "framing.json")
        self.desc = load(a / "descriptive.json")
        self.diag = load(a / "diagnostic.json")
        self.fnd = load(a / "findings.json")
        self.ctx = load(a / "context.json", required=False)
        self.docs = {"descriptive": self.desc, "diagnostic": self.diag, "framing": self.fr}
        meta = self.desc.get("meta", {})
        self.meta = meta
        self.labels = dict(meta.get("labels") or {})
        self.units = dict(meta.get("units") or {})
        for m in self.fr.get("metrics", []):
            self.labels.setdefault(m["id"], m.get("label", m["id"]))
            self.units.setdefault(m["id"], m.get("unit", "number"))
        self.kpis = list(self.fr.get("kpis") or meta.get("kpis") or [])
        per = self.fr.get("periods") or meta.get("periods") or {}
        self.cur = (per.get("current") or {}).get("label", "kỳ hiện tại")
        self.base = (per.get("baseline") or {}).get("label", "kỳ so sánh")
        self.periods = per
        self.ov = self.desc.get("overview", {})
        self.collabels = dict(self.fr.get("column_labels") or {})
        self.collabels.update(meta.get("column_labels") or {})
        self.good = {m["id"]: m.get("good", "up") for m in self.fr.get("metrics", [])}
        self.good.update(meta.get("good") or {})

    def label(self, mid):
        return self.labels.get(mid, mid)

    def col(self, name):
        """Tên tiếng Việt của một cột hoặc chiều (column_labels), không có thì giữ tên cột."""
        return self.collabels.get(name, name)

    def bad(self, mid, d):
        """True khi mức thay đổi d đi ngược chiều tốt của chỉ số (good: up hoặc down)."""
        if d is None or d == 0:
            return False
        return d > 0 if self.good.get(mid, "up") == "down" else d < 0

    def unit(self, mid):
        return self.units.get(mid, "number")


# =========================================================================== SVG
def _wrap(text, maxch, lines=2):
    words, out, cur = str(text).split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > maxch:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][:max(1, maxch - 1)] + "…"
    return [o if len(o) <= maxch + 2 else o[:maxch] + "…" for o in out]


def _tick(x, y, text, maxch, cls="c-tick", extra=None):
    lines = _wrap(text, maxch)
    if extra:
        lines.append(extra)
    if len(lines) == 1:
        return '<text x="%.1f" y="%.1f" text-anchor="middle" class="%s">%s</text>' % (x, y, cls, e(lines[0]))
    sp = "".join('<tspan x="%.1f" dy="%s">%s</tspan>' % (x, "0" if i == 0 else "13", e(t)) for i, t in enumerate(lines))
    return '<text x="%.1f" y="%.1f" text-anchor="middle" class="%s">%s</text>' % (x, y, cls, sp)


def svg_bars(labels, vals, fmt, hi=(), ref=None, w=640, h=260, band=None, mean=None, sub=None, all_values=None,
             bad=None, val_idx=None):
    """Cột. hi = chỉ số cột tô màu (đỏ khi âm, xanh khi dương), ref = cột tham chiếu.
    band = (dưới, trên) vẽ dải nền, mean = đường trung bình, sub = dòng phụ dưới nhãn.
    bad = cột tô màu nào là xấu (đỏ): None theo dấu, True/False cho mọi cột, hoặc hàm của giá trị.
    ref = một chỉ số hoặc tập chỉ số cột tham chiếu. val_idx = chỉ ghi số trên các cột này."""
    refs = set(ref) if isinstance(ref, (set, tuple, list)) else ({ref} if ref is not None else set())
    pairs = [(l, v) for l, v in zip(labels, vals)]
    vs = [v for _, v in pairs if v is not None]
    if not vs:
        return None
    n = len(pairs)
    ml, mr, top = 16, (78 if band else 16), 30
    bot = 34 + (13 if sub else 0)
    ext = vs + ([band[0], band[1]] if band else []) + ([mean] if mean is not None else [])
    lo, hv = min(0, min(ext)), max(0, max(ext))
    span = (hv - lo) or 1
    hv += span * 0.12
    lo -= span * (0.14 if lo < 0 else 0)
    span = hv - lo

    def Y(v):
        return top + (hv - v) / span * (h - top - bot)
    z = Y(0)
    bw = (w - ml - mr) / n
    show_val = all_values if all_values is not None else n <= 16
    step = max(1, int(math.ceil(n / 14.0)))
    maxch = max(4, int(bw / 7))
    out = ['<svg viewBox="0 0 %d %d" role="img">' % (w, h)]
    if band:
        y1, y2 = Y(band[1]), Y(band[0])
        out.append('<rect x="%d" y="%.1f" width="%d" height="%.1f" class="c-band"/>' % (ml, y1, w - ml - mr, max(y2 - y1, 1)))
        out.append('<text x="%d" y="%.1f" class="c-band-t">+2σ %s</text>' % (w - mr + 6, y1 + 4, e(fmt(band[1]))))
        out.append('<text x="%d" y="%.1f" class="c-band-t">%s2σ %s</text>' % (w - mr + 6, y2 + 4, MINUS, e(fmt(band[0]))))
    if mean is not None:
        out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" class="c-mean"/>' % (ml, w - mr, Y(mean), Y(mean)))
    out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" class="c-base"/>' % (ml, w - mr, z, z))
    for i, (lab, v) in enumerate(pairs):
        x = ml + i * bw + bw * .2
        cx = x + bw * .3
        if v is not None:
            y0, y1 = (Y(v), z) if v >= 0 else (z, Y(v))
            red = bad(v) if callable(bad) else (v < 0 if bad is None else bool(bad))
            if i in hi:
                cls = "c-neg" if red else "c-hi"
            else:
                cls = "c-ref" if i in refs else "c-bar"
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" class="%s"/>'
                       % (x, y0, bw * .6, max(y1 - y0, 1), cls))
            if (i in val_idx) if val_idx is not None else (show_val or (i in hi and (n <= 16 or i == max(hi)))):
                ty = Y(v) - 8 if v >= 0 else Y(v) + 16
                if bw < 56 and i % 2:                      # cột hẹp: so le nhãn để số kề nhau không chồng
                    ty += -13 if v >= 0 else 13
                vc = (" c-val-neg" if red else " c-val-hi") if i in hi else ""
                out.append('<text x="%.1f" y="%.1f" text-anchor="middle" class="c-val%s">%s</text>' % (cx, ty, vc, e(fmt(v))))
        if i % step == 0 or (i in hi and n <= 14):
            out.append(_tick(cx, h - bot + 22, lab, maxch, extra=(sub[i] if sub else None)))
    out.append("</svg>")
    return "".join(out)


def svg_diverge(rows, fmt, w=640):
    """Thanh hai phía quanh 0. rows = [(nhãn, giá trị, class)]; class: neg, hi, pos, bar."""
    rows = [r for r in rows if r[1] is not None]
    if not rows:
        return None
    rh = 36
    ml = int(min(230, max(96, 7.4 * max(len(str(r[0])) for r in rows) + 16)))
    h = rh * len(rows) + 14
    vmax = (max(abs(r[1]) for r in rows) or 1) * 1.45
    half = (w - ml - 16) / 2
    mid = ml + half
    out = ['<svg viewBox="0 0 %d %d" role="img">' % (w, h),
           '<line x1="%.1f" x2="%.1f" y1="2" y2="%d" class="c-zero"/>' % (mid, mid, h - 4)]
    for i, (lab, d, cls) in enumerate(rows):
        y = 6 + i * rh
        bw = half * abs(d) / vmax
        x = mid - bw if d < 0 else mid
        strong = cls in ("neg", "hi")
        out.append('<text x="0" y="%.1f" class="c-axis%s">%s</text>' % (y + 16, " c-axis-hi" if strong else "", e(lab)))
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="18" rx="3" class="c-%s"/>' % (x, y + 3, max(bw, 1.5), cls))
        tx, anc = (x - 8, "end") if d < 0 else (x + bw + 8, "start")
        vc = (" c-val-neg" if cls == "neg" else " c-val-hi") if strong else ""
        out.append('<text x="%.1f" y="%.1f" text-anchor="%s" class="c-val%s">%s</text>' % (tx, y + 16, anc, vc, e(fmt(d))))
    out.append("</svg>")
    return "".join(out)


def svg_control(labels, vals, lower, upper, mean, fmt, w=640, h=260):
    """Đường theo tuần trên dải ±2σ. Điểm ngoài dải tô đỏ và ghi số."""
    pts = [(l, v) for l, v in zip(labels, vals) if v is not None]
    if not pts:
        return None
    ml, mr, top, bot = 16, 84, 24, 34
    ext = [v for _, v in pts] + [lower, upper, mean]
    lo, hv = min(ext), max(ext)
    pad = (hv - lo) * 0.1 or 1
    lo, hv = lo - pad, hv + pad

    def Y(v):
        return top + (hv - v) / (hv - lo) * (h - top - bot)
    n = len(pts)
    stepx = (w - ml - mr) / max(n, 1)
    X = [ml + stepx * (i + .5) for i in range(n)]
    out = ['<svg viewBox="0 0 %d %d" role="img">' % (w, h)]
    y1, y2 = Y(upper), Y(lower)
    out.append('<rect x="%d" y="%.1f" width="%d" height="%.1f" class="c-band"/>' % (ml, y1, w - ml - mr, y2 - y1))
    out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" class="c-mean"/>' % (ml, w - mr, Y(mean), Y(mean)))
    out.append('<text x="%d" y="%.1f" class="c-band-t">+2σ %s</text>' % (w - mr + 6, y1 + 4, e(fmt(upper))))
    out.append('<text x="%d" y="%.1f" class="c-band-t">%s2σ %s</text>' % (w - mr + 6, y2 + 4, MINUS, e(fmt(lower))))
    out.append('<polyline points="%s" class="c-line"/>' % " ".join("%.1f,%.1f" % (X[i], Y(v)) for i, (_, v) in enumerate(pts)))
    step = max(1, int(math.ceil(n / 13.0)))
    for i, (lab, v) in enumerate(pts):
        outside = v > upper or v < lower
        out.append('<circle cx="%.1f" cy="%.1f" r="4" class="%s"/>' % (X[i], Y(v), "c-dot-out" if outside else "c-dot"))
        if outside:
            ty = Y(v) - 10 if v > upper else Y(v) + 18
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle" class="c-val c-val-neg">%s</text>' % (X[i], ty, e(fmt(v))))
        if i % step == 0:
            out.append('<text x="%.1f" y="%d" text-anchor="middle" class="c-tick">%s</text>' % (X[i], h - 12, e(lab)))
    out.append("</svg>")
    return "".join(out)


def svg_bridge(tree, w=640, h=270):
    """Cầu cho cây op=sum: gốc kỳ so sánh, từng nhánh, gốc kỳ hiện tại."""
    unit = tree.get("unit", "number")
    kids = [c for c in tree.get("children", []) if c.get("delta") is not None]
    a, b = tree.get("baseline"), tree.get("current")
    if a is None or b is None or not kids:
        return None, None
    levels, lv = [a], a
    for c in kids:
        lv += c["delta"]
        levels.append(lv)
    levels.append(b)
    mn, mx = min(levels + [0]), max(levels)
    lo, note = 0.0, None
    if min(levels) > 0:
        rng = max(levels) - min(levels)
        if rng < 0.3 * max(levels):
            raw = min(levels) - max(rng * 0.8, max(levels) * 0.01)
            mag = 10 ** math.floor(math.log10(abs(raw))) if raw else 1
            lo = math.floor(raw / (mag / 10.0)) * (mag / 10.0)
            note = lo
        mn = lo
    elif max(levels) < 0:
        mx = 0
    hv = mx + (mx - mn) * 0.12
    top, bot = 30, 46

    def Y(v):
        return top + (hv - v) / ((hv - mn) or 1) * (h - top - bot)
    steps = [(tree.get("_base_label", "Kỳ so sánh"), a, None)] + [(c.get("label", c.get("metric")), c["delta"], c) for c in kids] \
        + [(tree.get("_cur_label", "Kỳ hiện tại"), b, None)]
    n = len(steps)
    slot = (w - 20) / n
    bw = min(96, slot * .62)
    out = ['<svg viewBox="0 0 %d %d" role="img">' % (w, h)]
    level = a
    for i, (lab, v, c) in enumerate(steps):
        x = 10 + i * slot + (slot - bw) / 2
        if c is None:
            y0 = Y(v)
            base_y = Y(max(lo, 0) if note is None else lo)
            yt, yb = min(y0, base_y), max(y0, base_y)
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" class="%s"/>'
                       % (x, yt, bw, max(yb - yt, 1), "c-ref" if i == 0 else "c-hi"))
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle" class="c-val%s">%s</text>'
                       % (x + bw / 2, yt - 8, " c-val-hi" if i else "", e(fv(v, unit))))
            level = v
        else:
            y0, y1 = Y(level), Y(level + v)
            yt, yb = min(y0, y1), max(y0, y1)
            isbad = tree["_bad"](c.get("metric"), v) if tree.get("_bad") else v < 0
            cls = "c-neg" if isbad else "c-pos"
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" class="%s"/>' % (x, yt, bw, max(yb - yt, 2), cls))
            ty = yb + 16 if v < 0 else yt - 8
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle" class="c-val%s">%s</text>'
                       % (x + bw / 2, ty, " c-val-neg" if isbad else "", e(fdelta(v, unit))))
            level += v
        if i < n - 1:
            out.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" class="c-link"/>' % (x + bw, x + slot, Y(level), Y(level)))
        out.append(_tick(x + bw / 2, h - bot + 20, lab, max(8, int(slot / 6.8))))
    out.append("</svg>")
    return "".join(out), note


def svg_pareto(items, fmt, n80=None, w=640):
    """Pareto nằm ngang: mỗi nhóm một thanh theo giá trị, chữ bên phải là tỷ trọng và lũy kế.
    Các nhóm tới mốc 80% tô màu."""
    rows = [r for r in items if r.get("value") is not None]
    if not rows:
        return None
    rh = 30
    ml = int(min(220, max(90, 7.2 * max(len(str(r.get("item", ""))) for r in rows) + 14)))
    mr = 170
    h = rh * len(rows) + 10
    vmax = max(abs(r["value"]) for r in rows) or 1
    out = ['<svg viewBox="0 0 %d %d" role="img">' % (w, h)]
    for i, r in enumerate(rows):
        y = 4 + i * rh
        bw = (w - ml - mr - 64) * max(r["value"], 0) / vmax
        top = n80 is not None and i < n80
        out.append('<text x="0" y="%.1f" class="c-axis%s">%s</text>' % (y + 15, " c-axis-hi" if top else "", e(_wrap(r.get("item", ""), 30, 1)[0])))
        out.append('<rect x="%d" y="%.1f" width="%.1f" height="16" rx="3" class="%s"/>' % (ml, y + 3, max(bw, 1.5), "c-hi" if top else "c-bar"))
        out.append('<text x="%.1f" y="%.1f" class="c-val%s">%s</text>' % (ml + bw + 8, y + 15, " c-val-hi" if top else "", e(fmt(r["value"]))))
        out.append('<text x="%d" y="%.1f" text-anchor="end" class="c-tick">%s%% · lũy kế %s%%</text>'
                   % (w - 4, y + 15, vn(r.get("share") or 0, 1), vn(r.get("cumulative") or 0, 1)))
    out.append("</svg>")
    return "".join(out)


# =========================================================================== khối HTML
def head(eyebrow, title, lead=None):
    return ('<header class="sec-head"><p class="eyebrow">%s</p><h2>%s</h2>%s</header>'
            % (e(eyebrow), e(title), '<p class="lead">%s</p>' % e(lead) if lead else ""))


def card(title, meta, body, cap=None):
    return ('<figure class="card fig"><div class="fig-head"><p class="fig-title">%s</p><span class="fig-meta">%s</span></div>'
            '%s%s</figure>' % (e(title), e(meta or ""), body, "<figcaption>%s</figcaption>" % e(cap) if cap else ""))


def chart(svg):
    return '<div class="chart">%s</div>' % svg if svg else '<p class="empty">Chưa có dữ liệu để vẽ hình này.</p>'


def points(title, items, foot=None, wide=False):
    li = "".join('<li><span class="pt-k">%s</span><span class="pt-v">%s</span></li>' % (k, v) for k, v in items)
    return ('<aside class="card points%s"><p class="label">%s</p><ul>%s</ul>%s</aside>'
            % (" wide" if wide else "", e(title), li, '<p class="pt-foot">%s</p>' % e(foot) if foot else ""))


def tabs(fid, items):
    """items = [(nhãn tab, tiêu đề, meta, thân hình (html), chú thích)]"""
    t = "".join('<button class="tab" role="tab" aria-selected="%s"%s>%s</button>'
                % ("true" if i == 0 else "false", "" if i == 0 else ' tabindex="-1"', e(it[0])) for i, it in enumerate(items))
    p = "".join('<div class="tpanel" role="tabpanel"%s><div class="fig-head"><p class="fig-title">%s</p><span class="fig-meta">%s</span></div>'
                '%s%s</div>' % ("" if i == 0 else " hidden", e(it[1]), e(it[2]), it[3],
                                "<figcaption>%s</figcaption>" % e(it[4]) if it[4] else "")
                for i, it in enumerate(items))
    return '<figure class="card fig tabfig" id="%s"><div class="tabs" role="tablist">%s</div>%s</figure>' % (fid, t, p)


def table(headers, rows, num_cols=(), hl_rows=(), wrap_card=True):
    th = "".join('<th%s>%s</th>' % (' class="num"' if i in num_cols else "", e(h)) for i, h in enumerate(headers))
    trs = []
    for r_i, r in enumerate(rows):
        tds = "".join('<td%s>%s</td>' % (' class="num"' if i in num_cols else "", c) for i, c in enumerate(r))
        trs.append('<tr%s>%s</tr>' % (' class="hl"' if r_i in hl_rows else "", tds))
    t = "<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (th, "".join(trs))
    return '<div class="card tbl">%s</div>' % t if wrap_card else '<div class="tbl">%s</div>' % t


def chip(text, cls, kind="verd"):
    return '<span class="%s %s">%s</span>' % (kind, cls, e(text))


def grid(blocks, cls="grid2 even"):
    blocks = [b for b in blocks if b]
    if not blocks:
        return ""
    if len(blocks) == 1:
        return blocks[0]
    return '<div class="%s">%s</div>' % (cls, "".join(blocks))


# =========================================================================== view cho evidence
def _period_months(c):
    p = c.periods.get("current") or {}
    return str(p.get("start", ""))[:7], str(p.get("end", ""))[:7]


def view_diverge(c, data, ref):
    parts = ref.split(".")
    kpi = parts[-1] if len(parts) >= 4 else (c.kpis[0] if c.kpis else "")
    dim = parts[-2] if len(parts) >= 4 else ""
    unit = c.unit(kpi)
    rows = [r for r in data if isinstance(r, dict)]
    key = "delta_pts" if unit == "pct" else "delta"
    total = delta_of(c.ov.get(kpi, {}), unit) or -1
    rows.sort(key=lambda r: (r.get(key) or 0) * (1 if total < 0 else -1))
    iso = (((c.diag.get("isolate") or {}).get("by_kpi") or {}).get(kpi) or {}).get("is_is_not", {}).get(dim, {})
    is_set = set(iso.get("is") or [])
    fallback = not is_set and bool(rows)        # chiều không có nhóm LÀ: không tô nhóm nào
    out = []
    for r in rows:
        d = r.get(key)
        if d is None:
            continue
        cls = ("neg" if c.bad(kpi, d) else "hi") if r.get("segment") in is_set else ("bar" if c.bad(kpi, d) else "pos")
        out.append((r.get("segment", ""), d, cls))
    f = scaled([o[1] for o in out], unit, signed=True)
    svg = svg_diverge(out, f)
    cap = None
    if rows and rows[0].get(key) is not None:
        r0 = rows[0]
        cap = "%s %s nhiều nhất: %s" % (r0.get("segment"), verb(r0.get(key)), f(r0.get(key)))
        if r0.get("delta_pct") is not None and unit != "pct":
            cap += " (%s%%)" % sg(r0["delta_pct"], 1)
        cap += "."
    return svg, "%s nhiều nhất trước" % verb(total), cap


def _label_value(item):
    lab = next((item.get(k) for k in ("label", "segment", "item", "bin", "month", "week") if item.get(k) is not None), "")
    val = next((item.get(k) for k in ("value", "delta", "y_mean", "growth", "current") if isinstance(item.get(k), (int, float))), None)
    return str(lab), val


def view_bars(c, data, ref):
    if isinstance(data, dict):
        pairs = [(k, v) for k, v in data.items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    else:
        pairs = [_label_value(i) for i in data if isinstance(i, dict)]
    pairs = [p for p in pairs if p[1] is not None]
    if not pairs:
        return None, "", None
    vals = [v for _, v in pairs]
    idx = max(range(len(vals)), key=lambda i: abs(vals[i]))
    return svg_bars([p[0] for p in pairs], vals, num, hi=(idx,)), "", None


def view_trend(c, data, ref):
    parts = ref.split(".")
    kpi = parts[-1]
    unit = c.unit(kpi)
    rows = [r for r in data if isinstance(r, dict)]
    weekly = ".weekly." in ref
    rows = rows[-26:] if weekly else rows[-24:]
    s, en = _period_months(c)
    p = c.periods.get("current") or {}
    labels, vals, hi = [], [], []
    per_day = any(r.get("per_day") is not None for r in rows)
    for i, r in enumerate(rows):
        if weekly:
            labels.append(week_label(r.get("week")))
            inside = str(p.get("start", "")) <= str(r.get("week", "")) <= str(p.get("end", ""))
        else:
            labels.append(month_label(r.get("month")))
            inside = s <= str(r.get("month", "")) <= en
        vals.append(r.get("per_day") if per_day else r.get("value"))
        if inside:
            hi.append(i)
    down = c.bad(kpi, delta_of(c.ov.get(kpi, {}), unit))
    svg = svg_bars(labels, vals, lambda v: fv(v, unit), hi=tuple(hi), bad=down)
    meta = ("theo tuần" if weekly else "theo tháng") + (", mỗi ngày" if (per_day or weekly) and unit != "pct" else "")
    cap = "Cột tô màu thuộc %s." % c.cur if hi else None
    return svg, meta, cap


def history_values(hist):
    """Giá trị cùng kỳ các năm. Kỳ dài ngắn khác nhau và có per_day thì dùng per_day."""
    days = {h.get("days") for h in hist if h.get("days")}
    per_day = len(days) > 1 and bool(hist) and all(h.get("per_day") is not None for h in hist)
    return [h.get("per_day") if per_day else h.get("value") for h in hist], per_day


def history_text(hist, unit, per_day):
    if per_day:
        return ", ".join("%s đạt %s mỗi ngày (%s ngày)" % (h.get("label"), fv(h.get("per_day"), unit), vn(h.get("days"), 0))
                         for h in hist)
    return ", ".join("%s đạt %s" % (h.get("label"), fv(h.get("value"), unit)) for h in hist)


def view_history(c, data, ref):
    rows = [r for r in data if isinstance(r, dict)]
    kpi = ref.split(".")[-1]
    unit = c.unit(kpi)
    labels = [r.get("label", "") for r in rows]
    vals, per_day = history_values(rows)
    n = len(rows)
    down = c.bad(kpi, delta_of(c.ov.get(kpi, {}), unit))
    svg = svg_bars(labels, vals, lambda v: fv(v, unit), hi=(n - 1,) if n else (), ref=n - 2 if n > 1 else None, h=230, bad=down)
    cap = (history_text(rows, unit, per_day) + ".") if rows else None
    if rows and per_day:
        cap += " Các kỳ dài ngắn khác nhau nên hình so theo ngày."
    return svg, "cùng kỳ các năm" + (", mỗi ngày" if per_day else ""), cap


def _confirm_kpi(ref):
    parts = ref.split(".")
    return parts[2] if len(parts) > 2 else ""


def control_chart(c, kpi, conf):
    ctl = (conf or {}).get("control") or {}
    unit = c.unit(kpi)
    pts = [p for p in ctl.get("points", []) if p.get("value") is not None]
    fmt = (lambda v: fv(v, unit))
    if not pts:
        return None, None
    labels = [week_label(p.get("week")) for p in pts]
    vals = [p["value"] for p in pts]
    if ctl.get("mean") is None:
        return svg_bars(labels, vals, fmt), "Chưa đủ tuần lịch sử để dựng dải dao động, hình chỉ có giá trị từng tuần."
    svg = svg_control(labels, vals, ctl["lower2"], ctl["upper2"], ctl["mean"], fmt)
    cap = ("Dải ±2σ dựng từ %d tuần trước kỳ (%s đến %s), đường nét đứt là bình quân %s. "
           "%d trên %d tuần nằm ngoài dải, chuỗi cùng phía dài nhất %d tuần." % (
               ctl.get("baseline_weeks", 0), date_vn((ctl.get("window") or {}).get("start")),
               date_vn((ctl.get("window") or {}).get("end")), fmt(ctl["mean"]),
               ctl.get("points_outside_2sd", 0), len(pts), ctl.get("longest_run_same_side", 0)))
    return svg, cap


def yoy_chart(c, kpi, conf):
    y = (conf or {}).get("yoy_growth") or {}
    pts = y.get("points") or []
    if not pts or y.get("mean") is None:
        return None, None
    u = y.get("unit", "%")
    fmt = (lambda v: sg(v, 2 if u.strip() == "điểm" else 1) + u)
    breaks = set(y.get("breaks") or [])
    base = [p for p in (y.get("baseline_points") or []) if p.get("growth") is not None]
    allp = base + pts
    nb = len(base)
    labels = [month_label(p.get("month")) for p in allp]
    vals = [p.get("growth") for p in allp]
    hi = tuple(i for i, p in enumerate(allp) if i >= nb and p.get("month") in breaks)
    cur_idx = set(range(nb, len(allp)))
    # tháng dựng dải: xám, tháng của kỳ: xanh nhạt, tháng vượt dải: đỏ khi xấu, xanh khi tốt
    svg = svg_bars(labels, vals, fmt, hi=hi, ref=cur_idx - set(hi), band=(y["lower2"], y["upper2"]), mean=y["mean"],
                   h=250, bad=lambda v: c.bad(kpi, v), val_idx=cur_idx)
    w = y.get("window") or {}
    cap = "Dải ±2σ dựng từ %d tháng, %s đến %s, đường nét đứt là bình quân %s. Tháng vượt dải: %s." % (
        y.get("baseline_months", 0), month_vn(w.get("start")), month_vn(w.get("end")), fmt(y["mean"]),
        join_vi([month_vn(b) for b in y.get("breaks")]) if breaks else "không có")
    if base:
        cap += " Cột xám là %d tháng dựng dải, cột màu là các tháng của %s." % (nb, c.cur)
    return svg, cap


def view_control(c, data, ref):
    kpi = _confirm_kpi(ref)
    svg, cap = control_chart(c, kpi, data)
    return svg, "dải dao động theo tuần", cap


def tree_figure(c, t, w=640):
    """Trả về (svg, meta, caption) cho một cây đã tính. w lớn hơn khi hình chiếm cả hàng."""
    unit = t.get("unit", "number")
    kids = t.get("children") or []
    root = "%s %s" % (t.get("label", t.get("metric")), chg(t, unit))
    if t.get("op") == "sum":
        tt = dict(t, _base_label=c.base, _cur_label=c.cur, _bad=c.bad)
        svg, note = svg_bridge(tt, w=w)
        parts = ["%s %s %s" % (k.get("label") if j == 0 else lc(k.get("label")), verb(k.get("delta")),
                               fdelta(abs(k.get("delta") or 0), unit).lstrip("+"))
                 for j, k in enumerate(kids) if k.get("delta") is not None]
        cap = cap1(", ".join(parts)) + "." if parts else ""
        if note is not None:
            cap += " Trục dọc bắt đầu từ %s." % (vn(note, 1) + "%" if unit == "pct" else fv(note, unit))
        meta = "điểm %" if unit == "pct" else "đóng góp"
    else:
        rows = []
        for k in kids:
            s = k.get("contribution_share")
            if s is None:
                continue
            same = s > 0
            cls = ("neg" if c.bad(t.get("metric"), t.get("delta")) else "hi") if same else \
                ("bar" if c.bad(k.get("metric"), k.get("delta")) else "pos")
            rows.append((k.get("label", k.get("metric")), s, cls))
        svg = svg_diverge(rows, lambda v: sg(v, 0) + "%", w=w)
        parts = ["%s %s" % (k.get("label"), chg(k, k.get("unit", "number"))) for k in kids]
        cap = "Gốc: %s. Nhánh: %s. Đóng góp tính theo log của từng nhánh, cộng lại 100%%." % (root, join_vi(parts))
        meta = "đóng góp, % mức thay đổi"
    if t.get("identity_ok") is False:
        cap = "Cây chưa khớp công thức (identity_ok sai), chưa dùng để kết luận. " + cap
    return svg, meta, cap


def view_tree(c, data, ref):
    return tree_figure(c, data)


def view_table(c, data, ref):
    parts = ref.split(".")
    kpi = parts[-1] if len(parts) >= 4 else ""
    unit = c.unit(kpi)
    rows = []
    data = data if isinstance(data, list) else []
    fl = scaled([r.get(k) for r in data for k in ("baseline", "current")], unit)
    fd = scaled([r.get("delta") for r in data], unit, signed=True)
    for r in data:
        rows.append([e(r.get("segment", "")), fl(r.get("baseline")), fl(r.get("current")),
                     fd(r.get("delta")),
                     (sg(r.get("delta_pct"), 1) + "%") if r.get("delta_pct") is not None else "n/a",
                     (vn(r.get("contribution_pct"), 0) + "%") if r.get("contribution_pct") is not None else "n/a"])
    body = table([c.col(parts[-2]) if len(parts) >= 4 else "Nhóm", c.base, c.cur, "Thay đổi", "% thay đổi", "Đóng góp"], rows, num_cols=(1, 2, 3, 4, 5), wrap_card=False)
    return body, "bảng nhóm", "Đóng góp là phần trăm mức thay đổi của tổng. Nhóm đi ngược chiều có đóng góp âm."


def view_bins(c, data, ref):
    bins = data.get("bins") or []
    if not bins:
        return None, "theo khoảng", "Chưa đủ dòng để chia khoảng."
    pct = data.get("y_binary_as_pct")
    fmt = (lambda v: vn(v, 2) + ("%" if pct else ""))
    vals = [b.get("y_mean") for b in bins]
    r = data.get("pearson")
    ok = [i for i, v in enumerate(vals) if v is not None]
    hi = ()
    if ok and r is not None and abs(r) >= 0.3:          # chỉ tô khi tương quan từ mức vừa trở lên
        pick = min if r < 0 else max
        hi = (pick(ok, key=lambda i: vals[i]),)
    blabels = [str(b.get("bin")).replace("-", "\u2013") for b in bins]          # 0-2 thành 0–2
    svg = svg_bars(blabels, vals, fmt, hi=hi, w=560, h=250,
                   bad=(r is not None and r < 0))
    cap = "%s theo khoảng %s. " % (c.col(data.get("y")), lc(c.col(data.get("x"))))
    if r is not None:
        cap += "Tương quan r = %s (Pearson), %s (Spearman), trên %s dòng." % (vn(r, 3), vn(data.get("spearman"), 3), vn(data.get("n"), 0))
    if pct:
        cap += " Cột 0/1 ghi dưới dạng tỷ lệ %."
    return svg, "%" if pct else "bình quân", cap


def bins_title(c, data):
    """Tiêu đề tự sinh cho view bins: "<nhãn y> theo <nhãn x>", vd Tỷ lệ duyệt theo thu nhập khai báo."""
    y, x = c.col(data.get("y")), lc(c.col(data.get("x")))
    return ("Tỷ lệ %s theo %s" % (lc(y), x)) if data.get("y_binary_as_pct") else ("%s bình quân theo %s" % (y, x))


def view_pairs(c, data, ref):
    xl, yl = data.get("x_label", data.get("x")), data.get("y_label", data.get("y"))
    xu, yu = c.unit(data.get("x", "")), c.unit(data.get("y", ""))
    rows, hl = [], []
    src = data.get("rows") or []
    fx = scaled([r.get(k) for r in src for k in ("x_baseline", "x_current")], xu)
    fy = scaled([r.get(k) for r in src for k in ("y_baseline", "y_current")], yu)
    fr = scaled([r.get(k) for r in src for k in ("x_per_y_baseline", "x_per_y_current")], "number")
    for i, r in enumerate(src):
        if (r.get("x_delta_pct") or 0) < 0 and (r.get("y_delta_pct") or 0) < 0:
            hl.append(i)
        rows.append([e(r.get("segment", "")),
                     "%s → %s" % (fx(r.get("x_baseline")), fx(r.get("x_current"))),
                     (sg(r.get("x_delta_pct"), 1) + "%") if r.get("x_delta_pct") is not None else "không có",
                     "%s → %s" % (fy(r.get("y_baseline")), fy(r.get("y_current"))),
                     (sg(r.get("y_delta_pct"), 1) + "%") if r.get("y_delta_pct") is not None else "không có",
                     ("%s → %s" % (fr(r.get("x_per_y_baseline")), fr(r.get("x_per_y_current"))))
                     if r.get("x_per_y_baseline") else "không có"])
    body = table([c.col(data.get("dimension", "Nhóm")), xl, "% đổi", yl, "% đổi", "%s trên mỗi %s" % (xl, lc(yl))], rows,
                 num_cols=(1, 2, 3, 4, 5), hl_rows=hl, wrap_card=False)
    cap = None
    if data.get("r_of_changes") is not None:
        cap = "Tương quan giữa mức đổi của %s và mức đổi của %s: r = %s trên %d nhóm có đủ hai số. Dòng tô màu là nhóm giảm cả hai." % (
            lc(xl), lc(yl), vn(data["r_of_changes"], 2), data.get("n_segments", 0))
    return body, "theo %s" % lc(c.col(data.get("dimension", "nhóm"))), cap


def view_pareto(c, data, ref):
    kpi = ref.split(".")[-1]
    unit = c.unit(kpi)
    top = data.get("top") or []
    svg = svg_pareto(top, scaled([r.get("value") for r in top], unit), n80=data.get("n_for_80pct"))
    parts = ref.split(".")
    noun = lc(c.col(parts[2])) if len(parts) >= 4 else "nhóm"
    cap = "%s trên %s %s tạo 80%% %s, các nhóm này được tô màu. %s nhóm đầu (20%% số nhóm) chiếm %s%%. Hình hiện tối đa 10 nhóm đầu." % (
        vn(data.get("n_for_80pct"), 0), vn(data.get("items"), 0), noun, lc(c.label(kpi)),
        vn(data.get("top_20pct_items"), 0), vn(data.get("top_20pct_share"), 1))
    return svg, "lũy kế", cap


def view_generic(c, data, ref):
    """Bảng thường cho view lạ hoặc khi view chính hỏng."""
    if isinstance(data, list) and data and isinstance(data[0], dict):
        keys = []
        for r in data[:30]:
            for k in r:
                if k not in keys and not isinstance(r[k], (dict, list)):
                    keys.append(k)
        keys = keys[:7]
        rows = [[e(num(r.get(k)) if isinstance(r.get(k), (int, float)) and not isinstance(r.get(k), bool) else r.get(k, ""))
                 for k in keys] for r in data[:30]]
        return table(keys, rows, wrap_card=False), "bảng", None
    if isinstance(data, dict):
        def brief(v):
            if isinstance(v, bool) or v is None:
                return str(v)
            if isinstance(v, (int, float)):
                return num(v)
            if isinstance(v, dict):
                sc = [(k2, v2) for k2, v2 in v.items() if not isinstance(v2, (dict, list))][:6]
                return ", ".join("%s %s" % (k2, brief(v2)) for k2, v2 in sc) or "%d khóa" % len(v)
            if isinstance(v, list):
                return "%d mục" % len(v)
            return str(v)
        rows = [[e(k), e(brief(v))] for k, v in list(data.items())[:30]]
        return table(["Khóa", "Giá trị"], rows, wrap_card=False), "bảng", None
    return '<p class="empty">%s</p>' % e(num(data) if isinstance(data, (int, float)) else data), "", None


VIEWS = {"diverge": view_diverge, "bars": view_bars, "trend": view_trend, "history": view_history,
         "control": view_control, "tree": view_tree, "table": view_table, "bins": view_bins,
         "pairs": view_pairs, "pareto": view_pareto}
TABLE_VIEWS = {"table", "pairs"}


def render_evidence(c, ev):
    """Trả về (html, rộng cả hàng?)."""
    ref, view = ev.get("ref", ""), ev.get("view", "")
    title = ev.get("caption") or ref
    data = resolve(ref, c.docs)
    sentence_cap = None
    if view == "bins" and isinstance(data, dict) and str(ev.get("caption", "")).strip().endswith("."):
        sentence_cap, title = ev["caption"], bins_title(c, data)
    if data is None:
        return card(title, "", '<p class="empty">Không tìm thấy dữ liệu cho ref %s.</p>' % e(ref)), True
    fn = VIEWS.get(view, view_generic)
    try:
        body, meta, cap = fn(c, data, ref)
        wide = view in TABLE_VIEWS or fn is view_generic
    except Exception:  # dữ liệu lệch khỏi hợp đồng: vẫn ra trang, view thành bảng thường
        body, meta, cap = view_generic(c, data, ref)
        wide = True
    is_html_block = bool(body) and body.startswith(("<div", "<p"))
    return card(title, meta, body if is_html_block else chart(body), sentence_cap or cap), wide


# =========================================================================== các section
def mark_numbers(text, c=None):
    """Bọc số % và số điểm trong <b>. Đỏ khi mức đổi đi ngược chiều tốt của chỉ số đứng trước nó
    (meta.good), xanh khi đi đúng chiều. Không nhận ra chỉ số thì coi tăng là tốt."""
    t = e(text)
    names = sorted(((lab.lower(), mid) for mid, lab in (c.labels.items() if c else []) if lab), key=lambda x: -len(x[0]))
    rx = re.compile(r"([+\-%s]?\d{1,3}(?:\.\d{3})+(?:,\d+)?|[+\-%s]?\d+(?:,\d+)?)(%%| điểm)" % (MINUS, MINUS))

    def rep(m):
        before = t[max(0, m.start() - 48):m.start()].lower()
        down = max(before.rfind("giảm"), before.rfind("thấp hơn"), before.rfind("lỗ"))
        up = max(before.rfind("tăng"), before.rfind("cao hơn"))
        neg = m.group(1).startswith(MINUS) or m.group(1).startswith("-") or down > up
        wide = t[max(0, m.start() - 120):m.start()].lower()
        best, mid = -1, None
        for lab, k in names:
            pos = wide.rfind(lab)
            if pos > best:
                best, mid = pos, k
        bad = (c.bad(mid, -1 if neg else 1) if (c and mid) else neg)
        return '<b%s>%s%s</b>' % ("" if bad else ' class="up"', m.group(1), m.group(2))
    return rx.sub(rep, t)


def section_ids(c):
    used, out = set(FIXED_IDS), []
    for i, s in enumerate(c.fnd.get("sections") or []):
        sid = re.sub(r"[^a-z0-9\-]", "-", str(s.get("id") or "phat-hien-%d" % (i + 1)).lower()).strip("-") or "phat-hien-%d" % (i + 1)
        base, k = sid, 2
        while sid in used:
            sid = "%s-%d" % (base, k)
            k += 1
        used.add(sid)
        out.append(sid)
    return out


VN_NUM = {1: "một", 2: "hai", 3: "ba", 4: "bốn", 5: "năm", 6: "sáu", 7: "bảy", 8: "tám", 9: "chín", 10: "mười"}


def word(n, cap=False):
    """Số đếm nhỏ viết bằng chữ như bản thiết kế (ba phát hiện, năm khuyến nghị)."""
    w = VN_NUM.get(n, str(n))
    return w[0].upper() + w[1:] if cap else w


def cap1(s):
    return s[:1].upper() + s[1:] if s else s


def qpart(label):
    """Phần kỳ không có năm: Q1-2024 → Q1. Không nhận ra thì trả nguyên nhãn."""
    m = re.match(r"^([QHT]\d{1,2})[-/ ]\d{4}$", str(label or ""))
    return m.group(1) if m else str(label or "")


def mshort(m):
    """2024-01 → tháng 1/2024"""
    try:
        y, mo = str(m).split("-")[:2]
        return "tháng %d/%s" % (int(mo), y)
    except ValueError:
        return str(m)


def months_join(ms):
    """[2024-02, 2024-03] → tháng 2 và tháng 3/2024 (cùng năm thì ghi năm một lần)."""
    if not ms:
        return ""
    years = {str(m)[:4] for m in ms}
    if len(years) == 1:
        parts = ["tháng %d" % int(str(m)[5:7]) for m in ms]
        parts[-1] += "/" + years.pop()
        return join_vi(parts)
    return join_vi([mshort(m) for m in ms])


def base_metric(c, mid):
    """orders_per_day → orders. Chỉ số không phải per_day giữ nguyên."""
    for m in c.fr.get("metrics", []):
        if m.get("id") == mid and m.get("per_day"):
            return m["per_day"]
    return mid


def product_tree(c):
    for t in (c.diag.get("isolate") or {}).get("trees") or []:
        if t.get("op") == "product" and t.get("children"):
            return t
    return None


def tree_roles(c):
    """(nhánh cùng chiều gốc, nhánh ngược chiều) của cây tích, theo chỉ số gốc (base metric)."""
    t = product_tree(c)
    if not t:
        return None, None
    root = t.get("delta") or 0
    drv = [ch for ch in t["children"] if (ch.get("delta") or 0) * root > 0]
    off = [ch for ch in t["children"] if (ch.get("delta") or 0) * root < 0]
    return (base_metric(c, drv[0]["metric"]) if drv else None), (base_metric(c, off[0]["metric"]) if off else None)


def quarters(c, k):
    return ((c.desc.get("trend") or {}).get("quarterly_yoy") or {}).get(k) or []


def cur_quarter_index(c, q):
    for i, r in enumerate(q):
        if r.get("label") == c.cur:
            return i
    return None


def yoy_of(c, k):
    return ((c.diag.get("confirm") or {}).get(k) or {}).get("yoy_growth") or {}


def additive_kpis(c):
    return [k for k in c.kpis if c.unit(k) != "pct"]


def pct_kpis(c):
    return [k for k in c.kpis if c.unit(k) == "pct"]


def compare_phrase(c):
    return "so với cùng kỳ" if c.periods.get("comparison") == "yoy" else "so với %s" % c.base


def sec_summary(c, sids):
    f = c.fnd
    k0 = c.kpis[0] if c.kpis else None
    title = kpi_summary(c)
    q = quarters(c, k0) if k0 else []
    i = cur_quarter_index(c, q)
    if i is not None and q[i].get("growth") is not None and q[i]["growth"] < 0:
        n = 0
        for r in reversed(q[:i]):
            if r.get("partial") or r.get("growth") is None or r["growth"] <= 0:
                break
            n += 1
        if n >= 2:
            title = "%s là quý giảm đầu tiên sau %s quý tăng trưởng" % (c.cur, word(n))
    out = ['<section class="sec" id="tom-tat">', head("Executive summary", title)]
    out.append('<div class="answer card"><p class="label">Trả lời câu hỏi</p><p class="answer-t">%s</p>%s</div>'
               % (e(f.get("answer")), '<p class="answer-s">%s</p>' % e(f["answer_detail"]) if f.get("answer_detail") else ""))
    cards = []
    for s, sid in zip(f.get("sections") or [], sids):
        k = s.get("kpi")
        if k not in c.kpis:
            ic, icon = "ic-mute", "activity"
        elif s.get("certainty") in LOW_CERT:
            ic, icon = "ic-a3", "alert"
        else:
            ic, icon = "ic-a1", "channels"
        cd = s.get("card") or {}
        cards.append('<a class="card find" href="#%s"><span class="find-ic %s"><i data-i="%s"></i></span><p class="label">%s</p>'
                     '<p class="find-t">%s</p><p class="find-s">%s</p></a>'
                     % (sid, ic, icon, e(sec_label(c, s)), e(cd.get("title") or s.get("title")),
                        e(cd.get("text") or first_sentence(s.get("implication")))))
    if cards:
        out.append('<div class="%s">%s</div>' % ("grid3" if len(cards) not in (2, 4) else "grid2 even", "".join(cards)))
    meta, per = c.meta, c.periods
    pc = per.get("current") or {}
    rows, days = meta.get("rows") or {}, meta.get("days") or {}
    ctx = f.get("context") or {}
    scope = ctx.get("scope") or "%s dòng %s, %s ngày từ %s đến %s" % (
        vn(rows.get("current"), 0), c.cur, vn(days.get("current"), 0), date_vn(pc.get("start")), date_vn(pc.get("end")))
    kind = {"yoy": "cùng kỳ năm trước", "pop": "kỳ liền trước"}.get(per.get("comparison"), "kỳ so sánh")
    compare = ctx.get("comparison") or "%s so với %s, %s" % (c.cur, c.base, kind)
    out.append('<div class="card ctx"><dl><div><dt>Phạm vi</dt><dd>%s</dd></div><div><dt>Kỳ so sánh</dt><dd>%s</dd></div>'
               '<div><dt>Câu hỏi</dt><dd>%s</dd></div><div><dt>Quyết định đang chờ</dt><dd>%s</dd></div></dl></div>'
               % (e(scope), e(compare), e(c.fr.get("question", "")), e(c.fr.get("decision", ""))))
    out.append("</section>")
    return "\n".join(out)


def kpi_summary(c):
    parts = ["%s %s" % (lc(c.label(k)), chg_phrase(c.ov.get(k, {}), c.unit(k))) for k in c.kpis[:3]]
    if not parts:
        return "Kết quả %s so với %s" % (c.cur, c.base)
    return cap1(join_vi(parts) + " so với " + c.base)


def tile_metrics(c):
    ms = [k for k in c.kpis if k in c.ov][:5]
    t = product_tree(c)
    for ch in (t or {}).get("children") or []:
        mid = base_metric(c, ch.get("metric"))
        if mid in c.ov and mid not in ms and len(ms) < 5:
            ms.append(mid)
    for tr in c.fr.get("trees") or []:
        for ch in tr.get("children") or []:
            mid = base_metric(c, ch.get("metric"))
            if mid in c.ov and mid not in ms and len(ms) < 5:
                ms.append(mid)
    return ms


def monthly_caption(c, k):
    """Tháng 1/2024 đạt 3.383 mỗi ngày, cao hơn cùng kỳ 11,5%. Tháng 2 và tháng 3/2024 cùng giảm 16,4% so với cùng kỳ."""
    pts = [p for p in yoy_of(c, k).get("points") or [] if p.get("growth") is not None]
    if not pts:
        return "Cột tô màu thuộc %s." % c.cur
    unit = c.unit(k)
    monthly = {r.get("month"): r for r in ((c.desc.get("trend") or {}).get("monthly") or {}).get(k) or []}
    out = []
    groups = []
    for p in pts:
        key = (p["growth"] > 0, vn(abs(p["growth"]), 1))
        if groups and groups[-1][0] == key:
            groups[-1][1].append(p)
        else:
            groups.append((key, [p]))
    for gi, ((up, val), ps) in enumerate(groups):
        if gi == 0 and len(ps) == 1:
            r = monthly.get(ps[0]["month"]) or {}
            pdv = r.get("per_day")
            if pdv is not None:
                out.append("%s đạt %s mỗi ngày, %s cùng kỳ %s%%." % (cap1(mshort(ps[0]["month"])), fv(pdv, unit),
                                                                     "cao hơn" if up else "thấp hơn", val))
                continue
        if len(ps) > 1:
            out.append("%s cùng %s %s%% %s." % (cap1(months_join([p["month"] for p in ps])), "tăng" if up else "giảm", val,
                                              compare_phrase(c)))
        else:
            out.append("%s %s %s%% %s." % (cap1(mshort(ps[0]["month"])), "tăng" if up else "giảm", val, compare_phrase(c)))
    return " ".join(out)


def history_caption(c, k):
    hist = ((c.desc.get("trend") or {}).get("same_period_history") or {}).get(k) or []
    vals = [h.get("value") for h in hist if h.get("value") is not None]
    unit = c.unit(k)
    if len(vals) >= 3 and all(b < a for a, b in zip(vals, vals[1:])):
        return "%s %s giảm %s năm liên tiếp, từ %s xuống %s." % (c.label(k), qpart(c.cur), word(len(vals) - 1),
                                                                 fv(vals[0], unit), fv(vals[-1], unit))
    if len(vals) >= 3 and all(b > a for a, b in zip(vals, vals[1:])):
        return "%s %s tăng %s năm liên tiếp, từ %s lên %s." % (c.label(k), qpart(c.cur), word(len(vals) - 1),
                                                               fv(vals[0], unit), fv(vals[-1], unit))
    v, pdflag = history_values(hist)
    return history_text(hist, unit, pdflag) + "."


def sec_results(c):
    tiles = []
    for m in tile_metrics(c):
        blk, unit = c.ov[m], c.unit(m)
        d = delta_of(blk, unit)
        cl = "neg" if c.bad(m, d) else ("pos" if d else "")
        tiles.append('<div class="kpi"><span class="label">%s</span><span class="kpi-v">%s</span><span class="kpi-d %s">%s</span></div>'
                     % (e(c.label(m)), e(fv(blk.get("current"), unit)), cl, e(chg(blk, unit))))
    trend = c.desc.get("trend") or {}
    s, en = _period_months(c)
    tab_items = []
    adds = additive_kpis(c)
    if adds:
        k = adds[0]
        unit = c.unit(k)
        hist = (trend.get("same_period_history") or {}).get(k) or []
        monthly = (trend.get("monthly") or {}).get(k) or []
        wins = [(str(h.get("start", ""))[:7], str(h.get("end", ""))[:7]) for h in hist]
        sel = [r for r in monthly if any(a <= str(r.get("month", "")) <= b for a, b in wins)] or monthly[-15:]
        hi = tuple(i for i, r in enumerate(sel) if s <= str(r.get("month", "")) <= en)
        gmap = {p_.get("month"): p_.get("growth") for p_ in yoy_of(c, k).get("points") or []}
        hi_bad = tuple(i for i in hi if gmap.get(sel[i].get("month")) is not None and c.bad(k, gmap[sel[i]["month"]]))
        months_hi = hi
        hi = hi_bad or hi
        down = c.bad(k, delta_of(c.ov.get(k, {}), unit))
        svg = svg_bars([month_label(r.get("month")) for r in sel], [r.get("per_day", r.get("value")) for r in sel],
                       lambda v, u=unit: fv(v, u), hi=hi, bad=down)
        mo = sorted({int(str(r.get("month"))[5:7]) for i, r in enumerate(sel) if i in months_hi})
        if c.periods.get("comparison") == "yoy":
            span = ("tháng %d đến tháng %d" % (mo[0], mo[-1])) if len(mo) > 1 else ("tháng %d" % mo[0] if mo else c.cur)
        else:
            span = "theo tháng"
        years = sorted({str(r.get("month"))[:4] for r in sel})
        short = next((sec_label(c, x) for x in c.fnd.get("sections") or [] if x.get("kpi") == k and x.get("label")), c.label(k))
        tab_items.append(("%s mỗi ngày" % short, "%s mỗi ngày, %s" % (c.label(k), span), " · ".join(years),
                          chart(svg), monthly_caption(c, k)))
    for k in pct_kpis(c):
        unit = c.unit(k)
        hist = (trend.get("same_period_history") or {}).get(k) or []
        if not hist:
            continue
        n = len(hist)
        vals, _ = history_values(hist)
        svg = svg_bars([h.get("label", "") for h in hist], vals, lambda v, u=unit: fv(v, u), hi=(n - 1,),
                       ref=n - 2 if n > 1 else None, h=240, bad=c.bad(k, delta_of(c.ov.get(k, {}), unit)))
        tab_items.append((c.label(k), "%s %s theo năm" % (c.label(k), qpart(c.cur)), "%", chart(svg), history_caption(c, k)))
    # tiêu đề: KPI đầu và nhánh cùng chiều của cây tích, lead: nhánh ngược chiều
    k0 = c.kpis[0] if c.kpis else None
    drv, off = tree_roles(c)
    if k0 and drv and drv in c.ov:
        title = "%s %s, %s %s %s" % (c.label(k0), chg_phrase(c.ov.get(k0, {}), c.unit(k0)), lc(c.label(drv)),
                                    chg_phrase(c.ov[drv], c.unit(drv)), compare_phrase(c))
        lead = None
        if off and off in c.ov:
            dv = verb(delta_of(c.ov[drv], c.unit(drv)))
            lead = "%s %s, nhưng không bù được mức %s %s." % (c.label(off), chg_phrase(c.ov[off], c.unit(off)), dv, lc(c.label(drv)))
    elif k0:
        blk, unit = c.ov.get(k0, {}), c.unit(k0)
        title = "%s đạt %s, %s %s" % (c.label(k0), fv(blk.get("current"), unit), chg_phrase(blk, unit), compare_phrase(c))
        lead = None
    else:
        title, lead = "Kết quả %s so với %s" % (c.cur, c.base), None
    # Điểm chính
    items = []
    if adds:
        k = adds[0]
        y = yoy_of(c, k)
        pts = [p for p in y.get("points") or [] if p.get("growth") is not None]
        brk = list(y.get("breaks") or [])
        if brk:
            g0 = next((p for p in pts if p.get("month") == brk[0]), {})
            txt = "Mức %s bắt đầu từ %s." % (verb(g0.get("growth")), mshort(brk[0]))
            for p in [p for p in pts if p["month"] < brk[0]]:
                opp = (p["growth"] > 0) != ((g0.get("growth") or 0) > 0)
                txt += " Tháng %d %s%s %s%%." % (int(p["month"][5:7]), "vẫn " if opp else "", verb(p["growth"]), vn(abs(p["growth"]), 1))
            items.append(("Thời điểm", e(txt)))
        elif pts:
            items.append(("Thời điểm", e("Không tháng nào của %s vượt dải dao động của 12 tháng trước." % c.cur)))
    if drv and drv in c.ov:
        b = c.ov[drv]
        u = c.unit(drv)
        d = b.get("delta") or 0
        txt = "%s %s %s, từ %s %s %s." % (c.label(drv), verb(d), fv(abs(d), u), fv(b.get("baseline"), u),
                                          "xuống" if d < 0 else "lên", fv(b.get("current"), u))
        if off and off in c.ov:
            o = c.ov[off]
            uo = c.unit(off)
            dd = o.get("delta") or 0
            txt += " %s %s từ %s %s %s." % (c.label(off), verb(dd), fv(o.get("baseline"), uo), "xuống" if dd < 0 else "lên",
                                            fv(o.get("current"), uo))
        items.append(("Lượng và giá", e(txt)))
    for k in pct_kpis(c):
        hist = (trend.get("same_period_history") or {}).get(k) or []
        vals = [h.get("value") for h in hist if h.get("value") is not None]
        if len(vals) < 2:
            continue
        series = ", ".join(fv(v, "pct") for v in vals)
        if all(b < a for a, b in zip(vals, vals[1:])):
            txt = "%s kỳ %s liên tiếp giảm: %s." % (word(len(vals), True), qpart(c.cur), series)
        elif all(b > a for a, b in zip(vals, vals[1:])):
            txt = "%s kỳ %s liên tiếp tăng: %s." % (word(len(vals), True), qpart(c.cur), series)
        else:
            txt = ("Cùng kỳ các năm: %s." if c.periods.get("comparison") == "yoy"
                   else "%s kỳ gần nhất: %%s." % cap1(word(len(vals)))) % series
        items.append((e(c.label(k)), e(txt)))
        break
    out = ['<section class="sec" id="ket-qua">', head("Descriptive · Xu hướng", title, lead)]
    if tiles:
        out.append('<div class="kpis" style="--n:%d">%s</div>' % (len(tiles), "".join(tiles)))
    out.append(grid([tabs("t-trend", tab_items) if tab_items else "", points("Điểm chính", items) if items else ""], "grid2"))
    out.append("</section>")
    return "\n".join(out)


def sec_confirm(c):
    conf = c.diag.get("confirm") or {}
    ks = [k for k in c.kpis if k in conf]
    if not ks:
        return ('<section class="sec" id="xac-nhan">%s<p class="empty">diagnostic.json chưa có phần confirm.</p></section>'
                % head("Diagnostic · Xác nhận", "Chưa có phép kiểm cho 0 KPI"))
    k0 = ks[0]
    c0, unit0 = conf[k0], c.unit(k0)
    total = delta_of(c.ov.get(k0, {}), unit0)
    vb = verb(total)
    noun = {"giảm": "Mức giảm", "tăng": "Mức tăng"}.get(vb, "Mức thay đổi")
    q = quarters(c, k0)
    i = cur_quarter_index(c, q)
    qs = [r for r in q if not r.get("partial") and r.get("growth") is not None]
    prior = [r for r in (q[:i] if i is not None else []) if not r.get("partial") and r.get("growth") is not None][-4:]
    pct_u = unit0 == "pct"
    gfmt = (lambda v: sg(v, 2) + " điểm") if pct_u else (lambda v: sg(v, 1) + "%")
    verdict = c0.get("verdict")
    if i is not None and q[i].get("growth") is not None and prior:
        ref = min(prior, key=lambda r: abs(r["growth"]))["growth"] if all(r["growth"] > 0 for r in prior) or \
            all(r["growth"] < 0 for r in prior) else prior[-1]["growth"]
        state = "là thật" if verdict == "real" else "chưa vượt dải dao động thông thường"
        title = "%s %s: tăng trưởng theo quý đổi từ %s xuống %s" % (noun, state, gfmt(ref), gfmt(q[i]["growth"])) \
            if q[i]["growth"] < ref else "%s %s: tăng trưởng theo quý đổi từ %s lên %s" % (noun, state, gfmt(ref), gfmt(q[i]["growth"]))
    else:
        npt = len((c0.get("control") or {}).get("points") or [])
        title = "%s %s: %d trên %d tuần ngoài dải ±2σ" % (noun, "là thật" if verdict == "real" else "nằm trong dải dao động thông thường",
                                                       (c0.get("control") or {}).get("points_outside_2sd", 0), npt)
    yoy = c0.get("yoy_growth") or {}
    lead = ("Trước khi tìm nguyên nhân, report kiểm ba yếu tố có thể làm sai lệch số liệu: số ngày, %s và biên độ dao động "
            "thông thường." % ("mùa vụ" if yoy.get("points") else "độ đủ của dữ liệu"))
    # hình: tăng trưởng theo quý
    if qs:
        ci = [j for j, r in enumerate(qs) if i is not None and q.index(r) >= i]
        svg = svg_bars([r.get("quarter") or r.get("label") for r in qs], [r["growth"] for r in qs], gfmt, hi=tuple(ci),
                       bad=lambda v: c.bad(k0, v))
        cap = []
        if prior:
            years = {str(r.get("quarter", r.get("label")))[:4] for r in prior}
            lo_, hi_ = min(r["growth"] for r in prior), max(r["growth"] for r in prior)
            if all(r["growth"] > 0 for r in prior) or all(r["growth"] < 0 for r in prior):
                cap.append("%s quý%s %s %s–%s%s." % (cap1(word(len(prior))), " của %s" % years.pop() if len(years) == 1 else "",
                                                  "tăng" if lo_ > 0 else "giảm", vn(abs(lo_ if lo_ > 0 else hi_), 1),
                                                  vn(abs(hi_ if lo_ > 0 else lo_), 1), " điểm" if pct_u else "%"))
        after = [qs[j] for j in ci]
        if after:
            if len(after) > 1 and all((r["growth"] < 0) == (after[0]["growth"] < 0) for r in after):
                cap.append("%s đều %s." % (join_vi([r.get("label") for r in after]), verb(after[0]["growth"])))
            else:
                cap.append(" ".join("%s %s %s." % (r.get("label"), verb(r["growth"]), gfmt(abs(r["growth"]))[1:]) for r in after))
        fig = card("Tăng trưởng %s%s %s, theo quý" % (lc(c.label(k0)), "" if pct_u else " mỗi ngày", compare_phrase(c)),
                   "điểm" if pct_u else "%", chart(svg), " ".join(cap))
    else:
        svg, cap = yoy_chart(c, k0, c0)
        if svg:
            fig = card("Tăng trưởng %s %s" % (lc(c.label(k0)), compare_phrase(c)), "%", chart(svg), cap)
        else:
            svg, cap = control_chart(c, k0, c0)
            per_day = c.unit(k0) != "pct" and is_additive_label(c, k0)
            fig = card("%s%s theo tuần so với dải dao động" % (c.label(k0), " mỗi ngày" if per_day else ""),
                       "dải ±2σ", chart(svg), cap)
    # Ba phép kiểm
    cal = c0.get("calendar") or {}
    t1 = "%s có %s ngày, %s có %s ngày." % (c.cur, vn(cal.get("days_current"), 0), c.base, vn(cal.get("days_baseline"), 0))
    if cal.get("per_day") and cal.get("raw"):
        a_, b_ = cal["per_day"].get("delta_pct"), cal["raw"].get("delta_pct")
        if a_ is not None and b_ is not None:
            more = "lớn hơn" if abs(a_) > abs(b_) else "nhỏ hơn"
            t1 += " Chuẩn hóa theo ngày làm %s %s: %s%% thay vì %s%%." % (noun.lower(), more, sg(a_, 1), sg(b_, 1))
    items = [("Số ngày", e(t1))]
    pts = [p for p in yoy.get("points") or [] if p.get("growth") is not None]
    if pts:
        t2 = "So với cùng tháng năm trước nên mùa vụ tự triệt tiêu."
        if len(pts) >= 2:
            a_, b_ = pts[-1], pts[-2]
            t2 += " %s %s %s%%" % (cap1(mshort(a_["month"])), verb(a_["growth"]), vn(abs(a_["growth"]), 1))
            if vn(a_["growth"], 1) == vn(b_["growth"], 1):
                t2 += ", bằng tháng %d, nên %s không do mùa vụ." % (int(b_["month"][5:7]), noun.lower())
            else:
                t2 += "."
        items.append(("Mùa vụ", e(t2)))
    else:
        dc_ = c0.get("data_check") or {}
        items.append(("Dữ liệu", e("Kỳ hiện tại có dữ liệu %s trên %s ngày." % (
            vn(dc_.get("days_with_data_current"), 0), vn(dc_.get("days_current"), 0)))))
    nxt = None
    if i is not None:
        nxt = next((r for r in q[i + 1:] if not r.get("partial") and r.get("growth") is not None), None)
    if nxt and q[i].get("growth") is not None and (nxt["growth"] < 0) == (q[i]["growth"] < 0):
        t3 = "%s tiếp tục %s %s%s. %s là mức nền mới, không phải một quý bất thường." % (
            nxt.get("label"), verb(nxt["growth"]), vn(abs(nxt["growth"]), 2), " điểm" if pct_u else "%", noun)
    elif yoy.get("points"):
        t3 = "%d trên %d tháng của kỳ vượt dải ±2σ của %d tháng trước." % (len(yoy.get("breaks") or []), len(yoy["points"]),
                                                                       yoy.get("baseline_months", 0))
    else:
        ctl = c0.get("control") or {}
        t3 = "%s trên %s tuần của kỳ nằm ngoài dải ±2σ." % (vn(ctl.get("points_outside_2sd"), 0), vn(len(ctl.get("points") or []), 0))
    items.append(("Biên độ", e(t3)))
    return "\n".join(['<section class="sec" id="xac-nhan">', head("Diagnostic · Xác nhận", title, lead),
                      grid([fig, points("Ba phép kiểm", items)], "grid2"), "</section>"])


def sec_isolate(c):
    k0 = c.kpis[0] if c.kpis else None
    segs = c.desc.get("segments") or {}
    iso = (((c.diag.get("isolate") or {}).get("by_kpi") or {}).get(k0) or {})
    unit = c.unit(k0) if k0 else "number"
    key = "delta_pts" if unit == "pct" else "delta"
    total = (c.ov.get(k0) or {}).get(key) if k0 else None
    dims = [d for d in segs if k0 in (segs.get(d) or {})]
    lead_dim = iso.get("lead_dimension")
    iin = iso.get("is_is_not") or {}
    vb = verb(total)
    L = iin.get(lead_dim) or {}
    f_abs = scaled([abs(total or 0)], unit)
    if lead_dim and L.get("is") and total:
        rows = {r.get("segment"): r for r in segs[lead_dim][k0]}
        s_is = sum(abs(rows[x].get(key) or 0) for x in L["is"] if x in rows)
        ratio = s_is / abs(total)
        f = scaled([s_is, abs(total)], unit)
        if ratio >= 1:
            title = "%s %s %s, gấp %s lần mức %s chung" % (join_vi(L["is"]), vb, f(s_is), vn(ratio, 1), vb)
        else:
            title = "%s %s %s, bằng %s%% mức %s chung" % (join_vi(L["is"]), vb, f(s_is), vn(ratio * 100, 0), vb)
        opp = [r for r in sorted(segs[lead_dim][k0], key=lambda r: -abs(r.get(key) or 0))
               if (r.get(key) or 0) * total < 0 and (r.get("contribution_pct") or 0) <= -10]
        lead = "Mức %s chung là %s." % (vb, f(abs(total)))
        if ratio > 1 and opp:
            lead += " %s %s %s nhiều hơn mức đó vì %s cùng %s." % (
                cap1(word(len(L["is"]))), lc(c.col(lead_dim)), vb, join_vi([r.get("segment") for r in opp]),
                "tăng" if vb == "giảm" else "giảm")
    elif k0:
        title = "Mức %s %s không tập trung ở nhóm nào trong %d chiều" % (vb, lc(c.label(k0)), len(dims))
        lead = "Mức %s chung là %s." % (vb, f_abs(abs(total or 0)))
    else:
        title, lead = "Chưa có KPI để cô lập, 0 chiều được tách", None
    tab_items = []
    for d in dims:
        svg, meta, cap = view_diverge(c, list(segs[d][k0]), "descriptive.segments.%s.%s" % (d, k0))
        tab_items.append((c.col(d), "%s thay đổi theo %s, %s so với %s" % (c.label(k0), lc(c.col(d)), c.cur, c.base),
                          meta, chart(svg), cap))
    pts = ""
    other = next((d for d in dims if d != lead_dim and (iin.get(d) or {}).get("is")), None)
    bypair = (c.desc.get("segments_2d_by_pair") or {}).get(k0) or {}
    cells, pair = [], None
    if lead_dim and other:
        for kk in ("%s × %s" % (lead_dim, other), "%s × %s" % (other, lead_dim)):
            if bypair.get(kk):
                cells, pair = bypair[kk][:4], kk
                break
    if cells:
        dims_order = cells[0].get("dimensions") or [lead_dim, other]
        ib = dims_order.index(other) if other in dims_order else 1

        def flip(seg):
            parts_ = str(seg).split(" × ")
            return " × ".join([parts_[ib]] + [x for j, x in enumerate(parts_) if j != ib]) if len(parts_) == 2 else seg
        f = scaled([x.get("delta") for x in cells], unit, signed=True)
        ttl = "%s ô %s nhiều nhất, %s × %s" % (word(len(cells), True), vb, lc(c.col(other)), lc(c.col(lead_dim)))
        segb = (iin.get(other) or {}).get("is")[0]
        rb = next((r for r in segs[other][k0] if r.get("segment") == segb), {})
        foot = "Theo một chiều, %s %s %s %s%%." % (lc(c.col(other)), segb, verb(rb.get("delta_pct")), vn(abs(rb.get("delta_pct") or 0), 1))
        via = []
        for x in cells:
            ps_ = str(x.get("segment")).split(" × ")
            if len(ps_) == 2 and ps_[ib] == segb:
                via.append(ps_[1 - ib])
        if via:
            foot += " Theo hai chiều, %s %s qua %s, nên %s là chiều dẫn dắt." % (segb, vb, join_vi(via), lc(c.col(lead_dim)))
        pts = points(ttl, [(e(flip(x.get("segment"))), e(f(x.get("delta")))) for x in cells], foot)
    elif (c.desc.get("segments_2d") or {}).get(k0):
        cells = (c.desc.get("segments_2d") or {}).get(k0)[:4]
        f = scaled([x.get("delta") for x in cells], unit, signed=True)
        pts = points("%s ô hai chiều %s nhiều nhất" % (word(len(cells), True), vb),
                     [(e(x.get("segment")), e(f(x.get("delta")))) for x in cells])
    return "\n".join(['<section class="sec" id="co-lap">', head("Descriptive · Phân khúc", title, lead),
                      grid([tabs("t-iso", tab_items) if tab_items else "", pts], "grid2"), "</section>"])


def sec_label(c, s):
    """Short name of a finding section: findings.sections[].label, else the KPI label."""
    if s.get("label"):
        return s["label"]
    return c.label(s["kpi"]) if s.get("kpi") else "Phát hiện"


def per_label(xl, yl):
    """Chi phí marketing + Số đơn → Chi phí mỗi đơn."""
    y = lc(yl)
    y = y[3:] if y.startswith("số ") else y
    x = xl.split(" ")[0] + (" " + xl.split(" ")[1] if len(xl.split(" ")) > 1 and xl.split(" ")[1] in ("phí", "giá", "trị") else "")
    return "%s mỗi %s" % (x, y)


def pairs_block(c, data, caption):
    rows = data.get("rows") or []
    x, y = data.get("x"), data.get("y")
    xl, yl = data.get("x_label", x), data.get("y_label", y)
    dl = c.col(data.get("dimension", "Nhóm"))
    xu, yu = c.unit(x), c.unit(y)
    both = [r for r in rows if (r.get("x_delta_pct") or 0) < 0 and (r.get("y_delta_pct") or 0) < 0]
    stats = []
    ox, oy = c.ov.get(x) or {}, c.ov.get(y) or {}
    if ox.get("delta_pct") is not None:
        fx = scaled([ox.get("baseline"), ox.get("current")], xu)
        stats.append(("Tổng %s" % lc(xl), "%s%%" % sg(ox["delta_pct"], 1), "%s → %s" % (fx(ox.get("baseline")), fx(ox.get("current")))))
    if both and oy.get("delta") is not None and oy["delta"] < 0:
        lost = sum(-(r.get("y_delta") or 0) for r in both)
        stats.append(("%s giảm ở %s %s bị cắt" % (yl, word(len(both)), lc(dl)), "%s / %s" % (num(lost), num(-oy["delta"])),
                      "trên tổng %s giảm" % lc(yl)))
    pl = per_label(xl, yl)
    if both and both[0].get("x_per_y_baseline"):
        r0 = both[0]
        a_, b_ = r0["x_per_y_baseline"], r0["x_per_y_current"]
        ch_ = (b_ / a_ - 1) * 100 if a_ else 0
        stats.append(("%s, %s" % (pl, r0.get("segment")), "%s → %s" % (vn(a_, 1), vn(b_, 1)),
                      "gần như không đổi" if abs(ch_) < 5 else "%s%%" % sg(ch_, 1)))
    html_ = ""
    if len(stats) == 3:
        html_ += '<div class="grid3 trio">%s</div>' % "".join(
            '<div class="card stat"><span class="label">%s</span><span class="stat-v">%s</span><span class="stat-s">%s</span></div>'
            % (e(a), e(b), e(d)) for a, b, d in stats)
    fx = scaled([r.get(k) for r in rows for k in ("x_baseline", "x_current")], xu)
    fy = scaled([r.get(k) for r in rows for k in ("y_baseline", "y_current")], yu)
    trs, hl = [], []
    for j, r in enumerate(rows):
        if r in both:
            hl.append(j)
        per_ = ("%s → %s" % (vn(r["x_per_y_baseline"], 1), vn(r["x_per_y_current"], 1))) if r.get("x_per_y_baseline") \
            else ("không có %s" % lc(xl.split(" ")[0] + " " + xl.split(" ")[1]) if len(xl.split(" ")) > 1 else "không có")
        trs.append([e(r.get("segment", "")), "%s → %s" % (fx(r.get("x_baseline")), fx(r.get("x_current"))),
                    "%s → %s" % (fy(r.get("y_baseline")), fy(r.get("y_current"))), e(per_)])
    html_ += table([dl, xl, yl, pl[:1].upper() + pl[1:]], trs, num_cols=(1, 2, 3), hl_rows=hl)
    return html_


def bad_note(c, s):
    k = s.get("kpi")
    v = ((c.diag.get("confirm") or {}).get(k) or {}).get("verdict")
    cert = s.get("certainty")
    weak = {"kha_nang_ngang_nhau", "it_kha_nang", "chua_du_du_lieu"}
    return v in ("within_noise", "data_issue") or cert in weak or (cert == "nhieu_kha_nang" and bool(s.get("hypotheses")))


def sec_finding(c, s, sid):
    out = ['<section class="sec" id="%s">' % sid,
           head("Diagnostic · Giải thích %s" % lc(sec_label(c, s)), s.get("title", ""), s.get("finding"))]
    charts, blocks = [], []
    for ev in s.get("evidence") or []:
        if not isinstance(ev, dict):
            continue
        v = ev.get("view")
        data = resolve(ev.get("ref", ""), c.docs)
        if v == "pairs" and isinstance(data, dict):
            try:
                blocks.append(pairs_block(c, data, ev.get("caption")))
                continue
            except Exception:
                pass
        if v in TABLE_VIEWS:
            blocks.append(plain_table(c, ev))
        elif v not in VIEWS:
            blocks.append(render_evidence(c, ev)[0])
        else:
            charts.append(render_evidence(c, ev)[0])
    lab, cls = CERT.get(s.get("certainty"), (s.get("certainty") or "", "v-no"))
    shown_insight = False
    if len(charts) == 1:
        if s.get("points"):
            side = points(s.get("points_title") or "Điểm chính",
                          [(e(p.get("label", "")), e(p.get("text", ""))) for p in s["points"]])
        else:
            li = "".join('<li><span class="pt-v">%s</span></li>' % e(x) for x in sentences(s.get("insight")))
            side = '<aside class="card points"><p class="label">Giải thích</p><div>%s</div><ul>%s</ul></aside>' % (
                chip(lab, cls) if lab else "", li)
            shown_insight = True
        out.append(grid([charts[0], side], "grid2"))
    elif charts:
        out.append(grid(charts, "grid2 even"))
    out.extend(blocks)
    hy = s.get("hypotheses") or []
    if hy:
        rows, hl = [], []
        for j, h in enumerate(hy):
            vl, vc = HYP.get(h.get("verdict"), (h.get("verdict") or "", "v-no"))
            if h.get("verdict") == "supported":
                hl.append(j)
            rows.append([e(h.get("text")), e(h.get("evidence")), chip(h.get("verdict_text") or vl, vc)])
        out.append(table(["Giả thuyết", "Bằng chứng", "Kết luận"], rows, hl_rows=hl))
    if bad_note(c, s):
        out.append('<div class="note note-a3"><p class="label">Giới hạn của kết luận</p><p>%s</p></div>' % e(s.get("implication", "")))
    else:
        txt = " ".join(x for x in ((s.get("insight") if not shown_insight else ""), s.get("implication")) if x)
        out.append('<div class="note note-a1"><p class="label">Hàm ý</p><p>%s</p></div>' % e(txt))
    out.append("</section>")
    return "\n".join(out)


def sentences(t):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", (t or "").strip()) if x.strip()]


def plain_table(c, ev):
    data = resolve(ev.get("ref", ""), c.docs)
    if data is None:
        return card(ev.get("caption") or ev.get("ref"), "", '<p class="empty">Không tìm thấy dữ liệu cho ref %s.</p>' % e(ev.get("ref")))
    fn = VIEWS.get(ev.get("view"), view_generic)
    try:
        body, _, _ = fn(c, data, ev.get("ref", ""))
    except Exception:
        body, _, _ = view_generic(c, data, ev.get("ref", ""))
    if not (body or "").startswith("<div"):
        return card(ev.get("caption") or "", "", chart(body))
    return body.replace('<div class="tbl">', '<div class="card tbl">', 1)


def is_additive_label(c, k):
    """True when weekly values of KPI k are per-day figures (additive metric): its overview has per_day."""
    return bool((c.ov.get(k) or {}).get("per_day"))


def rec_focus(a):
    a = (a or "").strip().rstrip(".").split(",")[0].strip()
    w = a.split()
    return lc(" ".join(w[:8]) if len(w) > 9 else a)


def sec_recs(c):
    recs = sorted(c.fnd.get("recommendations") or [], key=lambda r: PRIO_ORDER.get(r.get("priority"), 9))
    if not recs:
        title = "Chưa có khuyến nghị, 0 hạng mục"
    else:
        p1 = next((r for r in recs if r.get("priority") == "P1"), recs[0])
        title = "%s khuyến nghị, ưu tiên %s" % (word(len(recs), True), rec_focus(p1.get("action")))
    rows = []
    for i, r in enumerate(recs):
        p = r.get("priority", "")
        meta = " · ".join(x for x in (("Phụ trách: %s" % r["owner"]) if r.get("owner") else "",
                                      ("Theo dõi: %s" % r["metric"]) if r.get("metric") else "") if x)
        rows.append(['%02d' % (i + 1), "<strong>%s</strong><span class=\"sub\">%s</span>%s" % (
            e(r.get("action")), e(r.get("evidence")), '<span class="sub">%s</span>' % e(meta) if meta else ""),
            chip(p, "p-" + p.lower(), "prio") if p else ""])
    out = ['<section class="sec" id="khuyen-nghi">', head("Hành động", title)]
    if rows:
        tb = table(["#", "Khuyến nghị và bằng chứng", "Ưu tiên"], rows, num_cols=(0,))
        out.append(tb.replace('<td class="num">', '<td class="num idx">'))
    concl = c.fnd.get("conclusion") or c.fnd.get("answer_detail")
    if concl:
        out.append('<div class="bottom"><p class="label">Kết luận</p><p>%s</p></div>' % e(concl))
    out.append("</section>")
    return "\n".join(out)


def sec_data(c):
    notes = c.fnd.get("data_notes") or []
    title = ("%s giới hạn dữ liệu và chiều lệch của từng giới hạn" % word(len(notes), True)) if notes else \
        "Không có giới hạn dữ liệu được ghi nhận trong 0 ghi chú"
    out = ['<section class="sec" id="du-lieu">', head("Appendix", title)]
    if notes:
        rows = []
        for i, n in enumerate(notes):
            bl, bc = BIAS.get(n.get("bias"), (n.get("bias") or "", "b-none"))
            rows.append(["N-%02d" % (i + 1), "<strong>%s</strong><span class=\"sub\">%s</span>" % (e(n.get("title")), e(n.get("text"))),
                         chip(bl, bc, "bias") if bl else ""])
        tb = table(["Mã", "Giới hạn", "Chiều lệch"], rows, num_cols=(0,))
        out.append(tb.replace('<td class="num">', '<td class="num idx">'))
    src = c.fr.get("source") or c.meta.get("source") or "data/cleaned/"
    out.append('<p class="trace"><span class="label">Trace</span><code>%s</code> → <code>analysis/descriptive.json</code> + '
               '<code>analysis/diagnostic.json</code> → report</p>' % e(src))
    out.append("</section>")
    return "\n".join(out)


# =========================================================================== ghép trang
def build(project, out=None):
    c = Ctx(project)
    f = c.fnd
    if not f.get("sections") and not f.get("answer"):
        raise ReportError("findings.json chưa có answer và sections. Chạy bước 5 của kpi-driver-analysis.")
    sids = section_ids(c)
    body = [sec_summary(c, sids), sec_results(c), sec_confirm(c), sec_isolate(c)]
    for s, sid in zip(f.get("sections") or [], sids):
        body.append(sec_finding(c, s, sid))
    body += [sec_recs(c), sec_data(c)]

    nrec = len(f.get("recommendations") or [])
    nsec = len(f.get("sections") or [])
    secs = [("tom-tat", "Tóm tắt", "Trả lời và %s phát hiện" % word(nsec)), ("ket-qua", "Kết quả %s" % qpart(c.cur), "Descriptive"),
            ("xac-nhan", "Xác nhận", "Diagnostic"), ("co-lap", "Cô lập", "Descriptive")]
    for s, sid in zip(f.get("sections") or [], sids):
        secs.append((sid, sec_label(c, s), "Diagnostic"))
    secs += [("khuyen-nghi", "Khuyến nghị", "%s khuyến nghị" % word(nrec, True)), ("du-lieu", "Dữ liệu", "Appendix")]
    toc = "".join('<li><a href="#%s"><span class="n">%02d</span><span>%s</span><span class="d">%s</span></a></li>'
                  % (sid, i + 1, e(t), e(d)) for i, (sid, t, d) in enumerate(secs))
    nav = "".join('<a href="#%s">%s</a>' % (sid, e(t)) for sid, t, _ in secs)

    title = (f.get("title") or "Report %s" % c.cur).strip()
    if c.cur and c.cur in title:
        l1 = title.replace(c.cur, "").strip(" ·-,:")
        l2 = c.cur
    elif " " in title:
        l1, l2 = title.rsplit(" ", 1)
    else:
        l1, l2 = title, ""
    if not l1:
        l1, l2 = l2, ""
    h1 = e(l1) + ('<br><span class="tl">%s</span>' % e(l2).replace("-", "&#8209;") if l2 else "")
    brand = "%s · %s" % (l1, c.cur) if l2 else l1
    rows = c.meta.get("rows") or {}
    colo = ('<div><dt>Skill</dt><dd><code>kpi-driver-analysis</code> → <code>analysis-report-html</code></dd></div>'
            '<div><dt>Dữ liệu</dt><dd>%s dòng sau làm sạch, %s dòng %s</dd></div>'
            '<div><dt>Nguồn số</dt><dd><code>analysis/descriptive.json</code>, <code>analysis/diagnostic.json</code>, '
            '<code>analysis/findings.json</code></dd></div>' % (vn(rows.get("used_total"), 0), vn(rows.get("current"), 0), e(c.cur)))
    page = SHELL.read_text(encoding="utf-8")
    for k, v in {
        "%%TITLE%%": e("%s · %s" % (l1, f.get("subtitle") or "Analysis report") if l2 else title),
        "%%PERIOD%%": e("%s · so với %s" % (c.cur, c.base)),
        "%%EYEBROW%%": e(f.get("subtitle") or "Report kết quả kinh doanh"),
        "%%H1%%": h1,
        "%%VERDICT%%": mark_numbers(f.get("answer") or "", c) + (
            " Report trả lời %s bao nhiêu, ở đâu và vì sao." % (
                verb(delta_of(c.ov.get(c.kpis[0], {}), c.unit(c.kpis[0]))) if c.kpis else "thay đổi")).replace("không đổi", "thay đổi"),
        "%%TOC%%": toc, "%%BRAND%%": e(brand), "%%NAV%%": nav,
        "%%BODY%%": "\n".join(body), "%%COLO%%": colo,
    }.items():
        page = page.replace(k, v)
    if out is None:
        out = Path(project) / "reports" / ("%s_report.html" % Path(project).resolve().name)
    out = Path(out)
    if not out.is_absolute():
        out = Path(project) / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8", newline="\n")
    return out


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="Dựng report HTML từ analysis/*.json")
    ap.add_argument("--project", required=True, help="thư mục project có analysis/")
    ap.add_argument("--out", help="đường dẫn file HTML, tương đối theo project. Mặc định reports/<project>_report.html")
    a = ap.parse_args(argv)
    try:
        p = build(a.project, a.out)
    except ReportError as ex:
        print("DỪNG: %s" % ex, file=sys.stderr)
        return 2
    print("Đã ghi: %s (%.1f KB)" % (p, p.stat().st_size / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
