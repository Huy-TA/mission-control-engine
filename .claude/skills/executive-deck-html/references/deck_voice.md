# Giọng văn và cách viết số trên deck

Người đọc là lãnh đạo, đọc deck trong vài phút để ra quyết định. Họ đánh giá độ tin cậy của cả phân tích một phần qua
câu chữ. **Mô tả bằng dữ liệu, không bằng cảm xúc.** `deck.py check` chặn lỗi đo được, phần còn lại là việc của người viết.

## Deck kể lại `findings.json`, không phân tích lại

- Mọi số lấy từ `analysis/*.json` hoặc từ chart script vẽ. Không tự tính số mới. Cần số tự cộng hay tự chia thì kiểm
  bằng tay, rồi giữ cảnh báo của `check` làm dấu cho người duyệt.
- **Không nâng mức kết luận.** Mỗi section trong `findings.json` có `certainty`. Câu trên deck giữ đúng mức đó:

| `certainty` | Viết trên deck |
|---|---|
| `da_kiem_chung` | "Dữ liệu cho thấy" |
| `gan_nhu_chac_chan` | "Gần như chắc chắn" |
| `rat_co_kha_nang` | "Rất có khả năng" |
| `nhieu_kha_nang` | "Nhiều khả năng" |
| `kha_nang_ngang_nhau`, `it_kha_nang`, `chua_du_du_lieu` | nêu là giả thuyết, "cần xác nhận với <bộ phận>" |

- "do", "vì", "khiến", "dẫn đến" chỉ dùng khi phần chẩn đoán đã kiểm và `certainty` từ `rat_co_kha_nang` trở lên.
  Chưa kiểm thì viết "cùng lúc với", "đi cùng".
- `open_questions` của findings lên slide diagnosis thành phần "cần xác nhận", không biến thành kết luận.

## Câu

- Mỗi câu một thông điệp, theo thứ tự Phát hiện → Bằng chứng → Hàm ý.
- Tiêu đề là câu kết luận có số, đọc riêng vẫn hiểu. Đọc liền các tiêu đề phải ra bản tóm tắt cả deck.
- Động từ cụ thể. Không "thúc đẩy", "tối ưu hóa", "tận dụng", "giải pháp toàn diện", "tiến hành thực hiện".
- Không ẩn dụ, không kịch tính: tăng vọt, lao dốc, bùng nổ, quả bom, thủ phạm, báo động, làn sóng, đứt gãy.
- Từ chỉ mức độ (đáng kể, rất nhiều, mạnh mẽ) phải có số đi kèm, tốt nhất là thay hẳn bằng số.
- **Không dùng dấu — và dấu ;**. Tách hai câu hoặc dùng dấu phẩy. Gạch ngắn – chỉ dùng cho khoảng (17,63–20,10%).
- Giá trị trong dữ liệu viết không dấu thì lên slide viết có dấu (`rename` trong chart).

## Số

- Kiểu Việt: dấu chấm hàng nghìn, dấu phẩy thập phân, dấu trừ "−": 12,07% · 440.250 · −5,56 pp.
- Tỷ lệ và mức đổi tỷ lệ 2 chữ số thập phân.
- **Chênh lệch giữa hai tỷ lệ viết pp**, không viết %: "biên lợi nhuận giảm 1,14 pp", không "giảm 1,14%".
- Tỷ lệ chính kèm mẫu số ở lần nhắc đầu: "3,50% (13 trên 371 đơn)".
- Con số nào cũng có mốc so sánh: kỳ trước, cùng kỳ, mục tiêu. Ghi cả tuyệt đối lẫn tương đối: "giảm 23.030 (−52,53%)".
- Nhóm dưới 30 dòng (hay 30 đơn) ghi số lượng và gọi là **mẫu nhỏ**.
- Tiền ghi đúng đơn vị của dữ liệu. Đổi đơn vị (nghìn đồng → triệu đồng) thì ghi rõ trên exhibit.

## Tiếng Việt chuẩn

`deck.py outline` và `check` in các dòng `[tiếng Việt]`. Cụm sáo là lỗi, còn lại là cảnh báo. Sửa hết trong file chữ
trước khi trình storyline.

