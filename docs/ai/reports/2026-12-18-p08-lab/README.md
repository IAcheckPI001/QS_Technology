# P0.8 · Dùng đúng câu đã duyệt khi so sánh và hỏi số trục

Ngày 18/12/2026. Chỉ chạy lab trên 10c3278, bản P0.6–7 đã đo ở DEV. Cờ CRM_REVIEW_EVIDENCE_LAB mặc định tắt. Không đổi dịch vụ DEV, HTTP, SSE, schema lưu trữ hoặc quyền truy cập.

**Kết luận.** P0.8 tìm được thêm 5 cách hỏi có bản duyệt phù hợp và tránh một lần gọi model khi câu đếm trục đã được xác nhận đủ chặt. Chưa khẳng định hết lỗi DEV hay tốc độ widget sẽ tăng tương ứng. Chưa nên mở rộng tự động. Cần kiểm tra trực tiếp trường hợp kết hợp tính năng và dữ liệu thật đã ẩn danh.

## Mẫu và phương pháp

- A dùng P0.6–7, B bật thêm CRM_REVIEW_EVIDENCE_LAB. Hai nhánh giữ nguyên cờ focus, tra khóa chính xác, khóa ngữ nghĩa, tenant lab, dữ liệu và vector. PostgreSQL + pgvector tạm, 983 chunk tài liệu công khai đang hoạt động. Xuất bản 6 bản mẫu qua ReviewRepository.publish có tham chiếu tài liệu. Không ghi Supabase, không gọi API tính phí của dự án.
- [272 lượt truy xuất](retrieval.csv) gồm 30 câu × 4 lần × 2 nhánh và 16 tình huống riêng × 2 nhánh. Dùng lại kết quả phân tích CRM và vector đã lưu, đổi thứ tự AB/BA. Đo stage.execution gồm tra cứu và chọn nguồn. Cùng một câu chạy bốn lần vẫn chỉ là một cách hỏi.
- [40 câu trả lời so sánh](answers.csv) gồm 10 câu × 2 vòng × 2 nhánh. Dùng usage tài khoản Codex, đưa hướng dẫn Agent và kết quả thật của product_docs_ask vào bước viết câu cuối. Vòng hai đảo thứ tự câu và thứ tự nhánh. Không tính gọi tool, phân tích, kết nối widget hay BFF. Mốc chữ đầu là sự kiện đầu của driver tài khoản. Chưa phải độ trễ từ trình duyệt. Vòng thăm dò trước khi bổ sung hướng dẫn ghép I/O và điều kiện không đưa vào số liệu bản cuối.
- [16 lượt số trục](axis.csv) dùng pipeline dev_scope với danh tính giả, phân tích fast path, truy xuất và AnswerComposer. Bốn cặp cho mỗi cách viết của nhân viên và chuyên gia. Đo riêng thời gian model qua driver ở A và thời gian dựng câu tại chỗ ở B. Không cộng các phép đo của các bộ khác nhau.
- Kiểm nội dung theo tài liệu và bản duyệt mẫu, chưa có chuyên gia chấm độc lập. Mẫu nhỏ, lặp lại và đã biết khi thiết kế, không dùng để ngoại suy tỷ lệ đúng ngoài thực tế.

## Khả năng lấy bản duyệt và ghép nhầm

| Phép kiểm | A | B |
|---|---:|---:|
| Cách hỏi có bản phù hợp, tính cả câu khó ngoài mẫu | 6/12 | 11/12 |
| Lượt trúng khi lặp 4 lần | 24/48 | 44/48 |
| Dùng nhầm bản duyệt trong 18 câu đối chứng | 0/72 | 0/72 |
| Nhận sai khi cố tình viết lại mất tiêu chí, model hoặc điều kiện | 0/7 | 0/7 |
| Nhận đúng khi đảo thứ tự cặp model trong câu viết lại | 0/1 | 1/1 |
| Dùng lại nguồn đã vô hiệu hóa | 0/7 | 0/7 |
| Tự chọn một khóa khi tồn tại hai bản cùng phạm vi | 1/1 | 0/1 |

Mã i trong CSV bắt đầu từ 0. Bản −1 là tổng quan F54/F86, −2 tổng quan F10T/F86, −3 RTCP, −4 số trục so sánh, −5 ATC và −6 số trục riêng F54. B giữ cả 6 câu trúng cũ, thêm i=0, 7, 24, 28, 29. Câu i=5 “F54 hay F86, tôi muốn biết điểm khác biệt chính” vẫn về tài liệu vì không thuộc nhóm diễn đạt tương đương. Câu gợi ý chọn hàng theo nhu cầu cần tư vấn riêng, không tính là bản tổng quan đã duyệt. Trường hợp hai khóa là hai bản cùng nội dung, không tính lựa chọn của A là một câu trả lời sai.

