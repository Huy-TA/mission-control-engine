---
name: executive-deck-pptx
description: Dựng deck tư vấn PowerPoint sửa được, trùng deck HTML của executive-deck-html, từ kết quả kpi-driver-analysis, kpi-forecast, value-estimation (estimation_results.json) hoặc risk-scoring (scoring_results.json). Dùng khi cần file .pptx để sửa, chèn vào deck công ty hoặc gửi đi.
license: CC-BY-4.0
compatibility: Python 3.9+ với python-pptx và Pillow. Không cần mạng, không cần trình duyệt.
metadata:
  author: The Future Analyst
  version: "2.3.4"
  course: AIDA Buổi 4, Buổi 7, Buổi 8, Buổi 9
---

# Executive Deck PPTX

Ra một file `.pptx` 16:9 mà mỗi chữ, mỗi thẻ, mỗi cột và nhãn của chart là shape PowerPoint sửa được, nhìn giống deck
HTML của `executive-deck-html` (từ 3.1). Hai skill đọc **cùng một** `reports/story_arc.json` (deck dự báo:
`story_arc_forecast.json`, deck ước tính: `story_arc_estimation.json`, deck chấm điểm: `story_arc_scoring.json`), nên
hai bản trùng chữ và trùng số.

| Project có | Deck | Thêm vào mọi lệnh |
|---|---|---|
| chỉ `analysis/findings.json` | deck phân tích (Process bên dưới) | |
| chỉ `forecast/forecast_results.json` | deck dự báo: đọc `references/process_forecast.md` rồi làm theo | |
| chỉ `estimation/estimation_results.json` | deck ước tính: đọc `references/process_estimation.md` rồi làm theo | |
| chỉ `scoring/scoring_results.json` | deck chấm điểm: đọc `references/process_scoring.md` rồi làm theo | |
| từ hai loại trở lên | hỏi user muốn deck nào | `--source analysis` · `forecast` · `estimation` · `scoring` |

Skill này không phân tích. Script dựng khung, chọn chart, in sẵn số. Bạn chỉ viết phần chữ vào `reports/story_text.json`.
**Không tự dựng slide bằng python-pptx, không chụp chart thành ảnh, không sửa toạ độ trong script.**

Trả lời bằng tiếng Việt (đổi sang tiếng Anh nếu user viết tiếng Anh). Tên cột, tên file, khóa JSON giữ nguyên.

**Chạy gọn:** làm đúng các bước dưới, không thêm bước. Không dò cả workspace, không đọc mã trong `scripts/`, không tự lục
`analysis/*.json`, không liệt kê thư mục hay mở file `.pptx` ra soát sau khi build. Mấy file cần đọc cùng lúc thì gọi Read
cho tất cả trong **một** tin nhắn, không đọc từng file một.

## Golden Rules

1. **Có `story_arc.json` đã duyệt thì build ngay, không viết lại, không đọc lại.** Viết lại là hai bản lệch nhau.
2. **Không tính lại số.** Chữ chỉ dùng số trong Bảng số, `analysis/` hoặc trên chart.
3. **Không nâng mức kết luận.** Câu chữ giữ đúng `certainty` của `findings.json` (`references/deck_voice.md`).
4. **Chưa duyệt storyline thì không build.** User đồng ý thì `build --approve`. Ngoại lệ duy nhất: user dặn "dựng luôn"
   ngay trong yêu cầu (bước 4).
5. **Kiểm FAIL thì sửa chữ, không xóa nội dung cho qua. Không ghi vào `analysis/`.**
6. **Viết storyline mới thì sửa hết dòng `[tiếng Việt]` trước khi trình**, theo mục Tiếng Việt chuẩn trong
   `references/deck_voice.md`. Thuật ngữ người đọc đã quen: thêm vào dòng `Thuật ngữ giữ nguyên:` trong `CLAUDE.md`.

## Process

Lệnh chạy từ thư mục skill (`scripts/deck.py`). Đứng ở chỗ khác thì dùng đường dẫn đầy đủ. Thiếu thư viện:

```bash
python -c "import pptx, PIL" || pip install python-pptx pillow
```

### Bước 1 · Tìm đầu vào

Project là thư mục user nêu tên, có `analysis/findings.json`. User không nêu tên thì tìm thư mục có `analysis/` ngay
trong thư mục đang mở.

