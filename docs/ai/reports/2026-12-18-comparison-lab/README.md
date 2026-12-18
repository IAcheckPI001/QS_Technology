# So sánh model theo nhu cầu khách hàng · P0.6 và P0.7

Ngày 18/12/2026 · Chỉ thử trong lab, chưa triển khai DEV. Dữ liệu kèm theo gồm [29 cặp đáp án](pairs.csv) và [các lần chọn nguồn](retrieval.csv). Mã ca trùng số nhưng khác tiền tố là hai tình huống kho dữ liệu khác nhau.

## Cách thử

- A là bản local tại e9b19e3 cộng phần bảng Markdown đã làm trước đợt này. Cả A và B đều dùng bước chuyển dữ liệu tương thích với DocsSource khi có bản duyệt. Cờ mới tắt ở A. B bật RETRIEVAL_COMPARISON_FOCUS_ENABLED và CRM_REVIEW_COMPARISON_EXACT_ENABLED. Cả hai cùng bật kiểm tra khóa ngữ nghĩa.
- PostgreSQL 16 và pgvector dùng một lần, 983 chunk công khai đã duyệt. SHA-256 bản nén 1b89ae7e45e78a739e0f238d650bb45cbabd20e2b65c713bc8098ba63e03410b. Không đọc hoặc ghi kho khách hàng. Sáu câu đã duyệt là dữ liệu mẫu xuất bản bằng ReviewRepository.publish cùng tham chiếu tài liệu thật trong bản sao. Không đo quy trình duyệt bằng giao diện hay quyền chuyên gia thật.
- 38 câu mẫu. Phân tích một lần mỗi câu với ngữ cảnh tool CRM, dùng cùng kết quả phân tích qua AnalysisStage cho hai nhánh. Đo ExecutionStage thực với vector lưu cục bộ, truy vấn SQL, kiểm quyền, chọn và đọc lại nguồn. Mỗi câu chính chạy 5 lần mỗi nhánh ở kho gốc và sau xuất bản, đổi thứ tự AB/BA. Kiểm thêm 6 câu sau vô hiệu hóa nguồn, 8 câu ASTRO chạy 3 lần mỗi nhánh. Tổng cộng 660 lượt đo truy xuất trong bảng chính. Một câu có nhiều lần đo vẫn tính là một ca khi đánh giá độ phủ.
- Câu trả lời qua gpt-6-luna bằng usage Codex, ghép cùng chỉ thị Agent và hướng dẫn product_docs_ask theo nhánh, dùng payload thật từ build_output/to_llm trong lab. Chưa đo widget, quyết định gọi tool của Agent, tải đồng thời trên server, mạng CRM, lịch sử, SSE hay thời gian embedding trực tuyến. API dự án chỉ dùng cho 46 đầu vào embedding, 886 token, khoảng 0,000018 USD theo giá dự án. Số còn lại dùng vector lưu cục bộ.
- Chấm trực tiếp đáp án theo thông số catalog và nội dung hỏi. Chưa có chuyên gia QS chấm mù. 21 cặp đầu dùng lại A khi rút gọn chỉ thị B, hai nhánh không được đo đồng thời ở cùng điều kiện. 8 câu ASTRO được đưa vào sau khi đã chỉnh chỉ thị, chạy đảo thứ tự. Hai câu 31, 32 chạy lại sau khi sửa luật, cả hai phiên bản đều được báo cáo. Vì mẫu nhỏ và có hiệu chỉnh, kết quả không đại diện lưu lượng thực.

## Cách chọn nguồn

P0.6 dùng câu gốc, câu viết lại, thuộc tính và điều kiện của truy vấn catalog. Chỉ coi là tổng quan nếu các phần còn lại sau khi bỏ tên model và cụm hỏi chung đều được nhận diện. Nhóm chuyên sâu chỉ ưu tiên chứng cứ của tính năng liên quan. Chủ đề lạ chưa nhận diện được giữ cách xếp cũ. P0.7 chọn thêm nhóm thông tin còn thiếu trong từng nhóm nguồn riêng/chung, giữ phân bổ D-014, điểm gốc, ngưỡng, giới hạn ngữ cảnh và luật kiểm tra nguồn. Không thêm lượt gọi model hay tăng số truy vấn SQL. Prompt mới áp dụng cho CRM Agent. Pipeline dùng chung phần chọn nguồn nhưng không được chấm đầu ra ở đây.

