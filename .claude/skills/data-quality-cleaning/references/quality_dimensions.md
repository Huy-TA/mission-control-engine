# Sáu chiều chất lượng — engine kiểm gì, bằng cách nào

Khung sáu chiều theo **DAMA UK, "The Six Primary Dimensions for Data Quality Assessment" (2013)** —
cùng khung với slide Buổi 2.

> Mọi thứ dưới đây có thật trong `scripts/dq.py`. Check nào không có trong file này thì engine không
> làm. Bản v1 của skill từng mô tả những phát hiện không tồn tại trong code (MCAR, sửa lỗi gõ bằng
> Levenshtein, kiểm đơn vị…), và người dùng tin rằng báo cáo sạch nghĩa là dữ liệu sạch. Danh sách
> những gì **không** làm nằm ở [cuối file](#không-làm).

## Mục lục

1. [Bảng tổng hợp](#bảng-tổng-hợp)
2. [Ranh giới giữa các chiều](#ranh-giới-giữa-các-chiều)
3. [Engine đo trên khung dữ liệu nào](#engine-đo-trên-khung-dữ-liệu-nào)
4. [Kiểu và vai trò cột](#kiểu-và-vai-trò-cột)
5. [Uniqueness](#1-uniqueness) · [Validity](#2-validity) · [Completeness](#3-completeness) ·
   [Consistency](#4-consistency) · [Accuracy](#5-accuracy) · [Timeliness](#6-timeliness)
6. [Kind và cột Data_Flag](#kind-và-cột-data_flag)
7. [Không làm](#không-làm)

---

## Bảng tổng hợp

| Chiều | Engine phát hiện | Operation mặc định |
|---|---|---|
| **Uniqueness** | dòng trùng hoàn toàn (so trên bản chuẩn hoá) · dòng giống hệt trừ cột key · key trùng mà nội dung khác | trùng hoàn toàn → `quarantine_exact_duplicates`; giống trừ key → `quarantine_near_duplicates`; key trùng → `flag_duplicate_keys` (gắn cờ; người duyệt có thể đổi `params.mode` sang `quarantine`) |
| **Validity** | sai `pattern` · ngoài `allowed_values` (sau khi đã map) · ngoài `min`/`max` · sentinel (`999`…) · ngày không tồn tại (`30/02/2026`) | `flag_rows` (sentinel: `nullify_value`) |
| **Completeness** | token mơ hồ · key thiếu · cột thiếu >50% · thiếu ≤5% · thiếu 5–50% · dòng rỗng | xem [mục 3](#3-completeness) |
| **Consistency** | cùng một giá trị viết nhiều kiểu (`HCM`/`TP.HCM`, `Đồ uống`/`Do uong`) · cột ngày không ISO hoặc trộn 2 định dạng · vi phạm `row_rules` | `map_values` · `standardize_dates` · `flag_rows` |
| **Accuracy** | ngoại lai thống kê (IQR / modified z) · số âm hiếm · lệch so với nguồn tham chiếu (`reconcile`) | `flag_outliers` · `acknowledge` |
| **Timeliness** | ngày sau `as_of` · nhóm bị trễ (`freshness`) · bản ghi cũ hơn `staleness_days` | `flag_outliers` (FUTURE) · `acknowledge` · `tag_stale` |

Đổi so với v2: range và sentinel chuyển từ Accuracy sang **Validity**; biến thể chữ chuyển từ
Validity sang **Consistency**; row rules vẫn là Consistency nhưng mặc định **gắn cờ** thay vì cách ly.

---

## Ranh giới giữa các chiều

Ba cặp hay bị nhầm. Phân loại đúng quan trọng vì nó quyết định câu hỏi đặt cho người duyệt.

### Validity vs Accuracy

| | Validity | Accuracy |
|---|---|---|
| Hỏi gì | Giá trị có **đúng dạng, đúng miền** đã khai không? | Giá trị có **khớp thực tế** không? |
| Cần gì để kiểm | Chỉ cần luật: regex, danh sách, khoảng, lịch | Cần một nguồn khác (báo cáo chốt ngày) hoặc suy luận thống kê |
| Ví dụ | `customer_age = 150` khi luật là 16–100 · `30/02/2026` | `customer_age = 35` nhưng khách thật 53 tuổi · tổng doanh thu HN01 lệch báo cáo chốt ngày 4,8% |

Giá trị **hợp lệ** vẫn có thể **sai**: `35` qua được mọi luật nhưng không đúng với người thật. Vì vậy
ngoài khoảng đã khai là Validity (vi phạm luật do người đặt), còn ngoại lai thống kê và lệch so với
nguồn tham chiếu là Accuracy (nghi ngờ về thực tế). Sentinel (`999` = "không rõ") là Validity: nó
không phải một tuổi, nó là một mã.

### Timeliness vs Currency

| | Timeliness | Currency |
|---|---|---|
| Hỏi gì | Dữ liệu có **đến kịp** không — độ trễ giữa sự kiện và lúc có trong file? | Giá trị có **còn đúng ở hiện tại** không? |
| Ví dụ | HN07 dừng ở 19/04 trong khi file chạy tới 30/04 · ngày giao dịch sau ngày trích xuất | Địa chỉ khách đã chuyển nhà · giá niêm yết đã đổi |

Engine chỉ đo **Timeliness**: so ngày với `as_of` (ngày trích xuất), với `staleness_days`, và giữa
các nhóm (`freshness`). **Currency không đo được từ một file** — muốn biết địa chỉ còn đúng không phải
có nguồn mới hơn. DAMA 2013 xếp Currency vào bên trong Timeliness; skill giữ tên Timeliness và nói rõ
phần nào không đo.

### Consistency vs Validity

`HCM` và `TP.HCM` là **cùng một giá trị viết hai kiểu** → Consistency (`map_values`). `Đà Nẵng` trong
cột chỉ cho phép `Hà Nội`, `TP.HCM` là **giá trị ngoài miền** → Validity (`NOT_ALLOWED`). Engine
gộp biến thể trước, rồi mới kiểm danh sách — nếu không, mọi `HCM` sẽ bị báo "ngoài danh sách".

---

## Engine đo trên khung dữ liệu nào

Mỗi chiều được đo trên đúng khung dữ liệu nó sẽ gặp lúc `clean`, để số trong plan khớp số trong log:

1. **Normalize** được mô phỏng trước: cắt khoảng trắng, áp các `map_values` đề xuất.
2. **Uniqueness** đo trên khung đó. Dòng trùng hoàn toàn và dòng rỗng hoàn toàn được để riêng.
3. **Validity** đo trên phần còn lại.
4. Sentinel đã khai được làm trống (như khi `nullify_value` chạy), rồi **Completeness, Consistency,
   Accuracy, Timeliness** đo tiếp.

Nhờ vậy hai dòng rỗng không làm mọi cột "thiếu 0,4%", và một dòng trùng không bị đếm hai lần trong
tổng đối chiếu. Action `ask` (gần trùng, thiếu khoá) **không** được trừ trước, vì người duyệt có thể
từ chối.

Thứ tự chạy lúc `clean`, dùng chung cho mọi plan:

```
Normalize (strip, map_values) → Uniqueness → Validity → Completeness
  → Consistency (dates, row rules) → Accuracy (tags, outliers, sign, reconcile) → Timeliness
```

Gộp chính tả chạy **trước** khử trùng: hai dòng chỉ khác `HCM`/`TP.HCM` chỉ là trùng sau khi gộp.
Chuẩn hoá ngày chạy trước luật và tag, để `order_date >= '2026-02-05'` so trên ngày thật.

---

## Kiểu và vai trò cột

Engine suy ra từ **dữ liệu**, không từ tên cột. v1 khớp chuỗi con trong tên tiếng Anh nên `paid` và
`valid_flag` bị coi là ID (vì có "id"), còn khoá thật `cust_ref` không được kiểm.

**`type`**: `numeric` (≥95% parse ra số) · `boolean` · `datetime` (≥90% giá trị **có hình dạng ngày**,
kể cả khi trộn định dạng hoặc chưa quyết được thứ tự) · `categorical` (`n_unique ≤ max(20, √n)`) ·
`mixed_numeric` · `text` · `empty`. Khai `date_order` cho một cột thì cột đó luôn là `datetime`.

**`role`**:

| Role | Điều kiện |
|---|---|
| `identifier` | unique ≥98%, thiếu ≤2%, và nếu là số thì phải **nguyên và dày** (giá trị dồn trong khoảng ≈ số dòng, như `100001…100200`); hoặc chuỗi số có số 0 đứng đầu / cùng độ dài ≥9 (điện thoại, MST); hoặc khai `type: "identifier"` / `primary_key` |
| `timestamp` | type `datetime` |
| `measure` | type `numeric` |
| `dimension` | type `categorical` |
| `boolean` | type `boolean` |
| `text` | còn lại |

Điều kiện "dày" là bắt buộc: `revenue` cũng gần-unique. Nếu chỉ lấy unique làm bằng chứng thì cột
tiền bị xếp là mã số, và bước tìm ngoại lai **tự tắt** trên đúng cột quan trọng nhất — sai mà log vẫn
xanh. Cột `identifier` được loại khỏi kiểm ngoại lai, số âm và sentinel đoán, và không bao giờ bị điền.

Khoá dùng cho Uniqueness: `primary_key` nếu đã khai (một cột, hoặc danh sách cột khi khoá ghép); nếu không,
mọi cột `identifier` suy ra từ dữ liệu có unique ≥98%.

---

## 1. Uniqueness

*Mỗi dòng có đại diện đúng một sự vật không?*

| Phát hiện | Cách đo | Operation | Kind | Risk |
|---|---|---|---|---|
| Dòng trùng hoàn toàn | `duplicated()` trên bản đã cắt khoảng trắng, hạ chữ thường, gộp chính tả; bỏ qua `Data_Flag` và dòng rỗng | `quarantine_exact_duplicates` | fix | medium |
| Gần trùng | giống hệt ở mọi cột trừ khoá | `quarantine_near_duplicates` | ask | high |
| Khoá trùng, nội dung khác | giá trị lặp trong cột khoá (khoá ghép: lặp đồng thời mọi cột), sau khi đã trừ dòng trùng hoàn toàn | `flag_duplicate_keys` → `DUP_KEY:<cột>` (khoá ghép: `DUP_KEY:<cột_a>+<cột_b>`) | flag | low |

Khoá trùng **không** bị cách ly mặc định: `order_id` lặp 3 lần thường là một đơn 3 dòng hàng — cách
ly là mất hai phần ba đơn hàng. Gắn cờ để bước phân tích biết phải khử trùng khi đếm. Muốn cách ly: đổi
`params.mode` thành `"quarantine"` trước khi duyệt. Validation gate kiểm `primary_key_unique`: khoá
lặp còn lại phải mang `DUP_KEY` — từ chối action này mà khoá vẫn lặp thì gate FAIL.

Gần trùng quan trọng khi nhập lại dữ liệu sinh khoá mới: dòng trùng thật nhưng khoá khác nhau, nên so
khớp hoàn toàn không thấy gì.

---

## 2. Validity

*Giá trị có đúng dạng và đúng miền không?* Chỉ kiểm khi có luật, trừ ngày không tồn tại.

| Phát hiện | Luật | Operation | Mã | Kind |
|---|---|---|---|---|
| Khoảng trắng đầu/cuối | — (luôn kiểm) | `strip_whitespace` (pha Normalize) | — | fix |
| Sai định dạng | `pattern` | `flag_rows` / `pattern_fail` | `PATTERN:<cột>` | flag |
| Ngoài danh sách | `allowed_values` (so theo fold key, sau khi map) | `flag_rows` / `not_in_allowed` | `NOT_ALLOWED:<cột>` | flag |
| Ngoài khoảng | `min` / `max` | `flag_rows` / `out_of_range` | `OUT_OF_RANGE:<cột>` | flag |
| Sentinel đã khai | `sentinels` | `nullify_value` | `SENTINEL:<cột>` | fix |
| Sentinel đoán | số tròn (`999`, `-1`, `9999`…) lặp ≥2 lần, <25% | `nullify_value` | `SENTINEL:<cột>` | ask |
| Ngày không tồn tại | — (mọi cột ngày) | `flag_rows` / `invalid_date` | `INVALID_DATE:<cột>` | flag |

Vi phạm luật **không bao giờ** làm mất dòng. Luật do người khai và người khai cũng sai — một khoảng gõ
nhầm `16–10` mà được phép xoá sẽ dọn sạch bảng trong một lần chạy.

Giá trị sentinel không bị tính lại là "ngoài khoảng", và token mơ hồ (`-`, `?`) không bị tính là "sai
định dạng" — mỗi vấn đề chỉ hiện một lần trong bảng. Sentinel đoán chỉ đề xuất cho cột số đo có ≥20
giá trị và chưa khai `sentinels`.

---

## 3. Completeness

*Giá trị lẽ ra phải có thì có không?*

### Hai loại "thiếu"

**Chắc chắn thiếu** — tự áp dụng: `""`, `null`, `NULL`, `Null`, `None`, `NONE`, `N/A`, `n/a`, `#N/A`,
`NaN`, `nan`.

**Mơ hồ** — chỉ báo, không bao giờ tự áp dụng: `NA`, `na`, `-`, `--`, `?`, `.`, `none`, `missing`,
`MISSING`, `TBD`, `tbd`, `unknown`, `UNKNOWN`, `N.A.`. `NA` là North America, `-` có thể là ký hiệu
thật, `?` có thể là câu trả lời khảo sát. Đổi chúng thành thiếu cần duyệt `treat_tokens_as_missing`
(ask, high).

### Xử lý giá trị thiếu

| Tình huống | Operation | Kind |
|---|---|---|
| Cột khai `optional: true` | không đề xuất gì; *Notes* ghi "optional column, N empty (expected)" | — |
| Cột khoá thiếu giá trị | `quarantine_rows` / `missing` | ask |
| Thiếu > 50% | `drop_column` (rationale: "nếu là cột tùy chọn, từ chối và khai `optional: true`") | ask |
| Thiếu ≤ 5%, **không tập trung**, kiểu `numeric` / `categorical` / `boolean` | `impute_missing` (median / mode) → `IMPUTED:<cột>` | fix |
| Thiếu ≤ 5% nhưng tập trung, hoặc thiếu 5–50%, hoặc chưa rõ kiểu, hoặc cột định danh | `flag_missing` → `MISSING:<cột>` | ask |
| Dòng rỗng hoàn toàn | `quarantine_rows` / `all_missing` | fix |

### Kiểm tập trung trước khi đề xuất điền

Với mỗi cột có ≥5 ô thiếu, engine xét từng **cột ít giá trị** (2–30 giá trị khác nhau) và **tháng**
của cột ngày chính (`freshness.date_column`, không có thì cột ngày nhiều giá trị nhất). Một nhóm chứa
**≥60% số ô thiếu** trong khi chỉ chiếm **≤25% số dòng** là tập trung. Kết quả vào `issue`:

```
'customer_age' is 7.0% missing (32 rows); missing concentrated in branch=HN03 (97% of missing, 14% of rows)
```

và vào `evidence.concentration` (tối đa 3 nhóm). Thiếu tập trung nghĩa là có lý do — một chi nhánh
không nhập, một đợt lỗi hệ thống — nên điền median sẽ xoá mất chính phát hiện đó. Hỏi "vì sao thiếu"
trước "thiếu bao nhiêu".

**Điền không trung tính.** Median và mode làm hẹp phương sai và kéo tương quan về 0 — đúng những thống
kê buổi sau dùng — và giả định giá trị thiếu ngẫu nhiên, điều engine không kiểm. Ô được điền luôn mang
`IMPUTED:<cột>`.

---

## 4. Consistency

*Cùng một thứ có được viết cùng một cách không?*

| Phát hiện | Cách đo | Operation | Kind / Risk |
|---|---|---|---|
| Biến thể chữ, cột có `allowed_values` / `value_map` | fold key khớp một giá trị khai | `map_values` → chính tả đã khai | fix / low |
| Biến thể chữ, cột `dimension` không khai | một cụm fold key có >1 cách viết | `map_values` → cách viết phổ biến nhất | ask / medium |
| Cột ngày không ISO, hoặc trộn 2 định dạng | phân loại từng giá trị | `standardize_dates` | fix / medium |
| Thứ tự ngày/tháng không quyết được | mọi thành phần ≤12, hoặc cả hai vị trí >12 | `standardize_dates` + `REQUIRES_DECISION` | ask / high |
| Mâu thuẫn giữa các cột | `row_rules` qua `DataFrame.eval` | `flag_rows` / `rule_violation` → `RULE:<tên>` | flag / low |

### Fold key

`strip` → NFKD bỏ dấu (thêm `đ→d`) → chữ thường → bỏ ký tự không phải chữ/số.
`TP.HCM` → `tphcm`, `Đồ uống` và `Do uong` → `douong`. `HCM` → `hcm` — **khác** `tphcm`, nên từ đồng
nghĩa phải khai trong `value_map`. Không có `allowed_values` thì gộp theo số đông là `ask`: file có 900
dòng `Do uong` và 100 dòng `Đồ uống` thì số đông thắng và cả cột mất dấu. Token mơ hồ và giá trị có
fold key rỗng (`-`, `.`) không bao giờ bị gộp.

### Ngày trộn định dạng

Mỗi giá trị được phân loại: **ISO / năm trước** (`2026-02-05`, `2026/2/5`) · **có dấu phân cách**
(`05/02/2026`, `5-2-26`) · **khác**. Thứ tự ngày/tháng suy ra **chỉ từ nhóm có dấu phân cách** (hoặc
lấy `date_order` đã khai); nhóm ISO không nói gì về nó. Mỗi nhóm được parse theo định dạng của chính
nó, nên cột trộn không bị xếp nhầm thành text và bỏ qua trong im lặng.

| Bằng chứng trong nhóm có dấu phân cách | Kết luận |
|---|---|
| Có thành phần đầu >12, thành phần thứ hai luôn ≤12 | `dayfirst` |
| Có thành phần thứ hai >12, thành phần đầu luôn ≤12 | `monthfirst` |
| Mọi thành phần ≤12, hoặc cả hai vị trí đều có >12 | không quyết → `REQUIRES_DECISION` |

`standardize_dates` viết lại mọi giá trị parse được thành `YYYY-MM-DD` (giá trị có giờ thành
`YYYY-MM-DD HH:MM:SS`), để nguyên giá trị đã đúng ISO, và **giữ nguyên chuỗi gốc** của giá trị không
parse được — không làm trống, không dừng cả lần chạy. Ngày không tồn tại đã được Validity gắn
`INVALID_DATE`. Chỉ dừng khi còn `REQUIRES_DECISION`.

Luật lỗi cú pháp thành action `manual_review` (severity `error`), không bị nuốt: một luật chưa kiểm
không được trông giống một luật đã qua.

---

## 5. Accuracy

*Giá trị có hợp lý với thực tế không?*

| Phát hiện | Cách đo | Operation | Kind |
|---|---|---|---|
| Tag nghiệp vụ | `tag_rules.<TAG>.condition` | `tag_rows` → mã `<TAG>` | fix |
| Ngoại lai | IQR 1,5× hoặc modified z-score | `flag_outliers` → `OUTLIER:<cột>` | flag |
| Số âm hiếm | cột ≥99,5% không âm nhưng có số âm | `flag_outliers` / `sign_anomaly` → `NEGATIVE:<cột>` | flag |
| Lệch nguồn tham chiếu | `reconcile` | `acknowledge` | ask |

### Tag chạy trước

`tag_rules` chạy đầu pha Accuracy. Dòng có tag với `exclude_from: ["outliers"]` **không tính** vào
thống kê ngoại lai (fence tính trên phần còn lại) và không bị gắn `OUTLIER`; `"sign"` tương tự với
`NEGATIVE` (tỷ lệ không âm tính sau khi đã bỏ dòng có tag). Tết và hàng trả lại vì thế không làm lệch
fence của cả năm. Tag khớp 0 dòng không thành action mà thành một dòng *Notes* — thường là điều kiện
viết sai.

### Chọn phương pháp ngoại lai

| Điều kiện | Phương pháp |
|---|---|
| Cột có khai `min` hoặc `max` | bỏ qua — Validity đã kiểm khoảng (khai `min` thì cũng bỏ qua kiểm số âm) |
| Cột `identifier` | bỏ qua — mã không có phân phối |
| Dưới 20 giá trị (sau khi bỏ dòng có tag) | bỏ qua — "ngoại lai" trong 10 dòng là nhiễu |
| `abs(skew) > 1` | modified z-score (MAD), ngưỡng 3,5 |
| còn lại | IQR, fence 1,5× |

Dữ liệu kinh doanh (doanh thu, giá trị đơn) lệch phải; fence IQR đối xứng sẽ gắn cờ cả một mảng bản ghi
bình thường. MAD bền vì median và độ lệch tuyệt đối trung vị không bị chính ngoại lai kéo đi.

**Ngoại lai chỉ gắn cờ, không bao giờ sửa hay bỏ.** Test suite kiểm điều này.

### Đối chiếu nguồn tham chiếu

`reconcile` cộng `measure` theo `keys` trên dữ liệu **đã khử trùng, ngày đã chuẩn hoá**, rồi so với file
tham chiếu (ngày ở hai bên đều được đưa về `YYYY-MM-DD` trước khi nối). Nhóm lệch quá `tolerance_pct`
(%) hoặc chỉ có ở một bên thành **một** action `acknowledge`, evidence liệt kê tối đa 10 nhóm lệch
(key, giá trị data, giá trị tham chiếu, % lệch). `acknowledge` không đổi dữ liệu — nó ghi quyết định vào
manifest và `cleaning_log.md` (mục *Acknowledged findings*) để skill phân tích phía sau đọc. Không
tìm thấy file tham chiếu → cảnh báo, bỏ qua, ghi vào *Notes*.

---

## 6. Timeliness

*Dữ liệu có đến kịp, có thuộc đúng kỳ không?* Mọi phép so ngày dùng **`as_of`** (ngày trích xuất); chỉ
khi không khai mới dùng hôm nay. Dataset khoá học là dữ liệu quá khứ — so với `now()` thì không ngày
nào "tương lai" và mọi thứ đều "cũ".

| Phát hiện | Cách đo | Operation | Kind |
|---|---|---|---|
| Ngày tương lai | ngày > `as_of` | `flag_outliers` / `future_date` → `FUTURE:<cột>` | flag |
| Nhóm bị trễ | ngày cuối của nhóm < ngày cuối cả file − `max_lag_days` | `acknowledge` (mỗi nhóm một action) | ask |
| Bản ghi cũ | ngày < `as_of` − `staleness_days` | `tag_stale` → `STALE` | flag |

Ví dụ issue của `freshness`:

```
branch=HN07 ends 2026-04-19, 11 days before the rest (2026-04-30)
```

Một nhóm dừng sớm thường là pipeline gãy, không phải doanh thu bằng 0. So tháng cuối mà không biết
điều này sẽ ra một cú "sụt" không có thật.

Ngày tương lai đúng với cột giao hàng/hết hạn, sai với cột giao dịch — gắn cờ, không sửa. Staleness chỉ
chạy khi khai `staleness_days`: "bao lâu là cũ" là câu hỏi nghiệp vụ, không có mặc định.

---

## Kind và cột Data_Flag

| Kind | Nghĩa | Ví dụ |
|---|---|---|
| `fix` | Sửa được, an toàn, đã có căn cứ | cắt khoảng trắng · map theo `allowed_values` · khử trùng hoàn toàn · điền cột thiếu ≤5% không tập trung |
| `flag` | Chỉ gắn mã vào `Data_Flag`, giá trị giữ nguyên | vi phạm luật · ngoại lai · khoá trùng · ngày không tồn tại |
| `ask` | Cần người quyết vì có thể là dữ liệu thật | gần trùng · token mơ hồ · thiếu tập trung · lệch nguồn tham chiếu · nhóm bị trễ |

Cả ba đều phải qua cửa duyệt — `fix` không có nghĩa là tự chạy.

`Data_Flag` là **một** cột ở cuối file, chỉ xuất hiện khi có ít nhất một mã. Nhiều mã nối bằng `;`,
không lặp, giữ thứ tự thêm vào (vd `SENTINEL:customer_age;MISSING:customer_age;TET_PEAK`). File input đã có
`Data_Flag` (chạy lần 2 trên file cleaned) thì mã mới được nối thêm; gate `existing_flags_preserved`
kiểm không mã cũ nào mất.

---

## Không làm

Cố ý không có. Đừng nói với user rằng những thứ này đã được kiểm:

| Không làm | Vì sao |
|---|---|
| Kiểm MCAR / MAR / MNAR | Cần kiểm định thống kê thật; kiểm tập trung chỉ là tín hiệu, không phải kết luận |
| Sửa lỗi gõ bằng khoảng cách chuỗi | Gộp theo edit distance trộn lẫn những mã thật sự khác nhau; engine chỉ gộp theo fold key |
| Currency (giá trị còn đúng ở hiện tại) | Không đo được từ một file |
| Toàn vẹn tham chiếu giữa nhiều bảng | Skill làm một bảng; `reconcile` chỉ so tổng theo nhóm |
| Đơn vị (kg/lb, VND/USD) | Không suy ra được nếu chưa khai |
| Dấu phân cách nghìn (`150.000`, `1,500`) | `150.000` bị đọc là 150; cần hỏi trước khi chuẩn hoá |
| Múi giờ | Giá trị có hậu tố múi giờ (`…Z`, `…+07:00`) không được parse: giữ nguyên chuỗi và bị gắn `INVALID_DATE` |
| Nhiều sheet / nhiều file một lần | Mỗi lần chạy một sheet; các sheet khác được liệt kê, không gộp |
| Phát hiện và che PII | Ngoài phạm vi — xử lý như một kiểm soát riêng |
