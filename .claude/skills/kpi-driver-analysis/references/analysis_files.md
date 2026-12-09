# Các file trong `analysis/`

Bốn file nối skill này với bước sau (`analysis-report-html`, `executive-insight-deck`). Bước sau chỉ đọc,
không tính lại. Đổi tên trường ở đây là làm gãy bước sau.

| File | Ai viết | Khi nào |
|---|---|---|
| `context.json` | engine (`context`) | Bước 1 |
| `framing.json` | engine viết nháp (`frame`), Claude sửa, người duyệt | Bước 2 |
| `descriptive.json` | engine (`describe`) | Bước 3 |
| `diagnostic.json` | engine (`diagnose`) | Bước 4 |
| `findings.json` | Claude viết, engine kiểm (`check`) | Bước 5 |

---

## 1. `framing.json`

```json
{
  "version": "1",
  "status": "draft",
  "question": "Doanh thu thuần kỳ này thay đổi bao nhiêu so với cùng kỳ, ở nhóm nào, và vì sao",
  "decision": "Quyết định đang chờ kết quả này",
  "source": "data/cleaned/cleaned_<tên>.csv",
  "fingerprint": "<engine điền>",
  "date_column": "<cột ngày>",
  "periods": {
    "current":  {"label": "Q1-2025", "start": "2025-01-01", "end": "2025-03-31"},
    "baseline": {"label": "Q1-2024", "start": "2024-01-01", "end": "2024-03-31"},
    "comparison": "yoy"
  },
  "flag_policy": [
    {"code": "DUP_KEY", "action": "exclude", "reason": "khóa lặp, đếm hai lần"},
    {"code": "IMPUTED", "action": "separate", "reason": "giá trị điền vào làm phẳng dao động"},
    {"code": "OUTLIER", "action": "include", "reason": "đơn lớn là đơn thật"}
  ],
  "default_flag_action": "include",
  "metrics": [ ... ],
  "kpis": ["net_revenue", "margin"],
  "trees": [ ... ],
  "column_labels": {"<cột>": "<tên tiếng Việt trong báo cáo>"},
  "dimensions": ["<chiều 1>", "<chiều 2>"],
  "stats_columns": ["<cột số>"],
  "pareto_columns": ["<cột nhiều giá trị, vd sản phẩm, khách hàng>"],
  "funnel": null,
  "explain": {"row_pairs": [], "bins": {}, "segment_pairs": []},
  "hypotheses": []
}
```

### `status`

`draft` → Claude đang soạn. `approved` → người đã duyệt bảng framing. `describe` và `diagnose` từ chối
chạy khi chưa `approved`, hoặc khi file cleaned đã đổi so với `fingerprint`.

### `periods.comparison`

| Giá trị | Nghĩa | Khi nào |
|---|---|---|
| `yoy` | cùng kỳ năm trước | Mặc định khi dữ liệu có mùa vụ và đủ hơn một năm |
| `pop` | kỳ liền trước | Dữ liệu ngắn hơn một năm. Engine nhắc kiểm mùa vụ |

Kỳ dài ngắn khác nhau (tháng 2 với tháng 3, quý có 90 với 91 ngày): engine tự tính thêm mức thay đổi
**theo ngày** cho mọi chỉ số cộng được.

### `flag_policy`

`code` là họ mã (`OUTLIER`, khớp mọi `OUTLIER:<cột>`) hoặc mã đầy đủ (`OUTLIER:Sales`).

| `action` | Dòng có mã | Dùng khi |
|---|---|---|
| `include` | tính như mọi dòng | Mã chỉ là ghi chú (`MISSING`, `OUTLIER` của đơn thật) |
| `exclude` | bỏ khỏi mọi phép tính | Dòng sai chắc chắn (`DUP_KEY`, `FUTURE`, `INVALID_DATE`) |
| `separate` | vẫn tính, và engine tính lại KPI khi bỏ chúng ra (`descriptive.sensitivity`) | Chưa chắc: `IMPUTED`, `NEGATIVE`, tag nghiệp vụ |

