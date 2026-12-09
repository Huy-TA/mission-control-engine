"""Cập nhật run.json của lượt này.
python _state.py approve                      -> running, gate null (chỉ khi needs_approval)
python _state.py start <step>                 -> bước running, ghi .step_clock
python _state.py stop <step> <status>         -> cộng active_seconds, đặt status bước, xóa .step_clock
python _state.py output <path>                -> thêm vào outputs
python _state.py gate <id> <step> <title> <summary_file>  -> needs_approval + khối gate
python _state.py fail <step> <message>
"""
import json, sys, time
from datetime import datetime
from pathlib import Path

d = Path(__file__).parent
rj = d / "run.json"
clock = d / ".step_clock"
run = json.loads(rj.read_text(encoding="utf-8"))
ts = datetime.now().astimezone().isoformat(timespec="seconds")
steps = {s["id"]: s for s in run["steps"]}
cmd, args = sys.argv[1], sys.argv[2:]


def stop_clock():
    if clock.exists():
        sid, epoch = clock.read_text(encoding="utf-8").split()
        steps[sid]["active_seconds"] += round(time.time() - int(epoch))
        clock.unlink()


if cmd == "approve":
    assert run["status"] == "needs_approval", run["status"]
    run["status"], run["gate"] = "running", None
elif cmd == "start":
    stop_clock()
    s = steps[args[0]]
    s["status"] = "running"
    s["started_at"] = s["started_at"] or ts
    run["status"] = "running"
    clock.write_text(f"{args[0]} {int(time.time())}\n", encoding="utf-8")
elif cmd == "stop":
    stop_clock()
    steps[args[0]]["status"] = args[1]
    if args[1] == "succeeded":
        steps[args[0]]["finished_at"] = ts
elif cmd == "output":
    if args[0] not in run["outputs"]:
        run["outputs"].append(args[0])
elif cmd == "gate":
    gid, sid, title, summary_file = args
    stop_clock()
    steps[sid]["status"] = "needs_approval"
    run["status"] = "needs_approval"
    run["gate"] = {"id": gid, "step": sid, "title": title,
                   "summary": Path(summary_file).read_text(encoding="utf-8").strip(),
                   "proposal_file": f"runs/{run['run_id']}/gates/{gid}.md", "revision": 0, "asked_at": ts}
elif cmd == "fail":
    stop_clock()
    steps[args[0]]["status"] = "failed"
    run["status"], run["gate"], run["error"] = "failed", None, {"step": args[0], "message": args[1]}
else:
    sys.exit(f"lệnh lạ: {cmd}")
run["updated_at"] = ts
rj.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
print(run["status"], {k: (v["status"], v["active_seconds"]) for k, v in steps.items()})
