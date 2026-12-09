# -*- coding: utf-8 -*-
"""deck_scoring.py — chế độ scoring của deck: đọc scoring/scoring_results.json của risk-scoring (Buổi 9).

Mạch deck (tối đa 14 slide): cover · executive summary 4 trụ · phương pháp 4 câu hỏi · 2 Descriptive (tỷ lệ theo kỳ, theo
nhóm) · Diagnostic (mức ảnh hưởng) · 2 Predictive (so model với mốc kèm bẫy accuracy, lift 10 nhóm) · 3 Prescriptive
(chọn ngưỡng, lợi nhuận theo số người liên hệ, so với cách chọn khác) · danh sách liên hệ · khuyến nghị · phụ lục.
Phần "Nên làm gì?" nào risk-scoring không làm được (thiếu ô Planning inputs) thì không có slide, phụ lục ghi lý do.

Bản gốc nằm ở skill executive-deck-html. Skill executive-deck-pptx giữ một bản chép, đừng sửa bản chép.
Chỉ dùng thư viện chuẩn.
"""
import deck_core as dc
import deck_ml as ml

SOURCE, DIR, FILE, SKILL = "scoring", "scoring", "scoring_results.json", "risk-scoring"
TODO = ml.TODO
TEXT_FIELDS = ml.TEXT_FIELDS
KINDS = ("line", "bars", "gun", "lift", "threshold", "profit", "compare", "calllist")
PART_NAMES = {"ranking": "Danh sách xếp theo khả năng xảy ra", "profit": "Lợi nhuận kỳ vọng và ngưỡng có lời",
              "capacity": "Cắt theo năng lực liên hệ", "compare": "So với chọn ngẫu nhiên và luật đang dùng"}
NEED = {"ranking": "calllist", "profit": "profit", "capacity": "calllist", "compare": "compare"}
REQUIRED = [("bars", "scoring.predictive.models", "so sánh model với mốc"), ("lift", "scoring.predictive.lift", "lift 10 nhóm"),
            ("threshold", "scoring.predictive.threshold", "chọn ngưỡng")]
META_KEYS = {"probability", "rank", "risk_group", "decision", "expected_profit", "call"}


def is_mine(docs):
    return isinstance(docs.get(SOURCE), dict) and docs[SOURCE].get("skill") == SKILL


def load_docs(paths):
    return ml.load(paths, DIR, FILE, SKILL, ("descriptive", "diagnostic", "predictive", "prescriptive"))


def R_of(docs):
    return docs[SOURCE]


def X_of(R):
    return R.get("prescriptive") or {}


def has(R, part):
    return part in (X_of(R).get("parts") or [])


def date_numbers(docs):
    return ml.extra_numbers(R_of(docs))


def auc(v):
    return dc.vn(v, 3)


# ── chart: khóa scoring.* → payload cho chart_svg ───────────────────────────
def _need(spec, docs):
    return ml.need(spec, docs, FILE)


def period_payload(spec, docs):
    ref, data = _need(spec, docs)
    last = int(spec.get("last", 12))
    rows = [r for r in data if r.get("positive_rate") is not None][-last:]
    if len(rows) < 2:
        raise dc.DeckError("chart line: descriptive.by_period cần ít nhất 2 kỳ")
    vals = [r["positive_rate"] * 100 for r in rows]
    labs = [dc.vn(v, 1) + "%" for v in vals]
    hl = spec.get("highlight")
    per = [r["period"] for r in rows]
    hi = per.index(hl) if hl in per else max(range(len(vals)), key=lambda i: vals[i])
    return ml.line_payload([ml.per_label(p) for p in per], vals, labs, hi, spec.get("name", ""), zero=True), vals + [round(v, 1) for v in vals]


def segment_payload(spec, docs):
    ref, data = _need(spec, docs)
    gs = data.get("groups") or []
    if not gs:
        raise dc.DeckError(f"chart bars: '{ref}' không có nhóm nào")
    items, nums = [], []
    for g in gs[:6]:
        items.append({"name": ml.rename(spec, str(g["value"])), "v": g["rate"] * 100, "lab": ml.rate(g["rate"], 1),
                      "subs": [f"{dc.vn(g['rows'], 0)} ca"]})
        nums += [g["rate"] * 100, g["rows"]]
    hl = spec.get("highlight")
    names = [it["name"] for it in items]
    hi = names.index(hl) if hl in names else max(range(len(items)), key=lambda i: items[i]["v"])
    return ml.bars_payload(items, hi), nums


def importance_payload(spec, docs):
    ref, data = _need(spec, docs)
    items = sorted(data or [], key=lambda it: it["rank"])[: int(spec.get("top", 5))]
    if not items:
        raise dc.DeckError("chart gun: diagnostic.importance không có cột nào")
    cols, nums = [], []
    for it in items:
        cols.append({"key": it["feature"], "name": ml.clip(ml.rename(spec, it["feature"]), {5: 14, 6: 12}.get(len(items), 16)), "v": float(it["drop_auc"]),
                     "lab": dc.sg(it["drop_auc"], 3), "sub": f"hạng {it['rank']}", "hot": False})
        nums += [it["drop_auc"], round(it["drop_auc"], 3)]
    hl = spec.get("highlight")
    hl = [hl] if isinstance(hl, str) else (hl or [items[0]["feature"]])
    for c in cols:
        c["hot"] = c["key"] in hl or c["name"] in hl
    return ml.gun_payload(cols), nums


