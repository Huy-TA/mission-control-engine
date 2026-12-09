import json
p='projects/techworld/reports/story_text.json'
d=json.load(open(p,encoding='utf-8')); S=d['slides']
d['source']="Nguồn: techworld_ecommerce_dirty.csv (đã làm sạch) · Q3/2024 so với Q3/2023 · 471 dòng"
def ins(n,title,eyebrow,head,stat,body,k1,k2,chart=None):
    s=S[n]; s['title']=title; s['read']={"eyebrow":eyebrow,"head":head,"stat":stat,"body":body}
    s['kpis']=[{"v":k1[0],"l":k1[1]},{"v":k2[0],"l":k2[1]}]
    if chart is not None: s['chart']=chart
c=S['01']; c.update(brand="TechWorld · E-commerce",tag="Revenue Diagnostic · Q3/2024",
 report_name="Phân tích doanh thu\nQ3/2024 ==tăng 1,89%==",
 sub="Doanh thu thuần Q3/2024 tăng 5.700 (+1,89%) so với Q3/2023. Giá mỗi đơn tăng 4,27% bù cho số đơn giảm 2,28%, cùng lúc Direct và Organic tăng còn Google Ads giảm 33,21%.",
 meta=[{"label":"Presented to","value":"Ban điều hành TechWorld"},{"label":"Reporting period","value":"01/07–30/09/2024"},{"label":"Compared with","value":"01/07–30/09/2023"}])
e=S['02']; e['title']="Giá mỗi đơn bù số đơn giảm, doanh thu thuần ==tăng 5.700 (+1,89%)=="
e['governing']="Doanh thu thuần Q3/2024 đạt 307.000, tăng 5.700 (+1,89%) so với Q3/2023. Giá trị mỗi đơn tăng 4,27% bù cho số đơn giảm 2,28%. Direct và Organic tăng 29.990 trong khi Google Ads giảm 20.930, cùng lúc với việc cắt 26,67% chi phí marketing. Biên lợi nhuận giảm 1,21 pp nằm trong dải dao động thông thường, chưa xác nhận thay đổi thực sự."
e['pillars']=[
 {"role":"bad","head":"Doanh thu thuần +5.700 (+1,89%)","text":"Giá mỗi đơn tăng 4,27% bù số đơn giảm 2,28%, tháng 7 giảm 31,09% so với cùng kỳ","value":"+5.700","value_label":"Doanh thu thuần"},
 {"role":"bad","head":"Biên lợi nhuận −1,21 pp (trong dải dao động)","text":"Thay đổi chưa vượt ngưỡng dao động, chưa tìm nguyên nhân","value":"−1,21 pp","value_label":"Biên lợi nhuận"},
 {"role":"act","head":"Xem lại ngân sách Google Ads trước khi cắt tiếp","text":"Google Ads giảm 33,21% doanh thu cùng lúc cắt 26,67% chi phí, r=0,80 theo kênh","value":"r=0,80","value_label":"Chi phí × Doanh thu"}]
f=S['03']['columns']
f[0]['text']="Xu hướng doanh thu thuần và biên lợi nhuận Q3/2024 so với Q3/2023. Kiểm thống kê xem thay đổi có thực sự không (xác nhận)."
f[1]['text']="Phân khúc theo Nhà cung cấp (Supplier), Kênh (Traffic_Source), Vùng (Region), Ngành hàng (Category). Phân tích cây driver (lượng và giá). Kiểm giao hàng với hoàn đơn và điểm đánh giá."
f[2]['text']="Tổng hợp mọi yếu tố, loại giả thuyết không có bằng chứng. Đề xuất hành động cho Marketing, Sales và Operations."
ins('04',"Doanh thu thuần Q3/2024 ==tăng 1,89% theo ngày==, quay lại mức dương sau 2 quý giảm","Xu hướng",
 "Doanh thu thuần mỗi ngày tăng 1,89% (3.275 lên 3.337). Q3/2024 là quý đầu tiên dương sau Q1/2024 −6,90% và Q2/2024 −4,55%.",
 "Q3/2024 +1,89% / Q2/2024 −4,55%",
 "Bốn quý năm 2023 tăng mạnh: Q2 +34,47%, Q3 +21,01%, Q4 +31,81%. Q1/2024 đảo chiều giảm 6,90%, Q2/2024 giảm 4,55%, Q3/2024 tăng 1,89%. Theo tháng, T7/2024 giảm 31,09% so với cùng kỳ, T8 tăng 19,21% và T9 tăng 43,33%. Biên lợi nhuận Q3/2024 giảm 1,21 pp và nằm trong dải dao động thông thường.",
 ("3.337","Doanh thu/ngày Q3/2024"),("+1,89%","So với Q3/2023"))
