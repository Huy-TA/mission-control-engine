# Framing · B và A của B.A.D

Framing là phần làm **trước** khi chạy số: đang trả lời câu hỏi nào, cho quyết định nào, chia vấn đề ra
sao, kiểm nhánh nào trước. Kết quả là `analysis/framing.json`, được người duyệt.

## B · Business Context: bốn câu phải có câu trả lời

| # | Câu hỏi | Lấy ở đâu | Ghi vào |
|---|---|---|---|
| 1 | Chỉ số nào đổi? Bao nhiêu? So với mốc nào? | CLAUDE.md › Objective | `question`, `kpis`, `periods` |
| 2 | Quyết định nào đang chờ kết quả này? | CLAUDE.md › Business context | `decision` |
| 3 | Ai đọc, cần chi tiết tới đâu? | CLAUDE.md › Business context | giọng văn của `findings.json` |
| 4 | Thiếu dữ liệu gì? Phạm vi nào? Điều gì nằm ngoài? | CLAUDE.md › Data sources, Open questions · `context.json` | `flag_policy`, `data_notes` |

Thiếu câu trả lời cho câu 1 hoặc 2 thì hỏi user, không tự đặt. Câu hỏi đặt sai thì phân tích đúng kỹ
thuật vẫn vô ích.

## A · Analytical Strategy

### 1. Định nghĩa chỉ số trước khi tính

Chép công thức từ CLAUDE.md › Metric definitions vào `metrics`. Ba bẫy hay gặp:

| Bẫy | Hậu quả | Cách khai |
|---|---|---|
| Đếm đơn theo dòng thay vì theo mã đơn | Đơn nhiều dòng bị đếm nhiều lần | `{"agg": "nunique", "column": "<mã đơn>"}` |
| Doanh thu gồm cả hàng bị trả lại | Doanh thu ước tính cao | `where` loại đơn hoàn, đặt tên **doanh thu thuần** |
| Mẫu số của tỷ lệ không nói rõ | Hai người tính ra hai con số | `ratio: [tử, mẫu]`, ghi mẫu số trong `label` khi cần |

Tên chỉ số (`label`) theo thuật ngữ chuẩn và giữ nguyên suốt báo cáo: doanh thu thuần (doanh thu trừ các
khoản giảm trừ), lợi nhuận gộp (doanh thu thuần trừ giá vốn), biên lợi nhuận, GMV (gọi là GMV, không gọi
là doanh thu).

### 2. Chọn kỳ so sánh

| Tình huống | `comparison` | Lý do |
|---|---|---|
| Có mùa vụ, dữ liệu trên một năm | `yoy` | Tết, mùa sale, mùa tuyển dụng làm méo so sánh với kỳ liền trước |
| Dữ liệu dưới một năm | `pop` | Không có cùng kỳ. Ghi rõ giới hạn mùa vụ trong `data_notes` |
| Kỳ dài ngắn khác nhau | (tự động) | Engine tính thêm thay đổi theo ngày |
| Kỳ hiện tại chưa hết | — | Chọn kỳ đã đủ ngày, hoặc so cùng số ngày ở kỳ trước |

Kỳ có dữ liệu thiếu (xem `context.json` › `date_columns.distinct_days`, `trend.monthly.days_with_data`)
thì không chọn làm kỳ hiện tại. Engine sẽ trả `data_issue`.

### 3. Dựng cây MECE

**MECE:** không trùng lặp (mỗi điểm dữ liệu thuộc đúng một nhánh), không bỏ sót (các nhánh phủ hết vấn
đề). Ba cách chia, thường dùng nối tiếp trong một cây:

| Cách | Chia theo | Ví dụ trung tính | Lưu ý |
|---|---|---|---|
| Cây chỉ số | công thức | Khoản vay giải ngân = Hồ sơ nộp × Tỷ lệ duyệt × Tỷ lệ giải ngân sau duyệt | Phép nhân: % không cộng thẳng |
| Phễu | các bước nối tiếp | Nộp CV → Phỏng vấn → Offer → Nhận việc | Chốt định nghĩa phễu và cửa sổ thời gian |
| Phân khúc | một chiều dữ liệu | theo sản phẩm, nhóm khách, khu vực | Các nhóm cùng một cấp |

