# -*- coding: utf-8 -*-
"""Gửi email theo sổ kích hoạt và run.json (contract mục 13). Phát sẵn trong gói Buổi 11.
Chạy ở cuối lich-refresh.yml và trong email.yml (khi run.json đổi, và mỗi giờ để xét "Không chạy").

    python scripts/gui_email.py            gửi các email còn thiếu
    python scripts/gui_email.py --thu      chạy thử trên máy: chỉ in ra, không gửi, không ghi sổ

Bốn loại: Kết quả (kèm deck: PPTX + PDF) · Cần duyệt · Lỗi · Không chạy. Mỗi khóa chỉ gửi một lần (runs/_emails.jsonl).
Lỗi gồm cả trường hợp đã gọi Claude mà quá 45 phút chưa có run.json của lượt đó trên repo (phiên cloud hỏng trước khi ghi).
Khóa Gmail chỉ lấy từ biến môi trường (GitHub Secrets): GMAIL_USER, GMAIL_APP_PASSWORD, EMAIL_TO.
Chưa có các secret đó: email được ghi thành file .eml trong _outbox/ (workflow đính vào mục Artifacts của lần chạy),
sổ ghi status "outbox".
"""
import argparse
import html
import os
import shutil
import smtplib
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _chung import (EMAILS, FIRES, WS, append_jsonl, commit_push, iso, load_schedules, now_vn, prev_slot,  # noqa: E402
                    read_json, read_jsonl, run_files)

OUTBOX = WS / "_outbox"
LABEL = {"result": "Kết quả", "needs_approval": "Cần duyệt", "error": "Lỗi", "missed": "Không chạy"}
LATE = timedelta(minutes=75)        # quá 75 phút sau giờ hẹn mà sổ chưa có dòng nào → "Không chạy"
LOOKBACK = timedelta(hours=26)
NORUN = timedelta(minutes=45)       # đã gọi Claude mà quá 45 phút chưa thấy runs/<run_id>/run.json → Lỗi
MAX_MB = 20                         # tổng đính kèm tối đa (Gmail nhận 25 MB)
MAX_TRIES = 3


def repo_url():
    r = subprocess.run(["git", "remote", "get-url", "origin"], cwd=WS, capture_output=True, text=True)
    u = (r.stdout or "").strip()
    if os.environ.get("GITHUB_REPOSITORY"):
        return f"https://github.com/{os.environ['GITHUB_REPOSITORY']}"
    if u.startswith("git@github.com:"):
        u = "https://github.com/" + u.split(":", 1)[1]
    return u[:-4] if u.endswith(".git") else u


def project_name(project):
    t = (WS / "projects" / project / "CLAUDE.md")
    if t.exists():
        first = t.read_text(encoding="utf-8-sig").splitlines()[0]
        if "·" in first:
            return first.split("·", 1)[1].strip()
    return project


def period(run_dir, project):
    fr = read_json(run_dir / "chot" / "framing.json") or read_json(WS / "projects" / project / "analysis" / "framing.json") or {}
    pr = fr.get("periods") or {}
    cur, bas = (pr.get("current") or {}).get("label"), (pr.get("baseline") or {}).get("label")
    if cur and bas:                      # nhãn kỳ của framing: Q4-2024, T01-2025…
        return f"{cur} so với {bas}"
    q = fr.get("question") or ""
    # "Doanh thu thuần Q3-2024 so với Q3-2023: ..." → "Q3-2024 so với Q3-2023"
    import re
    m = re.search(r"((?:Q\d|T\d{2})-\d{4}) so với ((?:Q\d|T\d{2})-\d{4})", q)
    return f"{m.group(1)} so với {m.group(2)}" if m else ""


def answer(project, period_text):
    """Câu trả lời ngắn của lượt. findings.json chỉ giữ lượt mới nhất: kỳ không khớp lượt này thì bỏ."""
    f = read_json(WS / "projects" / project / "analysis" / "findings.json") or {}
    a = (f.get("answer") or "").strip()
    if period_text and period_text.split(" ")[0] not in a:
        return ""
    return a[:300] + ("…" if len(a) > 300 else "")


