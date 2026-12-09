# -*- coding: utf-8 -*-
"""deck_forecast.py — chế độ forecast của deck: đọc forecast/forecast_results.json của kpi-forecast (Buổi 7).

Mạch deck theo webinar dự báo (14 slide): cover · executive summary 4 trụ · phương pháp 4 câu hỏi · Descriptive · 2 slide
Diagnostic · Predictive (fan) · 5 slide Prescriptive (khoảng hụt, kịch bản × vùng thời gian, mức chuẩn bị, kiểm năng lực,
kế hoạch theo vùng) · khuyến nghị · phụ lục. Phần "Nên làm gì?" nào kpi-forecast không làm được (thiếu ô Planning inputs)
thì không có slide, phụ lục ghi lý do. Mọi con số do kpi-forecast tính; file này chỉ định dạng và đặt lên slide.

Bản gốc nằm ở skill executive-deck-html. Skill executive-deck-pptx giữ một bản chép, đừng sửa bản chép.
Chỉ dùng thư viện chuẩn.
"""
import json
import re

import deck_core as dc

KINDS_FC = ("fan", "gap", "prep", "capacity")
LAYOUTS_FC = ("zones", "plan")
ZONES = ("đã chốt", "còn chỉnh", "còn mở")
ZONE_EN = {"đã chốt": "Frozen", "còn chỉnh": "Adjustable", "còn mở": "Open"}
PART_NAMES = {"scenarios": "Kịch bản thấp / giữa / cao", "gap": "Khoảng hụt so với mục tiêu",
              "time_zones": "Vùng thời gian", "preparation": "Mức chuẩn bị", "capacity": "Kiểm năng lực"}
TODO = dc.TODO
TARGET_VN = {"revenue": "Doanh thu", "sales": "Doanh số", "doanh_thu": "Doanh thu", "orders": "Số đơn", "units": "Sản lượng"}
TEXT_FIELDS_FC = {
    "cover": ("brand", "tag", "report_name", "sub", "panel", "stats", "meta"),
    "exec_summary": ("title", "governing", "pillars"),
    "framework": ("columns", "definitions"),
    "insight": ("kicker", "title", "exhibit", "read", "kpis"),
    "zones": ("title", "zones"),
    "plan": ("title", "rows"),
    "recs": ("rows", "bottomline"),
    "appendix": ("notes",),
}
LIMITS_FC = [("zones[].head", 26), ("zones[].text", 130), ("rows[].stream", 24), ("rows[].cells[]", 110),
             ("pillars[].label", 18)]


def is_fc(docs):
    return isinstance(docs.get("forecast"), dict) and docs["forecast"].get("skill") == "kpi-forecast"


def load_docs(paths):
    f = paths["forecast"] / "forecast_results.json"
    try:
        R = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as ex:
        raise dc.DeckError(f"{f} không phải JSON hợp lệ: dòng {ex.lineno}: {ex.msg}")
    miss = [k for k in ("descriptive", "diagnostic", "predictive", "prescriptive") if k not in R]
    if R.get("skill") != "kpi-forecast" or miss:
        raise dc.DeckError(f"{f} không phải file kết quả của kpi-forecast (thiếu {', '.join(miss) or 'skill'}). "
                           "Chạy kpi-forecast đến hết bước finalize.")
    return {"forecast": R}


# ── định dạng ────────────────────────────────────────────────────────────────
def num(v):
    return dc.vn(v, 0) if abs(v) >= 100 else dc.vn(v, 2)


def pct(v, d=2):
    return dc.vn(v, d) + "%"


def spct(v, d=2):
    return dc.sg(v, d) + "%"


def dmy(iso):
    return dc._dmy(str(iso)[:10])


def per_label(p):
    """'10/2026' → 'T10/26' · 'Quý 4/2026' giữ nguyên."""
    m = re.fullmatch(r"(\d{1,2})/(\d{4})", str(p))
    return f"T{int(m.group(1))}/{m.group(2)[2:]}" if m else str(p)


def cap(s):
    s = str(s).strip()
    return s[:1].upper() + s[1:]


def short_item(label):
    """'Hàng nhập khẩu đặt trước 8 tuần' → 'Hàng nhập khẩu'."""
    return cap(re.split(r"\s+(?:đặt|tuyển|chốt|phải|cần)\b", str(label))[0].strip())


def R_of(docs):
    return docs["forecast"]


def tgt_name(R):
    return TARGET_VN.get(str(R.get("target", "")).lower(), str(R.get("target", "Giá trị")))


def unit_short(R):
    u = str(R.get("unit") or "")
    return u.replace(" VND", "").strip() or u


def months_of(R):
    """Kỳ tháng của dự báo: totals.month, hoặc periods khi dự báo theo tháng."""
    P = R["predictive"]
    rows = (P.get("totals") or {}).get("month") or []
    if rows:
        return [{"period": r["period"], "p10": r["p10"], "p50": r["p50"], "p90": r["p90"], "complete": r.get("complete", True)}
                for r in rows]
    if P.get("horizon", {}).get("granularity") == "M":
        return [{"period": f"{d['date'][5:7]}/{d['date'][:4]}", "p10": d["p10"], "p50": d["p50"], "p90": d["p90"], "complete": True}
                for d in P.get("periods") or []]
    return []


def parts_of(R):
    return (R.get("prescriptive") or {}).get("parts") or {}


def date_numbers(docs):
    """Ngày, tháng, năm của mọi ngày trong file kết quả: chữ có '06/10' hay '30/09/2026' thì không bị báo số lạ."""
    out = set()

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            for y, m, d in re.findall(r"(\d{4})-(\d{2})-(\d{2})", o):
                out.update((float(y), float(m), float(d)))
            for m, y in re.findall(r"\b(\d{1,2})/(\d{4})\b", o):
                out.update((float(m), float(y)))
    walk(R_of(docs))
    out.update(float(x) for x in re.findall(r"\d+", str(R_of(docs).get("run_id", ""))))   # mã lần chạy trong trace
    out.add(100.0)   # chi phí ghi "trên 100 đồng doanh thu" theo Planning inputs
    out.update((10.0, 50.0, 90.0))   # tên phân vị: P10, P50, P90, "khoảng 10–90"
    return sorted(out)


