# Bố cục report và nguồn dữ liệu của từng khối

Report là một trang cuộn dài, theme aida-aqua, dựng lại đúng bản thiết kế đã duyệt
(`b03/report-redesign/review.html`). `build_report.py` lấy chữ từ `findings.json`, số từ `descriptive.json` và
`diagnostic.json`, nhãn và đơn vị từ `framing.json` và `descriptive.meta`. Không có code riêng cho một case.

## Thứ tự section

Bản chuẩn là `b03/report-redesign/review.html` (dựng bằng `build_review.py`). Mỗi section có đúng các khối và mẫu câu
của bản đó, sinh từ dữ liệu. Test `test_composition_matches_review` và `test_review_wording_patterns` ghim điều này.
Số đếm nhỏ viết bằng chữ như bản chuẩn (ba phát hiện, Năm khuyến nghị).

| # | id | Eyebrow | Khối và mẫu câu | Nguồn |
|---|---|---|---|---|
| Hero | `top` | `findings.subtitle` | H1 hai dòng, câu trả lời (số đỏ khi xấu, xanh khi tốt) + "Report trả lời giảm bao nhiêu, ở đâu và vì sao." Mục lục: "Trả lời và ba phát hiện", "Kết quả Q1", "Năm khuyến nghị" | `findings`, `framing.periods` |
| 1 | `tom-tat` | Executive summary | h2 "Q1-2024 là quý giảm đầu tiên sau bốn quý tăng trưởng" khi `quarterly_yoy` của KPI đầu cho thấy quý hiện tại giảm sau ít nhất hai quý tăng, không thì câu tổng hợp KPI · thẻ trả lời · `grid3` thẻ phát hiện (`sections[].card`, không có thì `title` và câu đầu của `implication`) · bối cảnh (`context.scope`, `context.comparison`, `framing.question`, `framing.decision`) | `findings`, `trend.quarterly_yoy` |
| 2 | `ket-qua` | Descriptive · Xu hướng | h2 "<KPI 1> giảm X%, <nhánh cùng chiều của cây tích> giảm Y% so với cùng kỳ", lead "<nhánh ngược chiều> tăng Z%, nhưng không bù được mức giảm <nhánh cùng chiều>" · 5 ô KPI (kpis, rồi nhánh cây tích quy về chỉ số gốc: số đơn mỗi ngày thành số đơn) · `grid2`: tab KPI cộng được đầu tiên (theo tháng mỗi ngày, chỉ tô tháng đổi theo chiều xấu) và tab mỗi KPI % (cùng kỳ các năm) + thẻ "Điểm chính": Thời điểm, Lượng và giá, KPI % | `overview`, `trend`, `confirm.<kpi>.yoy_growth`, `isolate.trees` |
| 3 | `xac-nhan` | Diagnostic · Xác nhận | h2 "Mức giảm là thật: tăng trưởng theo quý đổi từ +a% xuống b%" (a = quý tăng ít nhất trong bốn quý trước) · `grid2`: hình tăng trưởng theo quý (tô quý hiện tại và các quý sau) + "Ba phép kiểm": Số ngày, Mùa vụ, Biên độ ("Q2-2024 tiếp tục giảm x%. Mức giảm là mức nền mới…") | `trend.quarterly_yoy`, `confirm` |
| 4 | `co-lap` | Descriptive · Phân khúc | h2 "<nhóm LÀ> giảm S, gấp R lần mức giảm chung", lead "Mức giảm chung là T. Ba kênh giảm nhiều hơn mức đó vì <nhóm ngược chiều ≥ 10%> cùng tăng." · `grid2`: tab theo chiều + thẻ "Bốn ô giảm nhiều nhất, <chiều B> × <chiều dẫn dắt>" từ `segments_2d_by_pair`, câu cuối "Theo một chiều… Theo hai chiều…" | `segments`, `segments_2d_by_pair`, `isolate.by_kpi` |
| 5+ | `sections[i].id` | Diagnostic · Giải thích `<label>` | `pairs`: 3 ô số (tổng x, y giảm ở các nhóm bị cắt, x trên mỗi y của nhóm đầu) + bảng nhóm · x · y · x mỗi y (không có hình) · một hình: `grid2` hình + thẻ `points_title` / `points` (không có thì thẻ Giải thích) · hai hình: `grid2 even` · bảng giả thuyết (chip = `verdict_text` nếu có) · ghi chú "Giới hạn của kết luận" (`note-a3`, chữ = implication) khi KPI trong dải dao động, thiếu dữ liệu, mức chắc chắn từ Khả năng ngang nhau trở xuống, hoặc Nhiều khả năng và có giả thuyết, không thì "Hàm ý" (`note-a1`, insight + implication) | `findings.sections[i]`, `evidence[].ref` |
| áp chót | `khuyen-nghi` | Hành động | h2 "Năm khuyến nghị, ưu tiên <khuyến nghị P1 đầu, tới dấu phẩy>" · bảng #, khuyến nghị + bằng chứng (dòng phụ: phụ trách, theo dõi), chip ưu tiên · hộp "Kết luận" = `conclusion` | `recommendations`, `conclusion` |
| cuối | `du-lieu` | Appendix | h2 "Năm giới hạn dữ liệu và chiều lệch của từng giới hạn" · bảng N-01 · dòng trace · colophon | `data_notes` |

