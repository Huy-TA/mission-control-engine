# story_arc.json: cấu trúc deck, schema, chọn chart

Một file trung gian `<project>/reports/story_arc.json` cho cả hai bản: `executive-deck-html` dựng `.html`,
`executive-deck-pptx` dựng `.pptx`. Bạn viết chữ. Số trên chart do script đọc thẳng từ `analysis/*.json` theo `ref`.

`deck.py scaffold` dựng sẵn `story_arc.json` đầy đủ (chart đã gắn `ref` kèm điểm nhấn, nhãn exhibit, khuyến nghị, lưu ý
dữ liệu) và một file nhỏ `story_text.json` chỉ gồm phần chữ bạn viết, rồi in **Bảng số** (KPI chính và số trên từng chart,
đã định dạng). Bạn viết vào `story_text.json`, khóa là số slide `"01"`, `"02"`...; `deck.py outline` trộn từng slide vào
`story_arc.json`: khóa có trong `story_text.json` thì thay, khóa không có thì giữ, danh sách thì thay cả danh sách. Đổi tùy
chọn chart thì thêm `"chart": {...}` vào slide đó. `deck.py facts` in lại Bảng số. Schema dưới đây là của từng slide.

## Cấu trúc deck (tối đa 18 slide)

| # | layout | kicker | Vai trò |
|---|---|---|---|
| 01 | `cover` | | tên report, câu sub có số, minh họa bên phải (có chuyển động), meta |
| 02 | `exec_summary` | Executive summary · Answer first | câu trả lời + governing thought + 3 trụ |
| 03 | `framework` | Approach · Analysis framework | 3 bước: Phân tích tổng quan → Phân khúc (liệt kê các lát cắt) → Nguyên nhân → Giải pháp |
| 04 | `insight` | Context · What's happening | xu hướng của KPI chính (line) |
| 05–14 | `insight` | Finding 01…10 · <chủ đề tiếng Anh> | mỗi lát cắt, mỗi phát hiện một slide |
| 15 | `diagnosis` | Diagnosis · Root cause | bảng tổng hợp mọi yếu tố (`factors`) + nguyên nhân gốc |
| 16 | `matrix` | Action · Prioritization | ma trận tác động × độ dễ |
| 17 | `recs` | Action · Recommendations | ≤5 khuyến nghị, cột Bộ phận phụ trách riêng + bottom line |
| 18 | `appendix` | Appendix · Data notes | lưu ý dữ liệu, chiều lệch, trace |

**Đủ lát cắt, tối đa 18 slide.** `scaffold` dựng một slide finding cho mỗi lát cắt đã phân tích, theo thứ tự ưu tiên:
1. chiều dẫn dắt của KPI chính và bằng chứng chính của từng section trong `findings.json`,
2. mọi chiều trong `descriptive.segments` chưa có slide (Kênh, Khu vực, Nhóm hàng, Nhà cung cấp...), rồi mỗi file phân
   tích bổ sung trong `analysis/` (vd `returns_review.json`) một slide,
3. cây driver, phép kiểm theo khoảng (`row_pairs`), bằng chứng phụ, KPI thứ hai theo lát cắt.

Quá 10 slide finding thì phần tầng 3 bị bỏ và `scaffold` in tên để bạn gộp vào slide cùng chiều hoặc đưa lên bảng nguyên
nhân gốc. Ít lát cắt thì ít slide hơn, đừng độn. `check` báo lỗi khi một chiều trong `descriptive.segments` hay một file
phân tích bổ sung không có slide finding nào. Số trang và số exhibit script tự đánh.

**Không còn slide Kết luận (`takeaways`).** Bảng yếu tố ở slide nguyên nhân gốc và bottom line ở slide khuyến nghị
đã làm việc đó. `check` báo lỗi nếu story_arc.json cũ còn slide này.

- Kicker tiếng Anh, nội dung tiếng Việt. Chủ đề finding hay gặp: `Segment bridge`, `Driver bridge`, `Concentration`,
  `Before vs after`, `Rule out`, `Range check`, `Trend`, `Return reasons`.
- Ba slide có title cố định, không cụm nhấn, không cần viết `title`: framework "Phương pháp", matrix "Ưu tiên hành
  động", recs "Khuyến nghị".

### Phân tích bổ sung

Một câu hỏi `kpi-driver-analysis` chưa trả lời (vd lý do hàng hoàn từ `Review_Text`) được phép bổ sung bằng **script lưu
trong `<project>/scripts/`**, ghi ra `analysis/<tên>.json`. Script deck tự đọc mọi file trong `analysis/`. File có khóa
`segments` theo đúng dạng `descriptive.segments` (`segments.<chiều>.<chỉ số>` là list `{segment, current, baseline, delta,
delta_pct, rows_current, rows_baseline}`) thì vẽ được bằng `gun` / `dumbbell` với `ref` = `<tên>.segments.<chiều>.<chỉ số>`.
Chỉ số tên kết thúc bằng `_abs` (vd `return_loss_abs`) lấy đơn vị của chỉ số gốc và coi tăng là xấu. Ghi một note ở phụ
lục: script nào, file nào, mẫu bao nhiêu dòng.

