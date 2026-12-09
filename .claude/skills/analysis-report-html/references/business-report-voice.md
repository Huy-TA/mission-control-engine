# Giọng văn cho report phân tích kinh doanh

Áp cho mọi chữ trong report HTML: chữ lấy từ `findings.json` và chữ do `build_report.py` tự viết (eyebrow,
tiêu đề sinh tự động, nhãn, chú thích hình, chip, dòng "chưa có dữ liệu"). File này quy định **từ ngữ**.
Bố cục và màu nằm ở `report_layout.md`.

Nguồn: research 2026-10-05 (`b03/report-redesign/van-phong-business-report.md`) gộp với bảng thuật ngữ của
bản v1. **[N]** là quy tắc lấy thẳng từ nguồn. **[T]** là phần tổng hợp hoặc chuyển sang bối cảnh Việt Nam,
không nguồn nào nói đúng như vậy.

Người đọc là lãnh đạo. Họ đánh giá độ tin cậy của phân tích một phần qua câu chữ: văn nói, ẩn dụ hay giọng
kịch tính làm mất uy tín dù số đúng. Mô tả bằng dữ liệu, không mô tả bằng cảm xúc. Chuyên nghiệp không có
nghĩa là trang trọng: câu ngắn, động từ cụ thể, tiếng Việt thường ngày của người làm nghề.

## 1. Mười nguyên tắc

