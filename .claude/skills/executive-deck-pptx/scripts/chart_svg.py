# -*- coding: utf-8 -*-
"""chart_svg.py — 6 loại chart của deck phân tích + 4 loại của deck dự báo (fan, gap, prep, capacity) + 9 loại của deck
ước tính và deck chấm điểm (segments, hist, compare, quantile, buffer, lift, threshold, profit, calllist), nhận payload
đã định dạng sẵn (deck_core.chart_payload), trả về chuỗi <svg>.

Nét theo thiết kế deck tư vấn xanh đơn sắc: không gridline, nhãn số trực tiếp, một điểm nhấn, đường đáy 1px.
Màu chỉ qua biến CSS (fill:var(--accent)...). Bản PPTX đọc cùng SVG và tra biến trong deck_style.css.
Phần tử dùng: line, rect, circle, polyline, path (M L H V Q Z), text (x, y, text-anchor, rotate(a x y)).

Bản gốc nằm ở skill executive-deck-html. Skill executive-deck-pptx giữ một bản chép, đừng sửa bản chép.
"""
import html

INSIGHT_W, INSIGHT_H = 660, 420         # chart trong card bên trái slide insight (vừa khung 658 × 446)
GUN_W, GUN_H = 1110, 184                 # chart khổ rộng của slide diagnosis
HALO = ";paint-order:stroke;stroke:var(--white);stroke-width:4px"   # viền trắng sau chữ nằm trên vạch


def e(s):
    return html.escape(str(s), quote=False)


def T(x, y, s, size=12, weight=500, fill="sub", anchor="middle", extra="", rot=None):
    tr = f' transform="rotate({rot} {x:.1f} {y:.1f})"' if rot is not None else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}"{tr} '
            f'style="font-size:{size}px;font-weight:{weight};fill:var(--{fill}){extra}">{e(s)}</text>')


def svg(w, h, label, body):
    return f'<svg class="chart" viewBox="0 0 {w} {h:.0f}" role="img" aria-label="{e(label)}">{"".join(body)}</svg>'


def col_path(x, y_top, w, y_base, r=4):
    """Cột bo 4px phía xa đường gốc (cột âm bo phía dưới)."""
    if abs(y_base - y_top) < r + 1:
        y = min(y_top, y_base)
        return f'M{x:.1f},{y:.1f} H{x + w:.1f} V{y + 2:.1f} H{x:.1f} Z'
    s = 1 if y_top < y_base else -1
    return (f'M{x:.1f},{y_base:.1f} V{y_top + s * r:.1f} Q{x:.1f},{y_top:.1f} {x + r:.1f},{y_top:.1f} '
            f'H{x + w - r:.1f} Q{x + w:.1f},{y_top:.1f} {x + w:.1f},{y_top + s * r:.1f} V{y_base:.1f} Z')


def wrap(s, n):
    out, cur = [], ""
    for w in str(s).split():
        if cur and len(cur) + 1 + len(w) > n:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return out + ([cur] if cur else [])


# ── line: xu hướng, đường chính + đường tham chiếu nét đứt ─────────────────
def line(p):
    W, H, BASE = INSIGHT_W, INSIGHT_H, 356
    labels, main, ref = p["labels"], p["main"], p.get("ref")
    n = len(labels)
    x0 = 150 if (p.get("main_name") or p.get("ref_name")) else 70
    xs = [x0 + i * ((620 - x0) / max(n - 1, 1)) for i in range(n)]
    vals = main + (ref or []) + ([0] if p.get("zero", True) else [])
    lo, hi_v = min(vals), max(vals)
    Y = lambda v: 300 - (v - lo) / ((hi_v - lo) or 1) * 230
    b = [f'<line x1="{x0 - 40}" y1="{BASE}" x2="644" y2="{BASE}" style="stroke:var(--rule2);stroke-width:1"/>']
    if lo < 0:
        z = Y(0)
        b.append(f'<line x1="{x0 - 40}" y1="{z:.1f}" x2="644" y2="{z:.1f}" style="stroke:var(--sub);stroke-width:1;stroke-dasharray:4 4"/>')
        b.append(T(644, z - 6, p.get("zero_label", "0"), 11, 500, "sub", "end"))
    for x, lab in zip(xs, labels):
        b.append(T(x, 378, lab, 11.5, 500))
    pts = lambda vs: " ".join(f"{x:.1f},{Y(v):.1f}" for x, v in zip(xs, vs))
    if ref:
        b.append(f'<polyline points="{pts(ref)}" style="fill:none;stroke:var(--sub);stroke-width:1.6;stroke-dasharray:5 4"/>')
    b.append(f'<polyline points="{pts(main)}" style="fill:none;stroke:var(--data);stroke-width:2.6;stroke-linejoin:round"/>')
    if p.get("main_name"):
        dy = 4 if not ref or Y(main[0]) <= Y(ref[0]) else 16
        b.append(T(xs[0] - 36, Y(main[0]) + dy, p["main_name"], 11.5, 600, "data", "end"))
    if ref and p.get("ref_name"):
        dy = 16 if Y(main[0]) <= Y(ref[0]) else 4
        b.append(T(xs[0] - 36, Y(ref[0]) + dy, p["ref_name"], 11.5, 600, "sub", "end"))
    if ref:
        for i, x in enumerate(xs):
            b.append(f'<circle cx="{x:.1f}" cy="{Y(ref[i]):.1f}" r="3" style="fill:var(--white);stroke:var(--sub);stroke-width:1.5"/>')
    hi = p["hi"]
    show = set(range(n)) if not p.get("sparse") else {0, n - 1, hi, main.index(min(main))}
    for i, x in enumerate(xs):
        r, fill = (6, "accent") if i == hi else (4, "data")
        b.append(f'<circle cx="{x:.1f}" cy="{Y(main[i]):.1f}" r="{r}" style="fill:var(--{fill});stroke:var(--white);stroke-width:2"/>')
    for i, x in enumerate(xs):
        if i not in show:
            continue
        up = (not ref) or main[i] >= ref[i]
        ym = Y(main[i])
        if i == hi:
            b.append(T(x, ym + (-14 if up else 26), p["main_labels"][i], 15, 700, "accent"))
        else:
            b.append(T(x, ym + (-11 if up else 21), p["main_labels"][i], 12, 600, "ink"))
        if ref:
            b.append(T(x, Y(ref[i]) + (18 if up else -10), p["ref_labels"][i], 11, 500, "sub"))
    return svg(W, H, p.get("aria", "line"), b)


# ── bridge: kỳ gốc → đóng góp từng nhánh → kỳ này ───────────────────────────
def bridge(p):
    W, H, BASE, TOP = INSIGHT_W, INSIGHT_H, 330, 70
    steps, axis_min = p["steps"], p.get("axis_min") or 0
    levels, lv = [], 0
    for s in steps:
        if s["kind"] == "delta":
            levels.append((lv, lv + s["value"]))
            lv += s["value"]
        else:
            lv = s["value"]
            levels.append((axis_min, lv))
    top = max(max(a, z) for a, z in levels)
    Y = lambda v: BASE - (v - axis_min) / ((top - axis_min) or 1) * (BASE - TOP)
    n = len(steps)
    slot = 640 / n
    bw = min(66, slot * .64)
    b = []
    for i, (s, (a, z)) in enumerate(zip(steps, levels)):
        cx = 10 + slot * (i + .5)
        x = cx - bw / 2
        y1, y2 = min(Y(a), Y(z)), max(Y(a), Y(z))
        if s["kind"] == "start":
            fill = "rule2"
        elif s["kind"] == "end":
            fill = "data"
        else:
            fill = "accent" if s.get("hot") else "rule2"
        b.append(f'<rect x="{x:.1f}" y="{y1:.1f}" width="{bw:.1f}" height="{max(y2 - y1, 2):.1f}" style="fill:var(--{fill})"/>')
        if i:
            pz = levels[i - 1][1]
            b.append(f'<line x1="{x - (slot - bw):.1f}" y1="{Y(pz):.1f}" x2="{x:.1f}" y2="{Y(pz):.1f}" '
                     f'style="stroke:var(--sub);stroke-width:1;stroke-dasharray:3 3"/>')
        if s["kind"] == "delta":
            if s.get("hot"):
                b.append(T(cx, y1 - 10, s["label"], 15, 700, "accent"))
            else:
                good = (s["value"] > 0) == p.get("good_up", True)
                b.append(T(cx, y1 - 9, s["label"], 12, 600, "improve" if good else "body"))
        else:
            big = s["kind"] == "end"
            b.append(T(cx, y1 - 9, s["label"], 14 if big else 13, 700 if big else 600, "ink"))
        for k, part in enumerate(wrap(s["name"], 12 if slot >= 90 else 9)[:2]):
            hot = s.get("hot")
            b.append(T(cx, BASE + 21 + k * 15, part, 11.5, 700 if hot else 500, "accent" if hot else "sub"))
    b.append(f'<line x1="10" y1="{BASE}" x2="650" y2="{BASE}" style="stroke:var(--rule2);stroke-width:1"/>')
    if p.get("note"):
        b.append(T(10, H - 6, p["note"], 10.5, 500, "sub", "start"))
    return svg(W, H, p.get("aria", "bridge"), b)