- **Viết như người Việt viết báo cáo, không dịch từ cấu trúc tiếng Anh.** "Dùng X thì đạt Y", không "Bằng cách sử dụng X,
  chúng ta có thể đạt được Y". Có chủ thể thì viết câu chủ động: "Phòng Marketing cắt ngân sách", không "Ngân sách được
  cắt bởi Phòng Marketing".
- **Câu dịch sát hay gặp:** chi phí "đứng yên" → "gần như không đổi" · "chiều dẫn dắt" → "yếu tố giải thích phần lớn mức
  giảm" · "cùng nhịp" → "cùng tỷ lệ" · "nhắm lấy lại" → "để lấy lại" · "kém hiệu quả đi" → "hiệu quả giảm" · "là việc có
  bằng chứng mạnh nhất" → "là đề xuất có cơ sở dữ liệu rõ nhất".
- **Không mở câu sáo** ("Trong bối cảnh…", "Với sự phát triển…", "Tóm lại…"), không "bức tranh toàn cảnh", "hệ sinh thái",
  "đột phá", "thay đổi cuộc chơi", không chèn leverage, landscape, robust.
- **Chữ tiếng Anh:** chỉ giữ từ người trong ngành ở Việt Nam dùng hằng ngày (online, marketing, email, voucher). Tên kênh,
  tên cột lấy từ dữ liệu giữ như dữ liệu (Referral, Google Ads, Organic). Thuật ngữ giữ lại mà người đọc có thể chưa quen
  thì giải thích ở lần đầu. Thuật ngữ người đọc đã quen: thêm vào `CLAUDE.md` của project một dòng
  `Thuật ngữ giữ nguyên: AOV, CPA`.
- **Viết tắt:** không tự chế (ĐH, KH, DT, LN). Viết tắt giữ lại thì ghi đủ ở lần đầu: "giá trị đơn bình quân (AOV)".
- **Một khái niệm, một cách gọi trong cả deck.** Đã gọi "biên lợi nhuận gộp" thì không đổi sang "biên gộp" hay "biên lợi
  nhuận" ở slide sau.
- **Quý và năm:** trong câu viết "quý 1/2024", trên chart và dòng số viết "Q1/2024". Không viết năm 2 chữ số (Q1/24).
  Viết "hơn 25" thay cho "25+".
- **Dấu câu:** không đặt dấu phẩy trước "và", "hoặc" khi liệt kê. Đặt dấu phẩy trước vế "nếu", "khi", "vì" đứng sau.
- **Câu tối đa 45 tiếng.** Dài hơn thì tách hai câu.

## Khuyến nghị

- Mở đầu bằng động từ. Có bộ phận phụ trách, chỉ số theo dõi, hạn.
- `findings.json` không có hạn thì đề xuất hạn trong storyline nháp và hỏi người duyệt, không tự chốt.
- Hàm ý chưa đủ bằng chứng thì khuyến nghị là "kiểm thêm", không phải "làm ngay".

## Trước → sau

| Trước | Sau |
|---|---|
| Phân tích doanh thu theo vùng | Miền Bắc giảm ==18,40%==, chiếm 72,10% mức giảm chung |
| Tỷ lệ hủy tăng 2,1% | Tỷ lệ hủy tăng 2,10 pp, từ 6,00% (180 trên 3.000 đơn) lên 8,10% |
| Chi phí vận chuyển tăng vọt khiến lợi nhuận lao dốc | Chi phí vận chuyển tăng 14,20% cùng lúc với lợi nhuận giảm 9,80%, cần xác nhận với Vận hành |
| Cần tối ưu hóa ngân sách quảng cáo | Chuyển 20% ngân sách từ kênh A sang kênh B trong 30 ngày (Trưởng nhóm marketing) |
| Chi phí mỗi đơn đứng yên | Chi phí mỗi đơn gần như không đổi (10,76 → 10,73) |
| Số đơn giảm cùng nhịp ngân sách | Số đơn giảm cùng tỷ lệ với ngân sách: −37,88% so với −38,03% |
| ĐH giảm 50 ở ba kênh, Q1/24 | Số đơn giảm 50 ở ba kênh trong quý 1/2024 |

Một số quy tắc ở mục Tiếng Việt chuẩn phỏng theo các skill localize-vi (i18n-agent/i18nstack), anti-ai-writing
(hoangvantuan/skills) và vietnamese-copy-polish (ducdg88/ducpt-skills), cả ba theo giấy phép MIT.
