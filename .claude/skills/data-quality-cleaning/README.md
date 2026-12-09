# data-quality-cleaning v3.1.0

**v3.1.0 (2026-10-02):** `primary_key` nhận danh sách cột (khoá ghép, vd `["date", "campaign_id"]`): kiểm trùng
đồng thời mọi cột, mã cờ `DUP_KEY:date+campaign_id`, gate `primary_key_unique` hiểu khoá ghép; cột trong khoá ghép
giữ vai trò của nó. Bước 1 của SKILL.md nhận project là thư mục có `data/raw/` (chưa có `MEMORY.md` thì tạo từ mẫu),
khớp với workspace học viên tự dựng (`analytics-workspace/sales`, `marketing`). Test: 101 (thêm `TestCompositeKey`).

Skill làm sạch dữ liệu của AIDA Buổi 2, gộp hai bản trước đó:

- **Lõi** của `docs/syllabus/AIDA/B2/data-cleaning-v2/` — engine `dq.py`, hợp đồng plan file, 36 test.
- **Luồng OS** của `docs/syllabus/AIDA/B3/skills/data-cleaning/` — workspace → project, `MEMORY.md`,
  `data/raw · backup · cleaned`, `log/`, lời văn tiếng Việt. Code `clean.py` của bản này **không**
  được dùng lại (coi `NA`/`-`/`?` là thiếu, mặc định `dayfirst`, strip sau khi khử trùng).

Hai bản gốc không bị sửa. Spec: `03-sessions/b02/spec/spec-skill-data-quality-cleaning.md`.

---

## Giữ nguyên từ v2

```
assess  ──►  log/plan.json   (mỗi thay đổi = 1 action: action_id, kind, status: "proposed")
                 │
             người duyệt     (approved / rejected / chỉnh params)
                 │
clean   ──►  chỉ chạy action "approved"  ──►  validation gate (FAIL → exit 2)
```

Plan là hợp đồng, status lạ thì dừng, file input đổi sau assess thì dừng (fingerprint). Không xoá —
dòng bị loại vào quarantine kèm `action_id` + lý do. Sao lưu trước mọi thay đổi. Token mơ hồ không bao
giờ tự coi là thiếu. Thứ tự ngày suy ra từ dữ liệu. Chuẩn hoá chạy trước khử trùng.

---

## Ánh xạ: thay đổi v2 → v3 → test ghim

`test_dq.py` = 36 test của v2, không bỏ test nào: 4 test đổi kỳ vọng hành vi (`Data_Flag` thay cột cờ
riêng ×2, tên phase `Normalize`, ngày không parse được giữ nguyên thay vì dừng), 8 test chỉ đổi đường
dẫn output sang bố cục OS. `test_dq_v3.py` = 59 test cho hành vi mới. Tổng 95.