# ── dumbbell: mỗi nhóm hai kỳ, chấm xám kỳ gốc, chấm màu kỳ này ─────────────
def dumbbell(p):
    W, HMAX = INSIGHT_W, 446
    X0, X1 = 238, 498
    vmax = p["vmax"] or 1
    X = lambda v: X0 + v / vmax * (X1 - X0)
    groups = p["groups"]
    n_rows = sum(len(g["rows"]) for g in groups)
    titled = [g for g in groups if g.get("title")]
    over = 34 + 12 * len(titled) + 22 * (len(groups) - 1) + 30
    rh = max(34, min(50, (HMAX - over) / max(n_rows, 1)))
    leg = p["legend"]
    b = [f'<circle cx="{X0 - 6}" cy="11" r="5" style="fill:var(--rule2)"/>', T(X0 + 4, 15, leg[0], 11, 500, "sub", "start"),
         f'<circle cx="{X0 + 86}" cy="11" r="5" style="fill:var(--data)"/>', T(X0 + 96, 15, leg[1], 11, 500, "sub", "start"),
         T(656, 15, p.get("right_head", "CHÊNH LỆCH"), 9.5, 700, "mute", "end", ";letter-spacing:0.14em")]
    y = 34
    for gi, g in enumerate(groups):
        if gi:
            y += 22
        if g.get("title"):
            b.append(T(0, y + 8, g["title"], 9.5, 700, "mute", "start", ";letter-spacing:0.14em"))
            y += 12 + 4
        b.append(f'<line x1="0" y1="{y:.1f}" x2="{W}" y2="{y:.1f}" style="stroke:var(--rule);stroke-width:1"/>')
        for r in g["rows"]:
            cy = y + rh / 2
            hot = r.get("hot")
            two = bool(r.get("sub"))
            b.append(T(0, cy + (-1 if two else 4), r["name"], 12.5, 700 if hot else 600, "accent" if hot else "ink", "start"))
            if two:
                b.append(T(0, cy + 14, r["sub"], 10.5, 500, "sub", "start"))
            xa, xb = X(r["a"]), X(r["b"])
            b.append(f'<line x1="{xa:.1f}" y1="{cy:.1f}" x2="{xb:.1f}" y2="{cy:.1f}" style="stroke:var(--rule2);stroke-width:3"/>')
            b.append(f'<circle cx="{xa:.1f}" cy="{cy:.1f}" r="6" style="fill:var(--rule2);stroke:var(--white);stroke-width:2"/>')
            b.append(f'<circle cx="{xb:.1f}" cy="{cy:.1f}" r="7" style="fill:var(--{"accent" if hot else "data"});stroke:var(--white);stroke-width:2"/>')
            lo_x, hi_x = min(xa, xb), max(xa, xb)
            lo_l, hi_l = (r["b_lab"], r["a_lab"]) if r["b"] < r["a"] else (r["a_lab"], r["b_lab"])
            b.append(T(lo_x - 12, cy + 4, lo_l, 11, 600, "body", "end"))
            b.append(T(hi_x + 12, cy + 4, hi_l, 11, 600, "body", "start"))
            rs = bool(r.get("right_sub"))
            b.append(T(656, cy + (-1 if rs else 4), r["delta"], 15 if hot else 12.5, 700 if hot else 600,
                       "accent" if r.get("bad") else "improve", "end"))
            if rs:
                b.append(T(656, cy + 14, r["right_sub"], 10, 500, "sub", "end"))
            y += rh
            b.append(f'<line x1="0" y1="{y:.1f}" x2="{W}" y2="{y:.1f}" style="stroke:var(--rule);stroke-width:1"/>')
    ya = y + 12
    b.append(f'<line x1="{X0}" y1="{ya:.1f}" x2="{X1}" y2="{ya:.1f}" style="stroke:var(--rule2);stroke-width:1"/>')
    for t, lab in zip(p["ticks"], p["tick_labels"]):
        b.append(T(X(t), ya + 16, lab, 11, 500))
    return svg(W, ya + 22, p.get("aria", "dumbbell"), b)


# ── bars: một chỉ số theo nhóm, một cột nhấn, dòng phụ dưới tên ─────────────
def bars(p):
    W, H, BASE = INSIGHT_W, INSIGHT_H, 300
    items = p["items"]
    n = len(items)
    slot = 600 / n
    bw = min(52, slot * .62)
    vmax = p.get("vmax") or max(it["v"] for it in items) or 1
    b = []
    for i, it in enumerate(items):
        cx = 30 + slot * (i + .5)
        h = it["v"] / vmax * 210
        hot = i == p["hi"]
        b.append(f'<path d="{col_path(cx - bw / 2, BASE - h, bw, BASE)}" style="fill:var(--{"accent" if hot else "rule2"})"/>')
        b.append(T(cx, BASE - h - 10, it["lab"], 16 if hot else 13, 700 if hot else 600, "accent" if hot else "body"))
        for k, part in enumerate(wrap(it["name"], 14 if slot >= 100 else 10)[:2]):
            b.append(T(cx, BASE + 19 + k * 14, part, 11.5, 700 if hot else 500, "accent" if hot else "body"))
        for k, s in enumerate(it.get("subs") or []):
            b.append(T(cx, BASE + 52 + k * 15, s, 10.5, 500))
    b.append(f'<line x1="20" y1="{BASE}" x2="640" y2="{BASE}" style="stroke:var(--rule2);stroke-width:1"/>')
    return svg(W, H, p.get("aria", "bars"), b)


# ── gun: khổ rộng thấp, cột âm vẽ xuống dưới đường 0, một cột nhấn ─────────
def gun(p):
    tall = p.get("in_insight")
    W, H = (INSIGHT_W, INSIGHT_H) if tall else (GUN_W, GUN_H)
    SPAN = 300 if tall else 100            # chiều cao dành cho cột (âm + dương)
    NAME_Y = H - 46 if tall else 160
    cols = p["cols"]
    n = len(cols)
    slot = (W - 80) / n
    bw = min(72 if tall else 64, slot * .5)
    vmax = max(abs(c["v"]) for c in cols) or 1
    neg = any(c["v"] < 0 for c in cols)
    pos = any(c["v"] > 0 for c in cols)
    if neg and not pos:
        ZERO, k = 34, (SPAN - 16) / vmax
    elif pos and not neg:
        ZERO, k = 18 + SPAN, (SPAN - 16) / vmax
    else:
        mx_n = max(-c["v"] for c in cols if c["v"] < 0)
        mx_p = max(c["v"] for c in cols if c["v"] > 0)
        k = SPAN / (mx_n + mx_p)
        ZERO = 22 + mx_p * k
    b = []
    for i, c in enumerate(cols):
        cx = 40 + slot * (i + .5)
        y0 = ZERO - c["v"] * k
        hot = c.get("hot")
        b.append(f'<path d="{col_path(cx - bw / 2, y0, bw, ZERO)}" style="fill:var(--{"accent" if hot else "rule2"})"/>')
        ty = y0 + 17 if c["v"] < 0 else y0 - 7
        b.append(T(cx, ty, c["lab"], 16 if hot else 13, 700 if hot else 600, "accent" if hot else "body"))
        b.append(T(cx, NAME_Y, c["name"], 12.5 if tall else 11.5, 700 if hot else 500, "accent" if hot else "body"))
        if c.get("sub"):
            b.append(T(cx, NAME_Y + 17, c["sub"], 11 if tall else 10.5, 500))
    b.append(f'<line x1="20" y1="{ZERO:.1f}" x2="{W - 20}" y2="{ZERO:.1f}" style="stroke:var(--rule2);stroke-width:1"/>')
    return svg(W, H, p.get("aria", "gun"), b)


