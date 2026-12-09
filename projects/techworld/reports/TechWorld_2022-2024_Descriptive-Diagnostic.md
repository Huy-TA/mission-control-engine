# TechWorld Q1-2024

*Kết quả kinh doanh · Mô tả và Chẩn đoán*

**Kỳ:** Q1-2024 so với Q1-2023 · **Nguồn:** `data/cleaned/cleaned_techworld_ecommerce_dirty.csv`

## Trả lời

Doanh thu thuần Q1-2024 đạt 257.670, giảm 16.050 (-5,9%) so với Q1-2023, cùng lúc với việc giảm chi phí marketing tại ba kênh Referral, Google Ads và Email vốn chiếm 52,8% doanh thu kỳ gốc.

Doanh thu thuần: thay đổi thực sự, số đơn giảm 13,5% là nhánh chính trong cây driver, tập trung ở ba kênh bị cắt chi phí marketing (r=0,91). Biên lợi nhuận: giảm 1,14 điểm nằm trong dải dao động thông thường, chưa xác nhận thay đổi thực sự.

## Kết quả

| Chỉ số | Q1-2023 | Q1-2024 | Thay đổi |
|---|--:|--:|--:|
| GMV | 273.720 | 257.670 | −5,9% |
| Doanh thu thuần | 273.720 | 257.670 | −5,9% |
| Lợi nhuận ròng | 87.922 | 79.826 | −9,2% |
| Biên lợi nhuận | 32,1% | 31,0% | −1,1 điểm |
| Số đơn | 424 | 371 | −12,5% |
| Số đơn hoàn | 12 | 13 | +8,3% |
| Tỷ lệ hoàn đơn | 2,8% | 3,5% | +0,7 điểm |
| Giá trị đơn bình quân (AOV) | 646 | 695 | +7,6% |
| Số lượng bán | 553 | 496 | −10,3% |
| Chi phí marketing | 3.617 | 3.067 | −15,2% |
| Chi phí vận chuyển | 3.415 | 3.062 | −10,3% |
| Chi phí marketing trên doanh thu thuần | 1,3% | 1,2% | −0,1 điểm |
| Chi phí vận chuyển trên doanh thu thuần | 1,2% | 1,2% | −0,1 điểm |
| Số ngày giao bình quân | 3,90 | 3,86 | −1,2% |
| Điểm đánh giá bình quân | 4,24 | 4,31 | +1,5% |
| Doanh thu thuần mỗi ngày | 3.041 | 2.832 | −6,9% |
| GMV mỗi ngày | 3.041 | 2.832 | −6,9% |
| Số đơn mỗi ngày | 4,7 | 4,1 | −13,5% |
| Số lượng bán mỗi ngày | 6,1 | 5,5 | −11,3% |
| GMV trên mỗi đơn | 646 | 695 | +7,6% |
| Tỷ trọng doanh thu giữ lại sau hoàn (tỷ số) | 1,00 | 1,00 | +0,0% |
| GMV trên mỗi đơn vị bán | 495 | 519 | +5,0% |

## Xác nhận

- **Doanh thu thuần:** Thay đổi thật. Tăng trưởng so với cùng kỳ của 2/3 tháng trong kỳ nằm ngoài dải ±2σ của 12 tháng trước đó (bình quân +28,5%). Theo tuần, mức thay đổi chưa vượt dải dao động vì dữ liệu tuần dao động lớn.
- **Biên lợi nhuận:** Trong dải dao động thông thường. Mọi tuần của kỳ hiện tại nằm trong dải ±2σ và không có chuỗi 8 tuần cùng phía.

## Phát hiện theo chỉ số

### Doanh thu thuần giảm 16.050 (-5,9%), toàn bộ mức giảm đến từ ba kênh bị cắt chi phí marketing

