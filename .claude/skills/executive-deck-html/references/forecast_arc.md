# story_arc_forecast.json: deck dự báo từ kpi-forecast

Deck thứ hai của cùng skill, cho kết quả `kpi-forecast` (Buổi 7). Đầu vào `<project>/forecast/forecast_results.json`.
Storyline nằm ở `reports/story_arc_forecast.json`, chữ bạn viết ở `reports/story_text_forecast.json`, deck ra
`reports/<project>_forecast-deck.html` (bản PPTX: `.pptx`). Cách trộn file chữ, cover, action title, giọng văn giống deck
phân tích: đọc `story_arc.md` (Cover, Action title, Giới hạn độ dài) và `deck_voice.md`. File này chỉ ghi phần khác.

Project có cả `analysis/` và `forecast/` thì mọi lệnh cần `--source forecast` (hoặc `--source analysis`). Hai deck nằm cạnh
nhau trong `reports/`, không ghi đè nhau.

## Cấu trúc deck (tối đa 14 slide)

| # | layout | chart | Câu hỏi | Lấy số từ |
|---|---|---|---|---|
| 01 | `cover` | | | dự báo giữa 3 tháng đầu, sai số, khoảng hụt |
| 02 | `exec_summary` | | câu trả lời + 4 trụ | 4 câu hỏi bên dưới |
| 03 | `framework` | | 4 câu hỏi + khối "Phạm vi và giả định" | mốc dữ liệu, kỳ dự báo, mục tiêu |
| 04 | `insight` | `line` | Chuyện gì đã xảy ra? | `descriptive.trend`: 12 tháng gần nhất so với cùng kỳ |
| 05 | `insight` | `gun` | Vì sao? (lịch) | `diagnostic.calendar_effects` |
| 06 | `insight` | `line` | Vì sao? (tăng trưởng) | `diagnostic.growth.yoy` |
| 07 | `insight` | `fan` | Sắp tới thế nào? | `predictive`: thực tế + P50 + khoảng 10–90 |
| 08 | `insight` | `gap` | Nên làm gì? Khoảng hụt | `prescriptive.parts.gap` |
| 09 | `zones` | | Kịch bản × vùng thời gian | `parts.scenarios` + `parts.time_zones` |
| 10 | `insight` | `prep` | Mức chuẩn bị | `parts.preparation` |
| 11 | `insight` | `capacity` | Kiểm năng lực | `parts.capacity` |
| 12 | `plan` | | Việc theo vùng thời gian | `parts.time_zones` |
| 13 | `recs` | | ≤5 khuyến nghị, bộ phận, hạn | |
| 14 | `appendix` | | lưu ý mô hình và dữ liệu | `predictive`, `diagnostic`, `prescriptive.skipped` |

**Phần "Nên làm gì?" thiếu số thì không có slide.** `kpi-forecast` bỏ phần nào thiếu ô Planning inputs (mục tiêu, mốc chốt,
chi phí thiếu/thừa, năng lực) và ghi vào `prescriptive.skipped`. `scaffold` không dựng slide cho phần đó và ghi vào phụ lục:
"Bỏ phần <tên>: thiếu <ô> trong Planning inputs". **Không tự dựng lại phần bị bỏ, không ước số thay.** Không có phần nào thì
deck còn 9 slide (01–07, khuyến nghị, phụ lục). Dữ liệu theo tháng không có hiệu ứng lịch nên không có slide `gun` (8 slide). Thêm phần sau khi user bổ sung Planning inputs: chạy lại `kpi-forecast`, rồi
`scaffold --force`.

`check` báo lỗi khi phần nào có số trong `forecast_results.json` mà chưa có slide hay khi thiếu slide `fan`, và cảnh báo khi
phụ lục chưa nhắc phần bị bỏ. Quá 2 phần bị bỏ thì phụ lục gộp thành một dòng.

## Mạch truyện

- **Answer first.** Title slide 02 trả lời câu hỏi của `prescriptive.question` có số (thường là khoảng hụt hoặc tổng
  dự báo). Governing thought 2–3 câu: 12 tháng qua, dự báo, việc cần chốt sớm nhất.
- **4 trụ** theo 4 câu hỏi, `label` dạng `01 · Descriptive` … `04 · Prescriptive` (≤18 ký tự), `role`: `good` · `bad` ·
  `act`. Số trên trụ do `scaffold` điền.
- **Dự báo luôn đi kèm khoảng.** Viết "dự báo giữa (P50) 186.427 triệu, khoảng 10–90 là 180.000 đến 193.000". Không viết
  "sẽ đạt", "chắc chắn", "đảm bảo".
- **Xếp việc theo vùng thời gian.** `đã chốt`: kế hoạch đã khóa, chỉ theo dõi. `còn chỉnh`: còn đổi được trước hạn chốt.
  `còn mở`: lên kế hoạch theo dự báo lại. Khuyến nghị chỉ nhắm vùng `còn chỉnh` và `còn mở`, kèm ngày chốt từ
  `time_zones.items[].next_deadline.decide_by`.
- **Mức chuẩn bị theo nhóm chi phí.** Mỗi nhóm có tỷ lệ tới hạn và mức phân vị (P73, P42...). Giải thích bằng chi phí
  thiếu và thừa của Planning inputs, không bằng thuật ngữ.

## Schema riêng