ins('05',"Supplier_X và Supplier_D ==tăng 43.870==, ba nhà cung cấp còn lại giảm 38.170","Nhà cung cấp (Supplier)",
 "Supplier_X tăng 28.020 và Supplier_D tăng 15.850. Supplier_C giảm 20.200, Supplier_B giảm 16.820 và Supplier_A giảm 1.150.",
 "+43.870 / 2 nhà cung cấp tăng",
 "Hai nhà cung cấp tăng cộng lại +43.870, gấp 7,70 lần mức đổi chung (+5.700). Ba nhà cung cấp còn lại cộng lại −38.170. Mức tăng chung nhỏ vì hai nhóm gần như triệt tiêu nhau. Chưa có dữ liệu cho biết vì sao Supplier_X tăng, cần xác nhận với Sales.",
 ("+43.870","Tăng ở Supplier_X và D"),("−38.170","Giảm ở A, B và C"))
ins('06',"Giá mỗi đơn tăng 4,27% ==bù hơn mức giảm số đơn==, doanh thu mỗi ngày +61,96","Cây driver",
 "GMV trên mỗi đơn tăng 625,10 lên 651,80 (+4,27%) và đóng góp +138,28. Số đơn mỗi ngày giảm 2,28% (5,24 xuống 5,12), đóng góp −76,32.",
 "+138,28 giá / −76,32 lượng",
 "Doanh thu thuần mỗi ngày tăng từ 3.275 lên 3.337 (+61,96). Nhánh giá bù hơn nhánh lượng, tương đương 223,18% mức đổi so với −123,18% của số đơn. Tỷ trọng doanh thu giữ lại sau hoàn không đổi. Giả thuyết lượng giảm chỉ đúng một phần, giả thuyết giá giảm bị loại.",
 ("+4,27%","GMV trên mỗi đơn"),("−2,28%","Số đơn mỗi ngày"))
ins('07',"Biên lợi nhuận giảm 1,21 pp ==nằm trong dải dao động== thông thường","Kiểm dải dao động",
 "Cả 13 tuần của Q3/2024 nằm trong dải ±2σ và không có chuỗi 8 tuần cùng phía. Chưa đủ cơ sở tìm nguyên nhân.",
 "31,82% → 30,60% · −1,21 pp",
 "Biên lợi nhuận Q3/2022 là 31,40%, Q3/2023 là 31,82% và Q3/2024 là 30,60%. Lợi nhuận ròng giảm từ 95.861 xuống 93.954 (−1,99%). Khi tách 137 dòng có Unit_Price lớn hơn Sales, biên đổi từ 33,29% xuống 32,78% (−0,51 pp). Chi phí marketing và vận chuyển trên doanh thu đều giảm, nên không giải thích mức giảm biên.",
 ("30,60%","Biên lợi nhuận Q3/2024"),("−1,21 pp","So với Q3/2023"))
ins('08',"Direct và Organic ==tăng 29.990==, Google Ads giảm 20.930 (−33,21%)","Kênh (Traffic_Source)",
 "Direct tăng 15.010 (+37,66%) và Organic tăng 14.980 (+40,84%). Google Ads giảm 20.930 (−33,21%), Referral giảm 5.790 (−11,57%), Email giảm 1.710 (−3,86%).",
 "+29.990 / 2 kênh tăng · −20.930 Google Ads",
 "Hai kênh tăng cộng lại +29.990, gấp 5,26 lần mức đổi chung. Các kênh còn lại cộng lại −24.290. Unknown tăng 2.510 và Facebook Ads tăng 1.630. Direct và Organic không có chi phí marketing, cần xác nhận với Marketing xem có chiến dịch nào ngoài kênh trả phí tạo ra mức tăng này.",
 ("+29.990","Direct và Organic"),("−33,21%","Google Ads"),
 {"kind":"bridge","groups":[{"title":"Direct và Organic","items":["Direct","Organic"]},{"title":"Kênh khác","items":["Unknown","Facebook Ads","Email","Referral","Google Ads"]}]} if False else None)
ins('09',"West và North ==tăng 23.240==, East và South giảm 17.540","Vùng (Region)",
 "West tăng 12.930 (+16,11%) và North tăng 10.310 (+16,24%). East giảm 6.190 (−8,16%) và South giảm 11.350 (−13,88%).",
 "West +16,11% · North +16,24%",
 "Hai vùng tăng cộng lại +23.240, hai vùng giảm cộng lại −17.540, nên mức đổi chung là +5.700. Mức tăng không dồn vào một vùng duy nhất. Chưa có bằng chứng cho thấy vùng giảm gắn với kênh hay nhà cung cấp cụ thể.",
 ("+16,24%","North"),("−13,88%","South"))
