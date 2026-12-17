# P1.4.9 · Câu hỏi có điều kiện và tính nhất quán của câu trả lời CRM

**Chỉ trong lab.** Thời gian hoàn tất trung bình 30 câu phức tạp giảm 1,62 giây. Lợi ích tập trung ở 10 câu có mẫu rõ ràng. Với 20 câu cần model phân tích, trung bình gần như không đổi và 14 câu trả lời chậm hơn. Số câu đạt đủ tiêu chí tăng một câu. Chưa có cơ sở mở rộng sang toàn bộ khách hàng.

[Xem từng cặp](pairs.csv) · [92 phản hồi đã lọc](answers.csv) · [Điểm và nhận xét từng lượt](scores.csv) · [620 lượt phân tích và truy xuất](retrieval.csv)

## Phạm vi triển khai

- A là [P1.4.8](../2026-12-17-p148-analysis/README.md). B bật `CRM_REVIEW_CONDITIONS_ENABLED`, mặc định tắt. Cả hai dùng khóa phụ, nhận diện diễn đạt lại, giữ câu gốc, kiểm nguồn, bảo vệ I/O và xếp hạng như trước. Có thể tắt riêng cờ mới để về A. Không thay schema, API, SSE, model, prompt phân tích v2 hoặc ngưỡng vector.
- [Nhận diện điều kiện](../../../../backend/app/modules/chatbot/retrieval/review_paraphrase.py) kiểm toàn câu tiếng Việt, đúng một model, phân biệt xuất USB với nhập, mô phỏng đồng thời với xem trước, chiều điều tốc, loại cảm ứng và tiêu chí quản lý tuổi thọ dao. Không cho các loại điều kiện mới dùng ngưỡng mở rộng 0,70. Chặn khi viết lại làm mất điều kiện đã nhận diện. Mở rộng riêng cách hỏi kích thước tổng thể có cụm “của bộ điều khiển”.
- [Nhánh phân tích](../../../../backend/app/modules/chatbot/analysis/standalone_lookup.py) tiếp tục yêu cầu bảo mật cho phép, CRM có tenant, không phải agent, không có lịch sử hay câu đang chờ. Sau v2, chỉ sửa định tuyến catalogue cho bù mòn hoặc thứ tự về gốc khi câu gốc và câu viết lại cùng chủ đề, cùng model có tài liệu kỹ thuật, một ý và không có xung đột. Không tự sửa bản duyệt.
- [Chỉ thị trả lời](../../../../backend/app/modules/chatbot/prompts/answer_conditions.py) áp dụng khi bật kiểm chứng nguồn trên CRM, dùng prompt sinh mặc định. Chọn chỉ thị theo nội dung câu gốc và câu đã phân tích. Yêu cầu kết luận đúng điều kiện trước, phân biệt chiều và thiết bị, nêu thiếu căn cứ. Không gọi thêm model. Đây là hướng dẫn cho bước sinh, chưa bảo đảm câu trả lời cuối luôn tuân thủ.

## Tốc độ phản hồi ước tính

| Trên 30 câu phức tạp | A trung bình | B trung bình | A p50 → B p50 | A p90 → B p90 |
|---|---:|---:|---:|---:|
| Phân tích (giây) | 5,079 | 3,308 | 4,782 → 4,450 | 6,689 → 5,042 |
| Thực thi truy xuất (ms) | 22,57 | 23,73 | 21,65 → 22,59 | 31,60 → 35,69 |
| Riêng model sinh (giây) | 5,043 | 5,191 | 4,672 → 5,223 | 6,496 → 6,367 |
| Chữ đầu (giây) | 7,878 | 6,280 | 7,362 → 6,837 | 10,163 → 8,856 |
| Hoàn tất (giây) | 10,143 | 8,523 | 9,605 → 9,367 | 13,063 → 10,874 |

Thời gian trung bình tới chữ đầu giảm 20,3% và tới khi hoàn tất giảm 16,0%. B nhanh hơn khi ra chữ đầu ở 20/30 câu và khi hoàn tất ở 16/30. So từng cặp, trung vị thời gian tiết kiệm được khi hoàn tất là 781 ms. Riêng sinh câu trả lời tăng 149 ms trung bình, đầu ra 102,5 → 102,0 token. Không thể tách riêng ảnh hưởng của prompt khỏi thay đổi nguồn và dao động của model.

| Nhóm | Số câu | Chữ đầu A → B (giây) | Hoàn tất A → B (giây) | B xong sớm hơn |
|---|---:|---:|---:|---:|
| B khớp nhánh nhanh mới | 10 | 8,12 → 3,25 | 10,04 → 5,24 | 10/10 |
| Cả hai vẫn cần phân tích v2 | 20 | 7,76 → 7,79 | 10,19 → 10,16 | 6/20 |
| Câu đổi điều kiện | 16 | 8,02 → 5,16 | 9,85 → 7,04 | 11/16 |
| Tình huống kỹ thuật, sự cố và hội thoại | 14 | 7,71 → 7,55 | 10,48 → 10,21 | 5/14 |