Khai cây công thức ở `trees` (`op: product` hoặc `sum`), phễu ở `funnel`, phân khúc ở `dimensions`.
Engine kiểm cây có khớp công thức không (`identity_ok`). Không khớp là cây thiếu nhánh hoặc định nghĩa
nhánh lệch gốc: sửa trước khi trình.

Với KPI cộng được, dùng **bản theo ngày** làm gốc của cây công thức để kỳ dài ngắn khác nhau vẫn so được:

```json
{"metric": "disbursed_per_day", "op": "product",
 "children": [{"metric": "applications_per_day"}, {"metric": "approval_rate_ratio"}, {"metric": "payout_rate_ratio"}]}
```

Tỷ lệ trong cây nhân phải ở dạng tỷ số (`unit: ratio`, không nhân 100), nếu không tích sẽ lệch 100 lần.

Chỉ số tỷ lệ tách được thành tổng (`op: sum`) của các phần cùng mẫu số, ví dụ biên lợi nhuận = biên gộp
trừ tỷ lệ chi phí bán hàng trừ tỷ lệ chi phí quản lý, cả ba chia cho doanh thu thuần (khai chi phí bằng số
âm để phép cộng đúng).

### 4. Cách xử lý từng mã `Data_Flag`

Mỗi họ mã trong `context.json` › `flags.codes` một dòng trong `flag_policy`, có `reason`:

| Họ mã | Mặc định gợi ý | Đổi khi |
|---|---|---|
| `DUP_KEY` | `exclude` | Khóa lặp là hợp lệ (nhiều dòng một đơn) → `include` và đếm bằng `nunique` |
| `FUTURE`, `INVALID_DATE` | `exclude` | |
| `IMPUTED` | `separate` | Cột điền ít và không dùng cho tương quan → `include` |
| `NEGATIVE` | `separate` | Luật đã khai số âm là hàng trả lại → `include` hoặc tách chỉ số riêng |
| `OUTLIER` | `include` | Đã xác minh là lỗi nhập → `exclude` |
| `MISSING`, `SENTINEL` | `include` | Ô thiếu tự rơi khỏi phép tính trung bình của cột đó |
| tag nghiệp vụ (`RETURN`, `PROMO`...) | `include` hoặc `separate` | Theo luật trong MEMORY.md |

`separate` cho câu trả lời "bỏ nhóm này ra thì kết luận có đổi không" ở `descriptive.sensitivity`.

### 5. Chọn nhánh để kiểm

- `dimensions`: các chiều trong Analytical questions, mỗi chiều 2–12 nhóm. Chiều nhiều giá trị hơn (sản
  phẩm, khách hàng, nhà cung cấp) đưa vào `pareto_columns`.
- `hypotheses`: mỗi giả thuyết một dòng, kèm chỗ engine sẽ cho số để chấm (`test`). Viết giả thuyết trước
  khi chạy số để không chọn giả thuyết theo kết quả.
- `explain.segment_pairs`: khi giả thuyết là "nhóm nào bị cắt nguồn lực thì giảm kết quả" (x = nguồn lực,
  y = kết quả). Engine cho thêm x trên mỗi đơn vị y: con số này không đổi nghĩa là hiệu quả không đổi.
- `explain.row_pairs`: khi giả thuyết là quan hệ giữa hai cột số trên từng dòng. Khai `bins` theo ngưỡng
  nghiệp vụ (ví dụ cam kết thời gian xử lý), không để engine chia đều.

### 6. Chọn loại phân tích

Câu hỏi về quá khứ cần cả Mô tả lẫn Chẩn đoán. Skill này không dự báo và không đề xuất tối ưu: câu hỏi
"tháng sau sẽ ra sao" hay "nên phân bổ bao nhiêu" nằm ngoài phạm vi, ghi vào `open_questions`.

## Bảng framing để trình duyệt

`kda.py frame` in bảng khi framing hợp lệ. Trước khi trình, tự kiểm:

- [ ] Câu hỏi và quyết định khớp CLAUDE.md
- [ ] Mỗi chỉ số đúng công thức trong Metric definitions, đúng thuật ngữ
- [ ] Kỳ so sánh tránh được mùa vụ, kỳ hiện tại đủ ngày
- [ ] Cây `identity_ok` (chạy được sau khi duyệt) hoặc đã tự kiểm phép nhân bằng tay
- [ ] Mọi họ mã `Data_Flag` có cách xử lý và lý do
- [ ] Giả thuyết viết trước khi xem số