# ── matrix: tác động × độ dễ triển khai ─────────────────────────────────────
def _arrow(x, y, d):
    """Đầu mũi tên tam giác tại (x, y), d = 'r' (sang phải) hoặc 'u' (lên)."""
    pts = f"M{x:.1f},{y:.1f} L{x - 8:.1f},{y - 4:.1f} L{x - 8:.1f},{y + 4:.1f} Z" if d == "r" else \
          f"M{x:.1f},{y:.1f} L{x - 4:.1f},{y + 8:.1f} L{x + 4:.1f},{y + 8:.1f} Z"
    return f'<path d="{pts}" style="fill:var(--sub)"/>'


def matrix(p):
    W, H = INSIGHT_W, INSIGHT_H
    X0, X1, Y0, Y1 = 70, 630, 24, 360
    MX, MY = (X0 + X1) / 2, (Y0 + Y1) / 2
    col = {"P1": "accent", "P2": "data", "P3": "onblue2"}
    b = [f'<rect x="{MX}" y="{Y0}" width="{X1 - MX}" height="{MY - Y0}" rx="6" style="fill:var(--tint)"/>',
         f'<line x1="{MX}" y1="{Y0}" x2="{MX}" y2="{Y1}" style="stroke:var(--rule2);stroke-width:1;stroke-dasharray:4 4"/>',
         f'<line x1="{X0}" y1="{MY}" x2="{X1}" y2="{MY}" style="stroke:var(--rule2);stroke-width:1;stroke-dasharray:4 4"/>',
         f'<line x1="{X0}" y1="{Y1}" x2="{X1 + 12}" y2="{Y1}" style="stroke:var(--sub);stroke-width:1"/>', _arrow(X1 + 18, Y1, "r"),
         f'<line x1="{X0}" y1="{Y1}" x2="{X0}" y2="{Y0 - 6}" style="stroke:var(--sub);stroke-width:1"/>', _arrow(X0, Y0 - 12, "u")]
    for v, x in ((0, X0), (50, MX), (100, X1)):
        b.append(T(x, Y1 + 17, str(v), 11, 500))
    b += [T(X0 - 8, MY + 4, "50", 11, 500, "sub", "end"), T(X0 - 8, Y0 + 4, "100", 11, 500, "sub", "end"),
          T(X1, Y1 + 40, p.get("x_label", "Mức độ dễ triển khai"), 12, 600, "sub", "end"),
          T(27, MY, p.get("y_label", "Tác động"), 12, 600, "sub", "middle", rot=-90),
          T(X1 - 10, Y0 + 20, "QUICK WINS", 10, 700, "accent", "end", ";letter-spacing:0.14em"),
          T(X0 + 12, Y0 + 20, "ĐẦU TƯ LỚN", 9.5, 600, "mute", "start", ";letter-spacing:0.14em"),
          T(X0 + 12, Y1 - 12, "ĐỂ SAU", 9.5, 600, "mute", "start", ";letter-spacing:0.14em"),
          T(X1 - 10, Y1 - 12, "LÀM NHANH", 9.5, 600, "mute", "end", ";letter-spacing:0.14em")]
    # chấm: hai mục trùng hoặc quá gần thì dịch ngang để không đè nhau
    dots = []
    for it in p["items"]:
        x = X0 + (X1 - X0) * float(it["ease"]) / 100
        y = Y1 - (Y1 - Y0) * float(it["impact"]) / 100
        while any(abs(x - a) < 14 and abs(y - c) < 14 for a, c, _ in dots):
            x += 16
        dots.append((x, y, it))
    boxes = [(x - 9, y - 9, x + 9, y + 9) for x, y, _ in dots]
    hit = lambda bx: any(bx[0] < o[2] and bx[2] > o[0] and bx[1] < o[3] and bx[3] > o[1] for o in boxes)
    for x, y, it in dots:
        b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" style="fill:var(--{col.get(it["priority"], "data")});stroke:var(--white);stroke-width:2"/>')
    # nhãn: ưu tiên phía trên chấm, đổi bên khi chạm mép, né nhãn và chấm đã đặt
    for x, y, it in sorted(dots, key=lambda d: d[1]):
        text = f'{it["id"]} · {it["name"]} · {it["priority"]}'
        w = len(text) * 6.6
        sides = [it["left"]] if "left" in it else ([True, False] if x > 440 else [False, True])
        placed = None
        for dy in (-12, 22, -26, 36, -40, 50):
            for left in sides:
                x0 = x - 14 - w if left else x + 14
                if x0 < X0 - 60 or x0 + w > W:
                    continue
                bx = (x0, y + dy - 11, x0 + w, y + dy + 3)
                if not hit(bx):
                    placed = (left, dy, bx)
                    break
            if placed:
                break
        left, dy, bx = placed or (sides[0], -12, None)
        if bx:
            boxes.append(bx)
        b.append(T(x + (-14 if left else 14), y + dy, text, 11.5, 600, "ink",
                   "end" if left else "start", ";paint-order:stroke;stroke:var(--white);stroke-width:4px"))
    return svg(W, H, p.get("aria", "matrix"), b)


# ── deck dự báo (chế độ forecast) ───────────────────────────────────────────
def _poly(pts):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def _path(pts, close=True):
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return d + (" Z" if close else "")


def _legend(items, y=14, x=0):
    """items: [(kiểu, màu, chữ)], kiểu = line · dash · dot · bar · tick."""
    b = []
    for kind, col, text in items:
        if kind == "line":
            b.append(f'<line x1="{x}" y1="{y - 4}" x2="{x + 22}" y2="{y - 4}" style="stroke:var(--{col});stroke-width:2.6"/>')
        elif kind == "dash":
            b.append(f'<line x1="{x}" y1="{y - 4}" x2="{x + 22}" y2="{y - 4}" '
                     f'style="stroke:var(--{col});stroke-width:2;stroke-dasharray:5 4"/>')
        elif kind == "dot":
            b.append(f'<circle cx="{x + 6}" cy="{y - 4}" r="5.5" style="fill:var(--{col})"/>')
        elif kind == "tick":
            b.append(f'<line x1="{x}" y1="{y - 4}" x2="{x + 18}" y2="{y - 4}" style="stroke:var(--{col});stroke-width:2.4"/>')
        else:
            b.append(f'<rect x="{x}" y="{y - 10}" width="22" height="12" rx="3" style="fill:var(--{col})"/>')
        w = 16 if kind == "dot" else (26 if kind == "tick" else 28)
        b.append(T(x + w, y, text, 11, 500, "sub", "start"))
        x += w + len(text) * 6.4 + 22
    return b


