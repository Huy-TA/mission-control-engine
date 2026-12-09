---
name: data-quality-cleaning
description: Đánh giá chất lượng và làm sạch file CSV/Excel theo 6 chiều DAMA, chỉ chạy thao tác đã được duyệt, gắn Data_Flag thay vì xoá. Dùng khi cần làm sạch hoặc kiểm tra chất lượng dữ liệu.
license: CC-BY-4.0
compatibility: Python 3.9+ với pandas 2.x hoặc 3.x và numpy; openpyxl cho .xlsx, xlrd cho .xls. Không cần mạng.
metadata:
  author: The Future Analyst
  version: "3.1.0"
  course: AIDA Buổi 2
---

# Data Quality & Cleaning

Làm sạch dữ liệu theo hợp đồng: **máy đo và đề xuất, người quyết, máy chỉ làm đúng phần đã duyệt.**

Lý do có cái gate đó: dữ liệu bẩn và dữ liệu bất thường trông giống nhau. `revenue` âm có thể là
hàng trả lại, đơn 5 triệu có thể là khách sỉ thật, chi nhánh thiếu dữ liệu 11 ngày có thể là pipeline
gãy. Chỉ người biết business mới phân biệt được, nên engine không tự quyết — nó đo, xếp thành bảng,
rồi đứng chờ.

## Goal

Từ một file trong `<project>/data/raw/`, tạo ra `data/cleaned/cleaned_<tên>` mà bước phân tích dùng
được ngay, kèm bằng chứng cho mọi thay đổi:

- Đánh giá theo 6 chiều **DAMA UK 2013**: Uniqueness · Validity · Completeness · Consistency ·
  Accuracy · Timeliness.
- Mỗi đề xuất là một action trong `log/plan.json`, có `kind`: `fix` (sửa an toàn) · `flag` (chỉ gắn
  cờ) · `ask` (cần người quyết vì có thể là dữ liệu thật).
- Luật nghiệp vụ nằm ở **một chỗ**: khối JSON trong mục *Business rules* của `<project>/MEMORY.md`.
- Mọi đánh dấu nằm trong **một cột** `Data_Flag`, các mã nối bằng `;`.

Toàn bộ việc đo và sửa do `scripts/dq.py` làm. Không tự viết pandas thay cho nó — viết lại là mất
hết các chốt an toàn ở dưới. Thiếu thư viện thì nói đúng tên gói cần cài rồi dừng:

```bash
python -c "import pandas, numpy" || pip install -r requirements.txt
```

Trả lời bằng tiếng Việt (đổi sang tiếng Anh nếu user viết tiếng Anh). Tên cột, tên file, header bảng,
action ID và mã `Data_Flag` giữ nguyên tiếng Anh.

## Golden Rules

1. **Chỉ dòng trùng hoàn toàn và dòng rỗng bị cách ly, còn lại gắn `Data_Flag`.** Dòng bị cách ly
   không mất: nó nằm trong `data/quarantine/` kèm `action_id` và lý do. Vi phạm luật, giá trị lạ, khoá
   lặp chỉ được đánh dấu — dữ liệu bị xoá thì hết đường quay lại, dữ liệu bị đánh dấu thì vẫn lọc
   được. Engine có đề xuất thêm hai kiểu cách ly (thiếu khoá, gần trùng) nhưng chúng luôn là `ask`.
2. **Chưa rõ kiểu dữ liệu và lý do thiếu thì chưa điền.** Chỉ điền khi cột thiếu ≤5%, kiểu đã rõ và
   phần thiếu không dồn vào một nhóm. Thiếu dồn vào một chi nhánh hay một tháng là một phát hiện —
   hỏi "vì sao thiếu" trước "thiếu bao nhiêu". Ô đã điền luôn mang mã `IMPUTED:<cột>`.
3. **Luôn sao lưu, luôn xuất ra file.** Engine chép file gốc vào `data/backup/` trước khi sửa và báo
   đúng đường dẫn thật. Kết quả chỉ nằm trong chat thì không ai dùng được.
4. **Số liệu bất thường có thể là thật.** Ngoại lai, số âm, ngày tương lai, lệch so với báo cáo chốt
   ngày: gắn cờ hoặc `acknowledge`, không sửa giá trị.