1. **Kết luận đặt lên đầu, từ cả report xuống từng đoạn.** [N] Minto: ý chủ đạo trên đỉnh, 2 đến 3 nhóm luận
   điểm, bằng chứng ở đáy ([tóm tắt Pyramid Principle](https://thinkinsights.net/strategy/pyramid-principle)).
   UK Government Analysis Function: thông tin quan trọng nhất đặt trước, người đọc nắm ý chính chỉ qua câu mở
   đoạn ([Writing about data](https://analysisfunction.civilservice.gov.uk/policy-store/writing-about-data)).
   - Trước: "Trong quý 3, công ty đã triển khai nhiều hoạt động bán hàng trên các kênh..."
   - Sau: "Doanh thu thuần quý 3 giảm 8% so với quý 2, chủ yếu ở danh mục thời trang."
2. **Tiêu đề là câu kết luận có con số, không phải nhãn chủ đề.** [N] Knaflic: thay "2015 Budget" bằng
   "Estimated 2015 spending is above budget"
   ([tóm tắt SWD](https://wuyaheng.github.io/Takeaways-from-Storytelling-with-Data/)). Đưa con số chính vào
   tiêu đề là thông lệ của các hãng tư vấn [T].
   - Trước: "Doanh thu theo kênh". Sau: "TikTok Shop đóng góp 41% doanh thu tăng thêm, biên lợi nhuận gộp thấp nhất (18%)".
3. **Dùng số cụ thể, bỏ từ cường điệu mơ hồ.** [N] Thay "significant reduction" bằng "about one-third (32%)"
   (Analysis Function).
   - Trước: "Chi phí marketing tăng mạnh." Sau: "Chi phí marketing tăng 1,2 tỷ đồng (+35%) so với quý trước."
4. **Con số nào cũng cần một mốc so sánh.** [N] Nói rõ thay đổi đó bất thường hay bình thường so với các kỳ
   trước hoặc so với mục tiêu.
   - Trước: "Tỷ lệ hoàn hàng là 6,5%." Sau: "Tỷ lệ hoàn hàng 6,5%, cao hơn bình quân 4 quý trước (4,1%) và vượt mục tiêu 5%."
5. **Mỗi đoạn một ý, mỗi câu một thông điệp, câu khoảng 25 từ trở xuống.** [N] Analysis Function. Quy sang
   tiếng Việt khoảng 35 âm tiết [T].
6. **Ngôn ngữ viết phổ thông, diễn đạt đơn giản, chính xác.** [N] Nghị định 30/2020/NĐ-CP
   ([vbpl.vn](https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=141142)). Nghị định quy định văn bản hành chính,
   chỉ phần yêu cầu ngôn ngữ đem sang được [T].
7. **Thay động từ rỗng bằng động từ cụ thể.** [N] GOV.UK cấm "deliver", "drive", "leverage"
   ([A to Z style guide](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/style-guides/a-to-z-style-guide/)).
   Tiếng Việt tương đương: "thúc đẩy", "tối ưu hóa", "tận dụng", "triển khai" [T].
   - Trước: "Chiến dịch đã thúc đẩy tăng trưởng." Sau: "Chiến dịch 9.9 mang về 3.200 đơn mới."
8. **Dùng đúng tên chỉ tiêu kế toán và giữ nguyên tên đó suốt report.** [N] Mẫu B02-DN (Thông tư
   200/2014/TT-BTC): doanh thu thuần = doanh thu trừ các khoản giảm trừ (chiết khấu, giảm giá, hàng bán bị trả
   lại), lợi nhuận gộp = doanh thu thuần trừ giá vốn
   ([hướng dẫn B02-DN](https://tintucketoan.com/huong-dan-lap-bao-cao-ket-qua-hoat-dong-kinh-doanh-theo-thong-tu-200/)).
   GMV gọi là GMV, không gọi là doanh thu.
9. **Tách phần dữ liệu cho thấy khỏi phần người phân tích suy luận.** [N] ICD 203
   ([PDF](https://www.dni.gov/files/documents/ICD/ICD-203.pdf)). Trong report: `finding` chỉ nói cái gì, ở
   đâu. `insight` mới nói vì sao, kèm mức chắc chắn.
10. **Nói rõ giới hạn của dữ liệu:** bất định là gì, vì sao có, làm số liệu lệch về phía nào. [N]
    ([Communicating quality, uncertainty and change](https://analysisfunction.civilservice.gov.uk/policy-store/communicating-quality-uncertainty-and-change/)).
    Trong report: `data_notes[].bias`.

## 2. Con số và mức thay đổi

- **% khác với điểm phần trăm.** [N] ONS: 10% giảm 1 điểm phần trăm thì còn 9%, không phải 9,9%
  ([ONS percentages](https://service-manual.ons.gov.uk/content/numbers/percentages)). Viết: "Biên lợi nhuận
  gộp giảm từ 24% xuống 21%, tức giảm 3 điểm phần trăm." Renderer ghi thay đổi của chỉ số % bằng "điểm"
  (−1,14 điểm), không bao giờ bằng %.
- **Ghi cả số tuyệt đối lẫn tương đối:** "+1,2 tỷ đồng (+35%)" [T].
- **Ghi rõ mốc so sánh** (cùng kỳ năm trước, kỳ liền trước, kế hoạch). Ngành có mùa vụ ưu tiên cùng kỳ năm
  trước [T].
- **Tỷ lệ kèm mẫu số:** "13 trên 371 đơn", "0 trên 13 tuần". Tỷ lệ hoàn hàng tính trên số đơn hay trên GMV
  thì nói rõ [T].
- **Làm tròn nhất quán.** [N] ONS: cùng số chữ số thập phân trong một dãy số. Renderer: % thay đổi 1 chữ số
  thập phân, mức của chỉ số % 2 chữ số, điểm 2 chữ số, tiền từ 1.000 trở lên không có số lẻ, cả cột trong
  một bảng dùng chung số chữ số [T].
- **Đơn vị** ghi một lần ở tiêu đề bảng hoặc trục, không đổi qua lại triệu và tỷ trong cùng bảng [T].
- **Định dạng số tiếng Việt:** dấu chấm phân cách hàng nghìn, dấu phẩy thập phân ("1.500.000,35 đồng") [N]
  (NĐ 123/2020,
  [Thư viện pháp luật](https://thuvienphapluat.vn/hoi-dap-phap-luat/839E5FF-hd-dau-cham-dau-phay-tren-hoa-don-dien-tu-duoc-quy-dinh-nhu-the-nao.html)).
  Dấu trừ thật (−), "%" viết liền số. Không trộn với kiểu tiếng Anh, kể cả nhãn trên hình.

## 3. Mức độ chắc chắn

`findings.sections[].certainty` là một trong bảy mã dưới đây. Renderer in nhãn tiếng Việt thành chip cạnh
mục Giải thích.

| Mã | Nhãn in ra | Khi nào dùng | Căn cứ |
|---|---|---|---|
| `da_kiem_chung` | Đã kiểm chứng | Số đo trực tiếp, đã đối soát | [T] |
| `gan_nhu_chac_chan` | Gần như chắc chắn | ≥ 95% | ICD 203 [N] |
| `rat_co_kha_nang` | Rất có khả năng | 80 đến 95% | ICD 203 [N] |
| `nhieu_kha_nang` | Nhiều khả năng | 55 đến 80% (ICD), ≥ 66% (IPCC) | [N] |
| `kha_nang_ngang_nhau` | Khả năng ngang nhau | 45 đến 55% | ICD 203 [N] |
| `it_kha_nang` | Ít khả năng | 20 đến 45% | ICD 203 [N] |
| `chua_du_du_lieu` | Chưa đủ dữ liệu để kết luận | Không ước lượng được | [T] |

- **Tương quan không phải nhân quả.** Viết "cùng lúc với", "trùng thời điểm với". Chỉ dùng "do", "dẫn đến",
  "gây ra" khi mức chắc chắn từ Rất có khả năng trở lên và có bằng chứng loại được biến khác [T].
- **Khả năng và độ tin cậy là hai thứ khác nhau** (ICD 203) [N]. Mẫu nhỏ thì ghi vào `data_notes` với
  `bias: low_confidence`, không hạ nhãn khả năng cho xong.
- **Nguồn không thống nhất:** "likely" là ≥ 66% theo IPCC
  ([AR5 Guidance Note](https://www.ipcc.ch/site/assets/uploads/2017/08/AR5_Uncertainty_Guidance_Note.pdf))
  nhưng 55 đến 80% theo ICD 203, người đọc hiểu các từ này khác nhau
  ([PLOS ONE 2019](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0213522)). Skill chọn
  thang ICD [T].
- Không dùng "đáng kể" theo nghĩa thông thường. "Có ý nghĩa thống kê" chỉ dùng khi đã kiểm định [N].

## 4. Cấu trúc

- **Tóm tắt theo SCQA** [N, Minto]: bối cảnh, vấn đề, câu hỏi (thường để ngầm), trả lời kèm 2 đến 3 lý do.
  Trong report: `answer` + `answer_detail` + một thẻ cho mỗi section.
- **Nhóm luận điểm theo MECE** [N, Minto]. Trong report: một section một KPI, không một section một phương pháp.
- **Mỗi section theo thứ tự cố định: Phát hiện → Bằng chứng → Giải thích → Hàm ý** [T, ghép Minto + ICD 203].
  Khuyến nghị ở section riêng, mở đầu bằng động từ, có bộ phận phụ trách và chỉ số theo dõi.
- **Đọc liền các tiêu đề phải ra bản tóm tắt cả report** [T, thông lệ tư vấn]. Vì vậy mọi h2 có số.

## 5. Từ cần tránh

`validate_report.py` chặn các từ trong danh sách `BANNED_WORDS` (giữ đồng bộ với `kda.py`): tăng vọt, lao
dốc, bùng nổ, báo động đỏ, nhảy vọt, phi mã, tụt dốc, cú sốc, cú sụt, thủ phạm, tội đồ, tử huyệt, gót
Achilles, bỏ trứng, làn sóng, đứt gãy, rung chuyển, che giấu, gánh, khỏe mạnh, ốm yếu, con gà đẻ trứng vàng,
điểm nghẽn cổ chai, toang, flop, ầm ầm, thúc đẩy, tối ưu hóa, tận dụng, giải pháp toàn diện, tiến hành thực
hiện, chắc chắn là, rõ ràng là, cực kỳ, mức lời, lãi mỏng.

| Tránh | Dùng thay |
|---|---|
| "tăng vọt", "lao dốc", "bùng nổ", "báo động đỏ" | "tăng 48%", "giảm 22%" |
| "rất", "cực kỳ", "khá", "đáng kể" (không kèm số) | con số kèm mốc so sánh |
| "thúc đẩy", "tối ưu hóa", "tận dụng", "giải pháp toàn diện" | động từ cụ thể: "mang về", "giảm từ 7 bước xuống 4" |
| "con gà đẻ trứng vàng", "điểm nghẽn cổ chai" | "kênh có biên lợi nhuận cao nhất", "bước có tỷ lệ rớt đơn cao nhất" |
| "do", "vì" (khi mới thấy tương quan) | "cùng lúc với", "trùng thời điểm với" |
| "chắc chắn là", "rõ ràng" | một nhãn trong thang ở mục 3 |
| "bán chạy ầm ầm", "flop", "toang" | văn viết trung tính |
| "tiến hành thực hiện việc phân tích" | "phân tích" |

### Văn nói sang văn business (tiếng Việt)

| Tránh | Dùng |
|---|---|
| mức lời, lời, lãi X đồng trên 100 đồng | biên lợi nhuận X%, lợi nhuận |
| lãi mỏng đi, lãi mỏng | biên lợi nhuận giảm còn X% (giảm X điểm) |
| cú sụt, cú chững, cú trượt, tụt dốc | mức giảm, giảm còn X% |
| nhảy vọt, tăng vọt, phi mã | tăng X%, tăng gấp X lần |
| rơi xuống, lao dốc | giảm xuống, giảm còn |
| bật lại, hồi lại | phục hồi, tăng lại X% |
| gánh X% doanh thu, ôm | chiếm X%, đóng góp X% doanh thu |
| khỏe, khỏe mạnh, ốm yếu (nói về quý, công ty) | ổn định, kết quả tăng X%, kết quả giảm X% |
| hỏng, gãy, đứt gãy (mô hình, hệ thống) | quá tải, gián đoạn |
| thủ phạm, tội đồ | nguyên nhân trực tiếp, yếu tố chính |
| tử huyệt, gót Achilles | rủi ro tập trung |
| che giấu, ẩn giấu (nói về số liệu) | không phản ánh, làm mờ |
| bỏ trứng một giỏ | rủi ro tập trung (danh mục, nguồn cung) |
| rung chuyển, đe dọa cả công ty | ảnh hưởng X% kết quả toàn công ty |
| làn sóng (trả hàng, hủy đơn) | số đơn hoàn trả tăng X lần trong Y tuần |
| soát, rà lại (dữ liệu) | rà soát chất lượng dữ liệu |
| việc cần làm, việc nên làm | khuyến nghị |
| chốt (deadline, việc) | hoàn tất, thống nhất |
| đều khắp | trên mọi nhóm, ở 4 trên 4 vùng |
| dồn vào | tập trung ở |
| con số thô | số liệu chưa chuẩn hóa |

### English register (report viết tiếng Anh)

| Avoid | Use |
|---|---|
| tanked, plunged, cratered, nosedived | declined X%, fell to X% |
| skyrocketed, exploded, shot up | rose X%, rose to X |
| healthy quarter, sick, bleeding cash | stable quarter, revenue down X%, negative margin |
| the culprit, smoking gun | the primary driver |
| eggs in one basket | concentration risk |
| carried the quarter, propped up | contributed X% of revenue |
| masked, hid the problem | did not reflect, obscured |
| bounce back | recovered X% |
| broken supply chain | fulfilment capacity overload |
| things to remember, to-dos | key conclusions, recommendations |

Câu chủ động, một ý một câu, mọi từ chỉ mức độ ("sharply", "significantly") đi kèm con số.

### Thuật ngữ giữ tiếng Anh

GMV, SLA, KPI, AOV, ROAS, YoY, Pareto, dashboard, pipeline, Descriptive, Diagnostic, Appendix. Một khái niệm
một từ suốt report: đã gọi "giá trị đơn bình quân" thì không đổi sang "AOV" ở section sau.

## 6. Dấu câu

- **Không dùng gạch dài (—).** Tách thành hai câu, hoặc dùng dấu phẩy, dấu hai chấm.
- **Không dùng chấm phẩy (;).** Tách thành hai câu.
- Gạch nối trong mã kỳ giữ nguyên (Q1-2024). Trong H1, renderer đổi thành gạch nối không ngắt dòng.
- Khoảng giá trị viết "từ 3 đến 5 ngày" hoặc "3 đến 5 ngày".

## 7. Chữ do renderer tự viết

Renderer không viết nhận định. Nó chỉ ghép nhãn và số theo mẫu cố định, nên các mẫu này phải đúng giọng:

| Chỗ | Mẫu |
|---|---|
| h2 Tóm tắt | "<KPI 1> giảm 5,9%, <KPI 2> giảm 9,2% và <KPI 3> giảm 1,14 điểm so với <kỳ so sánh>" |
| h2 Kết quả | "<KPI 1> đạt <giá trị>, giảm 5,9% so với <kỳ so sánh> và giảm 6,9% theo ngày" |
| h2 Xác nhận | "Mức giảm <KPI 1> là thay đổi thật: 2 trên 3 tháng của kỳ vượt dải ±2σ" |
| h2 Cô lập | "<nhóm LÀ> chiếm 335% mức giảm <KPI 1>" (kèm câu giải thích khi vượt 100%) |
| h2 Khuyến nghị | "4 khuyến nghị, ưu tiên <khuyến nghị P1 đầu tiên>" |
| Câu cuối hero | "Report trả lời giảm bao nhiêu, ở đâu và vì sao." |
| h2 Dữ liệu | "4 giới hạn dữ liệu và chiều lệch của từng giới hạn" |
| Chip | Ủng hộ · Một phần · Bác · Chưa kiểm · Ước tính cao · Ước tính thấp · Không lệch · Độ tin cậy thấp |

Sửa mẫu trong `build_report.py` thì chạy lại test và validate.

## 8. Giới hạn của research

- The Economist chấp nhận lối viết sinh động, Analysis Function đòi trung tính. Report gửi lãnh đạo chọn
  trung tính [T].
- Dấu %: ONS viết liền ("15%"), ISO 80000 có khoảng trắng. Văn bản tiếng Việt thường viết liền.
- Phần Minto và Knaflic dựa trên bản tóm tắt, chưa đọc sách gốc. plainlanguage.gov và Economist Style Guide
  chưa đọc trực tiếp nên không trích.

## Checklist trước khi giao

Năm mục đầu `validate_report.py` kiểm bằng máy (FAIL). Các mục sau đọc bằng mắt.

1. Không còn gạch dài (—) hay chấm phẩy (;) trong chữ hiển thị.
2. Không còn placeholder `%%TÊN%%`.
3. Không có từ nào trong danh sách ở mục 5.
4. Không có số kiểu tiếng Anh (12.5%, 1,234.5) ngoài giá trị gốc trong `<code>`.
5. Không có script ngoài, stylesheet ngoài trừ Google Fonts, không có sọc màu một cạnh hộp.
6. Mọi h2 có số (validate cảnh báo nếu thiếu). Đọc liền các h2 ra được bản tóm tắt.
7. Thay đổi của chỉ số % ghi bằng điểm. Mọi tỷ lệ có mẫu số.
8. `finding` không chứa nguyên nhân. Câu nhân quả chỉ đi với mức chắc chắn từ Rất có khả năng trở lên.
9. Tên chỉ tiêu đúng B02-DN và giữ nguyên suốt report.
10. Mỗi giới hạn dữ liệu nói rõ số bị lệch về phía nào.
