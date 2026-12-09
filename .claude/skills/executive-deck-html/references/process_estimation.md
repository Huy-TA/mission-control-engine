# Quy trình Deck ước tính (value-estimation)

Phần này tách từ SKILL.md (bản rút gọn). Golden Rules, cách chạy lệnh và mục Output trong SKILL.md vẫn áp dụng.

Đầu vào `<project>/estimation/estimation_results.json`: bản chính thức do `value-estimation` ghi sau bước finalize. Không
có file này thì dừng, báo user chạy `value-estimation` đến hết. Golden Rules và hai luật thêm của deck dự báo vẫn áp
dụng: **số nào trong chữ cũng phải có trong `estimation_results.json` hay trên chart** (số lạ là lỗi), **phần "Nên làm
gì?" bị bỏ thì không có slide**, phụ lục ghi tên phần và ô còn thiếu.

Thêm `--source estimation` vào mọi lệnh khi project có kết quả của skill khác.

**E1 · Đọc đầu vào.** `<project>/CLAUDE.md` (người nghe, người chuẩn bị, quyết định đang chờ, Planning inputs), `MEMORY.md`
nếu có. Không đọc `estimation_results.json`: Bảng số in sẵn. Đã có `reports/story_arc_estimation.json` thì chưa duyệt sang
E4, đã duyệt sang E5.

**E2 · Dựng khung.**

```bash
python scripts/deck.py scaffold --project <project> --source estimation
```

Tối đa 14 slide: cover, executive summary 4 trụ, phương pháp 4 câu hỏi, Descriptive (cách đang làm theo tháng, theo nhóm),
Diagnostic (biến ảnh hưởng, nhóm model hay sai), Predictive (model so với mốc, khoảng từng ca), Prescriptive (so với cách
đang làm, mức cam kết cân chi phí, nhóm cần cộng đệm), khuyến nghị, phụ lục. Ghi `reports/story_arc_estimation.json`,
`reports/story_text_estimation.json` và in Bảng số.

**E3 · Viết chữ.** Đọc `references/estimation_arc.md` (mạch truyện, chart, giọng văn ước tính) và
`references/deck_voice.md`. Ghi lại cả `story_text_estimation.json` một lần: thay mọi `TODO`, tiêu đề có số và đúng một
cụm `==nhấn==`, ước tính luôn kèm khoảng 10–90, tách dự đoán giữa với con số nên báo, nói rõ chọn mức cam kết theo mục
tiêu hay theo chi phí, khuyến nghị có bộ phận và hạn.

```bash
python scripts/deck.py outline --project <project> --source estimation
```

**E4 · Duyệt storyline rồi DỪNG ⏸.** Chép bảng storyline mà `outline` in ra, rồi in đúng khối:

```
⏸ ĐANG CHỜ DUYỆT STORYLINE ƯỚC TÍNH

Chưa dựng slide nào. Anh/chị kiểm ba điều:
• Đọc liền các tiêu đề có trả lời: cách đang làm sai bao nhiêu, model sai bao nhiêu, nên báo con số nào
• Mỗi số ước tính đi kèm khoảng 10–90, không viết như số chắc chắn
• Mức cam kết được chọn theo mục tiêu hay theo chi phí, và vì sao
Rồi chọn:
• "Đồng ý"           → dựng deck (thêm "Dựng luôn bản PowerPoint" nếu cần cả .pptx)
• "Sửa <slide>"      → đổi tiêu đề, thứ tự, hình, điểm nhấn
• Trả lời các dấu ?  → người nhận, bộ phận, hạn
```

Rồi **dừng thật**: kết thúc lượt.

**E5 · Build.**

```bash
python scripts/deck.py build --approve --project <project> --source estimation
```

Ra `reports/<project>_estimation-deck.html`. Tự kiểm như bước 5 trong SKILL.md. Bản PowerPoint: skill `executive-deck-pptx` (từ
2.1) dùng lại `story_arc_estimation.json` đã duyệt.

**E6 · Báo kết quả** như bước 6, dòng đầu `✅ <project>/reports/<project>_estimation-deck.html · <số> slide`.

```
<project>/
├── estimation/estimation_results.json   ← chỉ đọc (value-estimation)
└── reports/
    ├── story_text_estimation.json       ← E3 (bạn viết)
    ├── story_arc_estimation.json        ← script dựng và trộn, người duyệt
    └── <project>_estimation-deck.html   ← E5
```
