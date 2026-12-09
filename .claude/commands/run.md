---
description: Chạy một lượt phân tích có cổng duyệt cho một project (clean → diagnose → report → deck)
argument-hint: <project> [--run-id <run_id>] [--question "<câu hỏi>"] [--trigger chat|app|schedule] [--refresh] [--fire-id <fire_id>] [--auto-approve] | --approve | --revise "<yêu cầu>" | --set-baseline <run_id>
disable-model-invocation: true
---

# /run

Tham số: `$ARGUMENTS`

Cú pháp (theo `../tai-lieu/contract.md` mục 4):

| Việc | Tham số |
|---|---|
| Lượt mới | `<project> [--run-id <run_id>] [--question "<câu hỏi>"] [--trigger app]` (`--trigger` mặc định `chat`) |
| Lượt mới, Chạy thẳng | như trên, thêm `--auto-approve` |
| Duyệt cổng đang chờ | `<project> [--run-id <run_id>] --approve` |
| Sửa ở cổng đang chờ | `<project> [--run-id <run_id>] --revise "<yêu cầu>"` |
| Đặt bản chuẩn | `<project> --set-baseline <run_id>` (không tạo lượt mới, mục "Đặt bản chuẩn") |
| Lượt refresh | `<project> [--run-id <run_id>] --refresh [--trigger schedule] [--fire-id <fire_id>] [--auto-approve]` (mục "Lượt refresh") |

`--trigger` nhận `chat` (mặc định), `app` hoặc `schedule` (lượt do Claude trên cloud tạo theo lệnh của GitHub Actions, mục
"Chạy trên cloud").

Bản đồ bước nằm ở `workflow.yaml` (khóa `refresh:` cho lượt refresh); luật chung ở `CLAUDE.md`. Đọc cả hai trước khi làm.

## Cách chạy lệnh shell (bắt buộc)

- Mỗi lệnh shell chỉ **một lệnh trên một dòng**, chạy từ gốc engine (thư mục này). Không `cd`, không nối bằng `&&` hay `;`.
- Không ghi file bằng `>`. Ngoại lệ duy nhất: lần chạy cuối của lệnh in bảng đề xuất ở cổng thì thêm
  `> runs/<run_id>/gates/<gate_id>.out.txt 2>&1` (mục "Tới cổng").
- Ghi file bằng tool Write/Edit. Cần đoạn Python dài (cập nhật `run.json`, ghi `.step_clock`, đổi `plan.json`…) thì ghi ra
  file `.py` trong `runs/<run_id>/` rồi chạy `python runs/<run_id>/<tên>.py`.
- Gọi Python theo thứ tự `python3`, `python`, `py`: dùng lệnh đầu tiên chạy được (máy cloud là Linux, không dùng `py` cứng).
  Chữ `python` trong file này và trong `SKILL.md` là lệnh đó.
- Chạy script skill bằng lệnh Python đó, trực tiếp bằng lệnh shell, đọc output của chính lệnh
  đó. Không gọi script qua `subprocess` trong một đoạn Python khác.
- Lệnh báo lỗi hoặc không in gì là lỗi: không viết đề xuất hay kết luận khi chưa thấy output thật.

## Bắt đầu

- Không có `projects/<project>/` → báo lỗi, không tạo lượt, dòng cuối `status: failed · run_id: - · error: không có project <project>`.
- Project đang có lượt `running` (quét `runs/*/run.json`) → in trạng thái lượt đó rồi dừng.
- `--approve` hoặc `--revise` thiếu `--run-id` → lấy lượt mới nhất của project đang `needs_approval`.
- `--set-baseline` → làm mục "Đặt bản chuẩn", không làm gì khác.
- `--trigger schedule` → xét luật ở mục "Chạy trên cloud" (không nhận `--approve`, `--revise`, `--set-baseline`; điều kiện
  của `--auto-approve`) trước khi tạo lượt.

## Lượt mới

1. `run_id`: có `--run-id` thì dùng đúng giá trị đó; không thì `YYYYMMDD-HHMM-<project>` theo giờ máy, trùng thư mục đã có
   thì thêm `-2`, `-3`.
2. Tạo `runs/<run_id>/` và ghi `run.json` theo khuôn `runs/run.template.json`: `status: running`, đủ 4 bước `queued`,
   `gate: null`, `outputs: []`, `error: null`, `trigger` (`chat` mặc định), `auto_approve` (`true` khi có `--auto-approve`,
   không thì `false`), `question` (không có `--question` thì lấy mục Analytical questions trong `CLAUDE.md` của project, nối
   bằng ` | `), `mode` (`full`; `refresh` khi có `--refresh`), `baseline_run` (`null` với lượt `full`), `fire_id` (giá trị
   `--fire-id`, không có thì `null`).
