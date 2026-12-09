# -*- coding: utf-8 -*-
"""deck_ml.py — phần dùng chung của deck ước tính (deck_estimation.py, value-estimation, Buổi 8) và deck chấm điểm
(deck_scoring.py, risk-scoring, Buổi 9): đọc file kết quả, định dạng số kiểu Việt, kho số cho luật "số nào cũng phải có
trong file kết quả", payload của các chart dùng lại (line, bars, gun), kiểm chung.

Mọi con số do skill model tính. File này chỉ định dạng và đặt lên slide, không tính lại.
Bản gốc nằm ở skill executive-deck-html. Skill executive-deck-pptx giữ một bản chép, đừng sửa bản chép.
Chỉ dùng thư viện chuẩn.
"""
import json
import re

import deck_core as dc

TODO = dc.TODO
TEXT_FIELDS = {
    "cover": ("brand", "tag", "report_name", "sub", "panel", "stats", "meta"),
    "exec_summary": ("title", "governing", "pillars"),
    "framework": ("columns", "definitions"),
    "insight": ("kicker", "title", "exhibit", "read", "kpis"),
    "recs": ("rows", "bottomline"),
    "appendix": ("notes",),
}
LIMITS = [("pillars[].label", 18), ("pillars[].value_label", 20), ("panel.cta", 18), ("exhibit", 80)]   # chặt hơn deck phân tích: 4 cột, chữ hoa giãn


def load(paths, key, fname, skill, blocks):
    f = paths[key] / fname
    try:
        R = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as ex:
        raise dc.DeckError(f"{f} không phải JSON hợp lệ: dòng {ex.lineno}: {ex.msg}")
    miss = [k for k in blocks if k not in R]
    if R.get("skill") != skill or miss:
        raise dc.DeckError(f"{f} không phải file kết quả của {skill} (thiếu {', '.join(miss) or 'skill'}). "
                           f"Chạy {skill} đến hết bước finalize.")
    return {key: R}


# ── định dạng ────────────────────────────────────────────────────────────────
def num(v, d=None):
    """Số thô → kiểu Việt: ≥ 100 không lẻ, dưới 100 hai số lẻ (hoặc d)."""
    if d is not None:
        return dc.vn(v, d)
    return dc.vn(v, 0) if abs(v) >= 100 else dc.vn(v, 2)


def num1(v):
    return dc.vn(v, 0) if abs(v) >= 1000 else dc.vn(v, 1)


def rate(v, d=0):
    """Tỷ lệ 0–1 → '83%'."""
    return dc.vn(v * 100, d) + "%"


def ppct(v, d=2):
    """Số đã là % (12,55) → '12,55%'."""
    return dc.vn(v, d) + "%"


def money(v, d=1):
    """Đồng → '110,9 triệu' · '1,2 tỷ' · '8.886 đồng'."""
    a = abs(v)
    if a >= 1e9:
        return dc.vn(v / 1e9, d) + " tỷ"
    if a >= 1e6:
        return dc.vn(v / 1e6, d) + " triệu"
    return dc.vn(v, 0) + " đồng"


def money_short(v, d=1):
    """Cho ô 9 ký tự: '23,0 tr' · '1,2 tỷ' · '8.886 đ'."""
    a = abs(v)
    if a >= 1e9:
        return dc.vn(v / 1e9, d) + " tỷ"
    if a >= 1e6:
        return dc.vn(v / 1e6, d) + " tr"
    return dc.vn(v, 0) + " đ"


def dmy(iso):
    s = str(iso)[:10]
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return dc._dmy(s)
    m = re.fullmatch(r"(\d{4})-(\d{2})", str(iso)[:7])
    return f"{m.group(2)}/{m.group(1)}" if m else str(iso)


def per_label(p):
    """'2026-01' → 'T1/26'."""
    m = re.fullmatch(r"(\d{4})-(\d{2})", str(p))
    return f"T{int(m.group(2))}/{m.group(1)[2:]}" if m else str(p)


def cap(s):
    s = str(s).strip()
    return s[:1].upper() + s[1:]


def clip(s, n):
    s = str(s)
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def span(seg):
    """{'start','end'} → '01/06/2026–30/06/2026' hoặc '01/2026–06/2026'."""
    a, b = seg.get("start"), seg.get("end")
    if not a:
        return ""
    return f"{dmy(a)}–{dmy(b)}" if b and b != a else dmy(a)


# ── kho số cho luật "số nào cũng phải có trong file kết quả" ────────────────
def extra_numbers(R):
    """Số mà chữ được phép viết dù không đứng nguyên trong JSON: tỷ lệ 0–1 viết thành %, tiền viết theo triệu / tỷ /
    nghìn, ngày tháng năm trong mọi chuỗi ngày, mã lần chạy, tên phân vị P10 · P50 · P90, và 100."""
    out = {100.0, 10.0, 50.0, 90.0}

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, bool):
            return
        elif isinstance(o, (int, float)):
            v = float(o)
            if 0 < abs(v) <= 1:
                out.add(v * 100)
                out.add((1 - abs(v)) * 100)
            if abs(v) >= 1e3:
                out.update((v / 1e3, v / 1e6, v / 1e9))
        elif isinstance(o, str):
            for y, m, d in re.findall(r"(\d{4})-(\d{2})-(\d{2})", o):
                out.update((float(y), float(m), float(d)))
            for y, m in re.findall(r"\b(\d{4})-(\d{2})\b", o):
                out.update((float(y), float(m)))
            for m, y in re.findall(r"\b(\d{1,2})/(\d{4})\b", o):
                out.update((float(m), float(y)))
            for x in re.findall(r"(?<![\w.,])\d+(?:[.,]\d+)?", o):   # số viết sẵn trong chữ của skill (config, lời thường)
                try:
                    out.add(float(x.replace(",", ".")))
                except ValueError:
                    pass
    walk(R)
    out.update(float(x) for x in re.findall(r"\d+", str(R.get("run_id", ""))))
    return sorted(out)


