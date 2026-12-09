# -*- coding: utf-8 -*-
"""deck_core.py — phần dùng chung của hai skill executive-deck-html và executive-deck-pptx.

Đọc analysis/*.json của kpi-driver-analysis, gắn chart vào đúng khóa JSON, định dạng số kiểu Việt,
dựng khung story_arc.json, kiểm chữ và số, in storyline để duyệt.
Chế độ forecast (bản 3.0): đọc forecast/forecast_results.json của kpi-forecast, phần riêng nằm ở deck_forecast.py,
storyline ghi ra reports/story_arc_forecast.json. Chế độ phân tích (B3) giữ nguyên như bản 2.0.
Chế độ estimation và scoring (bản 3.1): đọc estimation/estimation_results.json của value-estimation (B8) và
scoring/scoring_results.json của risk-scoring (B9), phần riêng nằm ở deck_estimation.py, deck_scoring.py, deck_ml.py;
storyline ghi ra reports/story_arc_estimation.json, story_arc_scoring.json. Deck phân tích và deck dự báo không đổi.

Bản gốc nằm ở skill executive-deck-html. Skill executive-deck-pptx giữ một bản chép, đừng sửa bản chép.
Chỉ dùng thư viện chuẩn.
"""
import json
import re
from pathlib import Path

import chart_svg

MINUS = "−"
SCHEMA = "deck-2"
MAX_SLIDES = 18          # cover, exec, framework, context, tối đa 10 finding, diagnosis, matrix, recs, appendix
MAX_FINDINGS = 10
CORE_DOCS = ("framing", "context", "descriptive", "diagnostic", "findings")
SCAFFOLD_NOTES = []
VERDICTS = ("main", "part", "offset", "watch", "check", "out")
FIXED_TITLES = {"framework": "Phương pháp", "takeaways": "Kết luận", "matrix": "Ưu tiên hành động",
                "recs": "Khuyến nghị"}
LAYOUTS = ("cover", "exec_summary", "framework", "insight", "diagnosis", "takeaways", "matrix", "recs", "appendix",
           "zones", "plan")
KINDS = ("line", "bridge", "dumbbell", "bars", "gun", "matrix")
ROLES = ("bad", "good", "act")
SMALL_N = 30


class DeckError(Exception):
    pass


# ── đọc project ──────────────────────────────────────────────────────────────
# deck từ kết quả skill model (bản 3.1): nguồn → (thư mục, file kết quả, skill, module, tên deck)
ML_SOURCES = {"estimation": ("estimation", "estimation_results.json", "value-estimation", "deck_estimation", "deck ước tính"),
              "scoring": ("scoring", "scoring_results.json", "risk-scoring", "deck_scoring", "deck chấm điểm")}


def _ml_module(name):
    import importlib
    return importlib.import_module(ML_SOURCES[name][3])


def project_paths(project, source=None):
    """source: 'analysis' (kpi-driver-analysis, B3) · 'forecast' (kpi-forecast, B7) · 'estimation' (value-estimation, B8) ·
    'scoring' (risk-scoring, B9) · None = tự nhận khi project chỉ có một."""
    p = Path(project).resolve()
    fc = p / "forecast" / "forecast_results.json"
    if source is None:
        ml_have = [s for s, (d, f, *_rest) in ML_SOURCES.items() if (p / d / f).exists()]
        if ml_have:
            have = (["analysis"] if (p / "analysis").is_dir() else []) + (["forecast"] if fc.exists() else []) + ml_have
            if len(have) > 1:
                raise DeckError(f"{p} có kết quả của nhiều skill ({', '.join(have)}). Hỏi người dùng muốn deck nào, rồi thêm "
                                + " hoặc ".join(f"--source {s}" for s in have) + ".")
            source = ml_have[0]
        elif (p / "analysis").is_dir() and fc.exists():
            raise DeckError(f"{p} có cả analysis/ (kpi-driver-analysis) và forecast/forecast_results.json (kpi-forecast). "
                            "Thêm --source analysis (deck phân tích) hoặc --source forecast (deck dự báo).")
        else:
            source = "forecast" if fc.exists() and not (p / "analysis").is_dir() else "analysis"
    if source in ML_SOURCES:
        d, f, skill = ML_SOURCES[source][:3]
        if not (p / d / f).exists():
            raise DeckError(f"Không thấy {p / d / f}. Chạy {skill} đến hết bước finalize trước.")
        return {"root": p, d: p / d, "reports": p / "reports", "story": p / "reports" / f"story_arc_{source}.json",
                "text": p / "reports" / f"story_text_{source}.json", "source": source}
    if source == "forecast":
        if not fc.exists():
            raise DeckError(f"Không thấy {fc}. Chạy kpi-forecast đến hết bước finalize trước.")
        return {"root": p, "forecast": fc.parent, "reports": p / "reports", "story": p / "reports" / "story_arc_forecast.json",
                "text": p / "reports" / "story_text_forecast.json", "source": "forecast"}
    if not (p / "analysis").is_dir():
        raise DeckError(f"Không thấy {p / 'analysis'}. --project phải là thư mục chứa analysis/ của kpi-driver-analysis.")
    return {"root": p, "analysis": p / "analysis", "reports": p / "reports", "story": p / "reports" / "story_arc.json",
            "text": p / "reports" / "story_text.json", "source": "analysis"}


def is_fc(docs):
    import deck_forecast as dfc
    return dfc.is_fc(docs)


def ml_mod(docs):
    """Module của deck ước tính / chấm điểm khi docs là file kết quả của value-estimation / risk-scoring, không thì None."""
    for name in ML_SOURCES:
        if name in docs:
            m = _ml_module(name)
            if m.is_mine(docs):
                return m
    return None


def load_docs(project, source=None):
    paths = project_paths(project, source)
    if paths["source"] in ML_SOURCES:
        return _ml_module(paths["source"]).load_docs(paths), paths
    if paths["source"] == "forecast":
        import deck_forecast as dfc
        return dfc.load_docs(paths), paths
    docs = {}
    for f in sorted(paths["analysis"].glob("*.json")):
        try:
            docs[f.stem] = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as ex:
            raise DeckError(f"{f} không phải JSON hợp lệ: dòng {ex.lineno}: {ex.msg}")
    missing = [n for n in ("descriptive", "diagnostic", "findings") if n not in docs]
    if missing:
        raise DeckError("Thiếu analysis/" + ", ".join(f"{m}.json" for m in missing)
                        + ". Chạy kpi-driver-analysis đến hết bước 5 (findings.json qua check) trước.")
    return docs, paths


def load_story(paths):
    f = paths["story"]
    if not f.exists():
        extra = f" --source {paths['source']}" if paths.get("source") not in (None, "analysis") else ""
        raise DeckError(f"Chưa có {f}. Chạy: deck.py scaffold --project <project>{extra}")
    sync_text(paths)
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as ex:
        raise DeckError(f"{f} không phải JSON hợp lệ: dòng {ex.lineno}, cột {ex.colno}: {ex.msg}")


def resolve(ref, docs):
    parts = str(ref).split(".")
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


def meta(docs):
    return docs["descriptive"].get("meta", {})


def unit_of(metric, docs):
    if metric.endswith("_abs"):
        return meta(docs).get("units", {}).get(metric[:-4], "number")
    return meta(docs).get("units", {}).get(metric, "number")


def label_of(metric, docs):
    return meta(docs).get("labels", {}).get(metric, metric)


def col_label(col, docs):
    return meta(docs).get("column_labels", {}).get(col, col)


def good_up(metric, docs):
    if metric.endswith("_abs"):
        return False
    return meta(docs).get("good", {}).get(metric, "up") != "down"


# ── định dạng số kiểu Việt ───────────────────────────────────────────────────
def vn(x, d=2):
    s = f"{abs(x):,.{d}f}".replace(",", "§").replace(".", ",").replace("§", ".")
    return (MINUS if x < 0 and float(f"{abs(x):.{d}f}") != 0 else "") + s


def sg(x, d=2):
    return ("+" if x > 0 and float(f"{x:.{d}f}") != 0 else "") + vn(x, d)


def dec_for(v, unit):
    if unit == "pct":
        return 2
    if unit in ("currency", "count") and (abs(v) >= 1000 or abs(v - round(v)) < 1e-9):
        return 0
    return 2


def fmt_val(v, unit):
    return vn(v, 2) + "%" if unit == "pct" else vn(v, dec_for(v, unit))


def fmt_chg(v, unit):
    return sg(v, 2) + " pp" if unit == "pct" else sg(v, dec_for(v, unit))


def spct(v):
    return sg(v, 2) + "%"