Hai cặp hàng chia cùng 30 câu theo cách khác nhau. Cả 10 câu đi nhanh thuộc nhóm 16 câu đổi điều kiện. Ở 20 câu vẫn gọi model, trung vị chênh lệch theo cặp là **B chậm hơn 352 ms**. K03 chậm hơn 1,69 giây khi chuyển sang nguồn kỹ thuật. N05_31 mất 14,19 giây ở B. Không suy rộng mức 16% cho các câu phức tạp tự do hoặc nhiều lượt.

## Độ chính xác và nhất quán

| Tiêu chí | A | B |
|---|---:|---:|
| Đúng ý định và kho trong 30 câu | 28/30 | 30/30 |
| Ý định chính trên [36 câu cũ](history.csv) | 32/36 | 34/36 |
| Trả lời đạt đủ tiêu chí lần đầu | 27/30 | 28/30 |
| Đạt một phần lần đầu | 3/30 | 2/30 |
| Câu đầu trả lời thẳng điều kiện | 10/16 | 14/16 |
| Cùng kết luận khi đổi cách diễn đạt | 6/7 cặp | 7/7 cặp |
| Cùng kết luận khi sinh lại cùng câu | 7/8 | 8/8 |

Điểm được người thực hiện thử nghiệm chấm bằng cách đối chiếu câu trả lời, nguồn thực sự đưa vào prompt và yêu cầu thử. Có tham khảo [tiêu chí tình huống cũ](../2026-12-17-models/questions.psv). Không có chuyên gia QS đánh giá độc lập. Một câu chênh lệch chưa chứng minh tăng độ chính xác chung. Không dùng câu trả lời thử làm hướng dẫn vận hành.

- Đạt khi trả lời đúng điều kiện, có căn cứ cho kết luận chính hoặc chỉ rõ thiếu căn cứ, giữ đúng yêu cầu quan trọng của tình huống. Đạt một phần khi thu hẹp sai phạm vi, thiếu điều kiện then chốt hoặc vẫn đưa quy trình khác có thể gây hiểu nhầm. Sai khi khẳng định điều nguồn chưa xác nhận. Điểm này không kiểm chứng độc lập mọi thông số phụ.
- Chấm câu đầu riêng trên 16 câu đổi điều kiện. Tính đạt khi câu đầu đã trả lời đúng phạm vi hoặc nêu rõ chưa xác nhận. N06_21 và N06_31 ở cả hai nhánh vẫn mở đầu bằng tính năng chung rồi mới nêu thiếu thông tin về thời gian hoặc số lần.
- So kết luận chính ở bảy cặp gồm USB hai chiều, xem trước và mô phỏng đồng thời, điều tốc hai chiều và bù mòn X. Bốn cặp cùng ý dùng tám câu phụ để kiểm nhất quán, không cộng vào 30 câu tính tốc độ. Không chấm trùng nguyên văn. Tám ca sinh lại đảo thứ tự nhánh, cùng kết quả phân tích và truy xuất. Các lần lặp không đo độ ổn định của chính model phân tích.
- M03_21 ở A chỉ nói thiếu xác nhận về đồng bộ chuyển động, lần lặp lại khẳng định có thể vừa chạy vừa mô phỏng. M03_31 ở A nêu chưa xác nhận. B giữ kết luận chưa xác nhận ở cả hai cách hỏi và hai lần sinh. B vẫn kèm các bước mô phỏng thông thường khi khách hỏi chạy đồng thời, nên M03_21 chỉ đạt một phần.
- N03_21 ở A tự thu hẹp bù dao Z thành bù chiều dài. S03 ở A chưa đối chiếu rõ bán kính và đường kính. B cải thiện hai câu này. K08 ở B lại thiếu phân biệt giữa dải giới hạn thứ nhất và ánh xạ riêng trục Z. K07_31 ở B còn liệt kê cổng servo dù đã tránh gán chân sai. Hai câu M05 và B01 trong bộ 36 vẫn sai ý định.
- Ở tám lần lặp, A đạt đủ 7, sai 1. B đạt đủ 7, đạt một phần 1. Mẫu nhỏ, chưa đo được tỷ lệ lỗi ngoài thực tế.

## Truy xuất và sửa bản đã duyệt

| Phép thử | A | B |
|---|---:|---:|
| Nhận đúng bản khi diễn đạt lại | 21/24 | 22/24 |
| Có bản duyệt trong 14 tình huống kỹ thuật và hội thoại | 9/9 | 8/9 |
| Tổng trên kho ban đầu, đọc và chọn đúng bản sửa | 30/33 | 30/33 |
| Đọc hoặc chọn nhầm trong 24 câu đối nghịch | 0/24 | 0/24 |
| Đọc hoặc chọn nhầm khi 5 câu còn lại không có bản phù hợp | 0/5 | 0/5 |
| Sau [duyệt bổ sung câu ngắn](short_review.csv) | 32/33 | 32/33 |
| Sau [duyệt riêng thêm câu dài](two_reviews.csv) | 32/33 | 33/33 |

