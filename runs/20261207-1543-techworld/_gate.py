import json, time
from datetime import datetime
from pathlib import Path

d = Path(__file__).parent
clock = d / ".step_clock"
step_id, epoch = clock.read_text(encoding="utf-8").split()
run = json.loads((d / "run.json").read_text(encoding="utf-8"))
ts = datetime.now().astimezone().isoformat(timespec="seconds")
step = next(s for s in run["steps"] if s["id"] == step_id)
step["active_seconds"] += round(time.time() - int(epoch))
step["status"] = "needs_approval"
run["status"] = "needs_approval"
run["updated_at"] = ts
run["gate"] = {
    "id": "cleaning_plan", "step": "clean", "title": "Kế hoạch làm sạch",
    "summary": "12 action đề xuất cho techworld_ecommerce_dirty.csv: cắt khoảng trắng, chuẩn hóa Region, Traffic_Source, Order_Status, cách ly 80 dòng trùng, đổi 824 ngày dd/mm về ISO, gắn cờ vi phạm luật và ngoại lai Net_Profit. Cần quyết riêng hai action rủi ro cao VAL-003 (Quantity = -1) và VAL-004 (Net_Profit = 0).",
    "proposal_file": f"runs/{run['run_id']}/gates/cleaning_plan.md",
    "revision": 0, "asked_at": ts}
(d / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
clock.unlink()
print(run["status"], step_id, step["active_seconds"])
