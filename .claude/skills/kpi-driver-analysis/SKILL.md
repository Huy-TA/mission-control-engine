---
name: kpi-driver-analysis
description: Phân tích Mô tả và Chẩn đoán cho một KPI theo khung B.A.D, trả lời KPI đổi bao nhiêu, ở đâu, vì sao, có điểm dừng chờ duyệt framing. Dùng sau khi dữ liệu đã được làm sạch.
license: CC-BY-4.0
compatibility: Python 3.9+ với pandas 2.x hoặc 3.x và numpy; openpyxl cho .xlsx. Không cần mạng.
metadata:
  author: The Future Analyst
  version: "1.0.0"
  course: AIDA Buổi 3
---

# KPI Driver Analysis

Trả lời ba câu về một KPI: **đổi bao nhiêu, ở nhóm nào, vì sao**. Khung B.A.D thành các bước:

| Chữ | Việc | Bước |
|---|---|---|
| **B** · Business Context | đọc bối cảnh và phần bàn giao từ bước làm sạch | 1 |
| **A** · Analytical Strategy | chốt định nghĩa chỉ số, cây MECE, kỳ so sánh, cách xử lý `Data_Flag` · ⏸ người duyệt | 2 |
| **D** · Data-Driven Execution | Mô tả (4 lăng kính) → Chẩn đoán (Xác nhận → Cô lập → Giải thích) → ghi lại | 3–6 |

Lý do có điểm dừng ở bước 2: hai định nghĩa khác nhau của cùng một chỉ số cho ra hai kết luận trái
nhau, và cây chia sai nhánh thì phân tích đúng kỹ thuật vẫn trả lời sai câu hỏi. Chỉ người biết business
mới chốt được những thứ đó.

## Goal

Từ `<project>/data/cleaned/cleaned_<tên>` (output của `data-quality-cleaning`), tạo:

- `analysis/framing.json`: hợp đồng phân tích đã được duyệt.
- `analysis/descriptive.json` và `analysis/diagnostic.json`: mọi con số, do engine tính.
- `analysis/findings.json`: phát hiện, giải thích, khuyến nghị theo từng KPI, do Claude viết.
- `reports/<project>_analysis.md`: bản đọc nhanh.

Mọi phép tính do `scripts/kda.py` làm. Không tự viết pandas thay cho nó: số trong report HTML và deck
Buổi 4 đọc từ `analysis/*.json`, nên số chỉ được tính một lần, ở một chỗ. Thiếu thư viện thì nói đúng tên
gói rồi dừng:

```bash
python -c "import pandas, numpy" || pip install "pandas>=2" numpy openpyxl
```

Trả lời bằng tiếng Việt (đổi sang tiếng Anh nếu user viết tiếng Anh). Tên cột, tên file, khóa JSON và mã
`Data_Flag` giữ nguyên.

## Golden Rules

1. **Không có framing được duyệt thì không chạy số.** `describe` và `diagnose` từ chối khi `framing.json`
   chưa `approved` hoặc file cleaned đã đổi sau khi duyệt.
2. **Chỉ đọc `data/cleaned/`.** Không đọc `data/raw/`. Mỗi mã `Data_Flag` có một cách xử lý được duyệt:
   tính, tính riêng, hay loại khỏi phép tính.
3. **Xác nhận trước khi hỏi vì sao.** Thay đổi nằm trong dải dao động thông thường hoặc dữ liệu thiếu ngày
   thì nói đúng như vậy, không đi tìm nguyên nhân cho nhiễu.
4. **Tương quan chưa phải nhân quả.** Viết "cùng lúc với" cho tới khi có bằng chứng loại được biến khác.
   Mức chắc chắn theo thang ở `references/business_voice.md`.
5. **Kết luận không vượt dữ liệu.** Điều dữ liệu chưa trả lời được thì ghi thành câu hỏi trong
   `open_questions`, không đoán.

## Process

Sáu bước, đúng thứ tự. Lệnh chạy từ thư mục skill (`scripts/kda.py`); đứng ở chỗ khác thì dùng đường dẫn
đầy đủ.

### Bước 1 · B · Đọc bối cảnh

Tìm project: thư mục có `data/cleaned/`. Mở bằng tool đọc file, theo thứ tự, **không trông vào việc app
tự nạp**:

1. `<project>/CLAUDE.md`: Objective, Business context, Analytical questions, Metric definitions, Open questions.
2. `<project>/MEMORY.md`: luật dữ liệu đã khai, Lessons của các lần phân tích trước.
3. `../CLAUDE.md` và `../MEMORY.md` của workspace.
4. Từ điển dữ liệu nếu có (`data_dictionary.md` trong project hoặc `data/raw/`).
5. `log/cleaning_log.md`: action đã chạy, bị từ chối, phát hiện đã `acknowledge`.

Rồi chạy:

```bash
python scripts/kda.py context --project <project>
```

Đọc lại cho user bằng lời thường: bao nhiêu dòng, khoảng ngày, mã `Data_Flag` nào nhiều, cột nào bị điền
nhiều (giá trị điền vào làm phẳng tương quan và thu hẹp dao động), cột số nào bước làm sạch còn để dạng
chữ. Chưa có `CLAUDE.md` hoặc thiếu Metric definitions thì hỏi trước khi sang bước 2.

### Bước 2 · A · Framing rồi DỪNG ⏸

```bash
python scripts/kda.py frame --project <project>
```

Lần đầu, engine viết **bản nháp** `analysis/framing.json` đoán từ cột dữ liệu. Sửa bản nháp theo
`CLAUDE.md`, theo `references/framing_guide.md` và schema ở `references/analysis_files.md`:

- `question` và `decision` chép ý từ CLAUDE.md.
- `metrics`: đúng công thức trong Metric definitions, đúng tên chỉ tiêu kế toán (`label`).
- `kpis`: các chỉ số mà report chia section theo.
- `periods`: kỳ hiện tại và kỳ so sánh. Có mùa vụ và đủ dữ liệu thì so cùng kỳ năm trước (`yoy`).
- `trees`: cây driver MECE, ví dụ doanh thu mỗi ngày = số đơn mỗi ngày × giá trị đơn bình quân.
- `flag_policy`: mỗi họ mã trong `context.json` một dòng, kèm lý do.
- `dimensions`, `explain`, `hypotheses`: các nhánh cần kiểm, lấy từ Analytical questions.

Chạy lại `frame` để kiểm. Hết lỗi thì engine in **bảng framing**. Chép bảng đó cho user, rồi in đúng khối:

```
⏸ ĐANG CHỜ DUYỆT FRAMING

Chưa có con số nào được tính. Anh/chị xem bảng trên và chọn:
• "Đồng ý"         → chạy phân tích theo framing này
• "Sửa <mục>"      → đổi định nghĩa chỉ số, kỳ so sánh, cây, cách xử lý cờ
• "Thêm"           → nhánh hoặc giả thuyết em chưa đưa vào
```

Rồi **dừng thật**: kết thúc lượt. User đồng ý → đặt `"status": "approved"`. User sửa → sửa
`framing.json`, chạy lại `frame`, trình lại bảng.

### Bước 3 · D · Mô tả

```bash
python scripts/kda.py describe --project <project>
```

Đọc `descriptive.json` theo 4 lăng kính trong `references/descriptive_lenses.md`: Summary Stats (mốc bình
thường), Trend (đi về đâu, so theo ngày, cùng kỳ), Segmentation (nhóm nào tạo ra thay đổi, 1 chiều rồi
2 chiều), Pareto (nhóm nhỏ nào tạo ra phần lớn kết quả). Mô tả dừng ở cái gì, ở đâu, từ khi nào. Chưa nói
vì sao.

### Bước 4 · D · Chẩn đoán

```bash
python scripts/kda.py diagnose --project <project>
```

Theo `references/diagnostic_protocol.md`:

1. **Xác nhận** (`confirm.<kpi>.verdict`): `real` thì đi tiếp. `within_noise` thì báo thay đổi nằm trong
   dao động thông thường, vẫn mô tả nhưng không tìm nguyên nhân. `data_issue` thì dừng KPI đó và báo ngày
   thiếu.
2. **Cô lập** (`isolate`): LÀ / KHÔNG LÀ theo từng chiều, cây driver (nhánh nào chiếm bao nhiêu % mức
   thay đổi), bước phễu đổi nhiều nhất, tuần bắt đầu gãy.
3. **Giải thích** (`explain`): chấm từng giả thuyết trong framing bằng số đã có. 5 Whys đào sâu nhánh đã
   cô lập. Hết dữ liệu thì ghi giả thuyết và câu hỏi cho người nắm dữ liệu.

