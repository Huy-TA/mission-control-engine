# -*- coding: utf-8 -*-
"""build_html.py — dựng deck HTML một file từ story_arc.json (gọi qua deck.py build).

Một file tự chứa: CSS, font Montserrat (nhúng base64), chart SVG nội tuyến, script trình chiếu. Mở không cần mạng.
Giao diện chép từ deck tư vấn mẫu: slide 1280×720, xanh dương đơn sắc, không logo.
Deck dự báo (story có "input": "forecast") nạp thêm assets/deck_style_forecast.css cho hai layout zones, plan và
executive summary / phương pháp 4 cột. Deck ước tính, deck chấm điểm ("input": "estimation" · "scoring") nạp cùng file đó
cho 4 cột. Deck phân tích không nạp file đó nên ra đúng như bản 2.0.
"""
import html
import re
from pathlib import Path

import chart_svg
import deck_core as dc
import deck_visual as dv

ASSETS = Path(__file__).resolve().parent.parent / "assets"
GLYPH = {"bad": "!", "good": "✓", "act": "→"}
ZONE_CLS = {"đã chốt": "z-frozen", "còn chỉnh": "z-adjust", "còn mở": "z-open"}
ZONE_LBL = {"đã chốt": "Đã chốt", "còn chỉnh": "Còn chỉnh", "còn mở": "Còn mở"}


def e(s):
    return html.escape(str(s), quote=False)


def md(s):
    """**đậm** → <b>, ==nhấn== → <em>."""
    s = e(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"==(.+?)==", r"<em>\1</em>", s)


def md_title(s):
    return re.sub(r"==(.+?)==", r"<mark>\1</mark>", e(s))