# ── payload chart dùng lại của deck phân tích / dự báo ───────────────────────
def line_payload(labels, vals, labs, hi, name="", zero=False, zero_label="0"):
    return {"labels": labels, "main": vals, "ref": None, "hi": hi, "main_labels": labs, "ref_labels": None,
            "main_name": name, "ref_name": "", "zero_label": zero_label, "zero": zero, "sparse": len(vals) > 8}


def bars_payload(items, hi):
    """items: [{name, v, lab, subs}]."""
    return {"items": items, "hi": hi}


def gun_payload(cols):
    """cols: [{key, name, v, lab, sub, hot}]."""
    return {"cols": cols}


def rename(spec, name):
    return (spec.get("rename") or {}).get(name, name)


def need(spec, docs, root):
    ref = spec.get("ref")
    data = dc.resolve(ref, docs) if ref else None
    if data is None:
        raise dc.DeckError(f"chart {spec.get('kind')}: ref '{ref}' không có trong {root}")
    return ref, data


# ── dựng khung: mảnh chung ───────────────────────────────────────────────────
def insight(kicker, title, exhibit, chart, eyebrow, stat, kpis, head=TODO, body=TODO):
    return {"layout": "insight", "kicker": kicker, "title": title, "exhibit": exhibit, "chart": chart,
            "read": {"eyebrow": eyebrow, "head": head, "stat": stat, "body": body}, "kpis": kpis}


def go_links(slides, idx):
    """Cột phương pháp → slide tương ứng (idx: desc, diag0, pred, pres0, recs)."""
    fw = slides[2]

    def rng(a, b):
        return f"→ Slide {a:02d}" + (f"–{b:02d}" if b > a else "")
    nxt = {"desc": idx.get("diag0") or idx["pred"], "diag0": idx["pred"], "pred": idx.get("pres0") or idx["recs"],
           "pres0": idx["recs"]}
    for col, key in zip(fw["columns"], ("desc", "diag0", "pred", "pres0")):
        if idx.get(key):
            end = nxt[key] - 1 if key != "pres0" else idx["recs"]
            col["go"] = rng(idx[key], max(idx[key], end))


def skip_notes(X, name_key="name"):
    sk = [(s.get(name_key) or s.get("part") or s.get("id"), ", ".join((s.get("missing") or []) + (s.get("problems") or [])))
          for s in X.get("skipped") or []]
    if len(sk) > 2:
        return ["Bỏ " + str(len(sk)) + " phần vì thiếu ô trong Planning inputs: " + ", ".join(f"{n} (thiếu {m})" for n, m in sk)
                + ". Số liệu: **không lệch**."]
    return [f"Bỏ phần {n}: thiếu {m} trong Planning inputs. Số liệu: **không lệch**." for n, m in sk]


def finish_notes(out, skip):
    out = out[:7 - len(skip)] + skip
    return [re.sub(r";", ",", t) for t in out]


def lint_common(story, docs, R, source, need_map, part_names, required, name_key="name"):
    """Kiểm riêng của deck ước tính / chấm điểm: đúng input, có chart bắt buộc, phần có số thì có slide, phụ lục ghi phần
    bị bỏ."""
    errors, warnings = [], []
    if story.get("input") != source:
        errors.append(f"story_arc_{source}.json thiếu \"input\": \"{source}\" (dựng lại bằng deck.py scaffold --source {source})")
    slides = story.get("slides") or []
    refs = [(s.get("chart") or {}) for s in slides]
    kinds = {c.get("kind") for c in refs}
    for kind, ref_prefix, what in required:
        if not any(c.get("kind") == kind and str(c.get("ref", "")).startswith(ref_prefix) for c in refs):
            errors.append(f"thiếu slide {what} (chart '{kind}' ← {ref_prefix})")
    parts = R.get("prescriptive", {}).get("parts") or {}
    have = parts if isinstance(parts, dict) else {p: True for p in parts}
    for part, kind in need_map.items():
        if part in have and kind not in kinds:
            errors.append(f"phần '{part_names.get(part, part)}' có số trong file kết quả nhưng chưa có slide (chart '{kind}')")
    for i, s in enumerate(slides, 1):
        for key, lim in LIMITS:
            for v in dc._get(s, key):
                if len(dc.plain(v)) > lim:
                    errors.append(f"slide {i:02d}: {key} {len(dc.plain(v))} ký tự, tối đa {lim}, sẽ tràn khung: {dc.plain(v)[:50]}")
    appx = " ".join(dc.plain(n) for s in slides if s.get("layout") == "appendix" for n in s.get("notes") or [])
    for sk in R.get("prescriptive", {}).get("skipped") or []:
        nm = str(sk.get(name_key) or sk.get("part") or sk.get("id") or "")
        if nm.split(" (")[0].split(":")[0].lower() not in appx.lower():
            warnings.append(f"phụ lục chưa ghi phần bị bỏ '{nm}' và ô còn thiếu")
    return errors, warnings