`separate` trả lời câu "bỏ nhóm này ra thì kết luận có đổi không". Kết luận đổi → ghi vào `data_notes`.

### `metrics`

Mỗi chỉ số có `id` (chữ thường, gạch dưới), `label` (tên dùng trong báo cáo, đúng thuật ngữ kế toán),
`unit` và **đúng một** trong bốn cách tính:

| Cách | Ví dụ | Ghi chú |
|---|---|---|
| `agg` + `column` (+ `where`) | `{"agg": "sum", "column": "Sales", "where": "Return_Flag == 0"}` | `agg`: sum · mean · median · count · nunique · min · max |
| `agg` + `expr` | `{"agg": "sum", "expr": "Quantity * Unit_Price"}` | Tính trên biểu thức của nhiều cột |
| `ratio` | `{"ratio": ["net_profit", "net_revenue"], "unit": "pct"}` | `unit: pct` thì nhân 100 và thay đổi tính bằng **điểm** |
| `per_day` | `{"per_day": "orders"}` | Chia cho số ngày của kỳ, không phải số ngày có dữ liệu |
| `sum_of` | `{"sum_of": ["cost_a", "cost_b"]}` | Cộng các chỉ số cùng đơn vị |

`unit`: `currency` · `count` · `pct` · `ratio` · `days` · `score` · `number`.

`good` (tùy chọn): `up` (mặc định, tăng là tốt) hoặc `down` (giảm là tốt: chi phí, tỷ lệ nợ xấu, thời gian xử lý).
Report tô màu theo `good`, không theo dấu.

### `column_labels`

Tên hiển thị cho cột dữ liệu (chiều phân khúc, `stats_columns`, `pareto_columns`), ví dụ
`{"customer_segment": "Nhóm khách", "amount": "Giá trị khoản vay"}`. Cột không khai thì report dùng tên cột gốc.

`where` và `expr` chỉ nhận tên cột, số, chuỗi và phép so sánh hay số học. Tên cột có dấu cách thì bọc
trong dấu backtick.

**Chỉ số cộng được** (`sum`, `count` và `per_day` của chúng) có mức đóng góp theo phân khúc, Pareto và
thay đổi theo ngày. Chỉ số tỷ lệ có tách **rate effect** (tỷ lệ trong nhóm đổi) và **mix effect** (tỷ
trọng nhóm đổi) khi mẫu số cộng được. `nunique` không cộng được vì một khóa có thể nằm ở nhiều nhóm.

### `trees`

Cây driver, mỗi cây một công thức. Engine kiểm công thức có khớp không (`identity_ok`).

```json
{"metric": "net_revenue_per_day", "op": "product",
 "children": [{"metric": "orders_per_day"}, {"metric": "aov"}]}
```

| `op` | Công thức | Đóng góp của từng nhánh |
|---|---|---|
| `product` | gốc = tích các nhánh | ln(nhánh₁/nhánh₀) / ln(gốc₁/gốc₀). Cộng lại 100% |
| `sum` | gốc = tổng các nhánh | Δnhánh / Δgốc. Cộng lại 100% |

`identity_ok: false` nghĩa là cây chưa MECE: thiếu nhánh, hoặc định nghĩa nhánh lệch với gốc. Sửa
framing, không trình kết quả.

### `funnel`

`{"steps": ["leads", "qualified", "won"]}`: các chỉ số đếm, nối tiếp nhau. Engine tính tỷ lệ chuyển đổi
từng bước, mức đổi theo điểm, và bước đổi nhiều nhất so với kỳ so sánh (`most_changed_step`).

### `explain`

