Tự áp theo bản chuẩn 20261207-1543-techworld

Kỳ mới: Q3-2024 so với Q3-2023 (yoy), do rb.py frame chọn (quý đủ ngày gần nhất; Q4-2024 mới 13/92 ngày).

| Mục | Nội dung |
|---|---|
| Câu hỏi | Doanh thu thuần Q3-2024 so với Q3-2023: đổi bao nhiêu, ở đâu, vì sao? |
| Quyết định chờ kết quả | Phân bổ lại ngân sách marketing và siết SLA giao vận cho năm tới |
| KPI | Doanh thu thuần, Biên lợi nhuận |
| Kỳ so sánh | Q3-2024 (2024-07-01 → 2024-09-30) so với Q3-2023 · yoy |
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

Duyệt: --approve · Sửa: --revise "<yêu cầu>" (đã tự áp, không cần).