ins('10',"Electronics ==tăng 10.700==, Audio giảm 5.360 (ngành hàng không lệch bất thường)","Ngành hàng (Category)",
 "Electronics tăng 10.700 và Wearables tăng 2.100. Audio giảm 5.360 và Accessories giảm 1.740.",
 "+10.700 Electronics / −5.360 Audio",
 "Electronics chiếm phần lớn doanh thu nên mức tăng 10.700 phản ánh quy mô hơn là một điểm bất thường. Hai ngành tăng cộng lại +12.800, hai ngành giảm cộng lại −7.100. Không có ngành hàng nào giải thích riêng mức thay đổi chung.",
 ("+10.700","Electronics"),("−5.360","Audio"))
ins('11',"Giá mỗi đơn vị bán tăng 14,27% ==trong khi số lượng giảm 10,84%==","Cây driver (GMV)",
 "GMV trên mỗi đơn vị bán tăng 466,41 lên 532,99 (+14,27%), đóng góp +441,11. Số lượng bán mỗi ngày giảm 7,02 xuống 6,26 (−10,84%), đóng góp −379,16.",
 "+441,11 giá / −379,16 lượng",
 "Khách mua ít đơn vị hơn nhưng với giá cao hơn. Số lượng bán giảm từ 646 xuống 576 (−70). Chưa rõ giá tăng do đổi cơ cấu sản phẩm hay tăng giá niêm yết, cần xác nhận với Sales.",
 ("+14,27%","Giá mỗi đơn vị bán"),("−10,84%","Số lượng bán mỗi ngày"))
ins('12',"Thời gian giao ==không đi cùng hoàn đơn== (r=−0,013), giả thuyết bị loại","Giao hàng × Hoàn trả",
 "Giao hàng chậm không đi cùng tỷ lệ hoàn cao (r=−0,013 trên 990 đơn).",
 "r=−0,013 · 990 đơn",
 "Nhóm 0–3 ngày có tỷ lệ hoàn 3,03%, nhóm 3–7 ngày 2,74%, nhóm 7–14 ngày 2,00% (50 đơn) và nhóm 14–60 ngày 0,00% (4 đơn, mẫu nhỏ). Tỷ lệ hoàn chung tăng từ 2,28% lên 3,61% (17 trên 471 đơn so với 11 trên 482 đơn) nhưng không có ý nghĩa thống kê (z=1,21).",
 ("3,03%","Hoàn đơn 0–3 ngày"),("2,00%","Hoàn đơn 7–14 ngày"))
ins('13',"Giao 7–14 ngày ==điểm đánh giá 1,77==, so với 4,48 ở nhóm dưới 3 ngày","Giao hàng × Đánh giá",
 "Số ngày giao có tương quan với điểm đánh giá (r=−0,511 trên 888 đơn). Nhóm 7–14 ngày (47 đơn) có điểm thấp nhất.",
 "r=−0,511 · 888 đơn",
 "Điểm đánh giá bình quân là 4,48 ở nhóm 0–3 ngày (414 đơn), 4,36 ở nhóm 3–7 ngày (426 đơn) và 1,77 ở nhóm 7–14 ngày (47 đơn). Nhóm 14–60 ngày chỉ có 1 đơn, mẫu nhỏ. Số ngày giao bình quân giảm từ 4,03 xuống 3,75.",
 ("4,48","Điểm nhóm 0–3 ngày"),("1,77","Điểm nhóm 7–14 ngày"))
ins('14',"Google Ads cắt chi phí 26,67% ==cùng lúc doanh thu giảm 33,21%==","Chi phí marketing × Doanh thu (kênh)",
 "Google Ads và Referral cắt chi phí marketing cùng lúc giảm doanh thu. Facebook Ads cắt chi phí 17,44% nhưng doanh thu vẫn tăng 3,23%.",
 "r=0,80 · 5 kênh",
 "Google Ads: chi phí −26,67%, doanh thu −33,21%. Referral: chi phí −20,48%, doanh thu −11,57%. Facebook Ads: chi phí −17,44%, doanh thu +3,23%. Email: chi phí −2,41%, doanh thu −3,86%. Direct và Organic không có chi phí marketing và tăng 37,66% và 40,84%, cần giải thích riêng.",
 ("r=0,80","Tương quan chi phí × doanh thu"),("−20.930","Google Ads")) 