| Khóa | Engine tính | Ví dụ |
|---|---|---|
| `row_pairs` | tương quan Pearson và Spearman trên từng dòng của hai kỳ, kèm bảng theo khoảng | `[["Processing_Days", "Satisfaction_Score"]]` |
| `bins` | ranh giới khoảng cho `row_pairs`. Không khai thì chia 5 phần bằng nhau | `{"Processing_Days": [0, 3, 7, 14, 60]}` |
| `segment_pairs` | theo từng nhóm của một chiều: thay đổi của x, thay đổi của y, x trên mỗi đơn vị y, và r giữa hai mức thay đổi | `[{"dimension": "Channel", "x": "spend", "y": "orders"}]` |

Cột 0/1 ở vị trí y được báo dưới dạng tỷ lệ %.

### `hypotheses`

`[{"id": "H1", "text": "...", "test": "<engine tính ở đâu>"}]`. Engine không chấm giả thuyết, chỉ chép
sang `diagnostic.explain.hypotheses`. Claude chấm ở `findings.json`.

---

## 2. `descriptive.json`

| Khóa | Nội dung |
|---|---|
| `meta` | `periods`, `days`, `rows`, `flags` (đã loại, tính riêng, theo từng luật), `labels`, `units`, `good`, `column_labels`, `kpis` |
| `overview.<metric>` | `current`, `baseline`, `delta`, `delta_pct`, `delta_pts` (chỉ số %), `per_day` (chỉ số cộng được) |
| `sensitivity.<kpi>` | `with_separate` và `without_separate` khi có luật `separate` |
| `summary_stats.<cột>` | `current` và `baseline`: n, mean, median, p25, p75, min, max, skew, `shape` |
| `trend.weekly.<kpi>` | giá trị theo tuần (chỉ số cộng được tính theo ngày để tuần lẻ so được) |
| `trend.monthly.<kpi>` | giá trị theo tháng, `per_day`, `days_with_data` |
| `trend.same_period_history.<kpi>` | cùng cửa sổ thời gian ở các năm trước: `value`, `days`, `per_day` (chỉ số cộng được) |
| `segments.<chiều>.<kpi>` | mỗi nhóm: `current`, `baseline`, `delta`, `delta_pct`, `share_current`, `contribution_pct`, và `rate_effect` · `mix_effect` cho tỷ lệ |
| `segments_2d.<kpi>` | 6 ô hai chiều đóng góp nhiều nhất vào mức thay đổi |
| `segments_2d_by_pair.<kpi>.<"chiều A × chiều B">` | 5 ô đóng góp nhiều nhất của từng cặp chiều |
| `trend.quarterly_yoy.<kpi>` | mỗi quý: giá trị (theo ngày với chỉ số cộng được), `growth` so với cùng quý năm trước, `partial` khi quý thiếu hơn nửa số ngày |
| `pareto.<cột>.<kpi>` | `items`, `n_for_80pct`, `top_20pct_share`, 10 nhóm đầu |

`contribution_pct > 0` nghĩa là nhóm đi cùng chiều với tổng. Tổng đóng góp luôn là 100%, nên vài nhóm có
thể vượt 100% khi các nhóm khác đi ngược chiều.

## 3. `diagnostic.json`

| Khóa | Nội dung |
|---|---|
| `confirm.<kpi>.data_check` | số ngày có dữ liệu so với số ngày của kỳ, dòng bị loại hoặc tính riêng |
| `confirm.<kpi>.calendar` | thay đổi thô và theo ngày |
| `confirm.<kpi>.control` | dải ±2σ, ±3σ của 26 tuần trước kỳ hiện tại, từng tuần của kỳ (`z`, `zone`), ba luật |
| `confirm.<kpi>.yoy_growth` | tăng trưởng so với cùng kỳ theo tháng: `points` (tháng của kỳ), `baseline_points` (12 tháng dựng dải), dải ±2σ, tháng vượt dải (`breaks`) |
| `confirm.<kpi>.verdict` | `real` · `within_noise` · `data_issue` · `insufficient_history`, kèm `reasons` |
| `isolate.by_kpi.<kpi>` | `is_is_not` theo từng chiều (LÀ, KHÔNG LÀ, `concentration_pct`, `concentration_ratio`, `own_change_ratio`), `lead_dimension`, `first_break_week`, `significance` |
| `isolate.trees[i]` | cây đã tính: giá trị từng nút, `contribution_share`, `identity_ok` |
| `isolate.funnel` | các bước, chuyển đổi, `most_changed_step` |
| `explain.row_pairs[i]` | `pearson`, `spearman`, `n`, `bins` |
| `explain.segment_pairs[i]` | `rows` theo nhóm, `r_of_changes`, `n_segments` |
| `explain.rate_tests.<metric>` | kiểm định hai tỷ lệ cho chỉ số % có tử và mẫu là số đếm: `z`, `p_value`, `significant_5pct` |

