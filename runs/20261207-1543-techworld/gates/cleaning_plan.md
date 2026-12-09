# Cổng `cleaning_plan` · Kế hoạch làm sạch

- **Lượt:** `20261207-1543-techworld` · **Project:** `techworld` · **Revision:** 0
- **File:** `projects/techworld/data/raw/techworld_ecommerce_dirty.csv` · 5000 dòng × 19 cột
- **Luật:** `MEMORY.md` (14 column rules, 2 row rules, 0 tags) · **Policy:** `conservative` (không action nào duyệt trước)
- **Memory:** 14 cột có luật · 2 lessons (khai trước từ `CLAUDE.md`)
- Output nguyên văn của script: `runs/20261207-1543-techworld/gates/cleaning_plan.out.txt`; bảng chép từ `projects/techworld/log/assessment.md`.

Chưa có gì bị thay đổi.

## Bảng đề xuất (12 action: 7 fix · 3 flag · 2 ask)

| Action ID | Dimension | Issue | Rows | Operation | Kind | Risk | Status |
|---|---|---|---|---|---|---|---|
| `VAL-001` | Validity | 75 values in 'Customer_ID' have leading/trailing whitespace | 75 | `strip_whitespace` | fix | low | `proposed` |
| `VAL-002` | Validity | 147 values in 'Region' have leading/trailing whitespace | 147 | `strip_whitespace` | fix | low | `proposed` |
| `CNS-001` | Consistency | 'Region': 200 value(s) in 4 spelling(s) map to the declared spelling | 200 | `map_values` | fix | low | `proposed` |
| `CNS-002` | Consistency | 'Traffic_Source': 49 value(s) in 2 spelling(s) map to the declared spelling | 49 | `map_values` | fix | low | `proposed` |
| `CNS-003` | Consistency | 'Order_Status': 144 value(s) in 1 spelling(s) map to the declared spelling | 144 | `map_values` | fix | low | `proposed` |
| `UNQ-001` | Uniqueness | 80 duplicate rows | 80 | `quarantine_exact_duplicates` | fix | medium | `proposed` |
| `VAL-003` | Validity | 'Quantity' repeats the value -1 2 times -- possible sentinel for 'unknown' | 2 | `nullify_value` | ask | high | `proposed` |
| `VAL-004` | Validity | 'Net_Profit' repeats the value 0 60 times -- possible sentinel for 'unknown' | 60 | `nullify_value` | ask | high | `proposed` |
| `VAL-005` | Validity | 2 values in 'Quantity' are outside the declared range [1, inf] | 2 | `flag_rows` | flag | low | `proposed` |
| `CNS-004` | Consistency | Date column 'Order_Date' mixes 4096 ISO and 824 DD/MM/YYYY values | 824 | `standardize_dates` | fix | medium | `proposed` |
| `CNS-005` | Consistency | Row rule 'unit_price_within_line' violated by 123 rows (Unit_Price <= Sales); 230 row(s) skipped as unevaluable | 123 | `flag_rows` | flag | low | `proposed` |
| `ACC-001` | Accuracy | 'Net_Profit': 164 value(s) outside [-451.4, 721.4] by modified_z_score (skew=1.659) | 164 | `flag_outliers` | flag | low | `proposed` |

## Notes (không có action)

- **Timeliness** — as_of not declared; dates compared with today (2026-12-07). (`MEMORY.md` cố ý không khai `as_of` vì dữ liệu được bổ sung theo kỳ.)
- **Completeness** — 'Review_Rating': optional column, 590 empty (expected)
- **Completeness** — 'Review_Text': optional column, 492 empty (expected)

## Hậu quả của action rủi ro cao hoặc không đảo ngược được

- `VAL-003` (high, không đảo ngược): làm trống 2 ô `Quantity = -1`. Nếu -1 là đơn trả hàng thật thì mất số lượng của 2 dòng đó; nếu từ chối, 2 dòng vẫn bị `VAL-005` gắn cờ `OUT_OF_RANGE:Quantity`.
- `VAL-004` (high, không đảo ngược): làm trống 60 ô `Net_Profit = 0`. Lợi nhuận 0 có thể là thật (bán hoà vốn, khuyến mãi); làm trống sẽ đổi tổng và biên lợi nhuận. Bài học khai trước trong `MEMORY.md` nói `Net_Profit` âm là hợp lệ và chỉ gắn cờ, không sửa và không null; nguyên tắc đó cũng gợi ý nên thận trọng với giá trị 0.
- `CNS-001`, `CNS-002`, `CNS-003` (không đảo ngược): gộp chữ thường về chính tả đã khai (`east → East`, `facebook ads → Facebook Ads`, `completed → Completed`…). Chính tả gốc không giữ lại trong file cleaned.
- `CNS-004` (medium, không đảo ngược): đổi 824 ngày `DD/MM/YYYY` về `YYYY-MM-DD` theo `date_order: dayfirst` đã khai trong `MEMORY.md`.
- `UNQ-001` (medium): 80 dòng trùng hoàn toàn được cách ly vào `data/quarantine/`, không xoá; mọi số đếm và tổng doanh thu sẽ đổi.

## Luật văn xuôi chưa có trong JSON, chỗ lệch giữa `CLAUDE.md` và `MEMORY.md`

- `CLAUDE.md` nói `Return_Flag = 1` là đơn đã hoàn và `Order_Status` có `Returned`: chưa có luật dòng nào ràng buộc hai cột khớp nhau.
- `CLAUDE.md` yêu cầu "cẩn thận với Tết ở tháng 1–2", nhưng `MEMORY.md` chưa khai `tag_rules.TET_PEAK`, nên `ACC-001` có thể gắn cờ ngoại lai cho các dòng mùa Tết.
- `CLAUDE.md` nói `Order_ID` và `Customer_ID` là identifier, không tính ngoại lai; `MEMORY.md` đã khai đúng như vậy (`type: identifier`). Không có chỗ lệch.
- `CLAUDE.md` nói không impute `Review_Rating`; `MEMORY.md` khai `optional: true`, engine không đề xuất điền. Khớp.

## Bài học từ lượt trước (chỉ nhắc, không tự quyết)

- 2026-09-03 · `Review_Rating`: không impute, giữ NaN như một phân khúc riêng.
- 2026-09-03 · `Net_Profit`: giá trị âm hợp lệ, chỉ gắn cờ để xem, không sửa và không null. Liên quan tới `VAL-004` và `ACC-001`.

## Câu hỏi cho người duyệt

1. Duyệt cả 12 action như đề xuất, hay từ chối action nào (nhất là `VAL-003`, `VAL-004`)?
2. `Net_Profit = 0` (60 dòng) là mã "không rõ" hay lợi nhuận bằng 0 thật?
3. `Quantity = -1` (2 dòng) là mã "không rõ" hay đơn trả hàng?
4. Có luật business nào cần biết thêm trước khi làm sạch không? (ví dụ khoảng ngày Tết cho `TET_PEAK`, luật khớp `Return_Flag` với `Order_Status`)

## Cách trả lời

- Duyệt: `/run techworld --run-id 20261207-1543-techworld --approve`
- Sửa: `/run techworld --run-id 20261207-1543-techworld --revise "<yêu cầu>"` (ví dụ `--revise "từ chối VAL-004"`)