class Deck:
    def __init__(self, story):
        self.source = story.get("source", "")

    def frame(self, s, cls, content):
        k = s.get("kicker") or ["", ""]
        return (f'<section class="slide {cls}" data-n="{s["n"]}"><div class="kicker">{e(k[0])}<span class="sep"> · </span>{e(k[1])}</div>'
                f'<h1 class="title">{md_title(s.get("title", ""))}</h1><div class="hr"></div><div class="content">{content}</div>'
                f'<div class="footer"><span>{e(self.source)}</span><span>{s["n"]:02d} / {s["total"]}</span></div></section>')

    @staticmethod
    def exhibit(s):
        return f'<div class="exhibit"><b>EXHIBIT {s["ex_no"]:02d}</b> · {e(s["exhibit"])}</div>'

    def insight(self, s):
        r = s.get("read") or {}
        k = "".join(f'<div class="kpi"><div class="v">{e(x.get("v", ""))}</div><div class="l">{e(x.get("l", ""))}</div></div>'
                    for x in s.get("kpis") or [])
        c = (f'<div class="insight"><div class="chartcard">{self.exhibit(s)}{s["svg"]}</div>'
             f'<aside class="reading"><div class="rc-eyebrow">{e(r.get("eyebrow", ""))}</div><div class="rc-head">{e(r.get("head", ""))}</div>'
             f'<div class="rc-stat">{e(r.get("stat", ""))}</div><p class="rc-body">{md(r.get("body", ""))}</p>'
             f'<div class="rc-foot">{k}</div></aside></div>')
        return self.frame(s, "bg-chart", c)

    matrix = insight

    def exec_summary(self, s):
        p = "".join(
            f'<div class="pillar card"><div class="pl-top"><span class="chip {x.get("role", "act")}">{GLYPH.get(x.get("role"), "→")}</span>'
            f'<span class="pl-l">{e(str(x.get("label") or f"INSIGHT {i:02d}").upper())}</span></div><div class="pl-h">{e(x.get("head", ""))}</div>'
            f'<p class="pl-b">{md(x.get("text", ""))}</p><div class="pl-stat"><span class="pl-v">{e(x.get("value", ""))}</span>'
            f'<span class="pl-k">{e(x.get("value_label", ""))}</span></div></div>'
            for i, x in enumerate(s.get("pillars") or [], 1))
        c = (f'<div class="es"><div class="gov"><div class="gov-l">GOVERNING THOUGHT</div><p>{md(s.get("governing", ""))}</p></div>'
             f'<div class="pillars{" n4" if len(s.get("pillars") or []) == 4 else ""}">{p}</div></div>')
        return self.frame(s, "bg-text", c)

    def framework(self, s):
        fw = "".join(f'<div class="fw-col card"><div class="fw-n">{i:02d}</div><div class="fw-bar"></div><div class="fw-h">{e(x.get("head", ""))}</div>'
                     f'<p class="fw-t">{md(x.get("text", ""))}</p><div class="fw-go">{e(x.get("go", ""))}</div></div>'
                     for i, x in enumerate(s.get("columns") or [], 1))
        d = "".join(f'<div><div class="df-h">{e(x.get("head", ""))}</div><p class="df-t">{md(x.get("text", ""))}</p></div>'
                    for x in s.get("definitions") or [])
        defs = (f'<div class="defs"><div class="defs-l">{e(s.get("definitions_label", "Mẫu số đã chốt"))}</div>'
                f'<div class="defs-g">{d}</div></div>') if d else ""
        n4 = " n4" if len(s.get("columns") or []) == 4 else ""
        return self.frame(s, "bg-text", f'<div class="fwwrap"><div class="fw{n4}">{fw}</div>{defs}</div>')

    def diagnosis(self, s):
        if s.get("factors"):
            return self.factors(s)
        st = "".join(f'<div class="step card"><div class="sp-l">{e(x.get("label", ""))}</div><p>{md(x.get("text", ""))}</p></div>'
                     for x in s.get("steps") or [])
        cause = s.get("cause") or {}
        c = (f'<div class="diag"><div class="steps">{st}</div><div class="guncard">{self.exhibit(s)}{s["svg"]}</div>'
             f'<div class="root"><div class="rt-l">{e(cause.get("label", "Nguyên nhân gốc · cần xác nhận"))}</div>'
             f'<p>{md(cause.get("text", ""))}</p></div></div>')
        return self.frame(s, "bg-chart", c)

    def factors(self, s):
        tag = {"main": "Nguyên nhân chính", "part": "Góp phần", "offset": "Bù lại", "watch": "Theo dõi",
               "out": "Đã loại", "check": "Cần xác nhận"}
        rows = "".join(
            f'<div class="fx-row"><div class="fx-f">{e(x.get("factor", ""))}</div><div class="fx-t">{md(x.get("text", ""))}</div>'
            f'<div class="fx-v">{e(x.get("value", ""))}</div><div><span class="fx-tag {e(x.get("verdict", "check"))}">'
            f'{e(x.get("verdict_text") or tag.get(x.get("verdict"), ""))}</span></div></div>'
            for x in s.get("factors") or [])
        cause = s.get("cause") or {}
        c = (f'<div class="fx"><div class="fx-head"><div>Yếu tố</div><div>Phát hiện</div><div>Mức đổi</div><div>Kết luận</div></div>{rows}</div>'
             f'<div class="root fx-root"><div class="rt-l">{e(cause.get("label", "Nguyên nhân gốc · cần xác nhận"))}</div>'
             f'<p>{md(cause.get("text", ""))}</p></div>')
        return self.frame(s, "bg-text", f'<div class="diag">{c}</div>')

    def takeaways(self, s):
        c = '<div class="tk">' + "".join(
            f'<div class="tk-cell card"><div class="tk-top"><span class="tk-dot {x.get("role", "act")}"></span><div class="tk-n">{i:02d}</div></div>'
            f'<div class="tk-txt"><div class="tk-h">{e(x.get("head", ""))}</div><p class="tk-b">{md(x.get("text", ""))}</p></div></div>'
            for i, x in enumerate(s.get("cards") or [], 1)) + "</div>"
        return self.frame(s, "bg-text", c)

    def recs(self, s):
        rows = ""
        for i, r in enumerate(s.get("rows") or [], 1):
            owner = ""
            pill = r.get("priority", "P2") + (f' · {r["due"]}' if r.get("due") else "")
            rows += (f'<div class="rc-row"><div class="rc-n">R{i}</div><div class="rc-t"><b>{e(r.get("head", ""))}</b>{md(r.get("text", ""))}</div>'
                     f'<div class="rc-o">{e(r.get("owner", ""))}</div><div><span class="pill {r.get("priority", "P2").lower()}">{e(pill)}</span></div></div>')
        c = (f'<div class="recs"><div class="rc-head-row"><div>#</div><div>Khuyến nghị</div><div>Bộ phận phụ trách</div><div>Ưu tiên · hạn</div></div>{rows}</div>'
             f'<div class="bottomline"><div class="bl-l">Bottom line</div><p>{md(s.get("bottomline", ""))}</p></div>')
        return self.frame(s, "bg-text", c)

    def zones(self, s):
        t = s.get("table") or {}
        cards = "".join(
            f'<div class="zn-card card {ZONE_CLS.get(z.get("zone"), "")}"><span class="zn-tag">{e(ZONE_LBL.get(z.get("zone"), z.get("zone", "")))}</span>'
            f'<div class="zn-h">{e(z.get("head", ""))}</div><p class="zn-t">{md(z.get("text", ""))}</p></div>'
            for z in s.get("zones") or [])
        cols = t.get("cols") or []
        n = len(cols)
        grid = f'style="grid-template-columns:150px repeat({n},1fr)"'
        head = "".join(f'<div class="zt-c {ZONE_CLS.get(c["zone"], "")}"><b>{e(c["label"])}</b>'
                       + (f'<span class="zn-chip">{e(ZONE_LBL.get(c["zone"], ""))}</span>' if c.get("zone") else "") + "</div>"
                       for c in cols)
        rows = ""
        for key, lab, cls in (("high", "Cao · P90", ""), ("mid", "Giữa · P50", " mid"), ("low", "Thấp · P10", "")):
            rows += (f'<div class="zt-row{cls}" {grid}><div class="zt-l">{lab}</div>'
                     + "".join(f'<div class="zt-c {ZONE_CLS.get(c["zone"], "")}">{e(c[key])}</div>' for c in cols) + "</div>")
        if any(c.get("deadlines") for c in cols):
            rows += (f'<div class="zt-row dl" {grid}><div class="zt-l">Hạn chốt</div>'
                     + "".join(f'<div class="zt-c {ZONE_CLS.get(c["zone"], "")}">' + "<br>".join(e(x) for x in c.get("deadlines") or []) + "</div>"
                               for c in cols) + "</div>")
        tbl = (f'<div class="zt"><div class="zt-row hd" {grid}><div class="zt-l">{e(t.get("unit", ""))}</div>{head}</div>{rows}</div>')
        c = f'<div class="zn{" only" if not cards else ""}">' + (f'<div class="zn-cards">{cards}</div>' if cards else "") + tbl + "</div>"
        return self.frame(s, "bg-text", c)

    def plan(self, s):
        t = s.get("table") or {}
        pc = t.get("plan_cols") or []
        grid = f'style="grid-template-columns:200px repeat({len(pc)},1fr)"'
        head = "".join(f'<div class="pl-c {ZONE_CLS.get(c["zone"], "")}"><span class="zn-chip">{e(ZONE_LBL.get(c["zone"], ""))}</span>'
                       f'<b>{e(c["span"])}</b></div>' for c in pc)
        rows = "".join(
            f'<div class="pl-row" {grid}><div class="pl-s"><b>{e(r.get("stream", ""))}</b><span>{e(r.get("owner", ""))}</span></div>'
            + "".join(f'<div class="pl-c {ZONE_CLS.get(pc[k]["zone"], "") if k < len(pc) else ""}">{md(x)}</div>'
                      for k, x in enumerate(r.get("cells") or []))
            + "</div>" for r in s.get("rows") or [])
        c = f'<div class="pln"><div class="pl-row hd" {grid}><div class="pl-s">Mảng việc · bộ phận</div>{head}</div>{rows}</div>'
        return self.frame(s, "bg-text", c)

    def appendix(self, s):
        rows = "".join(f'<div class="nt-row"><div class="nt-c">N-{i:02d}</div><div class="nt-t">{md(t)}</div></div>'
                       for i, t in enumerate(s.get("notes") or [], 1))
        trace = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", e(s.get("trace", "")))
        return self.frame(s, "bg-appx", f'<div class="notes-list">{rows}</div><div class="trace">{trace}</div>')

    def cover(self, s):
        name = e(s.get("report_name", "")).replace("\\n", "\n")
        name = re.sub(r"==(.+?)==", r'<span class="em">\1</span>', name).replace("\n", "<br>")
        pn = s.get("panel") or {}
        rows = "".join(f'<div class="note row"><span>{e(r.get("label", ""))}</span><span class="v">{e(r.get("value", ""))}</span></div>'
                       for r in pn.get("rows") or [])
        panel = ""
        if pn:
            panel = (f'<div class="glass phone"><div class="screen"><div class="live-row"><span class="live">● {e(pn.get("badge", ""))}</span>'
                     f'<span class="viewers">{e(pn.get("badge_right", ""))}</span></div>'
                     f'<div class="disc">{chart_svg.icon(pn.get("icon", "chart-column"), 56)}</div>'
                     f'<div class="scr-cap">{e(pn.get("caption", ""))}</div><div class="notes">{rows}</div>'
                     f'<div class="buy">{e(pn.get("cta", ""))}</div></div></div>')
        stats = ""
        for i, st in enumerate((s.get("stats") or [])[:2]):
            ic = chart_svg.icon(st["icon"], 30) if st.get("icon") else ""
            side = "<br>".join(e(x) for x in str(st.get("side", "")).replace("\\n", "\n").split("\n") if x)
            val = (f'<div class="st-row"><div class="st-v hl">{e(st.get("value", ""))}</div><div class="st-n">{side}</div></div>'
                   if side else f'<div class="st-v">{e(st.get("value", ""))}</div>')
            stats += (f'<div class="glass stat s{i + 1}{" noicon" if not ic else ""}">{ic}<div class="st-l">{e(st.get("label", ""))}</div>'
                      f'{val}<div class="st-c">{e(st.get("note", ""))}</div></div>')
        meta = "".join(f'<div><div class="ml">{e(m.get("label", ""))}</div><div class="mv">{e(m.get("value", ""))}</div></div>'
                       for m in (s.get("meta") or [])[:4])
        tag = f'<div class="tag"><span class="dot"></span>{e(s["tag"])}</div>' if s.get("tag") else ""
        return (f'<section class="slide cover" data-n="{s["n"]}"><div class="brand"><span class="diamond"></span>{e(s.get("brand", ""))}</div>'
                f'{tag}<div class="cv-text"><h1 class="report">{name}</h1><p class="sub">{md(s.get("sub", ""))}</p></div>{panel}{stats}'
                f'<div class="cv-rule"></div><div class="meta">{meta}<div class="pg">{s["n"]:02d} / {s["total"]}</div></div></section>')