# ── chart: khóa forecast.* → payload cho chart_svg ──────────────────────────
def _need(spec, docs):
    ref = spec.get("ref")
    data = dc.resolve(ref, docs) if ref else None
    if data is None:
        raise dc.DeckError(f"chart {spec.get('kind')}: ref '{ref}' không có trong forecast_results.json")
    return ref, data


def fc_line(spec, docs):
    ref, data = _need(spec, docs)
    last = int(spec.get("last", 12))
    if ref == "forecast.descriptive.trend":
        pts = [(r["period"], float(r["value"])) for r in data if r.get("value") is not None]
        main, prev = pts[-last:], (pts[-2 * last:-last] if len(pts) >= 2 * last else None)
        f = num
        names = (spec.get("name", "12 tháng gần nhất"), spec.get("name2", "Cùng kỳ năm trước"))
        hi_default = max(range(len(main)), key=lambda i: main[i][1])
        zero, zero_label = False, "0"
    elif ref == "forecast.diagnostic.growth.yoy":
        pts = [(r["period"], float(r["yoy_pct"])) for r in data if r.get("yoy_pct") is not None]
        main, prev = pts[-last:], None
        f = lambda v: spct(v, 1)
        names = (spec.get("name", ""), "")
        hi_default = max(range(len(main)), key=lambda i: main[i][1])
        zero, zero_label = True, "0%"
    else:
        raise dc.DeckError(f"chart line: ref '{ref}' phải là forecast.descriptive.trend hoặc forecast.diagnostic.growth.yoy")
    labels = [per_label(p) for p, _ in main]
    hl = spec.get("highlight")
    raw = [p for p, _ in main]
    hi = raw.index(hl) if hl in raw else (labels.index(hl) if hl in labels else hi_default)
    vals = [v for _, v in main]
    refv = [v for _, v in prev] if prev else None
    payload = {"labels": labels, "main": vals, "ref": refv, "hi": hi, "main_labels": [f(v) for v in vals],
               "ref_labels": [f(v) for v in refv] if refv else None, "main_name": names[0], "ref_name": names[1] if refv else "",
               "zero_label": zero_label, "zero": zero, "sparse": len(vals) > 8}
    nums = vals + (refv or []) + [round(v, 1) for v in vals]
    return payload, nums


def fc_gun(spec, docs):
    ref, data = _need(spec, docs)
    if not ref.startswith("forecast.diagnostic.calendar_effects"):
        raise dc.DeckError(f"chart gun: ref '{ref}' phải là forecast.diagnostic.calendar_effects")
    ren = spec.get("rename") or {}
    cols, nums = [], []
    for e in data:
        name = re.sub(r"\s*\(.*\)\s*$", "", e["group"])
        v = float(e["effect"]) * 100
        unit = "năm" if "Tết" in e["group"] else "lần"
        cols.append({"key": name, "name": ren.get(name, name), "v": v, "lab": dc.sg(v, 0) + "%",
                     "sub": f"{e['count']} {unit}" + ("" if e.get("clear") else " · chưa rõ"), "hot": False, "clear": e.get("clear")})
        nums += [v, round(v), float(e["count"])]
    hl = spec.get("highlight")
    hl = [hl] if isinstance(hl, str) else (hl or [])
    if not hl:
        clear = [c for c in cols if c["clear"]] or cols
        hl = [max(clear, key=lambda c: abs(c["v"]))["key"]] if clear else []
    for c in cols:
        c["hot"] = c["key"] in hl or c["name"] in hl
    cols.sort(key=lambda c: -c["v"])
    return {"cols": cols}, nums


def fan_payload(spec, docs):
    R = R_of(docs)
    tr = R["descriptive"].get("trend") or []
    na = int(spec.get("actual", 6))
    act = [r for r in tr if r.get("value") is not None][-na:]
    fm = months_of(R)
    if not act or not fm:
        raise dc.DeckError("chart fan: cần descriptive.trend và dự báo theo tháng trong forecast_results.json")
    p50 = [m["p50"] for m in fm]
    hl = spec.get("highlight")
    per = [m["period"] for m in fm]
    hi = per.index(hl) if hl in per else max(range(len(p50)), key=lambda i: p50[i])
    labels = [per_label(r["period"]) for r in act] + [per_label(m["period"]) + ("" if m["complete"] else "*") for m in fm]
    part = any(not m["complete"] for m in fm)
    payload = {"labels": labels, "actual": [float(r["value"]) for r in act], "p10": [m["p10"] for m in fm], "p50": p50,
               "p90": [m["p90"] for m in fm], "hi": hi, "act_labels": [num(r["value"]) for r in act],
               "p50_labels": [num(v) for v in p50], "p10_last": num(fm[-1]["p10"]), "p90_last": num(fm[-1]["p90"]),
               "today": "MỐC DỮ LIỆU " + dmy(R["data_cutoff"]),
               "note": "* tháng chỉ nằm một phần trong kỳ dự báo" if part else ""}
    nums = payload["actual"] + payload["p10"] + p50 + payload["p90"]
    return payload, nums


