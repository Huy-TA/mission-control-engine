# MEMORY — <tên project>

File này là bộ nhớ của **riêng project này**. Đọc ở đầu mỗi lần chạy, bổ sung ở cuối. Không viết
lại từ đầu.

**Cái gì thuộc file này** — trả lời "KHÔNG" cho câu hỏi:

> *"Mai làm project khác, dataset khác — điều này còn đúng không?"*

Trả lời "CÓ" → mục đó thuộc `../MEMORY.md` của workspace. Không chắc → ghi ở đây, đẩy lên workspace
khi thấy nó lặp lại ở project thứ hai.

## Dataset

_(điền sau lần chạy đầu: tên file trong `data/raw/`, số dòng × số cột, khoảng ngày, điều đã biết)_

## Business rules

Khối JSON dưới đây là **nguồn luật duy nhất** — `dq.py assess --rules <project>/MEMORY.md` đọc đúng
khối ` ```json ` đầu tiên dưới heading này. Chỉ ghi luật **người dùng đã nói ra**, không ghi luật tự
suy. Để trống (`null`, `{}`) là hợp lệ. Format từng khoá: `references/business_rules.md` của skill.

```json
{
  "primary_key": null,
  "as_of": null,
  "staleness_days": null,
  "column_rules": {},
  "row_rules": {},
  "tag_rules": {},
  "freshness": null,
  "reconcile": null
}
```

## Lessons

Chỉ ghi khi có gì thật để học: user sửa một hành động đề xuất, thêm một vấn đề đã bỏ sót, hoặc chỉ ra
một cách hiểu sai về nghiệp vụ. User đồng ý nguyên bảng, không sửa gì → **không ghi gì**.

Mới nhất ở trên cùng, có ngày. Không xoá mục cũ — mục cũ sai thì viết mục mới và nói rõ nó thay mục
nào. Ba dòng mỗi bài học; dòng `✅ FIX` phải gọi đúng tên cột hoặc giá trị cụ thể:

```
YYYY-MM-DD | <tên file>
  ❌ MISSED: <điều đã không phát hiện được>
  👤 HUMAN ADDED: <điều user bổ sung hoặc sửa>
  ✅ FIX: <cột nào, giá trị nào, luật nào đã thêm vào khối JSON>
```

Ví dụ đúng — chỉ rõ cột, giá trị và luật:

```
2026-09-29 | orders.csv
  ❌ MISSED: coi revenue âm là số âm bất thường (NEGATIVE:revenue)
  👤 HUMAN ADDED: revenue < 0 là hàng trả lại, hợp lệ, cần giữ
  ✅ FIX: thêm tag_rules.RETURN {"condition": "revenue < 0", "exclude_from": ["outliers", "sign"]}
```

Ví dụ sai — không gọi được tên cột nào, lần sau đọc cũng vô dụng:

```
  ✅ FIX: cẩn thận hơn với các giá trị bất thường
```

_(chưa có bài học nào)_
