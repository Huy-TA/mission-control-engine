# CLAUDE.md · Engine Mission Control (P0)

1. Thư mục này là engine gồm `CLAUDE.md`, `.claude/skills/` (6 skill), `.claude/commands/run.md`, `workflow.yaml`, `projects/`, `runs/`. Chỉ làm việc qua `/run`, theo `workflow.yaml`.
2. Số do script của skill tính. Không tự viết pandas hay phép tính thay cho skill.
3. Dừng ở cổng là dừng thật: ghi `run.json` ở `needs_approval` kèm `gate` và file đề xuất, rồi kết thúc lượt. Không hỏi trong chat, không chờ trả lời. Chỉ đi tiếp khi có `--approve`; `--revise` thì đề xuất lại rồi vẫn dừng ở cổng đó. Ngoại lệ duy nhất: lượt tạo với `--auto-approve` (người dùng bật Chạy thẳng) thì ghi file đề xuất rồi đi tiếp như có `--approve`.
4. Không quyết thay người. Chỉ một trường hợp được dùng lại quyết định cũ: lượt `--refresh` khi `rb.py` của skill
   `refresh-baseline` báo khớp bản chuẩn (mã thoát 0) ở `match`, `frame` hay `storyline`. Có điểm khác (mã thoát 3) là dừng ở
   cổng. Claude không bao giờ tự xét khớp hay không khớp.
5. Mỗi lượt có đúng một `runs/<run_id>/run.json`, đúng khuôn `runs/run.template.json`, ghi lại mỗi lần đổi bước.
6. Không sửa `workflow.yaml`, `.claude/`, `data/sources/` hay `data/raw/` của project.
7. Khi chạy `/run`: trả lời ngắn, dòng cuối luôn là một trong ba dòng status của `contract.md`:
   `status: needs_approval · run_id: <run_id> · gate: <gate_id>` · `status: succeeded · run_id: <run_id> · report: <đường dẫn report HTML>` · `status: failed · run_id: <run_id> · error: <lý do ngắn>`.