def gap_payload(spec, docs):
    ref, data = _need(spec, docs)
    tg = data.get("targets") or []
    if not tg:
        raise dc.DeckError("chart gap: forecast_results.json không có mục tiêu nào trong kỳ dự báo")
    rows, nums, vals = [], [], []
    for t in tg[:3]:
        prob = float(t.get("prob_reach") or 0) * 100
        rows.append({"name": t["label"], "p10": t["p10"], "p50": t["p50"], "p90": t["p90"], "target": t["target"], "gap": t["gap"],
                     "p10_label": "P10 " + num(t["p10"]), "p50_label": "P50 " + num(t["p50"]), "p90_label": "P90 " + num(t["p90"]),
                     "target_label": "Mục tiêu " + num(t["target"]),
                     "gap_label": f"{'Hụt' if t['gap'] < 0 else 'Vượt'} {num(abs(t['gap']))} · {spct(t['gap_pct'])}",
                     "prob_label": f"Xác suất đạt {pct(prob, 0)}"})
        vals += [t["p10"], t["p90"], t["target"]]
        nums += [t["p10"], t["p50"], t["p90"], t["target"], t["gap"], abs(t["gap"]), t["gap_pct"], prob]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * .08 or 1
    return {"rows": rows, "lo": lo - pad, "hi": hi + pad}, nums


def prep_payload(spec, docs):
    ref, data = _need(spec, docs)
    groups = data.get("groups") or []
    if not groups:
        raise dc.DeckError("chart prep: forecast_results.json không có nhóm chi phí nào trong preparation")
    scen = {m["period"]: m for m in (parts_of(R_of(docs)).get("scenarios") or {}).get("months") or []}
    first = groups[0]["months"]
    cols, nums, vals = [], [], []
    for i, m in enumerate(first):
        sc = scen.get(m["period"])
        lv = []
        for g in groups[:3]:
            gm = next((x for x in g["months"] if x["period"] == m["period"]), None)
            if gm:
                lv.append({"v": gm["level"], "lab": num(gm["level"]), "pct": gm["vs_p50_pct"], "pct_lab": spct(gm["vs_p50_pct"], 1)})
                nums += [gm["level"], gm["vs_p50"], gm["vs_p50_pct"]]
                vals.append(gm["level"])
        cols.append({"label": per_label(m["period"]) + ("" if m.get("complete", True) else "*"), "period": m["period"],
                     "p50": m["p50"], "low": sc["low"] if sc else None, "high": sc["high"] if sc else None, "levels": lv})
        vals += [m["p50"]] + ([sc["low"], sc["high"]] if sc else [])
        nums.append(m["p50"])
    hl = spec.get("highlight")
    per = [c["period"] for c in cols]
    hi = per.index(hl) if hl in per else max(range(len(cols)), key=lambda i: cols[i]["levels"][0]["v"] if cols[i]["levels"] else 0)
    lo, top = min(vals), max(vals)
    pad = (top - lo) * .06 or 1
    names = [f"{cap(g['label'])} · P{g['quantile']}" for g in groups[:3]]
    for g in groups:
        nums += [g["critical_ratio"], g["quantile"], g["cost_under"], g["cost_over"]]
    return {"cols": cols, "groups": names, "hi": hi, "vlo": lo - pad, "vhi": top + pad}, nums


def capacity_payload(spec, docs):
    ref, data = _need(spec, docs)
    lim = float(data["limit"])
    unit = data.get("unit") or ""
    over = sorted(data.get("over_p90") or [], key=lambda r: -r["p90"])[:5]
    rows_src = over or ([data["peak"]] if data.get("peak") else [])
    if not rows_src:
        raise dc.DeckError("chart capacity: forecast_results.json không có ngày cao nhất (peak) trong capacity")
    rows, nums = [], [lim]
    for r in rows_src:
        rows.append({"name": dmy(r["date"])[:5], "sub": r.get("day_type", ""), "p50": r["p50"], "p90": r["p90"],
                     "p50_label": "P50 " + num(r["p50"]), "p90_label": "P90 " + num(r["p90"]),
                     "over50": r["p50"] > lim, "over90": r["p90"] > lim,
                     "room_label": f"còn trống {num(lim - r['p90'])}" if lim > r["p90"] else ""})
        nums += [r["p50"], r["p90"], lim - r["p90"], (lim - r["p90"]) / lim * 100]
    n90 = len(data.get("over_p90") or [])
    if n90:
        note, col = f"{n90} ngày P90 vượt năng lực {num(lim)} {unit}", "accent"
    else:
        pk = rows_src[0]
        note = f"Ngày cao nhất còn trống {num(lim - pk['p90'])} {unit} ({pct((lim - pk['p90']) / lim * 100)}) ở P90"
        col = "improve"
    vmax = max([lim] + [r["p90"] for r in rows_src]) * 1.12
    return {"rows": rows, "limit": lim, "vmax": vmax, "limit_label": f"Năng lực {num(lim)} {unit}/{data.get('per', 'ngày')}",
            "note": note, "note_color": col}, nums + [float(n90)]


def chart_payload(spec, docs):
    kind = spec.get("kind")
    if kind == "line":
        return fc_line(spec, docs)
    if kind == "gun":
        return fc_gun(spec, docs)
    if kind == "fan":
        return fan_payload(spec, docs)
    if kind == "gap":
        return gap_payload(spec, docs)
    if kind == "prep":
        p, n = prep_payload(spec, docs)
        return p, n
    if kind == "capacity":
        return capacity_payload(spec, docs)
    raise dc.DeckError(f"chart kind '{kind}' không dùng được với forecast_results.json "
                       f"(line, gun, {', '.join(KINDS_FC)})")


# ── bảng của slide zones và plan ─────────────────────────────────────────────
def zone_groups(R):
    """[(zone, [period, ...])] theo thứ tự đã chốt → còn chỉnh → còn mở, chỉ vùng có tháng."""
    tz = parts_of(R).get("time_zones") or {}
    per = [(p["period"], p["zone"]) for p in tz.get("periods") or []]
    return [(z, [p for p, zz in per if zz == z]) for z in ZONES if any(zz == z for _, zz in per)]


def span_txt(periods):
    if not periods:
        return ""
    return periods[0] if len(periods) == 1 else f"{periods[0]}–{periods[-1]}"