Thiếu dữ liệu cho một mẫu câu (không có `quarterly_yoy`, không có cây tích, chiều không có nhóm LÀ) thì renderer
dùng câu dự phòng ngắn hơn, không bịa số. Không hiện trong HTML: câu hỏi còn mở, bảng LÀ / KHÔNG LÀ, xử lý cờ, độ
nhạy, số dạng chữ, summary stats (vẫn có ở `reports/<project>_analysis.md`).

## View: dữ liệu nào vẽ thành hình nào

| `view` | `ref` mong đợi | Hình | Tô màu |
|---|---|---|---|
| `diverge` | `descriptive.segments.<chiều>.<kpi>` | thanh hai phía quanh 0 theo `delta` (`delta_pts` với chỉ số %), xếp theo chiều thay đổi của tổng | nhóm LÀ của chiều đó (đỏ khi giảm, xanh khi tăng). Chiều không có nhóm LÀ: không tô |
| `bars` | danh sách có `label` / `segment` / `item` / `bin` và `value` / `delta` / `y_mean`, hoặc dict số | cột | cột có giá trị tuyệt đối lớn nhất |
| `trend` | `descriptive.trend.monthly.<kpi>` hoặc `weekly` | cột theo thời gian (24 tháng hoặc 26 tuần gần nhất), dùng `per_day` khi có | các cột thuộc kỳ hiện tại, đỏ khi KPI giảm |
| `history` | `descriptive.trend.same_period_history.<kpi>` | cột cùng kỳ các năm | kỳ hiện tại (đỏ khi KPI giảm), kỳ so sánh màu nhạt |
| `control` | `diagnostic.confirm.<kpi>` | đường theo tuần trên dải ±2σ, đường nét đứt là bình quân | điểm ngoài dải tô đỏ và ghi số |
| `tree` | `diagnostic.isolate.trees.<i>` | `op: sum`: cầu từ kỳ so sánh qua từng nhánh tới kỳ hiện tại. `op: product`: thanh hai phía theo `contribution_share` | nhánh giảm đỏ, nhánh tăng xanh nhạt |
| `table` | `descriptive.segments.<chiều>.<kpi>` | bảng: nhóm, hai kỳ, thay đổi, % thay đổi, đóng góp | |
| `bins` | `diagnostic.explain.row_pairs.<i>` | cột theo khoảng (nhãn 0–2). Tiêu đề tự sinh khi `caption` là một câu, câu đó thành chú thích | cột cực trị, chỉ khi hệ số r từ 0,3 trở lên (giá trị tuyệt đối) |
| `pairs` | `diagnostic.explain.segment_pairs.<i>` | bảng x, y, x trên mỗi y (kỳ so sánh → kỳ hiện tại) | nhóm giảm cả x và y |
| `pareto` | `descriptive.pareto.<cột>.<kpi>` | thanh ngang 10 nhóm đầu, chữ bên phải: tỷ trọng và lũy kế | các nhóm tới mốc 80% |
| view lạ | bất kỳ | bảng thường (danh sách dict, hoặc khóa và giá trị) | |

