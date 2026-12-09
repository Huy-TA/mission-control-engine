import json
from pathlib import Path

p = Path("projects/techworld/log/plan.json")
plan = json.loads(p.read_text(encoding="utf-8"))
acts = plan["actions"] if isinstance(plan, dict) else plan
n = 0
for a in acts:
    if a["status"] == "proposed":
        a["status"] = "approved"
        n += 1
p.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
print("approved", n, "of", len(acts), [a["status"] for a in acts])