def models_payload(spec, docs):
    P = R_of(docs)["predictive"]
    items, nums = [], []
    for m in sorted(P.get("models") or [], key=lambda m: m["rank"]):
        items.append({"name": ml.rename(spec, m["model"]), "v": float(m["score"]), "lab": auc(m["score"]),
                      "subs": [f"ROC {auc(m['roc_auc'])}"]})
        nums += [m["score"], m["roc_auc"], m["score_valid"]]
    if P.get("rule_score") is not None:
        items.append({"name": ml.rename(spec, "Luật đang dùng"), "v": float(P["rule_score"]), "lab": auc(P["rule_score"]), "subs": ["mốc"]})
        nums.append(P["rule_score"])
    items.append({"name": ml.rename(spec, "Đoán lớp đa số"), "v": float(P["majority_score"]), "lab": auc(P["majority_score"]), "subs": ["mốc"]})
    nums.append(P["majority_score"])
    names = [it["name"] for it in items]
    win = ml.rename(spec, P["winner"])
    return ml.bars_payload(items, names.index(win) if win in names else 0), nums


def lift_payload(spec, docs):
    ref, data = _need(spec, docs)
    P = R_of(docs)["predictive"]
    if not data:
        raise dc.DeckError("chart lift: predictive.lift trống")
    cols, nums = [], []
    for g in data:
        cols.append({"lab": str(g["group"]), "v": g["rate"] * 100, "v_lab": ml.rate(g["rate"], 0), "lift_lab": "×" + dc.vn(g["lift"], 1),
                     "cum_lab": ml.ppct(g["cum_capture_pct"], 0), "hot": g["group"] == 1})
        nums += [g["rate"] * 100, g["lift"], g["cum_capture_pct"], g["rows"], g["positives"]]
    prev = (P.get("split") or {}).get("test", {}).get("positive_rate")
    return {"cols": cols, "prev": prev * 100 if prev is not None else None,
            "prev_lab": f"Tỷ lệ chung {ml.rate(prev, 0)}" if prev is not None else "",
            "y_name": "Tỷ lệ thật theo nhóm (1 = xác suất cao nhất)"}, nums + ([prev * 100] if prev is not None else [])


def threshold_payload(spec, docs):
    ref, data = _need(spec, docs)
    alts = data.get("alternatives") or []
    if not alts:
        raise dc.DeckError("chart threshold: predictive.threshold.alternatives trống")
    groups, nums = [], []
    names = {"chosen": "Ngưỡng đã chọn", "max_f1": "F1 cao nhất", "half": "Ngưỡng 0,5"}
    for a in alts:
        t = a.get("test") or {}
        prof = t.get("profit")
        groups.append({"name": names.get(a["key"], cap(a.get("name", ""))), "thr_lab": f"ngưỡng {dc.vn(a['value'], 2)}",
                       "hot": a["key"] == "chosen",
                       "bars": [{"v": t["precision"] * 100, "lab": ml.rate(t["precision"], 1)}, {"v": t["recall"] * 100, "lab": ml.rate(t["recall"], 1)}],
                       "profit_lab": ml.money(prof) if prof is not None else f"F1 {dc.vn(t.get('F1', 0), 2)}",
                       "flag_lab": f"chọn {dc.vn(t['flagged'], 0)} ca"})
        nums += [a["value"], t["precision"] * 100, t["recall"] * 100, t["flagged"], t.get("F1", 0)] + ([prof] if prof is not None else [])
    return {"groups": groups, "bar_names": ("Precision · báo trúng", "Recall · bắt được")}, nums


def cap(s):
    return ml.cap(s)


def profit_payload(spec, docs):
    ref, data = _need(spec, docs)
    R = R_of(docs)
    curve = data.get("profit_curve") or []
    if len(curve) < 3:
        raise dc.DeckError("chart profit: prescriptive.profit.profit_curve cần ít nhất 3 điểm")
    pts = [(c["calls"], c["expected_profit"] / 1e6) for c in curve]
    X = X_of(R)
    cp = X.get("capacity") or {}
    capd = None
    if cp.get("limit") is not None:
        capd = {"x": cp["calls"], "y": cp["expected_profit"] / 1e6, "lab": f"Năng lực {dc.vn(cp['limit'], 0)} {cp.get('unit', '')}",
                "val_lab": ml.money(cp["expected_profit"])}
    bk = data.get("best_k") or {}
    best = ({"x": bk["calls"], "y": bk["expected_profit"] / 1e6,
             "lab": f"Đỉnh {dc.vn(bk['calls'], 0)} người · {ml.money(bk['expected_profit'])}"} if bk else None)
    xmax = max(c for c, _ in pts)
    step = 100 if xmax > 300 else 50
    ticks = [(x, dc.vn(x, 0)) for x in range(0, int(xmax) + 1, step)]
    last = curve[-1]
    nums = [c["expected_profit"] for c in curve] + [c["calls"] for c in curve]
    nums += [cp.get("limit", 0), cp.get("calls", 0), cp.get("expected_profit", 0), bk.get("calls", 0), bk.get("expected_profit", 0)]
    return {"pts": pts, "cap": capd, "best": best, "xticks": ticks, "x_name": "số người liên hệ (xếp theo lợi nhuận kỳ vọng)",
            "end": f"Gọi cả {dc.vn(last['calls'], 0)} người: {ml.money(last['expected_profit'])}",
            "line_name": "Lợi nhuận kỳ vọng cộng dồn · triệu đồng"}, nums


