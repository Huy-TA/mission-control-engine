# -*- coding: utf-8 -*-
"""Bước chính của workflow lich-refresh.yml: quyết định có gọi Claude hay không, rồi gọi /fire của scheduled task.
Phát sẵn trong gói Buổi 11.

    python scripts/goi_claude.py --kind schedule              cron mỗi giờ: lịch nào tới giờ thì xét
    python scripts/goi_claude.py --kind push                  có file mới được push vào projects/*/inbox/
    python scripts/goi_claude.py --kind manual [--schedule-id techworld-quy] [--force]
                                                              bấm Run workflow; --force: refresh cả khi không có file mới
    thêm --thu                                                chạy thử trên máy: không commit, không gọi /fire

Mỗi project được xét theo thứ tự (contract mục 12):
  1. đang có lượt running, hoặc vừa  → busy, không đụng inbox/
     gọi Claude mà phiên cloud chưa ghi run.json (dưới 45 phút)
  2. chưa có baseline.json           → error "Project chưa có bản chuẩn"
  3. nhận inbox/ (nhan_inbox.py)     → file sai cột sang inbox/_tu-choi/
  4. không có file nào được nhận,    → skipped (hoặc rejected_file); KHÔNG gọi Claude   (trừ khi --force)
     hoặc file nhận được không thêm dòng nào (thả lại file cũ)
  5. có file mới                     → commit + push dữ liệu, rồi POST /fire một dòng
                                       /run <project> --run-id <id> --refresh --trigger schedule --fire-id <id>
                                       (+ --auto-approve khi lịch bật tu_duyet: true)
Cron mỗi giờ còn xét project có file nằm chờ trong inbox/ (ví dụ file tới lúc đang có lượt chạy, sổ ghi busy):
không cần đợi tới giờ hẹn của lịch. Mọi lần xét ghi một dòng vào runs/_fires.jsonl. Khóa chỉ lấy từ biến môi trường (GitHub Secrets):
CLAUDE_FIRE_URL, CLAUDE_FIRE_TOKEN.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _chung import (FIRES, WS, append_jsonl, commit_push, iso, load_schedules, now_vn, prev_slot,  # noqa: E402
                    read_jsonl, running_runs)
from nhan_inbox import nhan  # noqa: E402

BETA = "experimental-cc-routine-2026-04-01"     # header beta của /fire (docs scheduled tasks, kiểm 02/12/2026)
SLOT_WINDOW = timedelta(hours=3)                 # Actions có thể trễ: một lần hẹn còn được xét trong 3 giờ
STARTING = timedelta(minutes=45)                 # đã gọi /fire mà chưa thấy run.json: coi là đang chạy trong 45 phút
                                                 # (quá 45 phút thì gui_email.py báo Lỗi "không thấy lượt")


def targets(kind, schedule_id, now):
    """→ danh sách (schedule, slot) cần xét, mỗi project một lần."""
    scheds = [s for s in load_schedules() if s["enabled"]]
    done = {(f.get("schedule_id"), f.get("slot")) for f in read_jsonl(FIRES) if f.get("slot")}
    out, seen = [], set()
    for s in scheds:
        slot = None
        if kind == "schedule":
            p = prev_slot(s["cron"], now)
            if now - p > SLOT_WINDOW or (s["id"], iso(p)) in done:
                if not has_inbox(s["project"]):
                    continue
                slot = None          # không tới giờ hẹn, nhưng có file nằm chờ trong inbox/
            else:
                slot = iso(p)
        elif kind == "push":
            if not has_inbox(s["project"]):
                continue
        elif kind == "manual" and schedule_id and s["id"] != schedule_id:
            continue
        if s["project"] in seen:
            continue
        seen.add(s["project"])
        out.append((s, slot))
    return out


def starting_runs(project, now):
    """Lượt đã gọi /fire (sổ ghi started) mà phiên cloud chưa push runs/<run_id>/run.json: vẫn đang khởi động."""
    out = []
    for f in read_jsonl(FIRES):
        rid = f.get("run_id")
        if f.get("project") != project or f.get("result") != "started" or not rid:
            continue
        if (WS / "runs" / rid / "run.json").exists():
            continue
        try:
            age = now - datetime.fromisoformat(f["at"])
        except Exception:
            continue
        if timedelta(0) <= age < STARTING:
            out.append(rid)
    return out


def has_inbox(project):
    inbox = WS / "projects" / project / "inbox"
    return inbox.is_dir() and any(x.suffix.lower() == ".csv" for x in inbox.glob("*") if x.is_file())


def new_run_id(project, now):
    base = f"{now:%Y%m%d-%H%M}-{project}"
    rid, k = base, 2
    while (WS / "runs" / rid).exists():
        rid, k = f"{base}-{k}", k + 1
    return rid


def fire(text):
    url, tok = os.environ.get("CLAUDE_FIRE_URL", "").strip(), os.environ.get("CLAUDE_FIRE_TOKEN", "").strip()
    if not url or not tok:
        return False, "Chưa có secret CLAUDE_FIRE_URL hoặc CLAUDE_FIRE_TOKEN", None
    req = urllib.request.Request(url, data=json.dumps({"text": text}).encode("utf-8"), method="POST", headers={
        "Authorization": f"Bearer {tok}", "anthropic-beta": BETA, "anthropic-version": "2023-06-01",
        "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.loads(r.read().decode("utf-8") or "{}")
            print(f"  /fire → {r.status} · {body.get('claude_code_session_url', '')}")
            return True, "", body.get("claude_code_session_url")
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "replace")[:300]
        print(f"  /fire → {e.code} · {msg}")
        return False, f"/fire trả {e.code}: {msg}", None
    except Exception as e:  # mạng, timeout
        print(f"  /fire lỗi: {e}")
        return False, f"/fire lỗi: {e}", None


def xet(s, slot, kind, force, thu, now):
    project = s["project"]
    fid = f"{now:%Y%m%d-%H%M%S}-{project}"
    row = {"fire_id": fid, "at": iso(now), "kind": kind, "schedule_id": s["id"], "slot": slot, "project": project,
           "result": None, "run_id": None, "files": [], "rejected": [], "note": "", "session_url": None}
    print(f"• {s['id']} ({project}) · {kind}" + (f" · hẹn {slot}" if slot else ""))
    busy = running_runs(project)
    starting = [] if busy else starting_runs(project, now)
    if busy or starting:
        row.update(result="busy", note=(f"Đang có lượt chạy {busy[0]}" if busy
                                         else f"Lượt {starting[0]} vừa được gọi, phiên cloud đang khởi động")
                   + ("; file nằm chờ trong inbox, lần xét mỗi giờ sẽ nhận" if has_inbox(project) else ""))
    elif not (WS / "projects" / project / "baseline.json").exists():
        row.update(result="error", note="Project chưa có bản chuẩn")
    else:
        r = nhan(project, xem=thu)
        row["files"] = [x["file"] for x in r["accepted"]]
        row["rejected"] = r["rejected"]
        if r["rejected"]:
            row["note"] = f"{len(r['rejected'])} file sai cột, đã chuyển sang inbox/_tu-choi/"
        dup = [x["file"] for x in r["accepted"] if x.get("new_rows") == 0]
        if dup:
            row["note"] = (row["note"] + "; " if row["note"] else "") + f"{', '.join(dup)} không có dòng mới (trùng dữ liệu đã có)"
        if (not r["accepted"] or len(dup) == len(r["accepted"])) and not force:
            row["result"] = "rejected_file" if r["rejected"] else "skipped"
            row["note"] = row["note"] or "Không có file mới"
        else:
            if r["raw_rows"] is not None:
                row["note"] = (row["note"] + "; " if row["note"] else "") + f"data/raw còn {r['raw_rows']} dòng"
            if not r["accepted"]:
                row["note"] = (row["note"] + "; " if row["note"] else "") + "Chạy tay, không có file mới"
            rid = new_run_id(project, now)
            if not thu:
                # dữ liệu phải lên main TRƯỚC khi gọi Claude: phiên cloud clone repo lúc bắt đầu
                commit_push([f"projects/{project}/inbox", f"projects/{project}/data"],
                            f"Nhận inbox {project}: {', '.join(row['files']) or 'không có file mới'} [{fid}]")
            text = f"/run {project} --run-id {rid} --refresh --trigger schedule --fire-id {fid}"
            if s.get("tu_duyet"):
                text += " --auto-approve"
                row["note"] = (row["note"] + "; " if row["note"] else "") + "Tự duyệt"
            print(f"  lệnh: {text}")
            if thu:
                row.update(result="started", run_id=rid, note=(row["note"] + "; " if row["note"] else "") + "chạy thử, không gọi /fire")
            else:
                ok, err, url = fire(text)
                if ok:
                    row.update(result="started", run_id=rid, session_url=url)
                else:
                    row.update(result="error", note=(row["note"] + "; " if row["note"] else "") + err)
    print(f"  → {row['result']} · {row['note']}")
    return row


def main():
    ap = argparse.ArgumentParser(description="Xét lịch và inbox, gọi Claude scheduled task khi có việc")
    ap.add_argument("--kind", choices=["schedule", "push", "manual"], required=True)
    ap.add_argument("--schedule-id", default="")
    ap.add_argument("--force", action="store_true", help="refresh cả khi không có file mới (chỉ dùng với manual)")
    ap.add_argument("--thu", action="store_true", help="chạy thử trên máy: không commit, không gọi /fire")
    a = ap.parse_args()
    now = now_vn()
    ts = targets(a.kind, a.schedule_id.strip(), now)
    if not ts:
        print("Không có lịch nào cần xét lần này.")
        return
    for s, slot in ts:
        row = xet(s, slot, a.kind, a.force and a.kind == "manual", a.thu, now)
        if a.thu:
            print("  (thử) " + json.dumps(row, ensure_ascii=False))
            continue
        append_jsonl(FIRES, row)
        # kể cả khi không gọi Claude: file bị từ chối đã chuyển sang inbox/_tu-choi/, phải lên repo cùng sổ
        p = f"projects/{s['project']}"
        commit_push([FIRES.relative_to(WS), f"{p}/inbox", f"{p}/data"],
                    f"Sổ kích hoạt: {row['fire_id']} {row['result']}")


if __name__ == "__main__":
    main()
