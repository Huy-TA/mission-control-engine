import json
f={
"title":"TechWorld Q3−2024",
"subtitle":"Kết quả kinh doanh · Mô tả và Chẩn đoán",
"answer":"Doanh thu thuần Q3−2024 đạt 307.000, tăng 5.700 (+1,9%) so với Q3−2023, nhờ giá trị mỗi đơn tăng 4,3% bù cho số đơn giảm 2,3%, cùng lúc kênh Direct và Organic tăng mạnh còn Google Ads giảm 33,2%.",
"answer_detail":"Doanh thu thuần: thay đổi thực sự theo kiểm tra cùng kỳ theo tháng, nhưng chủ yếu do tháng 7 giảm 31,1% rồi tháng 8 và tháng 9 tăng mạnh. Biên lợi nhuận: giảm 1,21 điểm nằm trong dải dao động thông thường, chưa xác nhận thay đổi thực sự.",
"sections":[
{"id":"doanh-thu","label":"Doanh thu","kpi":"net_revenue",
"title":"Doanh thu thuần tăng 5.700 (+1,9%), giá mỗi đơn tăng 4,3% và kênh Direct, Organic bù mức giảm của Google Ads",
"finding":"Doanh thu thuần Q3−2024 đạt 307.000, tăng 5.700 (+1,9%) so với 301.300 của Q3−2023, cùng mức +1,9% theo ngày. Số đơn giảm từ 482 xuống 471 (−2,3%) và số lượng bán mỗi ngày giảm 10,8%. Theo kênh, Direct tăng 15.010 (+37,7%) và Organic tăng 14.980 (+40,8%). Google Ads giảm 20.930 (−33,2%), Referral giảm 5.790 (−11,6%) và Email giảm 1.710 (−3,9%). Theo tháng, tháng 7 giảm 31,1% so với cùng kỳ, tháng 8 tăng 19,2% và tháng 9 tăng 43,3%.",
"evidence":[
{"ref":"diagnostic.isolate.trees.0","view":"tree","caption":"Cây driver: đóng góp của từng nhánh vào mức thay đổi doanh thu thuần mỗi ngày"},
{"ref":"diagnostic.explain.segment_pairs.0","view":"pairs","caption":"Thay đổi chi phí marketing và doanh thu thuần theo kênh (Q3−2024 so với Q3−2023)"}],
"insight":"Cây driver cho thấy GMV trên mỗi đơn tăng từ 625 lên 652 (+4,3%) và đóng góp 223% mức tăng, còn số đơn mỗi ngày giảm 2,3% (−123%). Trên nhánh GMV, giá mỗi đơn vị bán tăng từ 466 lên 533 (+14,3%) trong khi số lượng bán mỗi ngày giảm 10,8%. Thay đổi chi phí marketing tương quan với thay đổi doanh thu thuần theo kênh (r=0,80 trên 5 kênh có chi phí). Google Ads cắt chi phí 26,7% cùng lúc doanh thu giảm 33,2%, Referral cắt 20,5% cùng lúc giảm 11,6%. Facebook Ads cắt chi phí 17,4% nhưng doanh thu vẫn tăng 3,2%, nên quan hệ chưa đồng đều ở mọi kênh.",
"certainty":"nhieu_kha_nang",
"implication":"Mức tăng đến từ giá và từ hai kênh không tốn chi phí marketing, trong khi lượng bán giảm. Cần xem lại ngân sách Google Ads trước khi cắt tiếp và theo dõi riêng tháng 7, tháng thấp bất thường so với cùng kỳ.",
"card":{"title":"Doanh thu thuần +5.700 (+1,9%)","text":"Giá mỗi đơn tăng 4,3% bù số đơn giảm 2,3%, Google Ads giảm 33,2%"},
"hypotheses":[
{"id":"H1","text":"Doanh thu thuần giảm vì số đơn giảm (lượng)","evidence":"Doanh thu thuần không giảm mà tăng 1,9%. Số đơn mỗi ngày giảm 2,3% (từ 5,24 xuống 5,12), đóng góp −123% trong cây driver và bị nhánh giá bù hơn mức giảm.","verdict":"partial","verdict_text":"Lượng giảm nhưng bị giá bù"},
{"id":"H2","text":"Doanh thu thuần giảm vì giá trị mỗi đơn hoặc giá mỗi đơn vị giảm (giá)","evidence":"GMV trên mỗi đơn tăng từ 625 lên 652 (+4,3%), GMV trên mỗi đơn vị bán tăng từ 466 lên 533 (+14,3%). Yếu tố giá đi ngược giả thuyết.","verdict":"rejected","verdict_text":"Giá tăng, không giảm"},
{"id":"H3","text":"Doanh thu thuần giảm vì hoàn trả tăng","evidence":"Tỷ lệ hoàn đơn tăng từ 2,28% lên 3,61% (17 trên 471 đơn so với 11 trên 482 đơn) nhưng kiểm định hai tỷ lệ không có ý nghĩa thống kê (p=0,225). Tỷ trọng doanh thu giữ lại sau hoàn không đổi.","verdict":"rejected","verdict_text":"Không có ý nghĩa thống kê"},
{"id":"H4","text":"Kênh bị cắt chi phí marketing là kênh giảm doanh thu thuần","evidence":"r=0,80 giữa thay đổi chi phí marketing và thay đổi doanh thu thuần theo kênh (5 kênh có chi phí). Google Ads (−26,7% chi phí, −33,2% doanh thu) và Referral (−20,5%, −11,6%) khớp, Facebook Ads (−17,4% chi phí, +3,2% doanh thu) không khớp.","verdict":"partial","verdict_text":"Khớp ở 2 trên 3 kênh bị cắt"},
{"id":"H5","text":"Giao hàng chậm đi cùng tỷ lệ hoàn cao hơn và điểm đánh giá thấp hơn","evidence":"Delivery_Days không tương quan với hoàn trả (r=−0,013). Delivery_Days tương quan với điểm đánh giá (r=−0,511): nhóm giao 7−14 ngày (47 đơn) có điểm 1,8 so với 4,5 ở nhóm giao dưới 3 ngày.","verdict":"partial","verdict_text":"Chỉ ảnh hưởng đánh giá"},
{"id":"H6","text":"Mức giảm dồn vào một ngành hàng, vùng hoặc nhà cung cấp","evidence":"Không có mức giảm chung để dồn vào một nhóm. Chiều dẫn dắt mức thay đổi là Supplier: Supplier_X và Supplier_D tăng, Supplier_A, Supplier_B và Supplier_C không tăng. Theo vùng, West và North tăng còn East và South giảm.","verdict":"partial","verdict_text":"Tăng dồn vào Supplier_X và D"}]},
{"id":"bien-loi-nhuan","label":"Biên lợi nhuận","kpi":"margin",
"title":"Biên lợi nhuận giảm 1,21 điểm (31,82% xuống 30,60%) nằm trong dải dao động thông thường",
"finding":"Biên lợi nhuận Q3−2024 đạt 30,60%, giảm 1,21 điểm so với 31,82% của Q3−2023. Cả 13 tuần của kỳ hiện tại nằm trong dải cộng trừ 2 lần độ lệch chuẩn, không có chuỗi 8 tuần liên tục cùng phía đường trung bình. Lợi nhuận ròng giảm từ 95.861 xuống 93.954 (−2,0%).",
"evidence":[{"ref":"descriptive.trend.same_period_history.margin","view":"history","caption":"Biên lợi nhuận Q3 qua các năm"}],
"insight":"Biên lợi nhuận chưa vượt dải dao động thông thường nên không có cơ sở chẩn đoán nguyên nhân trong kỳ này. Khi tách 137 dòng RULE (Unit_Price lớn hơn Sales), biên lợi nhuận đổi từ 33,29% xuống 32,78% và mức thay đổi thu hẹp còn −0,51 điểm.",
"certainty":"nhieu_kha_nang",
"implication":"Biên lợi nhuận chưa cần can thiệp. Cần làm rõ 137 dòng Unit_Price lớn hơn Sales vì nhóm này chiếm phần lớn mức giảm biên.",
"card":{"title":"Biên lợi nhuận −1,21 điểm (trong dải dao động)","text":"Thay đổi chưa vượt ngưỡng dao động, chưa tìm nguyên nhân"},
"points_title":"Giả thuyết chi phí H7",
"points":[
{"label":"Chi phí marketing / doanh thu","text":"Tỷ lệ giảm từ 1,41% xuống 1,11% (−0,30 điểm). Chi phí giảm theo hướng thuận lợi cho biên, không giải thích được mức giảm biên."},
{"label":"Chi phí vận chuyển / doanh thu","text":"Tỷ lệ giảm từ 1,30% xuống 1,19% (−0,11 điểm). Cùng hướng thuận lợi, không giải thích được mức giảm biên."}],
"hypotheses":[
{"id":"H7","text":"Biên lợi nhuận đổi vì chi phí marketing hoặc vận chuyển trên doanh thu thuần đổi (chi phí)","evidence":"Biên lợi nhuận chưa xác nhận thay đổi thực sự (within_noise). Chi phí marketing trên doanh thu giảm 0,30 điểm và chi phí vận chuyển trên doanh thu giảm 0,11 điểm, cả hai theo hướng thuận lợi.","verdict":"untested","verdict_text":"Biên chưa thay đổi thực sự"}]}],
"context":{"scope":"TechWorld e-commerce, 5.370 dòng đơn hàng 2022−2024, kỳ phân tích Q3−2024 (92 ngày, 471 dòng)","comparison":"So cùng kỳ năm trước Q3−2023 (92 ngày, 519 dòng) vì dữ liệu trải 3 năm và có mùa vụ"},
"recommendations":[
{"priority":"P1","action":"Xem lại ngân sách Google Ads trước khi cắt tiếp","evidence":"Google Ads cắt chi phí 26,7% cùng lúc doanh thu giảm 33,2% (−20.930), r=0,80 giữa thay đổi chi phí và doanh thu theo kênh","owner":"Marketing","metric":"Doanh thu thuần theo kênh, chi phí marketing theo kênh"},
{"priority":"P2","action":"Tìm nguyên nhân tháng 7 giảm 31,1% so với cùng kỳ","evidence":"Tháng 7 nằm ngoài dải ±2σ của 12 tháng trước, trong khi tháng 8 tăng 19,2% và tháng 9 tăng 43,3%","owner":"Sales","metric":"Doanh thu thuần theo tháng, số đơn theo tuần"},
{"priority":"P3","action":"Giảm tỷ lệ đơn giao trên 7 ngày để cải thiện điểm đánh giá","evidence":"Nhóm Delivery_Days 7−14 ngày có điểm đánh giá bình quân 1,8 so với 4,5 ở nhóm giao dưới 3 ngày (r=−0,511 trên 888 đơn có đánh giá)","owner":"Operations","metric":"Avg Delivery Days, Avg Review Rating"}],
"conclusion":"Nhiều khả năng mức tăng 5.700 (+1,9%) doanh thu thuần Q3−2024 đến từ giá mỗi đơn vị tăng 14,3% và hai kênh Direct, Organic, trong khi Google Ads giảm 33,2% cùng lúc cắt chi phí. Cần dữ liệu thêm về lý do tháng 7 giảm mạnh và về nguồn tăng ở Supplier_X.",
"open_questions":[
"Vì sao tháng 7 giảm 31,1% so với cùng kỳ rồi tháng 8 và tháng 9 tăng mạnh? Có sự cố vận hành hay khuyến mãi lệch tháng không?",
"Giá mỗi đơn vị bán tăng 14,3% do đổi cơ cấu sản phẩm hay do tăng giá niêm yết?",
"Direct và Organic tăng 37,7% và 40,8%: có chiến dịch nào ngoài marketing có chi phí tạo ra mức tăng này không?"],
"data_notes":[
{"title":"137 dòng RULE: Unit_Price lớn hơn Sales","text":"Nhóm này được tính riêng. Bỏ ra: biên lợi nhuận Q3−2024 là 32,78% và mức thay đổi thu hẹp còn −0,51 điểm. Doanh thu thuần không đổi khi bỏ nhóm này.","bias":"low_confidence"},
{"title":"2 ngày thiếu dữ liệu trong Q3−2023","text":"Q3−2023 có 90/92 ngày có dữ liệu. Doanh thu thuần theo ngày được chuẩn hóa theo 92 ngày của kỳ nên so sánh vẫn cùng cơ sở.","bias":"under"},
{"title":"Doanh thu thuần bằng GMV","text":"Trong dữ liệu, doanh thu thuần bằng GMV ở cả hai kỳ dù có 17 đơn hoàn ở Q3−2024. Cần xác nhận cách ghi doanh số của đơn hoàn với bên giữ dữ liệu.","bias":"over"}]}
json.dump(f,open('projects/techworld/analysis/findings.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)