| Có gì trong `<project>/reports/` | Làm gì |
|---|---|
| `story_arc.json` có `"status": "approved"` | Sang bước 5 ngay |
| `story_arc.json` còn `draft` | Sang bước 3 (hoàn thiện `story_text.json`) |
| Chưa có | Chạy bước 2 ngay, chưa cần đọc gì |
| Thiếu `analysis/findings.json` | Dừng, báo user chạy `kpi-driver-analysis` đến hết bước 5 |

### Bước 2 · Dựng khung

```bash
python scripts/deck.py scaffold --project <project> --photos
```

Deck tối đa 18 slide: một slide finding cho mỗi lát cắt đã phân tích, bảng nguyên nhân gốc tổng hợp mọi yếu tố
(`factors`), ma trận, khuyến nghị có cột Bộ phận, phụ lục. Ít lát cắt thì ít slide hơn, không độn. Không có slide Kết luận.

`--photos` (bản 2.3, chỉ deck phân tích, bộ ảnh case TechWorld): giống bản HTML 3.3. Ảnh và lớp phủ màu được ghép sẵn thành
ảnh (bìa làm nền slide), chữ vẫn là text box sửa được. Đã có `reports/visual.json` từ skill HTML thì
build ra đúng bộ ảnh đó. Tắt ảnh: `deck.py photos --project <project> --off`.

Script ghi `reports/story_arc.json` (khung đầy đủ, chart, exhibit, khuyến nghị, lưu ý dữ liệu đã điền sẵn: **không cần
mở**), `reports/story_text.json` (riêng phần chữ bạn viết, chỗ thiếu ghi `TODO`), và in **Bảng số** (KPI chính, số trên
từng chart, đã định dạng kiểu Việt).

Rồi đọc **song song, trong một tin nhắn**, sáu file: `<project>/CLAUDE.md`, `<project>/MEMORY.md` nếu có,
`analysis/findings.json`, `reports/story_text.json`, `references/deck_voice.md`, `references/story_arc.md`.

### Bước 3 · Viết chữ

Đọc xong là **ghi lại cả `story_text.json` một lần** bằng Write. Viết thẳng vào file: không soạn trước chữ của cả deck
trong phần suy nghĩ rồi mới chép ra, vì Bảng số và chữ nháp đã đủ để viết. Thay mọi `TODO`, tiêu đề là câu kết luận có số (≤80 ký tự,
đúng một cụm `==nhấn==`), minh họa cover gắn với nhánh bị khoanh vùng, số lấy từ Bảng số (chạy `--photos` thì bìa không
có `panel`, `stats`: bỏ qua, không thêm vào). Bảng `factors` 5–9 dòng đủ mọi
lát cắt, khuyến nghị có `owner` (lên cột Bộ phận). Prepared by, Presented to,
hạn khuyến nghị: lấy từ `CLAUDE.md`, thiếu thì ghi `?` để hỏi ở bước 4. Câu nhân quả ("do", "vì", "khiến") chỉ dùng
khi `findings.json` ghi mức chắc chắn đủ, không thì viết "cùng lúc với".

```bash
python scripts/deck.py outline --project <project>
```

`outline` trộn `story_text.json` vào `story_arc.json`, kiểm, rồi in storyline. `PASS` không có dòng `!` phải sửa thì sang
bước 4 ngay. `FAIL`, dòng `[tiếng Việt]`, câu nhân quả, cùng loại chart với slide liền trước: sửa trong
`story_text.json`, gửi **mọi** Edit trong một tin nhắn, chạy lại `outline` **một lần** (không chạy thêm để lọc dòng).
"Số không tìm thấy" là số tự tính: kiểm phép tính, đúng thì giữ.

### Bước 4 · Duyệt storyline rồi DỪNG ⏸

**User dặn dựng luôn** ngay trong yêu cầu ("dựng luôn", "không cần duyệt", "build thẳng"): không dừng. `outline` PASS thì
chạy bước 5 trong cùng lượt, dấu `?` ở meta thì xóa dòng đó, rồi báo kết quả kèm bảng storyline. Không có lời dặn đó thì
làm như dưới.

Chép bảng storyline mà `outline` in ra cho user, rồi in đúng khối:

```
⏸ ĐANG CHỜ DUYỆT STORYLINE

Chưa dựng slide nào. Anh/chị kiểm ba điều:
• Đọc liền các tiêu đề có ra câu chuyện trả lời câu hỏi không
• Hình của mỗi slide có chứng minh đúng tiêu đề, không hứa hơn
• Chữ "do / vì / khiến" có khớp mức chắc chắn của phân tích
Rồi chọn:
• "Đồng ý"           → dựng deck
• "Sửa <slide>"      → đổi tiêu đề, thứ tự, hình, điểm nhấn
• Trả lời các dấu ?  → người nhận, hạn khuyến nghị
```

Rồi **dừng thật**: kết thúc lượt. User sửa → sửa `story_text.json`, chạy lại `outline`, trình lại.

### Bước 5 · Build

```bash
python scripts/deck.py build --approve --project <project>
python scripts/deck.py build --approve --project <project> --out reports/<tên>.pptx   # theo quy ước tên trong CLAUDE.md
```

`build` kiểm trước, tự kiểm file ra sau, rồi tự ghi một dòng có ngày vào `## Decisions log` của `<project>/CLAUDE.md`
(không cần ghi tay). **`tự kiểm PASS` là xong: sang bước 6 ngay.**

Dòng `✗ ⚠ ...` (hai khối chữ chồng nhau) thì rút gọn đúng trường được nêu trong `story_text.json` rồi build lại. Bản HTML
đã dựng từ file này thì báo user build lại cả bản HTML để hai bản vẫn trùng chữ.

### Bước 6 · Báo kết quả

```
✅ <project>/reports/<tên>.pptx · <số> slide
   Trả lời:  <title slide 02>
   Chart:    04 line · 05 bridge · 06 dumbbell · ...
```

Kèm ba lưu ý cho người dùng file:

1. **Cài font Montserrat** (Google Fonts, miễn phí, bản static đủ các độ đậm) trên máy mở file. Thiếu font thì PowerPoint
   thay font khác và chữ có thể tràn khung.
2. **Sửa chart:** mỗi chart là một group. Bấm vào group rồi bấm tiếp vào nhãn hay cột cần sửa. Số không tự cập nhật.
3. **Luật sửa ở đâu:** sửa chữ trước khi gửi thì sửa thẳng trong PowerPoint. Đổi số, thứ tự slide, khuyến nghị thì sửa
   `story_text.json` rồi build lại cả hai bản, nếu không HTML, PPTX và `analysis/` sẽ lệch nhau.

User sửa storyline thì thêm vào **`<project>/MEMORY.md` › Lessons** ba dòng `❌ MISSED` · `👤 HUMAN ADDED` · `✅ FIX`. User
không sửa gì thì không ghi.

## Bên trong file PPTX

| Phần | Dựng thế nào |
|---|---|
| Bố cục 11 loại slide (thêm `zones`, `plan` cho deck dự báo; deck ước tính và chấm điểm dùng lại các loại có sẵn) | Toạ độ theo `assets/deck_style.css` của bản HTML (1280×720 px = 13,33×7,5 in) |
| Chữ | Text box Montserrat. `scripts/textfit.py` + `assets/fonts/` đo ngắt dòng để xếp các khối chữ như trình duyệt |
| Chart | `scripts/chart_svg.py` (cùng file với bản HTML) dựng SVG, `build_pptx.py` dịch từng phần tử sang shape |
| Nền slide | `assets/bg_*.jpg` chụp từ CSS của bản HTML, đặt làm background nên không kéo nhầm |
| Màu | Đọc từ khối `:root` của `assets/deck_style.css` |
| Ghi chú người nói | Tiêu đề của từng slide |

## Tra cứu

| Khi nào | Đọc gì |
|---|---|
| Schema từng layout, cover, giới hạn độ dài, tùy chọn chart | `references/story_arc.md` |
| Giọng văn, mức chắc chắn, cách viết số | `references/deck_voice.md` |
| Deck dự báo: mạch 14 slide, layout `zones` / `plan`, chart `fan` `gap` `prep` `capacity` | `references/forecast_arc.md` |
| Deck ước tính: mạch 14 slide, chart `segments` `hist` `compare` `quantile` `buffer` | `references/estimation_arc.md` |
| Deck chấm điểm: mạch 14 slide, chart `lift` `threshold` `profit` `compare` `calllist` | `references/scoring_arc.md` |