3. Vào bước `clean`, chạy tới cổng `cleaning_plan` rồi dừng (trừ khi `auto_approve`). Lượt `refresh` đi theo mục "Lượt refresh".

## `--approve`

Chỉ nhận khi lượt đang `needs_approval`; nếu không thì in trạng thái hiện tại, không đổi gì. Coi như người duyệt trả lời
"Đồng ý" với bản đề xuất mới nhất của cổng đang chờ (gồm mọi chỗ đã sửa bằng `--revise`). Ghi `running`, `gate: null`, làm phần
"Sau `--approve`" của cổng đó, rồi chạy tiếp các bước `queued` theo thứ tự tới cổng kế tiếp hoặc tới hết.

## `--auto-approve` (Chạy thẳng)

Chỉ đi kèm một lượt mới. Ghi `"auto_approve": true` vào `run.json`. Tới mỗi cổng vẫn làm đủ phần "Tới cổng" (chạy lệnh in bảng
đề xuất, viết `runs/<run_id>/gates/<gate_id>.md`) nhưng **dòng đầu file đề xuất là `Tự duyệt · chạy thẳng`**, rồi không dừng:
làm ngay phần "Sau `--approve`" của cổng đó và đi tiếp tới hết. Lượt chạy thẳng không bao giờ ở `needs_approval`. Lỗi thì vẫn
`failed` như thường.

## `--revise "<yêu cầu>"`

Chỉ nhận khi đang `needs_approval`. Sửa đúng theo cách skill ở cổng đó quy định (cột "`--revise` sửa ở đâu" dưới đây), viết
lại file đề xuất mở đầu bằng mục `## Đã sửa theo yêu cầu`, tăng `gate.revision` thêm 1, cập nhật `gate.summary` và
`gate.asked_at`, giữ `needs_approval` ở đúng cổng đó, rồi dừng.

## Từng bước

Đường dẫn trong project tính từ `projects/<project>/`.

| Bước · skill | Tới cổng | Sau `--approve` | `--revise` sửa ở đâu |
|---|---|---|---|
| `clean` · `data-quality-cleaning` | Bước 1–5 của skill: `dq.py profile`, `dq.py assess` với `--rules` là `MEMORY.md` của project. Dừng ở cổng `cleaning_plan` (Kế hoạch làm sạch). | Trong `log/plan.json`: action `proposed` thành `approved`, action `rejected` giữ nguyên. Rồi `dq.py clean`, `dq.py validate`, bước 7–8 của skill. | Action bị từ chối đặt `rejected` trong `log/plan.json`, chạy lại `assess` nếu skill bảo. |
| `diagnose` · `kpi-driver-analysis` | Bước 1–2 của skill: `kda.py context`, `kda.py frame`. Dừng ở cổng `framing` (Framing phân tích). | Đặt `"status": "approved"` trong `analysis/framing.json`, chạy bước 3–6 (`describe`, `diagnose`, AI viết `findings.json`, `check`). | Sửa `analysis/framing.json`, chạy lại `frame`. |
| `report` · `analysis-report-html` | Không có cổng. | Chạy ngay sau `diagnose`: `build_report.py` rồi validate theo skill. Report là `reports/<project>_report.html`. | |
| `deck` · `executive-deck-html + executive-deck-pptx` | `executive-deck-html` bước 1–4: `deck.py scaffold`, AI viết `reports/story_text.json`, `deck.py outline`. Dừng ở cổng `storyline` (Storyline deck). | `deck.py build --approve` của `executive-deck-html`, rồi `deck.py build --approve` của `executive-deck-pptx` từ cùng storyline (không dừng lần nữa). | Sửa `reports/story_text.json`, chạy lại `outline`. |

- **Ảnh trong deck:** chỉ thêm `--photos` vào `deck.py scaffold` khi `CLAUDE.md` của project có dòng `Deck: có ảnh`.
- **Tên file kết quả:** report là `reports/<project>_report.html`; deck lấy tên mặc định của skill. Thêm cả ba (report HTML,
  deck HTML, deck PPTX) vào `outputs`, đường dẫn tính từ gốc engine, dùng dấu `/`.

## Cách làm mỗi bước

- Đọc `.claude/skills/<skill>/SKILL.md` bằng tool Read rồi làm đúng quy trình của skill.
- Bắt đầu bước: bước đó `running` kèm `started_at` (chỉ ghi lần đầu). Xong: `succeeded` kèm `finished_at`, thêm file kết quả
  vào `outputs`.
