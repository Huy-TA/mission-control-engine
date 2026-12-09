# -*- coding: utf-8 -*-
"""Kiểm engine Mission Control P0 theo tai-lieu/engine.md và tai-lieu/contract.md.

    python kiem-engine.py          (chạy ở gốc engine: thư mục My workspace)

In ✓ cho mục đạt, ✕ kèm cách sửa cho mục chưa đạt, dòng cuối là PASS hoặc FAIL.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILLS = ["data-quality-cleaning", "kpi-driver-analysis", "analysis-report-html", "executive-deck-html", "executive-deck-pptx"]
STEPS = [("clean", "data-quality-cleaning", "cleaning_plan"), ("diagnose", "kpi-driver-analysis", "framing"),
         ("report", "analysis-report-html", None), ("deck", "executive-deck-html + executive-deck-pptx", "storyline")]
STATUS = {"queued", "running", "needs_approval", "succeeded", "failed"}
RUN_FIELDS = ["run_id", "project", "question", "trigger", "status", "created_at", "updated_at", "steps", "gate", "outputs", "error"]
GATE_FIELDS = ["id", "step", "title", "summary", "proposal_file", "revision", "asked_at"]
FAILS = []
WARNS = []

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def ok(m):
    print(f"  ✓ {m}")


def bad(m, fix=""):
    FAILS.append(m)
    print(f"  ✕ {m}" + (f"\n      → {fix}" if fix else ""))


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig") if p.exists() else ""


def iso(v) -> bool:
    if not isinstance(v, str):
        return False
    try:
        return datetime.fromisoformat(v).tzinfo is not None
    except ValueError:
        return False


def check_files():
    print("Các mảnh")
    for rel, what in [("CLAUDE.md", "luật engine"), ("workflow.yaml", "bản đồ"), (".claude/commands/run.md", "lệnh /run"),
                      ("runs/run.template.json", "khuôn run.json")]:
        (ok if (ROOT / rel).exists() else lambda m: bad(m, f"tạo {rel} theo engine.md"))(f"{rel} · {what}")
    if (ROOT / ".claude/skills/run").exists():
        bad(".claude/skills/run/ đang tồn tại", "xóa thư mục này: /run chỉ nằm ở .claude/commands/run.md")


def check_skills():
    print("Skill")
    for s in SKILLS:
        p = ROOT / ".claude/skills" / s / "SKILL.md"
        if p.exists():
            ok(s)
        elif (ROOT / ".claude/skills" / s / s / "SKILL.md").exists():
            bad(f"{s} bị lồng hai tầng", f"chuyển .claude/skills/{s}/{s}/* lên .claude/skills/{s}/")
        else:
            bad(f"thiếu {s}", f"giải nén _tai-ve/skills/{s}.zip vào .claude/skills/")
    extra = sorted(p.name for p in (ROOT / ".claude/skills").glob("*") if p.is_dir() and p.name not in SKILLS)
    if extra:
        bad("có skill ngoài P0: " + ", ".join(extra), "P0 chỉ dùng 5 skill của Buổi 2–4")


def check_workflow():
    print("workflow.yaml")
    t = read(ROOT / "workflow.yaml")
    if not t:
        return
    t = "\n".join(l.split(" #")[0].rstrip() for l in t.splitlines())
    ids = re.findall(r"^\s*-\s*id:\s*['\"]?([\w-]+)", t, re.M)
    want = [s[0] for s in STEPS]
    if ids == want:
        ok("4 bước đúng thứ tự: " + " → ".join(ids))
    else:
        bad(f"bước đang là {ids}", f"đúng 4 bước theo thứ tự {want}")
    blocks = re.split(r"^\s*-\s*id:", t, flags=re.M)[1:]
    for (sid, skill, gate), b in zip(STEPS, blocks):
        gids = re.findall(r"^\s+id:\s*['\"]?([\w-]+)", b, re.M)
        if gate:
            (ok if gate in gids else lambda m: bad(m, f"bước {sid} có gate: {{id: {gate}, title, proposal}}"))(f"bước {sid} · cổng {gate}")
            if f"runs/<run_id>/gates/{gate}.md" not in b:
                bad(f"bước {sid}: proposal chưa phải runs/<run_id>/gates/{gate}.md")
        elif not re.search(r"gate:\s*null", b):
            bad(f"bước {sid} phải có gate: null")
        for key in ("skill", "who", "reads", "writes"):
            if not re.search(rf"^\s+{key}:", b, re.M):
                bad(f"bước {sid} thiếu khóa {key}")
        for sk in skill.split(" + "):
            if sk not in b:
                bad(f"bước {sid} chưa ghi skill {sk}")


def check_run_md():
    print("run.md")
    t = read(ROOT / ".claude/commands/run.md")
    if not t:
        return
    before = len(FAILS)
    fm = t.split("---")[1] if t.startswith("---") else ""
    (ok if "disable-model-invocation: true" in fm else lambda m: bad(m, "thêm dòng này vào frontmatter"))("disable-model-invocation: true")
    for k in ["$ARGUMENTS", "--approve", "--revise", "--run-id", "--question", "--trigger", "--auto-approve", "auto_approve",
              "Tự duyệt · chạy thẳng"]:
        if k not in t:
            bad(f"run.md chưa nói tới {k}", "engine.md mục 4" if "approve" in k.lower() or "chạy thẳng" in k else "")
    for s in ["status: needs_approval", "status: succeeded", "status: failed"]:
        if s not in t:
            bad(f"run.md thiếu dòng status `{s} · …`")
    for g in ["cleaning_plan", "framing", "storyline"]:
        if g not in t:
            bad(f"run.md chưa nói cổng {g} làm gì")
    if len(FAILS) == before:
        ok("tham số (gồm --auto-approve), 3 cổng, 3 dòng status")


def check_claude_md():
    print("CLAUDE.md")
    t = read(ROOT / "CLAUDE.md")
    if not t:
        return
    n = len(re.findall(r"^\s*\d+\.", t, re.M))
    (ok if n >= 7 else lambda m: bad(m, "đủ 7 luật đánh số theo engine.md mục 5"))(f"{n} luật đánh số")
    for k in ["/run", "needs_approval", "run.json"]:
        if k not in t:
            bad(f"CLAUDE.md chưa nhắc {k}")


def run_problems(p: Path, template: bool) -> list:
    try:
        d = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception as e:
        return [f"không đọc được JSON: {e}"]
    pr = []
    miss = [f for f in RUN_FIELDS if f not in d]
    if miss:
        pr.append("thiếu trường " + ", ".join(miss))
        return pr
    if not template and d["run_id"] != p.parent.name:
        pr.append(f"run_id {d['run_id']} khác tên thư mục {p.parent.name}")
    if not re.fullmatch(rf"\d{{8}}-\d{{4}}-{re.escape(str(d['project']))}(-\d+)?", str(d["run_id"])):
        pr.append(f"run_id {d['run_id']} chưa đúng dạng YYYYMMDD-HHMM-<project>")
    if not (ROOT / "projects" / str(d["project"])).is_dir():
        pr.append(f"project {d['project']} không có trong projects/")
    if d["trigger"] not in ("chat", "app"):
        pr.append(f"trigger {d['trigger']} không phải chat/app")
    if d["status"] not in STATUS:
        pr.append(f"status {d['status']} lạ")
    for k in ("created_at", "updated_at"):
        if not iso(d[k]):
            pr.append(f"{k} không phải ISO 8601 có múi giờ")
    st = d["steps"]
    if [s.get("id") for s in st] != [s[0] for s in STEPS]:
        pr.append("steps phải đủ 4 bước clean, diagnose, report, deck")
    else:
        for s, (sid, skill, _) in zip(st, STEPS):
            if s.get("skill") != skill:
                pr.append(f"bước {sid}: skill phải là '{skill}'")
            if s.get("status") not in STATUS:
                pr.append(f"bước {sid}: status lạ {s.get('status')}")
            for k in ("started_at", "finished_at"):
                if s.get(k) is not None and not iso(s.get(k)):
                    pr.append(f"bước {sid}: {k} không phải ISO 8601")
            act = s.get("active_seconds")
            if not isinstance(act, int) or act < 0:
                pr.append(f"bước {sid}: active_seconds phải là số nguyên ≥ 0")
            elif s.get("status") == "succeeded" and act == 0 and not template:
                WARNS.append(f"runs/{d['run_id']}: bước {sid} xong mà active_seconds = 0 (thời lượng bước này sẽ hiện 0 giây)")
            if s.get("status") in ("running", "needs_approval", "succeeded", "failed") and not s.get("started_at"):
                pr.append(f"bước {sid} đã bắt đầu mà chưa có started_at")
            if s.get("status") == "succeeded" and not s.get("finished_at"):
                pr.append(f"bước {sid} xong mà chưa có finished_at")
    if not template and iso(d["created_at"]) and iso(d["updated_at"]) and isinstance(st, list):
        from datetime import datetime
        try:
            span = (datetime.fromisoformat(d["updated_at"]) - datetime.fromisoformat(d["created_at"])).total_seconds()
            tot = sum(s.get("active_seconds") or 0 for s in st if isinstance(s.get("active_seconds"), int))
            if tot > span + 60:
                pr.append(f"tổng active_seconds {tot} giây lớn hơn thời gian từ created_at tới updated_at ({int(span)} giây): "
                          "số giây đang bị ước lượng. Đo bằng runs/<run_id>/.step_clock theo engine.md mục Thời gian làm việc")
        except Exception:
            pass
    g = d["gate"]
    if d["status"] == "needs_approval":
        if not isinstance(g, dict):
            pr.append("needs_approval mà gate là null")
        else:
            gm = [f for f in GATE_FIELDS if f not in g]
            if gm:
                pr.append("gate thiếu " + ", ".join(gm))
            want = {s[0]: s[2] for s in STEPS}
            if g.get("step") in want and want[g["step"]] != g.get("id"):
                pr.append(f"gate.id {g.get('id')} không khớp bước {g.get('step')}")
            if g.get("proposal_file") != f"runs/{d['run_id']}/gates/{g.get('id')}.md":
                pr.append("gate.proposal_file phải là runs/<run_id>/gates/<gate_id>.md")
            elif not template and not (ROOT / g["proposal_file"]).exists():
                pr.append(f"chưa có file đề xuất {g['proposal_file']}")
            elif not template and len(read(ROOT / g["proposal_file"]).strip()) < 200:
                pr.append("file đề xuất gần như trống")
            if not isinstance(g.get("revision"), int):
                pr.append("gate.revision phải là số nguyên")
            if not iso(g.get("asked_at")):
                pr.append("gate.asked_at không phải ISO 8601")
            waiting = [s["id"] for s in st if s.get("status") == "needs_approval"]
            if waiting != [g.get("step")]:
                pr.append("đúng một bước needs_approval và trùng gate.step")
    elif g is not None:
        pr.append("không chờ duyệt thì gate phải là null")
    if not isinstance(d["outputs"], list):
        pr.append("outputs phải là danh sách")
    elif not template:
        for o in d["outputs"]:
            if "\\" in o or not (ROOT / o).exists():
                pr.append(f"outputs có đường dẫn không tồn tại hoặc dùng \\: {o}")
    if d["status"] == "succeeded":
        outs = " ".join(d["outputs"]).lower()
        if not (outs.count(".html") >= 2 and ".pptx" in outs):
            pr.append("succeeded phải có report HTML, deck HTML, deck PPTX trong outputs")
    if d["status"] == "failed" and not (isinstance(d["error"], dict) and d["error"].get("message")):
        pr.append("failed phải có error {step, message}")
    if "auto_approve" in d and not isinstance(d["auto_approve"], bool):
        pr.append("auto_approve phải là true hoặc false")
    if d.get("auto_approve") is True:
        if d["status"] == "needs_approval":
            pr.append("lượt chạy thẳng không được dừng ở cổng")
        if not template:
            for gid in ("cleaning_plan", "framing", "storyline"):
                f = ROOT / "runs" / d["run_id"] / "gates" / f"{gid}.md"
                step_done = {"cleaning_plan": "clean", "framing": "diagnose", "storyline": "deck"}[gid]
                done = any(s.get("id") == step_done and s.get("status") == "succeeded" for s in d["steps"])
                if done and (not f.exists() or "Tự duyệt · chạy thẳng" not in read(f)[:300]):
                    pr.append(f"lượt chạy thẳng: gates/{gid}.md phải có và mở đầu bằng 'Tự duyệt · chạy thẳng'")
    return pr


def check_runs():
    print("run.json")
    tpl = ROOT / "runs/run.template.json"
    if tpl.exists():
        pr = run_problems(tpl, True)
        (ok if not pr else lambda m: bad(m, "; ".join(pr)))("runs/run.template.json đúng khuôn")
    runs = sorted((ROOT / "runs").glob("*/run.json"))
    if not runs:
        print("  · chưa có lượt chạy nào")
    for p in runs:
        pr = run_problems(p, False)
        (ok if not pr else lambda m: bad(m, "; ".join(pr)))(f"runs/{p.parent.name}/run.json")


def main():
    print(f"Kiểm engine ở {ROOT}\n")
    check_files()
    check_skills()
    check_workflow()
    check_run_md()
    check_claude_md()
    check_runs()
    for w in WARNS:
        print(f"  ! {w}")
    print(("\nPASS" + (f" · {len(WARNS)} cảnh báo" if WARNS else "")) if not FAILS else f"\nFAIL · {len(FAILS)} lỗi")
    sys.exit(0 if not FAILS else 1)


if __name__ == "__main__":
    main()