def table(docs):
    R = R_of(docs)
    parts = parts_of(R)
    sc = parts.get("scenarios") or {}
    tz = parts.get("time_zones") or {}
    months = sc.get("months") or [{"period": m["period"], "low": m["p10"], "mid": m["p50"], "high": m["p90"],
                                    "complete": m["complete"]} for m in months_of(R)]
    zone_of = {p["period"]: p["zone"] for p in tz.get("periods") or []}
    dl = {}
    for it in tz.get("items") or []:
        nd = it.get("next_deadline") or {}
        if nd.get("period"):
            dl.setdefault(nd["period"], []).append(f"{short_item(it['label'])} · chốt trước {dmy(nd['decide_by'])[:5]}")
    cols = [{"period": m["period"], "label": per_label(m["period"]) + ("" if m.get("complete", True) else "*"),
             "zone": zone_of.get(m["period"], ""), "high": num(m["high"]), "mid": num(m["mid"]), "low": num(m["low"]),
             "deadlines": dl.get(m["period"], [])} for m in months]
    groups = zone_groups(R)
    plan_cols = [{"zone": z, "label": ZONE_EN[z], "span": span_txt([per_label(p) for p in ps])} for z, ps in groups]
    return {"cols": cols, "plan_cols": plan_cols, "unit": R.get("unit") or ""}


# ── dựng khung story_arc_forecast.json ──────────────────────────────────────
def _insight(kicker, title, exhibit, chart, eyebrow, stat, kpis, head=TODO, body=TODO):
    return {"layout": "insight", "kicker": kicker, "title": title, "exhibit": exhibit, "chart": chart,
            "read": {"eyebrow": eyebrow, "head": head, "stat": stat, "body": body}, "kpis": kpis}