**Đọc `verdict`.** Engine dùng hai phép kiểm. Biểu đồ kiểm soát theo tuần: một tuần vượt 3σ, hai trong
ba tuần liền nhau vượt 2σ cùng phía, hoặc 8 tuần liền nhau cùng phía đường trung bình. Tăng trưởng so
với cùng kỳ theo tháng (khi `comparison: yoy`): tháng vượt ±2σ của 12 tháng trước, nên mùa vụ tự triệt
tiêu. Dữ liệu thiếu hơn 10% số ngày của kỳ thì `data_issue`, không kết luận gì về KPI.

---

## 4. `findings.json` (Claude viết)

```json
{
  "title": "<Tên công ty> Q1-2025",
  "subtitle": "Report kết quả kinh doanh · Descriptive & Diagnostic",
  "answer": "Một câu trả lời câu hỏi trong framing, có số.",
  "answer_detail": "Hai câu: nguyên nhân chính của từng KPI.",
  "sections": [
    {
      "id": "doanh-thu",
      "label": "Doanh thu",
      "kpi": "net_revenue",
      "title": "Kết luận có số, đọc riêng vẫn hiểu",
      "finding": "Cái gì, ở đâu, từ khi nào. Chỉ mô tả.",
      "evidence": [
        {"ref": "descriptive.segments.Channel.net_revenue", "view": "diverge", "caption": "Tiêu đề biểu đồ"}
      ],
      "insight": "Vì sao, kèm bằng chứng đã kiểm.",
      "certainty": "rat_co_kha_nang",
      "implication": "Nghĩa là gì cho quyết định trong framing.",
      "card": {"title": "Câu ngắn có số cho thẻ ở mục Tóm tắt", "text": "Một câu giải thích"},
      "points_title": "Lý do từ chối",
      "points": [{"label": "Thiếu chứng minh thu nhập", "text": "Một hai câu, có số"}],
      "hypotheses": [
        {"text": "Giả thuyết", "evidence": "Số đã kiểm", "verdict": "supported", "verdict_text": "Nguyên nhân chính"}
      ]
    }
  ],
  "context": {"scope": "Tên công ty, ngành, số dòng của kỳ", "comparison": "Kỳ so sánh và lý do chọn"},
  "recommendations": [
    {"priority": "P1", "action": "Động từ đứng đầu", "evidence": "Số làm căn cứ",
     "owner": "Bộ phận", "metric": "Chỉ số theo dõi"}
  ],
  "conclusion": "Hai câu chốt: khuyến nghị có bằng chứng mạnh nhất, nhánh nào cần thêm dữ liệu.",
  "open_questions": ["Câu dữ liệu chưa trả lời được"],
  "data_notes": [
    {"title": "Giới hạn", "text": "Ảnh hưởng tới số liệu ra sao", "bias": "under"}
  ]
}
```

### Quy tắc

- **`label`** (tùy chọn): tên ngắn 1–3 chữ cho mục lục và thanh điều hướng của report. Không có thì dùng tên KPI.
- **Một section một KPI**, không một section một phương pháp. Mỗi section có đủ phát hiện, bằng chứng,
  giải thích, hàm ý.
