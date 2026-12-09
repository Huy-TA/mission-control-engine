# story_arc_scoring.json: deck chấm điểm từ risk-scoring

Deck thứ tư của cùng skill, cho kết quả `risk-scoring` (Buổi 9, classification: chấm khả năng xảy ra của từng ca rồi
chọn ca để hành động). Đầu vào `<project>/scoring/scoring_results.json`. Storyline nằm ở `reports/story_arc_scoring.json`,
chữ bạn viết ở `reports/story_text_scoring.json`, deck ra `reports/<project>_scoring-deck.html` (bản PPTX: `.pptx`).
Cách trộn file chữ, cover, action title, giọng văn giống deck phân tích: đọc `story_arc.md` (Cover, Action title, Giới
hạn độ dài) và `deck_voice.md`. Executive summary 4 trụ và khối "Phạm vi và giả định" giống deck dự báo
(`forecast_arc.md`, Schema riêng). File này chỉ ghi phần khác.

Project chỉ có `scoring/` thì script tự nhận. Có thêm `analysis/`, `forecast/` hay `estimation/` thì mọi lệnh cần
`--source scoring`: hỏi user muốn deck nào trước khi chạy. Các deck nằm cạnh nhau trong `reports/`, không ghi đè nhau.

## Cấu trúc deck (tối đa 14 slide)

Pyramid, trả lời trước: Descriptive → Diagnostic → Predictive → Prescriptive → danh sách hành động → khuyến nghị → phụ
lục.

| # | layout | chart | Câu hỏi | Lấy số từ |
|---|---|---|---|---|
| 01 | `cover` | | | số ca vượt ngưỡng, danh sách liên hệ, số ca kỳ vọng xảy ra trong danh sách, lợi nhuận kỳ vọng |
| 02 | `exec_summary` | | câu trả lời + 4 trụ | 4 câu hỏi bên dưới |
| 03 | `framework` | | 4 câu hỏi + "Phạm vi và giả định" | mốc dữ liệu, lớp quan tâm, đoạn kiểm tra, ngưỡng |
| 04 | `insight` | `line` | Chuyện gì đã xảy ra? Tỷ lệ chung | `descriptive.by_period`: tỷ lệ lớp quan tâm theo kỳ |
| 05 | `insight` | `bars` | Chuyện gì đã xảy ra? Theo nhóm | `descriptive.segments.0`: tỷ lệ theo nhóm của biến đầu |
| 06 | `insight` | `gun` | Vì sao? Cột giúp xếp hạng | `diagnostic.importance`: ROC-AUC giảm bao nhiêu khi xáo từng cột |
| 07 | `insight` | `bars` | Sắp tới thế nào? Model so với mốc | `predictive.models` + luật đang dùng + đoán lớp đa số, bẫy accuracy |
| 08 | `insight` | `lift` | Xếp hạng có tách được không | `predictive.lift`: tỷ lệ thật của 10 nhóm theo xác suất |
| 09 | `insight` | `threshold` | Nên làm gì? Chọn ngưỡng | `predictive.threshold`: ngưỡng đã chọn và 2 ngưỡng thay thế |
| 10 | `insight` | `profit` | Lợi nhuận kỳ vọng theo số người liên hệ | `prescriptive.profit` (+ vạch năng lực từ `capacity`) |
| 11 | `insight` | `compare` | So với cách chọn khác | `prescriptive.compare`: luật đang dùng, ngẫu nhiên, gọi tất cả |
| 12 | `insight` | `calllist` | Danh sách liên hệ | `prescriptive.ranking` (cắt theo `capacity` khi có) |
| 13 | `recs` | | ≤5 khuyến nghị, bộ phận, hạn | |
| 14 | `appendix` | | lưu ý mô hình và dữ liệu | model, hiệu chỉnh xác suất, cột bị loại vì rò rỉ, dòng bị bỏ, ô đã sửa, `prescriptive.skipped` |