def fan(p):
    """Thực tế theo kỳ, rồi dự báo giữa (P50) nét đứt trong dải 10–90 mở rộng sau mốc dữ liệu."""
    W, H = INSIGHT_W, INSIGHT_H
    act, p10, p50, p90 = p["actual"], p["p10"], p["p50"], p["p90"]
    na, nf = len(act), len(p50)
    n = na + nf
    X0, X1, TOP, BASE = 34, 548, 84, 336
    xs = [X0 + i * (X1 - X0) / max(n - 1, 1) for i in range(n)]
    allv = act + p10 + p90
    lo, hi_v = min(allv), max(allv)
    pad = (hi_v - lo) * .10 or 1
    lo, hi_v = lo - pad, hi_v + pad
    Y = lambda v: BASE - (v - lo) / (hi_v - lo) * (BASE - TOP)
    xa = xs[na - 1]
    b = _legend([("line", "primary", p.get("act_name", "Thực tế")), ("dash", "data", p.get("p50_name", "Dự báo giữa P50")),
                 ("bar", "onblue1", p.get("band_name", "Khoảng 10–90"))])
    up = [(xa, Y(act[-1]))] + [(xs[na + i], Y(v)) for i, v in enumerate(p90)]
    dn = [(xs[na + i], Y(v)) for i, v in enumerate(p10)][::-1]
    b.append(f'<path d="{_path(up + dn)}" style="fill:var(--onblue1)"/>')
    xt = xa + (xs[na] - xa) / 2 if nf else xa
    b.append(f'<line x1="{xt:.1f}" y1="{TOP - 40}" x2="{xt:.1f}" y2="{BASE + 8}" style="stroke:var(--sub);stroke-width:1;stroke-dasharray:3 3"/>')
    b.append(T(xt + 6, TOP - 30, p.get("today", ""), 10, 700, "sub", "start", ";letter-spacing:0.1em"))
    b.append(f'<line x1="{X0 - 20}" y1="{BASE + 8}" x2="{X1 + 20}" y2="{BASE + 8}" style="stroke:var(--rule2);stroke-width:1"/>')
    b.append(f'<polyline points="{_poly([(xs[i], Y(v)) for i, v in enumerate(act)])}" '
             f'style="fill:none;stroke:var(--primary);stroke-width:2.6;stroke-linejoin:round"/>')
    b.append(f'<polyline points="{_poly([(xa, Y(act[-1]))] + [(xs[na + i], Y(v)) for i, v in enumerate(p50)])}" '
             f'style="fill:none;stroke:var(--data);stroke-width:2.2;stroke-dasharray:6 4"/>')
    for i, v in enumerate(act):
        b.append(f'<circle cx="{xs[i]:.1f}" cy="{Y(v):.1f}" r="3.5" style="fill:var(--primary);stroke:var(--white);stroke-width:1.5"/>')
    hi = p.get("hi", 0)
    for i, v in enumerate(p50):
        x, y = xs[na + i], Y(v)
        hot = i == hi
        b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{6 if hot else 4}" style="fill:var(--{"accent" if hot else "white"});'
                 f'stroke:var(--{"white" if hot else "data"});stroke-width:2"/>')
        b.append(T(x, Y(p90[i]) - 10, p["p50_labels"][i], 14 if hot else 11.5, 700 if hot else 600, "accent" if hot else "ink"))
    for i in sorted({0, na - 1}):
        b.append(T(xs[i], Y(act[i]) - 12, p["act_labels"][i], 11.5, 600, "body"))
    b.append(T(X1 + 12, Y(p90[-1]) + 4, "P90 " + p["p90_last"], 10.5, 600, "sub", "start"))
    b.append(T(X1 + 12, Y(p10[-1]) + 4, "P10 " + p["p10_last"], 10.5, 600, "sub", "start"))
    for x, lab in zip(xs, p["labels"]):
        b.append(T(x, BASE + 30, lab, 11, 500))
    if p.get("note"):
        b.append(T(X0 - 20, H - 6, p["note"], 10.5, 500, "sub", "start"))
    return svg(W, H, p.get("aria", "fan"), b)


def gap(p):
    """Mỗi mục tiêu một dòng: dải 10–90 của dự báo, chấm P50, vạch mục tiêu, khoảng hụt."""
    W = INSIGHT_W
    rows = p["rows"]
    X0, X1 = 70, 590
    lo, hi_v = p["lo"], p["hi"]
    X = lambda v: X0 + (v - lo) / ((hi_v - lo) or 1) * (X1 - X0)
    RH = 136
    top0 = max(4, (INSIGHT_H - RH * len(rows)) / 2 - 6)
    b = []
    for k, r in enumerate(rows):
        y = top0 + k * RH
        bad = r["gap"] < 0
        b.append(T(0, y + 16, r["name"], 14, 700, "ink", "start"))
        b.append(T(W, y + 16, r["prob_label"], 11.5, 700, "accent" if bad else "improve", "end"))
        b.append(T(X(r["target"]), y + 42, r["target_label"], 11.5, 700, "accent"))
        b.append(f'<rect x="{X(r["p10"]):.1f}" y="{y + 54}" width="{max(X(r["p90"]) - X(r["p10"]), 3):.1f}" height="18" '
                 f'rx="4" style="fill:var(--onblue1)"/>')
        b.append(f'<line x1="{X(r["target"]):.1f}" y1="{y + 48}" x2="{X(r["target"]):.1f}" y2="{y + 78}" '
                 f'style="stroke:var(--accent);stroke-width:2.5"/>')
        b.append(f'<circle cx="{X(r["p50"]):.1f}" cy="{y + 63}" r="7" style="fill:var(--data);stroke:var(--white);stroke-width:2"/>')
        b.append(T(X(r["p10"]) - 8, y + 67, r["p10_label"], 10.5, 500, "sub", "end"))
        b.append(T(X(r["p90"]) + 8, y + 67, r["p90_label"], 10.5, 500, "sub", "start"))
        b.append(T(X(r["p50"]), y + 96, r["p50_label"], 11.5, 700, "data"))
        a, z = sorted((X(r["p50"]), X(r["target"])))
        yb = y + 110
        b.append(f'<line x1="{a:.1f}" y1="{yb}" x2="{z:.1f}" y2="{yb}" style="stroke:var(--sub);stroke-width:1"/>')
        b.append(f'<line x1="{a:.1f}" y1="{yb - 5}" x2="{a:.1f}" y2="{yb + 5}" style="stroke:var(--sub);stroke-width:1"/>')
        b.append(f'<line x1="{z:.1f}" y1="{yb - 5}" x2="{z:.1f}" y2="{yb + 5}" style="stroke:var(--sub);stroke-width:1"/>')
        b.append(T((a + z) / 2, yb + 18, r["gap_label"], 12.5, 700, "accent" if bad else "improve"))
        if k < len(rows) - 1:
            b.append(f'<line x1="0" y1="{y + RH - 4:.1f}" x2="{W}" y2="{y + RH - 4:.1f}" style="stroke:var(--rule);stroke-width:1"/>')
    return svg(W, INSIGHT_H, p.get("aria", "gap"), b)


def prep(p):
    """Mỗi kỳ một nhóm cột: mức chuẩn bị của từng nhóm chi phí cao hơn hay thấp hơn dự báo giữa (P50) bao nhiêu %,
    dưới trục là mức chuẩn bị bằng số."""
    W, H = INSIGHT_W, INSIGHT_H
    cols, groups = p["cols"], p["groups"]
    n = len(cols)
    X0, X1, TOP, SPAN = 30, 650, 70, 210
    slot = (X1 - X0) / n
    fills = ["accent", "data", "improve"]
    b = _legend([("dot", fills[j], g) for j, g in enumerate(groups)] + [("tick", "sub", p.get("zero_label", "0 = dự báo giữa P50"))])
    pcts = [l["pct"] for c in cols for l in c["levels"]]
    pos, neg = max(pcts + [0]), max([-x for x in pcts] + [0])
    k = SPAN / ((pos + neg) or 1)
    ZERO = TOP + 22 + pos * k
    BASE = TOP + 22 + SPAN + 46
    b.append(f'<line x1="20" y1="{ZERO:.1f}" x2="{W - 20}" y2="{ZERO:.1f}" style="stroke:var(--sub);stroke-width:1.2"/>')
    for i, c in enumerate(cols):
        cx = X0 + slot * (i + .5)
        hot = i == p.get("hi")
        lv = c["levels"]
        bw = min(28, slot * .3)
        for j, l in enumerate(lv):
            x = cx + (j - (len(lv) - 1) / 2) * (bw + 6) - bw / 2
            y0 = ZERO - l["pct"] * k
            b.append(f'<path d="{col_path(x, y0, bw, ZERO, r=3)}" style="fill:var(--{fills[j]})"/>')
            ty = y0 - 7 if l["pct"] >= 0 else y0 + 16
            b.append(T(x + bw / 2, ty, l["pct_lab"], 11, 700 if hot else 600, fills[j]))
        b.append(T(cx, BASE, c["label"], 12, 700 if hot else 600, "accent" if hot else "ink"))
        for j, l in enumerate(lv):
            b.append(T(cx, BASE + 18 + j * 16, l["lab"], 11, 600 if hot else 500, fills[j]))
    b.append(f'<line x1="20" y1="{BASE - 18}" x2="{W - 20}" y2="{BASE - 18}" style="stroke:var(--rule2);stroke-width:1"/>')
    return svg(W, H, p.get("aria", "prep"), b)