5. **Không có plan được duyệt thì không chạy.** `clean` chỉ chạy action có `status: "approved"`,
   dừng khi gặp status lạ, và dừng khi file input đã đổi sau lần `assess`.

## Process

Tám bước, theo đúng thứ tự. Lệnh chạy từ thư mục skill (`scripts/dq.py`); đứng ở chỗ khác thì dùng
đường dẫn đầy đủ tới `scripts/dq.py`.

### Bước 1 — Tìm workspace và project

Nhìn quanh file input trước khi tạo gì mới. Hai dấu hiệu, kiểm theo thứ tự:

1. **Workspace:** thư mục có `CLAUDE.md` + `MEMORY.md` nhưng **không** có `data/raw/`. Mọi project là
   thư mục con trực tiếp của nó.
2. **Project:** thư mục có `data/raw/`, thường kèm `CLAUDE.md`. `MEMORY.md` có thể chưa có ở lần chạy đầu.

- **Project có rồi** → dùng lại. Chưa có `MEMORY.md` thì chép `assets/MEMORY.template.md` thành `MEMORY.md`.
  Không ghi đè file đã có; `MEMORY.md` được bổ sung ở bước 8.
- **Chưa có, đang trong workspace** → tạo `<tên-project>/` (chữ thường, gạch ngang, đặt theo bài
  toán, không theo tên file) với `data/raw/`, `data/backup/`, `data/cleaned/`, `log/`; chép
  `assets/MEMORY.template.md` thành `MEMORY.md`. Báo đường dẫn vừa tạo.
- **Chưa có, không trong workspace nào** → tạo `<tên-dataset>_cleaning/` cạnh file input, cùng cấu
  trúc như trên.

Không tạo `CLAUDE.md` — đó là file người viết có chủ đích. Nếu project chưa có, nhắc user điền
business context trước khi phân tích. Không tạo sẵn `data/quarantine/`: engine chỉ tạo khi có dòng bị
cách ly.

### Bước 2 — Đọc context

Dùng tool đọc file để mở từng file, theo đúng thứ tự này. Skill ra lệnh đọc — **không trông vào việc
app tự nạp** `CLAUDE.md` hay `MEMORY.md`, vì nhiều môi trường không làm việc đó.

1. `<project>/CLAUDE.md` — business context, định nghĩa metric, mục *Project-specific rules*.
2. `<project>/MEMORY.md` — khối JSON *Business rules* (luật máy đọc) và *Lessons* (lần trước bỏ sót gì).
3. `../CLAUDE.md` — luật của workspace: convention thư mục, chỗ không được tự quyết.
4. `../MEMORY.md` — bẫy dữ liệu dùng lại được cho mọi project.

