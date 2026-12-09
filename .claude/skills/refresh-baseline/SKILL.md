---
name: refresh-baseline
description: Bản chuẩn cho lượt refresh của engine Mission Control. Lấy một lượt đã duyệt đủ cổng làm bản chuẩn, rồi ở mỗi lượt refresh so kế hoạch làm sạch mới với bản chuẩn, chuyển framing sang quý mới đủ ngày và so khung deck với deck đã duyệt. Dùng khi /run có --set-baseline hoặc --refresh.
metadata:
  version: "1.1.1"
---

# refresh-baseline

Skill này giúp một lượt chạy theo lịch **dùng lại quyết định người đã duyệt**, và chỉ dừng khi có điều khác lần đã duyệt.
Mọi so sánh do script `scripts/rb.py` làm, chỉ dùng thư viện chuẩn của Python. Claude không tự quyết action nào khớp hay
không khớp.

Chạy mọi lệnh từ gốc engine. `<p>` là `projects/<project>`.

## 1 · Đặt bản chuẩn

```text
python .claude/skills/refresh-baseline/scripts/rb.py set --project <p> --run runs/<run_id>
```

- Chỉ nhận lượt `succeeded` của đúng project.
- Đọc `runs/<run_id>/chot/plan.json` và `chot/framing.json` nếu có. Không có thư mục `chot/` thì đọc `log/plan.json` và
  `analysis/framing.json` của project, và chỉ khi lượt đó là lượt mới nhất của project.
- Ghi `<p>/baseline.json`: quyết định làm sạch (mỗi action một **chữ ký** và quyết định `approved`/`rejected`), framing đã
  duyệt (KPI, chỉ số, cây driver, chiều, giả thuyết, `flag_policy`), kiểu so sánh (`yoy`/`pop`), và **khung deck** đã duyệt
  (`storyline`: loại slide, lát cắt, nguồn phân tích) lấy từ `chot/story_arc.json`, hoặc `reports/story_arc.json` khi lượt đó
  là lượt mới nhất và có deck. Lượt không có deck thì `storyline` = `null`.

## 2 · Lượt refresh, bước làm sạch

Sau `dq.py profile` và `dq.py assess` (như skill `data-quality-cleaning`):

```text
python .claude/skills/refresh-baseline/scripts/rb.py match --project <p>
```

- **Chữ ký** của một action = operation · cột · predicate/rule (thêm giá trị với `nullify_value`). Mã `VAL-003` hay số dòng
  đổi giữa hai lần chạy không làm chữ ký đổi.
- Action có chữ ký trong bản chuẩn: script ghi lại quyết định cũ vào `log/plan.json`.
- Action có chữ ký mới: để `proposed`.
- Ghi `<p>/log/refresh_match.json`, in bảng so sánh.
- **Mã thoát 0:** mọi action khớp, chạy tiếp `dq.py clean`. **Mã thoát 3:** có action mới, dừng ở cổng `cleaning_plan`.

## 3 · Lượt refresh, bước phân tích

Sau `kda.py context` và `kda.py frame --force` (bản nháp mới):

```text
python .claude/skills/refresh-baseline/scripts/rb.py frame --project <p>
```

- Framing mới = framing của bản chuẩn, chỉ thay `source`, `fingerprint`, `date_column` và **kỳ**.
- Kỳ = **quý gần nhất có dữ liệu ≥ 85% số ngày**, so với cùng quý năm trước (`yoy`) hoặc quý liền trước (`pop`), theo kiểu so
  sánh của bản chuẩn. Quý so sánh cũng phải đủ ngày.
- Câu hỏi viết lại theo kỳ mới: `<KPI chính> <kỳ mới> so với <kỳ so sánh>: đổi bao nhiêu, ở đâu, vì sao?`
- **Mã thoát 0:** `framing.json` đã `approved`; chạy `kda.py frame` (không `--force`) để kiểm, rồi `describe`, `diagnose`.
- **Mã thoát 3:** dữ liệu đã sang quý mới (quý sau kỳ đang báo có dữ liệu ≥ 20% số ngày) nhưng quý đó chưa đủ ngày, nên kỳ đủ
  ngày gần nhất vẫn là kỳ lượt `succeeded` trước đã báo. `framing.json` để `draft`, dừng ở cổng `framing`: người duyệt chọn báo
  lại kỳ cũ trên dữ liệu mới (Duyệt) hay đổi kỳ, ví dụ tháng mới nhất so với cùng tháng năm trước (Yêu cầu sửa).

## 3b · Lượt refresh, bước deck

Sau `deck.py scaffold --force` và `deck.py outline` PASS (skill `executive-deck-html`):

```text
python .claude/skills/refresh-baseline/scripts/rb.py storyline --project <p>
```

- **Khung deck** = tập loại slide (`layout`), tập lát cắt (chart `descriptive.segments.<chiều>`), tập nguồn phân tích (phần đầu
  của `ref`). Chữ, số, số slide finding không tính: lần nào cũng đổi theo dữ liệu.
- Ghi `<p>/log/refresh_storyline.json`, in bảng so khung.
- **Mã thoát 0:** khung khớp bản chuẩn, build deck với `--approve`. **Mã thoát 3:** bản chuẩn chưa có khung deck, hoặc có
  loại slide / lát cắt / nguồn thêm hay mất: dừng ở cổng `storyline`.

## 4 · Cuối mỗi lượt `succeeded`

```text
python .claude/skills/refresh-baseline/scripts/rb.py snapshot --project <p> --run runs/<run_id>
```

Chép `plan.json` và `framing.json` của lượt vào `runs/<run_id>/chot/`, thêm `reports/story_arc.json` khi lượt có deck PPTX
trong `outputs` và storyline đã `approved`, để sau này lượt nào cũng chọn làm bản chuẩn được.

## Khác

- `rb.py show --project <p>`: in bản chuẩn đang dùng.
- `rb.py match --on-new skip`: đi tiếp mà không làm các action mới (để `proposed`). Chỉ dùng khi người vận hành đã chọn rõ chế
  độ này; mặc định là `stop`.
- Mã thoát 1 là lỗi (thiếu file, lượt chưa xong…): lượt chạy `failed`, chép nguyên dòng `LỖI:` vào `error.message`.