- **`title`** là kết luận kèm số. Đọc liền các `title` phải ra bản tóm tắt cả báo cáo.
- **`finding`** chỉ nói cái gì, ở đâu. **`insight`** mới nói vì sao. Không đưa nguyên nhân vào `finding`.
- **`evidence[].ref`** là đường dẫn chấm vào `descriptive` hoặc `diagnostic` (số thứ tự mảng viết như
  khóa: `diagnostic.isolate.trees.1`). `check` báo lỗi khi ref không tồn tại.
- **`evidence[].view`**: cách bước sau vẽ dữ liệu đó.

| `view` | Dùng cho ref | Hình |
|---|---|---|
| `diverge` | `descriptive.segments.<chiều>.<kpi>` | thanh hai phía quanh 0, theo `delta` |
| `bars` | danh sách có `label`/`segment` và `value` | cột |
| `trend` | `descriptive.trend.monthly.<kpi>` hoặc `weekly` | cột theo thời gian |
| `history` | `descriptive.trend.same_period_history.<kpi>` | cột cùng kỳ các năm |
| `control` | `diagnostic.confirm.<kpi>` | tuần của kỳ trên dải ±2σ |
| `tree` | `diagnostic.isolate.trees.<i>` | cầu đóng góp từng nhánh |
| `table` | `descriptive.segments.<chiều>.<kpi>` | bảng nhóm |
| `bins` | `diagnostic.explain.row_pairs.<i>` | cột theo khoảng |
| `pairs` | `diagnostic.explain.segment_pairs.<i>` | bảng x, y, x trên mỗi y |
| `pareto` | `descriptive.pareto.<cột>.<kpi>` | cột và đường lũy kế |

- **Trường tùy chọn cho report HTML.** `card` (thẻ ở mục Tóm tắt, mặc định là `title`), `points_title` + `points`
  (thẻ điểm có nhãn đặt cạnh biểu đồ, mặc định là thẻ Giải thích), `hypotheses[].verdict_text` (chữ trên chip,
  mặc định Ủng hộ / Một phần / Bác / Chưa kiểm), `context.scope` và `context.comparison` (hai ô đầu ở mục Tóm tắt).
- **Chọn bằng chứng theo khối report.** Section có `pairs` → report hiện 3 thẻ số và bảng. Section có một biểu đồ
  → biểu đồ cạnh thẻ `points`. Hai biểu đồ → hai biểu đồ cạnh nhau. Không đưa lại biểu đồ đã có ở mục Cô lập
  (phân khúc theo chiều dẫn dắt của KPI đầu).
- **`certainty`** theo thang ở `references/business_voice.md`: `da_kiem_chung` · `gan_nhu_chac_chan` ·
  `rat_co_kha_nang` · `nhieu_kha_nang` · `kha_nang_ngang_nhau` · `it_kha_nang` · `chua_du_du_lieu`.
- **`hypotheses[].verdict`**: `supported` · `partial` · `rejected` · `untested`.
- **`conclusion`** (tùy chọn): hai câu chốt ở cuối mục Khuyến nghị của report. Không có thì report dùng `answer_detail`.
- **`recommendations[].priority`**: `P1` · `P2` · `P3`. `action` mở đầu bằng động từ.
- **`data_notes[].bias`**: `over` (số ước tính cao) · `under` (ước tính thấp) · `none` · `low_confidence`.

### `check` kiểm gì

| Mức | Kiểm |
|---|---|
| Lỗi (FAIL) | thiếu trường, `title` không có số, ref không tồn tại, `view` / `certainty` / `verdict` / `priority` / `bias` sai giá trị, gạch dài (—), chấm phẩy (;), từ cần tránh |
| Cảnh báo | số trong chữ không tìm thấy trong `analysis/*.json`, số viết kiểu tiếng Anh, từ chỉ mức độ không kèm số, câu nhân quả khi `certainty` thấp |

Cảnh báo về số là phép dò, không phải phép chứng minh: số tự cộng (tổng của ba nhóm) sẽ bị báo. Với
mỗi cảnh báo, kiểm lại phép tính bằng tay rồi mới giữ con số đó.
