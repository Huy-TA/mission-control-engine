---
name: executive-deck-html
description: Dựng deck tư vấn HTML 1280×720 từ kết quả kpi-driver-analysis (analysis/), kpi-forecast (forecast_results.json), value-estimation (estimation_results.json) hoặc risk-scoring (scoring_results.json), có điểm dừng duyệt storyline và kiểm số. Dùng khi trình kết quả cho lãnh đạo.
license: CC-BY-4.0
compatibility: Python 3.9+, chỉ thư viện chuẩn để dựng deck. Bước kiểm bố cục cần Playwright + Chromium (không có thì bỏ qua và báo). Không cần mạng.
metadata:
  author: The Future Analyst
  version: "3.3.4"
  course: AIDA Buổi 4, Buổi 7, Buổi 8, Buổi 9
---

# Executive Deck HTML

Biến kết quả của `kpi-driver-analysis` thành **deck tư vấn kể theo Pyramid**: câu trả lời ở slide 02, mỗi lát cắt đã
phân tích một slide có chart, bảng nguyên nhân gốc tổng hợp mọi yếu tố, khuyến nghị có bộ phận, ưu tiên và hạn, phụ lục
giới hạn dữ liệu. Ra một file HTML tự chứa
(font nhúng sẵn, chart SVG nội tuyến), mở bằng trình duyệt là trình chiếu được.

Skill này không phân tích. Số nằm trong `analysis/*.json`, nhận định nằm trong `findings.json`. Script dựng khung deck,
chọn chart, in sẵn số. Bạn chỉ viết phần chữ cho người nghe vào `reports/story_text.json`.

**Deck dự báo (Buổi 7), deck ước tính (Buổi 8), deck chấm điểm (Buổi 9):** project có file kết quả của `kpi-forecast`,
`value-estimation` hay `risk-scoring` thì đọc file quy trình tương ứng trong `references/` (bảng dưới), không theo
Process bên dưới.

| Project có | Deck | Thêm vào mọi lệnh |
|---|---|---|
| chỉ `analysis/findings.json` | deck phân tích (Process bên dưới) | |
| chỉ `forecast/forecast_results.json` | deck dự báo: đọc `references/process_forecast.md` rồi làm theo | |
| chỉ `estimation/estimation_results.json` | deck ước tính: đọc `references/process_estimation.md` rồi làm theo | |
| chỉ `scoring/scoring_results.json` | deck chấm điểm: đọc `references/process_scoring.md` rồi làm theo | |
| từ hai loại trở lên | hỏi user muốn deck nào | `--source analysis` · `forecast` · `estimation` · `scoring` |

Trả lời bằng tiếng Việt (đổi sang tiếng Anh nếu user viết tiếng Anh). Tên cột, tên file, khóa JSON giữ nguyên.

**Chạy gọn:** làm đúng các bước dưới, không thêm bước. Không dò cả workspace, không đọc mã trong `scripts/`, không tự lục
`analysis/*.json` (số đã có trong Bảng số), không liệt kê thư mục hay mở file deck ra soát sau khi build. Mấy file cần
đọc cùng lúc thì gọi Read cho tất cả trong **một** tin nhắn, không đọc từng file một.

## Golden Rules

1. **Không tính lại số.** Chữ chỉ dùng số trong Bảng số, `analysis/` hoặc trên chart. Thiếu số thì quay lại
   `kpi-driver-analysis`, không bịa.
2. **Không nâng mức kết luận.** Câu chữ giữ đúng `certainty` của `findings.json` (`references/deck_voice.md`).
3. **Chưa duyệt storyline thì không build.** `build` từ chối khi chưa duyệt. User đồng ý thì `build --approve`. Ngoại lệ
   duy nhất: user dặn "dựng luôn" ngay trong yêu cầu (bước 4).
4. **Kiểm FAIL thì sửa chữ, không xóa nội dung cho qua.** Câu có chấm phẩy thì tách hai câu, tiêu đề dài thì viết gọn.
5. **Không viết HTML hay CSS tay, không sửa file của `kpi-driver-analysis` trong `analysis/`.** Đổi giao diện thì sửa
   `assets/deck_style.css` (màu chỉ khai ở khối `:root`). Câu hỏi chưa có số (vd lý do hàng hoàn) thì viết script trong
   `<project>/scripts/` ghi ra file mới `analysis/<tên>.json` (xem "Phân tích bổ sung" trong `references/story_arc.md`).
