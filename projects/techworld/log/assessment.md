# Data Quality Assessment

- **File:** `techworld_ecommerce_dirty.csv`
- **Rows:** 5454  ·  **Columns:** 19
- **Rules:** `MEMORY.md` (14 column rules, 2 row rules, 0 tags)
- **as_of:** 2026-12-09 (today — not declared)
- **Policy:** `conservative`
- **Generated:** 2026-12-09T09:37:41
- **Actions:** 12 — 7 fix · 3 flag · 2 ask

## Proposed actions (execution order)

| Action ID | Dimension | Issue | Rows | Operation | Kind | Risk | Status |
|---|---|---|---|---|---|---|---|
| `VAL-001` | Validity | 77 values in 'Customer_ID' have leading/trailing whitespace | 77 | `strip_whitespace` | fix | low | `proposed` |
| `VAL-002` | Validity | 165 values in 'Region' have leading/trailing whitespace | 165 | `strip_whitespace` | fix | low | `proposed` |
| `CNS-001` | Consistency | 'Region': 218 value(s) in 4 spelling(s) map to the declared spelling | 218 | `map_values` | fix | low | `proposed` |
| `CNS-002` | Consistency | 'Traffic_Source': 54 value(s) in 2 spelling(s) map to the declared spelling | 54 | `map_values` | fix | low | `proposed` |
| `CNS-003` | Consistency | 'Order_Status': 154 value(s) in 1 spelling(s) map to the declared spelling | 154 | `map_values` | fix | low | `proposed` |
| `UNQ-001` | Uniqueness | 84 duplicate rows | 84 | `quarantine_exact_duplicates` | fix | medium | `proposed` |
| `VAL-003` | Validity | 'Quantity' repeats the value -1 2 times -- possible sentinel for 'unknown' | 2 | `nullify_value` | ask | high | `proposed` |
| `VAL-004` | Validity | 'Net_Profit' repeats the value 0 61 times -- possible sentinel for 'unknown' | 61 | `nullify_value` | ask | high | `proposed` |
| `VAL-005` | Validity | 2 values in 'Quantity' are outside the declared range [1, inf] | 2 | `flag_rows` | flag | low | `proposed` |
| `CNS-004` | Consistency | Date column 'Order_Date' mixes 4476 ISO and 894 DD/MM/YYYY values | 894 | `standardize_dates` | fix | medium | `proposed` |
| `CNS-005` | Consistency | Row rule 'unit_price_within_line' violated by 137 rows (Unit_Price <= Sales); 256 row(s) skipped as unevaluable | 137 | `flag_rows` | flag | low | `proposed` |
| `ACC-001` | Accuracy | 'Net_Profit': 182 value(s) outside [-451.4, 721.4] by modified_z_score (skew=1.673) | 182 | `flag_outliers` | flag | low | `proposed` |

## Notes (no action proposed)

- **Timeliness** — as_of not declared; dates compared with today (2026-12-09)
- **Completeness** — 'Review_Rating': optional column, 637 empty (expected)
- **Completeness** — 'Review_Text': optional column, 541 empty (expected)

## Why each action is proposed

### `VAL-001` — 77 values in 'Customer_ID' have leading/trailing whitespace

- **Operation:** `strip_whitespace` with params `{"column": "Customer_ID"}`
- **Kind:** fix · **Risk:** low · **Reversible:** yes
- **Rationale:** Khoảng trắng đầu/cuối không nhìn thấy nhưng tách một giá trị thành hai. Phải chạy trước khử trùng.

### `VAL-002` — 165 values in 'Region' have leading/trailing whitespace

- **Operation:** `strip_whitespace` with params `{"column": "Region"}`
- **Kind:** fix · **Risk:** low · **Reversible:** yes
- **Rationale:** Khoảng trắng đầu/cuối không nhìn thấy nhưng tách một giá trị thành hai. Phải chạy trước khử trùng.

### `CNS-001` — 'Region': 218 value(s) in 4 spelling(s) map to the declared spelling

- **Operation:** `map_values` with params `{"column": "Region", "mapping": {"east": "East", "west": "West", "south": "South", "north": "North"}, "source": "declared"}`
- **Kind:** fix · **Risk:** low · **Reversible:** no
- **Rationale:** Chính tả đích lấy từ `allowed_values`/`value_map` đã khai, không đoán theo số đông. Chạy trước khử trùng: hai dòng chỉ khác `HCM`/`TP.HCM` là trùng sau khi gộp.
- **Examples:** `east → East (57)`, `west → West (55)`, `south → South (53)`, `north → North (53)`

### `CNS-002` — 'Traffic_Source': 54 value(s) in 2 spelling(s) map to the declared spelling

- **Operation:** `map_values` with params `{"column": "Traffic_Source", "mapping": {"facebook ads": "Facebook Ads", "google ads": "Google Ads"}, "source": "declared"}`
- **Kind:** fix · **Risk:** low · **Reversible:** no
- **Rationale:** Chính tả đích lấy từ `allowed_values`/`value_map` đã khai, không đoán theo số đông. Chạy trước khử trùng: hai dòng chỉ khác `HCM`/`TP.HCM` là trùng sau khi gộp.
- **Examples:** `facebook ads → Facebook Ads (32)`, `google ads → Google Ads (22)`

