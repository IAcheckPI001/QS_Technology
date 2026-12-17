# P1.4.8 · Phân tích câu CRM độc lập và nhận lại nội dung đã duyệt

**Giữ trong lab.** Trên 48 câu thử, B rút ngắn trung bình 2,76 giây tới chữ đầu và 2,71 giây tới khi trả lời xong. Thay đổi chủ yếu đến từ 25 câu bỏ qua một lượt phân tích bằng model. 23 câu còn lại chưa thấy cải thiện. Kết quả phụ thuộc vào tỷ lệ câu độc lập đáp ứng điều kiện. Chưa đo trực tiếp trên widget.

## So sánh trên cùng kho

| Chỉ tiêu | A · P1.4.7 | B · P1.4.8 |
|---|---:|---:|
| Đúng ý định, kho, model, ngôn ngữ và số ý | 45/48 | 48/48 |
| Giữ đúng model và điều kiện chính trong câu truy vấn | 48/48 | 48/48 |
| Câu truy vấn giữ nguyên văn bản người hỏi | 15/48 | 32/48 |
| Đọc đúng bản duyệt và có trong prompt | 16/24 (66,7%) | 21/24 (87,5%) |
| Chọn đúng bản để sửa tiếp | 16/24 | 21/24 |
| Đọc nhầm / sửa nhầm khi đổi điều kiện | 0/24 và 0/24 | 0/24 và 0/24 |
| Gọi model phân tích theo đường thực thi | 48/48 | 23/48 |

[Xem từng câu và thời gian](pairs.csv) · [Dữ liệu 5 vòng](retrieval.csv) · [Các phản hồi đã lọc](answers.csv)

A dùng [P1.4.7](../2026-12-17-p147-paraphrase/README.md) và phân tích v2. B bật thêm `CRM_REVIEW_PRESERVE_QUERY_ENABLED`, mặc định tắt. Hai nhánh giữ khóa phụ, nhận diện cách diễn đạt, bảo vệ I/O, xếp hạng và kiểm chứng nguồn. Cùng 983 chunk tài liệu, 21 bản duyệt mô phỏng trong PostgreSQL tạm với pgvector. Không ghi kho chung. Không thay API, SSE, schema, chỉ thị model hoặc cấu hình DEV.

- [Nhánh phân tích](../../../../backend/app/modules/chatbot/analysis/standalone_lookup.py) kiểm câu CRM tiếng Việt đầu phiên, tenant xác định, bảo mật cho phép, một model hiện rõ, một mẫu tác vụ khớp trọn câu. Bỏ qua khi có ngữ cảnh, lựa chọn đang chờ hoặc agent. Ưu tiên kết quả đã khôi phục và quy tắc số trục có sẵn. Kế hoạch phải qua kiểm tra model, ý định và kho của bộ định tuyến. Trường hợp ngoài mẫu quay về v2.
- [Đối chiếu bản duyệt](../../../../backend/app/modules/chatbot/retrieval/review_paraphrase.py) nhận thêm cách hỏi về khả năng hỗ trợ, điện áp và chiều phản hồi tốc độ. Giữ nguyên ngưỡng tìm, phạm vi tenant, quyền, model, kho và kiểm nguồn. Cờ mới cần cả hai cờ khóa phụ và diễn đạt lại. Tắt riêng cờ mới sẽ về A.
- Mỗi nhóm trong 12 nhóm có hai cách hỏi tương đương và hai câu gần nghĩa nhưng đổi điều kiện. Hậu tố 20, 21 dùng lại 24 câu P1.4.7, hậu tố 30, 31 là 24 câu bổ sung. Số cuối 0 cần lấy bản đã duyệt, số cuối 1 phải loại. Nhóm cũ nhận 8 → 11/12, nhóm mới 8 → 10/12. Đây là tập phát triển có chủ đích, các câu trong cùng nhóm liên quan với nhau. Chưa có tập kiểm định độc lập đại diện lưu lượng thật.
- Đối chiếu câu gốc với câu truy vấn, kiểm model và dấu hiệu phân biệt trong [bảng tiêu chí](summarize.py), gồm trục, chiều chép USB, ngõ vào hay ra, phủ định, chế độ, điều kiện và mã giao tiếp. Ba câu qua nhánh nhanh được chuẩn hóa ngắn, 22 câu giữ nguyên. Không thấy mất nghĩa ở A nên chưa có bằng chứng B viết lại chính xác hơn. Không chấm đúng mọi thuộc tính kỹ thuật hoặc tính đúng của câu trả lời cuối bằng điểm này.
- Dùng nhãn kỹ thuật như [P1.4](../2026-12-17-p14-analysis/cases.csv) cho bù mòn, chấp nhận hướng dẫn vận hành hoặc cấu hình. Ba lỗi A đều ở K03_21, K03_30, K03_31, đưa câu hỏi quy ước bù mòn F10T sang kho sản phẩm. B đi đúng kho kỹ thuật. M03_31 hỏi tính năng đồng thời được chấm là tra cứu khả năng sản phẩm. M03_21 hỏi cách thao tác nên chấm hướng dẫn vận hành.

