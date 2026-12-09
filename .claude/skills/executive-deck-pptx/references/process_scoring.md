# Quy trình Deck chấm điểm (risk-scoring)

Phần này tách từ SKILL.md (bản rút gọn). Golden Rules, cách chạy lệnh và mục Output trong SKILL.md vẫn áp dụng.

Đầu vào `<project>/scoring/scoring_results.json` của `risk-scoring`. Thêm `--source scoring` vào mọi lệnh khi project có
kết quả của skill khác. Hai luật thêm như deck dự báo: **số nào trong chữ cũng phải có trong `scoring_results.json` hay
trên chart** (số lạ là lỗi, `build` từ chối), và **phần "Nên làm gì?" bị bỏ vì thiếu ô Planning inputs thì không có
slide**, phụ lục ghi ô còn thiếu.

| Có gì trong `<project>/reports/` | Làm gì |
|---|---|
| `story_arc_scoring.json` có `"status": "approved"` | Build ngay (lệnh dưới) |
| `story_arc_scoring.json` còn `draft` | Hoàn thiện `story_text_scoring.json`, rồi `outline` |
| Chưa có | `scaffold --source scoring`, viết chữ theo `references/scoring_arc.md`, rồi `outline` |

```bash
python scripts/deck.py scaffold --project <project> --source scoring
python scripts/deck.py outline  --project <project> --source scoring
python scripts/deck.py build --approve --project <project> --source scoring   # → reports/<project>_scoring-deck.pptx
```

Điểm dừng duyệt giống bước 4, dùng khối `⏸ ĐANG CHỜ DUYỆT STORYLINE CHẤM ĐIỂM` của skill `executive-deck-html` (kiểm: tiêu
đề trả lời liên hệ ai, bao nhiêu người, được gì so với cách đang chọn; xác suất và lợi nhuận viết là kỳ vọng; ngưỡng và
danh sách khớp năng lực và chi phí). Chưa duyệt thì không build. Bảng danh sách liên hệ ở slide 12 là các ô chữ trong
group chart, sửa được như nhãn chart.
