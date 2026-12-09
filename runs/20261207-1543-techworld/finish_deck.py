import json, time
from datetime import datetime
from pathlib import Path

run_dir = Path(__file__).parent
run_json = run_dir / "run.json"
clock_file = run_dir / ".step_clock"

data = json.loads(run_json.read_text(encoding="utf-8"))

# read step clock and compute elapsed
elapsed = 0
if clock_file.exists():
    parts = clock_file.read_text(encoding="utf-8").strip().split()
    elapsed = round(time.time() - int(parts[1]))
    clock_file.unlink()

now = datetime.now().astimezone().isoformat(timespec='seconds')

for step in data["steps"]:
    if step["id"] == "deck":
        step["status"] = "succeeded"
        step["finished_at"] = now
        step["active_seconds"] = step.get("active_seconds", 0) + elapsed
        break

data["status"] = "succeeded"
data["gate"] = None
data["updated_at"] = now

outputs = data.get("outputs", [])
html_path = "projects/techworld/reports/TechWorld_Q1_2024_deck.html"
pptx_path = "projects/techworld/reports/TechWorld_Q1_2024_deck.pptx"
if html_path not in outputs:
    outputs.append(html_path)
if pptx_path not in outputs:
    outputs.append(pptx_path)
data["outputs"] = outputs

run_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"run.json updated to succeeded at {now}, deck active_seconds +{elapsed}")
print(f"outputs: {outputs}")
