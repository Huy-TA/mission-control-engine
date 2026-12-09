import json
p='projects/techworld/reports/story_text.json'
d=json.load(open(p,encoding='utf-8')); S=d['slides']
S['07']['exhibit']="Biên lợi nhuận Q3 qua các năm · %"
S['01']['sub']="Doanh thu thuần Q3/2024 tăng 5.700 (+1,89%) so với Q3/2023. Giá mỗi đơn tăng 4,27% bù số đơn giảm 2,28%, Google Ads giảm 33,21%."
S['14']['kpis'][0]['l']="Chi phí × doanh thu"
S['09']['title']="West và North ==tăng 12.930 và 10.310==, East và South giảm"
S['09']['read']['body']="West tăng 12.930 (+16,11%), North tăng 10.310 (+16,24%), East giảm 6.190 (−8,16%) và South giảm 11.350 (−13,88%). Mức tăng chung +5.700 là chênh lệch giữa hai vùng tăng và hai vùng giảm. Mức tăng không dồn vào một vùng duy nhất. Chưa có bằng chứng cho thấy vùng giảm gắn với kênh hay nhà cung cấp cụ thể."
S['10']['read']['body']="Electronics chiếm phần lớn doanh thu nên mức tăng 10.700 phản ánh quy mô hơn là một điểm bất thường. Wearables tăng 2.100, Accessories giảm 1.740 và Audio giảm 5.360. Không có ngành hàng nào giải thích riêng mức thay đổi chung."
F=S['15']['factors']
t=["GMV trên mỗi đơn +4,27% và giá mỗi đơn vị bán +14,27%, bù hơn mức giảm số đơn 2,28%.",
"r=0,80 theo kênh. Google Ads và Referral khớp, Facebook Ads (chi phí −17,44%, doanh thu +3,23%) không khớp.",
"T7/2024 giảm 31,09% so với cùng kỳ, ngoài dải ±2σ. T8 tăng 19,21%, T9 tăng 43,33%. Chưa rõ nguyên nhân.",
"Supplier_X +28.020 và Supplier_D +15.850 tăng, Supplier_C −20.200 và B −16.820 giảm. Cần xác nhận với Sales.",
"Nhóm giao 7–14 ngày (47 đơn) có điểm 1,77 so với 4,48 ở nhóm dưới 3 ngày. Không liên quan hoàn đơn.",
"Electronics +10.700 theo quy mô. West và North tăng, East và South giảm. Không nhóm nào lệch riêng.",
"Giá giảm, hoàn đơn tăng (z=1,21, không có ý nghĩa thống kê), biên lợi nhuận, chi phí trên doanh thu."]
for f,x in zip(F,t): f['text']=x
json.dump(d,open(p,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