Tỷ lệ trên đếm đúng bản theo nhóm câu hỏi, kể cả khi A từng gắn bản đó vào sai kho. Mọi ca đọc trúng đều đưa nội dung duyệt vào prompt và xác định đúng đích sửa. N01_30 về kích thước F54 được khôi phục. K03 hỏi quy ước bù mòn và mục tài liệu mất bản cũ ở B do đổi đúng sang kho kỹ thuật. [Rà soát 21 bản tạm](audit.csv) đánh dấu một trường hợp này theo hai chủ đề được kiểm tra. Không ghép chéo kho. Nếu cùng lúc yêu cầu đúng kho kỹ thuật, lượt khớp K03 cũ của A không đạt.

Duyệt lại bản ngắn với nguồn kỹ thuật khôi phục hai cách hỏi trục X, chưa đáp ứng câu dài hỏi thêm nơi quy định. Duyệt riêng câu dài giữ hai phạm vi riêng. Câu trục Y và Z vẫn không lấy nhầm. **33/33 có thay đổi dữ liệu mô phỏng**, tách biệt khỏi A/B nguyên trạng. Không chạy lại model sinh cho hai kịch bản đổi dữ liệu.

- [Hồi quy 150 ca](regression.csv) giữ cố định phần phân tích. Cả hai nhận 75/75 câu trùng và 24/30 biến thể, không ghép sai 45 câu thay đổi điều kiện.
- Ép vector giống hệt câu chuẩn cho [24 câu qua phân tích](stress.csv) và [45 câu cũ](collision.csv). Không phát hiện đọc hay sửa nhầm. Các bộ có câu trùng, không cộng dồn. Chưa loại trừ rủi ro trên kho lớn.
- [Kiểm thử HTTP](../../../../backend/tests/learning_ai/test_review_paraphrase.py) dùng PostgreSQL tạm và model giả. Qua ba cấu hình, nhân viên sửa v1, chuyên gia duyệt v2, câu đổi cách hỏi nhận v2, câu đa điểm không nhận bản chung và bản hết hiệu lực khi hash nguồn đổi. Xem thêm [kiểm thử điều kiện](../../../../backend/tests/chatbot/test_conditional_lookup.py).

## Cách đo và kiểm lại

1. Kho tạm có 983 chunk tài liệu và 21 bản duyệt mô phỏng. Phát lại 62 kết quả v2 cùng dấu prompt từ các lần thử bằng tài khoản Codex. B bỏ lượt phân tích bằng model khi đủ điều kiện. Đo bằng AnalysisStage, ExecutionStage và AnswerComposer, xáo thứ tự và xen kẽ hai nhánh trong 5 vòng mỗi câu. Đo đích sửa ngoài thời gian phản hồi. Dùng vector thật lưu sẵn, chỉ thêm 4 chuỗi thử ẩn danh, 112 token qua API embedding.
2. Dùng GPT-6 Luna low qua tài khoản Codex cho 38 cặp sinh mới và 8 cặp lặp, không gọi API chat dự án. Chỉ dùng dữ liệu thử đã lọc. Bảng tốc độ dùng lượt đầu của 30 câu được chọn từ 16 ca đổi điều kiện và 14 tình huống cần phân tích ở A. Đây là bộ phát triển, chưa phải bộ câu hỏi khách hàng độc lập. Một số lượt sinh chạy khi máy cũng đang kiểm thử, thứ tự A/B xen kẽ để giảm ảnh hưởng.
3. Với từng câu, cộng thời gian phân tích model đã đo, trung vị tổng thời gian xử lý nội bộ 5 vòng và thời gian sinh mới tới nội dung đầu hoặc lượt hoàn tất. p90 lấy hạng làm tròn lên. Chưa cộng mạng embedding, tạo phiên, hàng đợi, BFF và widget. Phát lại không thực thi giới hạn 8 giây của phân tích mặc định. Có hai lượt A và một lượt B với số đo phân tích trên 8 giây. Chưa đo tỷ lệ hết hạn của dịch vụ thật.
4. Từ thư mục gốc chạy `backend\venv\Scripts\python.exe docs\ai\reports\2026-12-17-p149-conditions\summarize.py` để kiểm và tính lại số liệu từ CSV, gồm điểm đã chấm. Script dựng lại bảng cặp, không gọi model hay mở cơ sở dữ liệu.

**Đề xuất** giữ cờ tắt. Trước khi thử trên DEV, kiểm duyệt các bản sai kho, ngăn đưa quy trình khác khi thiếu bằng chứng vận hành và kiểm thử độc lập trên nhiều lượt. Ưu tiên đo lại nhóm 20 câu vẫn gọi v2 vì mức chờ của nhóm này hầu như chưa giảm.
