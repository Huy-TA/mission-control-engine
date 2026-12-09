# -*- coding: utf-8 -*-
"""deck_estimation.py — chế độ estimation của deck: đọc estimation/estimation_results.json của value-estimation (Buổi 8).

Mạch deck (tối đa 14 slide): cover · executive summary 4 trụ · phương pháp 4 câu hỏi · 2 Descriptive (cách đang làm theo
tháng, theo nhóm) · 2 Diagnostic (mức ảnh hưởng, nhóm gánh sai số) · 2 Predictive (so model với mốc, khoảng từng ca) ·
3 Prescriptive (so với cách đang làm, mức cam kết cân chi phí, nhóm cần cộng đệm) · khuyến nghị · phụ lục.
Phần "Nên làm gì?" nào value-estimation không làm được (thiếu ô Planning inputs) thì không có slide, phụ lục ghi lý do.

Bản gốc nằm ở skill executive-deck-html. Skill executive-deck-pptx giữ một bản chép, đừng sửa bản chép.
Chỉ dùng thư viện chuẩn.
"""
import deck_core as dc
import deck_ml as ml

SOURCE, DIR, FILE, SKILL = "estimation", "estimation", "estimation_results.json", "value-estimation"
TODO = ml.TODO
TEXT_FIELDS = ml.TEXT_FIELDS
KINDS = ("line", "bars", "gun", "segments", "hist", "compare", "quantile", "buffer")
PART_NAMES = {"ranges": "Khoảng từng ca", "vs_current": "So với cách đang làm", "commitment": "Mức cam kết theo mục tiêu",
              "cost_balance": "Mức cam kết cân chi phí", "segments": "Nhóm cần cộng thêm đệm"}
NEED = {"ranges": "hist", "vs_current": "compare", "commitment": "compare", "cost_balance": "quantile", "segments": "buffer"}
REQUIRED = [("bars", "estimation.predictive.models", "so sánh model với mốc")]


def is_mine(docs):
    return isinstance(docs.get(SOURCE), dict) and docs[SOURCE].get("skill") == SKILL


def load_docs(paths):
    return ml.load(paths, DIR, FILE, SKILL, ("descriptive", "diagnostic", "predictive", "prescriptive"))


def R_of(docs):
    return docs[SOURCE]


def parts_of(R):
    return (R.get("prescriptive") or {}).get("parts") or {}


def us(R):
    return str(R.get("unit") or "").strip()


def with_unit(v, R, n=9):
    """'30,2 phút' khi vừa n ký tự, không thì chỉ số."""
    s = f"{ml.num1(v)} {us(R)}".strip()
    return s if len(s) <= n else ml.num1(v)


def date_numbers(docs):
    return ml.extra_numbers(R_of(docs))


# ── chart: khóa estimation.* → payload cho chart_svg ────────────────────────
def _need(spec, docs):
    return ml.need(spec, docs, FILE)


def monthly_payload(spec, docs):
    ref, data = _need(spec, docs)
    field = spec.get("field") or ("within_current_rate" if any(m.get("within_current_rate") is not None for m in data) else "mean")
    rows = [m for m in data if m.get(field) is not None]
    if len(rows) < 2:
        raise dc.DeckError(f"chart line: descriptive.monthly cần ít nhất 2 tháng có '{field}'")
    is_rate = field.endswith("_rate")
    vals = [m[field] * 100 if is_rate else float(m[field]) for m in rows]
    labs = [dc.vn(v, 1) + "%" if is_rate else ml.num1(v) for v in vals]
    labels = [ml.per_label(m["period"]) for m in rows]
    hl = spec.get("highlight")
    per = [m["period"] for m in rows]
    hi = per.index(hl) if hl in per else (min(range(len(vals)), key=lambda i: vals[i]) if is_rate else max(range(len(vals)), key=lambda i: vals[i]))
    p = ml.line_payload(labels, vals, labs, hi, spec.get("name", ""), zero=is_rate)
    return p, vals + [round(v, 1) for v in vals]


def bygroup_payload(spec, docs):
    ref, data = _need(spec, docs)
    R = R_of(docs)
    gs = data.get("groups") or []
    if not gs:
        raise dc.DeckError(f"chart bars: '{ref}' không có nhóm nào")
    items, nums = [], []
    for g in gs[:7]:
        items.append({"name": ml.rename(spec, str(g["group"])), "v": float(g["mean"]), "lab": ml.num1(g["mean"]),
                      "subs": [f"{dc.vn(g['n'], 0)} ca"]})
        nums += [g["mean"], g["n"], round(g["mean"], 1)]
    hl = spec.get("highlight")
    names = [it["name"] for it in items]
    hi = names.index(hl) if hl in names else max(range(len(items)), key=lambda i: items[i]["v"])
    return ml.bars_payload(items, hi), nums


def importance_payload(spec, docs):
    ref, data = _need(spec, docs)
    items = sorted(data.get("items") or [], key=lambda it: it["rank"])[: int(spec.get("top", 5))]
    if not items:
        raise dc.DeckError("chart gun: diagnostic.importance không có biến nào")
    cols, nums = [], []
    room = {5: 14, 6: 12}.get(len(items), 16)       # 5 cột trở lên tên dài lấn sang cột bên
    for it in items:
        name = ml.rename(spec, it["label"].split(" › ")[-1])
        cols.append({"key": it["feature"], "name": ml.clip(name, room), "v": float(it["mae_increase"]),
                     "lab": dc.sg(it["mae_increase"], 1), "sub": ml.rate(it["share"], 0), "hot": False})
        nums += [it["mae_increase"], round(it["mae_increase"], 1), it["share"] * 100]
    hl = spec.get("highlight")
    hl = [hl] if isinstance(hl, str) else (hl or [items[0]["feature"]])
    for c in cols:
        c["hot"] = c["key"] in hl or c["name"] in hl
    return ml.gun_payload(cols), nums + [float(data.get("base_mae") or 0)]


