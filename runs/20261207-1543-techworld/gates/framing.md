# Cổng `framing` · Framing phân tích

- **Lượt:** `20261207-1543-techworld` · **Project:** `techworld` · **Revision:** 0
- **Đầu vào:** `projects/techworld/data/cleaned/cleaned_techworld_ecommerce_dirty.csv` · 4.920 dòng × 20 cột · 2022-01-01 → 2024-12-06 (913 ngày có dữ liệu)
- **File framing:** `projects/techworld/analysis/framing.json` (status: draft) · output nguyên văn: `runs/20261207-1543-techworld/gates/framing.out.txt`

Chưa có con số nào được tính.

## Kết quả bước làm sạch (cổng trước đã duyệt)

- 12/12 action đã chạy, validation gate PASS. 5.000 dòng → 4.920 dòng sạch + 80 dòng trùng cách ly.
- 297 dòng mang `Data_Flag`: `OUTLIER:Net_Profit` 164 · `RULE:unit_price_within_line` 123 · `SENTINEL:Net_Profit` 60 · `SENTINEL:Quantity` 2.
- `kda.py context` báo hai cột số còn dạng chữ mà bước làm sạch chưa chuẩn hoá: `Unit_Price` đọc lại 196 ô (`$300`, `$900`…), `Sales` đọc lại 34 ô (`1,000`, `1,500`…). Engine phân tích tự đọc lại được hết (0 ô không đọc được); sẽ ghi vào data notes.

## Bảng framing (chép nguyên văn từ `kda.py frame`)

| Mục | Nội dung |
|---|---|
| Câu hỏi | Doanh thu thuần (Net Revenue) quý 1/2024 giảm bao nhiêu so với quý 1/2023, ở nhóm nào (Category, Region, Traffic_Source, Supplier), và vì sao: do lượng, do giá, do chi phí hay do hoàn trả |
| Quyết định chờ kết quả | Phân bổ lại ngân sách marketing và siết SLA giao vận cho năm tới |
| KPI | Doanh thu thuần, Biên lợi nhuận |
| Kỳ so sánh | Q1-2024 (2024-01-01 → 2024-03-31) so với Q1-2023 · yoy |
| Chiều phân khúc | Category, Region, Traffic_Source, Supplier |
| Cây driver | Doanh thu thuần mỗi ngày = Số đơn mỗi ngày × GMV trên mỗi đơn × Tỷ trọng doanh thu giữ lại sau hoàn (tỷ số) |
| Cây driver | GMV mỗi ngày = Số lượng bán mỗi ngày × GMV trên mỗi đơn vị bán |
| Data_Flag | OUTLIER → include, RULE → separate, SENTINEL → include · mặc định include |
| Chỉ số `gmv` | GMV: sum(Sales) |
| Chỉ số `net_revenue` | Doanh thu thuần: sum(Sales) khi Return_Flag == 0 |
| Chỉ số `net_profit` | Lợi nhuận ròng: sum(Net_Profit) |
| Chỉ số `margin` | Biên lợi nhuận: Lợi nhuận ròng / Doanh thu thuần × 100 |
| Chỉ số `orders` | Số đơn: nunique(Order_ID) |
| Chỉ số `returned_orders` | Số đơn hoàn: nunique(Order_ID) khi Return_Flag == 1 |
| Chỉ số `return_rate` | Tỷ lệ hoàn đơn: Số đơn hoàn / Số đơn × 100 |
| Chỉ số `aov` | Giá trị đơn bình quân (AOV): Doanh thu thuần / Số đơn |
| Chỉ số `quantity` | Số lượng bán: sum(Quantity) |
| Chỉ số `marketing_cost` | Chi phí marketing: sum(Marketing_Cost) |
| Chỉ số `shipping_cost` | Chi phí vận chuyển: sum(Shipping_Cost) |
| Chỉ số `marketing_ratio` | Chi phí marketing trên doanh thu thuần: Chi phí marketing / Doanh thu thuần × 100 |
| Chỉ số `shipping_ratio` | Chi phí vận chuyển trên doanh thu thuần: Chi phí vận chuyển / Doanh thu thuần × 100 |
| Chỉ số `avg_delivery_days` | Số ngày giao bình quân: mean(Delivery_Days) |
| Chỉ số `avg_rating` | Điểm đánh giá bình quân: mean(Review_Rating) |
| Chỉ số `net_revenue_per_day` | Doanh thu thuần mỗi ngày: Doanh thu thuần / số ngày của kỳ |
| Chỉ số `gmv_per_day` | GMV mỗi ngày: GMV / số ngày của kỳ |
| Chỉ số `orders_per_day` | Số đơn mỗi ngày: Số đơn / số ngày của kỳ |
| Chỉ số `quantity_per_day` | Số lượng bán mỗi ngày: Số lượng bán / số ngày của kỳ |
| Chỉ số `gross_aov` | GMV trên mỗi đơn: GMV / Số đơn |
| Chỉ số `keep_ratio` | Tỷ trọng doanh thu giữ lại sau hoàn (tỷ số): Doanh thu thuần / GMV |
| Chỉ số `price_per_unit` | GMV trên mỗi đơn vị bán: GMV / Số lượng bán |
| Giả thuyết H1 | Doanh thu thuần giảm vì số đơn giảm (lượng) |
| Giả thuyết H2 | Doanh thu thuần giảm vì giá trị mỗi đơn hoặc giá mỗi đơn vị giảm (giá) |
| Giả thuyết H3 | Doanh thu thuần giảm vì hoàn trả tăng |
| Giả thuyết H4 | Kênh bị cắt chi phí marketing là kênh giảm doanh thu thuần |
| Giả thuyết H5 | Giao hàng chậm đi cùng tỷ lệ hoàn cao hơn và điểm đánh giá thấp hơn |
| Giả thuyết H6 | Mức giảm dồn vào một ngành hàng, vùng hoặc nhà cung cấp |
| Giả thuyết H7 | Biên lợi nhuận đổi vì chi phí marketing hoặc vận chuyển trên doanh thu thuần đổi (chi phí) |