## Mạch truyện (Pyramid)

- **Answer first.** Câu trả lời nằm ở title slide 02, trước mọi bằng chứng. Governing thought 2–3 câu có số.
- **3 trụ slide 02 = 3 phát hiện quan trọng nhất.** Mỗi phát hiện có một slide `insight`. Phát hiện thứ 4 vẫn có slide
  riêng nhưng không lên trụ.
- **Slide nguyên nhân gốc tổng hợp đủ mọi yếu tố, không chỉ một.** Bảng `factors` 5–9 dòng: mỗi dòng một yếu tố (chiều
  dẫn dắt, từng lát cắt, cây driver, thời gian, hàng hoàn, nhà cung cấp...), kèm phát hiện có số, mức đổi và kết luận.
  Giả thuyết bị loại gộp thành một dòng cuối "Các yếu tố đã loại". Mọi chiều trong `descriptive.segments` phải được nhắc
  (`check` cảnh báo chiều bị sót). Phần chưa kiểm được ghi "cần xác nhận với <bộ phận>" ở khối nguyên nhân gốc.
- **Ma trận trước bảng khuyến nghị.** Điểm `ease`, `impact` (0–100) là đánh giá của bạn: exhibit ghi "đánh giá định tính".
- **Khuyến nghị MECE, kiểm hai chiều:** phát hiện nào đã lên slide kết luận cũng có hành động đi kèm, hai hành động
  không giải quyết cùng một việc. Mỗi dòng có P1/P2/P3, hạn (`due`), bộ phận (`owner`). Bottom line một câu có số,
  so hai kịch bản (giữ nguyên và làm theo khuyến nghị).

## Action title

`[Chủ thể] + [động từ trung tính] + [con số], [hệ quả].` Tối đa 80 ký tự, một dòng, đúng một cụm `==nhấn==`, có số.

- ✓ "Miền Bắc giảm ==18,40%== doanh thu, chiếm 72,10% mức giảm chung"
- ✓ "Nhóm giao trên 5 ngày có điểm đánh giá thấp hơn ==1,20 điểm=="
- ✗ "Phân tích theo khu vực" (nhãn chủ đề, chưa có kết luận)
- ✗ "Miền Bắc kéo sập doanh thu" (ẩn dụ, không có số)

Cần hơn 80 ký tự thường là slide đang gánh hai luận điểm: tách slide hoặc viết gọn.

## Schema

```jsonc
{
  "schema": "deck-1",
  "status": "draft",                 // "approved" sau khi người dùng duyệt storyline. build từ chối khi chưa approved
  "file_name": "<Tên>_deck",         // tên file ra: reports/<file_name>.html | .pptx
  "source": "Nguồn: <dữ liệu> · <kỳ> so với <kỳ gốc> · <số dòng>",   // in ở chân mọi slide
  "slides": [ /* theo thứ tự trình chiếu */ ]
}
```

Markup trong chữ: `**đậm**` và `==nhấn==` (trong title là cụm nhấn màu, trong đoạn văn là chữ đậm màu xanh).

| layout | Trường |
|---|---|
| `cover` | `brand`, `tag`, `report_name`, `sub`, `panel`, `stats`, `meta[{label, value}]` (≤4) |
| `exec_summary` | `kicker`, `title`, `governing`, `pillars[{role, head, text, value, value_label}]` ×3 |
| `framework` | `kicker`, `columns[{head, text, go}]` ×3. `definitions` không dùng mặc định (người duyệt đã bỏ khối "Mẫu số đã chốt"), định nghĩa nằm ở phụ lục |
| `insight` | `kicker`, `title`, `exhibit`, `chart`, `read{eyebrow, head, stat, body}`, `kpis[{v, l}]` ×2 |
| `diagnosis` | `kicker`, `title`, `factors[{factor, text, value, verdict, verdict_text?}]` 5–9 dòng, `cause{label, text}` |
| `matrix` | `kicker`, `exhibit`, `chart` (kind `matrix`), `read`, `kpis` ×2 |
| `recs` | `kicker`, `rows[{head, text, owner, priority, due}]` ≤5, `bottomline` |
| `appendix` | `kicker`, `title`, `notes[]` (chuỗi, mã N-01… tự đánh), `trace` |

