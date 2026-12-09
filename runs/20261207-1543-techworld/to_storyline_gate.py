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

# Stop deck clock
clock_data = clock_path.read_text(encoding="utf-8").strip()
step_id, start_epoch = clock_data.split()
elapsed = round(now_epoch - float(start_epoch))

for step in run["steps"]:
    if step["id"] == step_id:
        step["active_seconds"] = step.get("active_seconds", 0) + elapsed
        break

# Set run to needs_approval at storyline gate
run["status"] = "needs_approval"
run["gate"] = {
    "id": "storyline",
    "step": "deck",
    "title": "Storyline deck",
    "summary": "18 slide theo Pyramid, 10 finding slides (Kênh, Driver, Biên, Vùng, Ngành, Nhà cung cấp, GMV driver, Giao hàng×Hoàn, Giao hàng×Điểm, Marketing correlation). 3 khuyến nghị (Marketing P1 Q1/2025, Sales P2 30 ngày, Ops P3 Q2/2025). Outline PASS 0 lỗi.",
    "proposal_file": "runs/20261207-1543-techworld/gates/storyline.md",
    "revision": 0,
    "asked_at": now_iso
}
run["updated_at"] = now_iso
run_path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")

# Delete clock (waiting for approval)
clock_path.unlink()
print(f"deck step paused at storyline gate ({elapsed}s elapsed this segment)")
