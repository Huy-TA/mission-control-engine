# CLAUDE.md · TechWorld

> Context riêng của project này. Luật chung của engine ở `CLAUDE.md` gốc.

## Objective

Đánh giá hiệu quả kinh doanh e-commerce của TechWorld giai đoạn 2022–2024 và truy nguyên nhân
những kỳ sụt giảm, để trả lời được: nên can thiệp vào đâu trước.

## Business context

TechWorld bán hàng điện tử online qua nhiều kênh (`Traffic_Source`) tại nhiều vùng (`Region`), lấy
hàng từ nhiều nhà cung cấp (`Supplier`). Đơn có thể bị hoàn (`Return_Flag`) và khách để lại đánh giá
(`Review_Rating`, `Review_Text`).

Quyết định đang chờ phân tích này: **phân bổ lại ngân sách marketing và siết SLA giao vận cho năm
tới**. Mọi phát hiện cần chỉ được vào một trong hai đòn đó, hoặc nói rõ là không.

Stakeholder: ban điều hành — cần kết luận trước, chi tiết sau.

## Analytical questions

1. Kết quả kinh doanh 2022–2024 ra sao? Xu hướng doanh thu và **biên lợi nhuận** đi về đâu?
2. Nhóm nào đang dẫn dắt kết quả — Category, Region, Traffic_Source hay Supplier? Có rủi ro tập
   trung không (20% nào tạo 80%)?
3. Ở những kỳ sụt giảm: **tại sao**? Do lượng (`Quantity`), do giá (`Unit_Price`), do chi phí, hay
   do hoàn trả?
4. Giao hàng chậm (`Delivery_Days`) có kéo theo hoàn trả và điểm đánh giá thấp không? Mức độ nào?

## Data sources

`data/raw/techworld_ecommerce_dirty.csv` — 5.454 dòng × 19 cột, đơn hàng (đã nối thêm file inbox 2024-07→09), **2022-01-01 → 2024-12-06**.
Bản sạch: `data/cleaned/cleaned_techworld_ecommerce_dirty.csv` — 5.370 dòng × 20 cột (thêm `Data_Flag`); 84 dòng trùng ở `data/quarantine/`.

| Cột | Vai trò | Ghi chú |
| --- | --- | --- |
| `Order_ID` | identifier | **không impute, không tính outlier**; một đơn có thể nhiều dòng |
| `Order_Date` | timestamp | đã chuẩn hóa về `YYYY-MM-DD` (824 giá trị dd/mm) |
| `Customer_ID` | identifier | đã cắt khoảng trắng |
| `Region` | dimension | đã cắt khoảng trắng, gộp về North/South/East/West |
| `Category` | dimension | |
| `Product_Name` | dimension | |
| `Quantity` | measure | 2 giá trị -1 đã làm trống, cờ `SENTINEL:Quantity` |
| `Unit_Price` | measure | 123 dòng `Unit_Price > Sales`, cờ `RULE:unit_price_within_line` |
| `Sales` | measure | doanh thu dòng |
| `Net_Profit` | measure | 60 giá trị 0 đã làm trống (`SENTINEL:Net_Profit`); 164 ngoại lai cờ `OUTLIER:Net_Profit` |
| `Marketing_Cost` | measure | chi phí |
| `Shipping_Cost` | measure | chi phí |
| `Delivery_Days` | measure | số ngày giao — nghi là driver chính |
| `Traffic_Source` | dimension | đã gộp chính tả về giá trị khai |
| `Supplier` | dimension | |
| `Order_Status` | dimension | đã gộp `completed` → `Completed` |
| `Return_Flag` | measure | đơn bị hoàn |
| `Review_Rating` | measure | 1–5, optional, thiếu 590 dòng sau làm sạch — không impute |
| `Review_Text` | dimension | optional, thiếu 492 dòng |

## Metric definitions

Chốt trước khi phân tích — hai định nghĩa khác nhau cho ra hai kết luận trái nhau:

| Metric | Công thức | Ghi chú |
| --- | --- | --- |
| **GMV** | `sum(Sales)` | gồm cả đơn bị hoàn |
| **Net Revenue** | `sum(Sales where Return_Flag = 0)` | đã trừ hoàn trả — **số dùng để kết luận** |
| **Net Profit** | `sum(Net_Profit)` | như trong dữ liệu |
| **Margin %** | `Net_Profit / Net Revenue × 100` | mẫu là Net Revenue, không phải GMV |
| **AOV** | `Net Revenue / số Order_ID phân biệt` | không chia theo số dòng |
| **Return rate %** | `số đơn Return_Flag=1 / tổng số đơn × 100` | tính theo đơn, không theo dòng |
| **Avg Delivery Days** | `mean(Delivery_Days)` trên đơn đã giao | loại đơn chưa giao |

Báo cáo doanh thu mà không nói rõ → mặc định là **Net Revenue**.

## Assumptions

- `Return_Flag = 1` là đơn đã hoàn thật, không phải đơn đang tranh chấp.
- `Review_Rating` thiếu ở 12% dòng là **khách không đánh giá**, không phải lỗi thu thập → **không
  impute**. Việc thiếu tự nó là một phát hiện (ai không đánh giá?).
- Một `Order_ID` có thể có nhiều dòng (nhiều sản phẩm) → luôn dedupe theo `Order_ID` khi đếm đơn.

## Project-specific rules

- **Không impute `Review_Rating`.** Điền median vào 12% dòng sẽ xoá mất chính phát hiện cần tìm.
- `Order_ID` và `Customer_ID` là identifier — loại khỏi mọi phép phát hiện outlier.
- Dữ liệu trải 3 năm → **luôn so cùng kỳ (YoY)** trước khi kết luận một tháng là bất thường. So
  tháng liền trước (MoM) một mình không đủ vì có mùa vụ.
- Cẩn thận với Tết ở tháng 1–2.

## Expected deliverables

1. `data/cleaned/cleaned_techworld_ecommerce_dirty.csv` + `log/cleaning_log.md`
2. `analysis/descriptive.json` + `analysis/diagnostic.json`
3. `reports/TechWorld_2022-2024_Descriptive-Diagnostic.md`
4. `reports/TechWorld_2022-2024_Report.html`

## Decisions log

*Quyết định đã chốt trong quá trình làm project. Mới nhất xuống dưới.*

- **[2026-09-03]** Chốt **Net Revenue** (không phải GMV) là số dùng để kết luận doanh thu, vì quyết
  định đang chờ là phân bổ ngân sách — tiền thật về mới đáng phân bổ.
- **[2026-09-03]** Chốt **không impute `Review_Rating`**; thiếu đánh giá được xử lý như một phân
  khúc riêng.
- **[2026-12-07]** Làm sạch techworld_ecommerce_dirty.csv: duyệt 12/12 action (gồm làm trống `Quantity = -1` và `Net_Profit = 0`); cách ly 80 dòng trùng, 297 dòng mang `Data_Flag`.
- **[2026-12-07]** Dựng deck `reports/TechWorld_Q1_2024_deck.html` (18 slide) từ storyline đã duyệt.
- **[2026-12-07]** Dựng deck `reports/TechWorld_Q1_2024_deck.pptx` (18 slide) từ storyline đã duyệt.
- **[2026-12-09]** Refresh techworld_ecommerce_dirty.csv: 12/12 action khớp bản chuẩn 20261207-1543-techworld, tự áp; 84 dòng trùng cách ly.
- **[2026-12-09]** Dựng deck `reports/TechWorld_Q3_2024_deck.html` (18 slide) từ storyline đã duyệt.
- **[2026-12-09]** Dựng deck `reports/TechWorld_Q3_2024_deck.pptx` (18 slide) từ storyline đã duyệt.

## Deck

Deck: có ảnh