Khi có đúng một câu so sánh đủ điều kiện, dùng truy vấn SQL đầu để kiểm khóa câu chuẩn hóa của toàn bộ tập model, tenant, phạm vi, quyền xem và nguồn còn hiệu lực. Câu gốc phải nêu đủ mã, không cho viết lại khác điều kiện. Chỉ chấp nhận thay liên từ “với/và” giữa các mã. Nếu có bản duyệt chính xác, chuyển riêng bản này cho model. Không đưa bản của một model vào so sánh nhóm, không ghép gần nghĩa. Tắt cờ đọc bản duyệt để kiểm lại riêng xếp hạng. Tắt cả hai cờ để về hành vi A.

## Kết quả truy xuất

| Chỉ tiêu | A | B |
|---|---:|---:|
| Có đủ đoạn tổng quan riêng của tất cả model | 3/14 | 14/14 |
| Đủ đoạn tham chiếu trực tiếp cho tiêu chí cụ thể | 16/17 | 17/17 |
| Đúng bản duyệt của nhóm model | 0/5 | 5/5 |
| Bản duyệt đúng của câu đơn đối chứng | 1/1 | 1/1 |
| Dùng bản duyệt ở 24 câu còn lại | 0 | 0 |
| Dùng bản duyệt sau khi nguồn bị vô hiệu | 0/6 | 0/6 |

Thước đo truy xuất dùng ID tham chiếu theo bản dữ liệu, không suy ra mọi đáp án khác đều sai. Ba câu 19, 27, 37 thiếu căn cứ trực tiếp hoặc có điều kiện chưa xác nhận, không chấm điểm có đủ nguồn. Câu 35 về số trục 10S và F10T có thông tin gián tiếp ở A nhưng không có đoạn tổng quan trực tiếp của 10S. B lấy đúng cả hai. Không thấy mất đoạn tham chiếu chuyên sâu nào trong mẫu. Bốn câu hỏi đơn đối chứng 20–23 giữ nguyên thứ tự nguồn ở kho gốc.

Trong 24 câu không trùng khóa có cả các cách hỏi tương đương. Câu 24 đổi cách hỏi RTCP vẫn về tài liệu gốc. Các câu 25–27 thay model, tính năng hoặc thêm EtherCAT đều không lấy nhầm bản duyệt RTCP. Kết quả 5/5 chỉ áp dụng cho các câu khóa khớp trong lần phân tích này. Chưa thử mở rộng quy mô kho duyệt.

## Chất lượng nội dung

- So sánh tổng quan có đủ năm tiêu chí riêng cho từng model gồm số trục điều khiển, giao tiếp, kích thước, màn hình và I/O. A đạt 2/11, B đạt 11/11. Không tính tên giao tiếp chỉ xuất hiện như nhãn trong ô I/O. Đủ tiêu chí không có nghĩa mọi điều kiện đã rõ. Một số câu về ASTRO chưa ghi rõ EtherCAT là tùy chọn. Câu 4 vẫn thêm bảng phụ dài.
- Câu chuyên sâu có dữ liệu trực tiếp trả lời đúng ý chính ở 10/11 câu A và 11/11 câu B. A lấy số trục PLC khi hỏi số trục của 10S và F10T. B trả 16 và 6 trục điều khiển. Cả hai nhánh đều nhận thiếu căn cứ ở hai câu 19 và 37. B vẫn nhắc quản lý dao khi hỏi vệ sinh tự động, và bổ sung ATC ở câu hỏi tuổi thọ dao. Đây là lỗi bám sát ý hỏi.
- Cả 5 đáp án dùng bản duyệt ở B giữ được kết luận chính. Hai câu tổng quan đã duyệt còn thiếu liên kết rõ giữa từng giá trị I/O và giao tiếp trong bảng trả lời. Không phát hiện mã nguồn ngoài tập gửi cho model trong 58 đáp án, chưa xác minh độc lập từng trích dẫn.
- Lần đầu chỉ điều chỉnh mức ưu tiên vẫn để 3/7 câu tổng quan tập chính thiếu dòng số trục điều khiển. Rút gọn hướng dẫn, tách Axis control khỏi PLC Axis và bỏ yêu cầu liệt kê hết bảng giúp đạt 7/7. Ở 4 câu tổng quan ASTRO bổ sung, lần đầu B đủ thông số 2/4. Sau khi nhận diện thêm “khác biệt” và “lựa chọn”, cả 4/4 đạt. Hai câu đã dùng để chỉnh luật cần kiểm lại trên mẫu khác.

## Độ trễ

