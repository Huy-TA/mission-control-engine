# Chẩn đoán · Xác nhận → Cô lập → Giải thích

Ba bước theo thứ tự. Giả thuyết sai thì quay lại cô lập tiếp. Cùng logic với Kepner-Tregoe (LÀ / KHÔNG
LÀ) và DMAIC.

| | 01 Xác nhận | 02 Cô lập | 03 Giải thích |
|---|---|---|---|
| Câu hỏi | Thay đổi này thật hay nhiễu? | Chính xác ở đâu, nhóm nào, từ khi nào? | Nguyên nhân đã kiểm là gì? |
| Đọc ở | `diagnostic.confirm` | `diagnostic.isolate` | `diagnostic.explain` |
| Kết quả | thay đổi thật, đã trừ lịch và lỗi dữ liệu | nhóm bị ảnh hưởng và nhóm không bị | nguyên nhân, bằng chứng, câu chưa trả lời được |

## 01 · Xác nhận

Ba phép kiểm, engine làm cả ba:

1. **Số đo có đúng không** (`data_check`): kỳ có thiếu ngày không, bao nhiêu dòng bị loại hoặc tính riêng.
   Đọc thêm `log/cleaning_log.md`: action bị từ chối nghĩa là lỗi đó vẫn còn trong dữ liệu.
2. **So đúng mốc** (`calendar`): thay đổi thô và theo ngày. Đã so cùng kỳ chưa.
3. **Vượt dải dao động không** (`control`, `yoy_growth`):
   - Theo tuần, dải từ 26 tuần trước kỳ hiện tại. Báo động khi một tuần vượt 3σ, hoặc 2 trong 3 tuần liền
     nhau vượt 2σ cùng phía, hoặc 8 tuần liền nhau cùng phía đường trung bình (mức nền đã dịch chuyển).
   - Theo tháng, tăng trưởng so với cùng kỳ, dải từ 12 tháng trước (khi `comparison: yoy`). Mùa vụ tự triệt
     tiêu vì mỗi tháng so với chính tháng đó năm trước.
   - Một điểm vượt 2σ: cứ khoảng 22 điểm bình thường có 1 báo động giả. Đừng kết luận từ một tuần.

| `verdict` | Làm gì |
|---|---|
| `real` | Sang Cô lập |
| `within_noise` | Mô tả mức thay đổi, nói rõ nằm trong dao động thông thường, không tìm nguyên nhân. `certainty` không cao hơn `nhieu_kha_nang` |
| `data_issue` | Dừng KPI đó. Báo ngày thiếu, đề xuất kỳ khác hoặc hỏi người nắm pipeline |
| `insufficient_history` | Báo thiếu lịch sử. Kết luận chỉ dựa trên so sánh hai kỳ, ghi vào `data_notes` |

Dữ liệu ít (vài đơn mỗi ngày) làm dải theo tuần rất rộng. Khi đó phép kiểm theo tháng có sức nặng hơn,
và engine ghi rõ điều này trong `reasons`.

## 02 · Cô lập

**Tìm nơi thay đổi xảy ra, và cả nơi nó không xảy ra.**

| Nguồn | Đọc |
|---|---|
| `isolate.by_kpi.<kpi>.is_is_not.<chiều>` | LÀ: nhóm mang ≥ 20% mức thay đổi **và** tự đổi ít nhất gấp đôi mức chung (`own_change_ratio` ≥ 2). KHÔNG LÀ: nhóm đổi ngược chiều hoặc chưa tới một nửa mức chung. Thay đổi trải đều thì chiều đó không có nhóm LÀ. `concentration_pct` vượt 100% khi nhóm khác đi ngược chiều |
| `lead_dimension` | chiều có `concentration_ratio` cao nhất: nhóm LÀ mang phần thay đổi lớn nhất so với tỷ trọng của chính chúng |
| `isolate.trees[i]` | nhánh nào của công thức chiếm bao nhiêu % mức thay đổi (`contribution_share`) |
| `isolate.funnel` | bước có tỷ lệ chuyển đổi đổi nhiều nhất so với mốc |
| `first_break_week` | tuần đầu tiên vượt dải |
| `significance` | kiểm định hai tỷ lệ cho KPI % có tử và mẫu là số đếm |

