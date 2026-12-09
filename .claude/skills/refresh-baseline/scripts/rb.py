# -*- coding: utf-8 -*-
"""refresh-baseline · rb.py

Bản chuẩn (baseline) cho lượt refresh của engine Mission Control. Chỉ dùng thư viện chuẩn của Python.

    python rb.py set      --project projects/<p> --run runs/<run_id>   lấy lượt đã duyệt làm bản chuẩn
    python rb.py match    --project projects/<p>                       so plan.json mới với bản chuẩn
    python rb.py frame    --project projects/<p>                       framing mới = framing chuẩn + kỳ mới
    python rb.py storyline --project projects/<p>                      so khung deck mới với khung deck của bản chuẩn
    python rb.py snapshot --project projects/<p> --run runs/<run_id>   chép plan.json, framing.json (+ story_arc.json) vào chot/
    python rb.py show     --project projects/<p>                       in bản chuẩn đang dùng

Mã thoát: 0 = đi tiếp được · 3 = có điểm khác bản chuẩn, phải dừng ở cổng chờ người duyệt · 1 = lỗi.
Đường dẫn tính từ thư mục đang đứng (gốc engine).
"""
import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

VERSION = "1.1.1"
EXIT_OK, EXIT_FAIL, EXIT_STOP = 0, 1, 3
NEW_QUARTER_MIN = 0.20     # quý mới "đã bắt đầu" khi có dữ liệu ≥ 20% số ngày
FRAMING_KEEP_FROM_DRAFT = ("source", "fingerprint", "date_column", "periods")
FRAMING_DROP = ("status", "_note") + FRAMING_KEEP_FROM_DRAFT

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def save(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def die(msg):
    print(f"LỖI: {msg}")
    return EXIT_FAIL


# ------------------------------------------------------------------ chữ ký action
def signature(a):
    """Một lỗi cùng loại ở cùng cột cho cùng chữ ký, dù mã action (VAL-003…) hay số dòng đổi giữa hai lần chạy."""
    p = a.get("params") or {}
    col = p.get("column") or a.get("column") or ",".join(p.get("columns") or a.get("columns") or [])
    parts = [a.get("operation", ""), str(col)]
    for k in ("predicate", "rule"):
        if p.get(k):
            parts.append(str(p[k]))
    if a.get("operation") == "nullify_value" and "value" in p:
        parts.append(f"value={p['value']}")
    return "|".join(parts)


def paths(project):
    root = Path(project)
    return {"root": root, "plan": root / "log" / "plan.json", "framing": root / "analysis" / "framing.json",
            "baseline": root / "baseline.json", "match": root / "log" / "refresh_match.json",
            "story": root / "reports" / "story_arc.json", "story_match": root / "log" / "refresh_storyline.json",
            "runs": root.parent.parent / "runs"}


# ------------------------------------------------------------------ khung storyline
def skeleton(story):
    """Khung deck = loại slide + lát cắt + nguồn phân tích. Chữ, số, thứ tự finding không tính: lần nào cũng đổi."""
    layouts, dims, sources = set(), set(), set()
    for sl in story.get("slides", []):
        layouts.add(sl.get("layout") or "?")
        c = sl.get("chart") or {}
        for k in ("ref", "ref2"):
            r = c.get(k)
            if not r:
                continue
            parts = str(r).split(".")
            sources.add(parts[0])
            if len(parts) > 2 and parts[1] == "segments":
                dims.add(parts[2])
    return {"layouts": sorted(layouts), "dims": sorted(dims), "sources": sorted(sources),
            "slides": len(story.get("slides", []))}


def has_deck(rj):
    return any(str(o).lower().endswith(".pptx") for o in rj.get("outputs") or [])


def deck_ran(rj):
    """Lượt có làm deck: outputs đã có .pptx, hoặc (lúc snapshot, outputs chưa ghi) bước deck đang/đã chạy."""
    return has_deck(rj) or any(s.get("id") == "deck" and s.get("status") in ("running", "succeeded")
                               for s in rj.get("steps") or [])


def runs_of(project_name, runs_dir):
    out = []
    for f in Path(runs_dir).glob("*/run.json"):
        try:
            j = load(f)
        except Exception:
            continue
        if j.get("project") == project_name:
            out.append((j.get("created_at") or "", f.parent.name, j))
    return sorted(out)


# ------------------------------------------------------------------ set
def cmd_set(a):
    P = paths(a.project)
    run_dir = Path(a.run)
    rj_path = run_dir / "run.json"
    if not rj_path.exists():
        return die(f"không thấy {rj_path}")
    rj = load(rj_path)
    pname = P["root"].name
    if rj.get("project") != pname:
        return die(f"lượt {run_dir.name} thuộc project {rj.get('project')}, không phải {pname}")
    if rj.get("status") != "succeeded":
        return die(f"lượt {run_dir.name} đang {rj.get('status')}; chỉ lượt succeeded mới làm bản chuẩn được")
    chot = run_dir / "chot"
    if (chot / "plan.json").exists() and (chot / "framing.json").exists():
        plan, framing, src = load(chot / "plan.json"), load(chot / "framing.json"), f"{run_dir.as_posix()}/chot/"
    else:
        latest = runs_of(pname, run_dir.parent)
        if not latest or latest[-1][1] != run_dir.name:
            return die(f"lượt {run_dir.name} không còn là lượt mới nhất của {pname} và không có thư mục chot/: "
                       "file làm sạch và framing của nó đã bị lượt sau ghi đè. Chọn lượt mới nhất.")
        if not P["plan"].exists() or not P["framing"].exists():
            return die("thiếu log/plan.json hoặc analysis/framing.json trong project")
        plan, framing, src = load(P["plan"]), load(P["framing"]), f"{P['root'].as_posix()}/ (lượt mới nhất)"
    story = None
    if (chot / "story_arc.json").exists():
        story = load(chot / "story_arc.json")
    elif P["story"].exists() and has_deck(rj):
        latest = runs_of(pname, run_dir.parent)
        if latest and latest[-1][1] == run_dir.name:
            story = load(P["story"])     # lượt mới nhất: deck của nó vẫn nằm trong reports/
    if story and story.get("status") != "approved":
        story = None
    if framing.get("status") != "approved":
        return die("framing.json chưa được duyệt (status khác approved)")
    undecided = [x["action_id"] for x in plan.get("actions", []) if x.get("status") not in ("approved", "rejected")]
    if undecided:
        return die("plan.json còn action chưa quyết: " + ", ".join(undecided))
    decisions, seen = [], set()
    for x in plan.get("actions", []):
        s = signature(x)
        if s in seen:
            continue
        seen.add(s)
        decisions.append({"signature": s, "action_id": x.get("action_id"), "operation": x.get("operation"),
                          "kind": x.get("kind"), "status": x["status"], "issue": x.get("issue", "")})
    kpi = framing.get("kpis", [None])[0]
    label = next((m.get("label") for m in framing.get("metrics", []) if m.get("id") == kpi), kpi)
    base = {
        "version": VERSION, "project": pname, "from_run": run_dir.name, "set_at": now(), "read_from": src,
        "question": rj.get("question"), "kpi_label": label,
        "periods_at_set": framing.get("periods"), "comparison": (framing.get("periods") or {}).get("comparison"),
        "cleaning": decisions,
        "framing": {k: v for k, v in framing.items() if k not in FRAMING_DROP},
        "storyline": skeleton(story) if story else None,
    }
    save(P["baseline"], base)
    na = sum(d["status"] == "approved" for d in decisions)
    print(f"Bản chuẩn: {P['baseline'].as_posix()}")
    print(f"Lấy từ lượt {run_dir.name} ({src})")
    print(f"Làm sạch: {len(decisions)} quyết định ({na} duyệt, {len(decisions) - na} từ chối)")
    print(f"Framing: KPI chính '{label}', so sánh {base['comparison']}, "
          f"{len(base['framing'].get('metrics', []))} chỉ số, {len(base['framing'].get('hypotheses', []))} giả thuyết")
    sk = base["storyline"]
    if sk:
        print(f"Storyline: {sk['slides']} slide, lát cắt {', '.join(sk['dims']) or '–'}")
    else:
        print("Storyline: lượt này không có deck đã duyệt. Lượt refresh đầu tiên sẽ dừng ở cổng storyline; "
              "duyệt xong thì đặt lượt đó làm bản chuẩn.")
    return EXIT_OK


# ------------------------------------------------------------------ match
def cmd_match(a):
    P = paths(a.project)
    if not P["baseline"].exists():
        return die("project chưa có baseline.json: chạy `rb.py set` trước")
    if not P["plan"].exists():
        return die("thiếu log/plan.json: chạy `dq.py assess` trước")
    base, plan = load(P["baseline"]), load(P["plan"])
    skip = a.on_new == "skip"
    known = {d["signature"]: d for d in base.get("cleaning", [])}
    rows, new, now_sigs = [], [], set()
    for x in plan.get("actions", []):
        s = signature(x)
        now_sigs.add(s)
        d = known.get(s)
        ev = x.get("evidence") or {}
        n = ev.get("rows_affected", "")
        if d:
            x["status"] = d["status"]
            rows.append((x["action_id"], "khớp", d["status"], n, x.get("issue", "")))
        else:
            x["status"] = "proposed"
            new.append(x["action_id"])
            rows.append((x["action_id"], "MỚI", "không làm (bỏ qua)" if skip else "chờ duyệt", n, x.get("issue", "")))
    gone = [d for s, d in known.items() if s not in now_sigs]
    save(P["plan"], plan)
    warnings = [f"{r[0]}: {r[4]}" for r in rows if r[1] == "MỚI"] if skip else []
    save(P["match"], {"at": now(), "baseline_run": base.get("from_run"), "on_new": a.on_new, "new": new,
                      "known": [r[0] for r in rows if r[1] == "khớp"], "warnings": warnings,
                      "gone": [d["action_id"] + " · " + d["signature"] for d in gone]})
    print(f"So với bản chuẩn {base.get('from_run')}: {len(rows) - len(new)} action khớp, {len(new)} action mới, "
          f"{len(gone)} quyết định cũ không còn dùng")
    print("")
    print("| Action | So với bản chuẩn | Quyết định | Số dòng | Vấn đề |")
    print("|---|---|---|---|---|")
    for r in sorted(rows, key=lambda r: r[1] != "MỚI"):   # action MỚI lên đầu: đó là phần người duyệt phải quyết
        print(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {str(r[4])[:110]} |")
    if gone:
        print("")
        print("Quyết định trong bản chuẩn không còn xuất hiện lần này: " + "; ".join(d["action_id"] for d in gone))
    print("")
    if new and skip:
        print(f"CẢNH BÁO: {len(new)} action mới ({', '.join(new)}) chưa có trong bản chuẩn. Theo lựa chọn --on-new skip, "
              "lượt này đi tiếp và KHÔNG làm các action đó (để 'proposed'). Ghi cảnh báo vào run.json, report và email.")
        return EXIT_OK
    if new:
        print(f"DỪNG: {len(new)} action mới ({', '.join(new)}) chưa có trong bản chuẩn. "
              "Action khớp đã mang quyết định cũ; action mới đang 'proposed', chờ người duyệt.")
        return EXIT_STOP
    print("ĐI TIẾP: mọi action đều khớp bản chuẩn; plan.json đã mang quyết định cũ.")
    return EXIT_OK


# ------------------------------------------------------------------ frame
def cmd_frame(a):
    P = paths(a.project)
    if not P["baseline"].exists():
        return die("project chưa có baseline.json: chạy `rb.py set` trước")
    if not P["framing"].exists():
        return die("thiếu analysis/framing.json: chạy `kda.py frame --force` trước để có bản nháp kỳ mới")
    base, draft = load(P["baseline"]), load(P["framing"])
    if draft.get("status") == "approved" and draft.get("refresh_of"):
        print("framing.json đã là bản refresh đã áp; không làm lại.")
        return EXIT_OK
    dcol = draft.get("date_column") or base["framing"].get("date_column")
    src = P["root"] / (draft.get("source") or "")
    if not dcol or not src.exists():
        return die("bản nháp thiếu date_column hoặc file source không tồn tại")
    comparison = base.get("comparison") or "yoy"
    per, cov = complete_periods(src, dcol, comparison)
    print("Độ phủ ngày theo quý (quý đủ khi có dữ liệu ≥ 85% số ngày): "
          + " · ".join(f"{k} {v[0]}/{v[1]}" for k, v in list(cov.items())[-6:]))
    stop = []
    if not per:
        return die(f"không tìm được hai quý đủ ngày để so sánh kiểu {comparison}")
    last = last_period(P, P["root"].name)
    cur_label = per["current"]["label"]
    # quý sau kỳ đang báo, có dữ liệu ≥ 20% số ngày (vài dòng lạc ngày trong dữ liệu bẩn không tính)
    newer = [k for k in cov if qkey(k) > qkey(cur_label) and cov[k][0] >= NEW_QUARTER_MIN * cov[k][1]]
    if last and last[0] == cur_label and newer:
        got, total = cov[newer[0]]
        stop.append(f"dữ liệu mới đã sang {newer[0]} nhưng mới có {got}/{total} ngày; quý đủ ngày gần nhất vẫn là "
                    f"{cur_label}, lượt {last[1]} đã báo kỳ này. Duyệt = báo lại {cur_label} trên dữ liệu mới; "
                    f"Yêu cầu sửa = đổi kỳ (ví dụ tháng mới nhất so với cùng tháng năm trước)")
    new = dict(base["framing"])
    for k in ("source", "fingerprint", "date_column"):
        new[k] = draft.get(k)
    new["periods"] = per
    cur, bl = per["current"]["label"], per["baseline"]["label"]
    new["question"] = f"{base.get('kpi_label') or 'KPI'} {cur} so với {bl}: đổi bao nhiêu, ở đâu, vì sao?"
    new["refresh_of"] = base.get("from_run")
    prev = base.get("periods_at_set") or {}
    if prev.get("current", {}).get("label") == cur and prev.get("baseline", {}).get("label") == bl:
        print(f"Lưu ý: kỳ {cur} so với {bl} trùng kỳ của bản chuẩn (dữ liệu chưa sang quý mới).")
    new["status"] = "draft" if stop else "approved"
    save(P["framing"], new)
    print(f"Framing refresh: {cur} ({per['current']['start']} → {per['current']['end']}) so với {bl} · "
          f"{per.get('comparison')}")
    print(f"Câu hỏi: {new['question']}")
    print(f"Giữ từ bản chuẩn {base.get('from_run')}: KPI, chỉ số, cây driver, chiều, giả thuyết, flag_policy.")
    if stop:
        print("DỪNG: " + "; ".join(stop) + ". framing.json để 'draft', chờ người duyệt.")
        return EXIT_STOP
    print("ĐI TIẾP: framing.json đã 'approved' theo bản chuẩn. Chạy `kda.py frame` (không --force) để kiểm.")
    return EXIT_OK


def qkey(label):
    """'Q3-2024' → (2024, 3)"""
    try:
        q, y = label.split("-")
        return int(y), int(q[1:])
    except Exception:
        return 0, 0


def last_period(P, pname):
    """Kỳ của lượt succeeded gần nhất của project có chot/framing.json → (label, run_id) hoặc None."""
    for _, rid, j in reversed(runs_of(pname, P["runs"])):
        if j.get("status") != "succeeded":
            continue
        f = P["runs"] / rid / "chot" / "framing.json"
        if f.exists():
            try:
                return ((load(f).get("periods") or {}).get("current") or {}).get("label"), rid
            except Exception:
                return None
    return None


def complete_periods(src, dcol, comparison, min_cover=0.85):
    """Quý gần nhất có dữ liệu ≥ min_cover số ngày, và quý so sánh (cùng quý năm trước, hoặc quý liền trước) cũng đủ."""
    import calendar
    import csv
    days = {}
    with open(src, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            s = (row.get(dcol) or "")[:10]
            try:
                d = datetime.strptime(s, "%Y-%m-%d").date()
            except ValueError:
                continue
            days.setdefault((d.year, (d.month - 1) // 3 + 1), set()).add(d)

    def info(y, q):
        m1 = 3 * q - 2
        n = sum(calendar.monthrange(y, m)[1] for m in (m1, m1 + 1, m1 + 2))
        return len(days.get((y, q), ())), n, f"{y}-{m1:02d}-01", f"{y}-{m1 + 2:02d}-{calendar.monthrange(y, m1 + 2)[1]:02d}"

    cov = {f"Q{q}-{y}": info(y, q)[:2] for (y, q) in sorted(days)}
    full = lambda y, q: info(y, q)[0] >= min_cover * info(y, q)[1]
    for (y, q) in sorted(days, reverse=True):
        if not full(y, q):
            continue
        by, bq = (y - 1, q) if comparison == "yoy" else ((y, q - 1) if q > 1 else (y - 1, 4))
        if not full(by, bq):
            continue
        c, b = info(y, q), info(by, bq)
        return ({"current": {"label": f"Q{q}-{y}", "start": c[2], "end": c[3]},
                 "baseline": {"label": f"Q{bq}-{by}", "start": b[2], "end": b[3]},
                 "comparison": comparison}, cov)
    return None, cov


# ------------------------------------------------------------------ storyline
def cmd_storyline(a):
    P = paths(a.project)
    if not P["baseline"].exists():
        return die("project chưa có baseline.json: chạy `rb.py set` trước")
    if not P["story"].exists():
        return die("thiếu reports/story_arc.json: chạy `deck.py scaffold` và `deck.py outline` trước")
    base, story = load(P["baseline"]), load(P["story"])
    new, old = skeleton(story), base.get("storyline")
    stop, rows = [], []
    if not old:
        stop.append(f"bản chuẩn {base.get('from_run')} chưa có storyline đã duyệt (đặt từ lượt không có deck)")
    else:
        for k, name in (("layouts", "Loại slide"), ("dims", "Lát cắt"), ("sources", "Nguồn phân tích")):
            add, gone = sorted(set(new[k]) - set(old[k])), sorted(set(old[k]) - set(new[k]))
            rows.append((name, ", ".join(old[k]) or "–", ", ".join(new[k]) or "–",
                         "khớp" if not add and not gone else "KHÁC"))
            if add:
                stop.append(f"{name.lower()} mới: {', '.join(add)}")
            if gone:
                stop.append(f"{name.lower()} không còn: {', '.join(gone)}")
        rows.append(("Số slide", str(old.get("slides")), str(new["slides"]), "không xét"))
    save(P["story_match"], {"at": now(), "baseline_run": base.get("from_run"), "skeleton": new, "stop": stop})
    print(f"So khung deck với bản chuẩn {base.get('from_run')}:")
    if rows:
        print("")
        print("| Phần | Bản chuẩn | Lần này | So sánh |")
        print("|---|---|---|---|")
        for r in rows:
            print(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} |")
        print("")
    if stop:
        print("DỪNG: " + "; ".join(stop) + ". Chờ người duyệt storyline.")
        return EXIT_STOP
    print("ĐI TIẾP: khung deck khớp bản chuẩn (cùng loại slide, cùng lát cắt, cùng nguồn). Build deck với --approve.")
    return EXIT_OK


# ------------------------------------------------------------------ snapshot, show
def cmd_snapshot(a):
    P = paths(a.project)
    dst = Path(a.run) / "chot"
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for k in ("plan", "framing"):
        if P[k].exists():
            shutil.copy2(P[k], dst / P[k].name)
            n += 1
    rj = Path(a.run) / "run.json"
    if rj.exists() and deck_ran(load(rj)) and P["story"].exists() and load(P["story"]).get("status") == "approved":
        shutil.copy2(P["story"], dst / "story_arc.json")
        n += 1
    print(f"Đã chép {n} file vào {dst.as_posix()}/")
    return EXIT_OK if (P["plan"].exists() and P["framing"].exists()) else die("thiếu plan.json hoặc framing.json để chép")


def cmd_show(a):
    P = paths(a.project)
    if not P["baseline"].exists():
        print("Project chưa có bản chuẩn.")
        return EXIT_OK
    b = load(P["baseline"])
    print(f"Bản chuẩn của {b['project']}: lượt {b['from_run']}, đặt lúc {b['set_at']}")
    print(f"KPI chính: {b.get('kpi_label')} · so sánh {b.get('comparison')}")
    sk = b.get("storyline")
    print(f"Storyline: {sk['slides']} slide, lát cắt {', '.join(sk['dims'])}" if sk else "Storyline: chưa có")
    print("")
    print("| Chữ ký | Quyết định |")
    print("|---|---|")
    for d in b["cleaning"]:
        print(f"| {d['signature']} | {d['status']} |")
    return EXIT_OK


def main(argv=None):
    ap = argparse.ArgumentParser(prog="rb.py", description="Bản chuẩn cho lượt refresh")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("set", "match", "frame", "storyline", "snapshot", "show"):
        s = sub.add_parser(name)
        s.add_argument("--project", required=True)
        if name in ("set", "snapshot"):
            s.add_argument("--run", required=True)
        if name == "match":
            s.add_argument("--on-new", choices=["stop", "skip"], default="stop",
                           help="stop (mặc định): dừng chờ duyệt · skip: đi tiếp, không làm action mới")
    a = ap.parse_args(argv)
    return {"set": cmd_set, "match": cmd_match, "frame": cmd_frame, "storyline": cmd_storyline,
            "snapshot": cmd_snapshot, "show": cmd_show}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