def segments_payload(spec, docs):
    ref, data = _need(spec, docs)
    rows_src = [dict(r, kind="one") for r in data.get("flagged") or []] + [dict(r, kind="pair") for r in data.get("pairs") or []]
    if not rows_src:
        raise dc.DeckError("chart segments: diagnostic.segments không có nhóm nào gánh sai số nặng")
    rows_src = sorted(rows_src, key=lambda r: -r["ratio"])[: int(spec.get("top", 5))]
    rows, nums = [], []
    hl = spec.get("highlight")
    for k, r in enumerate(rows_src):
        dims = r.get("dims") or [r.get("dim")]
        rows.append({"name": ml.clip(ml.rename(spec, str(r["group"])), 30), "sub": ml.clip(" × ".join(str(d) for d in dims), 44),
                     "rows_pct": r["share_rows"] * 100, "err_pct": r["share_error"] * 100,
                     "rows_lab": ml.rate(r["share_rows"], 1), "err_lab": ml.rate(r["share_error"], 1),
                     "ratio_lab": "×" + dc.vn(r["ratio"], 2), "hot": (r["group"] == hl) if hl else k == 0})
        nums += [r["share_rows"] * 100, r["share_error"] * 100, r["ratio"], r.get("mae") or 0, r["n"]]
    return {"rows": rows}, nums


def models_payload(spec, docs):
    R = R_of(docs)
    P = R["predictive"]
    items, nums = [], []
    for m in sorted(P.get("models") or [], key=lambda m: m["rank"]):
        items.append({"name": ml.rename(spec, m["model"]), "v": float(m["WAPE"]), "lab": ml.ppct(m["WAPE"]),
                      "subs": [f"MAE {dc.vn(m['MAE'], 2)}"]})
        nums += [m["WAPE"], m["MAE"], m.get("WAPE_valid") or 0]
    for b in P.get("baselines") or []:
        items.append({"name": ml.rename(spec, b["model_name"]), "v": float(b["score"]), "lab": ml.ppct(b["score"]),
                      "subs": ["mốc"]})
        nums.append(b["score"])
    win = [it["name"] for it in items].index(ml.rename(spec, P["winner"])) if ml.rename(spec, P["winner"]) in [it["name"] for it in items] else 0
    return ml.bars_payload(items, win), nums