- **Bước đáng nghi là bước đổi nhiều nhất so với mốc, không phải bước rớt nhiều nhất.** Bước luôn rớt 60%
  mà nay vẫn 60% thì không phải nguyên nhân.
- Chuyển đổi 33% nghĩa là rớt 67%. Viết "tỷ lệ chuyển đổi giảm 5,7 điểm", không viết "rớt −33%".
- Viết bảng LÀ / KHÔNG LÀ theo ba hàng: nhóm, bước, thời điểm.

## 03 · Giải thích

### Chấm giả thuyết

Mỗi giả thuyết trong `framing.hypotheses` một dòng trong `findings.sections[].hypotheses`:

| `verdict` | Khi nào |
|---|---|
| `supported` | Số khớp dự đoán của giả thuyết ở cả chỗ LÀ lẫn KHÔNG LÀ |
| `partial` | Giải thích được một phần mức thay đổi (ghi phần trăm) |
| `rejected` | Số trái với dự đoán |
| `untested` | Dữ liệu không có cột để kiểm. Đưa vào `open_questions` |

Một giả thuyết tốt giải thích được **cả** chỗ thay đổi xảy ra **lẫn** chỗ không xảy ra.

### 5 Whys

Đào sâu một nhánh đã cô lập. Mỗi "vì sao" kèm nguồn: số trong `analysis/*.json`, văn bản, hay hỏi người
nắm việc (ghi rõ là ngoài dữ liệu). Dừng khi: có bằng chứng, nằm trong tầm sửa, sửa xong không lặp lại.
Dừng đúng chỗ, không đếm cho đủ năm lần.

### Fishbone

Nhìn rộng mọi nhánh khả dĩ trước khi đào một nhánh: Khách hàng · Quy trình · Chính sách · Hệ thống · Nhân
sự · Bên ngoài. Nhánh tự đặt theo bài toán. Dùng ở bước framing để viết `hypotheses`.

### Tương quan

- `row_pairs[i].pearson` đo quan hệ tuyến tính, từ −1 đến 1. Xem `bins` trước: quan hệ có thể chỉ xuất
  hiện sau một ngưỡng (đi ngang rồi gãy), khi đó r nhỏ vẫn có ý nghĩa nghiệp vụ.
- Quy ước tham khảo |r| ≈ 0,1 nhỏ · 0,3 vừa · 0,5+ lớn (Cohen 1988). Không có chuẩn chung.
- `segment_pairs[i].r_of_changes` tính trên vài nhóm (`n_segments`): báo kèm n, đừng coi là bằng chứng
  thống kê. Bằng chứng mạnh hơn là `x_per_y` không đổi: nguồn lực giảm bao nhiêu, kết quả giảm bấy nhiêu.
- **Tương quan chưa phải nhân quả.** Biến thứ ba có thể đẩy cả hai. Khẳng định nhân quả cần đối chứng: A/B
  test, nhóm giữ lại, so trước–sau có nhóm so sánh. Không có thì viết "cùng lúc với" và dùng
  `certainty` ≤ `rat_co_kha_nang`.
- Cột bị điền nhiều (`context.json` › `imputed_columns`) làm phẳng tương quan: r thật có thể lớn hơn.

### Finding và Insight

| | Finding | Insight | Recommendation |
|---|---|---|---|
| Trả lời | cái gì, ở đâu | vì sao, nghĩa là gì | làm gì |
| Trường | `finding` | `insight`, `implication` | `recommendations` |
| Ví dụ trung tính | Tỷ lệ duyệt khách tự doanh giảm từ 50% xuống 32% từ 01/09, khách hưởng lương đi ngang | Chỉ nhóm tự doanh giảm, đúng ngày quy định sao kê có hiệu lực, lý do từ chối dồn vào thiếu chứng minh thu nhập. Nhu cầu không giảm, khách bị chặn ở giấy tờ | Khối rủi ro xem chứng từ thay thế cho khách tự doanh |

**Kết luận không vượt dữ liệu.** Điều dữ liệu chưa trả lời được thì ghi thành câu hỏi.
