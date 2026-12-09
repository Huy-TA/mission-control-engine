Tự áp theo bản chuẩn 20261207-1543-techworld

## So sánh với bản chuẩn
So với bản chuẩn 20261207-1543-techworld: 12 action khớp, 0 action mới, 0 quyết định cũ không còn dùng

| Action | So với bản chuẩn | Quyết định | Số dòng | Vấn đề |
|---|---|---|---|---|
| VAL-001 | khớp | approved | 77 | 77 values in 'Customer_ID' have leading/trailing whitespace |
| VAL-002 | khớp | approved | 165 | 165 values in 'Region' have leading/trailing whitespace |
| CNS-001 | khớp | approved | 218 | 'Region': 218 value(s) in 4 spelling(s) map to the declared spelling |
| CNS-002 | khớp | approved | 54 | 'Traffic_Source': 54 value(s) in 2 spelling(s) map to the declared spelling |
| CNS-003 | khớp | approved | 154 | 'Order_Status': 154 value(s) in 1 spelling(s) map to the declared spelling |
| UNQ-001 | khớp | approved | 84 | 84 duplicate rows |
| VAL-003 | khớp | approved | 2 | 'Quantity' repeats the value -1 2 times -- possible sentinel for 'unknown' |
| VAL-004 | khớp | approved | 61 | 'Net_Profit' repeats the value 0 61 times -- possible sentinel for 'unknown' |
| VAL-005 | khớp | approved | 2 | 2 values in 'Quantity' are outside the declared range [1, inf] |
| CNS-004 | khớp | approved | 894 | Date column 'Order_Date' mixes 4476 ISO and 894 DD/MM/YYYY values |
| CNS-005 | khớp | approved | 137 | Row rule 'unit_price_within_line' violated by 137 rows (Unit_Price <= Sales); 256 row(s) skipped as unevaluabl |
| ACC-001 | khớp | approved | 182 | 'Net_Profit': 182 value(s) outside [-451.4, 721.4] by modified_z_score (skew=1.673) |

ĐI TIẾP: mọi action đều khớp bản chuẩn; plan.json đã mang quyết định cũ.

## Ghi chú
- Dữ liệu raw đã gồm file nối thêm techworld_2024-07_2024-09-2.csv (inbox).
- Không có action mới; không cần người quyết. Duyệt: --approve · Sửa: --revise "<yêu cầu>" (không áp dụng, đã tự áp).