**Phát hiện.** Doanh thu thuần Q1-2024 đạt 257.670, giảm 16.050 (-5,9%) so với 273.720 của Q1-2023, tương đương -6,9% theo ngày. Số đơn giảm từ 424 xuống 371 (-12,5%), số đơn mỗi ngày giảm 13,5%. Mức giảm tập trung ở ba kênh: Referral giảm 23.030 (-52,5%), Google Ads giảm 19.310 (-38,5%), Email giảm 11.380 (-22,5%). Ba kênh này chiếm phần lớn mức giảm vì các kênh còn lại tăng bù vào. Vùng North giảm 25.050 (-28,6%), đóng góp 156% tổng mức giảm. Các kênh Facebook Ads (+9.420), Direct (+10.790) và Organic (+16.910) tăng và bù một phần.

**Giải thích.** Cây driver cho thấy số đơn mỗi ngày đóng góp 202% mức giảm trong khi GMV trên mỗi đơn tăng 7,6% (bù -102%). Thay đổi chi phí marketing theo kênh tương quan chặt với thay đổi doanh thu thuần (r=0,91 trên 5 kênh có chi phí). Referral chi phí -38%, doanh thu -52,5%. Google Ads chi phí -24%, doanh thu -38,5%. Kênh tăng chi phí (Facebook Ads +5,6%) cùng lúc tăng doanh thu +21,5%. *(Rất có khả năng)*

**Hàm ý.** Ba kênh Referral, Google Ads và Email cần được xem xét tăng ngân sách marketing trong kế hoạch năm tới. Vùng North cần điều tra riêng để xác định nguyên nhân giảm đơn ngoài marketing.

| Giả thuyết | Bằng chứng | Kết luận |
|---|---|---|
| Doanh thu thuần giảm vì số đơn giảm (lượng) | Số đơn mỗi ngày giảm 13,5% (từ 4,711 xuống 4,077), đóng góp 202% mức giảm trong cây driver. Nhánh lượng là nguyên nhân chính. | supported |
| Doanh thu thuần giảm vì giá trị mỗi đơn hoặc giá mỗi đơn vị giảm (giá) | GMV trên mỗi đơn tăng từ 646 lên 695 (+7,6%), GMV trên mỗi đơn vị bán tăng từ 495 lên 519 (+5,0%). Yếu tố giá tăng và bù -102% mức giảm trong cây driver. | rejected |
| Doanh thu thuần giảm vì hoàn trả tăng | Tỷ lệ hoàn đơn tăng từ 2,8% lên 3,5% (+0,67 điểm), nhưng kiểm định hai tỷ lệ không có ý nghĩa thống kê (p=0,587, 13 trên 371 đơn so với 12 trên 424 đơn). | rejected |
| Kênh bị cắt chi phí marketing là kênh giảm doanh thu thuần | r=0,91 giữa thay đổi chi phí marketing và thay đổi doanh thu thuần theo kênh (5 kênh có chi phí). Referral và Google Ads là hai kênh bị cắt mạnh nhất và giảm doanh thu nhiều nhất. | supported |
| Giao hàng chậm đi cùng tỷ lệ hoàn cao hơn và điểm đánh giá thấp hơn | Delivery_Days không tương quan với hoàn trả (r=-0,028). Delivery_Days tương quan với điểm đánh giá (r=-0,434): nhóm giao 7-14 ngày (31 đơn) có điểm 1,8 so với 4,4 ở nhóm giao dưới 3 ngày. | partial |
| Mức giảm dồn vào một ngành hàng, vùng hoặc nhà cung cấp | Traffic_Source là chiều dẫn dắt chính. Vùng North chiếm 156% mức giảm (giảm 25.050, -28,6%). Category Electronics chiếm 98% mức giảm nhưng vì đây là 87,6% doanh thu nên không phải điểm bất thường. | supported |

Nguồn số: `diagnostic.isolate.trees.0`, `diagnostic.explain.segment_pairs.0`

### Biên lợi nhuận giảm 1,14 điểm (32,12% xuống 30,98%) nằm trong dải dao động thông thường

**Phát hiện.** Biên lợi nhuận Q1-2024 đạt 30,98%, giảm 1,14 điểm so với 32,12% của Q1-2023. Tất cả 13 tuần trong kỳ hiện tại nằm trong dải cộng trừ 2 lần độ lệch chuẩn, không có chuỗi 8 tuần liên tục cùng phía đường trung bình.