- **Thời gian làm việc: đo bằng đồng hồ, không ước lượng.** Khi bắt đầu làm một bước trong lần gọi này, ghi
  `runs/<run_id>/.step_clock` đúng một dòng `<step_id> <epoch giây>` (lấy bằng `time.time()`). Khi dừng làm bước đó (tới cổng,
  xong bước, lỗi), đọc file đó, cộng `round(time.time() − epoch)` vào `active_seconds` của bước rồi xóa file; sang bước sau thì
  ghi lại từ đầu. Thời gian chờ duyệt không bao giờ được cộng. Không gõ, đoán hay làm tròn số giây bằng tay.
- Ghi lại `run.json` mỗi lần đổi bước hoặc trạng thái, cập nhật `updated_at`. Mọi mốc giờ lấy bằng
  `datetime.now().astimezone().isoformat(timespec='seconds')` ngay trong đoạn Python ghi file.
- **Tới cổng (khối ⏸ của skill):**
  1. Lần chạy cuối của lệnh in bảng đề xuất (`dq.py assess`, `kda.py frame`, `deck.py outline`) thì thêm
     `> runs/<run_id>/gates/<gate_id>.out.txt 2>&1`, rồi đọc file đó.
  2. Viết `runs/<run_id>/gates/<gate_id>.md`: chép nguyên văn bảng script in ra, kèm các câu hỏi skill bảo hỏi người dùng, bài
     học từ `MEMORY.md` (chỉ nhắc, không tự quyết), và hai dòng hướng dẫn: duyệt bằng `--approve`, sửa bằng
     `--revise "<yêu cầu>"`. Lượt `auto_approve` thì dòng đầu file là `Tự duyệt · chạy thẳng`.
  3. Đọc lại file đề xuất; mục nào trống hoặc bảng nào rỗng thì sửa cho đủ.
  4. Ghi bước đó và `run.json` là `needs_approval` cùng khối `gate` `{id, step, title, summary, proposal_file, revision,
     asked_at}` (`revision` 0 ở lần đầu của cổng), rồi **kết thúc lượt**. Lượt `auto_approve` thì không dừng: làm ngay phần
     "Sau `--approve`".
- Chỗ skill bảo hỏi người dùng mà không phải cổng (nhiều sheet, thiếu thông tin phụ…): không hỏi; chọn mặc định an toàn skill
  gợi ý và ghi lựa chọn đó vào file đề xuất của cổng kế tiếp.
- Lỗi không tự sửa được sau 2 lần (script hỏng, thiếu thư viện, validate FAIL): bước đó và lượt chạy `failed` kèm
  `error: {step, message}`, rồi dừng.
- Hết bước `deck` (lượt `full`): ngay trước khi ghi `succeeded`, chạy
  `python .claude/skills/refresh-baseline/scripts/rb.py snapshot --project projects/<project> --run runs/<run_id>` để lượt
  nào cũng chọn làm bản chuẩn được về sau. Rồi lượt `succeeded`, `gate: null`, `outputs` đủ report HTML, deck HTML, deck PPTX.

## Đặt bản chuẩn (`--set-baseline <run_id>`)

1. Không tạo lượt mới, không ghi `run.json` nào.
2. Lượt `<run_id>` phải thuộc `<project>` và `succeeded` (đọc `runs/<run_id>/run.json`). Không thì dòng
   `status: failed · run_id: <run_id> · error: <lý do ngắn>` rồi dừng.
3. Đọc `.claude/skills/refresh-baseline/SKILL.md`, chạy
   `python .claude/skills/refresh-baseline/scripts/rb.py set --project projects/<project> --run runs/<run_id>`.
4. Mã thoát 0: in 3–4 dòng tóm tắt script in ra, rồi dòng `status: baseline_set · project: <project> · from_run: <run_id>`.
   Mã thoát khác 0: dòng `status: failed · run_id: <run_id> · error: <dòng LỖI: của script>`.

## Lượt refresh (`--refresh`)

Bắt đầu như lượt mới (khóa project, `run_id`, `run.json` ở `running`), thêm `"mode": "refresh"`, `"baseline_run"` = `from_run`
trong `projects/<project>/baseline.json`, `"fire_id"` = giá trị `--fire-id` (không có thì `null`). Project chưa có
`baseline.json` → lượt `failed` ngay ở bước `clean`, `error.message` = `Project chưa có bản chuẩn`. `question` ghi tạm
`Refresh theo bản chuẩn <baseline_run>`; ở bước `diagnose` thay bằng câu `rb.py frame` viết ra.