def attachments(run, project, rid):
    """Deck của lượt: PPTX nguyên file + PDF in từ deck HTML. Lượt không có deck (bản cũ) thì in report HTML.
    → (danh sách (path, maintype, subtype, tên), cảnh báo)"""
    out, warn = [], ""
    files = [WS / o for o in run.get("outputs") or [] if (WS / o).exists()]
    pptx = [p for p in files if p.suffix.lower() == ".pptx"]
    html_ = [p for p in files if p.suffix.lower() == ".html"]
    deck_html = [p for p in html_ if "deck" in p.stem.lower()] or html_
    for p in pptx:
        out.append((p, "application", "vnd.openxmlformats-officedocument.presentationml.presentation", p.name))
    if deck_html:
        src = deck_html[0]
        pdf = print_pdf(src)
        if pdf:
            out.append((pdf, "application", "pdf", src.stem + ".pdf"))
        else:
            out.append((src, "text", "html", src.name))
            warn = "Không in được PDF, đính kèm bản HTML (mở bằng trình duyệt)."
    total = sum(Path(p).stat().st_size for p, *_ in out) / 2**20
    if total > MAX_MB:
        keep = [x for x in out if x[2] == "pdf"] or out[:1]
        warn = f"Đính kèm quá {MAX_MB} MB, chỉ gửi {keep[0][3]}; file còn lại xem trên GitHub."
        out = keep
    return out, warn


def print_pdf(src):
    """In deck (hoặc report) HTML ra PDF bằng Chrome/Edge chạy ẩn. Trả đường dẫn PDF hoặc None."""
    exe = None
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge", "chrome"):
        exe = shutil.which(name)
        if exe:
            break
    if not exe:
        for c in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                  r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
            if Path(c).exists():
                exe = c
                break
    if not exe:
        return None
    out = Path(tempfile.mkdtemp()) / (src.stem + ".pdf")
    cmd = [exe, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
           f"--print-to-pdf={out}", "--virtual-time-budget=8000", src.resolve().as_uri()]
    try:
        subprocess.run(cmd, capture_output=True, timeout=120)
    except Exception:
        return None
    return out if out.exists() and out.stat().st_size > 1000 else None


def pending_events(now):
    """→ danh sách email cần có (mỗi dòng có 'key')."""
    ev = []
    scheds = {s["id"]: s for s in load_schedules()}
    fires = read_jsonl(FIRES)
    fire_by_id = {f.get("fire_id"): f for f in fires}
    # 1 · theo lượt chạy của lịch
    for p in run_files():
        run = read_json(p, {}) or {}
        if run.get("trigger") != "schedule":
            continue
        rid, st = run.get("run_id"), run.get("status")
        f = fire_by_id.get(run.get("fire_id")) or {}
        base = {"run_id": rid, "project": run.get("project"), "schedule_id": f.get("schedule_id"),
                "fire_id": run.get("fire_id"), "run": run, "run_dir": p.parent}
        if st == "needs_approval" and run.get("gate"):
            ev.append({**base, "event": "needs_approval", "key": f"{rid}|needs_approval|{run['gate'].get('id')}|{run['gate'].get('revision', 0)}"})
        elif st == "succeeded":
            ev.append({**base, "event": "result", "key": f"{rid}|result"})
        elif st == "failed":
            ev.append({**base, "event": "error", "key": f"{rid}|error"})
    # 2 · lần kích hoạt lỗi hoặc có file bị từ chối (không có lượt chạy)
    for f in fires:
        if f.get("result") in ("error", "rejected_file") or (f.get("rejected") and f.get("result") == "started"):
            ev.append({"event": "error", "key": f"{f['fire_id']}|error", "fire": f, "project": f.get("project"),
                       "schedule_id": f.get("schedule_id"), "fire_id": f.get("fire_id"), "run_id": None})
    # 3 · Không chạy: tới giờ hẹn hơn 75 phút mà sổ chưa có dòng nào của lần hẹn đó
    # 2b · đã gọi Claude mà phiên cloud không tạo được lượt (clone lỗi, hết hạn mức, từ chối lệnh…)
    for f in fires:
        rid = f.get("run_id")
        if f.get("result") != "started" or not rid or (WS / "runs" / rid / "run.json").exists():
            continue
        try:
            at = datetime.fromisoformat(f["at"])
        except Exception:
            continue
        if now - at < NORUN or now - at > LOOKBACK:
            continue
        ev.append({"event": "error", "key": f"{f['fire_id']}|norun", "fire": f, "norun": True,
                   "project": f.get("project"), "schedule_id": f.get("schedule_id"), "fire_id": f.get("fire_id"),
                   "run_id": None})
    if fires:
        first = min(f.get("at", "") for f in fires)
        slots = {(f.get("schedule_id"), f.get("slot")) for f in fires if f.get("slot")}
        for s in scheds.values():
            if not s["enabled"]:
                continue
            slot = prev_slot(s["cron"], now - LATE)
            since = str(s.get("since") or "") or first
            if now - slot > LOOKBACK or iso(slot) < since or (s["id"], iso(slot)) in slots:
                continue
            ev.append({"event": "missed", "key": f"{s['id']}|missed|{iso(slot)}", "project": s["project"],
                       "schedule_id": s["id"], "slot": iso(slot), "run_id": None, "fire_id": None})
    return ev