def compare_payload(spec, docs):
    ref, data = _need(spec, docs)
    R = R_of(docs)
    X = X_of(R)
    sf = data.get("scoring_file") or {}
    cp = X.get("capacity") or {}
    rows, nums = [], []
    if sf and cp:
        series = [(f"Model · {dc.vn(cp['calls'], 0)} người", cp, "accent", True)]
        if sf.get("rule"):
            series.append((f"Luật đang dùng · {dc.vn(sf['rule']['calls'], 0)}", sf["rule"], "onblue2", False))
        if sf.get("random_same_k"):
            series.append((f"Ngẫu nhiên · {dc.vn(sf['random_same_k']['calls'], 0)}", sf["random_same_k"], "rule2", False))
        if sf.get("call_all"):
            series.append((f"Gọi tất cả · {dc.vn(sf['call_all']['calls'], 0)}", sf["call_all"], "rule2", False))
        for key, name, f, k in (("expected_profit", "Lợi nhuận kỳ vọng · triệu đồng", lambda v: ml.money(v), 1e-6),
                                ("expected_positives", "Khách rời mạng có trong danh sách (kỳ vọng)", ml.num1, 1)):
            ss = [{"name": nm, "v": float(d[key]) * k, "lab": f(d[key]), "col": col, "hot": hot} for nm, d, col, hot in series if d.get(key) is not None]
            rows.append({"name": name, "series": ss})
            nums += [d[key] for _, d, _, _ in series if d.get(key) is not None]
    else:
        tp = data.get("test_period") or {}
        series = [("Model", tp.get("model") or {}, "accent", True), ("Luật đang dùng", tp.get("rule") or {}, "onblue2", False),
                  ("Gọi tất cả", tp.get("call_all") or {}, "rule2", False)]
        ss = [{"name": nm, "v": float(d["profit"]) / 1e6, "lab": ml.money(d["profit"]), "col": col, "hot": hot}
              for nm, d, col, hot in series if d.get("profit") is not None]
        if not ss:
            raise dc.DeckError("chart compare: scoring_results.json không có số để so (compare.scoring_file hoặc test_period)")
        rows.append({"name": "Lợi nhuận ước tính trên đoạn kiểm tra · triệu đồng", "series": ss})
        nums += [d["profit"] for _, d, _, _ in series if d.get("profit") is not None]
    return {"rows": rows}, nums


def calllist_payload(spec, docs):
    ref, data = _need(spec, docs)
    top = (data.get("top") or [])[: int(spec.get("top", 10))]
    if not top:
        raise dc.DeckError("chart calllist: prescriptive.ranking.top trống")
    idc = next((k for k in top[0] if k not in META_KEYS and not k.endswith("_month") and k != "snapshot"), "id")
    has_profit = any("expected_profit" in r for r in top)
    cols = [{"head": "#", "w": 44, "align": "c"}, {"head": "MÃ", "w": 120, "align": "l"},
            {"head": "XÁC SUẤT", "w": 140, "align": "l", "bar": True}, {"head": "NHÓM RỦI RO", "w": 110, "align": "c"}]
    if has_profit:
        cols.append({"head": "LỢI NHUẬN KỲ VỌNG", "w": 160, "align": "r"})
    cols.append({"head": "GỌI", "w": 660 - sum(c["w"] for c in cols), "align": "c", "hot_col": True})
    rows, nums = [], []
    for r in top:
        cells = [str(r["rank"]), str(r.get(idc, "")), ml.rate(r["probability"], 0), str(r.get("risk_group", ""))]
        if has_profit:
            cells.append(dc.vn(r.get("expected_profit", 0), 0) + " đ")
        called = bool(r.get("call", r.get("decision")))
        cells.append("Gọi" if called else "Không")
        rows.append({"cells": cells, "bars": [None, None, r["probability"], None] + ([None] if has_profit else []) + [None], "hot": called})
        nums += [r["probability"] * 100, r["rank"], r.get("expected_profit", 0)]
    rk = data
    cp = X_of(R_of(docs)).get("capacity") or {}
    note = (f"Danh sách gọi {dc.vn(cp['calls'], 0)} người theo năng lực, kỳ vọng giữ được {ml.num1(cp.get('expected_saved', 0))} khách"
            if cp.get("calls") is not None else f"{dc.vn(rk.get('flagged', 0), 0)} ca vượt ngưỡng {dc.vn(rk.get('threshold', 0), 2)}")
    return {"cols": cols, "rows": rows, "note": note}, nums + [cp.get("calls", 0), cp.get("expected_saved", 0)]


def chart_payload(spec, docs):
    kind, ref = spec.get("kind"), str(spec.get("ref", ""))
    if kind == "line" and ref.startswith("scoring.descriptive.by_period"):
        return period_payload(spec, docs)
    if kind == "bars" and ref.startswith("scoring.descriptive.segments"):
        return segment_payload(spec, docs)
    if kind == "bars" and ref.startswith("scoring.predictive.models"):
        return models_payload(spec, docs)
    if kind == "gun" and ref.startswith("scoring.diagnostic.importance"):
        return importance_payload(spec, docs)
    if kind == "lift":
        return lift_payload(spec, docs)
    if kind == "threshold":
        return threshold_payload(spec, docs)
    if kind == "profit":
        return profit_payload(spec, docs)
    if kind == "compare":
        return compare_payload(spec, docs)
    if kind == "calllist":
        return calllist_payload(spec, docs)
    raise dc.DeckError(f"chart kind '{kind}' với ref '{ref}' không dùng được với scoring_results.json "
                       "(line ← descriptive.by_period, bars ← descriptive.segments.N hoặc predictive.models, gun ← diagnostic.importance, "
                       "lift, threshold, profit, compare, calllist)")