Mọi so khớp do `rb.py` của skill `refresh-baseline` làm (luật 4 `CLAUDE.md`): **mã thoát 0** = khớp bản chuẩn, tự áp, không
dừng; **mã thoát 3** = có điểm khác, dừng ở cổng; mã thoát 1 = lỗi, lượt `failed` với `error.message` là dòng `LỖI:` của
script. Claude không bao giờ tự xét khớp hay không khớp. Khi tự áp vẫn viết file đề xuất của cổng, dòng đầu
`Tự áp theo bản chuẩn <baseline_run>`, `gate` vẫn `null`.

| Bước | Lượt refresh làm gì |
|---|---|
| `clean` | `dq.py profile`, `dq.py assess` như lượt `full`, rồi `rb.py match --project projects/<project>`. Gom output của `assess` và `match` vào `gates/cleaning_plan.out.txt`. **Mã thoát 0:** viết `gates/cleaning_plan.md` mở đầu bằng `Tự áp theo bản chuẩn <baseline_run>` + bảng so sánh của `match`, không dừng; chạy `dq.py clean`, `dq.py validate`, bước 7–8 của skill. **Mã thoát 3:** dừng ở cổng `cleaning_plan` như lượt `full`; file đề xuất đặt bảng so sánh của `match` lên đầu, chỉ rõ action MỚI là phần cần quyết. |
| `diagnose` | `kda.py context`, `kda.py frame --force`, rồi `rb.py frame --project projects/<project>`. **Mã thoát 0:** chạy `kda.py frame` (không `--force`) để kiểm; kiểm báo lỗi thì dừng ở cổng `framing`; không lỗi thì viết `gates/framing.md` mở đầu bằng `Tự áp theo bản chuẩn <baseline_run>`, cập nhật `question` trong `run.json` theo câu mới, chạy tiếp bước 3–6 của skill. **Mã thoát 3:** dừng ở cổng `framing`; file đề xuất đặt dòng `DỪNG:` của script lên đầu. |
| `report` | Không chạy: `status: "skipped"`, `active_seconds: 0`. |
| `deck` | `executive-deck-html`: `deck.py scaffold --project <p> --photos --force` (khung mới cho kỳ mới), viết `story_text.json` và chạy `outline` tới PASS như bước 2–3 của skill. Rồi `rb.py storyline --project projects/<project>`. **Mã thoát 0:** viết `gates/storyline.md` mở đầu bằng `Tự áp theo bản chuẩn <baseline_run>` + bảng so khung của script + storyline `outline` in ra, rồi `build --approve` deck HTML và dựng deck PPTX (`executive-deck-pptx`), không dừng. **Mã thoát 3:** dừng ở cổng `storyline` như lượt `full`; file đề xuất đặt bảng so khung lên đầu. |

Hết bước `deck`: chạy `rb.py snapshot --project projects/<project> --run runs/<run_id>`, lượt `succeeded`, `gate: null`,
`outputs` có deck HTML và deck PPTX (không có report), dòng status `succeeded` với đường dẫn deck HTML.

**`--auto-approve` trên lượt refresh (lịch bật Tự duyệt):** `run.json` có `"auto_approve": true` và thêm `"auto_approved": []`.
Chỗ nào lượt refresh thường dừng (mã thoát 3 ở `clean`, `diagnose` hay `deck`, hoặc kiểm framing báo lỗi) thì không dừng: vẫn
viết file đề xuất đầy đủ như khi dừng, nhưng dòng đầu là `Tự duyệt · chạy thẳng`; thêm một mục `{gate, title, summary}` vào
`auto_approved` (`summary` một câu nêu đúng việc MỚI); rồi đi tiếp như có `--approve`. Chỗ khớp bản chuẩn vẫn ghi
`Tự áp theo bản chuẩn` và không vào `auto_approved`. Lượt tự duyệt không bao giờ ở `needs_approval`.

**`--approve` / `--revise` trên lượt refresh:** như lượt `full`. Ở cổng `cleaning_plan`, `--approve` đặt các action còn
`proposed` (action MỚI) thành `approved`; action đã mang quyết định của bản chuẩn giữ nguyên. Sau cổng, lượt vẫn là refresh:
bước `diagnose` đi theo bảng trên (tự áp framing, vẫn viết `gates/framing.md` mở đầu bằng `Tự áp theo bản chuẩn
<baseline_run>`), bước `report` `skipped`, bước `deck` theo bảng trên. Ở cổng `storyline`, `--approve` là `build --approve` deck
HTML rồi dựng deck PPTX. Lượt refresh xong luôn có đủ `gates/cleaning_plan.md`, `gates/framing.md` và `gates/storyline.md`.

## Chạy trên cloud