```jsonc
{ "schema": "deck-2", "input": "forecast", "status": "draft", "file_name": "<project>_forecast-deck", "slides": [...] }

// exec_summary: 4 trụ, thêm label
{ "layout": "exec_summary", "title": "...==nhấn==...", "governing": "...",
  "pillars": [ { "label": "01 · Descriptive", "role": "good", "head": "...", "text": "...", "value": "+9,95%",
                 "value_label": "12 tháng gần nhất" } ] }   // 4 phần tử

// framework: 4 cột + khối định nghĩa
{ "layout": "framework", "columns": [ { "head": "Chuyện gì đã xảy ra?", "text": "...", "go": "→ Slide 04" } ],
  "definitions_label": "Phạm vi và giả định", "definitions": [ { "head": "Mốc dữ liệu", "text": "..." } ] }   // ≤5

// zones: bảng kịch bản × vùng (script dựng từ forecast_results.json) + một thẻ cho mỗi vùng
{ "layout": "zones", "title": "...", "zones": [ { "zone": "đã chốt", "head": "10/2026", "text": "..." } ] }

// plan: việc theo vùng, mỗi dòng một mảng việc
{ "layout": "plan", "title": "...",
  "rows": [ { "stream": "Hàng trong nước", "owner": "Thu mua", "cells": ["...", "...", "..."] } ] }   // 1–5 dòng
```

- `zones[].zone` đúng thứ tự và đúng các vùng có trong `time_zones.periods` (`đã chốt` → `còn chỉnh` → `còn mở`). Không có
  tháng nào ở một vùng thì bỏ thẻ vùng đó. `head` là tháng hoặc khoảng tháng của vùng (scaffold điền sẵn).
- `plan.rows[].cells` có đúng một ô cho mỗi vùng, cùng thứ tự với `zones`. Ô của vùng `đã chốt` thường là "Đã chốt" hoặc
  việc theo dõi.
- `recs` giống deck phân tích (`head`, `text`, `owner`, `priority`, `due`). `due` lấy từ ngày chốt của vùng.
- `insight`: `kicker` cột 1 là `Descriptive` / `Diagnostic` / `Predictive` / `Prescriptive`, cột 2 là chủ đề tiếng Anh
  (`Forecast`, `Gap to target`, `Preparation level`, `Capacity check`...).

### Giới hạn độ dài (thêm vào bảng của `story_arc.md`)

| Trường | Tối đa |
|---|---|
| `pillars[].label` | 18 |
| `zones[].head` | 26 |
| `zones[].text` | 130 |
| `rows[].stream` (plan) | 24 |
| `rows[].cells[]` (plan) | 110 |

## Chart

| kind | ref | Vẽ gì | Tùy chọn |
|---|---|---|---|
| `line` | `forecast.descriptive.trend` | 12 tháng gần nhất và cùng kỳ năm trước | `last` (số tháng, mặc định 12), `name`, `name2`, `highlight` (kỳ `2025-12`) |
| `line` | `forecast.diagnostic.growth.yoy` | tăng trưởng so cùng tháng năm trước, % | `last`, `name`, `highlight` |
| `gun` | `forecast.diagnostic.calendar_effects` | mỗi nhóm ngày lệch bao nhiêu % so với mức nền | `rename` (`{"tên dài": "tên ngắn"}`), `highlight` (tên nhóm hoặc danh sách) |
| `fan` | `forecast.predictive` | thực tế mấy tháng cuối + P50 + khoảng 10–90 theo tháng, tháng chưa trọn có `*` | `actual` (số tháng thực tế, mặc định 6), `highlight` (kỳ) |
| `gap` | `forecast.prescriptive.parts.gap` | mỗi mục tiêu: P50, khoảng 10–90, vạch mục tiêu, % hụt | |
| `prep` | `forecast.prescriptive.parts.preparation` | mỗi tháng, mỗi nhóm chi phí: mức chuẩn bị cao/thấp hơn P50 bao nhiêu %, mức bằng số dưới trục | `highlight` (kỳ) |
| `capacity` | `forecast.prescriptive.parts.capacity` | ngày cao nhất (hoặc các ngày vượt) theo đơn vị năng lực: P50, P90, vạch năng lực, phần còn trống | |

Mọi số trên chart đọc thẳng từ `forecast_results.json`. Không ngày nào vượt năng lực thì slide `capacity` chỉ có một
dòng (ngày cao nhất) và ghi "không ngày nào vượt": đó là kết luận, giữ slide.

## Kiểm số: chặt hơn deck phân tích

Deck này chỉ trình bày. **Số nào trong chữ không có trong `forecast_results.json` hay trên chart là lỗi, không phải cảnh
báo**: `outline` FAIL và `build` từ chối. Không cộng hai tháng, không tự quy đổi đơn vị (triệu → tỷ), không tự tính %.
Cần một con số chưa có thì báo user để `kpi-forecast` tính, không bịa. Ngày (`04/10`, `11/11/2026`), tên ngày sale đôi
(`11.11`, `12.12`), số tháng, mã lần chạy được chấp nhận sẵn.

## Giọng văn riêng

| Viết | Không viết |
|---|---|
| dự báo giữa (P50), khoảng 10–90 | dự báo chính xác, chắc chắn đạt |
| xác suất đạt mục tiêu 0% | không thể đạt mục tiêu |
| thấp hơn mục tiêu 88.435 triệu (−13,12%) | hụt nghiêm trọng |
| chuẩn bị ở P73, cao hơn dự báo giữa 2,19% | chuẩn bị dư cho an toàn |
| sai số WAPE 8,19% trên đoạn kiểm tra | mô hình chính xác 92% |
| cùng lúc với đợt hết hàng tháng 7/2025 | do đợt hết hàng (khi chưa kiểm) |

Đơn vị lấy từ `unit` của `forecast_results.json` (vd "triệu VND": viết "186.427 triệu"). Tên model giữ nguyên tiếng Anh.
