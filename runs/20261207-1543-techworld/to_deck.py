import json, time
from datetime import datetime
from pathlib import Path

root = Path(__file__).parent.parent.parent
run_dir = Path(__file__).parent

run_path = run_dir / "run.json"
clock_path = run_dir / ".step_clock"
run = json.loads(run_path.read_text(encoding="utf-8"))

now_epoch = time.time()
now_iso = datetime.now().astimezone().isoformat(timespec="seconds")

# Stop report clock
clock_data = clock_path.read_text(encoding="utf-8").strip()
step_id, start_epoch = clock_data.split()
elapsed = round(now_epoch - float(start_epoch))

for step in run["steps"]:
    if step["id"] == step_id:
        step["active_seconds"] = step.get("active_seconds", 0) + elapsed
        step["status"] = "succeeded"
        step["finished_at"] = now_iso
        break

# Add report to outputs
report_path = "projects/techworld/reports/TechWorld_2022-2024_Report.html"
if report_path not in run["outputs"]:
    run["outputs"].append(report_path)

# Mark deck as running
for step in run["steps"]:
    if step["id"] == "deck":
        step["status"] = "running"
        step["started_at"] = now_iso
        break

run["updated_at"] = now_iso
run_path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")

# Start deck clock
clock_path.write_text(f"deck {now_epoch}\n", encoding="utf-8")
print(f"report succeeded ({elapsed}s), deck clock started")
