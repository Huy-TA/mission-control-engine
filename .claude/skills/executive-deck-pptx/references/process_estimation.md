# Quy trình Deck ước tính (value-estimation)

Phần này tách từ SKILL.md (bản rút gọn). Golden Rules, cách chạy lệnh và mục Output trong SKILL.md vẫn áp dụng.

Đầu vào `<project>/estimation/estimation_results.json` của `value-estimation`. Thêm `--source estimation` vào mọi lệnh khi
project có kết quả của skill khác. Hai luật thêm như deck dự báo: **số nào trong chữ cũng phải có trong
`estimation_results.json` hay trên chart** (số lạ là lỗi, `build` từ chối), và **phần "Nên làm gì?" bị bỏ vì thiếu ô
Planning inputs thì không có slide**, phụ lục ghi ô còn thiếu.

| Có gì trong `<project>/reports/` | Làm gì |
|---|---|
| `story_arc_estimation.json` có `"status": "approved"` | Build ngay (lệnh dưới) |
| `story_arc_estimation.json` còn `draft` | Hoàn thiện `story_text_estimation.json`, rồi `outline` |
| Chưa có | `scaffold --source estimation`, viết chữ theo `references/estimation_arc.md`, rồi `outline` |

```bash
python scripts/deck.py scaffold --project <project> --source estimation
python scripts/deck.py outline  --project <project> --source estimation
python scripts/deck.py build --approve --project <project> --source estimation   # → reports/<project>_estimation-deck.pptx
```

Điểm dừng duyệt giống bước 4, dùng khối `⏸ ĐANG CHỜ DUYỆT STORYLINE ƯỚC TÍNH` của skill `executive-deck-html` (kiểm: tiêu
đề trả lời cách đang làm sai bao nhiêu, model sai bao nhiêu, nên báo con số nào; mỗi số ước tính kèm khoảng 10–90; mức cam
kết chọn theo mục tiêu hay theo chi phí). Chưa duyệt thì không build.