S['14']['chart']={"groups":[{"title":"Kênh có thể gắn với chi phí marketing","items":["Google Ads","Referral","Facebook Ads","Email","Unknown"]},{"title":"Kênh không có chi phí marketing","items":["Direct","Organic"]}]}
S['08'].pop('chart',None) if S['08'].get('chart') is None else None
g=S['15']; g['title']="Giá mỗi đơn bù số đơn giảm, doanh thu ==tăng 5.700==, tháng 7 cần xác nhận"
g['factors']=[
 {"factor":"Giá mỗi đơn tăng","text":"GMV trên mỗi đơn tăng 4,27% và giá mỗi đơn vị bán tăng 14,27%, bù hơn mức giảm số đơn 2,28%.","value":"+4,27%","verdict":"main"},
 {"factor":"Chi phí marketing và kênh","text":"r=0,80 theo kênh. Google Ads (−26,67% chi phí, −33,21% doanh thu) và Referral (−20,48%, −11,57%) khớp, Facebook Ads (−17,44%, +3,23%) không khớp.","value":"r=0,80","verdict":"part"},
 {"factor":"Tháng 7 thấp bất thường","text":"T7/2024 giảm 31,09% so với cùng kỳ, nằm ngoài dải ±2σ, trong khi T8 tăng 19,21% và T9 tăng 43,33%. Chưa rõ nguyên nhân.","value":"−31,09%","verdict":"check"},
 {"factor":"Nhà cung cấp","text":"Supplier_X (+28.020) và Supplier_D (+15.850) tăng, Supplier_C (−20.200) và Supplier_B (−16.820) giảm. Cần xác nhận nguồn tăng ở Supplier_X.","value":"+43.870","verdict":"check"},
 {"factor":"Giao hàng chậm","text":"Nhóm giao 7–14 ngày (47 đơn) có điểm đánh giá 1,77 so với 4,48 ở nhóm dưới 3 ngày (r=−0,511). Không liên quan hoàn đơn.","value":"r=−0,511","verdict":"watch"},
 {"factor":"Ngành hàng và vùng","text":"Electronics tăng 10.700 theo quy mô, West và North tăng, East và South giảm. Không có nhóm nào giải thích riêng mức đổi chung.","value":"+10.700","verdict":"out"},
 {"factor":"Các yếu tố đã loại","text":"Giá giảm (giá tăng 4,27%), hoàn đơn tăng (z=1,21, không có ý nghĩa thống kê), biên lợi nhuận (within_noise), chi phí vận chuyển và marketing trên doanh thu.","value":"loại bỏ","verdict":"out"}]
g['cause']={"label":"Nguyên nhân gốc · cần xác nhận","text":"**Nhiều khả năng:** mức tăng 5.700 đến từ giá mỗi đơn vị bán tăng 14,27% và hai kênh Direct, Organic. Google Ads giảm 20.930 cùng lúc với cắt chi phí 26,67%. Tháng 7 giảm 31,09% và nguồn tăng ở Supplier_X cần xác nhận riêng với Sales."}
m=S['16']; m['read']={"eyebrow":"Ưu tiên hành động","head":"Ba hành động ưu tiên theo bằng chứng và độ dễ triển khai.",
 "stat":"3 khuyến nghị · P1 cần ra quyết định sớm",
 "body":"P1 (xem lại ngân sách Google Ads) có bằng chứng rõ nhất nhưng chỉ khớp ở hai trong ba kênh bị cắt. P2 (tìm nguyên nhân tháng 7) cần thêm dữ liệu trước khi hành động. P3 (giảm đơn giao trên 7 ngày) tác động đến điểm đánh giá, không đến hoàn đơn."}
m['kpis']=[{"v":"3","l":"Khuyến nghị"},{"v":"P1","l":"Ưu tiên cao nhất"}]
m['chart']['items']=[{"id":"R1","name":"Xem lại ngân sách Google Ads","ease":75,"impact":80,"priority":"P1"},{"id":"R2","name":"Tìm nguyên nhân tháng 7 giảm","ease":50,"impact":65,"priority":"P2"},{"id":"R3","name":"Giảm tỷ lệ đơn giao trên 7 ngày","ease":55,"impact":45,"priority":"P3"}]
m['chart']['y_label']="Tác động lên doanh thu thuần"
r=S['17']['rows']
r[0].update(head="Xem lại ngân sách Google Ads trước khi cắt tiếp.",text="Theo dõi doanh thu thuần theo kênh và chi phí marketing theo kênh.",due="30 ngày")
r[1].update(head="Tìm nguyên nhân tháng 7 giảm 31,09% so với cùng kỳ.",text="Theo dõi doanh thu thuần theo tháng và số đơn theo tuần.",due="30 ngày")
r[2].update(head="Giảm tỷ lệ đơn giao trên 7 ngày để cải thiện điểm đánh giá.",text="Theo dõi Số ngày giao bình quân và Điểm đánh giá bình quân.",due="Q2/2025")
S['17']['bottomline']="Nhiều khả năng mức tăng 5.700 (+1,89%) doanh thu thuần Q3/2024 đến từ giá mỗi đơn vị bán tăng 14,27% và hai kênh Direct, Organic, trong khi Google Ads giảm 33,21% cùng lúc cắt chi phí. Cần dữ liệu thêm về lý do tháng 7 giảm mạnh và nguồn tăng ở Supplier_X."
for k in S:
    for key in ('chart',):
        pass
json.dump(d,open(p,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