def _dress(html_s, s, photos):
    """Gắn ảnh vào một slide đã dựng (chế độ có ảnh). Không đổi chữ."""
    open_tag = re.match(r'<section class="slide[^"]*" data-n="\d+">', html_s).group(0)
    lay = s["layout"]
    if lay == "cover":
        add = f'<div class="phx" style="background-image:url({dv.data_uri(photos["cover"])})"></div>'
    else:
        add = '<div class="phx-wm"></div>'
    html_s = html_s.replace(open_tag, open_tag + add, 1)
    if lay == "exec_summary":
        html_s = html_s.replace('<div class="gov">', f'<div class="gov ph-gov" style="--img:url({dv.data_uri(photos["gov"])})">', 1)
    if lay == "recs":
        html_s = html_s.replace('<div class="bottomline">',
                                f'<div class="bottomline ph-bl" style="--img:url({dv.data_uri(photos["bottomline"])})">', 1)
    if lay == "framework":
        it = iter(range(10))
        html_s = re.sub(r'<div class="fw-col card">', lambda m: (
            '<div class="fw-col card ph-col"><div class="fw-ph" style="background-image:url('
            + dv.data_uri(photos["method"][next(it) % len(photos["method"])]) + ')"></div>'), html_s)
    return html_s


def build(story, docs, out, visual=None):
    """visual: nội dung reports/visual.json (deck_visual.load). None = dựng như bản 3.2."""
    if visual:
        story = dv.prepare_story(story)
    slides, _ = dc.prepare(story, docs)
    deck = Deck(story)
    if visual:
        photos = visual["photos"]
        body = "".join(_dress(getattr(deck, s["layout"])(s), s, photos) for s in slides)
    else:
        body = "".join(getattr(deck, s["layout"])(s) for s in slides)
    css = (ASSETS / "deck_style.css").read_text(encoding="utf-8")
    if story.get("input") in ("forecast", "estimation", "scoring"):   # 4 cột executive summary / phương pháp
        css += "\n" + (ASSETS / "deck_style_forecast.css").read_text(encoding="utf-8")
    if visual:
        css += "\n" + (ASSETS / "deck_style_photos.css").read_text(encoding="utf-8").replace(
            "__WM__", f"url({dv.data_uri(visual['photos'].get('watermark', dv.WATERMARK))})")
    fonts_f = ASSETS / "fonts_embedded.css"
    fonts = fonts_f.read_text(encoding="utf-8") if fonts_f.exists() else ""
    js = (ASSETS / "deck_script.js").read_text(encoding="utf-8")
    title = dc.plain(next((s.get("report_name", "") for s in slides if s["layout"] == "cover"), story.get("file_name", "Deck")))
    title = title.replace("\\n", " ").replace("\n", " ")
    doc = ('<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>{e(title)}</title><style>\n{fonts}\n{css}</style></head><body><div id="stage">{body}</div>'
           f'<script>\n{js}</script></body></html>\n')
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out, len(slides)


