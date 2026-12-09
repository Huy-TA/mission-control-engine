# story_arc_estimation.json: deck ước tính từ value-estimation

Deck thứ ba của cùng skill, cho kết quả `value-estimation` (Buổi 8, regression: ước tính một con số cho từng ca). Đầu vào
`<project>/estimation/estimation_results.json`. Storyline nằm ở `reports/story_arc_estimation.json`, chữ bạn viết ở
`reports/story_text_estimation.json`, deck ra `reports/<project>_estimation-deck.html` (bản PPTX: `.pptx`). Cách trộn file
chữ, cover, action title, giọng văn giống deck phân tích: đọc `story_arc.md` (Cover, Action title, Giới hạn độ dài) và
`deck_voice.md`. Executive summary 4 trụ và khối "Phạm vi và giả định" giống deck dự báo (`forecast_arc.md`, Schema
riêng). File này chỉ ghi phần khác.

Project chỉ có `estimation/` thì script tự nhận. Có thêm `analysis/`, `forecast/` hay `scoring/` thì mọi lệnh cần
`--source estimation`: hỏi user muốn deck nào trước khi chạy. Các deck nằm cạnh nhau trong `reports/`, không ghi đè nhau.

## Cấu trúc deck (tối đa 14 slide)

Pyramid, trả lời trước: Descriptive → Diagnostic → Predictive → Prescriptive → khuyến nghị → phụ lục.

| # | layout | chart | Câu hỏi | Lấy số từ |
|---|---|---|---|---|
| 01 | `cover` | | | dự đoán TB P10 · P50 · P90 của các ca cần chấm, sai số, đúng hẹn khi báo mức cam kết |
| 02 | `exec_summary` | | câu trả lời + 4 trụ | 4 câu hỏi bên dưới |
| 03 | `framework` | | 4 câu hỏi + "Phạm vi và giả định" | mốc dữ liệu, đoạn kiểm tra, mốc so sánh, khoảng 10–90 |
| 04 | `insight` | `line` | Chuyện gì đã xảy ra? Cách đang làm | `descriptive.monthly`: tỷ lệ đúng hẹn của cách đang làm theo tháng |
| 05 | `insight` | `bars` | Chuyện gì đã xảy ra? Theo nhóm | `descriptive.by_group.0`: trung bình theo nhóm của biến đầu |
| 06 | `insight` | `gun` | Vì sao? Biến ảnh hưởng | `diagnostic.importance`: sai số tăng bao nhiêu khi xáo từng cột |
| 07 | `insight` | `segments` | Vì sao? Model yếu ở đâu | `diagnostic.segments`: nhóm gánh phần sai số lớn hơn phần số ca |
| 08 | `insight` | `bars` | Sắp tới thế nào? Model so với mốc | `predictive.models` + `predictive.baselines` |
| 09 | `insight` | `hist` | Khoảng từng ca | `prescriptive.parts.ranges` |
| 10 | `insight` | `compare` | Nên làm gì? So với cách đang làm | `parts.vs_current` + `parts.commitment` |
| 11 | `insight` | `quantile` | Mức cam kết cân chi phí | `parts.cost_balance` |
| 12 | `insight` | `buffer` | Nhóm cần cộng thêm đệm | `parts.segments` |
| 13 | `recs` | | ≤5 khuyến nghị, bộ phận, hạn | |
| 14 | `appendix` | | lưu ý mô hình và dữ liệu | `predictive`, khoảng 10–90, cột bị loại, dòng bị bỏ, cách triển khai, `prescriptive.skipped` |

Dataset không có cột "cách đang làm" (số đang báo, ETA app...) thì slide 04 vẽ trung bình theo tháng (kicker
`History`), cover và trụ 01 dùng trung vị lịch sử.