def capacity(p):
    """Ngày cao nhất (hoặc các ngày vượt) theo đơn vị năng lực: P50, P90 so với mức tối đa, phần còn trống ghi trên hình."""
    W, H = INSIGHT_W, INSIGHT_H
    rows = p["rows"]
    X0, X1 = 150, 600
    vmax = p["vmax"] or 1
    X = lambda v: X0 + v / vmax * (X1 - X0)
    n = len(rows)
    rh = min(130, 280 / max(n, 1))
    top = 74 + max(0, (280 - rh * n) / 2)
    b = _legend([("bar", "onblue1", "P90"), ("bar", "data", "Dự báo giữa P50")])
    xl = X(p["limit"])
    b.append(f'<line x1="{xl:.1f}" y1="50" x2="{xl:.1f}" y2="{top + rh * n:.1f}" '
             f'style="stroke:var(--accent);stroke-width:2;stroke-dasharray:6 4"/>')
    b.append(T(xl, 42, p["limit_label"], 11.5, 700, "accent", "end" if xl > W - 120 else "middle"))
    for i, r in enumerate(rows):
        cy = top + i * rh + rh / 2
        bh = min(40, rh * .32)
        b.append(T(0, cy - 2, r["name"], 15 if n == 1 else 13, 700, "ink", "start"))
        b.append(T(0, cy + 16, r["sub"], 11, 500, "sub", "start"))
        for key, y, fill, ink in (("p90", cy - bh - 2, "onblue1", "accent"), ("p50", cy + 2, "data", "white")):
            w = max(X(r[key]) - X0, 2)
            b.append(f'<rect x="{X0}" y="{y:.1f}" width="{w:.1f}" height="{bh:.1f}" rx="4" style="fill:var(--{fill})"/>')
            lab = r[key + "_label"]
            if w > len(lab) * 7.5 + 20:
                b.append(T(X0 + w - 10, y + bh / 2 + 4.5, lab, 12, 700, ink, "end"))
            else:
                b.append(T(X0 + w + 8, y + bh / 2 + 4.5, lab, 12, 700, "body", "start"))
        if r.get("room_label") and xl - X(r["p90"]) > len(r["room_label"]) * 6.6 + 16:
            xm = (X(r["p90"]) + xl) / 2
            ya = cy - bh - 12
            b.append(f'<line x1="{X(r["p90"]):.1f}" y1="{ya:.1f}" x2="{xl:.1f}" y2="{ya:.1f}" style="stroke:var(--improve);stroke-width:1.2"/>')
            b.append(T(xm, ya - 6, r["room_label"], 11, 700, "improve"))
    b.append(f'<line x1="{X0}" y1="60" x2="{X0}" y2="{top + rh * n:.1f}" style="stroke:var(--rule2);stroke-width:1"/>')
    if p.get("note"):
        b.append(T(0, H - 10, p["note"], 12.5, 700, p.get("note_color", "improve"), "start"))
    return svg(W, H, p.get("aria", "capacity"), b)


# ── deck ước tính (value-estimation) và deck chấm điểm (risk-scoring), bản 3.1 ───────────────────────────
def segments(p):
    """Nhóm gánh sai số nặng: mỗi dòng hai thanh (phần số ca, phần sai số) và tỷ lệ sai số ÷ số ca."""
    W = INSIGHT_W
    rows = p["rows"]
    n = len(rows)
    X0, X1 = 250, 560
    vmax = max([r["err_pct"] for r in rows] + [r["rows_pct"] for r in rows]) * 1.12 or 1
    X = lambda v: X0 + v / vmax * (X1 - X0)
    top = 50
    rh = min(70, (INSIGHT_H - top - 10) / max(n, 1))
    b = _legend([("bar", "onblue1", p.get("rows_name", "Phần số ca")), ("bar", "data", p.get("err_name", "Phần sai số")),
                 ("bar", "accent", p.get("hot_name", "Nhóm nhấn"))])
    b.append(T(W, 14, p.get("ratio_name", "sai số ÷ số ca"), 11, 600, "sub", "end"))
    for i, r in enumerate(rows):
        cy = top + i * rh + rh / 2
        hot = r.get("hot")
        b.append(T(0, cy - 3, r["name"], 13, 700, "accent" if hot else "ink", "start"))
        b.append(T(0, cy + 14, r.get("sub", ""), 10.5, 500, "sub", "start"))
        for key, y, fill in (("rows", cy - 15, "onblue1"), ("err", cy + 2, "accent" if hot else "data")):
            w = max(X(r[key + "_pct"]) - X0, 2)
            b.append(f'<rect x="{X0}" y="{y:.1f}" width="{w:.1f}" height="12" rx="3" style="fill:var(--{fill})"/>')
            b.append(T(X0 + w + 6, y + 10, r[key + "_lab"], 11, 700 if key == "err" else 500, "ink" if key == "err" else "sub", "start"))
        b.append(T(W, cy + 4, r["ratio_lab"], 14 if hot else 12.5, 700, "accent" if hot else "body", "end"))
        if i < n - 1:
            b.append(f'<line x1="0" y1="{top + (i + 1) * rh:.1f}" x2="{W}" y2="{top + (i + 1) * rh:.1f}" style="stroke:var(--rule);stroke-width:1"/>')
    b.append(f'<line x1="{X0}" y1="{top - 4}" x2="{X0}" y2="{top + rh * n:.1f}" style="stroke:var(--rule2);stroke-width:1"/>')
    return svg(W, INSIGHT_H, p.get("aria", "segments"), b)


def hist(p):
    """Phân bố dự đoán giữa (P50) của các ca được chấm, kèm vạch trung bình P10 · P50 · P90."""
    W, H = INSIGHT_W, INSIGHT_H
    bins = p["bins"]
    n = len(bins)
    X0, X1, TOP, BASE = 40, 630, 104, 330
    lo, hi_v = p["lo"], p["hi"]
    X = lambda v: X0 + (v - lo) / ((hi_v - lo) or 1) * (X1 - X0)
    nmax = max(bn["n"] for bn in bins) or 1
    slot = (X1 - X0) / n
    b, labs = [], []
    for i, bn in enumerate(bins):
        x = X0 + i * slot + 3
        h = bn["n"] / nmax * (BASE - TOP)
        hot = bn.get("hot")
        b.append(f'<path d="{col_path(x, BASE - h, slot - 6, BASE, r=3)}" style="fill:var(--{"data" if hot else "onblue1"})"/>')
        labs.append((x + (slot - 6) / 2, BASE - h - 7, bn["n_lab"], hot))
    for i, (v, lab) in enumerate(p.get("xticks") or []):
        b.append(T(X(v), BASE + 20, lab, 11, 500))
    b.append(f'<line x1="{X0 - 10}" y1="{BASE}" x2="{X1 + 10}" y2="{BASE}" style="stroke:var(--rule2);stroke-width:1"/>')
    cols = {"p10": "sub", "p50": "accent", "p90": "sub"}
    for k, m in enumerate(p.get("marks") or []):
        xm = X(m["v"])
        y = 30 + k * 18
        b.append(f'<line x1="{xm:.1f}" y1="{y + 4}" x2="{xm:.1f}" y2="{BASE}" style="stroke:var(--{cols.get(m["key"], "sub")});'
                 f'stroke-width:{2 if m["key"] == "p50" else 1.2};stroke-dasharray:4 3"/>')
        b.append(T(xm + 6, y, m["lab"], 11.5 if m["key"] == "p50" else 10.5, 700 if m["key"] == "p50" else 600,
                   cols.get(m["key"], "sub"), "start", ";paint-order:stroke;stroke:var(--white);stroke-width:4px"))
    xs_mark = [X(m["v"]) for m in p.get("marks") or []]
    for cx, y, lab, hot in labs:           # số trên cột vẽ sau vạch, vạch nào cắt qua số thì lót nền trắng
        w = len(lab) * 7 + 6
        if any(abs(xm - cx) < w / 2 + 2 for xm in xs_mark):
            b.append(f'<rect x="{cx - w / 2:.1f}" y="{y - 12:.1f}" width="{w:.1f}" height="16" style="fill:var(--white)"/>')
        b.append(T(cx, y, lab, 11.5, 700 if hot else 600, "ink" if hot else "body"))
    b.append(T(X1 + 10, BASE + 40, p.get("x_name", ""), 11, 600, "sub", "end"))
    if p.get("note"):
        b.append(T(0, H - 8, p["note"], 12, 700, "improve", "start"))
    return svg(W, H, p.get("aria", "hist"), b)