6. **Đủ lát cắt.** Mỗi chiều đã phân tích (Kênh, Khu vực, Nhóm hàng, Nhà cung cấp...) và mỗi file phân tích bổ sung có ít
   nhất một slide finding. Không bỏ lát cắt vì "ít insight": lát cắt bị loại cũng lên slide với kicker `Rule out`.
7. **Slide nguyên nhân gốc tổng hợp mọi yếu tố**, không chỉ một (vd không chỉ ngân sách kênh). Không có slide Kết luận.
8. **Sửa hết dòng `[tiếng Việt]` trước khi trình storyline.** Câu dịch sát, chữ tiếng Anh, viết tắt chưa giải thích: viết
   lại theo mục Tiếng Việt chuẩn trong `references/deck_voice.md`. Thuật ngữ người đọc đã quen thì giữ và thêm vào dòng
   `Thuật ngữ giữ nguyên:` trong `CLAUDE.md` của project, không đổi chữ cho qua kiểm.

## Process

Lệnh chạy từ thư mục skill (`scripts/deck.py`). Đứng ở chỗ khác thì dùng đường dẫn đầy đủ.

### Bước 1 · Đọc đầu vào

Project là thư mục user nêu tên, có `analysis/findings.json`. User không nêu tên thì tìm thư mục có `analysis/` ngay trong
thư mục đang mở. Thiếu `findings.json` thì dừng, báo user chạy `kpi-driver-analysis` đến hết bước 5.

**Đã có `reports/story_arc.json`** (vd skill `executive-deck-pptx` đã chạy): không dựng lại. Chưa duyệt thì sang bước 4,
đã duyệt (`"status": "approved"`) thì sang bước 5.

Chưa có thì chạy ngay bước 2, chưa cần đọc gì.

### Bước 2 · Dựng khung

```bash
python scripts/deck.py scaffold --project <project> --photos
```

Deck tối đa 18 slide: cover, executive summary, phương pháp, context, tối đa 10 slide finding (một cho mỗi lát cắt),
nguyên nhân gốc, ma trận, khuyến nghị, phụ lục. Không có bản gọn, không có slide Kết luận. Ít lát cắt thì ít slide hơn,
không độn. `scaffold` in `!` khi phải bỏ bớt lát cắt (quá 10) hoặc bảng yếu tố quá 9 dòng: gộp theo hướng dẫn trong dòng đó.

**`--photos` (bản 3.3, chỉ deck phân tích, bộ ảnh case TechWorld):** bìa ảnh tràn cả slide, ảnh nền ở hộp thông điệp
chính, dải ảnh đầu cột phương pháp, ảnh nền khối bottom line, ảnh chìm góc phải mọi slide. Không thêm slide, số slide giữ
như storyline. Bìa không có mock điện thoại và hai thẻ số. Chart bridge bắt đầu trục từ 0. Project đã dựng khung trước
đó: `deck.py photos --project <project>`. User không muốn ảnh: `deck.py photos --project <project> --off`.

Script ghi hai file và in **Bảng số**:

- `reports/story_arc.json`: khung đầy đủ. Chart đã gắn khóa JSON, điểm nhấn, nhóm, nhãn exhibit, khuyến nghị, lưu ý dữ
  liệu, trace đã điền sẵn. **Không cần mở file này.**
- `reports/story_text.json`: riêng phần chữ bạn viết, chỗ thiếu ghi `TODO`, chữ nháp lấy từ findings.
- Bảng số: mọi KPI chính và số trên từng chart, đã định dạng kiểu Việt. Viết chữ từ bảng này.

Rồi đọc **song song, trong một tin nhắn**, sáu file: `<project>/CLAUDE.md` (người nghe, quyết định cần ra, người chuẩn
bị, quy ước tên file), `<project>/MEMORY.md` nếu có (Lessons của lần dựng trước), `analysis/findings.json`,
`reports/story_text.json`, `references/deck_voice.md`, `references/story_arc.md`.

### Bước 3 · Viết chữ

Đọc xong là **ghi lại cả `story_text.json` một lần** bằng Write. Viết thẳng vào file: không soạn trước chữ của cả deck
trong phần suy nghĩ rồi mới chép ra, vì Bảng số và chữ nháp đã đủ để viết. Nghĩ ngắn về mạch truyện (câu trả lời ở slide
02, tiêu đề các slide finding), rồi viết.