Thời gian trung bình trong lab. Hai cột đầu đo từ khi gửi yêu cầu viết đáp án tới khi nhận đoạn đầu. Hai cột sau đo tới khi sinh xong, bao gồm thời gian chờ đoạn đầu.

| Nhóm | Cặp | Đầu A | Đầu B | Xong A | Xong B |
|---|---:|---:|---:|---:|---:|
| Tổng quan | 11 | 4,96 s | 2,98 s | 13,10 s | 7,59 s |
| Chuyên sâu và thiếu căn cứ | 13 | 3,38 s | 3,85 s | 4,57 s | 4,96 s |
| Có bản duyệt so sánh | 5 | 5,37 s | 2,97 s | 8,50 s | 4,82 s |
| Chung | 29 | 4,32 s | 3,37 s | 8,48 s | 5,93 s |

Trung vị thời gian sinh chung 6,00 → 5,91 giây, p95 18,82 → 9,16 giây. Chênh lệch trung bình bị ảnh hưởng bởi vài lượt rất chậm. Với câu tổng quan, độ dài trung bình 452 → 252 token đầu ra. Lần đo chính B nhanh hơn 9/11 cặp tổng quan, 5/13 cặp chuyên sâu và 3/5 cặp có bản duyệt.

Riêng ExecutionStage ở 30 câu chính, trung bình và p95 tính bằng ms với vector có sẵn.

| Nhóm | Trung bình A | Trung bình B | p95 A | p95 B |
|---|---:|---:|---:|---:|
| Tổng quan | 43,9 | 52,2 | 70,6 | 100,8 |
| Chuyên sâu | 40,9 | 46,1 | 66,3 | 71,0 |
| Trùng bản duyệt so sánh | 33,7 | 26,6 | 40,5 | 31,4 |
| Một model đối chứng | 24,6 | 25,1 | 28,8 | 30,0 |

Phân tích dùng chung cho 38 câu có trung vị 4,79 giây, trung bình 5,89 giây. Một lượt mất 33,87 giây. Cộng thời gian phân tích đã đo với trung vị truy xuất và thời gian sinh theo từng cặp, ước lượng ba bước trung bình 16,00 → 13,46 giây. p95 cộng ghép 36,72 → 38,63 giây. Đây là ước lượng từ các bước chạy rời. Không dùng để cam kết tốc độ widget.

## Kiểm lại độ ổn định

[Đáp án và độ trễ vòng lặp](repeat.csv) ghi 9 cặp chuyên sâu của nhóm chính theo thứ tự AB/BA luân phiên, tách khỏi kết quả chính. Lần đầu trên đúng 9 cặp này, trung bình 4,94 → 5,12 giây. Khi lặp, 5,55 → 4,47 giây và B nhanh hơn 7/9 cặp. Chưa thể kết luận độ trễ chuyên sâu tăng hay giảm ổn định. Câu 19 vẫn lan sang quản lý dao. Tập ASTRO trước khi sửa hai cụm từ có 8 cặp, sinh đáp án trung bình 8,04 → 5,95 giây. Riêng 4 câu chuyên sâu ASTRO là 3,74 → 4,60 giây.

## Quyết định

Giữ thử nghiệm tắt. Cần kiểm tra thêm câu tư vấn mới chưa dùng chỉnh luật, nguồn có và không có thông tin tùy chọn, câu gần nghĩa đã duyệt và nhóm thiếu căn cứ. Đo lại các cặp luân phiên qua widget DEV trước khi kết luận về độ trễ toàn trình. Ưu tiên kiểm tra thời gian chờ phân tích và việc model đưa chi tiết ngoài câu hỏi.

## Kiểm tra mã

- 20 bài mới ở tests/chatbot/test_comparison_focus.py. pytest tests đạt 2.079, bỏ qua 30, có một cảnh báo Pydantic ở test_flow_tests.py.
- npm test ban đầu timeout ở beforeAll của Chatbot.test.jsx, chạy lại nguyên lệnh đạt 171/171. npm run build và 34 bài widget-backend đạt. npm run lint còn 46 lỗi đã có trước đợt này trong script giao diện mẫu và thư mục .claude. check_ai_docs.py đạt.
- Các tệp CSV dùng câu hỏi mẫu và nội dung do model sinh. ID âm là dữ liệu duyệt trong container tạm. Khi xem retrieval.csv, focus_if_enabled mô tả cách phân loại nếu bật cờ. Ở A các nhãn này không tham gia chọn nguồn. Nội dung các cột answer trong CSV được giữ nguyên như model đã trả lời.