Slide 07, 08, 09 luôn có: chúng đọc phần Predictive, không cần Planning inputs.

**Phần "Nên làm gì?" thiếu số thì không có slide.** `risk-scoring` xét 4 phần: `ranking` cần Quyết định đang chờ;
`profit`, `capacity`, `compare` cần thêm chi phí liên hệ, chi phí ưu đãi, tỷ lệ giữ được, giá trị một khách (và năng lực
liên hệ cho `capacity`). Phần thiếu ô bị ghi vào `prescriptive.skipped`. `scaffold` không dựng slide cho phần đó và ghi
vào phụ lục: "Bỏ phần <tên>: thiếu <ô> trong Planning inputs". **Không tự dựng lại phần bị bỏ, không ước số thay.**
Không có `capacity` thì danh sách ở slide 12 lấy theo ngưỡng. Không phần nào có số thì deck còn 11 slide (01–09,
khuyến nghị, phụ lục). Thêm phần sau khi user bổ sung Planning inputs: chạy lại `risk-scoring`, rồi `scaffold --force
--source scoring`.

`check` báo lỗi khi phần nào có số trong `scoring_results.json` mà chưa có slide, khi thiếu slide so model với mốc
(`bars` ← `scoring.predictive.models`), slide `lift` hay slide `threshold`, và cảnh báo khi phụ lục chưa nhắc phần bị bỏ.

## Mạch truyện

- **Answer first.** Title slide 02 trả lời "liên hệ ai, bao nhiêu người, được gì" có số: thường là số người trong danh
  sách và lợi nhuận kỳ vọng so với cách đang chọn. Governing thought 2–3 câu: tỷ lệ chung, model xếp hạng tốt đến đâu,
  việc cần làm.
- **4 trụ** `01 · Descriptive` … `04 · Prescriptive` (≤18 ký tự), `role` `good` · `bad` · `act`, `value_label` ≤20 ký
  tự. Số trên trụ do `scaffold` điền.
- **Đo bằng PR-AUC và lift, không bằng accuracy.** Lớp quan tâm hiếm thì đoán toàn lớp đông cũng được accuracy cao. Slide 07
  đặt accuracy của model cạnh accuracy của cách đoán đó.
- **Tách số đo thật và số kỳ vọng.** Slide 09 (ngưỡng) đo trên đoạn kiểm tra, đã biết kết quả thật: viết "lợi nhuận ước
  tính trên đoạn kiểm tra". Slide 10–12 tính trên các ca cần chấm, chưa xảy ra: viết "lợi nhuận kỳ vọng", "kỳ vọng 82,0 ca
  xảy ra".
- **Ngưỡng là quyết định kinh doanh.** Giải thích bằng số ca chọn, precision, recall và lợi nhuận của từng ngưỡng, không
  mặc định 0,5.
- **Năng lực cắt danh sách.** Có năng lực liên hệ thì danh sách theo năng lực, nói rõ khoảng cách với điểm có lời nhất.
- **Lợi nhuận dựa trên giả định Planning inputs** (tỷ lệ giữ được, giá trị khách): ghi vào phụ lục và khuyến nghị đo lại
  sau đợt liên hệ.

## Schema riêng

```jsonc
{ "schema": "deck-2", "input": "scoring", "status": "draft", "file_name": "<project>_scoring-deck", "slides": [...] }
```