# ── Thân email HTML ─────────────────────────────────────────────────────────────────────────────────────────────
# Khuôn thẻ cho mọi hộp thư: bảng lồng, style viết thẳng vào thẻ (Gmail bỏ <style> ở nhiều nơi), rộng tối đa 600px.
# <style> trong <head> chỉ thêm giao diện tối cho hộp thư nào hỗ trợ; thiếu nó email vẫn đọc tốt.
TONE = {   # nền nhãn, chữ nhãn, tiêu đề lớn
    "result": ("#E7F5EC", "#14713A", "Deck mới đã sẵn sàng"),
    "needs_approval": ("#FFF2D9", "#8A5300", "Lượt chạy đang chờ bạn duyệt"),
    "error": ("#FDE8EA", "#B42332", "Lượt chạy gặp lỗi"),
    "missed": ("#EDEFF2", "#4B5563", "Lịch hẹn chưa chạy"),
}
BOX_TITLE = {"result": "Câu trả lời", "needs_approval": "Điều cần bạn quyết", "error": "Chuyện gì xảy ra",
             "missed": "Chuyện gì xảy ra"}
FONT = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,'SF Mono',Consolas,Menlo,monospace"


def vn_time(s):
    from datetime import timezone
    try:
        return datetime.fromisoformat(str(s)).astimezone(timezone(timedelta(hours=7))).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return ""


def _browser():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge", "chrome"):
        if shutil.which(name):
            return shutil.which(name)
    for c in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if Path(c).exists():
            return c
    return None


def preview_png(run):
    """Ảnh màn đầu của deck (hoặc report) HTML, nhúng vào thân email Kết quả: trên điện thoại bấm ảnh là phóng to,
    không cần mở GitHub hay app. Trả đường dẫn PNG hoặc None."""
    files = [WS / o for o in run.get("outputs") or [] if (WS / o).exists() and o.lower().endswith(".html")]
    src = ([p for p in files if "deck" in p.stem.lower()] or files or [None])[0]
    exe = _browser()
    if not (src and exe):
        return None
    size = "1280,720" if "deck" in src.stem.lower() else "1200,1500"
    out = Path(tempfile.mkdtemp()) / "xem-truoc.png"
    cmd = [exe, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", f"--window-size={size}",
           f"--screenshot={out}", "--virtual-time-budget=8000", src.resolve().as_uri()]
    try:
        subprocess.run(cmd, capture_output=True, timeout=120)
    except Exception:
        return None
    return out if out.exists() and out.stat().st_size > 5000 else None