## Độ trễ

| Thời gian trong lab | A trung bình | B trung bình | A p50 → B p50 | A p90 → B p90 |
|---|---:|---:|---:|---:|
| Phân tích (ms) | 5.265,90 | 2.591,74 | 4.782,28 → 0,49 | 7.295,24 → 5.842,35 |
| Thực thi truy xuất, vector có sẵn (ms) | 24,21 | 25,04 | 21,85 → 21,95 | 31,95 → 31,68 |
| Sinh câu trả lời riêng (giây) | 4,714 | 4,680 | 4,331 → 4,490 | 6,656 → 6,605 |
| Tới chữ đầu ước tính (giây) | 8,152 | 5,390 | 7,665 → 4,688 | 11,717 → 9,059 |
| Hoàn tất ước tính (giây) | 10,003 | 7,296 | 9,733 → 6,640 | 13,242 → 13,110 |

Thời gian tới chữ đầu giảm 33,9%, nhanh hơn ở 35/48 câu. Hoàn tất giảm 27,1%, nhanh hơn ở 37/48 câu. Phân tích giảm 50,8%. Trung vị phân tích B rất thấp vì 25/48 câu dùng quy tắc tại máy. Truy xuất trung bình tăng 0,83 ms. Không thấy dấu hiệu tăng tốc truy xuất.

| Phân nhóm theo kết quả B | Số câu | Chữ đầu A → B (giây) | Hoàn tất A → B (giây) | p90 hoàn tất A → B (giây) |
|---|---:|---:|---:|---:|
| Khớp nhánh nhanh | 25 | 8,13 → 2,66 | 9,93 → 4,60 | 11,93 → 6,01 |
| Qua model v2 | 23 | 8,18 → 8,36 | 10,08 → 10,22 | 13,24 → 14,09 |
| Hỏi cùng nội dung đã duyệt | 24 | 8,12 → 2,88 | 9,89 → 4,77 | 11,93 → 6,52 |
| Đổi điều kiện | 24 | 8,18 → 7,90 | 10,11 → 9,82 | 13,24 → 14,09 |

Hai cặp phân nhóm trên chia cùng 48 câu theo hai cách. Với 25 câu khớp, B nhanh hơn cả 25. Với 23 câu qua model, cả hai dùng cùng kết quả phân tích và cùng nội dung prompt sau lọc. B hoàn tất nhanh hơn 12/23. Chênh lệch trung bình 0,14 giây và p90 cao hơn 0,85 giây ở nhóm này chưa đủ để quy cho thay đổi code. Đuôi trễ vẫn cần theo dõi.

### Phương pháp đo

- GPT-6 Luna low qua tài khoản Codex, 24 kết quả phân tích v2 từ P1.4.7 cùng phiên bản prompt và 24 lượt phân tích mới. Phát lại một JSON cố định mỗi câu qua AnalysisStage khi cần model. B khớp mẫu tính 0 ms cho lượt model được bỏ qua, vẫn tính thời gian chạy quy tắc. Thời gian phân tích model đo theo lượt Codex độc lập. Bốn lượt A và ba lượt B vượt 8 giây, là ngưỡng mặc định của AnalysisStage. Phép phát lại không thực thi giới hạn đó. Chưa thể suy ra số lần hết hạn trên CRM.
- Xáo thứ tự, xen kẽ A/B, 5 vòng mỗi nhánh. Đo trực tiếp phần xử lý nội bộ, ExecutionStage và dựng prompt. 480 mẫu trùng kết quả logic qua 5 vòng. Đích sửa được kiểm riêng ngoài thời gian trả lời. API embedding của dự án chỉ tính 32 chuỗi ẩn danh mới, 781 token. Tất cả phép đo dùng vector đã lưu. Không gọi API chat dự án.
- 114 lượt sinh thật qua tài khoản, gồm 48 cặp chính và 9 cặp đảo thứ tự, không dùng lại câu trả lời. Mỗi nhánh nhận prompt do AnswerComposer tạo, đã lọc thông tin nhạy cảm. Chữ đầu là sự kiện đầu tiên có nội dung trả lời, tính từ lúc bắt đầu lượt model. Thời gian hoàn tất đo đến cuối lượt. Cộng riêng từng câu với thời gian model phân tích và trung vị của tổng xử lý nội bộ 5 vòng. p90 lấy hạng làm tròn lên. Không tính thời gian tạo phiên, mạng embedding, hàng đợi, BFF và hiển thị của widget. Chưa đo tải đồng thời hoặc kho duyệt lớn.
- Bảng chính chỉ tính lần đầu mỗi câu. 9 cặp lặp gồm 6 cặp định trước và 3 cặp chậm bổ sung. B nhanh hơn 6/9 khi hoàn tất. N04_31 đảo chiều từ chậm hơn 4,45 giây sang nhanh hơn 1,22 giây. K07_31, M02_31 và N06_21 vẫn chậm hơn ở lần hai. Cả bốn dùng prompt giống nhau giữa hai nhánh. Có biến động ở khâu sinh, đặc biệt khi câu trả lời dài.