def selfcheck(path):
    """Kiểm file HTML đã dựng như phần tự kiểm của prompt mẫu. Trả về list lỗi."""
    doc = Path(path).read_text(encoding="utf-8")
    vis = re.sub(r"<style.*?</style>|<script.*?</script>", "", doc, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", " ", vis))
    errs = [f"còn '{t}' trong chữ hiển thị" for t in ("**", "==", "—", ";", "TODO", "Placeholder") if t in text]
    errs += ["có thẻ <pre>"] if "<pre" in vis else []
    errs += ["có thẻ <img>"] if "<img" in vis else []
    for t in re.findall(r'<h1 class="title">(.*?)</h1>', doc):
        if len(re.sub(r"<[^>]+>", "", html.unescape(t))) > 80:
            errs.append("title quá 80 ký tự: " + re.sub(r"<[^>]+>", "", t)[:50])
        if t.count("<mark>") > 1:
            errs.append("title có hơn một cụm nhấn")
    return errs


# ── kiểm bố cục: render từng slide bằng Chromium, tìm chữ chồng, tràn khung, tràn slide ─────
LAYOUT_JS = r"""
(i) => {
  const sl = document.querySelectorAll('section.slide')[i];
  const S = sl.getBoundingClientRect();
  const out = [];
  const txt = el => (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40);
  const inSvg = el => !!el.closest('svg');
  const blocks = [];
  sl.querySelectorAll('*').forEach(el => {
    if (inSvg(el)) return;
    const own = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim());
    if (!own) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) return;
    const r = document.createRange(); r.selectNodeContents(el);
    const rects = Array.from(r.getClientRects()).filter(x => x.width > 1 && x.height > 1);
    if (!rects.length) return;
    const b = {l: Math.min(...rects.map(x => x.left)), t: Math.min(...rects.map(x => x.top)),
               r: Math.max(...rects.map(x => x.right)), b: Math.max(...rects.map(x => x.bottom))};
    blocks.push({el, b});
    if (b.r > S.right + 1 || b.b > S.bottom + 1 || b.l < S.left - 1)
      out.push(`chữ tràn ra ngoài slide: "${txt(el)}"`);
  });
  // chữ chồng chữ
  const hit = (a, c, pad) => a.l < c.r - pad && a.r > c.l + pad && a.t < c.b - pad && a.b > c.t + pad;
  for (let a = 0; a < blocks.length; a++) for (let c = a + 1; c < blocks.length; c++) {
    const A = blocks[a], C = blocks[c];
    if (A.el.contains(C.el) || C.el.contains(A.el)) continue;
    if (hit(A.b, C.b, 2)) out.push(`chữ chồng nhau: "${txt(A.el)}" và "${txt(C.el)}"`);
  }
  // chữ đè lên khung khác (card, hộp màu, chân trang)
  const BOX = '.bottomline,.root,.footer,.chartcard,.guncard,.reading,.card,.glass,.kpi,.defs,.pill,.fx-tag,.meta,.hr';
  sl.querySelectorAll(BOX).forEach(box => {
    const R = box.getBoundingClientRect();
    if (R.width < 2 || R.height < 1) return;
    const B = {l: R.left, t: R.top, r: R.right, b: R.bottom};
    blocks.forEach(x => {
      if (box.contains(x.el) || x.el.contains(box)) return;
      if (box.closest('.cover') && box.classList.contains('glass') && x.el.closest('.glass')) return;
      if (hit(x.b, B, 2)) out.push(`chữ "${txt(x.el)}" đè lên khung .${box.className.split(' ')[0]}`);
    });
  });
  // khung bị cắt chữ (overflow ẩn)
  sl.querySelectorAll('*').forEach(el => {
    if (inSvg(el) || el === sl) return;
    const cs = getComputedStyle(el);
    if (cs.overflow === 'visible' && cs.overflowY === 'visible') return;
    if (el.scrollHeight > el.clientHeight + 2 && el.clientHeight > 0 && txt(el))
      out.push(`chữ bị cắt trong khung: "${txt(el)}"`);
  });
  return Array.from(new Set(out));
}
"""


def layout_check(path):
    """Trả về (danh sách lỗi bố cục theo slide, None) hoặc ([], lý do bỏ qua) khi máy chưa có Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [], "chưa có Playwright (pip install playwright, playwright install chromium)"
    errs = []
    try:
        with sync_playwright() as p:
            exe = Path("/opt/pw-browsers/chromium")
            br = p.chromium.launch(executable_path=str(exe)) if exe.is_file() else p.chromium.launch()
            pg = br.new_page(viewport={"width": 1280, "height": 720})
            pg.goto(Path(path).resolve().as_uri())
            pg.add_style_tag(content="*{animation:none!important;transition:none!important}"
                                     "#stage{transform:none!important;left:0!important;top:0!important}")
            pg.wait_for_timeout(300)
            n = pg.evaluate("document.querySelectorAll('section.slide').length")
            for i in range(n):
                pg.evaluate("(i)=>document.querySelectorAll('section.slide').forEach((s,k)=>s.classList.toggle('active',k===i))", i)
                for msg in pg.evaluate(LAYOUT_JS, i):
                    errs.append(f"slide {i + 1:02d}: {msg}")
            br.close()
    except Exception as ex:  # trình duyệt không chạy được: không chặn build
        return [], f"không chạy được Chromium ({type(ex).__name__}: {ex})"
    return errs, None