- `role`: `bad` (chip "!", xấu đi) · `good` (chip "✓", tốt) · `act` (chip "→", hành động).
- `exhibit`: "nhãn · đơn vị", script tự thêm "EXHIBIT 0N".
- `read.eyebrow`: tên lăng kính, ngắn. `read.head`: một câu kết luận. `read.stat`: một dòng số, ngắn (in hoa, không xuống
  dòng). `read.body`: ≤460 ký tự, trả lời "So what?". `kpis`: 2 số lớn, `l` ngắn (≤24 ký tự).
- `factors[].verdict`: `main` (Nguyên nhân chính) · `part` (Góp phần) · `offset` (Bù lại) · `watch` (Theo dõi) ·
  `check` (Cần xác nhận) · `out` (Đã loại). `verdict_text` thay nhãn mặc định khi cần giữ mức chắc chắn, vd "Nhiều khả
  năng". `value` là mức đổi ngắn (≤14 ký tự, vd "−53.720 USD", "−4,78 pp").
- `recs.rows`: `head` là câu hành động in đậm, kết thúc bằng dấu chấm, đứng một dòng riêng. `text` là phần tiếp theo,
  viết hoa đầu câu (không mở đầu bằng dấu phẩy). `owner` lên **cột Bộ phận phụ trách** riêng, không viết vào câu. Pill
  ghi `priority · due` (vd "P1 · 14 ngày").
- `appendix.notes`: mỗi note ghi chiều lệch in đậm: `**ước tính cao**`, `**ước tính thấp**`, `**không lệch**`,
  `**độ tin cậy thấp**`, `**cả hai chiều**`. `trace`: chuỗi bước nối bằng →, phần nguồn và bước in đậm.

### Giới hạn độ dài

Các ô dưới đây có khung cố định hoặc không xuống dòng. `check` báo lỗi khi vượt, vì chữ sẽ tràn khung:

| Trường | Tối đa (ký tự) | Trường | Tối đa |
|---|---|---|---|
| title | 80 | `read.body` | 460 |
| `read.stat` | 54 | `exhibit` | 90 |
| `kpis[].v` · `pillars[].value` · `stats[].value` | 9 | `kpis[].l` · `pillars[].value_label` | 28 |
| `panel.badge` | 8 | `panel.badge_right` | 9 |
| `panel.caption` | 22 | `panel.cta` | 22 |
| `panel.rows[].label` | 16 | `panel.rows[].value` | 9 |
| `stats[].label` | 30 | `stats[].note` | 36 |
| `stats[].side` | 2 dòng × 20 | `report_name` | 2 dòng × 26 |
| `sub` | 160 | `meta[].value` | 46 |
| tên mục trên ma trận | 40 | `source` | 110 |
| `factors[].factor` | 34 | `factors[].text` | 110 |
| `factors[].value` | 14 | `rows[].owner` | 28 |

### Cover

- `report_name`: **một cái tên mô tả**, 2 dòng cách bằng `\n`, mỗi dòng ≤26 ký tự, cụm nhấn trong `==...==`, vd
  "Phân tích lý do doanh thu\nQuý 1 2024 ==giảm sút==". Người duyệt đã đổi tên dạng câu hỏi sang tên mô tả: dùng tên
  mô tả làm mặc định.
- `sub`: một câu có số và mẫu số, ≤160 ký tự.
- `tag`: ≤40 ký tự, vd "Revenue Diagnostic · Q3/2025".
- `meta`: Prepared by, Presented to lấy từ `CLAUDE.md` của project hoặc từ người dùng, thiếu thì bỏ, không bịa.
  Reporting period, Compared with lấy từ kỳ trong `analysis/`.
- `panel` (màn hình điện thoại bên phải) và `stats` (2 thẻ số) là minh họa riêng cho case. Chọn cảnh gắn với nhánh bị
  khoanh vùng, số lấy từ deck:

```jsonc
"panel": {"icon": "store", "badge": "LIVE", "badge_right": "Q3/2025", "caption": "Doanh thu theo vùng",
          "rows": [{"label": "Miền Bắc", "value": "−18,40%"}, {"label": "Miền Trung", "value": "−4,10%"},
                   {"label": "Miền Nam", "value": "+2,30%"}],
          "cta": "Doanh thu −6,20%"},
"stats": [{"icon": "package", "label": "Đơn giảm ở Miền Bắc", "value": "412", "note": "đơn, quý 3 so với cùng kỳ"},
          {"label": "Tỷ lệ hủy đơn", "value": "8,10%", "side": "Miền Trung 3,20%\nMiền Nam 2,90%", "note": "quý 3/2025"}]
```

