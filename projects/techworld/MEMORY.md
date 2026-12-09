# MEMORY · TechWorld

File này là bộ nhớ của **riêng project này**. Đọc ở đầu mỗi lần chạy, bổ sung ở cuối. Không viết
lại từ đầu.

**Cái gì thuộc file này** — trả lời "KHÔNG" cho câu hỏi này:

> *"Mai làm project khác, dataset khác — điều này còn đúng không?"*

Trả lời "CÓ" → mục đó thuộc `../MEMORY.md` của workspace, không phải ở đây.
Không chắc → ghi ở đây. Đẩy lên workspace khi thấy nó lặp lại ở project thứ hai.

Khối JSON **Business rules** dưới đây chỉ tồn tại ở file này, không bao giờ ở workspace — vì
`dq.py assess --rules` đọc chính khối đó.

Mục Lessons: mới nhất **ở trên cùng**, có ngày. **Không xoá mục cũ.**

## Dataset

`data/raw/techworld_ecommerce_dirty.csv` — 5.000 dòng × 19 cột · đơn hàng e-commerce · 2022-01-01 → 2024-12-06.

**Đã biết:** `Review_Rating` thiếu 601 dòng (12%), `Review_Text` thiếu 498 dòng. Header có UTF-8 BOM.

Không có khoá chính: một `Order_ID` có nhiều dòng sản phẩm. `Review_Rating` khai `optional` vì project này **không điền** cột nào (xem project-specific rules trong `CLAUDE.md`). Không khai `as_of`: dữ liệu được bổ sung theo kỳ, khai một ngày cố định thì mọi dòng của kỳ mới bị gắn cờ "ngày tương lai".

## Business rules

Khối JSON dưới đây là **nguồn luật duy nhất**, dùng cho cả bước đánh giá và bước làm sạch. Format
đầy đủ: `references/business_rules.md`.

```json
{
  "column_rules": {
    "Order_ID": {
      "type": "identifier"
    },
    "Customer_ID": {
      "type": "identifier"
    },
    "Order_Date": {
      "date_order": "dayfirst"
    },
    "Quantity": {
      "min": 1
    },
    "Unit_Price": {
      "min": 0
    },
    "Sales": {
      "min": 0
    },
    "Marketing_Cost": {
      "min": 0
    },
    "Shipping_Cost": {
      "min": 0
    },
    "Delivery_Days": {
      "min": 0,
      "max": 60
    },
    "Review_Rating": {
      "min": 1,
      "max": 5,
      "optional": true
    },
    "Review_Text": {
      "optional": true
    },
    "Region": {
      "allowed_values": [
        "North",
        "South",
        "East",
        "West"
      ]
    },
    "Traffic_Source": {
      "allowed_values": [
        "Direct",
        "Email",
        "Facebook Ads",
        "Google Ads",
        "Organic",
        "Referral",
        "Unknown"
      ]
    },
    "Order_Status": {
      "allowed_values": [
        "Completed",
        "Returned"
      ]
    }
  },
  "row_rules": {
    "unit_price_within_line": {
      "condition": "Unit_Price <= Sales"
    },
    "profit_not_above_sales": {
      "condition": "Net_Profit <= Sales"
    }
  }
}
```

## Lessons

Chỉ ghi khi có gì thật để học: user sửa một hành động đề xuất, thêm một vấn đề đã bỏ sót, hoặc chỉ
ra một cách hiểu sai về nghiệp vụ. User đồng ý nguyên bảng, không sửa gì → **không ghi gì**. Bộ nhớ
đầy những dòng "user đã đồng ý" thì lần sau đọc chỉ mất thời gian.

Ba dòng mỗi bài học. Dòng `✅ FIX` phải gọi đúng tên cột hoặc giá trị cụ thể — bài học không chỉ được
chỗ nào thì lần sau đọc lại cũng không dùng được.

```
YYYY-MM-DD | <tên file>
  ❌ MISSED: <điều đã không phát hiện được>
  👤 HUMAN ADDED: <điều user bổ sung hoặc sửa>
  ✅ FIX: <cột nào, giá trị nào, lần sau làm gì khác>
```

Ví dụ đúng — chỉ rõ cột và giá trị:

```
2026-08-26 | orders_q3.csv
  ❌ MISSED: coi Revenue âm là giá trị lạ cần xem lại
  👤 HUMAN ADDED: Revenue < 0 là đơn hoàn tiền, hợp lệ, cần giữ
  ✅ FIX: cột Revenue — giá trị âm là refund, flag REFUND thay vì OUTLIER; đã thêm min: null
```

Ví dụ sai — không gọi được tên cột nào, lần sau vô dụng:

```
  ✅ FIX: cẩn thận hơn với các giá trị bất thường
```

```
2026-09-03 | techworld_ecommerce_dirty.csv
  ❌ MISSED: (chưa chạy lần nào — entry này là luật khai trước từ CLAUDE.md, không phải bài học)
  👤 HUMAN ADDED: Review_Rating thiếu 12% là khách không đánh giá, không phải lỗi thu thập
  ✅ FIX: cột Review_Rating — KHÔNG impute; giữ NaN và coi "không đánh giá" là một phân khúc riêng
```

```
2026-09-03 | techworld_ecommerce_dirty.csv
  ❌ MISSED: (khai trước) coi Net_Profit âm là giá trị lạ cần sửa
  👤 HUMAN ADDED: Net_Profit âm hợp lệ ở đơn bán lỗ/khuyến mãi sâu
  ✅ FIX: cột Net_Profit — không đặt min; giá trị âm chỉ flag để xem, không sửa và không null
```