Câu so sánh từng trượt trên DEV khớp ở cả hai nhánh khi dùng đúng câu cũ. Năm lần phân tích lại giữ nguyên câu đó. Hai lần hỏi câu ngắn khác cho hai cách viết khác nhau. Chỉ khi ép thay đổi thứ tự trong bước viết lại mới tái hiện được một cơ chế trượt cho chính câu cũ. Thiếu câu viết lại trong trace DEV nên chưa thể kết luận nguyên nhân lịch sử.

B tra tối đa 72 khóa cho hai model với khuôn câu đối xứng, giữ nguyên một tên tính năng nếu có. Không ghép theo khoảng cách vector. Kiểm câu gốc, câu viết lại, câu đã lưu và điều kiện của khóa. Nếu gặp nhiều khóa, chỉ dùng tài liệu. Thử thêm FeedbackService._target trên PostgreSQL tạm cho 5 trường hợp cùng ý, 2 khác tiêu chí hoặc điều kiện, 1 khác tenant, 1 khác quyền và 1 trùng khóa. Đúng kỳ vọng 10/10. Chưa kiểm đủ giao diện sửa và xuất bản đồng thời.

## Độ trễ

| Bước | A trung bình | B trung bình | A trung vị | B trung vị |
|---|---:|---:|---:|---:|
| Truy xuất, 120 lượt mỗi nhánh | 37,30 ms | 35,40 ms | 35,34 ms | 34,84 ms |
| Chữ đầu phần so sánh | 2,818 s | 2,773 s | 2,479 s | 2,447 s |
| Hoàn tất phần so sánh | 5,190 s | 4,814 s | 5,398 s | 4,903 s |
| Dựng đáp án số trục đủ điều kiện | 4.431 ms | 0,29 ms | 4.016 ms | 0,30 ms |

- P95 truy xuất 55,98 → 52,42 ms. Riêng 5 câu lấy thêm bản duyệt, trung bình 38,61 → 29,93 ms. 25 câu còn lại có trung vị 35,19 → 35,79 ms.
- B hoàn tất nhanh hơn 13/20 cặp. Tổng quan 6,179 → 5,599 s, chi tiết 4,202 → 4,030 s. Phần chậm nhất không cải thiện rõ, P95 hoàn tất 7,129 → 7,215 s. Vòng một chữ đầu 2,521 → 2,946 s và vòng hai 3,115 → 2,600 s. Mức giảm trung bình 7,2% khi hoàn tất chưa đủ chắc để cam kết trên DEV.
- Riêng RTCP với EtherCAT, 2 cặp có thời gian trung bình 4,338 → 5,426 s. Một cặp nhanh hơn và một cặp chậm hơn. Cần thêm mẫu.

## Chất lượng và giới hạn

- Mỗi nhánh có bảng 20/20 lượt. Đủ 5 nhóm thông tin cơ bản trên 10/10 lượt tổng quan ở cả hai nhánh, gồm trục điều khiển, giao tiếp, kích thước, màn hình, I/O. Số lượt ghi rõ từng cặp I/O với Pulse Train và EtherCAT tăng 8/10 → 10/10. Một bảng B lặp thông số I/O. B đôi lúc mất chi tiết bổ sung như màn hình cảm ứng F10T vì bản duyệt chỉ ghi kích thước màn hình.
- Với câu hỏi RTCP khi dùng EtherCAT, A nói rõ thiếu chứng cứ kết hợp 1/2 lần và B 2/2 lần. Tuy vậy B vẫn dùng nhãn “RTCP khi dùng EtherCAT” trong bảng cả 2 lần, có thể khiến người chỉ đọc bảng hiểu sai. Nếu đòi hỏi cả nhãn và lời giải thích đều an toàn thì A đạt 1/2, B 0/2 ở câu này. Cần kiểm tra ràng buộc kết hợp khi dựng bảng trước khi mở rộng.
- Cả hai nhánh trả đúng 4 trục và dẫn đúng nguồn 8/8. B không gọi model trả lời khi chỉ có một nguồn khớp chính xác đã được duyệt, câu gốc, câu viết lại, lịch sử và câu lưu đều đúng phạm vi số trục, nội dung một câu đúng mẫu. Không gán sẵn số trục. Giữ nguyên dev_scope nếu khác model, có điều kiện, nguồn gần nghĩa, câu nối tiếp hoặc văn bản mở rộng. Mô phỏng model trả JSON thiếu trường thì A từ chối, B vẫn trả đúng trong phạm vi này. Không tái hiện được lỗi từ chối tự phát trên tài khoản lab.
- Khóa an toàn mặc định tắt. Cờ thử nghiệm gộp cả hướng dẫn, tra khóa và trả lời số trục. Trước khi triển khai nên tách kiểm chứng từng thay đổi, đặc biệt câu kết hợp, các cách diễn đạt ngoài mẫu và độ trễ đuôi trên đúng model DEV.