def compare(p):
    """Mỗi chỉ số một khối, mỗi phương án một thanh ngang; thang riêng từng khối, số âm vẽ sang trái đường 0."""
    W = INSIGHT_W
    rows = p["rows"]
    NAME_W, X0, X1 = 168, 176, 560
    ns = max(len(r["series"]) for r in rows)
    block = 24 + ns * 24
    gap = max(10, (INSIGHT_H - block * len(rows)) / max(len(rows), 1))
    b = []
    y = gap / 2
    for k, r in enumerate(rows):
        vals = [s["v"] for s in r["series"]]
        pos, neg = max(vals + [0]), max([-v for v in vals] + [0])
        span = (pos + neg) or 1
        xz = X0 + neg / span * (X1 - X0)
        sc = (X1 - X0) / span
        b.append(T(0, y + 14, r["name"], 13.5, 700, "ink", "start"))
        for j, s in enumerate(r["series"]):
            yb = y + 26 + j * 24
            col = s.get("col") or ("accent" if s.get("hot") else "onblue2")
            w = max(abs(s["v"]) * sc, 2)
            xb = xz if s["v"] >= 0 else xz - w
            b.append(T(NAME_W, yb + 12, s["name"], 11.5, 700 if s.get("hot") else 500, "accent" if s.get("hot") else "body", "end"))
            b.append(f'<rect x="{xb:.1f}" y="{yb:.1f}" width="{w:.1f}" height="16" rx="3" style="fill:var(--{col})"/>')
            lx = xb + w + 6 if s["v"] >= 0 else xz + 6
            b.append(T(lx, yb + 12.5, s["lab"], 12 if s.get("hot") else 11.5, 700, "accent" if s.get("hot") else "ink", "start"))
        if neg:
            b.append(f'<line x1="{xz:.1f}" y1="{y + 22}" x2="{xz:.1f}" y2="{y + 26 + ns * 24:.1f}" style="stroke:var(--sub);stroke-width:1"/>')
        y += block + gap
        if k < len(rows) - 1:
            b.append(f'<line x1="0" y1="{y - gap / 2:.1f}" x2="{W}" y2="{y - gap / 2:.1f}" style="stroke:var(--rule);stroke-width:1"/>')
    return svg(W, INSIGHT_H, p.get("aria", "compare"), b)


def quantile(p):
    """Chi phí mỗi ca theo phân vị được báo: đường chi phí, vạch phân vị chọn theo chi phí và theo mục tiêu đúng hẹn,
    mức của cách đang làm."""
    W, H = INSIGHT_W, INSIGHT_H
    pts = p["pts"]
    X0, X1, TOP, BASE = 50, 610, 108, 330
    qs = [q for q, _ in pts]
    vals = [v for _, v in pts] + ([p["ref"]["v"]] if p.get("ref") else [])
    lo, hi_v = min(vals), max(vals)
    pad = (hi_v - lo) * .08 or 1
    lo, hi_v = lo - pad, hi_v + pad
    X = lambda q: X0 + (q - qs[0]) / ((qs[-1] - qs[0]) or 1) * (X1 - X0)
    Y = lambda v: BASE - (v - lo) / (hi_v - lo) * (BASE - TOP)
    b = _legend([("line", "data", p.get("line_name", "Chi phí mỗi ca")), ("dash", "sub", p.get("ref_name", "Cách đang làm"))])
    b.append(f'<line x1="{X0 - 10}" y1="{BASE + 6}" x2="{X1 + 10}" y2="{BASE + 6}" style="stroke:var(--rule2);stroke-width:1"/>')
    for q, lab in p.get("xticks") or []:
        b.append(T(X(q), BASE + 26, lab, 11, 500))
    if p.get("ref"):
        yr = Y(p["ref"]["v"])
        b.append(f'<line x1="{X0}" y1="{yr:.1f}" x2="{X1}" y2="{yr:.1f}" style="stroke:var(--sub);stroke-width:1.4;stroke-dasharray:5 4"/>')
        b.append(T(X0, yr - 8, p["ref"]["lab"], 11, 600, "sub", "start"))
    b.append(f'<polyline points="{_poly([(X(q), Y(v)) for q, v in pts])}" style="fill:none;stroke:var(--data);stroke-width:2.6;stroke-linejoin:round"/>')
    marks = [m for m in (p.get("chosen"), p.get("target")) if m]
    for k, m in enumerate(marks):
        xm, ym = X(m["q"]), Y(m["v"])
        hot = k == 0
        col = "accent" if hot else "improve"
        b.append(f'<line x1="{xm:.1f}" y1="{TOP - 38}" x2="{xm:.1f}" y2="{BASE + 6}" style="stroke:var(--{col});stroke-width:1.2;stroke-dasharray:3 3"/>')
        b.append(f'<circle cx="{xm:.1f}" cy="{ym:.1f}" r="{6 if hot else 5}" style="fill:var(--{col});stroke:var(--white);stroke-width:2"/>')
        left = hot and len(marks) > 1
        xa, anc = (xm - 8, "end") if left else (xm + 8, "start")
        b.append(T(xa, TOP - 30, m["lab1"], 12.5 if hot else 11.5, 700, col, anc))
        b.append(T(xa, TOP - 14, m["lab2"], 11, 600, "body", anc))
    if p.get("note"):
        b.append(T(0, H - 8, p["note"], 12, 700, "improve", "start"))
    return svg(W, H, p.get("aria", "quantile"), b)


def buffer(p):
    """Nhóm chưa đạt mục tiêu đúng hẹn: chấm rỗng = tỷ lệ đúng hẹn hiện tại, chấm đặc = sau khi cộng đệm, vạch = mục tiêu."""
    W = INSIGHT_W
    rows = p["rows"]
    n = len(rows)
    X0, X1 = 240, 600
    lo, hi_v = p["lo"], p["hi"]
    X = lambda v: X0 + (v - lo) / ((hi_v - lo) or 1) * (X1 - X0)
    top = 74
    rh = min(96, (INSIGHT_H - top - 30) / max(n, 1))
    b = _legend([("dot", "rule2", p.get("now_name", "Đúng hẹn khi báo mức chung")), ("dot", "data", p.get("after_name", "Sau khi cộng đệm"))])
    xt = X(p["target"])
    b.append(f'<line x1="{xt:.1f}" y1="{top - 30}" x2="{xt:.1f}" y2="{top + rh * n:.1f}" style="stroke:var(--accent);stroke-width:2;stroke-dasharray:6 4"/>')
    b.append(T(xt, top - 36, p["target_lab"], 11.5, 700, "accent", "middle"))
    for i, r in enumerate(rows):
        cy = top + i * rh + rh / 2
        b.append(T(0, cy - 2, r["name"], 13.5, 700, "ink", "start"))
        b.append(T(0, cy + 16, r.get("sub", ""), 10.5, 500, "sub", "start"))
        xa, xb = X(r["now"]), X(r["after"])
        b.append(f'<line x1="{xa:.1f}" y1="{cy:.1f}" x2="{xb:.1f}" y2="{cy:.1f}" style="stroke:var(--data);stroke-width:2.4"/>')
        b.append(f'<circle cx="{xa:.1f}" cy="{cy:.1f}" r="6" style="fill:var(--white);stroke:var(--sub);stroke-width:2"/>')
        b.append(f'<circle cx="{xb:.1f}" cy="{cy:.1f}" r="7" style="fill:var(--data);stroke:var(--white);stroke-width:2"/>')
        b.append(T(xa - 10, cy + 4.5, r["now_lab"], 11.5, 600, "sub", "end", HALO))
        b.append(T(xb + 11, cy + 4.5, r["after_lab"], 12.5, 700, "ink", "start", HALO))
        b.append(T((xa + xb) / 2, cy - 12, r["buf_lab"], 11, 700, "improve", "middle", HALO))
        if i < n - 1:
            b.append(f'<line x1="0" y1="{top + (i + 1) * rh:.1f}" x2="{W}" y2="{top + (i + 1) * rh:.1f}" style="stroke:var(--rule);stroke-width:1"/>')
    for v, lab in p.get("xticks") or []:
        b.append(T(X(v), top + rh * n + 18, lab, 11, 500))
    return svg(W, INSIGHT_H, p.get("aria", "buffer"), b)


