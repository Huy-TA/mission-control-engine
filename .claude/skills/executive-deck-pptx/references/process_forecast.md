# Quy trình Deck dự báo (kpi-forecast)

Phần này tách từ SKILL.md (bản rút gọn). Golden Rules, cách chạy lệnh và mục Output trong SKILL.md vẫn áp dụng.

Đầu vào `<project>/forecast/forecast_results.json` của `kpi-forecast`. Thêm `--source forecast` vào mọi lệnh khi project có
cả `analysis/`. Hai luật thêm: **số nào trong chữ cũng phải có trong `forecast_results.json` hay trên chart** (số lạ là lỗi,
`build` từ chối), và **phần "Nên làm gì?" bị bỏ vì thiếu ô Planning inputs thì không có slide**, phụ lục ghi ô còn thiếu.

| Có gì trong `<project>/reports/` | Làm gì |
|---|---|
| `story_arc_forecast.json` có `"status": "approved"` | Build ngay (lệnh dưới) |
| `story_arc_forecast.json` còn `draft` | Hoàn thiện `story_text_forecast.json`, rồi `outline` |
| Chưa có | `scaffold --source forecast`, viết chữ theo `references/forecast_arc.md`, rồi `outline` |

```bash
python scripts/deck.py scaffold --project <project> --source forecast
python scripts/deck.py outline  --project <project> --source forecast
python scripts/deck.py build --approve --project <project> --source forecast   # → reports/<project>_forecast-deck.pptx
```

Điểm dừng duyệt giống bước 4, dùng khối `⏸ ĐANG CHỜ DUYỆT STORYLINE DỰ BÁO` của skill `executive-deck-html` (kiểm: tiêu
đề trả lời sắp tới ra sao và cần chốt gì, mỗi số dự báo kèm khoảng 10–90, khuyến nghị không nhắm vùng "đã chốt"). Chưa
duyệt thì không build.
