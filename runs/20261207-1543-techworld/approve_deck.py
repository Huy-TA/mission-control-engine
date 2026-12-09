import json, time
from datetime import datetime
from pathlib import Path

run_dir = Path(__file__).parent
run_json = run_dir / "run.json"

data = json.loads(run_json.read_text(encoding="utf-8"))

now = datetime.now().astimezone().isoformat(timespec='seconds')
data["status"] = "running"
data["gate"] = None
data["updated_at"] = now

for step in data["steps"]:
    if step["id"] == "deck":
        step["status"] = "running"
        break

run_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

# write step clock
(run_dir / ".step_clock").write_text(f"deck {int(time.time())}", encoding="utf-8")
print(f"run.json updated to running at {now}")