def lift(p):
    """10 nhóm theo xác suất giảm dần: tỷ lệ thật của từng nhóm, vạch tỷ lệ chung, phần bắt được cộng dồn dưới trục."""
    W, H = INSIGHT_W, INSIGHT_H
    cols = p["cols"]
    n = len(cols)
    X0, X1, TOP, BASE = 92, 650, 64, 300
    slot = (X1 - X0) / n
    bw = min(40, slot * .62)
    vmax = max([c["v"] for c in cols] + [p.get("prev", 0)]) * 1.1 or 1
    Y = lambda v: BASE - v / vmax * (BASE - TOP)
    b, labs = [], []
    for i, c in enumerate(cols):
        cx = X0 + slot * (i + .5)
        hot = c.get("hot")
        b.append(f'<path d="{col_path(cx - bw / 2, Y(c["v"]), bw, BASE)}" style="fill:var(--{"accent" if hot else "onblue2"})"/>')
        labs.append((cx, Y(c["v"]) - 7, c["v_lab"], hot))
        b.append(T(cx, BASE + 19, c["lab"], 11.5, 700 if hot else 500, "accent" if hot else "body"))
        b.append(T(cx, BASE + 41, c["lift_lab"], 11, 600, "body"))
        b.append(T(cx, BASE + 61, c["cum_lab"], 11, 700 if hot else 500, "improve" if hot else "sub"))
    b.append(f'<line x1="{X0 - 6}" y1="{BASE}" x2="{X1}" y2="{BASE}" style="stroke:var(--rule2);stroke-width:1"/>')
    if p.get("prev") is not None:
        yp = Y(p["prev"])
        b.append(f'<line x1="{X0 - 6}" y1="{yp:.1f}" x2="{X1}" y2="{yp:.1f}" style="stroke:var(--sub);stroke-width:1.4;stroke-dasharray:5 4"/>')
        b.append(T(X1, yp - 7, p["prev_lab"], 11, 600, "sub", "end", ";paint-order:stroke;stroke:var(--white);stroke-width:4px"))
    yp = Y(p["prev"]) if p.get("prev") is not None else -99
    for cx, y, lab, hot in labs:           # số trên cột vẽ sau vạch tỷ lệ chung, vạch cắt qua số thì lót nền trắng
        if y - 13 < yp < y + 4:
            w = len(lab) * 7 + 6
            b.append(f'<rect x="{cx - w / 2:.1f}" y="{y - 13:.1f}" width="{w:.1f}" height="17" style="fill:var(--white)"/>')
        b.append(T(cx, y, lab, 12.5 if hot else 11, 700 if hot else 600, "accent" if hot else "body"))
    for k, lab in enumerate(p.get("row_names") or ("Nhóm", "Gấp tỷ lệ chung", "Bắt được cộng dồn")):
        b.append(T(0, BASE + 19 + k * 21, lab, 10.5, 700, "sub", "start"))
    b.append(T(0, 22, p.get("y_name", ""), 11, 600, "sub", "start"))
    if p.get("note"):
        b.append(T(0, H - 6, p["note"], 12, 700, "improve", "start"))
    return svg(W, H, p.get("aria", "lift"), b)


def threshold(p):
    """Ba ngưỡng đặt cạnh nhau: precision và recall trên đoạn kiểm tra, dưới trục là ngưỡng, số ca chọn và lợi nhuận."""
    W, H = INSIGHT_W, INSIGHT_H
    groups = p["groups"]
    n = len(groups)
    X0, X1, TOP, BASE = 10, 650, 70, 260
    slot = (X1 - X0) / n
    fills = ("data", "onblue2")
    b = _legend([("bar", fills[j], nm) for j, nm in enumerate(p.get("bar_names") or ("Precision", "Recall"))])
    for i, g in enumerate(groups):
        cx = X0 + slot * (i + .5)
        hot = g.get("hot")
        if hot:
            b.append(f'<rect x="{X0 + slot * i + 8:.1f}" y="{TOP - 34}" width="{slot - 16:.1f}" height="{H - TOP + 26}" rx="10" style="fill:var(--tint)"/>')
        bw = 54
        for j, bar in enumerate(g["bars"]):
            x = cx + (j - .5) * (bw + 14) - bw / 2
            h = bar["v"] / 100 * (BASE - TOP)
            b.append(f'<path d="{col_path(x, BASE - h, bw, BASE)}" style="fill:var(--{fills[j] if not (hot and j == 0) else "accent"})"/>')
            b.append(T(x + bw / 2, BASE - h - 8, bar["lab"], 14 if hot else 12.5, 700, "accent" if hot and j == 0 else "ink"))
        b.append(T(cx, BASE + 24, g["name"], 13, 700, "accent" if hot else "ink"))
        b.append(T(cx, BASE + 44, g["thr_lab"], 11.5, 600, "body"))
        b.append(T(cx, BASE + 66, g["profit_lab"], 13 if hot else 12, 700, "improve" if hot else "body"))
        b.append(T(cx, BASE + 86, g["flag_lab"], 11, 500, "sub"))
    b.append(f'<line x1="{X0}" y1="{BASE}" x2="{X1}" y2="{BASE}" style="stroke:var(--rule2);stroke-width:1"/>')
    return svg(W, H, p.get("aria", "threshold"), b)


def profit(p):
    """Lợi nhuận kỳ vọng cộng dồn theo số người liên hệ (xếp theo lợi nhuận kỳ vọng giảm dần), vạch năng lực, đỉnh."""
    W, H = INSIGHT_W, INSIGHT_H
    pts = p["pts"]
    X0, X1, TOP, BASE = 60, 600, 78, 318
    xmax = max(x for x, _ in pts) or 1
    vals = [v for _, v in pts] + [0]
    lo, hi_v = min(vals), max(vals)
    pad = (hi_v - lo) * .08 or 1
    lo, hi_v = lo - pad, hi_v + pad
    X = lambda x: X0 + x / xmax * (X1 - X0)
    Y = lambda v: BASE - (v - lo) / (hi_v - lo) * (BASE - TOP)
    b = _legend([("line", "data", p.get("line_name", "Lợi nhuận kỳ vọng cộng dồn"))])
    yz = Y(0)
    b.append(f'<line x1="{X0}" y1="{yz:.1f}" x2="{X1}" y2="{yz:.1f}" style="stroke:var(--sub);stroke-width:1;stroke-dasharray:4 4"/>')
    b.append(T(X0 - 8, yz + 4, "0", 11, 500, "sub", "end"))
    b.append(f'<line x1="{X0}" y1="{BASE + 6}" x2="{X1}" y2="{BASE + 6}" style="stroke:var(--rule2);stroke-width:1"/>')
    for x, lab in p.get("xticks") or []:
        b.append(T(X(x), BASE + 26, lab, 11, 500))
    b.append(T(X1, BASE + 46, p.get("x_name", ""), 11, 600, "sub", "end"))
    b.append(f'<polyline points="{_poly([(X(x), Y(v)) for x, v in pts])}" style="fill:none;stroke:var(--data);stroke-width:2.6;stroke-linejoin:round"/>')
    cap = p.get("cap")
    if cap:
        xc, yc = X(cap["x"]), Y(cap["y"])
        b.append(f'<line x1="{xc:.1f}" y1="{TOP - 34}" x2="{xc:.1f}" y2="{BASE + 6}" style="stroke:var(--accent);stroke-width:2;stroke-dasharray:6 4"/>')
        b.append(T(xc - 8, TOP - 24, cap["lab"], 12, 700, "accent", "end"))
        b.append(f'<circle cx="{xc:.1f}" cy="{yc:.1f}" r="6.5" style="fill:var(--accent);stroke:var(--white);stroke-width:2"/>')
        b.append(T(xc - 12, yc - 10, cap["val_lab"], 13, 700, "accent", "end", ";paint-order:stroke;stroke:var(--white);stroke-width:4px"))
    best = p.get("best")
    if best:
        xb, yb = X(best["x"]), Y(best["y"])
        b.append(f'<circle cx="{xb:.1f}" cy="{yb:.1f}" r="4.5" style="fill:var(--white);stroke:var(--improve);stroke-width:2"/>')
        b.append(T(xb + 10, yb - 12, best["lab"], 11, 600, "improve", "start", ";paint-order:stroke;stroke:var(--white);stroke-width:4px"))
    end = p.get("end")
    if end:
        b.append(T(X(pts[-1][0]) - 14, Y(pts[-1][1]) + 4, end, 11, 600, "sub", "end", ";paint-order:stroke;stroke:var(--white);stroke-width:4px"))
    return svg(W, H, p.get("aria", "profit"), b)