def hist_payload(spec, docs):
    ref, data = _need(spec, docs)
    R = R_of(docs)
    hs = data.get("histogram") or data.get("histogram_p50") or []
    if not hs:
        raise dc.DeckError(f"chart hist: '{ref}' không có histogram")
    p50 = data.get("mean_p50")
    bins, nums = [], []
    for h in hs:
        bins.append({"n": h["n"], "n_lab": dc.vn(h["n"], 0), "hot": p50 is not None and h["from"] <= p50 < h["to"]})
        nums += [h["n"], h["from"], h["to"]]
    lo, hi = hs[0]["from"], hs[-1]["to"]
    step = max(1, len(hs) // 5)
    ticks = [(h["from"], dc.vn(h["from"], 0)) for h in hs[::step]] + [(hi, dc.vn(hi, 0))]
    marks = []
    for key in ("p10", "p50", "p90"):
        v = data.get("mean_" + key)
        if v is not None:
            marks.append({"key": key, "v": v, "lab": f"{key.upper()} TB {ml.num1(v)}"})
            nums += [v, round(v, 1)]
    cov = data.get("coverage_test")
    note = (f"Đoạn kiểm tra: {ml.rate(cov, 0)} số ca thực tế nằm trong khoảng 10–90" if cov is not None else "")
    return {"bins": bins, "lo": lo, "hi": hi, "xticks": ticks, "marks": marks, "note": note,
            "x_name": f"{R.get('target')} · {us(R)}"}, nums + ([cov * 100] if cov is not None else [])


def compare_payload(spec, docs):
    R = R_of(docs)
    parts = parts_of(R)
    vc = (parts.get("vs_current") or {}).get("test") or {}
    cm = parts.get("commitment") or {}
    cur = vc.get("current") or cm.get("current_test")
    mod = vc.get("model")
    com = cm.get("test")
    if not cur or not (mod or com):
        raise dc.DeckError("chart compare: cần phần 'So với cách đang làm' hoặc 'Mức cam kết' trong estimation_results.json")
    q = cm.get("quantile")
    series = [("Cách đang làm", cur, "rule2", False)]
    if mod:
        series.append(("Model · P50", mod, "onblue2", False))
    if com:
        series.append((f"Model · báo P{q}", com, "accent", True))
    unit = us(R)
    metrics = [("on_time", "Tỷ lệ ca tới không muộn hơn số đã báo", lambda v: ml.rate(v, 1), 100),
               ("mean_late_by", f"Trễ trung bình của ca trễ · {unit}", ml.num1, 1),
               ("mean_commit", f"Số báo trung bình · {unit}", ml.num1, 1)]
    rows, nums = [], []
    for key, name, f, k in metrics:
        ss = [{"name": nm, "v": float(d[key]) * k, "lab": f(d[key]), "col": col, "hot": hot}
              for nm, d, col, hot in series if d.get(key) is not None]
        if ss:
            rows.append({"name": name, "series": ss})
            nums += [s["v"] for s in ss] + [round(s["v"], 1) for s in ss]
    return {"rows": rows}, nums


def quantile_payload(spec, docs):
    ref, data = _need(spec, docs)
    curve = data.get("curve") or []
    if len(curve) < 3:
        raise dc.DeckError("chart quantile: cost_balance.curve cần ít nhất 3 điểm")
    pts = [(c["q"] * 100, float(c["cost"])) for c in curve]
    t = data.get("test") or {}
    at = data.get("at_target") or {}
    ct = data.get("current_test") or {}
    nums = [v for _, v in pts]
    chosen = {"q": data["q"] * 100 if data.get("q") is not None else data["quantile"], "v": float(t.get("cost_per_case", 0)),
              "lab1": f"P{data['quantile']} · {dc.vn(t.get('cost_per_case', 0), 0)} đồng/ca",
              "lab2": f"đúng hẹn {ml.rate(t.get('on_time', 0), 1)} · báo TB {ml.num1(t.get('mean_commit', 0))} {us(R_of(docs))}"}
    target = None
    if at and at.get("quantile") is not None and at.get("quantile") != data.get("quantile"):
        target = {"q": float(at["quantile"]), "v": float(at.get("cost_per_case", 0)),
                  "lab1": f"P{at['quantile']} · {dc.vn(at.get('cost_per_case', 0), 0)} đồng/ca",
                  "lab2": f"đúng hẹn {ml.rate(at.get('on_time', 0), 1)}"}
        nums += [at.get("cost_per_case", 0), at.get("on_time", 0) * 100]
    ref_line = ({"v": float(ct["cost_per_case"]), "lab": f"Cách đang làm {dc.vn(ct['cost_per_case'], 0)} đồng/ca"}
                if ct.get("cost_per_case") is not None else None)
    lo_q, hi_q = pts[0][0], pts[-1][0]
    ticks = [(q, f"P{int(q)}") for q in range(int(lo_q // 10 * 10), int(hi_q) + 1, 10) if lo_q <= q <= hi_q]
    if ticks and ticks[-1][0] != hi_q:
        ticks.append((hi_q, f"P{int(hi_q)}"))
    sv = data.get("saving_per_case")
    note = f"Tiết kiệm {dc.vn(sv, 0)} đồng mỗi ca so với cách đang làm" if sv is not None else ""
    nums += [t.get("cost_per_case", 0), t.get("on_time", 0) * 100, t.get("mean_commit", 0), ct.get("cost_per_case", 0), sv or 0]
    return {"pts": pts, "chosen": chosen, "target": target, "ref": ref_line, "xticks": ticks, "note": note,
            "line_name": "Chi phí mỗi ca theo phân vị được báo (đoạn kiểm định)", "ref_name": "Cách đang làm"}, nums


def buffer_payload(spec, docs):
    ref, data = _need(spec, docs)
    gs = (data.get("groups") or [])[:5]
    if not gs:
        raise dc.DeckError("chart buffer: prescriptive.parts.segments không có nhóm nào dưới mục tiêu")
    tgt = float(data.get("target") or 0) * 100
    rows, nums = [], [tgt]
    vals = [tgt]
    unit = us(R_of(docs))
    for g in gs:
        now, after = g["on_time"] * 100, g["on_time_after"] * 100
        vals += [now, after]
        rows.append({"name": ml.clip(ml.rename(spec, str(g["group"])), 26), "sub": f"{g['dim']} · {dc.vn(g['n'], 0)} ca · {ml.rate(g['share_rows'], 0)} số ca",
                     "now": now, "after": after, "now_lab": ml.rate(g["on_time"], 1), "after_lab": ml.rate(g["on_time_after"], 1),
                     "buf_lab": f"+{dc.vn(g['buffer'], 1)} {unit} đệm"})
        nums += [now, after, g["buffer"], g["n"], g["share_rows"] * 100, g.get("shortfall_pp") or 0]
    lo = max(0.0, (min(vals) // 5) * 5 - 5)
    hi = min(100.0, (max(vals) // 5) * 5 + 10)
    ticks = [(v, f"{int(v)}%") for v in range(int(lo), int(hi) + 1, 5)]
    return {"rows": rows, "target": tgt, "target_lab": f"Mục tiêu {dc.vn(tgt, 0)}%", "lo": lo, "hi": hi, "xticks": ticks}, nums


def chart_payload(spec, docs):
    kind, ref = spec.get("kind"), str(spec.get("ref", ""))
    if kind == "line" and ref.startswith("estimation.descriptive.monthly"):
        return monthly_payload(spec, docs)
    if kind == "bars" and ref.startswith("estimation.descriptive.by_group"):
        return bygroup_payload(spec, docs)
    if kind == "bars" and ref.startswith("estimation.predictive.models"):
        return models_payload(spec, docs)
    if kind == "gun" and ref.startswith("estimation.diagnostic.importance"):
        return importance_payload(spec, docs)
    if kind == "segments":
        return segments_payload(spec, docs)
    if kind == "hist":
        return hist_payload(spec, docs)
    if kind == "compare":
        return compare_payload(spec, docs)
    if kind == "quantile":
        return quantile_payload(spec, docs)
    if kind == "buffer":
        return buffer_payload(spec, docs)
    raise dc.DeckError(f"chart kind '{kind}' với ref '{ref}' không dùng được với estimation_results.json "
                       "(line ← descriptive.monthly, bars ← descriptive.by_group.N hoặc predictive.models, gun ← diagnostic.importance, "
                       "segments, hist, compare, quantile, buffer)")


# ── dựng khung story_arc_estimation.json ────────────────────────────────────
def scaffold(docs):
    R = R_of(docs)
    D, G, P, X = R["descriptive"], R["diagnostic"], R["predictive"], R["prescriptive"]
    parts = parts_of(R)
    proj = R.get("project") or "project"
    tgt, unit = R.get("target"), us(R)
    ut = f" · {unit}" if unit else ""
    cut = ml.dmy(R["data_cutoff"]) if R.get("data_cutoff") else "không có cột ngày giờ"
    cur = D.get("current_method") or {}
    metric, score, win = P["primary_metric"], P["score"], P["winner"]
    cm = parts.get("commitment") or {}
    cmt = cm.get("test") or {}
    q = cm.get("quantile")
    sc = P.get("scored") or {}
    imp = sorted((G.get("importance") or {}).get("items") or [], key=lambda it: it["rank"])
    top = imp[0] if imp else None
    src = f"Nguồn: {proj} · dữ liệu tới {cut} · {win} · {metric} {ml.ppct(score)} đoạn kiểm tra{ut}"
    slides = []
    # 01 cover
    rows = [{"label": lab, "value": with_unit(sc[k], R)} for lab, k in (("Thấp · P10", "mean_p10"), ("Giữa · P50", "mean_p50"),
                                                                          ("Cao · P90", "mean_p90")) if sc.get(k) is not None]
    panel = {"icon": "clock" if unit.startswith("phút") else "chart-column", "badge": "ESTIMATE",
             "badge_right": f"{dc.vn(sc['n'], 0)} CA" if sc.get("n") else "", "caption": "Dự đoán trung bình",
             "rows": rows, "cta": (f"P{q} · {ml.rate(cmt['on_time'], 0)} đúng hẹn" if cmt.get("on_time") is not None
                                   else f"{metric} {ml.ppct(score)}")}
    stat2 = ({"label": f"Đúng hẹn khi báo P{q}", "value": ml.rate(cmt["on_time"], 1),
              "side": f"Cách đang làm\n{ml.rate((cm.get('current_test') or {}).get('on_time', 0), 1)}",
              "note": f"số báo trung bình {ml.num1(cmt.get('mean_commit', 0))} {unit}"} if cmt.get("on_time") is not None else
             {"label": "Sai số trung bình MAE", "value": ml.num1(P["MAE"]), "note": f"{unit} mỗi ca, đoạn kiểm tra"})
    aud = str(X.get("audience") or "").rstrip(".")
    slides.append({"layout": "cover", "brand": f"{TODO} tên đơn vị · ngành", "tag": ml.clip(f"Estimation · {tgt}", 40),
                   "report_name": f"{TODO} 2 dòng, cách bằng \\n, cụm nhấn trong ==...==", "sub": f"{TODO} một câu có số",
                   "panel": panel,
                   "stats": [{"icon": "chart-column", "label": f"Sai số {metric} đoạn kiểm tra", "value": ml.ppct(score),
                              "note": f"{win} · mốc {ml.ppct(P['baseline_score'])}"}, stat2],
                   "meta": [{"label": "Prepared by", "value": f"{TODO} lấy từ CLAUDE.md hoặc hỏi"},
                            {"label": "Presented to", "value": aud if aud and len(aud) <= 46 else f"{TODO} rút gọn: {aud or 'hỏi'}"},
                            {"label": "Data cutoff", "value": cut},
                            {"label": "Scored", "value": f"{dc.vn(sc['n'], 0)} ca mới" if sc.get("n") else "đoạn kiểm tra"}]})
    # 02 exec summary
    gov = ((f"Cách đang làm ({cur['column']}) chỉ đúng hẹn {ml.rate(cur['within_rate'], 0)} số ca lịch sử. " if cur.get("within_rate") is not None else "")
           + f"{win} ước tính {tgt} với {metric} {ml.ppct(score)} trên đoạn kiểm tra, mốc {P['baseline_model']} {ml.ppct(P['baseline_score'])}. "
           + f"{TODO} câu về việc cần làm.")
    pillars = [
        {"label": "01 · Descriptive", "role": "bad" if cur.get("late_rate", 0) > .5 else "good", "head": TODO, "text": TODO,
         "value": ml.rate(cur["within_rate"], 1) if cur.get("within_rate") is not None else ml.num1(D["target_stats"]["median"]),
         "value_label": "Đúng hẹn, cách cũ" if cur.get("within_rate") is not None else "Trung vị lịch sử"},
        {"label": "02 · Diagnostic", "role": "act", "head": TODO, "text": TODO,
         "value": ml.rate(top["share"], 0) if top else "0", "value_label": "Ảnh hưởng biến đầu"},
        {"label": "03 · Predictive", "role": "good" if P.get("beats_baseline") else "bad", "head": TODO, "text": TODO,
         "value": ml.ppct(score), "value_label": ml.clip(f"{metric} {win}", 20)},
        {"label": "04 · Prescriptive", "role": "act", "head": TODO, "text": TODO,
         "value": ml.rate(cmt["on_time"], 1) if cmt.get("on_time") is not None else dc.vn(P["improvement_rel_pct"], 0) + "%",
         "value_label": f"Đúng hẹn khi báo P{q}" if cmt.get("on_time") is not None else "Sai số giảm so mốc"}]
    slides.append({"layout": "exec_summary", "kicker": ["Executive summary", "Answer first"],
                   "title": f"{TODO} câu trả lời ngắn có số, đúng một ==cụm nhấn==", "governing": gov, "pillars": pillars})
    sp = P.get("split") or {}
    te = sp.get("test") or {}
    slides.append({"layout": "framework", "kicker": ["Approach", "Bốn câu hỏi phân tích"],
                   "columns": [{"head": "Chuyện gì đã xảy ra?", "text": "Cách đang làm đúng hẹn bao nhiêu, theo tháng và theo nhóm.", "go": ""},
                               {"head": "Vì sao?", "text": "Biến nào ảnh hưởng nhất, nhóm nào gánh sai số.", "go": ""},
                               {"head": "Sắp tới thế nào?", "text": f"So {len(P.get('models') or [])} model với mốc, ước tính từng ca kèm khoảng 10–90.", "go": ""},
                               {"head": "Nên làm gì?", "text": "Báo con số nào cho từng ca, cân chi phí trễ và báo dư, nhóm cần thêm đệm.", "go": ""}],
                   "definitions_label": "Phạm vi và giả định",
                   "definitions": [
                       {"head": "Mốc dữ liệu", "text": f"Lịch sử {dc.vn(D['rows'], 0)} ca, đến hết {cut}."},
                       {"head": "Đoạn kiểm tra", "text": f"{dc.vn(te.get('rows', 0), 0)} ca, {ml.span(te)}, model không thấy khi học."},
                       {"head": "Mốc so sánh", "text": f"{P['baseline_model']}: {ml.ppct(P['baseline_score'])} trên đoạn kiểm tra."},
                       {"head": "Khoảng 10–90", "text": "Dự kiến 8 trên 10 ca thực tế nằm trong khoảng."}]})
    idx = {}
    # Descriptive
    mon = D.get("monthly") or []
    if len(mon) >= 2:
        idx["desc"] = len(slides) + 1
        if cur:
            slides.append(ml.insight(["Descriptive", "Current method"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                     f"Tỷ lệ ca thực tế không vượt {cur['column']}, theo tháng · %",
                                     {"kind": "line", "ref": "estimation.descriptive.monthly", "field": "within_current_rate"},
                                     "Cách đang làm", f"ĐÚNG HẸN {ml.rate(cur['within_rate'], 1)} · TRỄ {ml.rate(cur['late_rate'], 1)}",
                                     [{"v": ml.rate(cur["late_rate"], 0), "l": "Ca trễ so với số đã báo"},
                                      {"v": ml.num1(cur["mean_late_by"]), "l": ml.clip(f"{ml.cap(unit)} trễ TB của ca trễ", 28)}]))
        else:
            slides.append(ml.insight(["Descriptive", "History"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                     f"{tgt} trung bình theo tháng{ut}",
                                     {"kind": "line", "ref": "estimation.descriptive.monthly", "field": "mean"},
                                     "Lịch sử", f"TRUNG VỊ {ml.num1(D['target_stats']['median'])} · P90 {ml.num1(D['target_stats']['p90'])}",
                                     [{"v": ml.num1(D["target_stats"]["median"]), "l": "Trung vị lịch sử"},
                                      {"v": ml.num1(D["target_stats"]["p90"]), "l": "10% ca cao nhất trên mức"}]))
    bg = D.get("by_group") or []
    if bg and bg[0].get("groups"):
        idx.setdefault("desc", len(slides) + 1)
        g0 = bg[0]
        hiG = max(g0["groups"], key=lambda g: g["mean"])
        loG = min(g0["groups"], key=lambda g: g["mean"])
        slides.append(ml.insight(["Descriptive", "By group"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"{tgt} trung bình theo nhóm {g0['label']}{ut}",
                                 {"kind": "bars", "ref": "estimation.descriptive.by_group.0"}, ml.clip(f"Theo {g0['label']}", 40),
                                 ml.clip(f"CAO NHẤT {hiG['group']} {ml.num1(hiG['mean'])} · THẤP NHẤT {ml.num1(loG['mean'])}", 54),
                                 [{"v": ml.num1(hiG["mean"]), "l": ml.clip(f"Nhóm {hiG['group']}", 28)},
                                  {"v": ml.num1(loG["mean"]), "l": ml.clip(f"Nhóm {loG['group']}", 28)}]))
    # Diagnostic
    if imp:
        idx["diag0"] = len(slides) + 1
        sec = imp[1] if len(imp) > 1 else imp[0]
        slides.append(ml.insight(["Diagnostic", "Drivers"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"MAE tăng thêm khi xáo từng cột, {win} trên đoạn kiểm tra{ut}",
                                 {"kind": "gun", "ref": "estimation.diagnostic.importance", "top": 5}, "Mức ảnh hưởng",
                                 f"MAE GỐC {dc.vn(G['importance']['base_mae'], 2)} {unit.upper()}",
                                 [{"v": dc.sg(top["mae_increase"], 1), "l": ml.clip(top["label"].split(" › ")[-1], 28)},
                                  {"v": dc.sg(sec["mae_increase"], 1), "l": ml.clip(sec["label"].split(" › ")[-1], 28)}]))
    segd = G.get("segments") or {}
    if segd.get("flagged") or segd.get("pairs"):
        idx.setdefault("diag0", len(slides) + 1)
        allr = sorted((segd.get("flagged") or []) + (segd.get("pairs") or []), key=lambda r: -r["ratio"])
        w = allr[0]
        slides.append(ml.insight(["Diagnostic", "Where the model is weak"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"Nhóm gánh sai số nặng: phần số ca và phần sai số của {win} trên đoạn kiểm tra",
                                 {"kind": "segments", "ref": "estimation.diagnostic.segments", "top": 5}, "Sai số theo nhóm",
                                 ml.clip(f"{len(segd.get('flagged') or [])} NHÓM · {len(segd.get('pairs') or [])} CẶP NHÓM GÁNH SAI SỐ NẶNG", 54),
                                 [{"v": "×" + dc.vn(w["ratio"], 2), "l": "Phần sai số ÷ phần số ca"},
                                  {"v": ml.rate(w["share_error"], 0), "l": "Phần sai số của nhóm đó"}]))
    # Predictive
    idx["pred"] = len(slides) + 1
    slides.append(ml.insight(["Predictive", "Model vs baseline"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                             f"{metric} đoạn kiểm tra theo model và mốc · % (thấp là tốt)",
                             {"kind": "bars", "ref": "estimation.predictive.models"}, f"{win} · độ tin cậy {P.get('confidence', '')}",
                             f"{metric} {ml.ppct(score)} · MỐC {ml.ppct(P['baseline_score'])}",
                             [{"v": dc.vn(P["improvement_rel_pct"], 0) + "%", "l": "Sai số giảm so với mốc"},
                              {"v": dc.vn(P["MAE"], 2), "l": ml.clip(f"MAE {unit} của {win}", 28)}]))
    rg = parts.get("ranges") or {}
    if rg.get("histogram"):
        slides.append(ml.insight(["Predictive", "Range per case"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"Dự đoán giữa P50 của {dc.vn(rg.get('n', 0), 0)} ca cần chấm, số ca theo khoảng{ut}",
                                 {"kind": "hist", "ref": "estimation.prescriptive.parts.ranges"}, "Khoảng từng ca",
                                 f"TB P10 {ml.num1(rg['mean_p10'])} · P50 {ml.num1(rg['mean_p50'])} · P90 {ml.num1(rg['mean_p90'])}",
                                 [{"v": ml.rate(rg.get("coverage_test", 0), 0), "l": "Ca kiểm tra nằm trong 10–90"},
                                  {"v": ml.ppct(rg.get("median_width_pct", 0), 0), "l": "Độ rộng khoảng so với P50"}]))
    # Prescriptive
    if parts.get("vs_current") or parts.get("commitment"):
        idx["pres0"] = len(slides) + 1
        vt = (parts.get("vs_current") or {}).get("test") or {}
        cur_t = vt.get("current") or cm.get("current_test") or {}
        k1 = ({"v": ml.rate(cmt["on_time"], 1), "l": f"Đúng hẹn khi báo P{q}"} if cmt.get("on_time") is not None else
              {"v": ml.rate((vt.get("model") or {}).get("on_time", 0), 1), "l": "Đúng hẹn khi báo P50"})
        slides.append(ml.insight(["Prescriptive", "Versus current method"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 "Cách đang làm so với model trên đoạn kiểm tra: đúng hẹn, trễ, số báo",
                                 {"kind": "compare", "ref": "estimation.prescriptive.parts.vs_current"}, "So với cách đang làm",
                                 ml.clip(f"ĐÚNG HẸN {ml.rate(cur_t.get('on_time', 0), 1)} → {k1['v']}", 54),
                                 [k1, {"v": ml.rate(cur_t.get("on_time", 0), 1), "l": "Đúng hẹn với cách đang làm"}]))
    cb = parts.get("cost_balance") or {}
    if cb.get("curve"):
        idx.setdefault("pres0", len(slides) + 1)
        slides.append(ml.insight(["Prescriptive", "Cost balance"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"Chi phí mỗi ca theo phân vị được báo: trễ {dc.vn(cb['cost_late'], 0)} đồng, báo dư {dc.vn(cb['cost_over'], 0)} đồng/{unit}",
                                 {"kind": "quantile", "ref": "estimation.prescriptive.parts.cost_balance"}, "Mức cam kết",
                                 ml.clip(f"TIẾT KIỆM {dc.vn(cb.get('saving_per_case', 0), 0)} ĐỒNG MỖI CA", 54),
                                 [{"v": f"P{cb['quantile']}", "l": "Phân vị chi phí thấp nhất"},
                                  {"v": ml.money_short((cb.get("test") or {}).get("cost_per_case", 0)), "l": "Chi phí mỗi ca"}]))
    sg = parts.get("segments") or {}
    if sg.get("groups"):
        idx.setdefault("pres0", len(slides) + 1)
        mb = max(sg["groups"], key=lambda g: g["buffer"])
        slides.append(ml.insight(["Prescriptive", "Extra buffer"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"Nhóm đúng hẹn dưới mục tiêu {ml.rate(sg['target'], 0)}: trước và sau khi cộng đệm",
                                 {"kind": "buffer", "ref": "estimation.prescriptive.parts.segments"}, "Nhóm cần cộng đệm",
                                 f"{len(sg['groups'])} NHÓM DƯỚI MỤC TIÊU",
                                 [{"v": str(len(sg["groups"])), "l": "Nhóm dưới mục tiêu"},
                                  {"v": "+" + dc.vn(mb["buffer"], 1), "l": ml.clip(f"{unit} đệm, {mb['group']}", 28)}]))
    idx["recs"] = len(slides) + 1
    slides.append({"layout": "recs", "kicker": ["Action", "Recommendations"],
                   "rows": [{"head": f"{TODO} câu hành động.", "text": TODO, "owner": TODO, "priority": "P1", "due": TODO}
                            for _ in range(4)],
                   "bottomline": f"{TODO} một câu có số, so giữ nguyên với làm theo khuyến nghị"})
    slides.append({"layout": "appendix", "kicker": ["Appendix", "Model & data notes"], "title": "Lưu ý mô hình và dữ liệu",
                   "notes": notes(R),
                   "trace": f"**{proj}/data** → **value-estimation {R.get('run_id', '')}** ({win}) → "
                            f"**estimation/estimation_results.json** → **story_arc_estimation.json** → **deck**"})
    ml.go_links(slides, idx)
    return {"schema": dc.SCHEMA, "input": SOURCE, "status": "draft", "file_name": f"{proj}_estimation-deck",
            "source": src[:110], "slides": slides}


def notes(R):
    P, G, X = R["predictive"], R["diagnostic"], R["prescriptive"]
    conf = {"cao": "độ tin cậy cao", "vừa": "độ tin cậy vừa", "thấp": "độ tin cậy thấp"}.get(P.get("confidence"), "độ tin cậy thấp")
    out = [f"{P['winner']} thắng trên đoạn kiểm tra: {P['primary_metric']} {ml.ppct(P['score'])}, mốc {P['baseline_model']} "
           f"{ml.ppct(P['baseline_score'])}. Số liệu: **{conf}**."]
    nt = P.get("near_tie") or {}
    if nt.get("is_near_tie"):
        out.append(f"{P['winner']} và {nt.get('second')} gần hoà (cách {ml.ppct(nt.get('gap_rel_pct') or 0)} tương đối): thứ hạng có thể "
                   f"đảo ở lần khác. Số liệu: **cả hai chiều**.")
    iv = P.get("interval") or {}
    if iv.get("coverage_test") is not None:
        out.append(f"Khoảng 10–90 đo trên {iv.get('calibrated_on', 'đoạn kiểm định')}: {ml.rate(iv['coverage_test'], 0)} ca kiểm tra nằm trong "
                   f"khoảng. Số liệu: **cả hai chiều**.")
    lk = G.get("leakage") or {}
    if lk.get("after_cols"):
        cb = lk.get("combination") or {}
        extra = (f", cộng lại giải thích {ml.rate(cb['r2'], 0)} {R.get('target')}" if cb.get("r2") else "")
        out.append("Cột chỉ biết sau không dùng làm biến: " + ", ".join(lk["after_cols"]) + extra + ". Số liệu: **không lệch**.")
    fx = G.get("data_fixes") or {}
    if fx.get("exact_duplicates"):
        out.append(f"Bỏ {dc.vn(fx['exact_duplicates'], 0)} dòng trùng hoàn toàn trong lần chạy, không sửa data/. Số liệu: **không lệch**.")
    um = P.get("unavailable_models") or []
    if um:
        out.append("Model không chạy: " + ", ".join(f"{m.get('model_name')} ({m.get('reason')})" for m in um) + ". Số liệu: **không lệch**.")
    if X.get("rollout"):
        out.append("Cách triển khai theo Planning inputs: " + str(X["rollout"]).rstrip(".") + ". Số liệu: **không lệch**.")
    return ml.finish_notes(out, ml.skip_notes(X))


# ── bảng số cho người viết chữ ───────────────────────────────────────────────
def facts(story, docs):
    R = R_of(docs)
    D, G, P, X = R["descriptive"], R["diagnostic"], R["predictive"], R["prescriptive"]
    parts = parts_of(R)
    u = us(R)
    ts = D.get("target_stats") or {}
    L = ["## Bảng số (đã định dạng kiểu Việt, chép thẳng vào chữ)", "",
         f"Project {R.get('project')} · lần chạy {R.get('run_id')} · dữ liệu tới {ml.dmy(R['data_cutoff']) if R.get('data_cutoff') else '—'} · "
         f"cột cần dự đoán `{R.get('target')}` ({u}) · {dc.vn(D['rows'], 0)} ca lịch sử", "",
         "Descriptive:",
         f"- {R.get('target')}: trung bình {ml.num1(ts.get('mean', 0))} · trung vị {ml.num1(ts.get('median', 0))} · P10 {ml.num1(ts.get('p10', 0))} · P90 {ml.num1(ts.get('p90', 0))} {u}"]
    cur = D.get("current_method") or {}
    if cur:
        L.append(f"- Cách đang làm `{cur['column']}`: báo TB {ml.num1(cur['mean_value'])} {u}, thực tế TB {ml.num1(cur['actual_mean'])} · đúng hẹn "
                 f"{ml.rate(cur['within_rate'], 1)} · trễ {ml.rate(cur['late_rate'], 1)} · trễ TB {ml.num1(cur['mean_late_by'])} {u} · WAPE {ml.ppct(cur['WAPE'])}")
    for m in D.get("monthly") or []:
        L.append(f"- {m['period']}: {dc.vn(m['n'], 0)} ca · TB {ml.num1(m['mean'])} · P90 {ml.num1(m['p90'])}"
                 + (f" · đúng hẹn cách đang làm {ml.rate(m['within_current_rate'], 1)}" if m.get("within_current_rate") is not None else ""))
    for b in D.get("by_group") or []:
        L.append(f"- Theo {b['label']}: " + " · ".join(f"{g['group']} {ml.num1(g['mean'])} ({dc.vn(g['n'], 0)} ca)" for g in b["groups"]))
    L += ["", "Diagnostic:"]
    imp = (G.get("importance") or {})
    for it in sorted(imp.get("items") or [], key=lambda it: it["rank"])[:8]:
        L.append(f"- {it['rank']}. {it['label']}: MAE +{dc.vn(it['mae_increase'], 2)} {u} · {ml.rate(it['share'], 0)} ảnh hưởng")
    seg = G.get("segments") or {}
    for r in sorted((seg.get("flagged") or []) + (seg.get("pairs") or []), key=lambda r: -r["ratio"])[:6]:
        L.append(f"- Nhóm {r['group']} ({' × '.join(r.get('dims') or [r.get('dim', '')])}): {ml.rate(r['share_rows'], 1)} số ca, "
                 f"{ml.rate(r['share_error'], 1)} sai số, ×{dc.vn(r['ratio'], 2)} · MAE {ml.num1(r.get('mae') or 0)}")
    lk = G.get("leakage") or {}
    if lk.get("after_cols"):
        L.append("- Cột chỉ biết sau đã loại: " + ", ".join(lk["after_cols"]))
    L += ["", "Predictive:",
          f"- Thắng {P['winner']} · {P['primary_metric']} {ml.ppct(P['score'])} · MAE {dc.vn(P['MAE'], 2)} {u} · mốc {P['baseline_model']} "
          f"{ml.ppct(P['baseline_score'])} · giảm {dc.vn(P['improvement_pp'], 2)} điểm % ({dc.vn(P['improvement_rel_pct'], 0)}%) · tin cậy {P.get('confidence')}",
          "- Xếp hạng: " + " · ".join(f"{m['rank']}. {m['model']} {ml.ppct(m['WAPE'])}" for m in P.get("models") or []),
          "- Mốc: " + " · ".join(f"{b['model_name']} {ml.ppct(b['score'])}" for b in P.get("baselines") or [])]
    sp = P.get("split") or {}
    L.append(f"- Chia {sp.get('method')}: " + " · ".join(f"{k} {dc.vn((sp.get(k) or {}).get('rows', 0), 0)} ca {ml.span(sp.get(k) or {})}"
                                                         for k in ("train", "valid", "test")))
    sc = P.get("scored") or {}
    if sc:
        L.append(f"- Chấm {dc.vn(sc.get('n', 0), 0)} ca ({sc.get('source')}): TB P10 {ml.num1(sc.get('mean_p10', 0))} · P50 {ml.num1(sc.get('mean_p50', 0))} · "
                 f"P90 {ml.num1(sc.get('mean_p90', 0))}" + (f" · cam kết TB {ml.num1(sc['mean_commit'])}" if sc.get("mean_commit") is not None else ""))
    L += ["", f"Prescriptive · quyết định: {X.get('decision') or 'chưa có'}"]
    vc = (parts.get("vs_current") or {}).get("test") or {}
    for k, nm in (("current", "Cách đang làm"), ("model", "Model P50")):
        d = vc.get(k)
        if d:
            L.append(f"- {nm} (đoạn kiểm tra): đúng hẹn {ml.rate(d['on_time'], 1)} · trễ TB {ml.num1(d['mean_late_by'])} · báo TB {ml.num1(d['mean_commit'])} · WAPE {ml.ppct(d['WAPE'])}")
    cm = parts.get("commitment") or {}
    if cm.get("test"):
        t = cm["test"]
        L.append(f"- Báo P{cm['quantile']}: đúng hẹn {ml.rate(t['on_time'], 1)} · trễ TB {ml.num1(t['mean_late_by'])} · báo TB {ml.num1(t['mean_commit'])} · "
                 f"đệm TB {ml.num1(t['mean_buffer'])} {u} · chạm mức tối đa {ml.rate(t['share_capped'], 1)}")
    cb = parts.get("cost_balance") or {}
    if cb:
        t, ct = cb.get("test") or {}, cb.get("current_test") or {}
        L.append(f"- Cân chi phí (trễ {dc.vn(cb['cost_late'], 0)} đồng, báo dư {dc.vn(cb['cost_over'], 0)} đồng/{u}): P{cb['quantile']} · "
                 f"{dc.vn(t.get('cost_per_case', 0), 0)} đồng/ca · đúng hẹn {ml.rate(t.get('on_time', 0), 1)} · cách đang làm {dc.vn(ct.get('cost_per_case', 0), 0)} đồng/ca · "
                 f"tiết kiệm {dc.vn(cb.get('saving_per_case', 0), 0)} đồng/ca")
        s2 = cb.get("scoring") or {}
        if s2:
            L.append(f"- Trên {dc.vn(s2.get('n', 0), 0)} ca cần chấm: chi phí {ml.money(s2.get('cost_total', 0))}, tiết kiệm {ml.money(s2.get('saving_total', 0))}")
    for g in (parts.get("segments") or {}).get("groups") or []:
        L.append(f"- Nhóm {g['group']} ({g['dim']}, {dc.vn(g['n'], 0)} ca): đúng hẹn {ml.rate(g['on_time'], 1)} → {ml.rate(g['on_time_after'], 1)} "
                 f"khi cộng {dc.vn(g['buffer'], 1)} {u}")
    for s in X.get("skipped") or []:
        L.append(f"- Bỏ phần {s.get('name')}: thiếu {', '.join((s.get('missing') or []) + (s.get('problems') or []))}")
    if X.get("rollout"):
        L.append(f"- Cách triển khai: {X['rollout']}")
    return "\n".join(L)


def lint(story, docs):
    return ml.lint_common(story, docs, R_of(docs), SOURCE, NEED, PART_NAMES, REQUIRED)