**Phần "Nên làm gì?" thiếu số thì không có slide.** `value-estimation` bỏ phần nào thiếu ô Planning inputs (mục tiêu đúng
hẹn, chi phí một ca trễ, chi phí báo dư, mức tối đa) và ghi vào `prescriptive.skipped`. `scaffold` không dựng slide cho
phần đó và ghi vào phụ lục: "Bỏ phần <tên>: thiếu <ô> trong Planning inputs". **Không tự dựng lại phần bị bỏ, không ước số
thay.** `vs_current` và `commitment` chung slide 10: còn một trong hai thì còn slide. Không phần nào có số thì deck còn 10
slide (01–08, khuyến nghị, phụ lục). Thêm phần sau khi user bổ sung Planning inputs: chạy lại `value-estimation`, rồi
`scaffold --force --source estimation`.

`check` báo lỗi khi phần nào có số trong `estimation_results.json` mà chưa có slide, khi thiếu slide so model với mốc
(`bars` ← `estimation.predictive.models`), và cảnh báo khi phụ lục chưa nhắc phần bị bỏ. Quá 2 phần bị bỏ thì phụ lục
gộp thành một dòng.

## Mạch truyện

- **Answer first.** Title slide 02 trả lời "nên báo con số nào" có số: thường là tỷ lệ đúng hẹn khi báo mức cam kết so
  với cách đang làm. Governing thought 2–3 câu: cách đang làm sai bao nhiêu, model sai bao nhiêu, việc cần làm trước.
- **4 trụ** `01 · Descriptive` … `04 · Prescriptive` (≤18 ký tự), `role` `good` · `bad` · `act`. Số trên trụ do
  `scaffold` điền, `value_label` ≤20 ký tự.
- **Ước tính luôn đi kèm khoảng.** Viết "dự đoán giữa (P50) 37,0 phút, khoảng 10–90 là 30,2 đến 44,5". Không viết "sẽ giao
  trong", "chắc chắn".
- **Tách hai con số: dự đoán giữa và con số nên báo.** Báo đúng P50 thì khoảng một nửa số ca trễ. Mức cam kết (P85...) là
  P50 cộng đệm: giải thích bằng tỷ lệ đúng hẹn và số báo trung bình, không bằng thuật ngữ phân vị.
- **Hai cách chọn mức cam kết, nói rõ chọn cách nào.** Theo mục tiêu đúng hẹn (`commitment`) và theo chi phí trễ/báo dư
  (`cost_balance`) có thể ra hai mức khác nhau. Đặt cạnh nhau bằng số của file kết quả, khuyến nghị một mức, nói lý do.
- **Nhóm cần cộng đệm** là nhóm vẫn dưới mục tiêu khi báo mức chung: ghi số phút đệm và tỷ lệ đúng hẹn trước/sau.
- **Đoạn kiểm tra là kỳ nào thì nói.** Chỉ một tháng, một mùa thì ghi vào phụ lục và vào khuyến nghị theo dõi.

## Schema riêng

```jsonc
{ "schema": "deck-2", "input": "estimation", "status": "draft", "file_name": "<project>_estimation-deck", "slides": [...] }
```

`exec_summary` (4 trụ có `label`), `framework` (4 cột + `definitions`), `recs`, `appendix` giống deck dự báo. Không có
`zones` và `plan`. `insight`: `kicker` cột 1 là `Descriptive` / `Diagnostic` / `Predictive` / `Prescriptive`, cột 2 là chủ
đề tiếng Anh (`Current method`, `By group`, `Drivers`, `Where the model is weak`, `Model vs baseline`, `Range per case`,
`Versus current method`, `Cost balance`, `Extra buffer`).

### Giới hạn độ dài (thêm vào bảng của `story_arc.md`)

| Trường | Tối đa |
|---|---|
| `pillars[].label` | 18 |
| `pillars[].value_label` | 20 |
| `panel.cta` (cover) | 18 |
| `exhibit` | 80 |

## Chart