**Giải thích.** Biên lợi nhuận chưa vượt dải dao động thông thường, nên không có cơ sở chẩn đoán nguyên nhân trong kỳ này. Mức giảm nhẹ liên tiếp qua ba năm Q1 cần theo dõi thêm vào Q1-2025. Lưu ý: khi loại 123 dòng RULE (Unit_Price > Sales), biên lợi nhuận Q1-2024 tăng lên 33,1% và mức thay đổi thu hẹp còn -0,16 điểm. *(Nhiều khả năng)*

**Hàm ý.** Biên lợi nhuận chưa cần can thiệp ngay. Nếu xu hướng giảm tiếp tục sang Q1-2025, cần phân tích sâu về cơ cấu chi phí và tác động của 123 dòng Unit_Price bất thường.

| Giả thuyết | Bằng chứng | Kết luận |
|---|---|---|
| Biên lợi nhuận đổi vì chi phí marketing hoặc vận chuyển trên doanh thu thuần đổi (chi phí) | Biên lợi nhuận chưa xác nhận thay đổi thực sự (within_noise). Chi phí marketing / doanh thu giảm 0,13 điểm (1,32% xuống 1,19%), chi phí vận chuyển / doanh thu giảm 0,06 điểm (1,25% xuống 1,19%), cả hai theo hướng thuận lợi. | untested |

Nguồn số: `descriptive.trend.same_period_history.margin`

## Khuyến nghị

| # | Ưu tiên | Khuyến nghị | Bằng chứng | Người phụ trách | Chỉ số theo dõi |
|--:|---|---|---|---|---|
| 1 | P1 | Tăng ngân sách marketing cho kênh Referral và Google Ads trong kế hoạch năm tới | Referral chi phí giảm 38%, doanh thu giảm 52,5%. Google Ads chi phí giảm 24%, doanh thu giảm 38,5%. r=0,91 giữa thay đổi chi phí và thay đổi doanh thu theo kênh | Marketing | Doanh thu thuần theo kênh, chi phí marketing theo kênh |
| 2 | P2 | Điều tra nguyên nhân giảm đơn tại vùng North | North giảm 25.050 (-28,6%), đóng góp 156% tổng mức giảm doanh thu thuần Q1-2024 | Sales | Số đơn theo vùng, tỷ lệ chuyển đổi theo kênh tại North |
| 3 | P3 | Giảm tỷ lệ đơn giao trên 7 ngày để cải thiện điểm đánh giá | Nhóm Delivery_Days 7-14 ngày có điểm đánh giá bình quân 1,8, so với 4,4 ở nhóm giao dưới 3 ngày (r=-0,434 trên 750 đơn có đánh giá) | Operations | Avg Delivery Days, Avg Review Rating |

## Câu hỏi chưa trả lời được

- Vì sao chi phí marketing giảm tại Referral (-38%) và Google Ads (-24%) trong Q1-2024? Quyết định có chủ ý hay là sự cố kỹ thuật?
- Vùng North giảm 25.050 (-28,6%): nguyên nhân nằm ở kênh, danh mục sản phẩm hay đối thủ cạnh tranh?
- 31 đơn giao 7-14 ngày có điểm đánh giá 1,8: nhà cung cấp hoặc tuyến vận chuyển nào chiếm phần lớn nhóm này?

## Ghi chú dữ liệu

- Data_Flag: loại 0 dòng, tính riêng 123 dòng. `OUTLIER` → include (164 dòng) · `RULE` → separate (123 dòng) · `SENTINEL` → include (62 dòng)
- **123 dòng RULE: Unit_Price > Sales.** Dòng này được tính riêng. Bỏ ra: biên lợi nhuận Q1-2024 tăng lên 33,1% và mức thay đổi thu hẹp còn -0,16 điểm. Doanh thu thuần không đổi khi bỏ nhóm này.
- **6 ngày thiếu dữ liệu trong Q1-2024.** Q1-2024 có 85/91 ngày có dữ liệu. Doanh thu thuần theo ngày được tính trên 91 ngày (đã chuẩn hóa theo kỳ).

*Sinh bởi kpi-driver-analysis 1.0.0 từ `analysis/*.json`.*