def card_html(event, pname, sname, question, tail, rid, when, main_line, auto, todo, warn, files, preview_cid, repo):
    esc = html.escape
    bg, fg, head = TONE[event]
    if event == "error" and not rid:
        head = "Lần kích hoạt gặp lỗi"
    intro = {
        "result": f"Lượt refresh theo lịch <b>{esc(sname)}</b> đã chạy xong"
                  + (". Kết quả đính kèm trong email này." if files else "."),
        "needs_approval": f"Lượt refresh theo lịch <b>{esc(sname)}</b> dừng ở cổng <b>{esc(tail)}</b>: có điều khác bản chuẩn,"
                          " cần bạn quyết trước khi chạy tiếp.",
        "error": f"Lịch <b>{esc(sname)}</b> gặp lỗi, chưa có deck mới.",
        "missed": f"Lịch <b>{esc(sname)}</b> tới giờ hẹn nhưng chưa chạy.",
    }[event]
    rows = [("Project", esc(pname)), ("Lịch", esc(sname))]
    if question:
        rows.append(("Câu hỏi", esc(question)))
    if event == "result" and tail:
        rows.append(("Kỳ so sánh", esc(tail.split(" · ")[0])))
    if rid:
        rows.append(("Lượt", f"<span style=\"font-family:{MONO};font-size:13px\">{esc(rid)}</span>"))
    if vn_time(when):
        rows.append(("Lúc", vn_time(when)))
    if files:
        rows.append(("Đính kèm", "<br>".join(esc(x) for x in files)))
    cells = "".join(
        f"<tr><td class=\"mu ln lab\" style=\"padding:12px 16px;width:110px;vertical-align:top;font-size:13px;color:#6B7280;"
        f"border-top:{'0' if i == 0 else '1px solid #E5E7EB'}\">{k}</td>"
        f"<td class=\"tx ln\" style=\"padding:12px 16px;vertical-align:top;font-size:14px;color:#111827;font-weight:600;"
        f"border-top:{'0' if i == 0 else '1px solid #E5E7EB'}\">{v}</td></tr>"
        for i, (k, v) in enumerate(rows))
    auto_box = ""
    if auto:
        items = "".join(f"<li style=\"margin:4px 0\"><b>{esc(a.get('title') or a.get('gate') or '')}:</b> "
                        f"{esc(a.get('summary') or '')}</li>" for a in auto)
        auto_box = (f"<tr><td class=\"px\" style=\"padding:0 32px 20px\"><table role=\"presentation\" width=\"100%\" cellpadding=\"0\" "
                    f"cellspacing=\"0\" style=\"background:#FFF6E5;border:1px solid #F5D9A8;border-radius:10px\"><tr><td "
                    f"style=\"padding:14px 16px;font-size:14px;line-height:1.55;color:#7A4A00\"><b>Đã tự duyệt {len(auto)} việc mới</b>"
                    f"<ul style=\"margin:6px 0 0;padding-left:18px\">{items}</ul></td></tr></table></td></tr>")
    warn_row = (f"<tr><td class=\"px\" style=\"padding:0 32px 16px;font-size:13px;color:#8A5300\">Lưu ý: {esc(warn)}</td></tr>" if warn else "")
    preview = ""
    if preview_cid:
        preview = (f"<tr><td class=\"px\" style=\"padding:0 32px 20px\">"
                   f"<div class=\"mu\" style=\"font-size:12px;font-weight:700;color:#6B7280;text-transform:uppercase;letter-spacing:.04em\">"
                   f"Xem trước</div>"
                   f"<img src=\"cid:{preview_cid}\" width=\"536\" alt=\"Trang đầu của kết quả\" class=\"ln\" style=\"display:block;"
                   f"width:100%;max-width:536px;height:auto;margin-top:8px;border:1px solid #E5E7EB;border-radius:10px\">"
                   f"<div class=\"mu\" style=\"margin-top:8px;font-size:13px;line-height:1.5;color:#6B7280\">Bấm vào ảnh để phóng to. "
                   f"Bản đầy đủ là file đính kèm cuối email, bấm vào là mở trên điện thoại.</div></td></tr>")
    repo_name = esc(repo.split("github.com/")[-1]) if repo else "repo của bạn"
    return f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark">