Luật viết bằng văn xuôi trong `CLAUDE.md` ("revenue âm là hàng trả lại", "không điền
`customer_age`") chưa có tác dụng với engine. Ghi lại để đề xuất chuyển thành JSON ở bước 5.

Khi `CLAUDE.md` và khối JSON nói khác nhau về cùng một cột: **`CLAUDE.md` thắng** (người viết có chủ
đích), nhưng nêu chỗ lệch ra ở bước 5, không im lặng chọn.

Báo một dòng: `Memory: <N> cột có luật · <M> lessons` (hoặc `Memory mới, chạy từ đầu.`).

### Bước 3 — Đặt file vào `data/raw/`

Engine tự sao lưu khi `clean` (`data/backup/<tên>_YYYYMMDD_HHMMSS.<đuôi>`). Bước này chỉ đảm bảo file
input nằm trong `<project>/data/raw/`: chưa có thì chép vào; đã có file cùng tên mà khác nội dung
thì hỏi, không ghi đè. Từ đây `data/raw/` là chỉ-đọc — engine từ chối ghi bất cứ thứ gì vào đó.

### Bước 4 — Profile và assess

```bash
python scripts/dq.py profile --input <project>/data/raw/<file>
python scripts/dq.py assess --input <project>/data/raw/<file> --rules <project>/MEMORY.md
```

Input nằm trong `data/raw/` thì engine tự nhận `<project>`; file nằm chỗ khác thì thêm
`--project <project>`. Workbook nhiều sheet: engine đọc sheet đầu và báo tên các sheet còn lại —
hỏi user rồi chạy lại với `--sheet <tên>`. Mặc định `--policy conservative` (mọi action `proposed`);
chỉ dùng `--policy balanced` khi user yêu cầu, và nói rõ nó chỉ duyệt trước các thao tác gắn cờ và
cắt khoảng trắng.

Đọc lại profile cho user bằng lời thường: bao nhiêu dòng, mỗi cột là gì (`type`, `role`), cột nào có
token mơ hồ (`NA`, `-`, `?`), cột ngày nào trộn định dạng. `assess` ghi `log/plan.json`,
`log/assessment.md`, `log/profile.json` và **không đổi dữ liệu**.

Mỗi chiều được đo trên đúng khung dữ liệu nó sẽ gặp lúc `clean`: đã cắt khoảng trắng và gộp chính tả,
đã trừ dòng trùng và dòng rỗng. Vì vậy hai dòng rỗng không làm mọi cột "thiếu 0,4%".

### Bước 5 — Trình bày bảng rồi DỪNG ⏸

Chép bảng từ `log/assessment.md`, mỗi action một dòng, không gộp:

| Action ID | Dimension | Issue | Rows | Operation | Kind | Risk | Status |
|---|---|---|---|---|---|---|---|

Sau bảng:

- Mục *Notes* của assessment (cột tùy chọn, tham chiếu không tìm thấy, `as_of` chưa khai…).
- Với mỗi action `risk: high` hoặc `reversible: false`: **một câu nói hậu quả**. Ví dụ: "`CMP-004`
  bỏ cột `promo_code` khỏi file cleaned; muốn giữ thì từ chối và khai `optional: true`."
- Luật văn xuôi ở bước 2 chưa có trong JSON, và chỗ lệch giữa `CLAUDE.md` với `MEMORY.md`.

Rồi in đúng khối này:

```
⏸ ĐANG CHỜ XÁC NHẬN

Chưa có gì bị thay đổi. Anh/chị xem bảng trên và chọn:
• "Đồng ý"            → duyệt mọi action như đề xuất
• "Sửa <Action ID>"   → từ chối, hoặc đổi tham số của một action
• "Thêm"              → có vấn đề em bỏ sót

❓ Có luật business nào em cần biết trước khi làm sạch không?
   (ví dụ: "revenue âm là hàng trả lại, không phải lỗi")
```

Rồi **dừng thật** — kết thúc lượt, không chạy tiếp, không "chuẩn bị sẵn" gì.

Sau khi user trả lời:

- Sửa **`status`** từng action trong `log/plan.json` thành `approved` hoặc `rejected`. Được sửa
  `params` khi user đổi cách làm (vd `standardize_dates.order`, `flag_duplicate_keys.mode:
  "quarantine"`). **Không sửa `operation` hay `evidence`.**
- `standardize_dates` còn `order: "REQUIRES_DECISION"` thì không duyệt được — hỏi thứ tự ngày/tháng.
  `manual_review` không bao giờ duyệt được — sửa luật rồi assess lại.
- User khai luật mới → ghi vào khối JSON của `<project>/MEMORY.md` **trước**, chạy lại `assess`,
  trình bày lại bảng. Luật viết một chỗ, một kiểu, để assess và clean không bao giờ hiểu khác nhau.

### Bước 6 — Clean

```bash
python scripts/dq.py clean --input <project>/data/raw/<file>
python scripts/dq.py validate --project <project>
```

`clean` đọc `log/plan.json`, sao lưu, chạy action đã duyệt theo thứ tự Normalize → Uniqueness →
Validity → Completeness → Consistency → Accuracy → Timeliness, rồi chạy validation gate. `validate`
in lại gate và kiểm file trên đĩa còn khớp manifest.

Gate `FAIL` (exit code 2) là **thất bại**, không phải cảnh báo: báo check nào fail và vì sao, không
trình file cleaned như đã xong.

### Bước 7 — Tóm tắt

Kiểm file output tồn tại thật, lấy số từ output của `clean` (hoặc `summary` trong
`log/action_manifest.json`), rồi báo:

```
✅ <project>/data/cleaned/cleaned_<tên>.<đuôi>
   Dòng:      <N> → <M> + <Q> cách ly (<trùng> trùng · <rỗng> rỗng · <khác>)
   Data_Flag: <F> dòng — <3 mã nhiều nhất>
   Cột sửa:   <danh sách>
   Log:       <project>/log/cleaning_log.md
```

Nói thêm hai điều nếu có: action bị từ chối (vấn đề đó **vẫn còn** trong dữ liệu) và các phát hiện đã
`acknowledge` (dữ liệu không được sửa cho chúng — bước sau phải biết). Rồi chỉ bước tiếp:

```text
▶ Bước tiếp: skill kpi-driver-analysis
  đầu vào: <project>/data/cleaned/cleaned_<tên>.<đuôi>
```

### Bước 8 — Cập nhật MEMORY.md và CLAUDE.md

**`<project>/MEMORY.md`** — hai phần, cập nhật riêng:

- **Business rules**: thêm luật user vừa khai vào khối JSON, đúng schema. Chỉ ghi luật **user nói ra**,
  không ghi luật tự suy — một luật sai trong bộ nhớ sẽ được áp dụng im lặng cho mọi lần sau.
- **Lessons**: chỉ ghi khi có gì thật để học, ba dòng, dòng `✅ FIX` gọi đúng tên cột hoặc giá trị:

```
2026-09-29 | orders.csv
  ❌ MISSED: coi revenue âm là số âm bất thường
  👤 HUMAN ADDED: revenue < 0 là hàng trả lại, giữ nguyên
  ✅ FIX: thêm tag_rules.RETURN, exclude_from ["outliers", "sign"]
```

User đồng ý nguyên bảng, không sửa, không thêm → **không ghi Lessons**.

Ghi vào `MEMORY.md` nào — phép thử một câu: *"Mai làm dataset khác, điều này còn đúng không?"*

| Trả lời | Ghi vào | Ví dụ |
|---|---|---|
| **Không** — chỉ đúng dataset này | `<project>/MEMORY.md` | "`customer_age` thiếu dồn vào HN03" · "`city` có 5 cách viết" |
| **Có** — đúng với mọi dataset | `../MEMORY.md` của workspace | "CSV từ Excel có BOM ở tên cột đầu" · "Tết làm méo so sánh tháng 1–2" |

Khối JSON chỉ nằm ở `MEMORY.md` của **project**; `MEMORY.md` workspace chỉ có văn xuôi. Không chắc →
ghi vào project.

**`<project>/CLAUDE.md`** — chỉ chạm hai chỗ, không sửa mục nào khác:

- Thay **toàn bộ** mục `## Data sources` bằng tên file thật trong `data/raw/` (số dòng × cột, khoảng
  ngày) và bảng vai trò cột lấy từ `log/profile.json`: `| Cột | Vai trò | Ghi chú |`.
- Thêm **một dòng có ngày** vào `## Decisions log`, vd
  `- **[2026-09-29]** Làm sạch orders.csv: duyệt 18/20 action; không điền customer_age (thiếu dồn vào HN03).`

Project chưa có `CLAUDE.md` thì không tạo — chỉ nhắc user.

Báo: `Memory updated: <n> rules · <m> lessons · CLAUDE.md: Data sources + 1 decision`.

## Output

```
<project>/
├── CLAUDE.md                ← chỉ thay "Data sources" + thêm 1 dòng "Decisions log" (bước 8)
├── MEMORY.md                ← Business rules (JSON) + Lessons (bước 8)
├── data/
│   ├── raw/                 ← file gốc, KHÔNG BAO GIỜ ghi
│   ├── backup/              ← <tên>_YYYYMMDD_HHMMSS.<đuôi>
│   ├── cleaned/             ← cleaned_<tên>.<đuôi>
│   └── quarantine/          ← quarantine_<tên>.<đuôi>   (chỉ có khi có dòng bị cách ly)
└── log/
    ├── profile.json · plan.json · assessment.md                  (assess)
    └── action_manifest.json · validation.json · cleaning_log.md  (clean)
```

| File | Ý nghĩa |
|---|---|
| `data/backup/<tên>_<thời điểm>` | Bản sao nguyên vẹn của input, chép trước mọi thay đổi |
| `data/cleaned/cleaned_<tên>` | Kết quả. Tên cố định, lần chạy sau ghi đè — bước sau trỏ vào một đường dẫn duy nhất |
| `data/quarantine/quarantine_<tên>` | Dòng bị cách ly, thêm `_quarantine_action_id` và `_quarantine_reason`. Lần chạy không cách ly dòng nào sẽ xoá file cũ của lần trước |
| `log/profile.json` | Kiểu, vai trò, tỷ lệ thiếu, định dạng ngày của từng cột |
| `log/plan.json` | Hợp đồng phê duyệt: mỗi action có `action_id`, `kind`, `status`. Người duyệt chỉ sửa file này |
| `log/assessment.md` | Bảng đề xuất + lý do từng action, để trình bày ở bước 5 |
| `log/action_manifest.json` | Việc đã chạy thật: số dòng trước/sau, hiệu ứng từng action, `summary` cho bước 7 |
| `log/validation.json` | Validation gate: PASS/FAIL từng check |
| `log/cleaning_log.md` | Nhật ký người đọc, mỗi lần `clean` thêm một mục `## Run`: action đã chạy, không chạy, phát hiện đã `acknowledge`, bảng mã `Data_Flag` |

Cột `Data_Flag` được thêm vào cuối file cleaned khi có ít nhất một mã. Mã: `IMPUTED:<cột>`,
`MISSING:<cột>`, `SENTINEL:<cột>`, `INVALID_DATE:<cột>`, `PATTERN:<cột>`, `NOT_ALLOWED:<cột>`,
`OUT_OF_RANGE:<cột>`, `RULE:<tên luật>`, `DUP_KEY:<cột>`, `OUTLIER:<cột>`, `NEGATIVE:<cột>`,
`FUTURE:<cột>`, `STALE`, và tên tag khai trong `tag_rules` (vd `RETURN`, `TET_PEAK`). Lọc bằng
*contains*, không bằng `==`. Chạy lại trên file đã có `Data_Flag` thì mã mới được nối thêm, mã cũ giữ
nguyên.

## Ngữ cảnh Việt Nam

- **Tết** làm doanh thu tăng vọt tháng 1–2 — không phải ngoại lai. Khai `tag_rules.TET_PEAK` với
  khoảng ngày của đúng năm đó và `exclude_from: ["outliers"]`.
- **Tên người Việt** 2–4+ từ. Đừng gắn `pattern` cho cột tên.
- **Điện thoại** 10 số bắt đầu bằng 0: là mã, không phải số đo. Khai
  `{"type": "identifier", "pattern": "^0\\d{9}$"}`; số mất số 0 đầu (Excel) sẽ bị gắn `PATTERN`.
- **Ngày `DD/MM/YYYY`** là phổ biến nhưng vẫn phải suy ra từ dữ liệu. Mọi giá trị ≤12/12 thì engine
  không đoán (`REQUIRES_DECISION`) — hỏi rồi khai `date_order: "dayfirst"`.
- **Tên tỉnh/thành** viết nhiều kiểu (`TP.HCM`, `HCM`, `Hồ Chí Minh`, `tp.hcm`). Chính tả chuẩn phải
  theo `allowed_values` user khai, từ đồng nghĩa theo `value_map` — không theo số đông.
- **VND không có phần thập phân**; số hàng triệu là bình thường. Cẩn thận `150.000` (dấu chấm ngăn
  nghìn): engine đọc thành 150. Thấy cột tiền dạng này trong profile thì dừng và hỏi.

## Tra cứu

| Khi nào | Đọc gì |
|---|---|
| Bước 1, tạo `MEMORY.md` cho project mới | `assets/MEMORY.template.md` |
| Giải thích một action, ranh giới giữa các chiều | `references/quality_dimensions.md` |
| User khai luật, viết khối JSON | `references/business_rules.md` |
| Sửa plan bằng tay, đổi `params`, đọc manifest | `references/plan_format.md` |

## Test

Sau mọi thay đổi ở `scripts/dq.py`, chạy từ thư mục skill:

```bash
python -m unittest discover -s tests -v
```

Tất cả 95 test phải pass (36 test giữ từ v2 + 59 test cho hành vi v3). Mỗi test ghim một lỗi đã gặp
hoặc một hành vi trong spec — fail là regression thật, không phải test chập chờn.