| # | v2 | v3 | Test |
|---|---|---|---|
| 1 | Output ở `backup/`, `cleaned/`, `quarantine/`, `reports/` của thư mục chạy | Bố cục OS: `data/backup`, `data/cleaned`, `data/quarantine` (chỉ khi có dòng cách ly), `log/`. `--project` tự nhận từ `<project>/data/raw/<file>`. Không bao giờ ghi vào `data/raw/`. File quarantine cũ bị xoá khi lần chạy mới không cách ly gì | `TestOsLayout` (7) · đường dẫn mới trong `TestPipelineOrder`, `TestApprovalGate`, `TestQuarantineAndAudit` |
| 2 | `--rules rules.json` | `--rules` nhận `.json` **hoặc** `MEMORY.md` (khối ` ```json ` đầu tiên dưới heading *Business rules*). Khoá lạ → cảnh báo; JSON lỗi → dừng, báo dòng/cột trong file | `TestRulesFromMemory` (7) |
| 3 | Schema: `primary_key`, `staleness_days`, `column_rules`, `row_rules` | Thêm `as_of`, `sentinels`, `type: identifier`, `value_map`, `optional`, `date_order`, `tag_rules`, `freshness`, `reconcile` | các class bên dưới |
| 4 | Range và sentinel là Accuracy; row rule vi phạm → quarantine | Range, sentinel, pattern, allowed, ngày không tồn tại là **Validity** và chỉ gắn cờ; row rule → `flag_rows` (`RULE:<tên>`) | `TestRangeAndSentinelAreValidity` (3) |
| 5 | Mỗi thao tác một cột cờ riêng (`__was_missing`, `__flag`, `__stale`, `__was_sentinel`) | **Một** cột `Data_Flag`, mã nối bằng `;`, không lặp, giữ thứ tự; chạy lần 2 nối thêm, gate `existing_flags_preserved` | `TestDataFlag` (3) · `test_flag_column_marks_imputed_rows`, `test_outliers_are_flagged_never_modified` |
| 6 | `normalize_case` (chỉ hoa/thường, theo số đông) | `map_values` theo **fold key** (bỏ dấu, `đ→d`, hoa/thường, dấu câu): có `allowed_values`/`value_map` → `fix`; không khai → số đông, `ask`. Chạy ở pha Normalize, trước khử trùng | `TestFoldKeyMapping` (4) |
| 7 | Cột ngày trộn ISO + `DD/MM` bị xếp là text; cột mơ hồ bị xếp là categorical nên `REQUIRES_DECISION` **không bao giờ** được đề xuất | Nhận cột ngày theo **hình dạng**; mỗi nhóm parse theo định dạng của nó; thứ tự D/M chỉ suy từ nhóm có dấu phân cách hoặc `date_order` | `TestMixedDates` (4) |
| 8 | `standardize_dates` gặp giá trị không parse được → dừng cả lần chạy | Ngày không tồn tại (`30/02/2026`) → `INVALID_DATE`, **giữ nguyên chuỗi**; chỉ dừng khi còn `REQUIRES_DECISION` | `TestInvalidDates` (1) · `test_standardize_refuses_to_discard_unparseable` |
| 9 | Thiếu ≤50% → luôn đề xuất `impute_missing`; dòng rỗng làm mọi cột "thiếu" | `optional` → chỉ ghi Notes; kiểm **thiếu tập trung** trước khi điền; thiếu ≤5% không tập trung và kiểu rõ → điền (`fix`); còn lại `flag_missing` (`ask`); mỗi chiều đo trên khung đã trừ dòng trùng/rỗng | `TestCompleteness` (6) |
| 10 | Tết, hàng trả lại bị báo ngoại lai / số âm | `tag_rules` chạy đầu Accuracy, `exclude_from` loại dòng khỏi thống kê ngoại lai / số âm | `TestTags` (3) · `TestEvalDates.test_tet_peak_tag_through_assess` |
| 11 | Không đối chiếu nguồn ngoài | `reconcile` → một action `acknowledge` (tối đa 10 nhóm lệch trong evidence) | `TestReconcile` (2) |
| 12 | Không kiểm nhóm bị trễ | `freshness` → `acknowledge` mỗi nhóm trễ | `TestFreshness` (1) |
| 13 | Mọi phép so ngày dùng `now()` | `as_of` thay cho `now()` ở future, staleness, freshness | `TestAsOf` (3) |
| 14 | Khoá trùng → `quarantine_duplicate_keys` | `flag_duplicate_keys` (`DUP_KEY:<cột>`); `params.mode: "quarantine"` để cách ly; gate chấp nhận khoá lặp đã gắn cờ | `TestDuplicateKeys` (3) |
| 15 | — | `acknowledge`: duyệt được, không đổi dữ liệu, ghi vào manifest + `cleaning_log.md`. `manual_review` vẫn không duyệt được | `TestAcknowledge` (2) |
| 16 | `eval_frame` bỏ qua cột ngày trộn định dạng | `eval_frame` parse từng giá trị, nên `order_date >= '2026-02-05'` đúng cả trên cột trộn; ô không ép kiểu được không bao giờ là vi phạm | `TestEvalDates` (3) · `TestRowRules` |
| 17 | Bảng: `… \| Risk \| Reversible \| Status` | Thêm `kind` (`fix`/`flag`/`ask`); bảng `\| Action ID \| Dimension \| Issue \| Rows \| Operation \| Kind \| Risk \| Status \|`; ID đánh theo thứ tự chạy | `test_assessment_table_has_kind_column` · `TestPlanOrder` (1) |
| 18 | `--policy balanced` duyệt trước thao tác low-risk | Như cũ, nhưng không bao giờ duyệt trước action `ask` hay thao tác sửa giá trị | `TestPolicy` (1) |
| 19 | Rationale tiếng Anh; SKILL.md tiếng Anh | Rationale và SKILL.md tiếng Việt; `issue`, header bảng, mã `Data_Flag` giữ tiếng Anh | `TestSkillDocs` (2): description ≤200 ký tự, <500 dòng, mọi lệnh trong tài liệu khớp argparse |
| 20 | pandas bất kỳ | Chạy trên pandas 2.x và 3.x; stdout/stderr UTF-8 | cả bộ test chạy trên 2.2.3 và 3.0.3 |

### Lỗi mới phát hiện trong lúc build

| Lỗi | Bối cảnh | Test |
|---|---|---|
| Cột tiền unique bị coi là mã | v2 coi cột số nguyên unique ≥98% là `identifier`. Ở v3 identifier được loại khỏi kiểm ngoại lai, nên `revenue` trong một fixture nhỏ bị tắt kiểm ngoại lai **trong im lặng**. Sửa: số nguyên chỉ là mã khi còn **dày** (giá trị dồn trong khoảng ≈ số dòng) | `TestIdentifierDensity` (3) |
| Số âm bị báo hai lần | Cột có `min: 0` báo số âm vừa `OUT_OF_RANGE` (Validity) vừa `NEGATIVE` (Accuracy). Sửa: có `min` thì bỏ kiểm số âm | `test_declared_min_replaces_sign_check` |
| `REQUIRES_DECISION` không bao giờ tới được qua `assess` (v2) | Cột mọi giá trị ≤12/12 không parse được theo ISO nên bị xếp categorical | `test_undecidable_order_reaches_requires_decision` |
| Tài liệu v2 nói pandas eval không có `abs()` | Thực tế có (đã kiểm trên pandas 2.2 và 3.0); ví dụ trong `business_rules.md` đã sửa | — |

---

## Cấu trúc

```
data-quality-cleaning/
├── SKILL.md                     chỉ thị cho model (tiếng Việt, 8 bước)
├── README.md                    file này
├── requirements.txt
├── scripts/dq.py                profile · assess · clean · validate
├── references/
│   ├── quality_dimensions.md    6 chiều DAMA, ranh giới giữa các chiều, chỉ những gì code làm
│   ├── business_rules.md        schema khối JSON trong MEMORY.md, ví dụ từng khoá
│   └── plan_format.md           hợp đồng phê duyệt: kind, operations, gate
├── assets/MEMORY.template.md    MEMORY.md cho project mới (khối JSON rỗng, hợp lệ)
└── tests/
    ├── test_dq.py               36 test giữ từ v2
    └── test_dq_v3.py            test cho hành vi v3
```

## Chạy

```bash
python scripts/dq.py profile  --input <project>/data/raw/<file>
python scripts/dq.py assess   --input <project>/data/raw/<file> --rules <project>/MEMORY.md
#   sửa <project>/log/plan.json: status -> approved / rejected
python scripts/dq.py clean    --input <project>/data/raw/<file>
python scripts/dq.py validate --project <project>
```

File không nằm trong `data/raw/` thì thêm `--project <project>`. Cờ đường dẫn tường minh của v2 vẫn
còn cho test và trường hợp đặc biệt: `profile --out`, `assess --out-plan --out-profile --out-markdown`,
`clean --plan`.

Test — bắt buộc chạy sau mọi thay đổi `dq.py`, từ thư mục skill:

```bash
python -m unittest discover -s tests -v
```

## Còn lại chưa làm

Chi tiết ở cuối `references/quality_dimensions.md`. Ngắn gọn: không kiểm MCAR/MAR/MNAR, không sửa lỗi gõ
bằng khoảng cách chuỗi, không đo Currency, không chuẩn hoá dấu phân cách nghìn (`150.000` bị đọc là
150), không parse múi giờ, một sheet mỗi lần chạy, không có PII.

## Với buổi dạy

Hợp đồng vẫn gói trong một câu:

> AI ghi kế hoạch ra file → bạn duyệt file → AI chỉ làm đúng những gì bạn duyệt.

Ba điểm mới dạy được trên bất kỳ dataset bán lẻ nào có vài chi nhánh và một báo cáo chốt ngày:

1. **Hỏi "vì sao thiếu" trước "thiếu bao nhiêu".** Khi một cột thiếu dồn vào một chi nhánh hay một
   tháng, engine không đề xuất điền — chỉ gắn `MISSING` và nêu nhóm đó trong issue.
2. **Validity khác Accuracy.** `customer_age = 150` vi phạm luật (Validity); tổng `revenue` lệch
   `daily_close.csv` là nghi ngờ về thực tế (Accuracy) — và chỉ được `acknowledge`, không được "sửa".
3. **Khai luật biến `ask` thành `fix`.** Chưa khai `allowed_values` thì gộp tên thành phố là `ask`
   (theo số đông); khai rồi chạy lại `assess`, cùng action đó thành `fix`.