<meta name="supported-color-schemes" content="light dark">
<style>@media (prefers-color-scheme: dark){{.bg{{background:#0F1012!important}}.card{{background:#1A1B1E!important;border-color:#2D2F34!important}}
.tx{{color:#ECEDEF!important}}.mu{{color:#9CA3AF!important}}.ln{{border-color:#2D2F34!important}}.bx{{background:#222428!important;border-color:#2D2F34!important}}
}}
@media (max-width:480px){{.px{{padding-left:20px!important;padding-right:20px!important}}.lab{{width:84px!important;padding-right:8px!important}}}}</style></head>
<body class="bg" style="margin:0;padding:0;background:#F3F4F6">
<table role="presentation" class="bg" width="100%" cellpadding="0" cellspacing="0" style="background:#F3F4F6;font-family:{FONT}">
<tr><td align="center" style="padding:28px 12px">
<table role="presentation" class="card" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#FFFFFF;border:1px solid #E5E7EB;border-radius:14px">
<tr><td class="px ln" style="padding:22px 32px;border-bottom:1px solid #E5E7EB">
  <table role="presentation" cellpadding="0" cellspacing="0"><tr>
    <td style="width:30px;height:30px;background:#E4002B;border-radius:8px;text-align:center;vertical-align:middle;font-size:12px;font-weight:700;color:#FFFFFF">MC</td>
    <td class="tx" style="padding-left:10px;font-size:19px;font-weight:700;color:#111827">Mission Control</td>
    <td class="mu" style="padding-left:12px;font-size:14px;color:#6B7280"><span style="color:#D1D5DB">|</span>&nbsp;&nbsp;{esc(pname)}</td>
  </tr></table>
</td></tr>
<tr><td class="px" style="padding:28px 32px 0">
  <span style="display:inline-block;padding:4px 10px;border-radius:999px;background:{bg};color:{fg};font-size:12px;font-weight:700">{esc(LABEL[event])}</span>
  <h1 class="tx" style="margin:14px 0 0;font-size:24px;line-height:1.3;font-weight:700;color:#111827">{head}</h1>
</td></tr>
<tr><td class="px tx" style="padding:16px 32px 0;font-size:15px;line-height:1.6;color:#1F2937">
  <p style="margin:0 0 10px">Chào bạn,</p><p style="margin:0">{intro}</p>
</td></tr>
<tr><td class="px" style="padding:20px 32px">
  <table role="presentation" class="bx" width="100%" cellpadding="0" cellspacing="0" style="background:#F9FAFB;border:1px solid #E5E7EB;border-radius:10px">
  <tr><td style="padding:16px 18px"><div class="mu" style="font-size:12px;font-weight:700;color:#6B7280;text-transform:uppercase;letter-spacing:.04em">{BOX_TITLE[event]}</div>
  <div class="tx" style="margin-top:6px;font-size:15px;line-height:1.6;color:#111827">{esc(main_line)}</div></td></tr></table>
</td></tr>
{preview}
{auto_box}
<tr><td class="px" style="padding:0 32px 20px">
  <table role="presentation" class="ln" width="100%" cellpadding="0" cellspacing="0" style="border:1px solid #E5E7EB;border-radius:10px">{cells}</table>
</td></tr>
<tr><td class="px tx" style="padding:0 32px 24px;font-size:14px;line-height:1.6;color:#1F2937"><b>Việc cần làm:</b> {esc(todo)}</td></tr>
{warn_row}
<tr><td class="px mu ln" style="padding:18px 32px 22px;border-top:1px solid #E5E7EB;font-size:12px;line-height:1.6;color:#6B7280">
  Email tự động do GitHub Actions của <b>{repo_name}</b> gửi. Duyệt và xem chi tiết lượt trên Mission Control ở máy bạn.<br>Mission Control · AIDA
</td></tr>
</table>
</td></tr></table></body></html>"""


def compose(e, repo):
    project = e.get("project") or ""
    pname = project_name(project) if project else ""
    s = {x["id"]: x for x in load_schedules()}.get(e.get("schedule_id") or "", {})
    lines, attach, warn, extra = [], [], "", []
    run = e.get("run") or {}
    rid = e.get("run_id")
    inline = []           # ảnh nhúng trong thân email: (đường dẫn, content-id)
    if e["event"] == "result":
        tail = period(e["run_dir"], project) or rid
        main_line = answer(project, tail) or "Lượt refresh đã xong, câu trả lời nằm trong deck."
        todo = "Mở deck đính kèm: PDF để xem nhanh, PPTX để sửa hoặc chuyển tiếp."
        auto = run.get("auto_approved") or []
        if auto:   # lịch bật Tự duyệt: có việc mới đã được áp mà chưa ai xem
            tail += f" · tự duyệt {len(auto)} việc mới"
            extra.append(("Đã tự duyệt", "; ".join(f"{a.get('title') or a.get('gate')}: {a.get('summary') or ''}".strip() for a in auto)))
            todo = "Mở deck đính kèm, và xem lại việc mới đã tự duyệt trên Mission Control (tab Đề xuất của lượt)."
        attach, warn = attachments(run, project, rid)
        if not any(str(x[3]).lower().endswith(".pptx") for x in attach):   # lượt cũ (trước 03/12) chỉ có report
            todo = todo.replace("Mở deck đính kèm: PDF để xem nhanh, PPTX để sửa hoặc chuyển tiếp.", "Đọc report đính kèm.")
            todo = todo.replace("Mở deck đính kèm,", "Đọc report đính kèm,")
            main_line = main_line.replace("nằm trong deck", "nằm trong report")
        png = preview_png(run)
        if png:
            inline.append((png, make_msgid(domain="mission-control")[1:-1]))
        if not attach:
            warn = "Lượt không có file kết quả để đính kèm; xem trên GitHub."
    elif e["event"] == "needs_approval":
        g = run.get("gate") or {}
        tail = g.get("title") or g.get("id") or ""
        main_line = g.get("summary") or "Lượt refresh dừng chờ duyệt."
        todo = "Mở Mission Control, bấm Đồng bộ, rồi Duyệt hoặc Yêu cầu sửa."
    elif e["event"] == "error":
        if e.get("norun"):
            f = e["fire"]
            tail = f"Không thấy lượt {f.get('run_id')}"
            main_line = (f"GitHub đã gọi Claude lúc {f.get('at', '')[11:16]} ({f.get('fire_id')}), nhưng sau 45 phút repo vẫn chưa có "
                         f"runs/{f.get('run_id')}/run.json: phiên cloud dừng trước khi ghi lượt.")
            where = (f"Mở phiên Claude để xem lỗi: {f['session_url']}." if f.get("session_url")
                     else "Mở trang scheduled task trên claude.ai xem lần chạy gần nhất.")
            todo = where + " Sửa xong thì bấm Run workflow (đánh dấu refresh)."
        elif e.get("fire"):
            f = e["fire"]
            rej = f.get("rejected") or []
            tail = ", ".join(x["file"] for x in rej) or "Lần kích hoạt"
            main_line = "; ".join(f"{x['file']}: thiếu {', '.join(x['missing']) or '–'}, thừa {', '.join(x['extra']) or '–'}"
                                  for x in rej) or f.get("note") or "Lần kích hoạt bị lỗi."
            todo = "Sửa file rồi thả lại vào inbox/." if f.get("rejected") else "Xem log trong tab Actions của repo."
        else:
            err = run.get("error") or {}
            tail = err.get("step") or rid
            main_line = err.get("message") or "Lượt chạy thất bại."
            todo = "Mở lượt trên Mission Control để xem bước lỗi."
    else:  # missed
        tail = e["slot"][:16].replace("T", " ")
        main_line = f"Lịch hẹn {tail} đã qua hơn 75 phút mà chưa có lần kích hoạt nào."
        todo = "Mở tab Actions của repo xem workflow lich-refresh có chạy không; bấm Run workflow để chạy tay."
    subject = f"[Mission Control] {pname or project} · {LABEL[e['event']]}" + (f" · {tail}" if tail else "")
    rows = [("Project", pname or project), ("Lịch", s.get("name") or e.get("schedule_id") or "–")]
    if run.get("question"):
        rows.append(("Câu hỏi", run["question"]))
    rows += [("", main_line)] + extra + [("Việc cần làm", todo)]
    if warn:
        rows.append(("Lưu ý", warn))
    text = "\n".join(f"{k}: {v}" if k else v for k, v in rows) + "\n"
    f = e.get("fire") or {}
    when = run.get("updated_at") or f.get("at") or e.get("slot") or ""
    htm = card_html(e["event"], pname or project, s.get("name") or e.get("schedule_id") or "–", run.get("question") or "",
                    tail, rid, when, main_line, run.get("auto_approved") or [], todo, warn,
                    [a[3] for a in attach], inline[0][1] if inline else "", repo)
    return subject, text, htm, attach, inline


def to_addrs(e):
    s = {x["id"]: x for x in load_schedules()}.get(e.get("schedule_id") or "", {})
    raw = (s.get("email_to") or "").strip() or os.environ.get("EMAIL_TO", "").strip() or os.environ.get("GMAIL_USER", "").strip()
    return [a.strip() for a in raw.split(",") if a.strip()]


def main():
    ap = argparse.ArgumentParser(description="Gửi email Kết quả / Cần duyệt / Lỗi / Không chạy")
    ap.add_argument("--thu", action="store_true", help="chỉ in ra, không gửi, không ghi sổ")
    a = ap.parse_args()
    now = now_vn()
    log = read_jsonl(EMAILS)
    done = {x["key"] for x in log if x.get("status") in ("sent", "outbox")}
    tries = {}
    for x in log:
        if x.get("status") == "failed":
            tries[x["key"]] = tries.get(x["key"], 0) + 1
    user, pw = os.environ.get("GMAIL_USER", "").strip(), os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    repo = repo_url()
    wrote = False
    for e in pending_events(now):
        if e["key"] in done or tries.get(e["key"], 0) >= MAX_TRIES:
            continue
        subject, text, htm, attach, inline = compose(e, repo)
        to = to_addrs(e)
        print(f"• {e['event']:<15} {e['key']}\n  {subject} → {', '.join(to) or '(chưa có người nhận)'}")
        if a.thu:
            print("  " + text.replace("\n", "\n  "))
            continue
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, user or "mission-control@localhost", ", ".join(to) or "unknown@localhost"
        msg["Date"], msg["Message-ID"] = formatdate(localtime=True), make_msgid()
        msg.set_content(text)
        msg.add_alternative(htm, subtype="html")
        for path, cid in inline:     # ảnh xem trước: phần related của bản HTML, thân email gọi bằng cid:
            msg.get_payload()[-1].add_related(Path(path).read_bytes(), maintype="image", subtype="png", cid=f"<{cid}>",
                                              filename="xem-truoc.png", disposition="inline")
        for path, mt, st, name in attach:
            msg.add_attachment(Path(path).read_bytes(), maintype=mt, subtype=st, filename=name)
        row = {"key": e["key"], "event": e["event"], "run_id": e.get("run_id"), "fire_id": e.get("fire_id"),
               "to": ", ".join(to), "subject": subject, "at": iso(now), "status": None, "error": ""}
        if not (user and pw and to):
            OUTBOX.mkdir(exist_ok=True)
            f = OUTBOX / f"{now:%Y%m%d-%H%M%S}-{e['event']}-{(e.get('run_id') or e.get('fire_id') or e.get('schedule_id') or 'x')}.eml"
            f.write_bytes(bytes(msg))
            row.update(status="outbox", error="Chưa có secret GMAIL_USER / GMAIL_APP_PASSWORD / EMAIL_TO")
            print(f"  ✎ ghi {f.name} (chưa gửi thật)")
        else:
            try:
                with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as smtp:
                    smtp.starttls()
                    smtp.login(user, pw)
                    smtp.send_message(msg)
                row["status"] = "sent"
                print("  ✓ đã gửi")
            except Exception as ex:
                row.update(status="failed", error=str(ex)[:200])
                print(f"  ✕ gửi lỗi: {ex}")
        append_jsonl(EMAILS, row)
        wrote = True
    if wrote:
        commit_push([EMAILS.relative_to(WS)], "Sổ email")
    elif not a.thu:
        print("Không có email nào cần gửi.")


if __name__ == "__main__":
    main()
