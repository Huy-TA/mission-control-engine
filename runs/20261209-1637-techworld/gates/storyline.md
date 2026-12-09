Tự áp theo bản chuẩn 20261207-1543-techworld

## So khung deck

| Phần | Bản chuẩn | Lần này | So sánh |
|---|---|---|---|
| Loại slide | appendix, cover, diagnosis, exec_summary, framework, insight, matrix, recs | giống | khớp |
| Lát cắt | Category, Region, Supplier, Traffic_Source | giống | khớp |
| Nguồn phân tích | descriptive, diagnostic | giống | khớp |

## Storyline

Storyline · 18 slide · trạng thái: draft

| # | Kicker | Tiêu đề | Hình |
|---|---|---|---|
| 01 | Cover | Phân tích doanh thu Q3/2024 tăng 1,89% | chữ |
| 02 | Executive summary · Answer first | Giá mỗi đơn bù số đơn giảm, doanh thu thuần tăng 5.700 (+1,89%) | chữ |
| 03 | Approach · Analysis framework | Phương pháp | chữ |
| 04 | Context · What's happening | Doanh thu thuần Q3/2024 tăng 1,89% theo ngày, quay lại mức dương sau 2 quý giảm | line · xu hướng ← `descriptive.trend.quarterly_yoy.net_revenue` |
| 05 | Finding 01 · Segment bridge | Supplier_X và Supplier_D tăng 43.870, ba nhà cung cấp còn lại giảm 38.170 | bridge · tách theo nhánh ← `descriptive.segments.Supplier.net_revenue` |
| 06 | Finding 02 · Driver bridge | Giá mỗi đơn tăng 4,27% bù hơn mức giảm số đơn, doanh thu mỗi ngày +61,96 | bridge · tách theo nhánh ← `diagnostic.isolate.trees.0` |
| 07 | Finding 03 · Range check | Biên lợi nhuận giảm 1,21 pp nằm trong dải dao động thông thường | cột · theo nhóm ← `descriptive.trend.same_period_history.margin` |
| 08 | Finding 04 · Segment bridge | Direct và Organic tăng 29.990, Google Ads giảm 20.930 (−33,21%) | bridge · tách theo nhánh ← `descriptive.segments.Traffic_Source.net_revenue` |
| 09 | Finding 05 · Concentration | West và North tăng 12.930 và 10.310, East và South giảm | gun · bằng chứng ← `descriptive.segments.Region.net_revenue` |
| 10 | Finding 06 · Segment bridge | Electronics tăng 10.700, Audio giảm 5.360 (ngành hàng không lệch bất thường) | bridge · tách theo nhánh ← `descriptive.segments.Category.net_revenue` |
| 11 | Finding 07 · Driver bridge | Giá mỗi đơn vị bán tăng 14,27% trong khi số lượng giảm 10,84% | bridge · tách theo nhánh ← `diagnostic.isolate.trees.1` |
| 12 | Finding 08 · Range check | Thời gian giao không đi cùng hoàn đơn (r=−0,013), giả thuyết bị loại | cột · theo nhóm ← `diagnostic.explain.row_pairs.0` |
| 13 | Finding 09 · Range check | Giao 7–14 ngày điểm đánh giá 1,77, so với 4,48 ở nhóm dưới 3 ngày | cột · theo nhóm ← `diagnostic.explain.row_pairs.1` |
| 14 | Finding 10 · Before vs after | Google Ads cắt chi phí 26,67% cùng lúc doanh thu giảm 33,21% | dumbbell · hai kỳ ← `diagnostic.explain.segment_pairs.0` |
| 15 | Diagnosis · Root cause | Giá mỗi đơn bù số đơn giảm, doanh thu tăng 5.700, tháng 7 cần xác nhận | chữ |
| 16 | Action · Prioritization | Ưu tiên hành động | ma trận tác động × độ dễ ← `đánh giá định tính` |
| 17 | Action · Recommendations | Khuyến nghị | chữ |
| 18 | Appendix · Data notes | Lưu ý dữ liệu và cách tính | chữ |

Khuyến nghị (bộ phận · hạn):
  R1 P1 · Xem lại ngân sách Google Ads trước khi cắt tiếp. · Marketing · 30 ngày
  R2 P2 · Tìm nguyên nhân tháng 7 giảm 31,09% so với cùng kỳ. · Sales · 30 ngày
  R3 P3 · Giảm tỷ lệ đơn giao trên 7 ngày để cải thiện điểm đánh giá. · Operations · Q2/2025

Cover: Presented to: Ban điều hành TechWorld · Reporting period: 01/07–30/09/2024 · Compared with: 01/07–30/09/2023

Chế độ có ảnh: bộ ảnh case TechWorld (bìa, thông điệp chính, phương pháp, bottom line, ảnh chìm mọi slide). Bỏ ảnh: deck.py photos --off

! slide 06: cùng loại chart 'bridge' với slide liền trước. Đổi loại nếu có lựa chọn khác
! slide 11: cùng loại chart 'bridge' với slide liền trước. Đổi loại nếu có lựa chọn khác
! slide 13: cùng loại chart 'bars' với slide liền trước. Đổi loại nếu có lựa chọn khác
story_arc.json: 0 lỗi · 3 cảnh báo  →  PASS

Duyệt: --approve · Sửa: --revise "<yêu cầu>" (đã tự áp).