# ── dựng khung story_arc_scoring.json ───────────────────────────────────────
def scaffold(docs):
    R = R_of(docs)
    D, G, P, X = R["descriptive"], R["diagnostic"], R["predictive"], X_of(R)
    proj = R.get("project") or "project"
    tgt = R.get("target")
    cut = ml.dmy(R["data_cutoff"]) if R.get("data_cutoff") else "—"
    metric, score, win = "PR-AUC", P["score"], P["winner"]
    tt = P.get("test_at_threshold") or {}
    thr = P.get("threshold") or {}
    sc = P.get("scored") or {}
    cp = X.get("capacity") or {}
    rk = X.get("ranking") or {}
    imp = sorted(G.get("importance") or [], key=lambda it: it["rank"])
    src = f"Nguồn: {proj} · dữ liệu tới {cut} · {win} · {metric} {auc(score)} đoạn kiểm tra"
    slides = []
    # 01 cover
    rows = [{"label": ml.clip(f"Vượt ngưỡng {dc.vn(thr['value'], 2)}" if thr.get("value") is not None else "Vượt ngưỡng", 16),
             "value": dc.vn(sc.get("flagged", 0), 0)}]
    if cp.get("calls") is not None:
        rows.append({"label": "Danh sách gọi", "value": dc.vn(cp["calls"], 0)})
    exp = cp.get("expected_positives") if cp.get("calls") is not None else sc.get("expected_positives_flagged")
    if exp is not None:                    # kỳ vọng xảy ra trong đúng danh sách ở dòng trên
        rows.append({"label": "Kỳ vọng xảy ra", "value": ml.num1(exp)})
    panel = {"icon": "users", "badge": "SCORING", "badge_right": f"{dc.vn(sc.get('rows', 0), 0)} CA" if sc.get("rows") else "",
             "caption": "Khả năng xảy ra", "rows": rows[:3],
             "cta": (f"Lợi nhuận {ml.money_short(cp['expected_profit'])}" if cp.get("expected_profit") is not None else f"{metric} {auc(score)}")}
    aud = str(X.get("audience") or "").rstrip(".")
    slides.append({"layout": "cover", "brand": f"{TODO} tên đơn vị · ngành", "tag": ml.clip(f"Scoring · {tgt}", 40),
                   "report_name": f"{TODO} 2 dòng, cách bằng \\n, cụm nhấn trong ==...==", "sub": f"{TODO} một câu có số",
                   "panel": panel,
                   "stats": [{"icon": "chart-column", "label": f"{metric} đoạn kiểm tra", "value": auc(score),
                              "note": f"{win} · mốc {auc(P['baseline_score'])}"},
                             {"label": f"Bắt được ở ngưỡng {dc.vn(thr.get('value', 0), 2)}", "value": ml.rate(tt.get("recall", 0), 0),
                              "side": f"Precision\n{ml.rate(tt.get('precision', 0), 0)}",
                              "note": ml.clip(f"{dc.vn(tt.get('flagged', 0), 0)} ca được chọn trên đoạn kiểm tra", 36)}],
                   "meta": [{"label": "Prepared by", "value": f"{TODO} lấy từ CLAUDE.md hoặc hỏi"},
                            {"label": "Presented to", "value": aud if aud and len(aud) <= 46 else f"{TODO} rút gọn: {aud or 'hỏi'}"},
                            {"label": "Data cutoff", "value": cut},
                            {"label": "Scored", "value": f"{dc.vn(sc.get('rows', 0), 0)} ca mới"}]})
    # 02 exec summary
    gov = (f"Trong {dc.vn(D['rows'], 0)} ca lịch sử, {ml.rate(D['positive_rate'], 0)} thuộc lớp quan tâm. {win} xếp hạng với {metric} "
           f"{auc(score)} trên đoạn kiểm tra, gấp {dc.vn(P['lift_vs_prevalence'], 1)} lần tỷ lệ chung. {TODO} câu về việc cần làm.")
    pillars = [
        {"label": "01 · Descriptive", "role": "bad", "head": TODO, "text": TODO, "value": ml.rate(D["positive_rate"], 0),
         "value_label": "Tỷ lệ lịch sử"},
        {"label": "02 · Diagnostic", "role": "act", "head": TODO, "text": TODO, "value": auc(imp[0]["drop_auc"]) if imp else "0",
         "value_label": "Mức giảm ROC-AUC"},
        {"label": "03 · Predictive", "role": "good" if P.get("beats_baseline") else "bad", "head": TODO, "text": TODO,
         "value": auc(score), "value_label": ml.clip(f"{metric} {win}", 28)},
        {"label": "04 · Prescriptive", "role": "act", "head": TODO, "text": TODO,
         "value": ml.money_short(cp["expected_profit"]) if cp.get("expected_profit") is not None else ml.rate(tt.get("recall", 0), 0),
         "value_label": "Lợi nhuận danh sách" if cp.get("expected_profit") is not None else "Bắt được ở ngưỡng"}]
    slides.append({"layout": "exec_summary", "kicker": ["Executive summary", "Answer first"],
                   "title": f"{TODO} câu trả lời ngắn có số, đúng một ==cụm nhấn==", "governing": gov, "pillars": pillars})
    te = (P.get("split") or {}).get("test") or {}
    slides.append({"layout": "framework", "kicker": ["Approach", "Bốn câu hỏi phân tích"],
                   "columns": [{"head": "Chuyện gì đã xảy ra?", "text": "Tỷ lệ xảy ra theo kỳ và theo nhóm khách.", "go": ""},
                               {"head": "Vì sao?", "text": "Cột nào giúp model xếp hạng nhiều nhất.", "go": ""},
                               {"head": "Sắp tới thế nào?", "text": f"So {len(P.get('models') or [])} model với mốc, xếp 10 nhóm theo xác suất.", "go": ""},
                               {"head": "Nên làm gì?", "text": "Chọn ngưỡng theo chi phí, cắt theo năng lực, ra danh sách liên hệ.", "go": ""}],
                   "definitions_label": "Phạm vi và giả định",
                   "definitions": [
                       {"head": "Mốc dữ liệu", "text": f"{dc.vn(D['rows'], 0)} ca có nhãn, kỳ chụp đến hết {cut}."},
                       {"head": "Lớp quan tâm", "text": ml.clip(str(D.get("positive_text") or f"{tgt} = {R.get('positive_label')}").rstrip(".") + ".", 110)},
                       {"head": "Đoạn kiểm tra", "text": f"{dc.vn(te.get('rows', 0), 0)} ca, kỳ {ml.span(te)}, model không thấy khi học."},
                       {"head": "Ngưỡng", "text": ml.clip(f"{dc.vn(thr.get('value', 0), 2)}: {thr.get('name', '')}, chọn trên đoạn kiểm định.", 110)}]})
    idx = {}
    bp = D.get("by_period") or []
    if len(bp) >= 2:
        idx["desc"] = len(slides) + 1
        slides.append(ml.insight(["Descriptive", "Base rate"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 "Tỷ lệ lớp quan tâm theo kỳ chụp, 12 kỳ gần nhất · %",
                                 {"kind": "line", "ref": "scoring.descriptive.by_period", "last": 12}, "Tỷ lệ chung",
                                 f"LỊCH SỬ {ml.rate(D['positive_rate'], 1)} · ĐOẠN KIỂM TRA {ml.rate(te.get('positive_rate', 0), 1)}",
                                 [{"v": ml.rate(D["positive_rate"], 1), "l": "Tỷ lệ chung lịch sử"},
                                  {"v": ml.rate(te.get("positive_rate", 0), 1), "l": "Tỷ lệ đoạn kiểm tra"}]))
    sg = D.get("segments") or []
    if sg and sg[0].get("groups"):
        idx.setdefault("desc", len(slides) + 1)
        g0 = sg[0]
        hiG = max(g0["groups"], key=lambda g: g["rate"])
        loG = min(g0["groups"], key=lambda g: g["rate"])
        slides.append(ml.insight(["Descriptive", "By group"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"Tỷ lệ lớp quan tâm theo nhóm {g0['feature']} · %",
                                 {"kind": "bars", "ref": "scoring.descriptive.segments.0"}, ml.clip(f"Theo {g0['feature']}", 40),
                                 ml.clip(f"CAO NHẤT {ml.rate(hiG['rate'], 0)} · THẤP NHẤT {ml.rate(loG['rate'], 0)}", 54),
                                 [{"v": ml.rate(hiG["rate"], 0), "l": ml.clip(f"Nhóm {hiG['value']}", 28)},
                                  {"v": ml.rate(loG["rate"], 0), "l": ml.clip(f"Nhóm {loG['value']}", 28)}]))
    if imp:
        idx["diag0"] = len(slides) + 1
        sec = imp[1] if len(imp) > 1 else imp[0]
        slides.append(ml.insight(["Diagnostic", "Drivers"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"ROC-AUC giảm khi xáo từng cột, {win} trên đoạn kiểm tra",
                                 {"kind": "gun", "ref": "scoring.diagnostic.importance", "top": 5}, "Mức ảnh hưởng",
                                 f"ROC-AUC GỐC {auc(P['roc_auc'])}",
                                 [{"v": auc(imp[0]["drop_auc"]), "l": ml.clip(imp[0]["feature"], 28)},
                                  {"v": auc(sec["drop_auc"]), "l": ml.clip(sec["feature"], 28)}]))
    idx["pred"] = len(slides) + 1
    at = P.get("accuracy_trap") or {}
    slides.append(ml.insight(["Predictive", "Model vs baseline"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                             f"{metric} đoạn kiểm tra theo model và mốc (cao là tốt)",
                             {"kind": "bars", "ref": "scoring.predictive.models"}, f"{win} · độ tin cậy {P.get('confidence', '')}",
                             ml.clip(f"ACCURACY {ml.rate(at.get('model_accuracy', 0), 0)} · ĐOÁN BỪA {ml.rate(at.get('majority_accuracy', 0), 0)}", 54),
                             [{"v": dc.vn(P["lift_vs_prevalence"], 1) + " lần", "l": "So với tỷ lệ chung"},
                              {"v": ml.rate(at.get("model_accuracy", 0), 0), "l": ml.clip(f"Accuracy, đoán bừa {ml.rate(at.get('majority_accuracy', 0), 0)}", 28)}]))
    lf = P.get("lift") or []
    if lf:
        c2 = lf[1] if len(lf) > 1 else lf[0]
        slides.append(ml.insight(["Predictive", "Lift"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 "Tỷ lệ thật theo 10 nhóm xác suất trên đoạn kiểm tra · %",
                                 {"kind": "lift", "ref": "scoring.predictive.lift"}, "Xếp hạng",
                                 ml.clip(f"NHÓM 1 GẤP {dc.vn(lf[0]['lift'], 1)} LẦN TỶ LỆ CHUNG", 54),
                                 [{"v": ml.rate(lf[0]["rate"], 0), "l": "Tỷ lệ thật ở nhóm 1"},
                                  {"v": ml.ppct(c2["cum_capture_pct"], 0), "l": "Bắt được trong 2 nhóm đầu"}]))
    idx["pres0"] = len(slides) + 1
    slides.append(ml.insight(["Prescriptive", "Threshold"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                             "Ba ngưỡng trên đoạn kiểm tra: precision, recall, số ca chọn, lợi nhuận ước tính",
                             {"kind": "threshold", "ref": "scoring.predictive.threshold"}, "Chọn ngưỡng",
                             ml.clip(f"NGƯỠNG {dc.vn(thr.get('value', 0), 2)} · {str(thr.get('name', '')).upper()}", 54),
                             [{"v": dc.vn(thr.get("value", 0), 2), "l": "Ngưỡng đã chọn"},
                              {"v": ml.rate(tt.get("recall", 0), 0), "l": "Bắt được ca thật"}]))
    pf = X.get("profit") or {}
    if has(R, "profit") and pf.get("profit_curve"):
        bk = pf.get("best_k") or {}
        k1 = ({"v": ml.money_short(cp["expected_profit"]), "l": ml.clip(f"Gọi {dc.vn(cp['calls'], 0)} người (năng lực)", 28)} if cp else
              {"v": ml.money_short(bk.get("expected_profit", 0)), "l": "Lợi nhuận ở đỉnh"})
        slides.append(ml.insight(["Prescriptive", "Expected profit"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"Lợi nhuận kỳ vọng cộng dồn theo số người liên hệ, {dc.vn(sc.get('rows', 0), 0)} ca cần chấm · triệu đồng",
                                 {"kind": "profit", "ref": "scoring.prescriptive.profit"}, "Lợi nhuận kỳ vọng",
                                 ml.clip(f"ĐỈNH {dc.vn(bk.get('calls', 0), 0)} NGƯỜI · {ml.money(bk.get('expected_profit', 0)).upper()}", 54),
                                 [k1, {"v": dc.vn(bk.get("calls", 0), 0), "l": "Số người ở đỉnh lợi nhuận"}]))
    cmpd = X.get("compare") or {}
    if has(R, "compare") and cmpd:
        rnd = (cmpd.get("scoring_file") or {}).get("random_same_k") or {}
        slides.append(ml.insight(["Prescriptive", "Versus other choices"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 "Danh sách của model so với luật đang dùng, gọi ngẫu nhiên, gọi tất cả",
                                 {"kind": "compare", "ref": "scoring.prescriptive.compare"}, "So với cách chọn khác",
                                 ml.clip(f"NGẪU NHIÊN {ml.money(rnd.get('expected_profit', 0)).upper()}", 54) if rnd else "SO TRÊN ĐOẠN KIỂM TRA",
                                 [{"v": ml.money_short(cp.get("expected_profit", 0)) if cp else ml.money_short(tt.get("profit", 0)), "l": "Lợi nhuận kỳ vọng · model"},
                                  {"v": ml.money_short(rnd.get("expected_profit", 0)), "l": "Gọi ngẫu nhiên cùng số người"}]))
    if has(R, "ranking") and rk.get("top"):
        k = [{"v": dc.vn(cp["calls"], 0), "l": "Người trong danh sách gọi"},
             {"v": ml.num1(cp.get("expected_saved", 0)), "l": "Khách kỳ vọng giữ được"}] if cp else \
            [{"v": dc.vn(rk.get("flagged", 0), 0), "l": "Ca vượt ngưỡng"},
             {"v": ml.num1(rk.get("expected_positives_flagged", 0)), "l": "Ca kỳ vọng xảy ra"}]
        slides.append(ml.insight(["Action", "Call list"], f"{TODO} kết luận có số, một ==cụm nhấn==",
                                 f"10 ca xếp đầu theo khả năng xảy ra, {dc.vn(sc.get('rows', 0), 0)} ca cần chấm",
                                 {"kind": "calllist", "ref": "scoring.prescriptive.ranking", "top": 10}, "Danh sách liên hệ",
                                 ml.clip(f"{dc.vn(rk.get('flagged', 0), 0)} CA VƯỢT NGƯỠNG {dc.vn(rk.get('threshold', 0), 2)}", 54), k))
    idx["recs"] = len(slides) + 1
    slides.append({"layout": "recs", "kicker": ["Action", "Recommendations"],
                   "rows": [{"head": f"{TODO} câu hành động.", "text": TODO, "owner": TODO, "priority": "P1", "due": TODO}
                            for _ in range(4)],
                   "bottomline": f"{TODO} một câu có số, so giữ nguyên với làm theo khuyến nghị"})
    slides.append({"layout": "appendix", "kicker": ["Appendix", "Model & data notes"], "title": "Lưu ý mô hình và dữ liệu",
                   "notes": notes(R),
                   "trace": f"**{proj}/data** → **risk-scoring {R.get('run_id', '')}** ({win}) → "
                            f"**scoring/scoring_results.json** → **story_arc_scoring.json** → **deck**"})
    ml.go_links(slides, idx)
    return {"schema": dc.SCHEMA, "input": SOURCE, "status": "draft", "file_name": f"{proj}_scoring-deck",
            "source": src[:110], "slides": slides}


def notes(R):
    P, G, X = R["predictive"], R["diagnostic"], X_of(R)
    conf = {"cao": "độ tin cậy cao", "vừa": "độ tin cậy vừa", "thấp": "độ tin cậy thấp"}.get(P.get("confidence"), "độ tin cậy thấp")
    out = [f"{P['winner']} thắng: PR-AUC kiểm tra {auc(P['score'])}, mốc {P['baseline_model']} {auc(P['baseline_score'])}, ROC-AUC "
           f"{auc(P['roc_auc'])}. Số liệu: **{conf}**."]
    cal = P.get("calibration") or {}
    if cal.get("method"):
        out.append(f"Xác suất đã hiệu chỉnh ({cal['method']}): ECE kiểm định {dc.vn(cal['ece_valid_before'], 3)} → "
                   f"{dc.vn(cal['ece_valid_after'], 3)}, kiểm tra {dc.vn(cal['ece_test'], 3)}. Số liệu: **không lệch**.")
    lk = G.get("leakage") or {}
    sus = [s for s in lk.get("suspects") or [] if s.get("excluded")]
    if lk.get("only_history") or sus:
        out.append("Cột không dùng vì chỉ có sau sự việc hoặc nghi rò rỉ: "
                   + ", ".join(list(lk.get("only_history") or []) + [f"{s['col']} (AUC một mình {auc(s['auc_alone'])})" for s in sus])
                   + ". Số liệu: **không lệch**.")
    dr = G.get("dropped_rows") or {}
    if dr.get("duplicates"):
        out.append(f"Bỏ {dc.vn(dr['duplicates'], 0)} dòng trùng trong lần chạy, không sửa data/. Số liệu: **không lệch**.")
    fx = G.get("data_fixes") or []
    if fx:
        how = {"number": "đổi sang số", "blank": "trống, điền trung vị", "category": "gộp nhãn"}
        out.append("Sửa trong lần chạy: " + ", ".join(f"{f['col']} {dc.vn(f['cells'], 0)} ô {how.get(f.get('fix'), 'sửa')}".rstrip()
                                                   for f in fx[:4]) + ". Số liệu: **không lệch**.")
    nt = P.get("near_tie") or {}
    if nt.get("is_near_tie"):
        out.append(f"{P['winner']} và {nt.get('second')} gần hoà: thứ hạng có thể đảo ở lần khác. Số liệu: **cả hai chiều**.")
    um = P.get("unavailable_models") or []
    if um:
        out.append("Model không chạy: " + ", ".join(f"{m.get('model_name')} ({m.get('reason')})" for m in um) + ". Số liệu: **không lệch**.")
    return ml.finish_notes(out, ml.skip_notes(X))


# ── bảng số cho người viết chữ ───────────────────────────────────────────────
def facts(story, docs):
    R = R_of(docs)
    D, G, P, X = R["descriptive"], R["diagnostic"], R["predictive"], X_of(R)
    L = ["## Bảng số (đã định dạng kiểu Việt, chép thẳng vào chữ)", "",
         f"Project {R.get('project')} · lần chạy {R.get('run_id')} · dữ liệu tới {ml.dmy(R['data_cutoff']) if R.get('data_cutoff') else '—'} · "
         f"nhãn `{R.get('target')}` = {R.get('positive_label')} ({D.get('positive_text') or 'lớp quan tâm'})", "",
         "Descriptive:",
         f"- {dc.vn(D['rows'], 0)} ca có nhãn · {dc.vn(D['positives'], 0)} ca lớp quan tâm · tỷ lệ {ml.rate(D['positive_rate'], 1)}"]
    bp = D.get("by_period") or []
    if bp:
        L.append("- Theo kỳ (12 kỳ cuối): " + " · ".join(f"{ml.per_label(r['period'])} {ml.rate(r['positive_rate'], 1)}" for r in bp[-12:]))
    for s in D.get("segments") or []:
        L.append(f"- Theo {s['feature']}: " + " · ".join(f"{g['value']} {ml.rate(g['rate'], 1)} ({dc.vn(g['rows'], 0)} ca)" for g in s["groups"]))
    L += ["", "Diagnostic:"]
    for it in sorted(G.get("importance") or [], key=lambda it: it["rank"])[:8]:
        L.append(f"- {it['rank']}. {it['feature']}: ROC-AUC giảm {auc(it['drop_auc'])}")
    lk = G.get("leakage") or {}
    for s in lk.get("suspects") or []:
        L.append(f"- Nghi rò rỉ {s['col']}: AUC một mình {auc(s['auc_alone'])} · {'đã loại' if s.get('excluded') else 'đang dùng'}")
    if lk.get("only_history"):
        L.append("- Chỉ có trong lịch sử, đã loại: " + ", ".join(lk["only_history"]))
    dr = G.get("dropped_rows") or {}
    if any(dr.values()):
        L.append("- Bỏ dòng: " + " · ".join(f"{k} {dc.vn(v, 0)}" for k, v in dr.items() if v))
    sp = P.get("split") or {}
    L += ["", "Predictive:",
          f"- Thắng {P['winner']} · PR-AUC kiểm tra {auc(P['score'])} (kiểm định {auc(P['score_valid'])}) · ROC-AUC {auc(P['roc_auc'])} · "
          f"mốc {P['baseline_model']} {auc(P['baseline_score'])} · hơn {auc(P['improvement_pp'])} điểm · gấp {dc.vn(P['lift_vs_prevalence'], 1)} lần tỷ lệ chung · tin cậy {P.get('confidence')}",
          "- Xếp hạng: " + " · ".join(f"{m['rank']}. {m['model']} {auc(m['score'])}" for m in P.get("models") or []),
          f"- Mốc: đoán lớp đa số {auc(P['majority_score'])}" + (f" · luật đang dùng {auc(P['rule_score'])}" if P.get("rule_score") is not None else ""),
          f"- Chia {sp.get('kind')}: " + " · ".join(f"{k} {dc.vn((sp.get(k) or {}).get('rows', 0), 0)} ca ({ml.rate((sp.get(k) or {}).get('positive_rate', 0), 1)})"
                                                    for k in ("train", "valid", "test"))]
    at = P.get("accuracy_trap") or {}
    if at:
        L.append(f"- Bẫy accuracy: đoán toàn lớp đông hơn {ml.rate(at['majority_accuracy'], 1)} · model {ml.rate(at['model_accuracy'], 1)}")
    for a in (P.get("threshold") or {}).get("alternatives") or []:
        t = a.get("test") or {}
        L.append(f"- {ml.cap(a['name'])} ({dc.vn(a['value'], 2)}): chọn {dc.vn(t['flagged'], 0)} ca · precision {ml.rate(t['precision'], 1)} · "
                 f"recall {ml.rate(t['recall'], 1)} · F1 {dc.vn(t['F1'], 3)}" + (f" · lợi nhuận {ml.money(t['profit'])}" if t.get("profit") is not None else ""))
    for g in (P.get("lift") or [])[:3]:
        L.append(f"- Lift nhóm {g['group']}: tỷ lệ {ml.rate(g['rate'], 1)} · gấp {dc.vn(g['lift'], 2)} · cộng dồn bắt được {ml.ppct(g['cum_capture_pct'], 1)}")
    sc = P.get("scored") or {}
    if sc:
        L.append(f"- Chấm {dc.vn(sc['rows'], 0)} ca: vượt ngưỡng {dc.vn(sc['flagged'], 0)} · kỳ vọng {ml.num1(sc['expected_positives'])} ca xảy ra "
                 f"({ml.num1(sc['expected_positives_flagged'])} trong nhóm vượt ngưỡng)")
    L += ["", f"Prescriptive · quyết định: {X.get('decision') or 'chưa có'}"]
    pf = X.get("profit") or {}
    if pf:
        L.append(f"- Lợi nhuận mỗi ca = {pf.get('method')} · liên hệ {dc.vn(pf['contact_cost'], 0)} đồng · giữ được {ml.rate(pf['retention_rate'], 0)} · "
                 f"{(pf.get('offer') or {}).get('text', '')} · giá trị {(pf.get('value') or {}).get('text', '')}")
        bk = pf.get("best_k") or {}
        L.append(f"- Ngưỡng có lời: {dc.vn(pf.get('eligible', 0), 0)} ca · đỉnh {dc.vn(bk.get('calls', 0), 0)} người {ml.money(bk.get('expected_profit', 0))} · "
                 f"lợi nhuận kiểm định {ml.money(pf.get('threshold_valid_profit', 0))}, kiểm tra {ml.money(pf.get('threshold_test_profit', 0))}")
    cp = X.get("capacity") or {}
    if cp:
        L.append(f"- Năng lực {dc.vn(cp['limit'], 0)} {cp.get('unit', '')}: gọi {dc.vn(cp['calls'], 0)} · lợi nhuận kỳ vọng {ml.money(cp['expected_profit'])} · "
                 f"kỳ vọng {ml.num1(cp['expected_positives'])} ca xảy ra, giữ được {ml.num1(cp['expected_saved'])} · chi phí {ml.money(cp['cost'])}")
    sf = (X.get("compare") or {}).get("scoring_file") or {}
    for k, nm in (("random_same_k", "Ngẫu nhiên"), ("rule", "Luật đang dùng"), ("call_all", "Gọi tất cả")):
        d = sf.get(k)
        if d:
            L.append(f"- {nm}: {dc.vn(d['calls'], 0)} người · lợi nhuận kỳ vọng {ml.money(d['expected_profit'])} · {ml.num1(d['expected_positives'])} ca xảy ra")
    rk = X.get("ranking") or {}
    for r in (rk.get("top") or [])[:5]:
        L.append(f"- Hạng {r['rank']}: {ml.rate(r['probability'], 0)}" + (f" · lợi nhuận kỳ vọng {dc.vn(r['expected_profit'], 0)} đồng" if r.get("expected_profit") is not None else ""))
    for s in X.get("skipped") or []:
        L.append(f"- Bỏ phần {s.get('name')}: thiếu {', '.join((s.get('missing') or []) + (s.get('problems') or []))}")
    return "\n".join(L)


def lint(story, docs):
    return ml.lint_common(story, docs, R_of(docs), SOURCE, NEED, PART_NAMES, REQUIRED)