def nice_label(s):
    s = str(s)
    m = re.fullmatch(r"Q([1-4])-(\d{4})", s) or re.fullmatch(r"(\d{4})Q([1-4])", s)
    if m:
        q, y = (m.group(1), m.group(2)) if s.startswith("Q") else (m.group(2), m.group(1))
        return f"Q{q}/{y}"
    m = re.fullmatch(r"(\d{4})-(\d{2})", s)
    if m:
        return f"T{int(m.group(2))}/{m.group(1)[2:]}"
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m.group(3)}/{m.group(2)}"
    m = re.fullmatch(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", s)
    if m:
        return f"{m.group(1)}–{m.group(2)}".replace(".", ",")
    return s


def nice_ceil(v):
    if v <= 0:
        return 1
    import math
    e = 10 ** math.floor(math.log10(v))
    for k in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if k * e >= v * 1.04:
            return k * e
    return 10 * e


def nice_ticks(vmax, n=4):
    import math
    raw = vmax / n
    e = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    step = next(k * e for k in (1, 2, 2.5, 5, 10) if k * e >= raw)
    top = step * math.ceil(vmax / step - 1e-9)
    return top, [round(i * step, 6) for i in range(int(round(top / step)) + 1)]


def nice_floor(v, hi):
    import math
    step = 10 ** max(0, math.floor(math.log10(abs(hi))) - 1) if hi else 1
    return math.floor(v / step) * step


# ── markup chữ ───────────────────────────────────────────────────────────────
def plain(s):
    return re.sub(r"\*\*|==", "", str(s))


def marks(s):
    return re.findall(r"==(.+?)==", str(s))


# ── chart: khóa JSON → payload cho chart_svg ────────────────────────────────
def _rename(spec, name):
    return (spec.get("rename") or {}).get(name, name)


def _hot(spec, *names):
    hl = spec.get("highlight") or []
    if isinstance(hl, str):
        hl = [hl]
    return any(n in hl for n in names)


def _kind_of_ref(ref):
    p = str(ref).split(".")
    if p[0] != "diagnostic" and p[1:2] == ["segments"] and len(p) == 4:
        return "segments"
    if p[:3] == ["diagnostic", "isolate", "trees"]:
        return "tree"
    if p[:3] == ["diagnostic", "explain", "segment_pairs"]:
        return "pairs"
    if p[:3] == ["diagnostic", "explain", "row_pairs"]:
        return "bins"
    if p[:2] == ["descriptive", "trend"]:
        return "trend"
    if p[:2] == ["diagnostic", "confirm"]:
        return "trend"
    return "other"


def _need(spec, docs, key="ref"):
    ref = spec.get(key)
    if not ref:
        raise DeckError(f"chart {spec.get('kind')}: thiếu '{key}'")
    data = resolve(ref, docs)
    if data is None:
        raise DeckError(f"chart {spec.get('kind')}: ref '{ref}' không có trong analysis/*.json")
    return ref, data


def _series(ref, data, spec, docs):
    """Chuỗi theo thời gian: [(nhãn gốc, giá trị)] + đơn vị hiển thị."""
    if isinstance(data, dict) and isinstance(data.get("points"), list):
        data = data["points"]
    if not isinstance(data, list):
        raise DeckError(f"chart line: ref '{ref}' không phải chuỗi theo thời gian")
    field = spec.get("field")
    if not field:
        field = "growth" if any(isinstance(r, dict) and r.get("growth") is not None for r in data) else "value"
    metric = ref.split(".")[3] if ref.startswith("descriptive.trend") else ref.split(".")[2]
    out = []
    for r in data:
        if r.get("partial") or r.get(field) is None:
            continue
        lab = r.get("label") or r.get("month") or r.get("week") or r.get("quarter")
        out.append((str(lab), float(r[field])))
    unit = "growth" if field == "growth" else ("pct" if unit_of(metric, docs) == "pct" else unit_of(metric, docs))
    return out, unit


def chart_line(spec, docs):
    ref, data = _need(spec, docs)
    pts, unit = _series(ref, data, spec, docs)
    last = int(spec.get("last", 6))
    pts = pts[-last:]
    ref_pts = None
    if spec.get("ref2"):
        ref2, data2 = _need(spec, docs, "ref2")
        p2, unit2 = _series(ref2, data2, {**spec, "field": spec.get("field2", spec.get("field"))}, docs)
        d2 = dict(p2)
        ref_pts = [d2.get(lab) for lab, _ in pts]
        if any(v is None for v in ref_pts):
            raise DeckError(f"chart line: ref2 '{ref2}' thiếu kỳ khớp với ref")
    labels = [nice_label(l) for l, _ in pts]
    hl = spec.get("highlight")
    cur = (meta(docs).get("periods", {}).get("current", {}) or {}).get("label")
    raw = [l for l, _ in pts]
    hi = raw.index(hl) if hl in raw else (labels.index(hl) if hl in labels else (raw.index(cur) if cur in raw else len(raw) - 1))
    f = spct if unit == "growth" else (lambda v: fmt_val(v, unit))
    main = [v for _, v in pts]
    payload = {"labels": labels, "main": main, "ref": ref_pts, "hi": hi,
               "main_labels": [f(v) for v in main], "ref_labels": [f(v) for v in ref_pts] if ref_pts else None,
               "main_name": spec.get("name", ""), "ref_name": spec.get("name2", ""),
               "zero_label": "0%" if unit in ("growth", "pct") else "0"}
    return payload, main + (ref_pts or [])


def _order(items, spec, total):
    order = spec.get("order")
    if isinstance(order, list):
        pos = {n: i for i, n in enumerate(order)}
        return sorted(items, key=lambda it: pos.get(it[0], len(pos)))
    if order == "data":
        return items
    return sorted(items, key=lambda it: it[1], reverse=total > 0)


def chart_bridge(spec, docs):
    ref, data = _need(spec, docs)
    kind = _kind_of_ref(ref)
    if kind == "segments":
        kpi = ref.split(".")[3]
        unit = unit_of(kpi, docs)
        ov = docs["descriptive"].get("overview", {}).get(kpi) or {}
        if unit == "pct":
            val = lambda r: (r.get("rate_effect") or 0) + (r.get("mix_effect") or 0)
        else:
            val = lambda r: r["delta"]
        start = ov.get("baseline", sum(r["baseline"] for r in data if unit != "pct"))
        end = ov.get("current", sum(r["current"] for r in data if unit != "pct"))
        items = [(r["segment"], float(val(r))) for r in data]
    elif kind == "tree":
        unit = data.get("unit", "number")
        start, end = data["baseline"], data["current"]
        if data.get("op") == "product":
            items = [(c["label"], data["delta"] * c["contribution_share"] / 100) for c in data["children"]]
        else:
            items = [(c["label"], c["delta"]) for c in data["children"]]
    else:
        raise DeckError(f"chart bridge: ref '{ref}' phải là descriptive.segments.<chiều>.<kpi> hoặc diagnostic.isolate.trees.<i>")
    total = end - start
    top = int(spec.get("top", 7))
    if len(items) > top + 1:
        keep = sorted(items, key=lambda it: -abs(it[1]))[:top]
        rest = [it for it in items if it not in keep]
        items = keep + [(spec.get("other_label", "Khác"), sum(v for _, v in rest))]
    items = _order(items, spec, total)
    levels, lv = [start], start
    for _, v in items:
        lv += v
        levels.append(lv)
    lo, hi = min(levels + [end]), max(levels + [end])
    axis_min = spec.get("axis_min")
    if axis_min is None:
        if lo > 0 and (hi - lo) / hi < 0.35 and not (unit == "pct" and hi < 30):
            axis_min = nice_floor(lo - (hi - lo) * 0.4, hi)
        else:
            axis_min = 0
    per = meta(docs).get("periods", {})
    b_lab = nice_label(per.get("baseline", {}).get("label", "Kỳ gốc"))
    c_lab = nice_label(per.get("current", {}).get("label", "Kỳ này"))
    steps = [{"kind": "start", "name": spec.get("start_label", b_lab), "value": start, "label": fmt_val(start, unit)}]
    for name, v in items:
        steps.append({"kind": "delta", "name": _rename(spec, name), "value": v, "label": fmt_chg(v, unit),
                      "hot": _hot(spec, name, _rename(spec, name))})
    steps.append({"kind": "end", "name": spec.get("end_label", c_lab), "value": end, "label": fmt_val(end, unit)})
    note = spec.get("note")
    if note is None and axis_min:
        am = vn(axis_min, 0) if float(axis_min).is_integer() else vn(axis_min)
        note = "Trục dọc bắt đầu từ " + am + ("%" if unit == "pct" else "")
    hot_sum = sum(s["value"] for s in steps if s.get("hot"))
    nums = [start, end, hot_sum] + [v for _, v in items]
    if hot_sum and total:
        nums += [hot_sum / total, hot_sum / total * 100, total - hot_sum]   # "gấp 3,35 lần", "chiếm 85,79%", phần còn lại
    return {"steps": steps, "axis_min": axis_min, "note": note or "", "good_up": spec.get("good_up", True)}, nums


def chart_dumbbell(spec, docs):
    ref, data = _need(spec, docs)
    kind = _kind_of_ref(ref)
    per = meta(docs).get("periods", {})
    legend = (nice_label(per.get("baseline", {}).get("label", "Kỳ gốc")), nice_label(per.get("current", {}).get("label", "Kỳ này")))
    rows, nums = {}, []
    if kind == "pairs":
        y_unit = unit_of(data["y"], docs)
        x_unit = unit_of(data["x"], docs)
        up = good_up(data["y"], docs)
        x_name = spec.get("x_name", data.get("x_label", "x").lower())
        per_label = spec.get("per_label")
        for r in data["rows"]:
            a, b = r["y_baseline"], r["y_current"]
            if r.get("x_delta_pct") is not None:
                sub = f"{x_name} {fmt_val(r['x_baseline'], x_unit)} → {fmt_val(r['x_current'], x_unit)} · {spct(r['x_delta_pct'])}"
            else:
                sub = spec.get("x_none", f"không có {x_name}")
            right = ""
            if per_label:
                right = (f"{per_label} {vn(r['x_per_y_baseline'])} → {vn(r['x_per_y_current'])}"
                         if r.get("x_per_y_baseline") else f"{per_label} 0")
            dl = fmt_chg(b - a, "pct") if y_unit == "pct" else (spct(r["y_delta_pct"]) if r.get("y_delta_pct") is not None else fmt_chg(b - a, y_unit))
            rows[r["segment"]] = {"a": a, "b": b, "a_lab": fmt_val(a, y_unit), "b_lab": fmt_val(b, y_unit), "delta": dl,
                                  "sub": sub, "right_sub": right, "bad": (b < a) == up}
            nums += [a, b, r.get("y_delta_pct") or 0, r.get("x_baseline") or 0, r.get("x_current") or 0,
                     r.get("x_delta_pct") or 0, r.get("x_per_y_baseline") or 0, r.get("x_per_y_current") or 0]
    elif kind == "segments":
        kpi = ref.split(".")[3]
        unit = unit_of(kpi, docs)
        up = good_up(kpi, docs)
        for r in data:
            a, b = r["baseline"], r["current"]
            n = r.get("rows_current")
            sub = (f"{n} dòng" + (" · mẫu nhỏ" if n < SMALL_N else "")) if n is not None else ""
            dl = fmt_chg(b - a, "pct") if unit == "pct" else (spct(r["delta_pct"]) if r.get("delta_pct") is not None else fmt_chg(b - a, unit))
            rows[r["segment"]] = {"a": a, "b": b, "a_lab": fmt_val(a, unit), "b_lab": fmt_val(b, unit), "delta": dl,
                                  "sub": sub, "right_sub": "", "bad": (b < a) == up}
            nums += [a, b, r.get("delta_pct") or 0, b - a]
    else:
        raise DeckError(f"chart dumbbell: ref '{ref}' phải là diagnostic.explain.segment_pairs.<i> hoặc descriptive.segments.<chiều>.<kpi>")
    groups = spec.get("groups") or [{"title": spec.get("group_title", ""), "items": list(rows)}]
    out = []
    for g in groups:
        rr = []
        for name in g["items"]:
            if name not in rows:
                raise DeckError(f"chart dumbbell: nhóm '{name}' không có trong {ref}")
            rr.append({**rows[name], "name": _rename(spec, name), "hot": _hot(spec, name, _rename(spec, name))})
        out.append({"title": g.get("title", "").upper(), "rows": rr})
    vmax_data = max(max(r["a"], r["b"]) for g in out for r in g["rows"])
    top, ticks = nice_ticks(spec.get("max") or vmax_data)
    tick_unit = "pct" if (kind == "segments" and unit_of(ref.split(".")[3], docs) == "pct") else "count"
    return {"groups": out, "legend": legend, "vmax": top, "ticks": ticks,
            "tick_labels": [vn(t, 0) + ("%" if tick_unit == "pct" else "") for t in ticks],
            "right_head": spec.get("right_head", "Chênh lệch").upper()}, nums


def chart_bars(spec, docs):
    ref, data = _need(spec, docs)
    kind = _kind_of_ref(ref)
    items, nums = [], []
    suffix = spec.get("suffix", "")
    if kind == "bins":
        ypct = data.get("y_binary_as_pct")
        b2 = {}
        if spec.get("ref2"):
            ref2, d2 = _need(spec, docs, "ref2")
            b2 = {b["bin"]: (b["y_mean"], d2.get("y_binary_as_pct")) for b in d2.get("bins", [])}
        for b in data["bins"]:
            n = b["n"]
            subs = [f"{n} dòng" + (" · mẫu nhỏ" if n < SMALL_N else "")]
            if b["bin"] in b2:
                v2, p2 = b2[b["bin"]]
                subs.append(f"{spec.get('name2', '')} {vn(v2)}{'%' if p2 else ''}".strip())
                nums.append(v2)
            items.append({"key": b["bin"], "name": nice_label(b["bin"]) + suffix, "v": b["y_mean"],
                          "lab": vn(b["y_mean"]) + ("%" if ypct else ""), "subs": subs})
            nums += [b["y_mean"], n]
    elif kind == "segments":
        kpi = ref.split(".")[3]
        unit = unit_of(kpi, docs)
        field = spec.get("field", "current")
        for r in data:
            v = r[field]
            n = r.get("rows_current")
            subs = [f"{n} dòng" + (" · mẫu nhỏ" if n < SMALL_N else "")] if n is not None else []
            lab = spct(v) if field == "delta_pct" else (fmt_chg(v, unit) if field == "delta" else fmt_val(v, unit))
            items.append({"key": r["segment"], "name": _rename(spec, r["segment"]) + suffix, "v": v, "lab": lab, "subs": subs})
            nums.append(v)
    elif isinstance(data, list) and data and isinstance(data[0], dict) and ("label" in data[0] or "segment" in data[0]):
        field = spec.get("field", "value")
        metric = ref.split(".")[-1]
        unit = unit_of(metric, docs)
        for r in data:
            key = r.get("label") or r.get("segment")
            v = r[field]
            items.append({"key": key, "name": nice_label(key) + suffix, "v": v, "lab": fmt_val(v, unit), "subs": []})
            nums.append(v)
    else:
        raise DeckError(f"chart bars: ref '{ref}' phải là row_pairs, segments hoặc danh sách có label")
    if spec.get("order") == "value":
        items.sort(key=lambda it: -it["v"])
    hl = spec.get("highlight")
    keys = [it["key"] for it in items]
    names = [it["name"] for it in items]
    hi = keys.index(hl) if hl in keys else (names.index(hl) if hl in names else len(items) - 1)
    neg = any(it["v"] < 0 for it in items)
    if neg:
        raise DeckError("chart bars: có giá trị âm. Dùng kind 'gun' cho số có dấu")
    vmax = spec.get("max") or nice_ceil(max(it["v"] for it in items))
    return {"items": items, "hi": hi, "vmax": vmax}, nums


def chart_gun(spec, docs):
    ref, data = _need(spec, docs)
    kind = _kind_of_ref(ref)
    vals, nums = {}, []
    if kind == "pairs":
        x_name = spec.get("x_name", data.get("x_label", "x").lower())
        y_unit = unit_of(data["y"], docs)
        for r in data["rows"]:
            sub = f"{x_name} {spct(r['x_delta_pct'])}" if r.get("x_delta_pct") is not None else spec.get("x_none", f"không có {x_name}")
            vals[r["segment"]] = (r["y_delta"], sub)
            nums += [r["y_delta"], r.get("x_delta_pct") or 0]
        unit = y_unit
    elif kind == "segments":
        kpi = ref.split(".")[3]
        unit = unit_of(kpi, docs)
        for r in data:
            v = (r.get("rate_effect") or 0) + (r.get("mix_effect") or 0) if unit == "pct" else r["delta"]
            sub = spct(r["delta_pct"]) if r.get("delta_pct") is not None and unit != "pct" else ""
            vals[r["segment"]] = (v, sub)
            nums += [v, r.get("delta_pct") or 0]
    else:
        raise DeckError(f"chart gun: ref '{ref}' phải là diagnostic.explain.segment_pairs.<i> hoặc descriptive.segments.<chiều>.<kpi>")
    cols = []
    comb = spec.get("combine")
    used = set()
    if comb:
        for n in comb["items"]:
            if n not in vals:
                raise DeckError(f"chart gun: '{n}' trong combine không có trong {ref}")
        v = sum(vals[n][0] for n in comb["items"])
        sub = " · ".join(f"{_rename(spec, n)} {fmt_chg(vals[n][0], unit)}" for n in comb["items"])
        cols.append({"name": comb["label"], "v": v, "sub": sub, "hot": True})
        used |= set(comb["items"])
        nums.append(v)
    rest = [(n, vals[n]) for n in vals if n not in used]
    order = spec.get("order")
    if isinstance(order, list):
        pos = {n: i for i, n in enumerate(order)}
        rest.sort(key=lambda it: pos.get(it[0], len(pos)))
    else:
        total = sum(v for v, _ in vals.values())
        rest.sort(key=lambda it: it[1][0], reverse=total > 0)
    for n, (v, sub) in rest:
        cols.append({"name": _rename(spec, n), "v": v, "sub": sub, "hot": (not comb) and _hot(spec, n, _rename(spec, n))})
    for c in cols:
        c["lab"] = fmt_chg(c["v"], unit)
    return {"cols": cols}, nums


def chart_matrix(spec, docs):
    items = spec.get("items") or []
    for it in items:
        for k in ("id", "name", "ease", "impact", "priority"):
            if it.get(k) in (None, ""):
                raise DeckError(f"chart matrix: mục {it.get('id', '?')} thiếu '{k}'")
    return {"items": items, "x_label": spec.get("x_label", "Mức độ dễ triển khai"),
            "y_label": spec.get("y_label", "Tác động")}, []


BUILDERS = {"line": chart_line, "bridge": chart_bridge, "dumbbell": chart_dumbbell, "bars": chart_bars,
            "gun": chart_gun, "matrix": chart_matrix}


def chart_payload(spec, docs, wide=False):
    kind = spec.get("kind")
    mod = ml_mod(docs)
    if mod is not None:
        payload, nums = mod.chart_payload(spec, docs)
        payload["wide"] = wide
        return payload, nums
    if str(spec.get("ref", "")).startswith("forecast.") or is_fc(docs):
        import deck_forecast as dfc
        payload, nums = dfc.chart_payload(spec, docs)
        payload["wide"] = wide
        return payload, nums
    if kind not in BUILDERS:
        raise DeckError(f"chart kind '{kind}' không hỗ trợ ({', '.join(KINDS)})")
    payload, nums = BUILDERS[kind](spec, docs)
    payload["wide"] = wide
    return payload, nums


# ── chuẩn bị deck: số trang, số exhibit, SVG ────────────────────────────────
def prepare(story, docs):
    """Trả về list slide đã gắn n, total, ex_no, svg (nếu có chart) và các số chart đã hiển thị."""
    slides = story.get("slides", [])
    total = len(slides)
    out, shown, ex = [], [], 0
    for i, s in enumerate(slides, 1):
        s = dict(s)
        s["n"], s["total"] = i, total
        if s.get("layout") in FIXED_TITLES and not s.get("title"):
            s["title"] = FIXED_TITLES[s["layout"]]
        if s.get("chart"):
            ex += 1
            s["ex_no"] = ex
            payload, nums = chart_payload(s["chart"], docs, wide=s.get("layout") == "diagnosis")
            payload["in_insight"] = s.get("layout") in ("insight", "matrix")
            s["payload"] = payload
            s["svg"] = chart_svg.render(s["chart"]["kind"], payload)
            shown += nums
        if s.get("layout") in ("zones", "plan"):
            import deck_forecast as dfc
            s["table"] = dfc.table(docs)
        out.append(s)
    return out, shown


# ── kiểm chữ và số ───────────────────────────────────────────────────────────
BANNED_CHARS = {"—": "gạch dài (—)", ";": "chấm phẩy (;)"}
BANNED_WORDS = [
    "tăng vọt", "lao dốc", "bùng nổ", "báo động", "nhảy vọt", "phi mã", "tụt dốc", "cú sốc", "quả bom", "thủ phạm",
    "tội đồ", "tử huyệt", "làn sóng", "đứt gãy", "rung chuyển", "toang", "thúc đẩy", "tối ưu hóa", "tối ưu hoá",
    "tận dụng", "giải pháp toàn diện", "tiến hành thực hiện", "chắc chắn là", "rõ ràng là", "cực kỳ", "cực kì",
]
VAGUE = ["đáng kể", "rất nhiều", "khá nhiều", "mạnh mẽ"]
CAUSAL = ["gây ra", "là nguyên nhân", "dẫn đến", "khiến cho"]
SKIP_KEYS = {"layout", "kind", "ref", "ref2", "role", "priority", "highlight", "order", "icon", "status",
             "schema", "file_name", "field", "field2", "ease", "impact", "left", "id", "axis_min", "max", "top", "last"}
NUM_RE = re.compile(r"(?<![\w.,])[-−+]?\d{1,3}(?:\.\d{3})+(?:,\d+)?|(?<![\w.,])[-−+]?\d+(?:,\d+)?")


def iter_text(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in SKIP_KEYS:
                continue
            yield from iter_text(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from iter_text(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o


def parse_vn_number(tok):
    t = tok.replace("−", "-").replace("+", "")
    if re.search(r"\.\d{3}", t):
        t = t.replace(".", "")
    t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def numeric_pool(*objs):
    pool = []

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            pool.append(float(o))
    for o in objs:
        walk(o)
    return pool


def number_known(v, pool):
    if abs(v) <= 12 and float(v).is_integer():
        return True
    if 1990 <= v <= 2100 and float(v).is_integer():
        return True
    av = abs(v)
    dec = 0 if float(av).is_integer() else len(repr(av).split(".")[1])
    for p in pool:
        cand = abs(p)
        if cand == 0:
            continue
        if abs(round(cand, dec) - av) <= 10 ** (-dec) * 0.51 + 1e-9:
            return True
        if av >= 1000 and abs(cand - av) / av < 0.005:
            return True
    return False


REQUIRED = {
    "cover": ("report_name", "sub", "meta"),
    "exec_summary": ("kicker", "title", "governing", "pillars"),
    "framework": ("kicker", "columns"),
    "insight": ("kicker", "title", "exhibit", "chart", "read"),
    "diagnosis": ("kicker", "title", "factors", "cause"),
    "takeaways": ("kicker", "cards"),
    "matrix": ("kicker", "exhibit", "chart", "read"),
    "recs": ("kicker", "rows", "bottomline"),
    "appendix": ("kicker", "title", "notes", "trace"),
    "zones": ("kicker", "title"),
    "plan": ("kicker", "title", "rows"),
}


LIMITS = [  # (đường dẫn, số ký tự tối đa) cho chữ nằm trong khung cố định hoặc không xuống dòng
    ("source", 110), ("exhibit", 90), ("read.stat", 54), ("kpis[].v", 9), ("kpis[].l", 28),
    ("panel.badge", 8), ("panel.badge_right", 9), ("panel.caption", 22), ("panel.rows[].label", 16),
    ("panel.rows[].value", 9), ("panel.cta", 22), ("stats[].label", 30), ("stats[].value", 9), ("stats[].note", 36),
    ("pillars[].value", 9), ("pillars[].value_label", 28), ("brand", 60), ("tag", 40), ("sub", 160),
    ("meta[].value", 46), ("chart.items[].name", 40), ("steps[].label", 30), ("columns[].go", 24),
    ("factors[].factor", 34), ("factors[].value", 14), ("factors[].text", 110), ("factors[].verdict_text", 18),
    ("rows[].owner", 28),
]


def _get(o, path):
    """'panel.rows[].label' → mọi giá trị khớp."""
    vals = [o]
    for part in path.split("."):
        many = part.endswith("[]")
        key = part[:-2] if many else part
        nxt = []
        for v in vals:
            if isinstance(v, dict) and key in v:
                x = v[key]
                if many and isinstance(x, list):
                    nxt += x
                elif not many:
                    nxt.append(x)
        vals = nxt
    return [v for v in vals if isinstance(v, str)]


def lint_lengths(story):
    errors = []
    for key, lim in LIMITS[:1]:
        for v in _get(story, key):
            if len(plain(v)) > lim:
                errors.append(f"{key} {len(plain(v))} ký tự, tối đa {lim}: {plain(v)[:50]}")
    for i, s in enumerate(story.get("slides") or [], 1):
        for key, lim in LIMITS[1:]:
            for v in _get(s, key):
                if len(plain(v)) > lim:
                    errors.append(f"slide {i:02d}: {key} {len(plain(v))} ký tự, tối đa {lim}, sẽ tràn khung: {plain(v)[:50]}")
        if s.get("layout") == "cover":
            lines = str(s.get("report_name", "")).replace("\\n", "\n").split("\n")
            if len(lines) > 2 or any(len(plain(x)) > 26 for x in lines):
                errors.append(f"slide {i:02d}: report_name tối đa 2 dòng (cách bằng \\n), mỗi dòng ≤26 ký tự")
            side = [x for x in str((s.get("stats") or [{}, {}])[-1].get("side", "")).replace("\\n", "\n").split("\n") if x]
            if len(side) > 2 or any(len(x) > 20 for x in side):
                errors.append(f"slide {i:02d}: stats[].side tối đa 2 dòng, mỗi dòng ≤20 ký tự")
            if len((s.get("panel") or {}).get("rows") or []) > 3:
                errors.append(f"slide {i:02d}: panel.rows tối đa 3 dòng")
    return errors


def segment_dims(docs):
    """Các lát cắt (chiều) có trong analysis: descriptive.segments và mọi file analysis khác có khóa segments."""
    dims = [("descriptive", d) for d in ((docs.get("descriptive") or {}).get("segments") or {})]
    for name, doc in docs.items():
        if name not in CORE_DOCS and isinstance(doc, dict) and isinstance(doc.get("segments"), dict):
            dims += [(name, d) for d in doc["segments"]]
    return dims


def _chart_dims(ch, docs):
    """(doc, chiều) mà một chart đang trình bày."""
    ref = (ch or {}).get("ref", "")
    p = ref.split(".")
    if _kind_of_ref(ref) == "segments":
        return {(p[0], p[2])}
    if _kind_of_ref(ref) == "pairs":
        d = (resolve(ref, docs) or {}).get("dimension")
        return {("descriptive", d)} if d else set()
    return set()


def lint_coverage(slides, docs):
    """Deck chuẩn 18 slide: đủ lát cắt, không slide Kết luận, slide nguyên nhân gốc tổng hợp đủ yếu tố."""
    errors, warnings = [], []
    if len(slides) > MAX_SLIDES:
        errors.append(f"deck có {len(slides)} slide, tối đa {MAX_SLIDES}. Gộp các finding cùng lát cắt")
    shown = set()
    for i, s in enumerate(slides, 1):
        lay = s.get("layout")
        if lay == "takeaways":
            errors.append(f"slide {i:02d}: slide Kết luận (takeaways) đã bỏ khỏi chuẩn deck. Xóa slide này")
        if lay == "insight":
            shown |= _chart_dims(s.get("chart"), docs)
        if lay == "diagnosis":
            fx = s.get("factors") or []
            if fx and not 5 <= len(fx) <= 9:
                errors.append(f"slide {i:02d}: factors cần 5 đến 9 dòng (đang có {len(fx)}), gộp yếu tố nhỏ vào một dòng")
            for j, f in enumerate(fx):
                if f.get("verdict") not in VERDICTS:
                    errors.append(f"slide {i:02d}: factors[{j}].verdict phải là {' / '.join(VERDICTS)}")
            text = plain(" ".join(f"{f.get('factor', '')} {f.get('text', '')}" for f in fx)).lower()
            for doc, d in segment_dims(docs):
                lab = col_label(d, docs).lower()
                names = [str(r.get("segment", "")).lower() for m in (((docs.get(doc) or {}).get("segments") or {}).get(d) or {}).values()
                         if isinstance(m, list) for r in m[:2]]
                if fx and d.lower() not in text and lab not in text and not any(n and n in text for n in names):
                    warnings.append(f"slide {i:02d}: factors chưa nhắc lát cắt '{lab}' ({doc}). Thêm dòng hoặc gộp vào dòng 'Đã loại'")
    for doc, d in segment_dims(docs):
        if doc == "descriptive" and (doc, d) not in shown:
            errors.append(f"chưa có slide insight cho lát cắt '{col_label(d, docs)}' (descriptive.segments.{d}). "
                          f"Mỗi lát cắt đã phân tích cần một slide finding")
    for doc in {doc for doc, _ in segment_dims(docs) if doc != "descriptive"}:
        if not any(x[0] == doc for x in shown):
            errors.append(f"chưa có slide insight nào dùng analysis/{doc}.json. Phân tích bổ sung cần ít nhất một slide finding")
    return errors, warnings


def lint(story, docs):
    errors, warnings = lint_lengths(story), []
    fc = is_fc(docs)
    mod = ml_mod(docs)
    strict = fc or mod is not None
    n_cols = 4 if strict else 3
    if story.get("schema") not in (SCHEMA, "deck-1"):
        errors.append(f"schema phải là '{SCHEMA}'")
    if not story.get("source"):
        errors.append("thiếu 'source' (dòng nguồn ở chân mọi slide)")
    slides = story.get("slides") or []
    if not slides:
        errors.append("chưa có slide nào")
    prev_kind = None
    for i, s in enumerate(slides, 1):
        p = f"slide {i:02d}"
        lay = s.get("layout")
        if lay not in LAYOUTS:
            errors.append(f"{p}: layout '{lay}' không hỗ trợ ({', '.join(LAYOUTS)})")
            continue
        for k in REQUIRED[lay]:
            if not s.get(k):
                errors.append(f"{p} ({lay}): thiếu '{k}'")
        t = s.get("title") or FIXED_TITLES.get(lay, "")
        if lay not in ("cover",) and t and lay not in FIXED_TITLES:
            pt = plain(t)
            if len(pt) > 80:
                errors.append(f"{p}: title {len(pt)} ký tự, tối đa 80: {pt[:60]}…")
            if lay != "appendix":
                if len(marks(t)) != 1:
                    errors.append(f"{p}: title cần đúng một cụm ==nhấn== (đang có {len(marks(t))})")
                if not re.search(r"\d", pt):
                    errors.append(f"{p}: title chưa có con số. Title là kết luận kèm số, không phải nhãn chủ đề")
        if lay in FIXED_TITLES and s.get("title") and "==" in s["title"]:
            errors.append(f"{p}: title cố định '{FIXED_TITLES[lay]}' không có cụm nhấn")
        rd = s.get("read") or {}
        if rd.get("body") and len(plain(rd["body"])) > 460:
            errors.append(f"{p}: read.body {len(plain(rd['body']))} ký tự, tối đa 460")
        if lay in ("insight", "matrix") and len(s.get("kpis") or []) != 2:
            errors.append(f"{p}: cần đúng 2 kpis")
        if lay == "exec_summary" and len(s.get("pillars") or []) != n_cols:
            errors.append(f"{p}: cần đúng {n_cols} pillars")
        if lay == "framework" and len(s.get("columns") or []) != n_cols:
            errors.append(f"{p}: cần đúng {n_cols} columns")
        if lay == "diagnosis" and not s.get("factors") and len(s.get("steps") or []) != 3:
            errors.append(f"{p}: cần đúng 3 steps")
        if lay == "takeaways" and len(s.get("cards") or []) != 4:
            errors.append(f"{p}: cần đúng 4 cards")
        if lay == "recs":
            rows = s.get("rows") or []
            if len(rows) > 5:
                errors.append(f"{p}: tối đa 5 khuyến nghị (đang có {len(rows)})")
            for j, r in enumerate(rows):
                if r.get("priority") not in ("P1", "P2", "P3"):
                    errors.append(f"{p}: rows[{j}].priority phải là P1 / P2 / P3")
                if not r.get("due"):
                    warnings.append(f"{p}: rows[{j}] chưa có hạn (due). Hỏi người duyệt ở bước storyline")
                if not r.get("owner"):
                    warnings.append(f"{p}: rows[{j}] chưa có bộ phận phụ trách (owner)")
        for key in ("pillars", "cards"):
            for j, c in enumerate(s.get(key) or []):
                if c.get("role") not in ROLES:
                    errors.append(f"{p}: {key}[{j}].role phải là bad / good / act")
        ch = s.get("chart")
        if ch:
            if lay == "diagnosis" and ch.get("kind") != "gun":
                errors.append(f"{p}: slide diagnosis dùng chart kind 'gun'")
            if lay == "matrix" and ch.get("kind") != "matrix":
                errors.append(f"{p}: slide matrix dùng chart kind 'matrix'")
            try:
                payload, _ = chart_payload(ch, docs)
                if ch.get("kind") == "bridge":
                    st = payload["steps"]
                    calc = st[0]["value"] + sum(x["value"] for x in st[1:-1])
                    if abs(calc - st[-1]["value"]) > max(0.02, abs(st[-1]["value"]) * 1e-4):
                        warnings.append(f"{p}: bridge cộng không khớp ({calc:.2f} so với {st[-1]['value']:.2f})")
            except DeckError as ex:
                errors.append(f"{p}: {ex}")
            except (KeyError, TypeError, ValueError, IndexError) as ex:
                errors.append(f"{p}: chart {ch.get('kind')} lỗi dữ liệu ({type(ex).__name__}: {ex})")
            if lay == "insight":
                if prev_kind == ch.get("kind"):
                    warnings.append(f"{p}: cùng loại chart '{prev_kind}' với slide liền trước. Đổi loại nếu có lựa chọn khác")
                prev_kind = ch.get("kind")
        else:
            prev_kind = None if lay != "insight" else prev_kind
    errors_cov, warnings_cov = lint_coverage(slides, docs)
    errors += errors_cov
    warnings += warnings_cov
    if fc:
        import deck_forecast as dfc
        e_fc, w_fc = dfc.lint_fc(story, docs)
        errors += e_fc
        warnings += w_fc
    if mod is not None:
        e_ml, w_ml = mod.lint(story, docs)
        errors += e_ml
        warnings += w_ml
    # chữ và số
    try:
        _, shown = prepare(story, docs)
    except Exception:
        shown = []
    pool = numeric_pool(*(docs[k] for k in docs)) + shown
    if fc:
        import deck_forecast as dfc
        pool += dfc.date_numbers(docs)
    if mod is not None:
        pool += mod.date_numbers(docs)
    unknown = []
    for path, txt in iter_text(story):
        if fc:   # deck dự báo: tên ngày sale đôi (11.11, 12.12) không phải số thập phân
            txt = re.sub(r"(?<![\d,])(1[0-2]|[1-9])\.\1(?!\d)", "", txt)
        low = txt.lower()
        if "TODO" in txt:
            errors.append(f"{path}: còn TODO")
            continue
        for ch_, name in BANNED_CHARS.items():
            if ch_ in txt:
                errors.append(f"{path}: có {name}. Tách thành hai câu hoặc dùng dấu phẩy")
        for w in BANNED_WORDS:
            if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", low):
                errors.append(f"{path}: từ cần tránh '{w}'")
        for w in VAGUE:
            if w in low and not re.search(r"\d", txt):
                warnings.append(f"{path}: '{w}' không kèm con số")
        for w in CAUSAL:
            if w in low:
                warnings.append(f"{path}: câu nhân quả '{w}'. Giữ khi phần chẩn đoán đã kiểm, không thì viết 'cùng lúc với'")
        if re.search(r"\d\.\d{1,2}%|\d\.\d{1,2}(?!\d)", txt) and not re.search(r"\d\.\d{3}", txt):
            warnings.append(f"{path}: số có vẻ viết kiểu tiếng Anh (dấu chấm thập phân). Tiếng Việt dùng dấu phẩy")
        if path.endswith("source") or path.startswith("file_name"):
            continue
        for tok in NUM_RE.findall(txt):
            v = parse_vn_number(tok)
            if v is not None and not number_known(v, pool):
                unknown.append(f"{path}: {tok}")
    for u in unknown:
        if fc:   # deck dự báo chỉ trình bày: số nào không có trong forecast_results.json là số tự bịa
            errors.append(f"số không tìm thấy trong forecast_results.json hay trên chart: {u}")
        elif mod is not None:   # deck ước tính / chấm điểm: cùng luật với deck dự báo
            errors.append(f"số không tìm thấy trong {mod.FILE} hay trên chart: {u}")
        else:
            warnings.append(f"số không tìm thấy trong analysis/*.json hay trên chart: {u}")
    num = lambda m: f"slide {int(m.group(1)) + 1:02d} ·"
    return [re.sub(r"slides\[(\d+)\]", num, x) for x in errors], [re.sub(r"slides\[(\d+)\]", num, x) for x in warnings]


# ── kiểm tiếng Việt (bản 3.2) ────────────────────────────────────────────────
# Tách khỏi lint() để kết quả lint() của deck phân tích và deck dự báo giữ đúng như bản 2.0 / 3.0 (tests/golden_*).
# deck.py gọi cả hai. Lỗi chỉ có cụm sáo, còn lại là cảnh báo: sửa trong story_text trước khi trình storyline.
# Một số luật phỏng theo localize-vi (i18n-agent/i18nstack), anti-ai-writing (hoangvantuan/skills) và ý tưởng script
# của vietnamese-copy-polish (ducdg88/ducpt-skills), cả ba giấy phép MIT. Xem references/deck_voice.md, mục Tiếng Việt chuẩn.
LANG_TAG = "[tiếng Việt]"
CLICHES = ["bức tranh toàn cảnh", "hệ sinh thái", "mở ra cánh cửa", "hành trình chuyển đổi", "không thể phủ nhận",
           "thay đổi cuộc chơi", "mang tính bước ngoặt", "mang tính cách mạng", "đột phá", "đa chiều", "đa diện",
           "toàn diện và sâu sắc", "đáng kinh ngạc", "trong bối cảnh", "trong thế giới hiện đại", "với sự phát triển",
           "tóm lại"]
CLICHES_EN = ["delve", "tapestry", "landscape", "leverage", "nuanced", "multifaceted", "paradigm", "transformative",
              "game-changer", "holistic", "robust", "synergy", "seamless"]
CALQUES = {   # cụm dịch sát hay gặp (soát deck mẫu, 11/2026) → cách viết
    "đứng yên": "gần như không đổi", "chiều dẫn dắt": "yếu tố giải thích phần lớn mức giảm", "nhắm lấy lại": "để lấy lại",
    "cùng nhịp": "cùng tỷ lệ", "kém hiệu quả đi": "hiệu quả giảm",
    "là việc có bằng chứng mạnh nhất": "là đề xuất có cơ sở dữ liệu rõ nhất",
    "mức chắc chắn rất có khả năng": "rất có khả năng", "chấp nhận mức thiếu": "đồng nghĩa với việc thiếu",
    "bằng cách sử dụng": "dùng", "được thực hiện bởi": "do … làm", "đóng một vai trò": "có vai trò",
}
LOANWORDS_OK = set("""online offline marketing email website web app apps voucher flash sale livestream video internet
deck slide file dashboard combo shop mini""".split())
ABBR_OK = set("KPI CRM ERP B2B B2C COD SKU VND USD HTML PPTX CSV JSON PDF AI IT TP HCM VN GDP ATM POS API URL QR".split())
LANG_SKIP_PATH = re.compile(r"(^|\.)(kicker|tag|source|trace|file_name|brand|verdict)(\[|$|\.)|meta\[\d+\]\.label|\.rename\.")
_VN_SYL = re.compile(r"^(ngh|ng|gh|gi|kh|nh|ph|th|tr|ch|qu|[bcdghklmnprstvx])?"
                     r"(oai|oay|uay|uyu|uye|ieu|yeu|uoi|uou|oeo|ai|ao|au|ay|eo|eu|ia|ie|iu|oa|oe|oi|oo|ua|ue|ui|uo|uu|uy|ye|"
                     r"a|e|i|o|u|y)(ch|nh|ng|[cmnpt])?$")
_WORD = re.compile(r"[A-Za-zÀ-ỹĐđ][A-Za-zÀ-ỹĐđ0-9'&+-]*")


def _no_marks(w):
    import unicodedata
    w = w.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", w) if unicodedata.category(c) != "Mn")


def keep_terms(root):
    """Dòng 'Thuật ngữ giữ nguyên: AOV, CPA, ROAS' trong <project>/CLAUDE.md: các từ người đọc đã quen, không cảnh báo."""
    f = Path(root) / "CLAUDE.md"
    out = set()
    if f.exists():
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r"\W*(?:thuật ngữ giữ nguyên|giữ nguyên thuật ngữ)\s*[:：]\s*(.+)", line.strip(), re.I)
            if m:
                out |= {t.strip(" .`*") for t in re.split(r"[,;·]", m.group(1)) if t.strip(" .`*")}
    return out


def _data_words(docs):
    out = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(k)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and len(o) < 80:
            out.update(w.lower() for w in re.findall(r"[A-Za-zÀ-ỹĐđ]+", o))
    walk(docs)
    return out


def lint_language(story, docs, keep=()):
    """Kiểm tiếng Việt trên chữ của story: cụm sáo (lỗi), câu dịch sát, chữ tiếng Anh, viết tắt chưa giải thích,
    quý viết năm 2 chữ số, 'N+', câu quá 45 tiếng (cảnh báo). keep: thuật ngữ giữ nguyên (keep_terms)."""
    errors, warnings = [], []
    keep_l = {k.lower() for k in keep}
    allowed = _data_words(docs) | LOANWORDS_OK | keep_l
    for w in _WORD.findall(str((story.get("slides") or [{}])[0].get("brand", ""))):
        allowed.add(w.lower())
    texts = [(p, plain(t)) for p, t in iter_text(story) if not LANG_SKIP_PATH.search(p)]
    full = "\n".join(t for _, t in texts)
    defined = set(re.findall(r"\(([A-ZĐ][A-ZĐ0-9&/-]{1,9})\)", full)) | set(re.findall(r"\b([A-ZĐ][A-ZĐ0-9&/-]{1,9})\s*\(", full))
    seen = set()
    tag = LANG_TAG
    for path, t in texts:
        low = t.lower()
        for ph in CLICHES:
            if re.search(r"(?<!\w)" + re.escape(ph) + r"(?!\w)", low):
                errors.append(f"{path}: {tag} cụm sáo '{ph}'. Nói thẳng điều dữ liệu cho thấy")
        for w in CLICHES_EN:
            if re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", low):
                errors.append(f"{path}: {tag} chữ tiếng Anh sáo '{w}'")
        for ph, fix in CALQUES.items():
            if ph in low:
                warnings.append(f"{path}: {tag} câu dịch sát '{ph}'. Viết '{fix}'")
        eng, abbr = [], []
        toks = list(_WORD.finditer(t))
        for k, m in enumerate(toks):
            w = m.group(0)
            nxt, prv = t[m.end():m.end() + 1], t[m.start() - 1:m.start()] if m.start() else ""
            if ((w.islower() and "/" in (nxt, prv)) or "_" in (nxt, prv) or prv == "." or "_" in w
                    or re.match(r"\.[a-z]{2,4}\b", t[m.end():m.end() + 5])):
                continue                                   # đường dẫn, tên tệp, tên cột: reports/, story_arc.json
            if w.lower() in keep_l or w in keep:
                continue
            if w.isupper() and len(_no_marks(w)) >= 2:
                base = _no_marks(w)
                near = [toks[j].group(0) for j in (k - 1, k + 1) if 0 <= j < len(toks)]
                if _VN_SYL.match(base.lower()) and any(x.isupper() and len(x) >= 2 for x in near):
                    continue                               # chữ Việt viết hoa: SAI SỐ, KIỂM TRA
                if (w in ABBR_OK or w in defined or w.lower() in allowed or any(c.isdigit() for c in w)
                        or re.fullmatch(r"[A-Z]", base)):
                    continue                               # có chữ số = mã kỳ / mã dòng: Q1-2024, P85, KH10440
                if w not in seen:
                    seen.add(w)
                    abbr.append(w)
                continue
            if _no_marks(w) != w or len(w) < 3 or any(c.isdigit() for c in w):
                continue
            lw = w.lower()
            if lw in allowed or all(_VN_SYL.match(x) for x in lw.split("-") if x):
                continue
            eng.append(w)
        if eng:
            warnings.append(f"{path}: {tag} chữ tiếng Anh {', '.join(sorted(set(eng)))}. Dịch sang tiếng Việt, hoặc giữ nếu "
                            "người trong ngành dùng: giải thích ở lần đầu, thêm vào dòng 'Thuật ngữ giữ nguyên:' trong CLAUDE.md")
        for a in abbr:
            warnings.append(f"{path}: {tag} viết tắt '{a}' chưa giải thích. Viết đủ, hoặc ghi '<tên đầy đủ> ({a})' ở lần đầu")
        if re.search(r"\bQ[1-4]/\d{2}\b", t):
            warnings.append(f"{path}: {tag} năm viết 2 chữ số (Q1/24). Viết đủ: 'quý 1/2024' trong câu, 'Q1/2024' trên chart")
        if re.search(r"\d\+(?![\w\d])", t):
            warnings.append(f"{path}: {tag} viết 'hơn N' thay cho 'N+'")
        for s in re.split(r"(?<=[.!?…])\s+|\n", t):
            n = len(s.split())
            if n > 45:
                warnings.append(f"{path}: {tag} câu {n} tiếng, quá 45. Tách hai câu: {s[:50]}…")
    num = lambda m: f"slide {int(m.group(1)) + 1:02d} ·"
    return [re.sub(r"slides\[(\d+)\]", num, x) for x in errors], [re.sub(r"slides\[(\d+)\]", num, x) for x in warnings]


# ── storyline để duyệt ───────────────────────────────────────────────────────
CHART_NAME = {"line": "line · xu hướng", "bridge": "bridge · tách theo nhánh", "dumbbell": "dumbbell · hai kỳ",
              "bars": "cột · theo nhóm", "gun": "gun · bằng chứng", "matrix": "ma trận tác động × độ dễ",
              "fan": "fan · dự báo kèm khoảng 10–90", "gap": "khoảng hụt so với mục tiêu", "prep": "mức chuẩn bị theo tháng",
              "capacity": "kiểm năng lực", "segments": "nhóm gánh sai số", "hist": "khoảng từng ca", "compare": "so các phương án",
              "quantile": "chi phí theo mức cam kết", "buffer": "nhóm cần cộng đệm", "lift": "lift 10 nhóm", "threshold": "chọn ngưỡng",
              "profit": "lợi nhuận theo số người liên hệ", "calllist": "danh sách liên hệ"}
LAYOUT_NAME = {"zones": "bảng kịch bản × vùng thời gian", "plan": "bảng việc theo vùng thời gian"}


def outline(story):
    lines = []
    slides = story.get("slides") or []
    lines.append(f"Storyline · {len(slides)} slide · trạng thái: {story.get('status', 'draft')}")
    lines.append("")
    lines.append("| # | Kicker | Tiêu đề | Hình |")
    lines.append("|---|---|---|---|")
    for i, s in enumerate(slides, 1):
        lay = s.get("layout")
        k = " · ".join(s.get("kicker") or []) if lay != "cover" else "Cover"
        t = plain(s.get("title") or FIXED_TITLES.get(lay, "") or s.get("report_name", "")).replace("\n", " ")
        ch = s.get("chart")
        h = (f"{CHART_NAME.get(ch.get('kind'), ch.get('kind'))} ← `{ch.get('ref', 'đánh giá định tính')}`" if ch
             else LAYOUT_NAME.get(lay, "chữ"))
        lines.append(f"| {i:02d} | {k} | {t} | {h} |")
    recs = next((s for s in slides if s.get("layout") == "recs"), None)
    if recs:
        lines.append("")
        lines.append("Khuyến nghị (bộ phận · hạn):")
        for j, r in enumerate(recs.get("rows") or [], 1):
            lines.append(f"  R{j} {r.get('priority', '?')} · {plain(r.get('head', ''))} · {r.get('owner') or '? bộ phận'} · {r.get('due') or '? hạn'}")
    cover = next((s for s in slides if s.get("layout") == "cover"), None)
    if cover:
        lines.append("")
        lines.append("Cover: " + " · ".join(f"{m.get('label')}: {m.get('value')}" for m in cover.get("meta") or []))
    return "\n".join(lines)


# ── story_text.json: chỉ phần chữ model viết, script trộn vào story_arc.json ─
TEXT_FIELDS = {
    "cover": ("brand", "tag", "report_name", "sub", "panel", "stats", "meta"),
    "exec_summary": ("title", "governing", "pillars"),
    "framework": ("columns", "definitions"),
    "insight": ("kicker", "title", "read", "kpis"),
    "diagnosis": ("title", "factors", "cause"),
    "matrix": ("read", "kpis"),
    "recs": ("rows", "bottomline"),
    "appendix": (),
}
TEXT_NOTE = ("Viết chữ vào file này rồi chạy deck.py outline. Script trộn từng slide vào story_arc.json: khóa nào có ở đây "
             "thì thay khóa đó, khóa không có thì giữ nguyên. Danh sách (pillars, rows...) thay cả danh sách. Muốn đổi "
             "tùy chọn chart thì thêm \"chart\": {...} vào slide đó.")


def text_template(story):
    out = {"_huong_dan": TEXT_NOTE, "source": story.get("source", ""), "slides": {}}
    fields = TEXT_FIELDS
    if story.get("input") == "forecast":
        import deck_forecast as dfc
        fields = dfc.TEXT_FIELDS_FC
    elif story.get("input") in ML_SOURCES:
        fields = _ml_module(story["input"]).TEXT_FIELDS
    for i, s in enumerate(story.get("slides") or [], 1):
        lay = s.get("layout")
        d = {"layout": lay}
        for k in fields.get(lay, ()):
            if k in s:
                d[k] = s[k]
        ch = s.get("chart") or {}
        if lay == "matrix":
            d["chart"] = {"items": ch.get("items", []), "y_label": ch.get("y_label", "Tác động")}
        else:
            todo = {k: v for k, v in ch.items() if "TODO" in json.dumps(v, ensure_ascii=False)}
            if todo:
                d["chart"] = todo
        out["slides"][f"{i:02d}"] = d
    return out


def _merge(dst, src):
    for k, v in src.items():
        if k.startswith("_"):
            continue
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            _merge(dst[k], v)
        else:
            dst[k] = v
    return dst


def apply_text(story, text):
    if text.get("source"):
        story["source"] = text["source"]
    slides = story.get("slides") or []
    for key, patch in (text.get("slides") or {}).items():
        i = int(key) - 1
        if 0 <= i < len(slides) and isinstance(patch, dict):
            _merge(slides[i], {k: v for k, v in patch.items() if k != "layout"})
    return story


def sync_text(paths):
    """story_text.json mới hơn story_arc.json thì trộn vào. Trả về True khi có trộn."""
    t, s = paths.get("text") or paths["reports"] / "story_text.json", paths["story"]
    if not t.exists() or not s.exists() or t.stat().st_mtime <= s.stat().st_mtime:
        return False
    try:
        text = json.loads(t.read_text(encoding="utf-8"))
    except json.JSONDecodeError as ex:
        raise DeckError(f"{t} không phải JSON hợp lệ: dòng {ex.lineno}, cột {ex.colno}: {ex.msg}")
    story = apply_text(json.loads(s.read_text(encoding="utf-8")), text)
    s.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


# ── bảng số: số đã định dạng để viết chữ, khỏi lục analysis/*.json ─────────
def facts(story, docs):
    mod = ml_mod(docs)
    if mod is not None:
        return mod.facts(story, docs)
    if is_fc(docs):
        import deck_forecast as dfc
        return dfc.facts(story, docs)
    md = meta(docs)
    per = md.get("periods", {})
    cur, base = per.get("current", {}), per.get("baseline", {})
    days, rows = md.get("days") or {}, md.get("rows") or {}
    L = ["## Bảng số (đã định dạng kiểu Việt, chép thẳng vào chữ)", "",
         f"Kỳ: {nice_label(cur.get('label', ''))} ({days.get('current', '?')} ngày, {rows.get('current', '?')} dòng) so với "
         f"{nice_label(base.get('label', ''))} ({days.get('baseline', '?')} ngày, {rows.get('baseline', '?')} dòng)", "",
         "Chỉ số chính: kỳ gốc → kỳ này · chênh · %"]
    for k, o in (docs["descriptive"].get("overview") or {}).items():
        if not isinstance(o, dict) or "current" not in o:
            continue
        u = o.get("unit") or unit_of(k, docs)
        line = f"- {o.get('label', label_of(k, docs))}: {fmt_val(o['baseline'], u)} → {fmt_val(o['current'], u)} · {fmt_chg(o['delta'], u)}"
        if u != "pct" and o.get("delta_pct") is not None:
            line += f" · {spct(o['delta_pct'])}"
        pd = o.get("per_day")
        if isinstance(pd, dict) and pd.get("delta_pct") is not None:
            line += f" · mỗi ngày {fmt_val(pd['baseline'], u)} → {fmt_val(pd['current'], u)} ({spct(pd['delta_pct'])})"
        L.append(line)
    for kpi, c in (docs["diagnostic"].get("confirm") or {}).items():
        pts = ((c.get("yoy_growth") or {}).get("points")) or []
        if pts:
            L.append(f"- Xác nhận {label_of(kpi, docs)}: {c.get('verdict', '?')} · tăng trưởng cùng kỳ theo tháng: "
                     + ", ".join(f"{nice_label(p['month'])} {spct(p['growth'])}" for p in pts))
    for t in (docs["diagnostic"].get("isolate") or {}).get("trees") or []:
        u = t.get("unit", "number")
        ch = " · ".join(f"{c['label']} {fmt_val(c['baseline'], c.get('unit', u))} → {fmt_val(c['current'], c.get('unit', u))} "
                        f"({fmt_chg(c['delta'], c.get('unit', u)) if c.get('unit', u) == 'pct' or c.get('delta_pct') is None else spct(c['delta_pct'])}, "
                        f"chiếm {vn(c['contribution_share'])}% mức đổi)" for c in t.get("children", []))
        L.append(f"- Cây {t['label']}: {fmt_val(t['baseline'], u)} → {fmt_val(t['current'], u)} · {ch}")
    for rp in (docs["diagnostic"].get("explain") or {}).get("row_pairs") or []:
        L.append(f"- Tương quan {col_label(rp['x'], docs)} × {col_label(rp['y'], docs)}: r = {vn(rp['pearson'], 3)} (n = {rp['n']})")
    for k, rt in ((docs["diagnostic"].get("explain") or {}).get("rate_tests") or {}).items():
        if isinstance(rt, dict) and rt.get("z") is not None:
            L.append(f"- Kiểm định {label_of(k, docs)}: z = {vn(rt['z'])}, "
                     f"{'có' if rt.get('significant_5pct') else 'không có'} ý nghĩa thống kê ở mức 5%")
    for i, s in enumerate(story.get("slides") or [], 1):
        ch = s.get("chart")
        if not ch or ch.get("kind") == "matrix":
            continue
        try:
            p, _ = chart_payload(ch, docs)
        except Exception as ex:  # chart chưa đủ tùy chọn: check sẽ báo
            L.append(f"\nSlide {i:02d} · {ch.get('kind')}: chưa đọc được ({ex})")
            continue
        L.append(f"\nSlide {i:02d} · {ch['kind']} ← {ch.get('ref')}")
        k = ch["kind"]
        if k == "line":
            L.append("  " + " · ".join(f"{a} {b}" for a, b in zip(p["labels"], p["main_labels"])))
            if p.get("ref"):
                L.append(f"  {ch.get('name2', 'tham chiếu')}: " + " · ".join(f"{a} {b}" for a, b in zip(p["labels"], p["ref_labels"])))
        elif k == "bridge":
            st = p["steps"]
            L.append("  " + " → ".join(f"{x['name']} {x['label']}" + (" [nhấn]" if x.get("hot") else "") for x in st))
            hot = [x for x in st if x.get("hot")]
            total = st[-1]["value"] - st[0]["value"]
            if hot and total:
                hs = sum(x["value"] for x in hot)
                u = _ref_unit(ch["ref"], docs)
                L.append(f"  Nhóm nhấn cộng lại {fmt_chg(hs, u)}, gấp {vn(hs / total)} lần mức đổi chung "
                         f"({vn(hs / total * 100)}%) · các nhóm còn lại cộng lại {fmt_chg(total - hs, u)}")
        elif k == "dumbbell":
            for g in p["groups"]:
                for r in g["rows"]:
                    L.append(f"  {r['name']}: {r['a_lab']} → {r['b_lab']} ({r['delta']})" + (f" · {r['sub']}" if r.get("sub") else "")
                             + (f" · {r['right_sub']}" if r.get("right_sub") else "") + (" [nhấn]" if r.get("hot") else ""))
        elif k == "bars":
            L.append("  " + " · ".join(f"{it['name']} {it['lab']} ({', '.join(it['subs'])})" for it in p["items"]))
        elif k == "gun":
            L.append("  " + " · ".join(f"{c['name']} {c['lab']}" + (f" ({c['sub']})" if c.get("sub") else "") for c in p["cols"]))
    return "\n".join(L)


def _ref_unit(ref, docs):
    p = ref.split(".")
    if _kind_of_ref(ref) == "segments":
        return unit_of(p[3], docs)
    node = resolve(ref, docs)
    return node.get("unit", "number") if isinstance(node, dict) else "number"


# ── dựng khung story_arc.json từ findings.json ──────────────────────────────
TODO = "TODO"
UNIT_WORD = {"currency": "đơn vị tiền", "pct": "%, pp", "count": "số lượng"}


def _hot_default(items, total):
    """Nhóm nên nhấn: cùng chiều với mức đổi chung, lớn ít nhất 40% nhóm lớn nhất, tối đa 3."""
    same = sorted([(n, v) for n, v in items if v * total > 0], key=lambda it: -abs(it[1]))
    if not same:
        return []
    top = abs(same[0][1])
    return [n for n, v in same[:3] if abs(v) >= 0.4 * top]


def _exhibit(spec, docs):
    per = meta(docs).get("periods", {})
    b, c = nice_label(per.get("baseline", {}).get("label", "")), nice_label(per.get("current", {}).get("label", ""))
    ref = spec.get("ref", "")
    p = ref.split(".")
    kind = _kind_of_ref(ref)
    if spec["kind"] == "line" and "quarterly_yoy" in ref:
        return f"Tăng trưởng {label_of(p[3], docs).lower()} so với cùng kỳ năm trước · %, theo quý"
    if spec["kind"] == "line":
        return f"{label_of(p[-1], docs)} theo thời gian · {UNIT_WORD.get(unit_of(p[-1], docs), '')}"
    if kind == "segments":
        return f"{label_of(p[3], docs)} {b} đến {c} tách theo {col_label(p[2], docs).lower()} · {UNIT_WORD.get(unit_of(p[3], docs), '')}"
    node = resolve(ref, docs) or {}
    if kind == "tree":
        return f"{node.get('label', '')} {b} đến {c} tách theo nhánh · {UNIT_WORD.get(node.get('unit'), '')}"
    if kind == "pairs" and spec["kind"] == "gun":
        return f"{node.get('y_label', '')} thay đổi theo {col_label(node.get('dimension', ''), docs).lower()}, {c} so với {b}"
    if kind == "pairs":
        return f"{node.get('y_label', '')} theo {col_label(node.get('dimension', ''), docs).lower()}, {b} và {c} · {node.get('x_label', '').lower()}"
    if kind == "bins":
        return f"{col_label(node.get('y', ''), docs)} bình quân theo {col_label(node.get('x', ''), docs).lower()}"
    return f"{TODO} nhãn · đơn vị"


def _defaults(ch, docs, lead_hot):
    """Điền sẵn điểm nhấn, nhóm, cột gộp cho chart vừa chọn. Model chỉ sửa khi có lý do."""
    ref, kind = ch.get("ref", ""), _kind_of_ref(ch.get("ref", ""))
    data = resolve(ref, docs)
    if ch["kind"] == "bridge" and kind == "segments":
        kpi = ref.split(".")[3]
        ov = (docs["descriptive"].get("overview") or {}).get(kpi) or {}
        val = (lambda r: (r.get("rate_effect") or 0) + (r.get("mix_effect") or 0)) if unit_of(kpi, docs) == "pct" else (lambda r: r["delta"])
        ch["highlight"] = _hot_default([(r["segment"], val(r)) for r in data], ov.get("delta", 0) or 0)
    elif ch["kind"] == "bridge" and kind == "tree":
        ch["order"] = "data"
        ch["highlight"] = _hot_default([(c["label"], c["delta"]) for c in data["children"]], data["delta"])[:1]
    elif kind == "pairs" and ch["kind"] in ("dumbbell", "gun"):
        hot = lead_hot if all(h in [r["segment"] for r in data["rows"]] for h in lead_hot) and lead_hot else \
            _hot_default([(r["segment"], r["y_delta"]) for r in data["rows"]], sum(r["y_delta"] for r in data["rows"]))
        ch["x_name"] = data.get("x_label", "").lower()
        if ch["kind"] == "dumbbell":
            ch["highlight"] = hot
            ch["groups"] = [{"title": f"{TODO} tên nhóm nhấn", "items": hot},
                            {"title": f"{col_label(data.get('dimension', ''), docs)} khác",
                             "items": [r["segment"] for r in data["rows"] if r["segment"] not in hot]}]
        elif len(hot) > 1:
            ch["combine"] = {"label": f"{TODO} tên nhóm gộp", "items": hot}
        else:
            ch["highlight"] = hot
    elif ch["kind"] == "bars" and kind == "bins":
        bins = data.get("bins") or []
        ch["highlight"] = max(bins, key=lambda b: abs(b["y_mean"] - sum(x["y_mean"] for x in bins) / len(bins)))["bin"] if bins else None
        if ch.get("ref2"):
            ch["name2"] = col_label((resolve(ch["ref2"], docs) or {}).get("y", ""), docs).lower()
        if "ngày" in col_label(data.get("x", ""), docs).lower():
            ch["suffix"] = " ngày"
    ch["exhibit"] = _exhibit(ch, docs)
    return ch


BIAS = {"over": "ước tính cao", "under": "ước tính thấp", "none": "không lệch", "low_confidence": "độ tin cậy thấp"}
VIEW_KIND = {"tree": "bridge", "diverge": "bridge", "table": "bridge", "pairs": "dumbbell", "bins": "bars",
             "trend": "line", "history": "bars", "pareto": "bars", "control": "line"}
KIND_TOPIC = {"bridge": "Driver bridge", "dumbbell": "Before vs after", "bars": "Range check", "line": "Trend",
              "gun": "Concentration"}


def _dmy(iso):
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


def _span(p):
    """01/01–31/03/2024 khi cùng năm, 15/11/2023–14/02/2024 khi khác năm."""
    if not p.get("start"):
        return nice_label(p.get("label", ""))
    a, b = _dmy(p["start"]), _dmy(p["end"])
    return f"{a[:5]}–{b}" if a[6:] == b[6:] else f"{a}–{b}"


def scaffold(docs, compact=False):
    mod = ml_mod(docs)
    if mod is not None:
        return mod.scaffold(docs)
    if is_fc(docs):
        import deck_forecast as dfc
        return dfc.scaffold(docs)
    fnd, fr = docs["findings"], docs.get("framing", {})
    md = meta(docs)
    per = md.get("periods", {})
    cur, base = per.get("current", {}), per.get("baseline", {})
    kpis = md.get("kpis") or fr.get("kpis") or []
    k1 = kpis[0] if kpis else None
    rows_cur = (md.get("rows") or {}).get("current")
    period_txt, base_txt = _span(cur), _span(base)
    source = f"Nguồn: {TODO} tên dữ liệu · {period_txt} so với {base_txt}" + (f" · {rows_cur} dòng" if rows_cur else "")
    title = fnd.get("title", "Deck")
    file_name = re.sub(r"[^\w\-]+", "_", title, flags=re.U).strip("_") + "_deck"

    slides = [{
        "layout": "cover", "brand": f"{TODO} tên đơn vị · ngành", "tag": f"{TODO} vd Revenue Diagnostic · {nice_label(cur.get('label', ''))}",
        "report_name": f"{TODO} 2 dòng, cách bằng \\n, cụm nhấn trong ==...==", "sub": fnd.get("answer", TODO),
        "panel": {"icon": "chart-column", "badge": TODO, "badge_right": nice_label(cur.get("label", "")),
                  "caption": f"{TODO} nhãn danh sách", "rows": [{"label": TODO, "value": TODO}] * 3, "cta": TODO},
        "stats": [{"icon": "package", "label": TODO, "value": TODO, "note": TODO},
                  {"label": TODO, "value": TODO, "side": "", "note": TODO}],
        "meta": [{"label": "Prepared by", "value": f"{TODO} lấy từ CLAUDE.md hoặc hỏi"},
                 {"label": "Presented to", "value": f"{TODO} lấy từ CLAUDE.md hoặc hỏi"},
                 {"label": "Reporting period", "value": period_txt},
                 {"label": "Compared with", "value": base_txt}]}]
    sections = fnd.get("sections", [])
    slides.append({
        "layout": "exec_summary", "kicker": ["Executive summary", "Answer first"],
        "title": f"{TODO} câu trả lời ngắn có số, đúng một ==cụm nhấn==",
        "governing": f"{fnd.get('answer', '')} {fnd.get('answer_detail', '')}".strip(),
        "pillars": [{"role": "bad", "head": (s.get("card") or {}).get("title", s.get("title", TODO)),
                     "text": (s.get("card") or {}).get("text", TODO), "value": TODO, "value_label": TODO}
                    for s in sections[:3]] + [{"role": "act", "head": TODO, "text": TODO, "value": TODO, "value_label": TODO}] * max(0, 3 - len(sections))})
    if not compact:
        slides.append({"layout": "framework", "kicker": ["Approach", "Analysis framework"],
                       "columns": [{"head": "Phân tích tổng quan", "text": TODO, "go": "→ Slide 04"},
                                   {"head": "Phân khúc", "text": f"{TODO} liệt kê các lát cắt đã phân tích", "go": ""},
                                   {"head": "Nguyên nhân → Giải pháp", "text": TODO, "go": ""}]})
    # context
    ctx_chart = None
    q = resolve(f"descriptive.trend.quarterly_yoy.{k1}", docs) if k1 else None
    if q and sum(1 for x in q if x.get("growth") is not None and not x.get("partial")) >= 3:
        ctx_chart = {"kind": "line", "ref": f"descriptive.trend.quarterly_yoy.{k1}", "name": label_of(k1, docs)}
        if len(kpis) > 1 and resolve(f"descriptive.trend.quarterly_yoy.{kpis[1]}", docs):
            ctx_chart.update({"ref2": f"descriptive.trend.quarterly_yoy.{kpis[1]}", "name2": label_of(kpis[1], docs)})
    elif k1 and resolve(f"descriptive.trend.monthly.{k1}", docs):
        ctx_chart = {"kind": "line", "ref": f"descriptive.trend.monthly.{k1}", "field": "value", "name": label_of(k1, docs)}
    insight_tpl = lambda kick, ch, sec=None: {
        "layout": "insight", "kicker": kick, "title": (sec or {}).get("title", TODO) + f" {TODO} ≤80 ký tự, một ==cụm nhấn==",
        "exhibit": ch.pop("exhibit", f"{TODO} nhãn · đơn vị"), "chart": ch,
        "read": {"eyebrow": (sec or {}).get("label", TODO), "head": (sec or {}).get("insight", TODO),
                 "stat": TODO, "body": " ".join(x for x in ((sec or {}).get("finding", ""), (sec or {}).get("implication", "")) if x) or TODO},
        "kpis": [{"v": TODO, "l": TODO}, {"v": TODO, "l": TODO}]}
    if ctx_chart:
        ctx_chart["exhibit"] = _exhibit(ctx_chart, docs)
        slides.append(insight_tpl(["Context", "What's happening"], ctx_chart))
    # finding: mọi lát cắt đã phân tích, tối đa MAX_FINDINGS slide
    lead = resolve(f"diagnostic.isolate.by_kpi.{k1}.lead_dimension", docs) if k1 else None
    cands = []          # (ref, kinds ưu tiên, section, extra chart options)
    seen = set()

    def add(ref, kinds, sec=None, **opt):
        if ref and ref not in seen and resolve(ref, docs) is not None:
            seen.add(ref)
            cands.append((ref, kinds, sec, opt))

    def ev_opts(sec, ev):
        kind = VIEW_KIND.get(ev.get("view"), "bars")
        opt = {}
        if kind == "bars":
            more = [e for e in sec.get("evidence") or [] if e is not ev and e.get("view") == "bins"]
            if more:
                opt["ref2"] = more[0]["ref"]
        return ((kind, "gun") if kind == "dumbbell" else (kind,)), opt

    segs = (docs["descriptive"].get("segments") or {})

    def weight(d, kpi):
        rows = (segs.get(d) or {}).get(kpi) or []
        return max((abs(r.get("contribution_pct") or 0) for r in rows), default=0)

    # tầng 1: chiều dẫn dắt, bằng chứng chính của từng section trong findings
    if lead:
        add(f"descriptive.segments.{lead}.{k1}", ("bridge", "gun"))
    for sec in sections:
        evs = sec.get("evidence") or []
        if evs:
            kinds, opt = ev_opts(sec, evs[0])
            add(evs[0].get("ref"), kinds, sec, **opt)
    # tầng 2: mọi lát cắt chưa có slide (KPI chính), rồi file phân tích bổ sung
    shown_dims = {x for c in cands for x in _chart_dims({"ref": c[0]}, docs)}
    for d in sorted(segs, key=lambda d: -weight(d, k1)):
        if ("descriptive", d) not in shown_dims and k1 in (segs.get(d) or {}):
            add(f"descriptive.segments.{d}.{k1}", ("bridge", "gun", "dumbbell"))
    for name, doc in docs.items():
        if name in CORE_DOCS or not isinstance(doc, dict) or not isinstance(doc.get("segments"), dict):
            continue
        best = None
        for d, metrics in doc["segments"].items():
            m = next((k for k, v in metrics.items() if isinstance(v, list) and v), None)
            if m:
                w = max(abs(r.get("delta") or 0) for r in metrics[m])
                best = max(best or (w, d, m), (w, d, m))
        if best:
            add(f"{name}.segments.{best[1]}.{best[2]}", ("gun", "dumbbell"))
    # tầng 3: cây driver, phép kiểm theo khoảng, bằng chứng phụ, KPI thứ hai theo lát cắt
    for i, _t in enumerate(resolve("diagnostic.isolate.trees", docs) or []):
        add(f"diagnostic.isolate.trees.{i}", ("bridge",))
    for i, _r in enumerate(resolve("diagnostic.explain.row_pairs", docs) or []):
        add(f"diagnostic.explain.row_pairs.{i}", ("bars",))
    for sec in sections:
        for ev in (sec.get("evidence") or [])[1:]:
            kinds, opt = ev_opts(sec, ev)
            add(ev.get("ref"), kinds, sec, **opt)
    k2 = kpis[1] if len(kpis) > 1 else None
    if k2:
        for d in sorted(segs, key=lambda d: -weight(d, k2)):
            if weight(d, k2) >= 50 and k2 in (segs.get(d) or {}):
                add(f"descriptive.segments.{d}.{k2}", ("dumbbell", "gun"))
    dropped = cands[MAX_FINDINGS:]
    prev = ctx_chart["kind"] if ctx_chart else None
    nfind = 0
    lead_hot = []
    for ref, kinds, sec, opt in cands[:MAX_FINDINGS]:
        kind = next((k for k in kinds if k != prev), kinds[0])
        ch = _defaults({"kind": kind, "ref": ref, **opt}, docs, lead_hot)
        if nfind == 0 and kind == "bridge":
            lead_hot = list(ch.get("highlight") or [])
        nfind += 1
        topic = "Segment bridge" if _kind_of_ref(ref) == "segments" and kind == "bridge" else KIND_TOPIC.get(kind, "Finding")
        slides.append(insight_tpl([f"Finding {nfind:02d}", topic], ch, sec))
        prev = kind
    # diagnosis: bảng tổng hợp mọi yếu tố
    vmap = {"supported": "main", "partial": "check", "rejected": "out"}
    factors, rejected = [], []
    for sec in sections:
        for h in sec.get("hypotheses") or []:
            if h.get("verdict") == "rejected":
                rejected.append(h.get("text", ""))
                continue
            factors.append({"factor": f"{TODO} tên yếu tố ngắn", "text": h.get("evidence") or h.get("text", TODO),
                            "value": TODO, "verdict": vmap.get(h.get("verdict"), "check")})
    covered = " ".join(f["text"] for f in factors).lower()
    for d, metrics in segs.items():
        names = [str(r.get("segment", "")).lower() for m in metrics.values() if isinstance(m, list) for r in m[:2]]
        if d.lower() not in covered and col_label(d, docs).lower() not in covered and not any(n and n in covered for n in names):
            factors.append({"factor": col_label(d, docs), "text": f"{TODO} phát hiện chính của lát cắt này",
                            "value": TODO, "verdict": "check"})
    out_row = None
    if rejected:  # gộp mọi giả thuyết bị loại thành một dòng cuối
        out_row = ({"factor": "Các yếu tố đã loại", "text": f"{TODO} gộp ngắn: " + ", ".join(rejected),
                        "value": "không đổi", "verdict": "out"})
    n_keep = 8 if out_row else 9
    total_factors = len(factors) + (1 if out_row else 0)
    factors = factors[:n_keep] + ([out_row] if out_row else [])
    slides.append({"layout": "diagnosis", "kicker": ["Diagnosis", "Root cause"],
                   "title": f"{TODO} nguyên nhân gốc có số, một ==cụm nhấn==",
                   "factors": factors,
                   "cause": {"label": "Nguyên nhân gốc · cần xác nhận", "text": f"**Giả thuyết chính:** {TODO}"}})
    SCAFFOLD_NOTES.clear()
    if dropped:
        SCAFFOLD_NOTES.append("Bỏ bớt lát cắt vì vượt 10 slide finding: " + ", ".join(c[0] for c in dropped)
                              + ". Gộp vào slide cùng chiều hoặc đưa lên bảng nguyên nhân gốc")
    if total_factors > 9:
        SCAFFOLD_NOTES.append(f"Bảng nguyên nhân gốc có {total_factors} yếu tố, khung giữ 9. Gộp các yếu tố bị loại vào một dòng 'Đã loại'")
    # framework: trỏ đúng số slide
    nf = nfind
    fw = next((x for x in slides if x["layout"] == "framework"), None)
    if fw:
        first = 5 if ctx_chart else 4
        last = 4 + nf if ctx_chart else 3 + nf
        diag = last + 1
        fw["columns"][0]["go"] = "→ Slide 04"
        fw["columns"][1]["go"] = f"→ Slide {first:02d}–{last:02d}"
        fw["columns"][2]["go"] = f"→ Slide {diag:02d}–{diag + 2:02d}"
    recs = fnd.get("recommendations") or []
    slides.append({"layout": "matrix", "kicker": ["Action", "Prioritization"], "exhibit": "Ma trận tác động và độ dễ của khuyến nghị · đánh giá định tính, thang 0–100",
                   "chart": {"kind": "matrix", "items": [{"id": f"R{i}", "name": TODO, "ease": None, "impact": None,
                                                          "priority": r.get("priority", "P2")} for i, r in enumerate(recs[:5], 1)],
                             "y_label": "Tác động"},
                   "read": {"eyebrow": "Tác động và độ triển khai", "head": TODO, "stat": TODO, "body": TODO},
                   "kpis": [{"v": TODO, "l": TODO}, {"v": TODO, "l": TODO}]})
    slides.append({"layout": "recs", "kicker": ["Action", "Recommendations"],
                   "rows": [{"head": r.get("action", TODO).rstrip(".") + ".", "text": r.get("metric", "") and f"Theo dõi {r['metric'][0].lower() + r['metric'][1:]}",
                             "owner": r.get("owner", ""), "priority": r.get("priority", "P2"), "due": r.get("due", "")}
                            for r in recs[:5]],
                   "bottomline": fnd.get("conclusion", TODO)})
    notes = []
    for n in fnd.get("data_notes") or []:
        t = f"{n.get('title', '')}. {n.get('text', '')}".strip()
        if n.get("bias") in BIAS:
            t = t.rstrip(".") + f". Số liệu: **{BIAS[n['bias']]}**."
        notes.append(t)
    src = (docs.get("context") or {}).get("source", "dữ liệu")
    slides.append({"layout": "appendix", "kicker": ["Appendix", "Data notes"], "title": "Lưu ý dữ liệu và cách tính",
                   "notes": notes or [TODO],
                   "trace": f"**Nguồn {Path(src).name}** → **{(docs.get('context') or {}).get('rows', '?')} dòng sau làm sạch** → "
                            f"**{nice_label(cur.get('label', ''))} so với {nice_label(base.get('label', ''))}** → **analysis/*.json** → "
                            f"**story_arc.json** → **deck**"})
    return {"schema": SCHEMA, "status": "draft", "file_name": file_name, "source": source, "slides": slides}
