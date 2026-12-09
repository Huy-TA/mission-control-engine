# Cổng: Storyline Deck · run 20261207-1543-techworld

## Storyline (output từ deck.py outline)

| # | Kicker | Tiêu đề | Hình |
|---|---|---|---|
| 01 | Cover | Phân tích doanh thu Q1/2024 giảm 5,86% | chữ |
| 02 | Executive summary · Answer first | Ba kênh cắt marketing kéo doanh thu thuần giảm 16.050 (−5,86%) | chữ |
| 03 | Approach · Analysis framework | Phương pháp | chữ |
| 04 | Context · What's happening | Doanh thu thuần Q1/2024 giảm 6,90% theo ngày, lần đầu âm sau 8 quý tăng | line ← quarterly_yoy |
| 05 | Finding 01 · Segment bridge | Ba kênh cắt marketing giảm 53.720, bù vào doanh thu còn giảm 16.050 | gun ← Traffic_Source |
| 06 | Finding 02 · Driver bridge | Số đơn giảm 13,46% là nhánh chính, AOV tăng 7,58% bù một phần | bridge ← trees.0 |
| 07 | Finding 03 · Range check | Biên lợi nhuận Q1/2024 30,98%, giảm 1,14 pp nhưng trong dải dao động | bars ← same_period_history |
| 08 | Finding 04 · Segment bridge | Vùng North giảm 25.050 (−28,63%), chiếm 156% mức giảm doanh thu | bridge ← Region |
| 09 | Finding 05 · Concentration | Mức giảm không tập trung theo ngành hàng, Electronics −6,59% cùng mức chung | gun ← Category |
| 10 | Finding 06 · Segment bridge | Supplier_B và C giảm 23.510, chiếm 146% mức giảm doanh thu thuần | dumbbell ← Supplier |
| 11 | Finding 07 · Driver bridge | Số lượng bán giảm 11,29% theo ngày, cùng chiều với giảm đơn | bridge ← trees.1 |
| 12 | Finding 08 · Range check | Thời gian giao không liên quan hoàn đơn (r=−0,028), H5a bị loại | bars ← row_pairs.0 |
| 13 | Finding 09 · Range check | Nhóm giao 7–14 ngày có điểm đánh giá 1,77, thấp hơn 2,64 điểm so với ≤3 ngày | bars ← row_pairs.1 |
| 14 | Finding 10 · Before vs after | r=0,91 giữa cắt chi phí marketing và giảm doanh thu theo kênh | dumbbell ← segment_pairs.0 |
| 15 | Diagnosis · Root cause | Ba kênh cắt marketing kéo doanh thu giảm 16.050, North −28,63% cần xác nhận | chữ |
| 16 | Action · Prioritization | Ưu tiên hành động | ma trận tác động × độ dễ |
| 17 | Action · Recommendations | Khuyến nghị | chữ |
| 18 | Appendix · Data notes | Lưu ý dữ liệu và cách tính | chữ |

**Khuyến nghị:**
- R1 P1 · Tăng ngân sách marketing cho kênh Referral và Google Ads · Marketing · Q1/2025
- R2 P2 · Điều tra nguyên nhân giảm đơn tại vùng North · Sales · 30 ngày
- R3 P3 · Giảm tỷ lệ đơn giao trên 7 ngày để cải thiện điểm đánh giá · Operations · Q2/2025

**Cover:** Presented to: Ban điều hành TechWorld · 01/01–31/03/2024 so với 01/01–31/03/2023

## Cảnh báo còn lại (story_arc.json: 0 lỗi · 6 cảnh báo · PASS)

Mọi lỗi đã sửa. Các cảnh báo còn lại đều có lý do giữ:
- Slide 12-13 cùng loại bars: row_pairs chỉ hỗ trợ duy nhất bars, không có loại khác.
- Causal language "dẫn đến", "là nguyên nhân" ở slide 15 và 17: H4 supported, certainty rat_co_kha_nang, đủ điều kiện theo deck_voice.md.
- Số 3,35 (slide 05) và 37.670 (slide 05): đã kiểm bằng tay (3,35 = concentration_pct/100; 37.670 = 9.420+10.790+16.910+550).

## Bài học từ MEMORY.md

Không có bài học deck trước trong MEMORY.md.

## Hướng dẫn

- Duyệt: `/run techworld --run-id 20261207-1543-techworld --approve`
- Sửa: `/run techworld --run-id 20261207-1543-techworld --revise "<yêu cầu>"`
