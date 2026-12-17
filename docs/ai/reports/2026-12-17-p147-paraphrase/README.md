# P1.4.7 · Hỏi lại bằng cách khác, 17/12/2026

**Giữ trong lab.** Khi đưa 24 câu mới qua phân tích v2, số câu tương đương lấy đúng bản duyệt tăng từ 1 lên 8/12. Số câu khác điều kiện ghép sai giảm từ 1 xuống 0/12. Có một ca B bỏ sót dù A đúng. Chưa đủ dữ liệu để kết luận về toàn bộ khách hàng hoặc tốc độ widget.

## Phương án thử

- **A** dùng [P1.4.5–6](../2026-12-17-p145-p146/README.md) với khóa phụ P0, bảo vệ I/O và xếp hạng P1 bật trong lab. **B** thêm `CRM_REVIEW_PARAPHRASE_ENABLED`, mặc định tắt. Cả hai dùng cùng 983 chunk tài liệu, 21 bản duyệt mô phỏng và cùng nhãn. PostgreSQL pgvector tạm tách khỏi kho dùng chung. Không ghi dữ liệu DEV.
- [Nhận diện tác vụ](../../../../backend/app/modules/chatbot/retrieval/review_paraphrase.py) dùng mẫu tiếng Việt có dấu, một model. So toàn câu gốc, câu viết lại và câu đã duyệt. Phân biệt tác vụ, trục, chiều chép, phản hồi tốc độ, mô phỏng, thiết bị và điều kiện có trong mẫu. Mẫu chưa bao phủ cách nói tự do. Khi phát hiện đổi thuộc tính hoặc đảo chiều chép, chặn dùng khóa sai, kể cả trường hợp viết lại trùng khóa chính.
- Ưu tiên khóa chính và khóa phụ như cũ. Đường tìm gần dùng ngưỡng chung 0,95. **Riêng khi đủ điều kiện mở rộng**, B cho phép lấy ứng viên từ cosine 0,70 trong 8 hàng gần nhất. [Bộ kiểm](../../../../backend/app/modules/chatbot/retrieval/review_lookup.py) yêu cầu cùng tác vụ ở cả đọc và chọn đích sửa. Chỉ nhận một ứng viên, giữ phạm vi tenant, domain, model, quyền và kiểm nguồn. Không tự tạo ánh xạ vĩnh viễn từ một lần gần nghĩa. Không thêm lượt LLM, API, SSE hoặc migration. Tắt cờ mới để quay lại A.
- [Kiểm CRM](../../../../backend/tests/learning_ai/test_review_paraphrase.py) dùng chat và embedding giả lập qua HTTP trong lab với PostgreSQL thật. Phiên mới nhận v1 từ câu hỏi khác cách, chuyên gia duyệt v2 và cả hai cách hỏi nhận v2, chỉ một hàng tri thức. Sau khi đổi hash nguồn, v2 không còn được sử dụng. Câu bị viết lại mất điều kiện đa điểm bị chặn. Các phép đo dưới đây dùng vector thật.

## Khả năng truy xuất và ghép nhầm

[150 ca](cases.csv) chạy xen kẽ A/B trong 5 vòng. Có [1.500 lượt khi máy chạy kiểm thử khác](retrieval.csv) và [1.500 lượt đo lại riêng](quiet.csv). Mỗi ca chỉ tính một lần trong bảng. Cố định ý định, model, bộ lọc và câu truy vấn để tách ảnh hưởng của luật mới. Tập cũ gồm 126 ca. Tập mới gồm 12 cặp tương đương và đối nghịch do người triển khai soạn trước thử nghiệm. Cả hai là dữ liệu phát triển, chưa phải tập kiểm độc lập.

| Nhóm | A | B |
|---|---:|---:|
| Trùng khóa, hỏi lại hoặc mẫu số trục | 75/75 | 75/75 |
| Tương đương trong bộ cũ | 6/18 | 12/18 |
| Tương đương trong bộ mới | 0/12 | 10/12 |
| Tổng câu tương đương | 6/30 | 22/30 |
| Ghép nhầm trên câu khác điều kiện | 1/45 | 0/45 |
| Ghép nhầm khi ép vector trùng nhau | 7/45 | 0/45 |

Kết quả đọc, kiểm tra đầu bản duyệt trong prompt và chọn đích sửa trùng nhau. Một lần ghép sai vẫn được tính dù câu trả lời cuối có thể thận trọng. Với N06_21, điểm 0,9626 khiến A ghép câu hỏi quản lý tuổi thọ dao **theo thời gian** với câu chung. B loại bản duyệt đó. [Thử ép vector](collision.csv) thay vector 45 ca đối nghịch bằng vector câu chuẩn trong bộ nhớ. Kết quả là phép kiểm chịu lỗi, không phải tỷ lệ gặp trong vận hành. Một nhãn cũ N08_2 có thể gây tranh luận vì nội dung hỏi xem trước khi chạy. Giữ nguyên nhãn cũ để so sánh.

**Qua [phân tích v2](rewrite.csv)**, chạy GPT-6 Luna low một lần mỗi câu mới, phát lại cùng JSON qua AnalysisStage và ExecutionStage cho A/B. B nhận đúng 8/12 và chọn đúng đích sửa cho 8 ca, A chỉ 1/12. Cả 12 ca đối nghịch đều được B loại, A ghép sai N06_21. Bốn ca bỏ sót cần phân biệt.