### `CNS-003` — 'Order_Status': 154 value(s) in 1 spelling(s) map to the declared spelling

- **Operation:** `map_values` with params `{"column": "Order_Status", "mapping": {"completed": "Completed"}, "source": "declared"}`
- **Kind:** fix · **Risk:** low · **Reversible:** no
- **Rationale:** Chính tả đích lấy từ `allowed_values`/`value_map` đã khai, không đoán theo số đông. Chạy trước khử trùng: hai dòng chỉ khác `HCM`/`TP.HCM` là trùng sau khi gộp.
- **Examples:** `completed → Completed (154)`

### `UNQ-001` — 84 duplicate rows

- **Operation:** `quarantine_exact_duplicates` with params `{"keep": "first", "compare": "normalized"}`
- **Kind:** fix · **Risk:** medium · **Reversible:** yes
- **Rationale:** Dòng giống hệt nhau thường là xuất file hai lần. Bỏ chúng làm đổi mọi số đếm và tỷ lệ, nên dòng thừa được cách ly chứ không xoá.
- **Examples:** `374`, `851`, `875`

### `VAL-003` — 'Quantity' repeats the value -1 2 times -- possible sentinel for 'unknown'

- **Operation:** `nullify_value` with params `{"column": "Quantity", "value": -1, "declared": false}`
- **Kind:** ask · **Risk:** high · **Reversible:** no
- **Rationale:** Số tròn lặp lại nhiều lần thường là mã 'không rõ', nhưng -1 cũng có thể là số đo thật. Xác nhận trước khi làm trống; nếu đúng là mã, khai vào `sentinels` trong MEMORY.md.

### `VAL-004` — 'Net_Profit' repeats the value 0 61 times -- possible sentinel for 'unknown'

- **Operation:** `nullify_value` with params `{"column": "Net_Profit", "value": 0, "declared": false}`
- **Kind:** ask · **Risk:** high · **Reversible:** no
- **Rationale:** Số tròn lặp lại nhiều lần thường là mã 'không rõ', nhưng 0 cũng có thể là số đo thật. Xác nhận trước khi làm trống; nếu đúng là mã, khai vào `sentinels` trong MEMORY.md.

### `VAL-005` — 2 values in 'Quantity' are outside the declared range [1, inf]

- **Operation:** `flag_rows` with params `{"predicate": "out_of_range", "column": "Quantity", "min": 1, "max": null, "exclude_values": []}`
- **Kind:** flag · **Risk:** low · **Reversible:** yes
- **Rationale:** Ngoài khoảng đã khai là vi phạm luật (Validity), không phải ngoại lai thống kê. Chỉ gắn cờ `OUT_OF_RANGE:Quantity` — luật do người khai và người khai cũng có thể sai.
- **Examples:** `-1`, `-1`

### `CNS-004` — Date column 'Order_Date' mixes 4476 ISO and 894 DD/MM/YYYY values

- **Operation:** `standardize_dates` with params `{"column": "Order_Date", "order": "dayfirst"}`
- **Kind:** fix · **Risk:** medium · **Reversible:** no
- **Rationale:** Đưa về YYYY-MM-DD để bước sau đọc không nhầm. Thứ tự ngày/tháng lấy từ MEMORY.md (dayfirst), không đoán. Giá trị không đọc được giữ nguyên chuỗi gốc.
- **Examples:** `2022-09-17`, `2022-03-18`, `2023-06-29`, `2023-11-30`, `2024-05-25`

### `CNS-005` — Row rule 'unit_price_within_line' violated by 137 rows (Unit_Price <= Sales); 256 row(s) skipped as unevaluable

- **Operation:** `flag_rows` with params `{"predicate": "rule_violation", "rule": "unit_price_within_line", "condition": "Unit_Price <= Sales", "date_orders": {}}`
- **Kind:** flag · **Risk:** low · **Reversible:** yes
- **Rationale:** Mâu thuẫn giữa các cột nghĩa là một trong hai giá trị sai, nhưng dữ liệu không nói được cái nào. Chỉ gắn cờ `RULE:unit_price_within_line`.
- **Examples:** `10`, `27`, `56`, `113`, `124`

### `ACC-001` — 'Net_Profit': 182 value(s) outside [-451.4, 721.4] by modified_z_score (skew=1.673)

- **Operation:** `flag_outliers` with params `{"column": "Net_Profit", "method": "modified_z_score (skew=1.673)", "lower": -451.360266864344, "upper": 721.360266864344, "exclude_tags": {}, "date_orders": {"Order_Date": "dayfirst"}}`
- **Kind:** flag · **Risk:** low · **Reversible:** yes
- **Rationale:** Ngoại lai chỉ được gắn cờ `OUTLIER:Net_Profit`, không sửa, không bỏ. Giá trị cực đoan thường là bản ghi quan trọng nhất, không phải lỗi.
- **Examples:** `748.0`, `-2273.0`, `-2017.0`, `2500.0`, `-540.0`

---

## How to approve

Nothing runs until you edit `log/plan.json`. For each action set `"status"` to
`"approved"` or `"rejected"`; anything left `"proposed"` is skipped. Edit
`status` (and `params` if needed) — never `operation` or `evidence`.

```bash
python scripts/dq.py clean --input "projects/techworld/data/raw/techworld_ecommerce_dirty.csv"
```
