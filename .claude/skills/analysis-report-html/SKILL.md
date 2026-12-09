---
name: analysis-report-html
description: Dựng một trang HTML report tự chứa từ analysis/*.json của kpi-driver-analysis, đúng giọng business report và theme aida-aqua. Dùng sau khi findings.json đã qua check.
license: CC-BY-4.0
compatibility: Python 3.9+, chỉ thư viện chuẩn
metadata:
  author: The Future Analyst
  version: "2.0.0"
  course: AIDA Buổi 3
---

# Analysis Report HTML

Biến kết quả của `kpi-driver-analysis` thành **một trang report cuộn dài** để gửi lãnh đạo: hero có câu trả
lời, tóm tắt, kết quả, xác nhận, cô lập, một section cho mỗi phát hiện, khuyến nghị, phụ lục dữ liệu.

Skill này không phân tích. Mọi con số đã nằm trong `analysis/*.json`, mọi nhận định đã nằm trong
`findings.json`. Script chỉ định dạng và vẽ.

## Goal

Từ `<project>/analysis/` (bốn file của `kpi-driver-analysis`), tạo:

- `<project>/reports/<tên thư mục project>_report.html`: một file, mở được không cần mạng (trừ font).

Trả lời bằng tiếng Việt (đổi sang tiếng Anh nếu user viết tiếng Anh). Tên cột, tên file, khóa JSON giữ nguyên.

## Golden Rules

1. **Report chỉ trích số từ `analysis/*.json`.** Không tính chỉ số mới, không viết pandas, không sửa số bằng
   tay trong HTML. Thiếu số thì quay lại `kpi-driver-analysis`, không bịa.
2. **Skill này không ghi vào `analysis/`.** `findings.json` sai thì sửa ở bước 5 của `kpi-driver-analysis`
   rồi chạy `kda.py check`, sau đó mới build lại.
3. **Validate FAIL thì sửa câu chữ, không xóa nội dung cho qua.** Câu có chấm phẩy thì tách hai câu. Từ cần
   tránh thì thay bằng số. Không cắt bớt phát hiện hay giới hạn dữ liệu để hết lỗi.
4. **Một file HTML tự chứa.** SVG nội tuyến, không thư viện JS, không ảnh ngoài. Chỉ Google Fonts được gọi
   từ ngoài.
5. **Giữ thiết kế đã duyệt.** Theme aida-aqua, không sọc màu một cạnh hộp, màu trong SVG chỉ qua class.
   Đổi giao diện thì sửa `assets/shell.html`, không chèn style vào từng khối.
6. **Giọng văn theo `references/business-report-voice.md`**: tiêu đề là kết luận kèm số, không gạch dài,
   không chấm phẩy, không ẩn dụ, % khác điểm phần trăm, tỷ lệ kèm mẫu số.

## Process

Lệnh chạy từ thư mục skill (`scripts/...`). Đứng ở chỗ khác thì dùng đường dẫn đầy đủ.

### Bước 1 · Kiểm đầu vào

Cần đủ `framing.json`, `descriptive.json`, `diagnostic.json`, `findings.json` trong `<project>/analysis/`.
Chạy phép kiểm của skill phân tích (`scripts/kda.py` trong thư mục skill `kpi-driver-analysis`, thường nằm
cạnh skill này):

```bash
python <thư mục kpi-driver-analysis>/scripts/kda.py check --project <project>
```

- `PASS` → sang bước 2.
- `FAIL` hoặc thiếu file → dừng, báo user chạy `kpi-driver-analysis` (bước 5 viết và kiểm `findings.json`).
  Không tự viết `findings.json`.

### Bước 2 · Build

```bash
python scripts/build_report.py --project <project>
python scripts/build_report.py --project <project> --out reports/<tên>.html   # tên khác
```

Script in đường dẫn file và dung lượng. `DỪNG: ...` nghĩa là thiếu file đầu vào: quay lại bước 1.

### Bước 3 · Validate

```bash
python scripts/validate_report.py <project>/reports/<tên>_report.html
```

| Mức | Kiểm |
|---|---|
| FAIL (exit 2) | gạch dài, chấm phẩy trong chữ hiển thị · placeholder `%%TÊN%%` còn sót · script hoặc stylesheet ngoài (trừ Google Fonts) · từ cần tránh · sọc màu một cạnh trong CSS · số kiểu tiếng Anh (12.5%) |
| WARN | h2 không có chữ số · thiếu section bắt buộc |

Lỗi nằm trong chữ của `findings.json` thì sửa ở đó (Golden Rule 2), chạy `kda.py check`, rồi build lại. Lỗi
nằm trong chữ do script tự viết thì báo lại cho người bảo trì skill, không sửa tay file HTML.

### Bước 4 · Báo kết quả

```
✅ <project>/reports/<tên>_report.html
   Trả lời:    <findings.answer>
   Section:    Tóm tắt · Kết quả · Xác nhận · Cô lập · <tên từng phát hiện> · Khuyến nghị · Dữ liệu
   Validate:   PASS (<số> cảnh báo)
```

## Output

```
<project>/
├── analysis/                  ← chỉ đọc
│   ├── framing.json
│   ├── descriptive.json
│   ├── diagnostic.json
│   └── findings.json
└── reports/
    └── <project>_report.html  ← skill này ghi
```

Trang dựng lại đúng thành phần của bản thiết kế `b03/report-redesign/review.html`: hero (câu trả lời, mục
lục, "Cuộn xuống") · thanh điều hướng dính · Tóm tắt (thẻ trả lời, thẻ phát hiện, bối cảnh) · Kết quả (5 ô KPI,
hình có tab, Điểm chính) · Xác nhận (hình dải ±2σ, Ba phép kiểm) · Cô lập (tab theo chiều, ô hai chiều) · một
section mỗi phát hiện (hình, Giải thích, bảng, giả thuyết, Hàm ý hoặc Giới hạn) · Khuyến nghị (bảng, Kết luận) ·
Dữ liệu (giới hạn, trace) · colophon. Chi tiết ở `references/report_layout.md`.

## Tra cứu

| Khi nào | Đọc gì |
|---|---|
| Viết hoặc sửa chữ, soát trước khi giao | `references/business-report-voice.md` |
| Section nào hiện gì, `view` nào vẽ ra hình gì, đổi giao diện | `references/report_layout.md` |
| Schema bốn file đầu vào, danh sách `view` | `references/analysis_files.md` của skill `kpi-driver-analysis` |
| CSS, token màu, icon | `assets/shell.html` |
