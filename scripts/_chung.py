# -*- coding: utf-8 -*-
"""Hàm dùng chung cho 3 script chạy trên GitHub Actions (nhan_inbox, goi_claude, gui_email).
Phát sẵn trong gói Buổi 11. Chạy được cả trên máy (Windows) để thử: python scripts/goi_claude.py --help
"""
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent          # gốc repo = My workspace/
VN = timezone(timedelta(hours=7))                    # giờ Việt Nam, không đổi giờ theo mùa
FIRES = WS / "runs" / "_fires.jsonl"                 # sổ kích hoạt (contract mục 12)
EMAILS = WS / "runs" / "_emails.jsonl"               # sổ email đã gửi (contract mục 13)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def now_vn():
    return datetime.now(VN).replace(microsecond=0)


def iso(dt):
    return dt.astimezone(VN).isoformat(timespec="seconds")


def read_json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def read_jsonl(p):
    out = []
    p = Path(p)
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


def append_jsonl(p, row):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_schedules():
    """schedules.yaml → danh sách lịch (dict). Thiếu file thì trả []."""
    import yaml
    p = WS / "schedules.yaml"
    if not p.exists():
        return []
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    out = []
    for s in data.get("schedules") or []:
        if s.get("id") and s.get("project") and s.get("cron"):
            s.setdefault("enabled", True)
            s.setdefault("name", s["id"])
            s.setdefault("email_to", "")
            s["tu_duyet"] = s.get("tu_duyet") is True     # chỉ đúng chữ true mới bật
            s.setdefault("since", "")
            out.append(s)
    return out


def prev_slot(cron, now):
    """Lần hẹn gần nhất ≤ now (giờ Việt Nam), cron 5 trường đọc theo giờ Việt Nam."""
    from croniter import croniter
    return croniter(cron, now.astimezone(VN)).get_prev(datetime).astimezone(VN)


def run_files():
    return sorted((WS / "runs").glob("*/run.json"))


def running_runs(project):
    out = []
    for p in run_files():
        r = read_json(p, {}) or {}
        if r.get("project") == project and r.get("status") == "running":
            out.append(r.get("run_id"))
    return out


def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=WS, capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip() or r.stdout.strip()}")
    return r


def commit_push(paths, message, tries=4):
    """git add <paths> → commit → push lên main. Bị từ chối thì pull --rebase rồi thử lại. Không bao giờ force."""
    if subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=WS, capture_output=True).returncode != 0:
        print("  (không phải repo git: bỏ qua commit)")
        return False
    git("add", "-A", "--", *[str(p) for p in paths])
    if git("diff", "--cached", "--quiet", check=False).returncode == 0:
        return False
    git("commit", "-m", message)
    mine = git("rev-parse", "HEAD").stdout.strip()
    for i in range(tries):
        r = git("push", "origin", "HEAD:main", check=False)
        # push trả 0 cả khi HEAD đang kẹt giữa một lần rebase dở (không đẩy gì): chỉ tin khi commit của mình đã lên main
        if r.returncode == 0 and git("merge-base", "--is-ancestor", mine, "HEAD", check=False).returncode == 0:
            print(f"  ↑ push: {message}")
            return True
        print(f"  push bị từ chối (lần {i + 1}), pull --rebase rồi thử lại")
        p = git("pull", "--rebase", "origin", "main", check=False)
        if p.returncode != 0:
            # xung đột (sổ .jsonl đã có merge=union trong .gitattributes nên hiếm): bỏ lần rebase dở, giữ commit, thử lại
            git("rebase", "--abort", check=False)
            print(f"  pull --rebase lỗi: {(p.stderr or p.stdout).strip()[:200]}")
        else:
            mine = git("rev-parse", "HEAD").stdout.strip()   # commit của mình sau rebase có mã mới
        time.sleep(3 + 3 * i)
    raise RuntimeError("push lỗi sau nhiều lần thử")
