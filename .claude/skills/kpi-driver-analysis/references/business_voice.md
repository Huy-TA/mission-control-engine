# Giọng văn cho `findings.json`

Người đọc là lãnh đạo. Họ đánh giá độ tin cậy của phân tích một phần qua câu chữ: văn nói, ẩn dụ hay giọng
kịch tính làm giảm uy tín của cả bản phân tích dù số đúng. **Mô tả bằng dữ liệu, không mô tả bằng cảm xúc.**

`kda.py check` chặn những lỗi đo được (dấu, từ cấm, tiêu đề không có số). Phần còn lại là việc của người viết.

## Mười quy tắc

1. **Kết luận đặt lên đầu**, từ `answer` xuống từng câu mở đoạn. (Minto, UK Government Analysis Function)
2. **Tiêu đề là câu kết luận có con số**, không phải nhãn chủ đề. "Doanh thu theo kênh" là nhãn. "Ba kênh
   chiếm toàn bộ mức giảm doanh thu thuần, các kênh còn lại tăng" là kết luận. Đọc liền các `title` phải ra
   bản tóm tắt cả báo cáo.
3. **Số cụ thể thay cho từ chỉ mức độ.** "Chi phí tăng mạnh" → "Chi phí tăng 1,2 tỷ đồng (+35%)".
4. **Con số nào cũng có mốc so sánh**: kỳ trước, cùng kỳ, mục tiêu.
5. **Tỷ lệ kèm mẫu số**: "13 trên 371 đơn (3,5%)".
6. **Mỗi câu một thông điệp**, khoảng 35 âm tiết trở xuống.
7. **Động từ cụ thể.** Không dùng "thúc đẩy", "tối ưu hóa", "tận dụng", "triển khai giải pháp".
8. **Một khái niệm một tên**, đúng thuật ngữ kế toán: doanh thu thuần, lợi nhuận gộp, biên lợi nhuận. GMV
   gọi là GMV.
9. **Tách cái dữ liệu cho thấy khỏi cái người phân tích suy luận**: `finding` là dữ liệu, `insight` là suy
   luận có bằng chứng, kèm `certainty`. (ICD 203)
10. **Nói rõ giới hạn** trong `data_notes`: giới hạn là gì, làm số ước tính cao hay thấp.

## Con số

- **% khác điểm phần trăm.** 10% giảm 1 điểm phần trăm thì còn 9%. Viết "biên lợi nhuận giảm từ 24%
  xuống 21%, tức giảm 3 điểm". (ONS)
- Ghi cả tuyệt đối lẫn tương đối: "giảm 23.030 (−52,5%)".
- Định dạng Việt Nam: dấu chấm hàng nghìn, dấu phẩy thập phân (1.234.567,8). Dấu % viết liền.
- Làm tròn nhất quán: phần trăm 1 chữ số thập phân, điểm phần trăm 2 chữ số khi mức đổi dưới 1 điểm.
- Chỉ dùng số có trong `analysis/*.json`. Số tự cộng thì kiểm lại bằng tay.

## Mức chắc chắn (`certainty`)

| Giá trị | Viết trong câu | Khi nào |
|---|---|---|
| `da_kiem_chung` | "Dữ liệu cho thấy" | Số đo trực tiếp, đã đối soát |
| `gan_nhu_chac_chan` | "Gần như chắc chắn" | ≥ 95% · có đối chứng |
| `rat_co_kha_nang` | "Rất có khả năng" | 80–95% · khớp cả LÀ lẫn KHÔNG LÀ, không có giải thích khác |
| `nhieu_kha_nang` | "Nhiều khả năng" | 55–80% · khớp nhưng còn giải thích khác hoặc mẫu nhỏ |
| `kha_nang_ngang_nhau` | "Khả năng ngang nhau" | 45–55% |
| `it_kha_nang` | "Ít khả năng" | 20–45% |
| `chua_du_du_lieu` | "Chưa đủ dữ liệu để kết luận" | Không ước lượng được |

Thang theo ICD 203. Nguồn khác dùng ngưỡng khác (IPCC: "likely" ≥ 66%), nên báo cáo dùng một thang và
in ở phụ lục. `verdict: within_noise` thì `certainty` không cao hơn `nhieu_kha_nang`.

**Tương quan:** viết "tăng cùng lúc với", "trùng thời điểm với". Chỉ viết "do", "dẫn đến" khi có bằng
chứng loại được giải thích khác, và khi đó `certainty` ≥ `rat_co_kha_nang`. Không dùng "đáng kể" theo nghĩa
thông thường, chỉ viết "có ý nghĩa thống kê" khi đã kiểm định (`rate_tests`).

## Từ cần tránh

| Tránh | Dùng |
|---|---|
| tăng vọt, nhảy vọt, phi mã · lao dốc, tụt dốc, cú sụt | tăng 48% · giảm 22% · giảm còn |
| gánh X% doanh thu | chiếm, đóng góp X% doanh thu |
| khỏe mạnh, ốm yếu (công ty, quý) | ổn định, suy yếu |
| thủ phạm, tội đồ | nguyên nhân trực tiếp, yếu tố chính |
| tử huyệt, bỏ trứng một giỏ | rủi ro tập trung |
| che giấu (số liệu) | không phản ánh |
| làn sóng (trả hàng) | đợt tăng |
| đứt gãy (vận hành) | gián đoạn, quá tải |
| mức lời, lãi mỏng | biên lợi nhuận X%, giảm X điểm |
| rất, cực kỳ, khá, đáng kể (không kèm số) | con số kèm mốc so sánh |
| chắc chắn là, rõ ràng | một mức trong thang ở trên |
| tiến hành thực hiện việc phân tích | phân tích |

**Dấu câu:** không dùng gạch dài (—) và chấm phẩy (;). Tách thành hai câu hoặc dùng dấu phẩy.

## Cấu trúc

- `answer`: bối cảnh và câu trả lời trong một câu, có số. `answer_detail`: nguyên nhân chính của từng KPI.
- Mỗi section: Phát hiện → Bằng chứng → Giải thích → Hàm ý. Khuyến nghị để ở mục riêng.
- `recommendations[].action` mở đầu bằng động từ, có người phụ trách (`owner`) và chỉ số theo dõi (`metric`).

## Trước → sau

| Trước | Sau |
|---|---|
| "Giải ngân lao dốc, khách tự doanh là thủ phạm." | "Khoản vay giải ngân mỗi ngày giảm 9,1%. Tỷ lệ duyệt của khách tự doanh giảm từ 50% xuống 32%, khách hưởng lương đi ngang." |
| "Tỷ lệ duyệt mỏng đi do quy định mới." | "Tỷ lệ duyệt giảm 5,7 điểm, cùng lúc với quy định sao kê 6 tháng có hiệu lực từ 01/09." |
| "Thiếu giấy tờ gây ra từ chối hàng loạt." | "Lý do 'thiếu chứng minh thu nhập' tăng từ 18% lên 52% số hồ sơ tự doanh bị từ chối." |
| "Hồ sơ nộp giảm đáng kể." | "Hồ sơ nộp giảm 3,3% (4.000 xuống 3.870), theo ngày đi ngang ở 129 hồ sơ." |

Nguồn: Minto, *The Pyramid Principle* · Knaflic, *Storytelling with Data* · UK Government Analysis Function,
*Writing about data* · ONS Service Manual, *Percentages* · ODNI, *ICD 203* · IPCC AR5 Uncertainty Guidance
Note · Thông tư 200/2014/TT-BTC (mẫu B02-DN).