def scaffold(docs):
    R = R_of(docs)
    D, G, P, X = R["descriptive"], R["diagnostic"], R["predictive"], R["prescriptive"]
    parts = parts_of(R)
    proj = R.get("project") or "project"
    unit, us = R.get("unit") or "", unit_short(R)
    ut = f" · {unit}" if unit else ""   # kpi-forecast có thể để unit = null
    tname = tgt_name(R)
    cut = dmy(R["data_cutoff"])
    hz = P["horizon"]
    if hz.get("granularity") == "M":   # kỳ tháng: ngày cuối là ngày đầu tháng cuối, ghi theo tháng cho khỏi hiểu nhầm
        hz_txt = f"{hz['start'][5:7]}/{hz['start'][:4]}–{hz['end'][5:7]}/{hz['end'][:4]}"
    else:
        hz_txt = f"{dmy(hz['start'])}–{dmy(hz['end'])}"
    fm = months_of(R)
    metric, score, win = P["primary_metric"], P["score"], P["winner"]
    gap_t = ((parts.get("gap") or {}).get("targets") or [])
    g0 = gap_t[0] if gap_t else None
    source = f"Nguồn: {proj} · dữ liệu tới {cut} · dự báo {win} {hz_txt}{ut}"
    slides = []
    # 01 cover
    panel = {"icon": "trending-up", "badge": "FORECAST", "badge_right": f"{len(fm)} THÁNG" if fm else "",
             "caption": "Dự báo giữa P50",
             "rows": [{"label": f"Tháng {m['period']}", "value": num(m["p50"])} for m in fm[:3]],
             "cta": (f"{g0['label']} {spct(g0['gap_pct'])}" if g0 else f"{metric} {pct(score)}")}
    stat2 = ({"label": f"Khoảng hụt {g0['label']}", "value": spct(g0["gap_pct"]),
              "side": f"P50 {num(g0['p50'])}\nMục tiêu {num(g0['target'])}",
              "note": f"xác suất đạt {pct(float(g0.get('prob_reach') or 0) * 100, 0)}"} if g0 else
             {"label": "Tổng kỳ dự báo · P50", "value": num(P["horizon_total"]["p50"]),
              "note": f"P10–P90 {num(P['horizon_total']['p10'])}–{num(P['horizon_total']['p90'])}"})
    aud = str(X.get("audience") or "").rstrip(".")
    slides.append({"layout": "cover", "brand": f"{TODO} tên đơn vị · ngành", "tag": f"Forecast · {per_label(fm[0]['period'])}–"
                   f"{per_label(fm[-1]['period'])}" if fm else "Forecast",
                   "report_name": f"{TODO} 2 dòng, cách bằng \\n, cụm nhấn trong ==...==", "sub": f"{TODO} một câu có số",
                   "panel": panel,
                   "stats": [{"icon": "chart-column", "label": f"Sai số {metric} đoạn kiểm tra", "value": pct(score),
                              "note": f"{win} · tham chiếu {pct(P['baseline_score'])}"}, stat2],
                   "meta": [{"label": "Prepared by", "value": f"{TODO} lấy từ CLAUDE.md hoặc hỏi"},
                            {"label": "Presented to", "value": aud if aud and len(aud) <= 46 else f"{TODO} rút gọn: {aud or 'hỏi'}"},
                            {"label": "Data cutoff", "value": cut},
                            {"label": "Horizon", "value": hz_txt}]})
    # 02 exec summary
    ch = G.get("growth", {}).get("change") or {}
    q0 = ((P.get("totals") or {}).get("quarter") or [None])[0]
    gov = (f"{tname} 12 tháng gần nhất đạt {num(D['last_12']['total'])} {us}, {spct(D['change_pct'])} so với 12 tháng trước. "
           f"{win} dự báo kỳ {hz_txt} với {metric} {pct(score)} trên đoạn kiểm tra. {TODO} câu về việc cần làm.")
    pillars = [
        {"label": "01 · Descriptive", "role": "good" if D["change_pct"] >= 0 else "bad", "head": TODO, "text": TODO,
         "value": spct(D["change_pct"]), "value_label": "12 tháng gần nhất"},
        {"label": "02 · Diagnostic", "role": "bad" if ch and ch.get("after_pct", 0) < ch.get("before_pct", 0) else "good",
         "head": TODO, "text": TODO, "value": pct(ch["after_pct"]) if ch else pct(G["growth"].get("trend_now_pct") or 0),
         "value_label": "Tăng trưởng mỗi năm hiện tại"},
        {"label": "03 · Predictive", "role": "good" if P.get("beats_baseline") else "bad", "head": TODO, "text": TODO,
         "value": pct(score), "value_label": f"{metric} {win}"},
        {"label": "04 · Prescriptive", "role": "act", "head": TODO, "text": TODO,
         "value": spct(g0["gap_pct"]) if g0 else str(len(parts)),
         "value_label": f"So với mục tiêu {g0['label']}" if g0 else "phần có số"}]
    slides.append({"layout": "exec_summary", "kicker": ["Executive summary", "Answer first"],
                   "title": f"{TODO} câu trả lời ngắn có số, đúng một ==cụm nhấn==", "governing": gov, "pillars": pillars})
    slides.append({"layout": "framework", "kicker": ["Approach", "Bốn câu hỏi phân tích"],
                   "columns": [{"head": "Chuyện gì đã xảy ra?", "text": f"Tổng 12 tháng gần nhất so với 12 tháng trước, theo tháng.", "go": ""},
                               {"head": "Vì sao?", "text": "Hiệu ứng lịch Việt Nam, tốc độ tăng trưởng, kỳ bất thường.", "go": ""},
                               {"head": "Sắp tới thế nào?", "text": f"So {len(P.get('models') or [])} model với mốc {P['baseline_model']}, "
                                                                   f"dự báo kèm khoảng 10–90.", "go": ""},
                               {"head": "Nên làm gì?", "text": "Khoảng hụt, kịch bản, vùng thời gian, mức chuẩn bị, năng lực.", "go": ""}],
                   "definitions_label": "Phạm vi và giả định",
                   "definitions": [
                       {"head": "Mốc dữ liệu", "text": f"Có số thật đến hết {cut}."},
                       {"head": "Kỳ dự báo", "text": f"{hz_txt}, {hz.get('periods', '')} kỳ "
                                                     f"{ {'D': 'ngày', 'W': 'tuần', 'M': 'tháng', 'Q': 'quý'}.get(hz.get('granularity'), '')}."},
                       {"head": "Mục tiêu", "text": ("Theo Planning inputs: " + ", ".join(f"{t['label']} {num(t['target'])}" for t in gap_t) + f" {us}."
                                                     if gap_t else "Chưa có trong Planning inputs.")},
                       {"head": "Khoảng dự báo", "text": "Khoảng 10–90: dự kiến 8 trên 10 kỳ thực tế nằm trong khoảng."}]})
    idx = {}
    # 04 descriptive
    idx["desc"] = len(slides) + 1
    pk = D.get("peak") or {}
    slides.append(_insight(["Descriptive", "What happened"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                           f"{tname} theo tháng, 12 tháng gần nhất so với 12 tháng trước{ut}",
                           {"kind": "line", "ref": "forecast.descriptive.trend", "last": 12},
                           "12 tháng so với 12 tháng trước",
                           f"{num(D['last_12']['total'])} · {num(D['previous_12']['total'])} · {spct(D['change_pct'])}",
                           [{"v": spct(D["change_pct"]), "l": "12 tháng so với trước"},
                            {"v": num(pk.get("value", 0)), "l": f"Cao nhất {pk.get('period', '')}"}]))
    # 05–06 diagnostic
    idx["diag0"] = len(slides) + 1
    ce = G.get("calendar_effects") or []
    if ce:
        pos = max(ce, key=lambda e: e["effect"])
        neg = min(ce, key=lambda e: e["effect"])
        nm = lambda e: re.sub(r"\s*\(.*\)\s*$", "", e["group"])
        slides.append(_insight(["Diagnostic", "Calendar effects"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                               "Hiệu ứng lịch Việt Nam so với mức nền (trung vị trượt 29 ngày) · %",
                               {"kind": "gun", "ref": "forecast.diagnostic.calendar_effects",
                                "rename": {"Ngày lễ dương lịch": "Lễ dương lịch"}},
                               "Lịch Việt Nam", f"{sum(1 for e in ce if e.get('clear'))} HIỆU ỨNG RÕ · {len(ce)} NHÓM NGÀY",
                               [{"v": dc.sg(pos["effect"] * 100, 0) + "%", "l": nm(pos)},
                                {"v": dc.sg(neg["effect"] * 100, 0) + "%", "l": nm(neg)}]))
    gr = G.get("growth") or {}
    if gr.get("yoy"):
        kp = ([{"v": pct(ch["before_pct"], 1), "l": f"Mỗi năm, trước {ch['from']}"},
               {"v": pct(ch["after_pct"], 1), "l": f"Mỗi năm, từ {ch['from']}"}] if ch else
              [{"v": pct(gr.get("trend_now_pct") or 0, 1), "l": "Tăng trưởng mỗi năm"}, {"v": spct(D["change_pct"]), "l": "12 tháng so với trước"}])
        slides.append(_insight(["Diagnostic", "Growth"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                               "Tăng trưởng so với cùng tháng năm trước, 12 tháng gần nhất · %",
                               {"kind": "line", "ref": "forecast.diagnostic.growth.yoy", "last": 12},
                               "Tốc độ tăng trưởng",
                               (f"TỪ {ch['from']}: {pct(ch['before_pct'], 1)} → {pct(ch['after_pct'], 1)} MỖI NĂM" if ch else
                                f"HIỆN TẠI {pct(gr.get('trend_now_pct') or 0, 1)} MỖI NĂM"), kp))
    # predictive
    idx["pred"] = len(slides) + 1
    slides.append(_insight(["Predictive", "Forecast"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                           f"{tname} theo tháng: thực tế và dự báo {win}, khoảng 10–90{ut}",
                           {"kind": "fan", "ref": "forecast.predictive", "actual": 6},
                           f"{win} · độ tin cậy {P.get('confidence', '')}",
                           f"{metric} {pct(score)} · THAM CHIẾU {pct(P['baseline_score'])}",
                           [{"v": num(q0["p50"]) if q0 else num(P["horizon_total"]["p50"]),
                             "l": f"Dự báo {q0['period']}" if q0 else "Tổng kỳ dự báo"},
                            {"v": pct(score), "l": f"{metric} {win}"}]))
    # prescriptive
    idx["pres0"] = len(slides) + 1
    if parts.get("gap") and gap_t:
        kp = [{"v": spct(t["gap_pct"]), "l": f"{'Hụt' if t['gap'] < 0 else 'Vượt'} {t['label']}"} for t in gap_t[:2]]
        if len(kp) < 2:
            kp.append({"v": pct(float(gap_t[0].get("prob_reach") or 0) * 100, 0), "l": "Xác suất đạt mục tiêu"})
        slides.append(_insight(["Prescriptive", "Gap to target"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                               f"Dự báo so với mục tiêu: P50, khoảng 10–90 và mục tiêu{ut}",
                               {"kind": "gap", "ref": "forecast.prescriptive.parts.gap"}, "Khoảng hụt",
                               " · ".join(f"{t['label']} {spct(t['gap_pct'])}" for t in gap_t[:2]).upper(), kp))
    if parts.get("scenarios"):
        zs = [{"zone": z, "head": span_txt(ps), "text": TODO} for z, ps in zone_groups(R)] if parts.get("time_zones") else []
        slides.append({"layout": "zones", "kicker": ["Prescriptive", "Scenarios & time zones"],
                       "title": f"{TODO} kết luận có số, một ==cụm nhấn==", "zones": zs})
    prep = parts.get("preparation") or {}
    if prep.get("groups"):
        gs = prep["groups"]
        kp = [{"v": f"P{g['quantile']}", "l": cap(g["label"])} for g in gs[:2]]
        if len(kp) < 2:
            kp.append({"v": dc.vn(gs[0]["critical_ratio"], 2), "l": "Tỷ lệ tới hạn"})
        slides.append(_insight(["Prescriptive", "Preparation level"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                               f"Mức chuẩn bị theo tỷ lệ tới hạn so với dự báo giữa, theo tháng{ut}",
                               {"kind": "prep", "ref": "forecast.prescriptive.parts.preparation"}, "Tỷ lệ tới hạn",
                               ("TỶ LỆ TỚI HẠN " + " · ".join(f"{dc.vn(g['critical_ratio'], 2)}" for g in gs[:3])), kp))
    capd = parts.get("capacity") or {}
    if capd.get("limit") is not None:
        pkc = capd.get("peak") or {}
        slides.append(_insight(["Prescriptive", "Capacity check"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                               f"Ngày cao nhất theo {capd.get('unit', '')}: P50, P90 so với năng lực {num(capd['limit'])} "
                               f"{capd.get('unit', '')}/{capd.get('per', 'ngày')}",
                               {"kind": "capacity", "ref": "forecast.prescriptive.parts.capacity"}, "Năng lực tối đa",
                               f"{len(capd.get('over_p90') or [])} NGÀY P90 VƯỢT · {len(capd.get('over_p50') or [])} NGÀY P50 VƯỢT",
                               [{"v": str(len(capd.get("over_p90") or [])), "l": "Ngày P90 vượt năng lực"},
                                {"v": num(pkc.get("p90", 0)), "l": f"P90 ngày {dmy(pkc['date'])[:5]}" if pkc.get("date") else "P90"}]))
    if parts.get("time_zones"):
        ncol = len(zone_groups(R))
        slides.append({"layout": "plan", "kicker": ["Action", "Plan by time zone"],
                       "title": f"{TODO} kết luận có số, một ==cụm nhấn==",
                       "rows": [{"stream": TODO, "owner": TODO, "cells": [TODO] * ncol} for _ in range(3)]})
    idx["recs"] = len(slides) + 1
    slides.append({"layout": "recs", "kicker": ["Action", "Recommendations"],
                   "rows": [{"head": f"{TODO} câu hành động.", "text": TODO, "owner": TODO, "priority": "P1", "due": TODO}
                            for _ in range(4)],
                   "bottomline": f"{TODO} một câu có số, so giữ nguyên với làm theo khuyến nghị"})
    slides.append({"layout": "appendix", "kicker": ["Appendix", "Model & data notes"], "title": "Lưu ý mô hình và dữ liệu",
                   "notes": notes(R),
                   "trace": f"**{proj}/data** → **kpi-forecast {R.get('run_id', '')}** ({win}) → "
                            f"**forecast/forecast_results.json** → **story_arc_forecast.json** → **deck**"})
    fw = slides[2]
    last_diag = idx["pred"] - 1
    fw["columns"][0]["go"] = f"→ Slide {idx['desc']:02d}"
    fw["columns"][1]["go"] = (f"→ Slide {idx['diag0']:02d}" + (f"–{last_diag:02d}" if last_diag > idx["diag0"] else "")
                              if last_diag >= idx["diag0"] else "")
    fw["columns"][2]["go"] = f"→ Slide {idx['pred']:02d}"
    fw["columns"][3]["go"] = (f"→ Slide {idx['pres0']:02d}–{idx['recs']:02d}" if idx["recs"] > idx["pres0"] else
                              f"→ Slide {idx['recs']:02d}")
    return {"schema": dc.SCHEMA, "input": "forecast", "status": "draft", "file_name": f"{proj}_forecast-deck",
            "source": source[:110], "slides": slides}


def notes(R):
    P, G, X = R["predictive"], R["diagnostic"], R["prescriptive"]
    conf = {"cao": "độ tin cậy cao", "vừa": "độ tin cậy vừa", "thấp": "độ tin cậy thấp"}.get(P.get("confidence"), "độ tin cậy thấp")
    out = [f"{P['winner']} thắng trên đoạn kiểm tra: {P['primary_metric']} {pct(P['score'])}, mốc {P['baseline_model']} "
           f"{pct(P['baseline_score'])}. Số liệu: **{conf}**."]
    nt = P.get("near_tie") or {}
    if nt.get("is_near_tie"):
        out.append(f"{P['winner']} và {nt.get('second')} gần hoà (cách {pct(nt.get('gap_rel_pct') or 0)} tương đối): thứ hạng có thể "
                   f"đảo ở kỳ khác. Số liệu: **cả hai chiều**.")
    if P.get("interval_note"):
        out.append(str(P["interval_note"]).rstrip(".") + ". Số liệu: **cả hai chiều**.")
    ex = G.get("excluded_cols") or []
    if ex:
        out.append("Cột chỉ biết sau không dùng làm biến: " + ", ".join(e["col"] for e in ex) + ". Số liệu: **không lệch**.")
    fx = G.get("data_fixes") or []
    if fx:
        out.append(" ".join(str(f.get("note", "")).rstrip(".") + "." for f in fx) + " Số liệu: **không lệch**.")
    un = ((X.get("parts") or {}).get("time_zones") or {}).get("unparsed") or []
    if un:
        out.append("Mốc chốt chưa đọc được nên không xếp vùng: " + "; ".join(un).replace(";", ",") + ". Số liệu: **không lệch**.")
    um = P.get("unavailable_models") or []
    if um:
        out.append("Model không chạy: " + ", ".join(f"{m.get('model_name')} ({m.get('reason')})" for m in um) + ". Số liệu: **không lệch**.")
    # phần bị bỏ luôn lên phụ lục (lint_fc kiểm), nên không bị cắt: quá 2 phần thì gộp một dòng
    sk = [(s.get("name", s.get("part")), ", ".join((s.get("missing") or []) + (s.get("problems") or [])))
          for s in X.get("skipped") or []]
    if len(sk) > 2:
        skip = ["Bỏ " + str(len(sk)) + " phần vì thiếu ô trong Planning inputs: " + ", ".join(f"{n} (thiếu {m})" for n, m in sk)
                + ". Số liệu: **không lệch**."]
    else:
        skip = [f"Bỏ phần {n}: thiếu {m} trong Planning inputs. Số liệu: **không lệch**." for n, m in sk]
    out = out[:7 - len(skip)] + skip
    return [re.sub(r";", ",", t) for t in out]


# ── bảng số cho người viết chữ ───────────────────────────────────────────────
def facts(story, docs):
    R = R_of(docs)
    D, G, P, X = R["descriptive"], R["diagnostic"], R["predictive"], R["prescriptive"]
    parts = parts_of(R)
    u = R.get("unit") or ""
    L = ["## Bảng số (đã định dạng kiểu Việt, chép thẳng vào chữ)", "",
         f"Project {R.get('project')} · lần chạy {R.get('run_id')} · dữ liệu tới {dmy(R['data_cutoff'])} · cột dự báo "
         f"`{R.get('target')}` ({u}) · mức {P['horizon'].get('granularity')}", "",
         "Descriptive:",
         f"- 12 tháng gần nhất {num(D['last_12']['total'])} · 12 tháng trước {num(D['previous_12']['total'])} · {spct(D['change_pct'])}",
         f"- Cao nhất {D['peak']['period']} {num(D['peak']['value'])} · thấp nhất {D['trough']['period']} {num(D['trough']['value'])}",
         "- Theo tháng: " + " · ".join(f"{per_label(t['period'])} {num(t['value'])}" + (f" ({spct(t['yoy_pct'], 1)})" if t.get('yoy_pct') is not None else "")
                                      for t in (D.get("trend") or [])[-12:]),
         "", "Diagnostic:"]
    for e in G.get("calendar_effects") or []:
        L.append(f"- {e['group']}: {dc.sg(e['effect'] * 100, 0)}% · {e['count']} lần · {'rõ' if e.get('clear') else 'chưa rõ'}")
    ch = (G.get("growth") or {}).get("change")
    if ch:
        L.append(f"- Tăng trưởng mỗi năm đổi từ {ch['from']}: {pct(ch['before_pct'], 1)} → {pct(ch['after_pct'], 1)}")
    for a in G.get("anomalies") or []:
        L.append(f"- Bất thường {dmy(a['start'])}–{dmy(a['end'])} ({a['days']} ngày): {a.get('kind')}, gấp {dc.vn(a['ratio'], 2)} lần 28 ngày trước · {a.get('source')}")
    for e in G.get("excluded_cols") or []:
        L.append(f"- Cột không dùng: {e['col']} ({e.get('reason')})")
    L += ["", "Predictive:",
          f"- Thắng {P['winner']} · {P['primary_metric']} {pct(P['score'])} · mốc {P['baseline_model']} {pct(P['baseline_score'])} · "
          f"giảm {dc.vn(P['improvement_pp'])} điểm % ({pct(P['improvement_rel_pct'])}) · tin cậy {P.get('confidence')}",
          "- Xếp hạng: " + " · ".join(f"{m['rank']}. {m['model']} {pct(m['score'])}" for m in P.get("models") or [])]
    for m in months_of(R):
        L.append(f"- {m['period']}: P10 {num(m['p10'])} · P50 {num(m['p50'])} · P90 {num(m['p90'])}" + ("" if m["complete"] else " · chưa trọn"))
    for q in (P.get("totals") or {}).get("quarter") or []:
        L.append(f"- {q['period']}: P10 {num(q['p10'])} · P50 {num(q['p50'])} · P90 {num(q['p90'])}" + ("" if q.get("complete", True) else " · chưa trọn"))
    ht = P.get("horizon_total") or {}
    if ht:
        L.append(f"- Cả kỳ {ht['period']}: P10 {num(ht['p10'])} · P50 {num(ht['p50'])} · P90 {num(ht['p90'])}")
    L += ["", f"Prescriptive · quyết định: {X.get('decision') or 'chưa có'}"]
    for t in (parts.get("gap") or {}).get("targets") or []:
        L.append(f"- Mục tiêu {t['label']} {num(t['target'])}: P50 {num(t['p50'])} · khoảng hụt {num(t['gap'])} ({spct(t['gap_pct'])}) · "
                 f"xác suất đạt {pct(float(t.get('prob_reach') or 0) * 100, 0)}")
    tz = parts.get("time_zones") or {}
    if tz:
        L.append("- Vùng: " + " · ".join(f"{p['period']} {p['zone']}" for p in tz.get("periods") or []))
        for it in tz.get("items") or []:
            nd = it.get("next_deadline") or {}
            L.append(f"- {cap(it['label'])}: kỳ mở đầu tiên {it.get('first_open_period')}" + (f", chốt cho {nd['period']} trước {dmy(nd['decide_by'])}" if nd else ""))
    for g in (parts.get("preparation") or {}).get("groups") or []:
        L.append(f"- {cap(g['label'])}: tỷ lệ tới hạn {dc.vn(g['critical_ratio'], 2)} (P{g['quantile']}) · " +
                 " · ".join(f"{m['period']} {num(m['level'])} ({spct(m['vs_p50_pct'])} so với P50)" for m in g["months"]))
    capd = parts.get("capacity") or {}
    if capd:
        pk = capd.get("peak") or {}
        L.append(f"- Năng lực {num(capd['limit'])} {capd.get('unit')}/{capd.get('per')}: ngày P90 vượt {len(capd.get('over_p90') or [])}, "
                 f"P50 vượt {len(capd.get('over_p50') or [])} · cao nhất {dmy(pk.get('date', ''))} ({pk.get('day_type')}) P50 {num(pk.get('p50', 0))} · P90 {num(pk.get('p90', 0))}")
    for s in X.get("skipped") or []:
        L.append(f"- Bỏ phần {s.get('name')}: thiếu {', '.join((s.get('missing') or []) + (s.get('problems') or []))}")
    for i, s in enumerate(story.get("slides") or [], 1):
        chs = s.get("chart")
        if not chs:
            continue
        try:
            p, _ = chart_payload(chs, docs)
        except Exception as ex:   # chart chưa đủ tùy chọn: check sẽ báo
            L.append(f"\nSlide {i:02d} · {chs.get('kind')}: chưa đọc được ({ex})")
            continue
        L.append(f"\nSlide {i:02d} · {chs['kind']} ← {chs.get('ref')}")
        if chs["kind"] == "line":
            L.append("  " + " · ".join(f"{a} {b}" for a, b in zip(p["labels"], p["main_labels"])))
        elif chs["kind"] == "gun":
            L.append("  " + " · ".join(f"{c['name']} {c['lab']}" + (" [nhấn]" if c.get("hot") else "") for c in p["cols"]))
        elif chs["kind"] == "capacity":
            L.append("  " + p["note"])
    return "\n".join(L)


# ── kiểm riêng của deck dự báo ──────────────────────────────────────────────
NEED = {"gap": ("chart", "gap"), "scenarios": ("layout", "zones"), "time_zones": ("layout", "plan"),
        "preparation": ("chart", "prep"), "capacity": ("chart", "capacity")}


def lint_fc(story, docs):
    errors, warnings = [], []
    if story.get("input") != "forecast":
        errors.append("story_arc_forecast.json thiếu \"input\": \"forecast\" (dựng lại bằng deck.py scaffold --source forecast)")
    slides = story.get("slides") or []
    R = R_of(docs)
    parts = parts_of(R)
    kinds = {(s.get("chart") or {}).get("kind") for s in slides}
    lays = {s.get("layout") for s in slides}
    if "fan" not in kinds:
        errors.append("thiếu slide Predictive có chart 'fan' (dự báo kèm khoảng 10–90)")
    for part, (what, val) in NEED.items():
        if part in parts and val not in (kinds if what == "chart" else lays):
            errors.append(f"phần '{PART_NAMES[part]}' có số trong forecast_results.json nhưng chưa có slide ({what} '{val}')")
    tz = parts.get("time_zones")
    for i, s in enumerate(slides, 1):
        p = f"slide {i:02d}"
        lay = s.get("layout")
        if lay == "zones":
            zs = s.get("zones") or []
            want = [z for z, _ in zone_groups(R)] if tz else []
            if [z.get("zone") for z in zs] != want:
                errors.append(f"{p}: zones cần đúng {len(want)} thẻ theo thứ tự {' → '.join(want) or '(không có vùng)'}")
        if lay == "plan":
            rows = s.get("rows") or []
            ncol = len(zone_groups(R))
            if not 1 <= len(rows) <= 5:
                errors.append(f"{p}: plan cần 1 đến 5 dòng (đang có {len(rows)})")
            for j, r in enumerate(rows):
                if len(r.get("cells") or []) != ncol:
                    errors.append(f"{p}: rows[{j}].cells cần {ncol} ô, mỗi ô cho một vùng thời gian")
                if not r.get("owner"):
                    warnings.append(f"{p}: rows[{j}] chưa có bộ phận (owner)")
        for key, lim in LIMITS_FC:
            for v in dc._get(s, key):
                if len(dc.plain(v)) > lim:
                    errors.append(f"{p}: {key} {len(dc.plain(v))} ký tự, tối đa {lim}, sẽ tràn khung: {dc.plain(v)[:50]}")
    appx = " ".join(dc.plain(n) for s in slides if s.get("layout") == "appendix" for n in s.get("notes") or [])
    for sk in (R.get("prescriptive") or {}).get("skipped") or []:
        if str(sk.get("name", "")).split(" (")[0].split(":")[0].lower() not in appx.lower():
            warnings.append(f"phụ lục chưa ghi phần bị bỏ '{sk.get('name')}' và ô còn thiếu")
    return errors, warnings