GitHub Actions gọi Claude scheduled task bằng đúng một dòng
`/run <project> --run-id <run_id> --refresh --trigger schedule --fire-id <fire_id>` (thêm `--auto-approve` khi lịch bật Tự
duyệt). Phiên cloud là máy Linux mới, clone repo từ `main`, biến môi trường `CLAUDE_CODE_REMOTE` = `true`.

1. **Gọi Python** theo thứ tự `python3`, `python`, `py` (mục "Cách chạy lệnh shell").
2. **Lượt `trigger: schedule` không bao giờ nhận** `--approve`, `--revise` hay `--set-baseline`; gặp thì in dòng
   `status: failed · run_id: <run_id> · error: <lý do ngắn>`, không làm gì khác. Duyệt chỉ làm trên máy, qua app.
   **`--auto-approve` chỉ hợp lệ** khi `schedules.yaml` trong repo có một lịch của đúng project đó với `enabled: true` và
   `tu_duyet: true`; không có thì in dòng `failed` với `error.message` = `Lịch chưa bật Tự duyệt`. Không ai tự bật được bằng
   cờ: muốn bật phải sửa `schedules.yaml` trên repo.
3. **Khi `CLAUDE_CODE_REMOTE` = `true`**, lượt dừng ở đâu (tới cổng, xong, hay lỗi) cũng phải lên repo, ngay trước dòng status
   cuối. Thứ tự cố định, mỗi lệnh một dòng:
   1. ghi `run.json` với `status`, bước cuối và `active_seconds` đã chốt;
   2. đọc lại file: `status` trong file phải đúng chữ sẽ ghi vào commit (không bao giờ push `run.json` còn `running`);
   3. `git add runs/<run_id> projects/<project>`;
   4. `git commit -m "Engine: <run_id> <status>"`;
   5. `git push origin HEAD:main`. Bị từ chối thì `git pull --rebase origin main` rồi push lại, tối đa 3 lần.

   Không tạo nhánh, không mở pull request, không force push. Chạy trên máy (biến không có) thì không tự commit hay push: app làm.
4. Lượt trên cloud vẫn ghi `.step_clock` và `active_seconds` như trên máy; `runs/*/.step_clock` đã có trong `.gitignore`.

## Trả lời

Ngắn gọn. Dòng cuối luôn là đúng một trong bốn dòng:

```text
status: needs_approval · run_id: <run_id> · gate: <gate_id>
status: succeeded · run_id: <run_id> · report: <đường dẫn report HTML; lượt refresh: đường dẫn deck HTML>
status: failed · run_id: <run_id> · error: <lý do ngắn>
status: baseline_set · project: <project> · from_run: <run_id>
```

Dòng `baseline_set` chỉ dùng cho `--set-baseline`.

## Khuôn run.json

Ví dụ đầy đủ ở `runs/run.template.json`. Tóm tắt:

| Trường | Luật |
|---|---|
| `run_id` | Trùng tên thư mục, dạng `YYYYMMDD-HHMM-<project>` (`-2`, `-3` nếu trùng). |
| `project` | Tên thư mục trong `projects/`. |
| `question` | Câu hỏi của lượt, hoặc Analytical questions của project nối bằng ` \| `. |
| `trigger` | `chat`, `app` hoặc `schedule`. |
| `mode` | `full` (mặc định) hoặc `refresh`. Lượt cũ không có thì hiểu là `full`. |
| `baseline_run` | `run_id` của bản chuẩn lượt refresh dùng; `null` với lượt `full`. |
| `fire_id` | Giá trị `--fire-id`; `null` nếu không có. |
| `auto_approve` | `true` khi tạo với `--auto-approve`, không thì `false`. |
| `auto_approved` | Chỉ ở lượt refresh `auto_approve: true`: danh sách `{gate, title, summary}` các việc MỚI đã tự đi tiếp. |
| `status` | `queued`, `running`, `needs_approval`, `succeeded`, `failed`. Bước còn có thể `skipped` (bước `report` lượt refresh, `active_seconds` 0). |
| `created_at`, `updated_at` | ISO 8601 có múi giờ, lấy từ đồng hồ máy lúc ghi. |
| `steps` | Đủ 4 bước `clean`, `diagnose`, `report`, `deck`; mỗi bước `{id, skill, status, started_at, finished_at, active_seconds}`. |
| `gate` | `null`, hoặc khi `needs_approval`: `{id, step, title, summary, proposal_file, revision, asked_at}`. |
| `outputs` | Đường dẫn file kết quả tính từ gốc engine, dấu `/`, không gồm file đề xuất. |
| `error` | `null`, hoặc `{step, message}` khi `failed`. |