Ref không tồn tại: thẻ ghi "Không tìm thấy dữ liệu cho ref ...". View hỏng giữa chừng vì dữ liệu lệch hợp
đồng: thành bảng thường. Trang không bao giờ dừng vì một bằng chứng.

Trục dọc của cầu bắt đầu từ 0, trừ khi mọi mức cùng dương và chênh lệch nhỏ hơn 30% mức cao nhất. Khi đó trục
cắt và chú thích ghi "Trục dọc bắt đầu từ ...".

## Định dạng số

| Đơn vị (`unit`) | Giá trị | Thay đổi |
|---|---|---|
| `currency`, `number` | 257.670 · 694,5 · 4,71 | −5,9% |
| `count` | 371 · 4,08 | −12,5% |
| `pct` | 30,98% | −1,14 điểm |
| `score`, `ratio` | 4,31 | +1,5% |
| `days` | 3,9 | |

Trong một bảng hay một hình, cả dãy dùng chung số chữ số thập phân, chọn theo giá trị lớn nhất (hàm `scaled`).
Tiền không có ký hiệu. Ngày dạng 01/01/2024, tháng dạng T1/24 trên trục và 01/2024 trong câu.

## Thiết kế: luật cứng

- **Không sọc màu một cạnh.** Không `border-left` / `border-right` có màu nhấn hoặc dày hơn 1px trên thẻ, ô,
  ghi chú, dòng bảng. Hộp = viền 1px đủ bốn cạnh + nền wash. Đường chia cột 1px màu `--hair` được phép.
  `validate_report.py` chặn.
- Màu chỉ lấy từ token trong `:root` của `assets/shell.html`: a1 teal `#0E7490`, a2 amber `#A86A12`, a3 đỏ
  `#C0392B`, paper `#FAF8F2`.
- SVG không có mã màu và không có `style=`. Mọi nét và chữ dùng class: `c-bar`, `c-hi`, `c-neg`, `c-pos`,
  `c-ref`, `c-band`, `c-mean`, `c-line`, `c-dot`, `c-dot-out`, `c-tick`, `c-val`, `c-val-hi`, `c-val-neg`,
  `c-axis`, `c-band-t`, `c-base`, `c-zero`, `c-link`.
- Một file HTML tự chứa. Ngoại lệ duy nhất là Google Fonts (Be Vietnam Pro, JetBrains Mono). Icon là SVG Lucide
  nội tuyến trong script của shell.
- Shell chỉ có theme sáng (`color-scheme: light`), giống bản thiết kế.
- Nhãn trong `fig-meta` và `label` in hoa bằng CSS, nên tránh ký tự Hy Lạp ở đó (σ thành Σ). Viết "dải dao
  động".

## Đổi một thứ

| Muốn đổi | Sửa ở |
|---|---|
| Màu, font, khoảng cách, dạng thẻ | `assets/shell.html` (CSS). Giữ token và class, không thêm sọc một cạnh |
| Thứ tự hoặc nội dung một section cố định | hàm `sec_summary`, `sec_results`, `sec_confirm`, `sec_isolate`, `sec_recs`, `sec_data` trong `build_report.py` |
| Cách vẽ một `view` | hàm `view_<tên>` và bảng `VIEWS` trong `build_report.py` |
| Thêm `view` mới | thêm hàm `view_<tên>(c, data, ref)` trả về `(svg hoặc html, meta, caption)`, đăng ký trong `VIEWS`, thêm vào `analysis_files.md` của `kpi-driver-analysis`, viết test |
| Nhãn chip | các dict `CERT`, `HYP`, `BIAS`, `CONFIRM`, `FLAG_ACTION` |
| Mẫu câu renderer tự viết | bảng ở `business-report-voice.md` mục 7 |

Sau mỗi lần sửa: chạy test, build lại, validate, chụp màn hình so với bản thiết kế.