- N04_20 là hồi quy. “Dùng được RTCP” chuyển thành “hỗ trợ RTCP”. A trùng khóa, B chặn thận trọng do câu gốc ngoài mẫu.
- N05_20 đổi “dùng” thành “sử dụng” nên mất khớp.
- K03_20 chuyển sang technical_docs trong khi bản duyệt mô phỏng cũ ở catalogue. Không tự chuyển kho.
- K07_20 hỏi ngõ nhận tín hiệu từ biến tần ngoài mẫu hiện có.

Ở bộ cố định, B vẫn bỏ sót 8/30, gồm câu về I/O, hệ số xung, tọa độ, USB trống, khởi động lại, lỗi driver, RTCP và phản hồi tốc độ. Không hạ tiếp ngưỡng để bù các trường hợp này.

## Tốc độ và chất lượng phản hồi

[88 câu trả lời](answers.csv) do GPT-6 Luna low sinh qua tài khoản Codex. Chọn 17 ca có prompt khác nhau và 5 ca đối chứng có cùng prompt. Mỗi ca chạy hai lần mỗi nhánh, đảo thứ tự. 18/22 câu là biến thể tương đương. Đã lọc nội dung nhạy cảm. Đợt này gọi API embedding cho 38 chuỗi thử tổng cộng 983 token, gồm 24 câu mới và 14 câu viết lại chưa có vector. Không dùng API chat dự án.

| Đo trên các cách hỏi tương đương | A | B |
|---|---:|---:|
| Truy xuất riêng, TB / p50 / p90 (ms) | 36,79 / 33,84 / 52,57 | 37,75 / 34,81 / 54,29 |
| Truy xuất khi máy có tải, TB (ms) | 72,95 | 81,00 |
| Chữ đầu ước tính, TB / p50 / p90 (giây) | 2,644 / 2,581 / 3,744 | 2,686 / 2,445 / 4,066 |
| Hoàn tất ước tính, TB / p50 / p90 (giây) | 3,423 / 3,224 / 4,733 | 3,689 / 3,458 / 4,764 |
| Token đầu ra trung bình | 46,0 | 56,5 |

Truy xuất đo trên 30 câu × 5 vòng mỗi nhánh với vector lưu sẵn. Phản hồi đo trên 36 cặp tương đương, cộng thời gian dựng prompt và thực thi đã đo ở lần chạy có tải với thời gian model đo riêng. Trên cả 44 cặp, chữ đầu TB 2,728 → 2,707 giây và hoàn tất TB 3,579 → 3,720 giây. Chưa tính phân tích, mạng embedding, khởi tạo phiên, BFF hoặc widget CRM. Thời gian sinh dao động, tập nhỏ và thiên về các ca thay đổi. Không quy toàn bộ 266 ms cho truy xuất. Đo phân tích v2 riêng trên 24 câu, trung bình 4,97 giây, không cộng cơ học vào bảng do khác bộ câu.

### Đọc đối chiếu

- M02 chép tệp. Cả hai thường nêu được COPY. B thêm kiểm tra tệp trước khi rút USB 4/4 lượt so với 0/4 ở A.
- M03 mô phỏng. B nhắc rõ không nhấn nút chạy máy 4/4, A 0/4 theo cụm từ này. Một số lời đáp A vẫn diễn đạt rằng không cần chạy thật.
- K03 bù mòn. B yêu cầu kiểm thêm ảnh mục OFFSET 4/4, A 0/4. K07 phản hồi tốc độ, B hỏi thêm mã biến tần và sơ đồ 2/2. N01 về kích thước, cả hai nêu đủ ba số trong 4/4 lượt.
- N06_21 vẫn có rủi ro. Dù B loại được bản duyệt chung, cả hai nhánh có câu mở đầu “Có” dựa trên tính năng chung trước khi nói thiếu căn cứ cho điều kiện thời gian. Cần cải thiện bước sinh để trả lời thẳng phần chưa xác nhận.
- Tỷ lệ trên phản ánh chi tiết đếm được trong những câu thử. Không dùng làm tỷ lệ chính xác chung. Dữ liệu duyệt và câu trả lời chưa được chuyên gia QS xác nhận, không dùng làm hướng dẫn kỹ thuật vận hành.

### Kiểm lại

Chạy `backend\venv\Scripts\python.exe docs\ai\reports\2026-12-17-p147-paraphrase\summarize.py` từ gốc repo để kiểm và tổng hợp dữ liệu đã lưu. Các cột read, edit trong bảng đối nghịch ghi nhận có trùng bản gốc, nên phải đọc cùng wrong_read và wrong_edit. Cột sim trong collision là điểm sau khi cố tình trùng vector. Để kiểm luồng CRM, trong backend đặt `$env:QS_REVIEW_DOCKER="1"` rồi chạy `.\venv\Scripts\python.exe -m pytest tests/learning_ai/test_review_paraphrase.py`. Chưa đo tải đồng thời, kho duyệt lớn hay giao diện CRM thật. Chưa bật DEV.