`exec_summary` (4 trụ có `label`), `framework` (4 cột + `definitions`), `recs`, `appendix` giống deck dự báo. Không có
`zones` và `plan`. `insight`: `kicker` cột 1 là `Descriptive` / `Diagnostic` / `Predictive` / `Prescriptive` / `Action`,
cột 2 là chủ đề tiếng Anh (`Base rate`, `By group`, `Drivers`, `Model vs baseline`, `Lift`, `Threshold`, `Expected
profit`, `Versus other choices`, `Call list`).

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
| `line` | `scoring.descriptive.by_period` | tỷ lệ lớp quan tâm theo kỳ, % | `last` (số kỳ, mặc định 12), `name`, `highlight` (kỳ) |
| `bars` | `scoring.descriptive.segments.N` | tỷ lệ theo nhóm của biến thứ N, số ca dưới trục | `rename`, `highlight` (tên nhóm) |
| `gun` | `scoring.diagnostic.importance` | ROC-AUC giảm khi xáo từng cột | `top` (mặc định 5), `rename`, `highlight` |
| `bars` | `scoring.predictive.models` | PR-AUC đoạn kiểm tra của từng model, luật đang dùng, đoán lớp đa số; ROC-AUC dưới trục | `rename` |
| `lift` | `scoring.predictive.lift` | tỷ lệ thật của 10 nhóm theo xác suất, vạch tỷ lệ chung, gấp mấy lần, bắt được cộng dồn | |
| `threshold` | `scoring.predictive.threshold` | 3 ngưỡng cạnh nhau: precision, recall, số ca chọn, lợi nhuận ước tính | |
| `profit` | `scoring.prescriptive.profit` | lợi nhuận kỳ vọng cộng dồn theo số người liên hệ, vạch năng lực, điểm đỉnh, gọi tất cả | |
| `compare` | `scoring.prescriptive.compare` | danh sách của model so với luật đang dùng, ngẫu nhiên cùng số người, gọi tất cả: lợi nhuận và số ca kỳ vọng | |
| `calllist` | `scoring.prescriptive.ranking` | bảng các ca xếp đầu: mã, xác suất, nhóm rủi ro, lợi nhuận kỳ vọng | `top` (mặc định 10) |

Mọi số trên chart đọc thẳng từ `scoring_results.json`. Bản PPTX vẽ cùng SVG đó thành shape PowerPoint sửa được (bảng
`calllist` là các ô chữ, không phải bảng PowerPoint). Danh sách đầy đủ nằm ở file chấm điểm `reports/<project>_scoring.csv`
của `risk-scoring`: nhắc ở slide 12, không chép vào deck.

## Kiểm số: chặt như deck dự báo

Deck này chỉ trình bày. **Số nào trong chữ không có trong `scoring_results.json` hay trên chart là lỗi, không phải cảnh
báo**: `outline` FAIL và `build` từ chối. Không cộng, trừ, chia hai số để ra số mới. Cần một con số chưa có thì báo user để
`risk-scoring` tính, không bịa.

Được chấp nhận sẵn vì chỉ là cách viết khác của số trong file: xác suất và tỷ lệ 0–1 viết thành % (và 100% trừ đi), tiền
đồng viết theo nghìn/triệu/tỷ, ngày tháng năm, số viết sẵn trong chữ của skill (Planning inputs, luật đang dùng, tên
nhóm), mã lần chạy, 10 nhóm, 100. Làm tròn theo cách hiển thị (44,3 → 44%) được chấp nhận.

## Giọng văn riêng

| Viết | Không viết |
|---|---|
| khả năng rời mạng 94% | chắc chắn rời mạng |
| lợi nhuận kỳ vọng 23,0 triệu (trên 500 khách cần chấm) | sẽ lời 23 triệu |
| lợi nhuận ước tính 110,9 triệu trên đoạn kiểm tra | lợi nhuận 110,9 triệu |
| PR-AUC 0,709, luật đang dùng 0,392 | model chính xác 78% |
| 10% khách xếp đầu rời 84,2%, gấp 3,24 lần tỷ lệ chung | model bắt được hết khách rời |
| giả định giữ được 30% theo Planning inputs | ưu đãi giữ được 30% khách |
| tenure_months làm ROC-AUC giảm 0,063 khi xáo | khách mới rời vì thời gian dùng ngắn |

Lớp quan tâm gọi theo `positive_text` của file kết quả (vd "khách rời mạng"), không gọi "lớp 1". Tên model và tên cột giữ
nguyên tiếng Anh.