- Thay mọi `TODO`, viết lại chữ nháp. Tiêu đề là câu kết luận có số, ≤80 ký tự, đúng một cụm `==nhấn==`.
- Câu nhân quả ("do", "vì", "khiến", "là nguyên nhân") chỉ dùng khi `findings.json` ghi mức chắc chắn đủ. Không thì viết
  "cùng lúc với", "đi kèm" (`references/deck_voice.md`). Viết đúng từ đầu thì `outline` không cảnh báo.
- Minh họa cover (`panel`, `stats`): cảnh gắn với nhánh bị khoanh vùng, số lấy từ Bảng số. Chạy `--photos` thì bìa
  không có hai khối này, `story_text.json` cũng không có: bỏ qua, không thêm vào.
- `report_name` là tên mô tả, không phải câu hỏi (vd "Phân tích lý do doanh thu\nQuý 1 2024 ==giảm sút==").
- `meta` của cover: Prepared by, Presented to lấy từ `CLAUDE.md`. Thiếu thì ghi `?` để hỏi ở bước 4, không bịa. User
  không trả lời thì xóa dòng meta đó.
- Phương pháp (slide 03): ba cột Phân tích tổng quan → Phân khúc (liệt kê đúng các lát cắt đã phân tích) → Nguyên nhân →
  Giải pháp. Không dùng khối định nghĩa, định nghĩa metric nằm ở phụ lục.
- Mỗi slide finding: kicker theo vai trò (`Segment bridge`, `Concentration`, `Rule out`, `Return reasons`...), tiêu đề
  là kết luận của lát cắt đó.
- Bảng `factors` của slide nguyên nhân gốc: 5–9 dòng, mỗi dòng một yếu tố kèm phát hiện có số, mức đổi, `verdict`. Đủ
  mọi lát cắt, giả thuyết bị loại gộp thành dòng cuối "Các yếu tố đã loại".
- Khuyến nghị: `head` là câu hành động, `text` viết hoa đầu câu, `owner` lên cột Bộ phận riêng. Sau khi thêm lát cắt
  mới thì rà lại ma trận và khuyến nghị: lát cắt nào đã lên bảng yếu tố với `main` / `part` / `check` thì có khuyến
  nghị đi kèm, ưu tiên đổi theo bằng chứng mới.
- `recs.rows[].due`: `findings.json` không có hạn thì đề xuất hạn để hỏi ở bước 4.
- Muốn đổi tùy chọn chart (điểm nhấn, tên có dấu, thứ tự) thì thêm `"chart": {...}` vào slide đó trong `story_text.json`,
  tùy chọn xem bảng Chart trong `story_arc.md`.

```bash
python scripts/deck.py outline --project <project>
```

`outline` trộn `story_text.json` vào `story_arc.json`, kiểm chữ và số, rồi in storyline.

- `PASS`, không có dòng `!` nào phải sửa: sang bước 4 ngay.
- `FAIL`, hoặc có dòng `[tiếng Việt]`, câu nhân quả, cùng loại chart với slide liền trước (đổi `"chart": {"kind": ...}`
  nếu bảng Chart trong `story_arc.md` có loại khác): sửa trong `story_text.json` (số slide khớp khóa `"01"`, `"02"`...).
  Gửi **mọi** Edit trong một tin nhắn, rồi chạy lại `outline` **một lần**. Không chạy thêm `outline` chỉ để lọc dòng
  (grep, tail).
- Cảnh báo "số không tìm thấy" là số tự tính: kiểm lại phép tính trong đầu, đúng thì giữ, không sửa.

### Bước 4 · Duyệt storyline rồi DỪNG ⏸

**User dặn dựng luôn** ngay trong yêu cầu ("dựng luôn", "không cần duyệt", "build thẳng"): không dừng. `outline` PASS thì
chạy bước 5 trong cùng lượt. Dấu `?` ở meta thì xóa dòng meta đó, hạn khuyến nghị giữ bản đề xuất. Báo kết quả bước 6 kèm
bảng storyline để user đọc sau. Không có lời dặn đó thì làm như dưới.

Chép bảng storyline mà `outline` in ra cho user (tiêu đề và hình từng slide, khuyến nghị kèm bộ phận và hạn, meta cover),
rồi in đúng khối:

```
⏸ ĐANG CHỜ DUYỆT STORYLINE

Chưa dựng slide nào. Anh/chị kiểm ba điều:
• Đọc liền các tiêu đề có ra câu chuyện trả lời câu hỏi không
• Hình của mỗi slide có chứng minh đúng tiêu đề, không hứa hơn
• Chữ "do / vì / khiến" có khớp mức chắc chắn của phân tích
Rồi chọn:
• "Đồng ý"           → dựng deck (thêm "Dựng luôn bản PowerPoint" nếu cần cả .pptx)
• "Sửa <slide>"      → đổi tiêu đề, thứ tự, hình, điểm nhấn
• Trả lời các dấu ?  → người nhận, hạn khuyến nghị
```

Rồi **dừng thật**: kết thúc lượt. User sửa → sửa `story_text.json`, chạy lại `outline`, trình lại.

### Bước 5 · Build

User đồng ý (có trả lời dấu `?` thì điền vào `story_text.json` trước):

```bash
python scripts/deck.py build --approve --project <project>
python scripts/deck.py build --approve --project <project> --out reports/<tên>.html   # theo quy ước tên trong CLAUDE.md
```

Script đánh dấu đã duyệt, kiểm lại, dựng `reports/<file_name>.html`, tự kiểm file ra, rồi tự ghi một dòng có ngày vào
`## Decisions log` của `<project>/CLAUDE.md` (không cần ghi tay). Bước tự kiểm render từng slide
bằng Chromium và báo **chữ chồng chữ, chữ đè lên khung khác, chữ bị cắt, chữ tràn ra ngoài slide** theo số slide.
**`tự kiểm PASS` là xong: sang bước 6 ngay.** Lỗi bố cục thì rút gọn chữ ở đúng slide được nêu (không xóa ý), rồi build
lại. Máy không có Playwright thì script in "bỏ qua kiểm bố cục": báo user mở deck kiểm bằng mắt.

User muốn cả bản PowerPoint và skill `executive-deck-pptx` có cài: gọi skill đó ngay, trong cùng lượt. Nó dùng lại
`story_arc.json` đã duyệt. Cần `executive-deck-pptx` từ 2.0 (bản 1.1 chưa có bảng `factors`, cột Bộ phận, deck dự báo),
từ 2.1 cho deck ước tính và deck chấm điểm.

### Bước 6 · Báo kết quả

```
✅ <project>/reports/<tên>.html · <số> slide
   Trả lời:  <title slide 02>
   Chart:    04 line · 05 bridge · 06 dumbbell · ...
   Trình chiếu: ← → hoặc Space đổi slide · F toàn màn hình · ?slide=N mở thẳng slide N · Ctrl+P ra PDF 1280×720
```

**Luật sửa ở đâu:** sửa chữ trước khi gửi thì sửa được ngay trong file. Đổi số, đổi thứ tự slide, đổi khuyến nghị thì sửa
`story_text.json` rồi build lại cả hai bản, nếu không HTML, PPTX và `analysis/` sẽ lệch nhau.

User đã sửa storyline (tiêu đề, người nghe, câu nhân quả bị hạ mức) thì thêm vào **`<project>/MEMORY.md` › Lessons** ba
dòng `❌ MISSED` · `👤 HUMAN ADDED` · `✅ FIX`. User không sửa gì thì không ghi.

## Output

```
<project>/
├── analysis/             ← chỉ đọc (file bổ sung analysis/<tên>.json do script trong scripts/ ghi)
├── scripts/              ← script phân tích bổ sung, nếu có
└── reports/
    ├── story_text.json   ← bước 3 (bạn viết)
    ├── story_arc.json    ← script dựng và trộn, người duyệt
    └── <tên>.html        ← bước 5
```

## Tra cứu

| Khi nào | Đọc gì |
|---|---|
| Schema từng layout, cover, giới hạn độ dài, tùy chọn chart | `references/story_arc.md` |
| Giọng văn, mức chắc chắn, cách viết số | `references/deck_voice.md` |
| Đổi màu, font, bố cục | `assets/deck_style.css` (deck dự báo, ước tính, chấm điểm thêm `assets/deck_style_forecast.css`) |
| Deck dự báo: mạch 14 slide, layout `zones` / `plan`, chart `fan` `gap` `prep` `capacity` | `references/forecast_arc.md` |
| Deck ước tính: mạch 14 slide, chart `segments` `hist` `compare` `quantile` `buffer` | `references/estimation_arc.md` |
| Deck chấm điểm: mạch 14 slide, chart `lift` `threshold` `profit` `compare` `calllist` | `references/scoring_arc.md` |
