# Mô tả · 4 lăng kính

Mô tả trả lời **cái gì, ở đâu, khi nào**. Đầu ra là bản đồ hiện trạng: KPI đổi bao nhiêu, ở nhóm nào, từ
lúc nào. Kỷ luật của bước này: **chưa kết luận nguyên nhân**.

| # | Lăng kính | Câu hỏi | Đọc ở `descriptive.json` | Bẫy |
|---|---|---|---|---|
| 1 | Summary Stats | Mốc bình thường là bao nhiêu? | `summary_stats.<cột>` | Lệch phải thì trung bình bị kéo |
| 2 | Trend | Đang đi về đâu? | `overview`, `trend.*` | Tháng dài ngắn khác nhau, ngày lễ |
| 3 | Segmentation | Nhóm nào tạo ra thay đổi? | `segments`, `segments_2d` | Nhóm không MECE, 1 chiều đảo kết luận 2 chiều |
| 4 | Pareto | Nhóm nhỏ nào tạo ra phần lớn kết quả? | `pareto` | Tỷ lệ hiếm khi đúng 80/20 |

## 1. Summary Stats

- Dùng **trung vị** và **P25–P75** làm mốc. `shape: lệch phải` (skew > 1) thì trung bình bị vài giá trị
  lớn kéo lên. Viết: "giá trị điển hình quanh <trung vị>, một số giá trị lớn kéo trung bình lên <mean>".
- Không dùng "trung bình ± độ lệch chuẩn" cho dữ liệu lệch: khoảng đó không chứa 68% dữ liệu như phân
  phối chuẩn.
- So `current` với `baseline`: trung vị đứng yên mà trung bình đổi là do vài giá trị lớn, không phải cả
  phân phối dịch chuyển.

## 2. Trend

- **So theo ngày** (`overview.<kpi>.per_day`) khi hai kỳ khác số ngày. Quý 90 ngày so với quý 91 ngày đã
  lệch 1,1% trước khi có gì thay đổi.
- **So cùng kỳ** (`trend.same_period_history`) khi có mùa vụ. Một kỳ giảm so với kỳ liền trước có thể chỉ
  là mùa thấp điểm.
- **Theo tuần, theo tháng** (`trend.weekly`, `trend.monthly`): tìm điểm gãy. Tháng có `days_with_data`
  thấp hơn số ngày là tháng thiếu dữ liệu, không phải tháng giảm.
- Đánh dấu ngày lễ, ngày sale, ngày đổi quy định trong lời mô tả.

## 3. Segmentation

- Đọc `segments.<chiều>.<kpi>` theo `contribution_pct`: nhóm đóng góp bao nhiêu % mức thay đổi của tổng.
  Tổng luôn 100%. Một nhóm vượt 100% nghĩa là các nhóm khác đi ngược chiều.
- Nhóm giảm nhiều theo % nhưng tỷ trọng nhỏ (`share_current`) thì đóng góp ít. Báo cả hai.
- Với KPI tỷ lệ, `rate_effect` là phần do tỷ lệ trong nhóm đổi, `mix_effect` là phần do tỷ trọng các nhóm
  đổi. Tỷ lệ chung giảm mà không nhóm nào giảm là do mix.
- **1 chiều → 2 chiều** (`segments_2d`): chiều thật sự dẫn dắt hiện ra khi tách 2 chiều. Ví dụ một khu
  vực giảm theo 1 chiều, tách thêm theo kênh thì thấy chỉ giảm ở hai kênh của khu vực đó: kênh mới là
  chiều dẫn dắt.

## 4. Pareto

- `n_for_80pct`: số nhóm đầu tạo ra 80% kết quả. `top_20pct_share`: 20% nhóm đầu tạo ra bao nhiêu %.
- Viết đúng tỷ lệ thật ("12 trên 40 sản phẩm tạo ra 80% doanh thu thuần"), không viết "quy tắc 80/20".
- So với kỳ trước khi nói về rủi ro tập trung: mức tập trung tăng mới là phát hiện.

## Khi nào dừng Mô tả

Biết KPI đổi bao nhiêu (theo ngày, so cùng kỳ), ở nhóm nào (1 và 2 chiều), từ khi nào. Vì sao thì sang
Chẩn đoán.

## Ví dụ trung tính

Ngân hàng giả định, khoản vay tiêu dùng, tháng 8 → tháng 9:

| Lăng kính | Đọc được |
|---|---|
| Summary Stats | Giá trị khoản vay trung vị 45 triệu, không đổi. Trung bình 58 → 57 triệu do vài khoản lớn |
| Trend | Giải ngân mỗi ngày 64,5 → 58,7 (−9,1%), gãy từ tuần đầu tháng 9 |
| Segmentation | Khách hưởng lương: tỷ lệ duyệt đi ngang. Khách tự doanh: 50% → 32% |
| Pareto | 2 trên 9 lý do chiếm 71% hồ sơ bị từ chối, "thiếu chứng minh thu nhập" đứng đầu |