## Những lựa chọn cần người duyệt để ý

- **Định nghĩa:** theo Metric definitions và Decisions log của `CLAUDE.md`: kết luận dùng **Doanh thu thuần** (bỏ đơn `Return_Flag = 1`), biên lợi nhuận chia cho doanh thu thuần, AOV và tỷ lệ hoàn tính theo `Order_ID` phân biệt.
- **Kỳ so sánh:** cùng kỳ năm trước, đúng luật "luôn so YoY" của project. Cả hai quý 1 đều chứa Tết (Tết 2023 rơi vào 22/1, Tết 2024 rơi vào 10/2), nên mùa vụ phần lớn triệt tiêu, nhưng Tết lệch tuần giữa hai năm có thể làm méo so sánh theo tuần.
- **Cờ `RULE` để `separate`:** 123 dòng `Unit_Price > Sales` vẫn được tính, engine tính lại KPI khi bỏ chúng ra để xem kết luận có đổi không.
- **Ngưỡng ngày giao** cho H5 là `[0, 3, 7, 14, 60]`. Project chưa khai SLA giao vận chính thức, nên đây là ngưỡng tạm. Có SLA thật thì nên sửa.
- **Ngoài phạm vi:** skill không dự báo và không đề xuất phân bổ ngân sách cụ thể; câu "nên phân bổ bao nhiêu" sẽ ghi vào `open_questions`.
- **Lựa chọn mặc định do engine tự đặt (không phải cổng):** `Product_Name` và `Customer_ID` dùng cho Pareto, không làm chiều phân khúc vì có nhiều giá trị.

## Bài học từ lượt trước (chỉ nhắc, không tự quyết)

- `Review_Rating`: không impute; thiếu đánh giá là một phân khúc riêng. Chỉ số `avg_rating` chỉ tính trên đơn có đánh giá.
- `Net_Profit` âm hợp lệ: cờ `OUTLIER:Net_Profit` để `include`.

## Câu hỏi cho người duyệt

1. Đồng ý chạy phân tích theo framing này?
2. Muốn sửa định nghĩa chỉ số, kỳ so sánh, cây driver hay cách xử lý cờ nào không?
3. Có nhánh hoặc giả thuyết nào chưa đưa vào (ví dụ thêm chiều `Product_Name`, ngưỡng SLA thật)?

## Cách trả lời

- Duyệt: `/run techworld --run-id 20261207-1543-techworld --approve`
- Sửa: `/run techworld --run-id 20261207-1543-techworld --revise "<yêu cầu>"`