Giả thuyết sai thì quay lại cô lập tiếp: thêm chiều hoặc nhánh vào framing, xin duyệt lại, chạy lại.

### Bước 5 · Viết `findings.json` rồi kiểm

Viết `analysis/findings.json` theo schema ở `references/analysis_files.md`, giọng văn theo
`references/business_voice.md`:

- Một section cho mỗi KPI có kết luận. Thứ tự trong section: Phát hiện → Bằng chứng → Giải thích → Hàm ý.
- `title` là kết luận có số. `evidence` trỏ vào đúng khóa trong `descriptive` / `diagnostic`.
- `label` là tên ngắn 1–3 chữ của section (Doanh thu, Biên lợi nhuận), dùng cho mục lục của report.
- `conclusion`: hai câu chốt cho mục Khuyến nghị, nêu khuyến nghị có bằng chứng mạnh nhất và nhánh cần thêm dữ liệu.
- Mỗi section chọn **một** kiểu bằng chứng để report ra đúng khối: `pairs` (nguồn lực × kết quả theo nhóm → 3 thẻ
  số + bảng), **một** biểu đồ kèm `points_title` + `points` có nhãn (vd cây tỷ lệ duyệt + thẻ "Lý do từ chối"), hoặc
  **hai** biểu đồ cạnh nhau (vd hai bảng `bins`). Không lặp biểu đồ phân khúc đã có ở mục Cô lập.
- Section có nhiều giả thuyết: chấm đủ cả giả thuyết bị bác (giá, chi phí...), không chỉ giả thuyết được ủng hộ.
- `card` (thẻ Tóm tắt) và `context.scope` / `context.comparison` viết ngắn, có số.
- Chỉ dùng số có trong `analysis/*.json`, viết kiểu Việt Nam (1.234,5).

```bash
python scripts/kda.py check --project <project>
```

`FAIL` là chưa xong: sửa đến khi hết lỗi. Mỗi cảnh báo về số: kiểm lại phép tính bằng tay.

### Bước 6 · Ghi lại

```bash
python scripts/kda.py report --project <project> [--out reports/<tên theo quy ước>.md]
```

`CLAUDE.md` có quy ước tên file deliverable thì truyền `--out` theo quy ước đó.

Rồi báo:

```
✅ <project>/reports/<project>_analysis.md
   Trả lời:   <findings.answer>
   Xác nhận:  <KPI>: <verdict> · ...
   Nguyên nhân: <một dòng mỗi KPI, kèm mức chắc chắn>
   Số liệu:   analysis/descriptive.json · analysis/diagnostic.json
```

Chỉ bước tiếp: `analysis-report-html` (xem trước bằng một trang HTML) hoặc `executive-insight-deck` (Buổi 4).

Cập nhật **`<project>/MEMORY.md` › Lessons** khi user sửa framing hoặc bác một kết luận, ba dòng như bước
làm sạch (`❌ MISSED` · `👤 HUMAN ADDED` · `✅ FIX`). Thêm **một dòng có ngày** vào `## Decisions log` của
`<project>/CLAUDE.md`, ví dụ `- **[2026-10-05]** Phân tích Q1-2025 so với Q1-2024: duyệt framing 2 KPI,
loại DUP_KEY.` Không sửa mục nào khác của CLAUDE.md.

## Output

```
<project>/
├── analysis/
│   ├── context.json       ← bước 1
│   ├── framing.json       ← bước 2 (người duyệt)
│   ├── descriptive.json   ← bước 3
│   ├── diagnostic.json    ← bước 4
│   └── findings.json      ← bước 5 (Claude viết, engine kiểm)
└── reports/
    └── <project>_analysis.md   ← bước 6
```

## Tra cứu

| Khi nào | Đọc gì |
|---|---|
| Bước 2, soạn framing | `references/framing_guide.md` |
| Schema mọi file trong `analysis/`, các `view` | `references/analysis_files.md` |
| Bước 3, đọc 4 lăng kính | `references/descriptive_lenses.md` |
| Bước 4, xác nhận, cô lập, giải thích | `references/diagnostic_protocol.md` |
| Bước 5, viết chữ | `references/business_voice.md` |
| Ví dụ framing đầy đủ | `assets/framing.example.json` |
