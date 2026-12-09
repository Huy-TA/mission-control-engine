# Quy trình Deck dự báo (kpi-forecast)

Phần này tách từ SKILL.md (bản rút gọn). Golden Rules, cách chạy lệnh và mục Output trong SKILL.md vẫn áp dụng.

Đầu vào `<project>/forecast/forecast_results.json`: bản chính thức mới nhất do `kpi-forecast` ghi sau bước finalize.
Không có file này thì dừng, báo user chạy `kpi-forecast` đến hết. Golden Rules trong SKILL.md vẫn áp dụng, thêm hai luật:

- **Số nào trong chữ cũng phải có trong `forecast_results.json` hay trên chart.** Số lạ là lỗi, không phải cảnh báo: không
  cộng tháng, không đổi đơn vị, không tự tính %. Thiếu số thì báo user để `kpi-forecast` tính.
- **Phần "Nên làm gì?" bị `kpi-forecast` bỏ (thiếu ô Planning inputs) thì không có slide.** Phụ lục ghi tên phần và ô còn
  thiếu. Không tự dựng lại, không ước số thay.

Thêm `--source forecast` vào mọi lệnh khi project có cả `analysis/`.

**F1 · Đọc đầu vào.** `<project>/CLAUDE.md` (người nghe, người chuẩn bị, Planning inputs), `MEMORY.md` nếu có. Không đọc
`forecast_results.json`: Bảng số in sẵn. Đã có `reports/story_arc_forecast.json` thì như bước 1 trong SKILL.md: chưa duyệt sang
F4, đã duyệt sang F5.

**F2 · Dựng khung.**

```bash
python scripts/deck.py scaffold --project <project> --source forecast
```

Tối đa 14 slide: cover, executive summary 4 trụ, phương pháp 4 câu hỏi, Descriptive (line), Diagnostic (gun lịch Việt Nam,
line tăng trưởng), Predictive (fan), Prescriptive (khoảng hụt, kịch bản × vùng thời gian, mức chuẩn bị, kiểm năng lực, kế
hoạch theo vùng), khuyến nghị, phụ lục. Ghi `reports/story_arc_forecast.json`, `reports/story_text_forecast.json` và in Bảng
số.

**F3 · Viết chữ.** Đọc `references/forecast_arc.md` (mạch truyện, schema `zones` / `plan`, giọng văn dự báo) và
`references/deck_voice.md`. Ghi lại cả `story_text_forecast.json` một lần: thay mọi `TODO`, tiêu đề có số và đúng một cụm
`==nhấn==`, dự báo luôn kèm khoảng 10–90, việc xếp theo vùng `đã chốt` / `còn chỉnh` / `còn mở`, khuyến nghị có bộ phận
và hạn lấy từ ngày chốt.

```bash
python scripts/deck.py outline --project <project> --source forecast
```

**F4 · Duyệt storyline rồi DỪNG ⏸.** Chép bảng storyline mà `outline` in ra, rồi in đúng khối:

```
⏸ ĐANG CHỜ DUYỆT STORYLINE DỰ BÁO

Chưa dựng slide nào. Anh/chị kiểm ba điều:
• Đọc liền các tiêu đề có trả lời: sắp tới ra sao, so với mục tiêu thế nào, cần chốt gì trước
• Mỗi số dự báo đi kèm khoảng 10–90, không viết như số chắc chắn
• Việc trong vùng "đã chốt" không còn đổi được: khuyến nghị chỉ nhắm vùng còn chỉnh, còn mở
Rồi chọn:
• "Đồng ý"           → dựng deck (thêm "Dựng luôn bản PowerPoint" nếu cần cả .pptx)
• "Sửa <slide>"      → đổi tiêu đề, thứ tự, hình, điểm nhấn
• Trả lời các dấu ?  → người nhận, bộ phận, hạn
```

Rồi **dừng thật**: kết thúc lượt.

**F5 · Build.**

```bash
python scripts/deck.py build --approve --project <project> --source forecast
```

Ra `reports/<project>_forecast-deck.html`. Tự kiểm như bước 5 trong SKILL.md. Bản PowerPoint: skill `executive-deck-pptx` dùng lại
`story_arc_forecast.json` đã duyệt.

**F6 · Báo kết quả** như bước 6, dòng đầu `✅ <project>/reports/<project>_forecast-deck.html · <số> slide`.

```
<project>/
├── forecast/forecast_results.json   ← chỉ đọc (kpi-forecast)
└── reports/
    ├── story_text_forecast.json     ← F3 (bạn viết)
    ├── story_arc_forecast.json      ← script dựng và trộn, người duyệt
    └── <project>_forecast-deck.html ← F5
```