`icon` (bộ Lucide): megaphone, package, shopping-cart, truck, users, wallet, store, trending-down, trending-up,
chart-column, receipt, smartphone, credit-card, map-pin, star, undo-2, percent, clock, building-2, landmark, factory,
user-round, tag, box. `rows` ≤3, nhãn ngắn. `side` ≤2 dòng.

## Chart: chọn theo loại insight

Mỗi chart trỏ vào một khóa trong `analysis/*.json` (`ref`). Script đọc số, định dạng kiểu Việt, vẽ. **Không chép số vào chart.**
Đường dẫn mảng viết như khóa: `diagnostic.isolate.trees.1`.

| Loại insight | `kind` | `ref` |
|---|---|---|
| Xu hướng theo kỳ, so cùng kỳ | `line` | `descriptive.trend.quarterly_yoy.<kpi>` (tăng trưởng) · `descriptive.trend.monthly.<kpi>` (`field`: value, per_day) · `diagnostic.confirm.<kpi>.yoy_growth` |
| Mức thay đổi giữa 2 kỳ tách theo nhóm | `bridge` | `descriptive.segments.<chiều>.<kpi>` |
| Mức thay đổi tách theo nhánh của cây driver | `bridge` | `diagnostic.isolate.trees.<i>` |
| Cùng nhóm, hai kỳ (hoặc nguồn lực và kết quả theo nhóm) | `dumbbell` | `diagnostic.explain.segment_pairs.<i>` · `descriptive.segments.<chiều>.<kpi>` |
| Một chỉ số theo khoảng hoặc theo nhóm, nhấn 1 cột | `bars` | `diagnostic.explain.row_pairs.<i>` · `descriptive.segments.<chiều>.<kpi>` · `descriptive.trend.same_period_history.<kpi>` |
| Mức đổi có dấu theo nhóm, nhấn 1 nhóm | `gun` | `diagnostic.explain.segment_pairs.<i>` · `descriptive.segments.<chiều>.<kpi>` |
| Ưu tiên khuyến nghị | `matrix` | không có, điểm do bạn chấm |

Tránh hai slide liền nhau cùng loại chart khi có lựa chọn khác. Mỗi chart một điểm nhấn (`highlight`).

### Tùy chọn từng loại

| `kind` | Trường |
|---|---|
| `line` | `ref`, `ref2` (đường tham chiếu nét đứt, cùng kỳ), `name`, `name2` (nhãn hai đường), `field`, `last` (số điểm, mặc định 6), `highlight` (nhãn kỳ, mặc định kỳ hiện tại) |
| `bridge` | `highlight` [tên nhóm], `axis_min` (cắt trục, mặc định tự chọn), `order` ("delta" mặc định, "data", hoặc list tên), `rename` {tên gốc: tên hiển thị}, `top` (giữ N nhóm lớn nhất, còn lại gộp "Khác") |
| `dumbbell` | `groups` [{title, items}], `highlight`, `x_name` (tên nguồn lực, vd "chi phí"), `x_none` (nhãn khi nhóm không có nguồn lực), `per_label` (vd "chi phí/đơn"), `right_head`, `rename`, `max` |
| `bars` | `highlight` (khoảng hoặc nhóm), `ref2` + `name2` (dòng phụ thứ hai, vd tỷ lệ của cột y khác), `suffix` (" ngày"), `field`, `max`, `order` ("value") |
| `gun` | `combine` {label, items} (gộp các nhóm bị khoanh vùng thành một cột nhấn), `highlight`, `x_name`, `x_none`, `order`, `rename`. Dùng được trên slide `insight` cho số có dấu (bars không nhận số âm): script tự vẽ khổ cao, kín khung |
| `matrix` | `items` [{id, name, ease, impact, priority, left?}], `y_label` (vd "Tác động lên doanh thu") |

Ghi chú:

- `bridge`: cột đầu là kỳ gốc, cột cuối là kỳ hiện tại, lấy từ `descriptive.overview.<kpi>` hoặc gốc cây. Chỉ số tỷ lệ
  (`pct`) tách theo điểm (rate + mix). Trục cắt thì chart tự ghi "Trục dọc bắt đầu từ …". Tỷ lệ dưới 30% không cắt trục.
- `dumbbell` từ `segment_pairs`: chấm là y (vd số đơn) hai kỳ, dòng dưới tên là x (vd chi phí) hai kỳ, cột phải là chênh y
  và x trên mỗi y.
- `bars` từ `row_pairs`: dòng phụ ghi số dòng của mỗi khoảng, dưới 30 dòng ghi "mẫu nhỏ".
- Tên nhóm trong dữ liệu không dấu thì dùng `rename` để lên slide có dấu.
- Số do script tính từ chart (tổng các nhóm nhấn, tỷ lệ của tổng đó trên mức thay đổi chung) được coi là truy được,
  dùng trong chữ không bị cảnh báo.