def calllist(p):
    """Bảng các ca xếp đầu: thứ hạng, mã, xác suất (kèm thanh nhỏ), nhóm rủi ro, lợi nhuận kỳ vọng, quyết định."""
    W = INSIGHT_W
    cols, rows = p["cols"], p["rows"]
    xs, x = [], 0
    for c in cols:
        xs.append(x)
        x += c["w"]
    RH = min(32, (INSIGHT_H - 56) / max(len(rows), 1))
    top = 34
    b = []
    for c, x0 in zip(cols, xs):
        ax = {"l": x0 + 8, "r": x0 + c["w"] - 8, "c": x0 + c["w"] / 2}[c.get("align", "l")]
        b.append(T(ax, 20, c["head"], 10.5, 700, "sub", {"l": "start", "r": "end", "c": "middle"}[c.get("align", "l")],
                   ";letter-spacing:0.06em"))
    b.append(f'<line x1="0" y1="{top - 6}" x2="{W}" y2="{top - 6}" style="stroke:var(--rule2);stroke-width:1"/>')
    for i, r in enumerate(rows):
        y = top + i * RH
        if r.get("hot"):
            b.append(f'<rect x="0" y="{y:.1f}" width="{W}" height="{RH - 2:.1f}" rx="5" style="fill:var(--tint)"/>')
        for k, (c, x0) in enumerate(zip(cols, xs)):
            cell = r["cells"][k]
            if c.get("bar") is not None:
                v = max(0.0, min(1.0, float(r["bars"][k])))
                bx = x0 + 8
                b.append(f'<rect x="{bx:.1f}" y="{y + RH / 2 - 5:.1f}" width="56" height="10" rx="3" style="fill:var(--rule)"/>')
                b.append(f'<rect x="{bx:.1f}" y="{y + RH / 2 - 5:.1f}" width="{max(56 * v, 1.5):.1f}" height="10" rx="3" style="fill:var(--data)"/>')
                b.append(T(x0 + c["w"] - 8, y + RH / 2 + 4.5, cell, 12, 700, "ink", "end"))
                continue
            ax = {"l": x0 + 8, "r": x0 + c["w"] - 8, "c": x0 + c["w"] / 2}[c.get("align", "l")]
            b.append(T(ax, y + RH / 2 + 4.5, cell, 12, 700 if k <= 1 else 500, "accent" if c.get("hot_col") and r.get("hot") else "ink",
                       {"l": "start", "r": "end", "c": "middle"}[c.get("align", "l")]))
        b.append(f'<line x1="0" y1="{y + RH - 1:.1f}" x2="{W}" y2="{y + RH - 1:.1f}" style="stroke:var(--rule);stroke-width:1"/>')
    if p.get("note"):
        b.append(T(0, INSIGHT_H - 8, p["note"], 12, 700, "improve", "start"))
    return svg(W, INSIGHT_H, p.get("aria", "calllist"), b)


RENDER = {"line": line, "bridge": bridge, "dumbbell": dumbbell, "bars": bars, "gun": gun, "matrix": matrix,
          "fan": fan, "gap": gap, "prep": prep, "capacity": capacity,
          "segments": segments, "hist": hist, "compare": compare, "quantile": quantile, "buffer": buffer,
          "lift": lift, "threshold": threshold, "profit": profit, "calllist": calllist}


def render(kind, payload):
    return RENDER[kind](payload)


# ── icon Lucide (lucide.dev, ISC) cho minh họa cover ────────────────────────
ICONS = {
    "megaphone": '<path d="M11 6a13 13 0 0 0 8.4-2.8A1 1 0 0 1 21 4v12a1 1 0 0 1-1.6.8A13 13 0 0 0 11 14H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z"/><path d="M6 14a12 12 0 0 0 2.4 7.2 2 2 0 0 0 3.2-2.4A8 8 0 0 1 10 14"/><path d="M8 6v8"/>',
    "package": '<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/><path d="M12 22V12"/><polyline points="3.29 7 12 12 20.71 7"/><path d="m7.5 4.27 9 5.15"/>',
    "shopping-cart": '<circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"/>',
    "truck": '<path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="M16 3.128a4 4 0 0 1 0 7.744"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/>',
    "wallet": '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
    "store": '<path d="M15 21v-5a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v5"/><path d="M17.774 10.31a1.12 1.12 0 0 0-1.549 0 2.5 2.5 0 0 1-3.451 0 1.12 1.12 0 0 0-1.548 0 2.5 2.5 0 0 1-3.452 0 1.12 1.12 0 0 0-1.549 0 2.5 2.5 0 0 1-3.77-3.248l2.889-4.184A2 2 0 0 1 7 2h10a2 2 0 0 1 1.653.873l2.895 4.192a2.5 2.5 0 0 1-3.774 3.244"/><path d="M4 10.95V19a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8.05"/>',
    "trending-down": '<path d="M16 17h6v-6"/><path d="m22 17-8.5-8.5-5 5L2 7"/>',
    "trending-up": '<path d="M16 7h6v6"/><path d="m22 7-8.5 8.5-5-5L2 17"/>',
    "chart-column": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    "receipt": '<path d="M12 17V7"/><path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8"/><path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z"/>',
    "smartphone": '<rect width="14" height="20" x="5" y="2" rx="2"/><path d="M12 18h.01"/>',
    "credit-card": '<rect width="20" height="14" x="2" y="5" rx="2"/><path d="M2 10h20"/>',
    "map-pin": '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
    "star": '<path d="M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z"/>',
    "undo-2": '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5a5.5 5.5 0 0 1-5.5 5.5H11"/>',
    "percent": '<path d="M19 5 5 19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "building-2": '<path d="M10 12h4"/><path d="M10 8h4"/><path d="M14 21v-3a2 2 0 0 0-4 0v3"/><path d="M6 10H4a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-2"/><path d="M6 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16"/>',
    "landmark": '<path d="M10 18v-7"/><path d="M11.119 2.205a2 2 0 0 1 1.762 0l7.84 3.846A.5.5 0 0 1 20.5 7h-17a.5.5 0 0 1-.22-.949z"/><path d="M14 18v-7"/><path d="M18 18v-7"/><path d="M3 22h18"/><path d="M6 18v-7"/>',
    "factory": '<path d="M12 16h.01"/><path d="M16 16h.01"/><path d="M3 19a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V8.5a.5.5 0 0 0-.769-.422l-4.462 2.844A.5.5 0 0 1 15 10.5v-2a.5.5 0 0 0-.769-.422L9.77 10.922A.5.5 0 0 1 9 10.5V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2z"/><path d="M8 16h.01"/>',
    "user-round": '<circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/>',
    "tag": '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/><circle cx="7.5" cy="7.5" r=".5"/>',
    "box": '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/>',
}


def icon(name, size, stroke="var(--onblue1)", width=1.6):
    body = ICONS.get(name, ICONS["chart-column"])
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" style="fill:none;stroke:{stroke};'
            f'stroke-width:{width};stroke-linecap:round;stroke-linejoin:round">{body}</svg>')
