# Plan format — hợp đồng phê duyệt

Plan là kênh duy nhất giữa đánh giá và thực thi. `assess` ghi nó, người duyệt sửa nó, `clean` làm theo
nó. Không có đường nào khác để dữ liệu thay đổi.

## Mục lục

1. [Cấu trúc tổng](#cấu-trúc-tổng)
2. [Một action](#một-action)
3. [Kind](#kind)
4. [Status](#status)
5. [Thứ tự thực thi](#thứ-tự-thực-thi)
6. [Operations](#operations)
7. [Sửa plan](#sửa-plan)
8. [Cam kết và từ chối](#cam-kết-và-từ-chối)
9. [Manifest, validation, cleaning log](#manifest-validation-cleaning-log)

---

## Cấu trúc tổng

`<project>/log/plan.json`:

```json
{
  "plan_version": "2.0",
  "plan_id": "plan_20260929_123235",
  "skill_version": "3.0.0",
  "created_at": "2026-09-29T12:32:35",
  "policy": "conservative",
  "project": "/abs/path/proj",
  "source": {
    "path": "/abs/path/proj/data/raw/orders.csv",
    "name": "orders.csv",
    "format": ".csv",
    "sheet": null,
    "fingerprint": {"sha256": "3797d63e…", "rows": 457, "columns": ["order_id", "…"]}
  },
  "rules_summary": {
    "source": "proj/MEMORY.md",
    "primary_key": "order_id",
    "as_of": "2026-05-02",
    "staleness_days": null,
    "column_rules": ["city", "customer_age", "order_date", "phone", "promo_code"],
    "row_rules": ["revenue_equals_gross_minus_discount"],
    "tag_rules": ["RETURN", "TET_PEAK"],
    "freshness": {"date_column": "order_date", "group_by": "branch", "max_lag_days": 3},
    "reconcile": "data/raw/daily_close.csv"
  },
  "as_of_used": "2026-05-02",
  "notes": [
    {"dimension": "Completeness", "column": "promo_code", "severity": "info",
     "message": "'promo_code': optional column, 405 empty (expected)"}
  ],
  "actions": []
}
```

- `plan_version` **2.0** — plan của v2 (`1.0`) bị từ chối: operation và phase đã đổi.
- `source.fingerprint.sha256` được kiểm khi bắt đầu `clean`. File input đổi sau khi assess thì từ chối
  chạy — evidence trong plan không còn mô tả file. Chạy lại `assess`, hoặc `--force` nếu chắc chắn.
- `notes`: những điều cần biết mà không cần hành động (cột tùy chọn, tag khớp 0 dòng, tham chiếu không
  tìm thấy, cảnh báo khi đọc luật). Không duyệt được, không chạy.

---

## Một action

```json
{
  "action_id": "CMP-003",
  "dimension": "Completeness",
  "phase": "Completeness",
  "issue": "'customer_age' is 7.0% missing (32 rows); missing concentrated in branch=HN03 (97% of missing, 14% of rows)",
  "severity": "warning",
  "evidence": {
    "rows_affected": 32,
    "examples": [],
    "concentration": [
      {"column": "branch", "group": "branch=HN03", "value": "HN03",
       "missing_in_group": 31, "rows_in_group": 62,
       "share_of_missing": 0.9688, "share_of_rows": 0.1366}
    ]
  },
  "operation": "flag_missing",
  "params": {"column": "customer_age"},
  "kind": "ask",
  "risk": "low",
  "reversible": true,
  "rationale": "Phần thiếu dồn vào branch=HN03: dấu hiệu có lý do …",
  "status": "proposed"
}
```

| Trường | Nghĩa |
|---|---|
| `action_id` | Tiền tố theo chiều (`UNQ` `VAL` `CMP` `CNS` `ACC` `TML`) + số thứ tự, đánh theo thứ tự chạy. Manifest và dòng bị cách ly trỏ về nó |
| `dimension` | Chiều DAMA nêu ra vấn đề |
| `phase` | Chỗ chạy trong pipeline — quyết định thứ tự (xem dưới). `map_values` có dimension Consistency nhưng phase Normalize |
| `issue` | Phát hiện, một dòng (tiếng Anh, để khớp header bảng và log) |
| `evidence` | Số đếm và ví dụ chứng minh. **Không sửa.** Có thể thêm `concentration`, `deviations`, `formats`… |
| `operation` | Hàm sẽ chạy. Phải có trong registry. **Không sửa** |
| `params` | Tham số của hàm. Sửa được — xem [Sửa plan](#sửa-plan) |
| `kind` | `fix` / `flag` / `ask` |
| `risk` | `low` / `medium` / `high` |
| `reversible` | Giá trị gốc có còn trong file cleaned sau khi chạy không |
| `rationale` | Vì sao đề xuất, và cái giá của nó (tiếng Việt) |
| `status` | Trường duy nhất mà việc duyệt thay đổi |

---

## Kind

| Kind | Nghĩa | Ai quyết |
|---|---|---|
| `fix` | Sửa được, an toàn, có căn cứ (luật đã khai hoặc lỗi hiển nhiên) | Người duyệt; thường là "đồng ý" |
| `flag` | Chỉ thêm mã vào `Data_Flag`, giá trị không đổi | Người duyệt; rủi ro thấp |
| `ask` | Có thể là dữ liệu thật — cần hiểu nghiệp vụ | Chỉ người duyệt, sau khi nghe hậu quả |

`--policy balanced` chỉ duyệt trước action **không phải `ask`**, `risk: low`, `reversible: true`, thuộc
các operation `strip_whitespace`, `flag_rows`, `flag_outliers`, `flag_duplicate_keys`, `tag_rows`,
`tag_stale` (chỉ thêm thông tin). Action được duyệt kiểu này có `"approved_by": "policy:balanced"`.

---

## Status

| Giá trị | Tác dụng |
|---|---|
| `proposed` | **Bỏ qua.** Mặc định. Chưa quyết nghĩa là chưa làm |
| `approved` | Chạy |
| `rejected` | Bỏ qua, ghi là rejected trong log |

Giá trị khác → dừng trước khi làm gì. Không có "maybe", và im lặng không bao giờ là đồng ý.

---

## Thứ tự thực thi

Action chạy theo `phase`, không theo thứ tự xuất hiện trong file; trong một phase, theo thứ tự
operation cố định:

```
Normalize     strip_whitespace → map_values
Uniqueness    quarantine_exact_duplicates → quarantine_near_duplicates → flag_duplicate_keys
Validity      nullify_value → flag_rows
Completeness  treat_tokens_as_missing → quarantine_rows → drop_column → impute_missing / flag_missing
Consistency   standardize_dates → flag_rows (row rules)
Accuracy      tag_rows → flag_outliers → acknowledge (reconcile)
Timeliness    flag_outliers (future) → tag_stale → acknowledge (freshness)
```

Gộp chính tả chạy **trước** khử trùng: `HCM` và `TP.HCM` chỉ trùng sau khi gộp. Chuẩn hoá ngày chạy
trước luật và tag để so ngày đúng. Tag chạy trước ngoại lai để dòng có tag được loại khỏi thống kê.

---

## Operations

Chỉ có những operation này. Operation lạ làm dừng cả lần chạy thay vì bị bỏ qua, để lỗi gõ không bao
giờ trông giống một action bị từ chối.

| Operation | Làm gì | Reversible | Mã `Data_Flag` / ghi chú |
|---|---|---|---|
| `strip_whitespace` | Cắt khoảng trắng một cột | yes | — |
| `map_values` | Thay các cách viết theo `params.mapping` `{giá trị đã strip: đích}` | no | `source`: `declared` hoặc `most_frequent` |
| `quarantine_exact_duplicates` | Chuyển dòng trùng ra quarantine | yes | `compare`: `normalized` (mặc định) hoặc `raw`; không đụng dòng rỗng |
| `quarantine_near_duplicates` | Chuyển dòng giống hệt trừ khoá | yes | `exclude_columns` là khoá |
| `flag_duplicate_keys` | Gắn cờ mọi dòng có khoá lặp | yes | `DUP_KEY:<cột>`; `mode: "quarantine"` thì cách ly bản lặp sau bản đầu |
| `nullify_value` | Làm trống một sentinel | no | `SENTINEL:<cột>` |
| `flag_rows` | Gắn cờ dòng thoả `predicate` | yes | `pattern_fail` → `PATTERN` · `not_in_allowed` → `NOT_ALLOWED` · `out_of_range` → `OUT_OF_RANGE` · `invalid_date` → `INVALID_DATE` · `rule_violation` → `RULE:<tên>` |
| `treat_tokens_as_missing` | Đổi token mơ hồ thành ô trống | **no** | Không bao giờ được duyệt trước |
| `quarantine_rows` | Chuyển dòng thoả `predicate` ra quarantine | yes | `all_missing` · `missing` (khoá thiếu); các predicate của `flag_rows` cũng dùng được |
| `drop_column` | Bỏ một cột | **no** | |
| `impute_missing` | Điền **chỉ** ô trống | **no** | `IMPUTED:<cột>`; `method`: `median`, `mode`, `constant` (+ `value`) |
| `flag_missing` | Gắn cờ ô trống, không điền | yes | `MISSING:<cột>` |
| `standardize_dates` | Viết lại ngày thành `YYYY-MM-DD` | **no** | `order`: `dayfirst` / `monthfirst` / `iso`; giá trị không đọc được giữ nguyên |
| `tag_rows` | Gắn tag cho dòng thoả `condition` | yes | tên tag |
| `flag_outliers` | Gắn cờ ngoài `[lower, upper]`, hoặc sau `as_of` | yes | `OUTLIER` / `NEGATIVE` (`sign_anomaly`) / `FUTURE` (`future_date`); **không bao giờ sửa giá trị** |
| `tag_stale` | Gắn cờ bản ghi trước `cutoff` | yes | `STALE` |
| `acknowledge` | Ghi nhận một phát hiện, không đổi dữ liệu | yes | Ghi vào manifest + `cleaning_log.md` (*Acknowledged findings*) |
| `manual_review` | Không duyệt được | — | Đánh dấu cần người xử lý trước (luật lỗi cú pháp) |

v2 → v3: `normalize_case` được thay bằng `map_values`; `quarantine_duplicate_keys` thành
`flag_duplicate_keys` (`mode: "quarantine"` để cách ly); `flag_rows`, `tag_rows`, `acknowledge` là mới;
các cột `<col>__was_missing`, `<col>__flag`, `<col>__stale`, `<col>__was_sentinel` được thay bằng
một cột `Data_Flag`.

---

## Sửa plan

Duyệt một action, từ chối phần còn lại:

```python
import json
path = "<project>/log/plan.json"
plan = json.load(open(path, encoding="utf-8"))
for action in plan["actions"]:
    action["status"] = "approved" if action["action_id"] == "UNQ-001" else "rejected"
json.dump(plan, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
```

`params` sửa được khi người duyệt muốn làm khác đề xuất:

```json
{"action_id": "CNS-003", "operation": "standardize_dates",
 "params": {"column": "order_date", "order": "dayfirst"}, "status": "approved"}

{"action_id": "UNQ-003", "operation": "flag_duplicate_keys",
 "params": {"column": "order_id", "mode": "quarantine", "keep": "first"}, "status": "approved"}

{"action_id": "CMP-002", "operation": "impute_missing",
 "params": {"column": "discount", "method": "constant", "value": "0"}, "status": "approved"}

{"action_id": "CNS-002", "operation": "map_values",
 "params": {"column": "category", "mapping": {"Do uong": "Đồ uống"}, "source": "most_frequent"},
 "status": "approved"}
```

**Sửa `status` và `params`. Không bao giờ sửa `operation` hay `evidence`** — evidence là bản ghi của
điều đã thật sự tìm thấy. Muốn một luật mới có hiệu lực thì ghi vào khối JSON của `MEMORY.md` và chạy
lại `assess`, đừng tự thêm action bằng tay.

---

## Cam kết và từ chối

`clean` **từ chối bắt đầu** (trước khi sao lưu hay ghi bất cứ gì) khi:

- `plan_version` không phải `2.0`
- hash của file input khác `source.fingerprint.sha256` (trừ khi `--force`)
- có action mang status ngoài ba giá trị trên
- một action đã duyệt dùng operation không tồn tại, là `manual_review`, hoặc là `standardize_dates`
  còn `order: "REQUIRES_DECISION"`

`clean` **dừng giữa chừng** khi:

- một action đã duyệt thiếu tham số bắt buộc, hoặc trỏ tới cột không có
- `impute_missing` không tính được giá trị điền
- điều kiện của tag/luật không chạy được lúc clean

`clean` **không bao giờ**: ghi vào `data/raw/`, xoá dòng (chỉ cách ly), sửa giá trị trong một thao tác
gắn cờ, làm trống một ngày không đọc được.

---

## Manifest, validation, cleaning log

`log/action_manifest.json` ghi, cho từng action đã chạy: `rows_before`, `rows_after`, cột thêm/bớt, và
`effect` đo thật (`rows_changed`, `rows_flagged`, `rows_quarantined`, `flag`, `unparsed_kept`…). Mục
`summary` có sẵn số cho bước tóm tắt: `rows_in`, `rows_out`, `rows_quarantined`,
`quarantined_by_action`, `rows_with_data_flag`, `data_flag_counts`, `columns_changed`. Mục `outputs`
ghi đường dẫn các file (tương đối với project).

Validation gate (`log/validation.json`):

| Check | Fail khi |
|---|---|
| `row_reconciliation` | cleaned + quarantined ≠ original |
| `untouched_columns_unchanged` | một cột không có thao tác **sửa giá trị** nào nhắm tới mà vẫn đổi (so theo từng dòng còn lại) — thao tác gắn cờ cũng phải để giá trị yên |
| `no_undeclared_columns` | xuất hiện cột mà không action nào khai (`Data_Flag` được khai bởi action gắn cờ) |
| `no_undeclared_column_loss` | mất cột mà không có `drop_column` |
| `primary_key_unique` | còn khoá lặp **không** mang `DUP_KEY:<khoá>` (chỉ khi có `primary_key`) |
| `existing_flags_preserved` | một mã `Data_Flag` có sẵn trong input bị mất (chỉ khi input đã có `Data_Flag`) |
| `all_approved_executed` | một action đã duyệt không chạy |
| `no_unapproved_execution` | có thứ chạy mà không được duyệt |

Gate FAIL → exit code 2. File cleaned vẫn được ghi để xem, nhưng **không được coi là xong**.

`python scripts/dq.py validate --project <project>` in lại gate và thêm check `files_on_disk`: file
cleaned/quarantine còn tồn tại và có đúng số dòng như manifest.

`log/cleaning_log.md` là bản người đọc, **nối thêm** một mục `## Run` mỗi lần `clean`: action đã chạy
(số dòng sửa / gắn cờ / cách ly), *Acknowledged findings*, action không chạy kèm status, bảng mã
`Data_Flag`, đối chiếu số dòng, các check, đường dẫn output. Skill phân tích phía sau đọc mục `## Run`
cuối cùng.
