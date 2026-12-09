# Luật business — khối JSON trong `MEMORY.md`

Luật business là chỗ duy nhất nghĩa nghiệp vụ đi vào engine. Không có luật, engine chỉ nói được một
giá trị là *bất thường*; nó không bao giờ nói được giá trị đó là *sai*.

> Mọi khoá dưới đây được `scripts/dq.py` đọc thật. Khoá lạ → một dòng cảnh báo, không dừng. Giá trị
> sai kiểu (min > max, regex hỏng, ngày viết sai) → dừng, chỉ rõ chỗ sai.

## Mục lục

1. [Luật nằm ở đâu](#luật-nằm-ở-đâu)
2. [Schema đầy đủ](#schema-đầy-đủ)
3. [Từng khoá](#từng-khoá)
4. [column_rules](#column_rules)
5. [row_rules và tag_rules — viết điều kiện](#row_rules-và-tag_rules--viết-điều-kiện)
6. [freshness và reconcile](#freshness-và-reconcile)
7. [Từ lời user sang JSON](#từ-lời-user-sang-json)
8. [Engine kiểm gì khi đọc luật](#engine-kiểm-gì-khi-đọc-luật)

---

## Luật nằm ở đâu

Một chỗ: khối ` ```json ` **đầu tiên** nằm dưới một heading có chữ `Business rules` (không phân biệt
hoa thường, heading cấp nào cũng được) trong `<project>/MEMORY.md`:

```bash
python scripts/dq.py assess --input <project>/data/raw/<file> --rules <project>/MEMORY.md
```

- Mục *Business rules* kéo dài tới heading kế tiếp cùng cấp hoặc cao hơn. Khối JSON ở mục khác (vd
  *Lessons*) bị bỏ qua.
- Không có khối JSON dưới heading đó → luật rỗng + **một dòng cảnh báo**, engine vẫn chạy bằng mặc
  định.
- JSON lỗi → dừng, báo dòng/cột trong khối và dòng tương ứng trong file.
- `--rules` cũng nhận một file `.json` thuần (tiện cho test); nội dung giống hệt khối trong
  `MEMORY.md`.

Vì sao một chỗ: assess và clean đọc luật từ hai nguồn thì bảng đánh giá và file output sẽ lệch nhau,
và không có cách nào biết bên nào đúng. `clean` không đọc luật — nó chỉ chạy plan mà `assess` đã sinh
từ luật.

Chỉ ghi luật **user đã nói ra**. Luật tự suy ghi vào bộ nhớ sẽ được áp dụng im lặng cho mọi lần sau.

---

## Schema đầy đủ

```json
{
  "primary_key": "order_id",
  "as_of": "2026-05-02",
  "staleness_days": null,
  "column_rules": {
    "customer_age": {"min": 16, "max": 100, "sentinels": [999]},
    "phone":        {"type": "identifier", "pattern": "^0\\d{9}$"},
    "city":         {"allowed_values": ["Hà Nội", "TP.HCM"],
                     "value_map": {"HN": "Hà Nội", "HCM": "TP.HCM", "Hồ Chí Minh": "TP.HCM"}},
    "promo_code":   {"optional": true},
    "order_date":   {"date_order": "dayfirst"}
  },
  "row_rules": {
    "revenue_equals_gross_minus_discount": {"condition": "revenue == gross - discount"}
  },
  "tag_rules": {
    "RETURN":   {"condition": "revenue < 0", "exclude_from": ["outliers", "sign"]},
    "TET_PEAK": {"condition": "order_date >= '2026-02-05' and order_date <= '2026-02-16'",
                 "exclude_from": ["outliers"]}
  },
  "freshness": {"date_column": "order_date", "group_by": "branch", "max_lag_days": 3},
  "reconcile": {
    "reference": "data/raw/daily_close.csv",
    "keys": {"branch": "branch", "order_date": "date"},
    "measure": {"revenue": "revenue"},
    "tolerance_pct": 0.5
  }
}
```

Mọi khoá đều tuỳ chọn. `null` và `{}` nghĩa là "chưa khai" — template `assets/MEMORY.template.md` là
khối rỗng hợp lệ.

---

## Từng khoá

| Khoá | Kiểu | Tác dụng | Chiều |
|---|---|---|---|
| `primary_key` | tên cột, hoặc danh sách cột (khoá ghép) | Khoá của bảng: kiểm trùng khoá, gần trùng, thiếu khoá; gate `primary_key_unique` | Uniqueness, Completeness |
| `as_of` | `"YYYY-MM-DD"` | Ngày trích xuất — mốc cho mọi phép so ngày. Thiếu thì dùng hôm nay | Timeliness |
| `staleness_days` | số ngày | Bản ghi cũ hơn `as_of − staleness_days` được gắn `STALE`. Không khai thì không kiểm | Timeliness |
| `column_rules` | `{cột: luật}` | Luật từng cột — xem [dưới](#column_rules) | Validity, Completeness, Consistency |
| `row_rules` | `{tên: {condition}}` | Điều kiện phải **đúng** trên mỗi dòng; dòng sai gắn `RULE:<tên>` | Consistency |
| `tag_rules` | `{TAG: {condition, exclude_from}}` | Dòng thoả điều kiện gắn mã `TAG`; có thể loại khỏi thống kê ngoại lai / số âm | Accuracy |
| `freshness` | object | Nhóm nào dừng sớm hơn phần còn lại | Timeliness |
| `reconcile` | object | So tổng theo nhóm với một file tham chiếu | Accuracy |

### `primary_key`

```json
{"primary_key": "order_id"}
```

Luôn khai khi biết. Engine tự suy khoá cần unique ≥98% — một khoá **đã có** trùng (đúng trường hợp cần
bắt) có thể không được nhận là khoá. Khai rồi thì chỉ cột đó là khoá; cột khác khai `type: "identifier"`
(vd điện thoại) không bị kiểm trùng khoá, vì khách mua lại là chuyện thường.

**Khoá ghép.** Khi không cột nào tự nó là khoá (một dòng là một nhóm trong một ngày), khai danh sách cột:

```json
{"primary_key": ["date", "campaign_id"]}
```

Trùng khoá là trùng **đồng thời** mọi cột trong danh sách; một cột riêng lẻ được phép lặp. Mã cờ là
`DUP_KEY:date+campaign_id`. Các cột trong khoá ghép giữ vai trò của chính nó: cột ngày vẫn là ngày, vẫn được
chuẩn hoá. Muốn cột mã được coi là mã định danh thì khai thêm `type: "identifier"` cho nó.

### `as_of`

```json
{"as_of": "2026-05-02"}
```

Dataset khoá học là dữ liệu quá khứ. So với `now()` thì không ngày nào "tương lai" và mọi thứ đều "cũ".
Khai `as_of` = ngày file được trích xuất. Không khai thì *Notes* của assessment ghi rõ đang so với hôm
nay.

### `staleness_days`

```json
{"staleness_days": 365}
```

Không có mặc định: "bao lâu là cũ" là câu hỏi nghiệp vụ. Hợp đồng 5 năm có thể còn hiệu lực, giá 5 ngày
có thể đã cũ.

---

## `column_rules`

| Trường | Kiểu | Tác dụng | Action |
|---|---|---|---|
| `min` / `max` | số | Ngoài khoảng → `OUT_OF_RANGE:<cột>`. Cột có khoảng không bị kiểm ngoại lai thống kê; có `min` thì không kiểm số âm | `flag_rows` (Validity) |
| `sentinels` | list số hoặc chuỗi | Mã "không rõ" (`999`, `"0000000000"`) → làm trống, gắn `SENTINEL:<cột>`; không bị tính là ngoài khoảng | `nullify_value` (Validity, fix) |
| `type` | `"identifier"` | Cột là mã: không kiểm ngoại lai/số âm, không bao giờ điền. Kiểu khác bị bỏ qua kèm cảnh báo | — |
| `pattern` | regex | Không khớp → `PATTERN:<cột>`. Khớp từ đầu chuỗi — nhớ `^…$` | `flag_rows` (Validity) |
| `allowed_values` | list | Biến thể chữ khớp fold key được map về đúng chính tả; phần còn lại → `NOT_ALLOWED:<cột>` | `map_values` (fix) + `flag_rows` |
| `value_map` | `{biến thể: chính tả}` | Từ đồng nghĩa, so theo fold key (`"HCM"` khớp cả `hcm`, `Hcm `) | `map_values` (fix) |
| `optional` | `true` | Ô trống là bình thường: không đề xuất gì, chỉ ghi *Notes* | — |
| `date_order` | `"dayfirst"` / `"monthfirst"` | Thứ tự ngày/tháng của nhóm `DD/MM`; cột luôn được coi là cột ngày | `standardize_dates` (fix) |
| `case_sensitive` | `true` | Tắt so khớp fold key cho cột này (mã như `mg`/`MG`): `allowed_values` và `value_map` so chính xác, không gộp theo số đông | — |

### Ví dụ từng trường

```json
"customer_age": {"min": 16, "max": 100, "sentinels": [999]}
```
`150` → `OUT_OF_RANGE:customer_age`; `999` → ô trống + `SENTINEL:customer_age` (và sau đó thành ô thiếu ở
Completeness).

```json
"phone": {"type": "identifier", "pattern": "^0\\d{9}$"}
```
`912345678` (Excel mất số 0 đầu) → `PATTERN:phone`. Regex trong JSON phải nhân đôi dấu `\`:
`"^0\\d{9}$"`, không phải `"^0\d{9}$"`.

```json
"city": {"allowed_values": ["Hà Nội", "TP.HCM"],
         "value_map": {"HN": "Hà Nội", "HCM": "TP.HCM", "Hồ Chí Minh": "TP.HCM"}}
```
`tp.hcm`, `TP HCM` → `TP.HCM` và `Ha Noi`, `HA NOI` → `Hà Nội` (fold key trùng); `HCM`, `Ho Chi Minh`
→ `TP.HCM` và `HN` → `Hà Nội` (value_map); `Đà Nẵng` → `NOT_ALLOWED:city`. Đích của `value_map` nên
nằm trong `allowed_values` — không thì engine cảnh báo.

Vì sao phải khai `allowed_values`: không có nó, engine chỉ đề xuất gộp theo **số đông** (`ask`). File
có 900 dòng `Do uong` và 100 dòng `Đồ uống` thì số đông thắng và cả cột mất dấu. Có `allowed_values`
thì chính tả đích do người khai, việc gộp thành máy móc và an toàn (`fix`).

```json
"promo_code": {"optional": true}
```
Cột trống 90% mà không khai sẽ bị đề xuất `drop_column`. Khai `optional` thì assessment chỉ ghi
"optional column, N empty (expected)".

```json
"order_date": {"date_order": "dayfirst"}
```
Chỉ cần khi engine báo `REQUIRES_DECISION` (mọi giá trị `DD/MM` đều ≤12/12). Khai thứ tự ngược với dữ
liệu thì giá trị không khớp thành `INVALID_DATE` và *Notes* cảnh báo chỗ lệch.

---

## `row_rules` và `tag_rules` — viết điều kiện

`condition` là biểu thức `pandas.DataFrame.eval` (engine `python`).

```json
"row_rules": {
  "revenue_equals_gross_minus_discount": {"condition": "revenue == gross - discount"}
},
"tag_rules": {
  "RETURN":   {"condition": "revenue < 0", "exclude_from": ["outliers", "sign"]},
  "TET_PEAK": {"condition": "order_date >= '2026-02-05' and order_date <= '2026-02-16'",
               "exclude_from": ["outliers"]}
}
```

Các dạng điều kiện khác viết theo cùng kiểu: so chuỗi `city == 'TP.HCM'`, so hai cột ngày
`ship_date >= order_date`.

- **row_rules**: điều kiện phải **đúng**; dòng sai gắn `RULE:<tên>` — chỉ gắn cờ, vì dữ liệu không nói
  được cột nào sai.
- **tag_rules**: dòng thoả điều kiện gắn mã `<TAG>`. Tên tag là chữ/số/`_`, bắt đầu bằng chữ — nó thành
  mã trong `Data_Flag`. `exclude_from`: `"outliers"` (không tính vào fence, không gắn `OUTLIER`),
  `"sign"` (không tính vào tỷ lệ không âm, không gắn `NEGATIVE`).

Viết theo cách tự nhiên — số là số, ngày là ngày:

- Mọi cột được đọc là chuỗi, nhưng điều kiện được tính trên **bản đã ép kiểu**: cột ≥95% là số thành
  float, cột có hình dạng ngày thành datetime (từng giá trị theo định dạng của nó, nên cột trộn
  `2026-02-05` với `05/02/2026` vẫn so đúng với `'2026-02-05'`). So ngày với chuỗi `'YYYY-MM-DD'`.
- Có `and`, `or`, `not`, `+ - * /`, so sánh, và vài hàm toán của pandas như `abs()`:
  `abs(revenue - (gross - discount)) <= 1`. **Không** có builtin Python (`len`,
  `min`, `round`) hay method (`.astype()`) — và cũng không cần ép kiểu, engine đã làm.
- Tên cột có khoảng trắng hoặc ký tự lạ: đặt trong backtick, `` "`don gia` > 0" ``.
- **Ô không tính được không bao giờ là vi phạm.** Dòng thiếu một cột được nhắc tới, hoặc có giá trị
  không đọc được thành số/ngày, bị bỏ qua (và số dòng bỏ qua được ghi trong issue) — Completeness và
  Validity đã báo chúng rồi.
- So bằng `==` trên số thực có thể lệch do làm tròn; VND là số nguyên nên thường không sao, nhưng với số
  lẻ hãy dùng `abs(a - b) < 0.01`.
- Biểu thức lỗi → action `manual_review` severity `error`; không bị bỏ qua im lặng.

---

## `freshness` và `reconcile`

### `freshness`

```json
"freshness": {"date_column": "order_date", "group_by": "branch", "max_lag_days": 3}
```

Với mỗi giá trị của `group_by`: nếu ngày cuối của nhóm < ngày cuối cả file − `max_lag_days` → một action
`acknowledge` (Timeliness, ask):

```
branch=HN07 ends 2026-04-19, 11 days before the rest (2026-04-30)
```

`date_column` cũng là "cột ngày chính" mà Completeness dùng để kiểm thiếu tập trung theo tháng.

### `reconcile`

```json
"reconcile": {
  "reference": "data/raw/daily_close.csv",
  "keys": {"branch": "branch", "order_date": "date"},
  "measure": {"revenue": "revenue"},
  "tolerance_pct": 0.5
}
```

| Trường | Nghĩa |
|---|---|
| `reference` | File tham chiếu (csv/xlsx), đường dẫn **tương đối tính từ project** |
| `keys` | `{cột trong data: cột trong tham chiếu}` — nhóm để cộng. Cột ngày ở hai bên được đưa về `YYYY-MM-DD` trước khi nối |
| `measure` | `{cột trong data: cột trong tham chiếu}` — số được cộng và so |
| `tolerance_pct` | Lệch tối đa, tính bằng **%** (mặc định 0,5) |

Tổng được tính trên dữ liệu đã khử trùng. Nhóm lệch quá ngưỡng, hoặc chỉ có ở một bên, gom thành một
action `acknowledge` (Accuracy, ask) với tối đa 10 nhóm trong evidence. Dữ liệu không đổi. Không tìm thấy
file → cảnh báo, bỏ qua.

---

## Từ lời user sang JSON

| User nói | Luật |
|---|---|
| "order_id là mã đơn hàng, không được trùng" | `"primary_key": "order_id"` |
| "Mỗi chiến dịch một dòng mỗi ngày" | `"primary_key": ["date", "campaign_id"]` |
| "Dữ liệu trích ngày 2/5/2026" | `"as_of": "2026-05-02"` |
| "Tuổi khách từ 16 đến 100, 999 là chưa khai" | `"customer_age": {"min": 16, "max": 100, "sentinels": [999]}` |
| "SĐT 10 số, bắt đầu bằng 0" | `"phone": {"type": "identifier", "pattern": "^0\\d{9}$"}` |
| "Chỉ có Hà Nội và TP.HCM; HCM là TP.HCM" | `"city": {"allowed_values": [...], "value_map": {"HCM": "TP.HCM"}}` |
| "Mã khuyến mãi trống là bình thường" | `"promo_code": {"optional": true}` |
| "Ngày ghi kiểu Việt Nam, ngày trước tháng" | `"order_date": {"date_order": "dayfirst"}` |
| "Doanh thu = giá gộp − giảm giá" | `"row_rules": {"revenue_equals_gross_minus_discount": {"condition": "revenue == gross - discount"}}` |
| "Số âm là hàng trả lại" | `"tag_rules": {"RETURN": {"condition": "revenue < 0", "exclude_from": ["outliers", "sign"]}}` |
| "Tết 2026 từ 5 đến 16/2, doanh thu cao là bình thường" | `"tag_rules": {"TET_PEAK": {"condition": "order_date >= '2026-02-05' and order_date <= '2026-02-16'", "exclude_from": ["outliers"]}}` |
| "Chi nhánh nào trễ quá 3 ngày thì báo" | `"freshness": {"date_column": "order_date", "group_by": "branch", "max_lag_days": 3}` |
| "Đối chiếu với báo cáo chốt ngày, lệch quá 0,5% thì báo" | `"reconcile": {...}` |

**Hỏi thay vì đoán.** "Doanh thu phải hợp lý" không phải luật — hỏi con số. Một luật sai tệ hơn không có
luật: nó biến một phỏng đoán thành thứ trông như đã được khai.

Luật mới user khai trong lúc chat → ghi vào khối JSON **trước**, rồi chạy lại `assess`. Ghi sau thì bảng
vừa trình bày đã lạc hậu.

---

## Engine kiểm gì khi đọc luật

**Dừng** (sửa luật rồi chạy lại):

- JSON không hợp lệ (báo dòng, cột)
- `as_of` không phải `YYYY-MM-DD`; `staleness_days` không phải số dương
- `min`/`max` không phải số, hoặc `min > max`
- `pattern` không compile được
- `sentinels` không phải list số/chuỗi; `allowed_values` không phải list; `value_map` không phải
  `{chuỗi: chuỗi}`
- `date_order` khác `dayfirst`/`monthfirst`; `optional`/`case_sensitive` không phải `true`/`false`
- `row_rules`/`tag_rules` thiếu `condition`; tên tag sai quy tắc
- `freshness` thiếu `date_column`/`group_by`/`max_lag_days`; `reconcile` thiếu `reference`/`keys`/`measure`

**Chỉ cảnh báo** (vẫn chạy):

- Khoá lạ ở cấp trên cùng hoặc trong luật một cột (vd `minimum` thay vì `min`)
- `type` khác `identifier`
- Cột được khai luật nhưng không có trong file; `primary_key` / cột `freshness` không có trong file
- Đích của `value_map` không nằm trong `allowed_values`
- `exclude_from` có giá trị khác `outliers`/`sign`

Cảnh báo được in ra stderr và chép vào mục *Notes* của `log/assessment.md` — kiểm chính tả tên cột với
`log/profile.json` khi một luật có vẻ không có tác dụng.