| kind | ref | Vẽ gì | Tùy chọn |
|---|---|---|---|
| `line` | `estimation.descriptive.monthly` | tỷ lệ đúng hẹn của cách đang làm theo tháng, % | `field` (`within_current_rate` hoặc `mean`), `name`, `highlight` (kỳ `2026-06`) |
| `bars` | `estimation.descriptive.by_group.N` | trung bình theo nhóm của biến thứ N, số ca dưới trục | `rename`, `highlight` (tên nhóm) |
| `gun` | `estimation.diagnostic.importance` | sai số tăng thêm khi xáo từng cột, % ảnh hưởng dưới tên | `top` (mặc định 5), `rename`, `highlight` |
| `segments` | `estimation.diagnostic.segments` | mỗi nhóm hai thanh: phần số ca và phần sai số, hệ số gấp | `top` (mặc định 5), `rename`, `highlight` (tên nhóm) |
| `bars` | `estimation.predictive.models` | WAPE đoạn kiểm tra của từng model và mốc, MAE dưới trục | `rename` |
| `hist` | `estimation.prescriptive.parts.ranges` | phân bố dự đoán giữa của các ca cần chấm, vạch TB P10 · P50 · P90, độ phủ khoảng | |
| `compare` | `estimation.prescriptive.parts.vs_current` | cách đang làm, model P50, model báo mức cam kết: đúng hẹn, trễ TB, số báo TB | |
| `quantile` | `estimation.prescriptive.parts.cost_balance` | chi phí mỗi ca theo phân vị được báo, mức rẻ nhất, mức theo mục tiêu, mức của cách đang làm | |
| `buffer` | `estimation.prescriptive.parts.segments` | nhóm dưới mục tiêu: đúng hẹn trước (chấm rỗng) và sau khi cộng đệm, vạch mục tiêu | `rename` |

Mọi số trên chart đọc thẳng từ `estimation_results.json`. Bản PPTX vẽ cùng SVG đó thành shape PowerPoint sửa được.

## Kiểm số: chặt như deck dự báo

Deck này chỉ trình bày. **Số nào trong chữ không có trong `estimation_results.json` hay trên chart là lỗi, không phải cảnh
báo**: `outline` FAIL và `build` từ chối. Không cộng, trừ, chia hai số để ra số mới. Cần một con số chưa có thì báo user để
`value-estimation` tính, không bịa.

Được chấp nhận sẵn vì chỉ là cách viết khác của số trong file: tỷ lệ 0–1 viết thành % (0,835 → 83,5%, và 100% trừ đi),
tiền đồng viết theo nghìn/triệu/tỷ, ngày tháng năm trong mọi chuỗi ngày, số viết sẵn trong chữ của skill (Planning inputs,
tên nhóm như `6,1–15,0`), mã lần chạy, P10 · P50 · P90, 100. Làm tròn theo cách hiển thị (83,5 → 83%) được chấp nhận.

## Giọng văn riêng

| Viết | Không viết |
|---|---|
| dự đoán giữa (P50) 37,0 phút, khoảng 10–90 là 30,2 đến 44,5 | sẽ giao trong 37 phút |
| báo P85 thì đúng hẹn 83,5% trên đoạn kiểm tra | đảm bảo đúng hẹn 85% |
| sai số WAPE 12,55%, MAE 4,73 phút | mô hình chính xác 87% |
| ETA hiện tại đúng hẹn 25,5% tháng 6 | ETA hiện tại rất tệ |
| nhóm Mưa to cần cộng thêm 3,3 phút | thời tiết gây trễ (khi chưa kiểm) |
| P82 tốn 8.886 đồng mỗi ca theo chi phí trong Planning inputs | P82 tiết kiệm nhất |

Đơn vị lấy từ `unit` của `estimation_results.json` (phút, đồng...). Viết "đơn", "ca", "khách" theo dataset. Tên model và
tên cột giữ nguyên tiếng Anh.