## Truy xuất, duyệt lại và kiểm tra ghép nhầm

- Có sáu trường hợp lấy thêm được bản duyệt, gồm N03_30 bù dao, N04_20 và N04_30 RTCP, N05_20 điện áp, K07_20 và K07_30 phản hồi tốc độ. K03_30 mất bản duyệt khi chuyển đúng kho. Tổng cộng tăng năm ca.
- K03_20 và K03_30 đều không lấy được bản duyệt cũ ở B. Trong [thử nghiệm riêng](reapproved.csv) bổ sung một bản duyệt trục X gắn với nguồn kỹ thuật, giữ nguyên bản cũ. A đạt 17/24, B đạt 23/24. Cả hai không dùng nhầm cho Y hoặc Z. Đây là hiệu ứng của thay đổi dữ liệu. Không tự chuyển kho. N01_30 về kích thước bộ điều khiển F54 vẫn ngoài mẫu, cả hai trả lời bằng tài liệu gốc.
- [Hồi quy 150 câu](regression.csv) khi cố định phân tích giữ 75/75 ca trùng, tăng từ 22 lên 24/30 biến thể, không ghép nhầm 45 ca đối nghịch. [Ép vector cùng hướng trên bộ cũ](collision.csv) và [ép vector sau phân tích](stress.csv) đều ghi nhận 0 lần đọc hay sửa sai trên lần lượt 45 và 24 ca mỗi nhánh. Hai bộ có câu trùng, không cộng dồn. Kết quả chưa loại trừ rủi ro trên dữ liệu thật.
- [Bộ 36 câu cũ](history.csv) có ngữ cảnh, câu phức tạp và tiếng Anh. Cả hai đúng ý định chính 32/36, model và ngôn ngữ 36/36. Không đổi câu viết lại hoặc đích. Vẫn sai ý định ở K03 dạng nhiều yêu cầu, M05, K04 và B01. Chưa khắc phục phân tích nhiều ý.
- [Kiểm thử HTTP CRM](../../../../backend/tests/learning_ai/test_review_paraphrase.py) dùng PostgreSQL tạm và provider giả lập. Với 8 lần hỏi, số lượt gọi phân tích giảm từ 8 xuống 3. Nhân viên sửa v1, hỏi lại cách khác nhận v1. Chuyên gia duyệt v2, hai cách hỏi đều nhận v2 và chỉ còn một hàng kiến thức. Câu thêm điều kiện đa điểm không nhận bản duyệt chung, kể cả khi model làm rơi điều kiện. Thay hash nguồn làm v2 hết hiệu lực. [Kiểm thử phân tích](../../../../backend/tests/chatbot/test_standalone_lookup.py) bao phủ cả phạm vi ngữ cảnh, kênh, bảo mật, cờ và ưu tiên quy tắc cũ.

### Chất lượng nhìn từ khách hàng

Trong hai câu K07 cùng ý, B phân biệt tín hiệu nhận với ngõ điều tốc và hỏi thêm mã biến tần cùng sơ đồ. K03_30 ở B vẫn thận trọng nhưng mất lời nhắc gửi ảnh OFFSET có trong bản duyệt cũ. N04_20 và N04_30 cùng kết luận ở hai nhánh dù B nhận thêm bản duyệt. Số lần lấy được nguồn chưa thể quy đổi trực tiếp thành số lần trả lời tốt hơn.

Ở M03_21 và M03_31, cả A và B trả lời thiếu nhất quán về khả năng mô phỏng khi máy đang chạy. Một cách hỏi dẫn tới chỉ dẫn thao tác, cách khác báo chưa đủ căn cứ. K07_31 ở B liệt kê cả thông tin điều khiển servo trước khi thừa nhận thiếu căn cứ cho chân điều tốc. Cần kiểm tra tính liên quan của nguồn và điều kiện trước khi sinh hướng dẫn. Chưa có chuyên gia QS xác minh các đáp án mô phỏng. Không dùng làm hướng dẫn vận hành.

**Ưu tiên tiếp theo** là kiểm duyệt các bản cũ sai kho, thêm bộ câu chưa dùng để viết mẫu, kiểm nhiều lượt và tính nhất quán giữa cách hỏi khả năng với cách hỏi thao tác. Sau đó đo trực tiếp tại widget trước khi quyết định bật. Để kiểm lại số liệu từ thư mục gốc, chạy `backend\venv\Scripts\python.exe docs\ai\reports\2026-12-17-p148-analysis\summarize.py` với các CSV đính kèm.
