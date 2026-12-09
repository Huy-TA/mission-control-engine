# Quy trình Deck chấm điểm (risk-scoring)

Phần này tách từ SKILL.md (bản rút gọn). Golden Rules, cách chạy lệnh và mục Output trong SKILL.md vẫn áp dụng.

Đầu vào `<project>/scoring/scoring_results.json`: bản chính thức do `risk-scoring` ghi sau bước finalize. Không có file này
thì dừng, báo user chạy `risk-scoring` đến hết. Golden Rules và hai luật thêm của deck dự báo vẫn áp dụng: **số nào trong
chữ cũng phải có trong `scoring_results.json` hay trên chart** (số lạ là lỗi), **phần "Nên làm gì?" bị bỏ thì không có
slide**, phụ lục ghi tên phần và ô còn thiếu.

Thêm `--source scoring` vào mọi lệnh khi project có kết quả của skill khác.

**S1 · Đọc đầu vào.** `<project>/CLAUDE.md` (người nghe, người chuẩn bị, quyết định đang chờ, Planning inputs), `MEMORY.md`
nếu có. Không đọc `scoring_results.json`: Bảng số in sẵn. Đã có `reports/story_arc_scoring.json` thì chưa duyệt sang S4,
đã duyệt sang S5.

**S2 · Dựng khung.**

```bash
python scripts/deck.py scaffold --project <project> --source scoring
```

Tối đa 14 slide: cover, executive summary 4 trụ, phương pháp 4 câu hỏi, Descriptive (tỷ lệ theo kỳ, theo nhóm),
Diagnostic (cột giúp xếp hạng), Predictive (model so với mốc, lift 10 nhóm), Prescriptive (chọn ngưỡng, lợi nhuận kỳ
vọng theo số người liên hệ, so với cách chọn khác), danh sách liên hệ, khuyến nghị, phụ lục. Ghi
`reports/story_arc_scoring.json`, `reports/story_text_scoring.json` và in Bảng số.

**S3 · Viết chữ.** Đọc `references/scoring_arc.md` (mạch truyện, chart, giọng văn chấm điểm) và `references/deck_voice.md`.
Ghi lại cả `story_text_scoring.json` một lần: thay mọi `TODO`, tiêu đề có số và đúng một cụm `==nhấn==`, đo bằng PR-AUC
và lift chứ không bằng accuracy, tách "ước tính trên đoạn kiểm tra" với "kỳ vọng trên các ca cần chấm", khuyến nghị có
bộ phận và hạn.

```bash
python scripts/deck.py outline --project <project> --source scoring
```

**S4 · Duyệt storyline rồi DỪNG ⏸.** Chép bảng storyline mà `outline` in ra, rồi in đúng khối:

```
⏸ ĐANG CHỜ DUYỆT STORYLINE CHẤM ĐIỂM

Chưa dựng slide nào. Anh/chị kiểm ba điều:
• Đọc liền các tiêu đề có trả lời: liên hệ ai, bao nhiêu người, được gì so với cách đang chọn
• Xác suất và lợi nhuận viết là kỳ vọng, không viết như chắc chắn xảy ra
• Ngưỡng và số người trong danh sách khớp năng lực và chi phí trong Planning inputs
Rồi chọn:
• "Đồng ý"           → dựng deck (thêm "Dựng luôn bản PowerPoint" nếu cần cả .pptx)
• "Sửa <slide>"      → đổi tiêu đề, thứ tự, hình, điểm nhấn
• Trả lời các dấu ?  → người nhận, bộ phận, hạn
```

Rồi **dừng thật**: kết thúc lượt.

**S5 · Build.**

```bash
python scripts/deck.py build --approve --project <project> --source scoring
```

Ra `reports/<project>_scoring-deck.html`. Tự kiểm như bước 5 trong SKILL.md. Bản PowerPoint: skill `executive-deck-pptx` (từ 2.1)
dùng lại `story_arc_scoring.json` đã duyệt.

**S6 · Báo kết quả** như bước 6, dòng đầu `✅ <project>/reports/<project>_scoring-deck.html · <số> slide`.

```
<project>/
├── scoring/scoring_results.json      ← chỉ đọc (risk-scoring)
└── reports/
    ├── story_text_scoring.json       ← S3 (bạn viết)
    ├── story_arc_scoring.json        ← script dựng và trộn, người duyệt
    └── <project>_scoring-deck.html   ← S5
```
