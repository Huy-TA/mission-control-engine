import json, time
from datetime import datetime
from pathlib import Path

root = Path(__file__).parent.parent.parent
run_dir = Path(__file__).parent

# 1. Set framing.json status to approved
framing_path = root / "projects/techworld/analysis/framing.json"
framing = json.loads(framing_path.read_text(encoding="utf-8"))
framing["status"] = "approved"
framing_path.write_text(json.dumps(framing, ensure_ascii=False, indent=2), encoding="utf-8")
print("framing.json -> approved")

# 2. Update run.json: status running, gate null, diagnose running
run_path = run_dir / "run.json"
run = json.loads(run_path.read_text(encoding="utf-8"))
run["status"] = "running"
run["gate"] = None
now = datetime.now().astimezone().isoformat(timespec="seconds")
run["updated_at"] = now
for step in run["steps"]:
    if step["id"] == "diagnose":
        step["status"] = "running"
        # started_at already set
        break
run_path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
print("run.json -> running, gate=null")

# 3. Write step clock
clock_path = run_dir / ".step_clock"
clock_path.write_text(f"diagnose {time.time()}\n", encoding="utf-8")
print(f"step clock started: {time.time()}")
