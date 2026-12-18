# P0.8 và P0.9 trên DEV cô lập · 18/12/2026

**Giữ DEV chính ở 10c3278.** Bản c57f649 có cải thiện rõ ở câu số trục đã duyệt. Truy vấn so sánh tổng quan vẫn bỏ qua bản duyệt trong cả 5 lần hỏi lại. Đây là kết quả của [17 cặp qua BFF](pairs.csv) với model và embedding trên DEV.

## Phương pháp và môi trường

- A là 10c3278 với P0.6–7. B là c57f649 bật thêm CRM_REVIEW_EVIDENCE_LAB và CRM_COMPARISON_CONTEXT_LAB. Không áp migration. Widget có mã nguồn giống nhau. Chỉ chạy nội bộ, tắt công cụ báo cáo và dùng danh tính thử. Không đổi Caddy, dịch vụ hoặc quyền của nhân viên.
- Hai nhánh chạy tuần tự A rồi B để không giữ đồng thời hai giao dịch cùng ghi một khóa. Mỗi câu mở phiên mới. Mỗi nhánh có 3 lượt đầu dùng tài liệu và tạo các bản chuyên gia mẫu sau khi trả lời, 9 câu kiểm tra bản duyệt và 5 câu đối chứng. Câu số trục dùng lại bản nhân viên F54 hiện có, đã kiểm nội dung trùng mẫu và tham chiếu hợp lệ. Ba bản chuyên gia tạm không xuất hiện trong kho sau thử nghiệm.
- Mốc thời gian bắt đầu khi gửi yêu cầu tới BFF trên máy DEV, kết thúc ở SSE done. Không gồm độ trễ từ trình duyệt. Cả 34 lượt đều có kết quả ok. Mẫu nhỏ, mỗi câu một lượt trên mỗi bản, không ngẫu nhiên hóa. Các gói cài khi build có thay đổi gồm FastAPI, Starlette, Uvicorn, jiter và opentelemetry-api. Không quy toàn bộ chênh lệch cho thay đổi code.
- Lúc dựng image, quyền đọc file trong thư mục tạm khiến tiến trình ứng dụng không khởi động được. Đã tạo lại file từ cùng commit với quyền đọc phù hợp. Bản cô lập đã qua kiểm tra API và BFF trên loopback, sau đó dừng để giải phóng giao dịch rollback. Có thể khởi động lại bằng isolated.sh trong thư mục p089 tại DEV. Sáu dịch vụ chính đều healthy ở 10c3278. Sau kiểm thử, kho vẫn có 4 bản duyệt, không còn phiên và phiếu của user thử.

## Tốc độ

| Chỉ số | A | B |
|---|---:|---:|
| Hoàn tất trung bình, 17 cặp | 4,472 s | 3,823 s |
| Trung vị hoàn tất | 4,475 s | 4,339 s |
| Chữ đầu trung bình | 4,452 s | 3,792 s |
| Hoàn tất 15 cặp Agent | 4,820 s | 4,270 s |
| Hoàn tất 2 cặp số trục F54 | 1,865 s | 0,473 s |
| Hoàn tất 5 cặp tổng quan sau khi tạo mẫu | 5,357 s | 4,578 s |
| Phân tích đầu tiên trung bình | 1.462 ms | 1.230 ms |
| Tổng stage.execution trung bình | 495 ms | 487 ms |

B nhanh hơn 14/17 cặp, giảm trung bình 14,5%. Trung vị theo từng chênh lệch là 355 ms. Bỏ hai cặp có mức giảm lớn nhất, trung bình 4,221 → 3,820 s. Riêng 3 lượt tạo mẫu tăng 5,003 → 5,112 s. Trên 14 cặp sau khi có đủ mẫu, truy xuất 452,57 → 452,79 ms, gần như giữ nguyên. F54 chuyển từ dev_scope sang lab_verified_axis, không gọi model soạn đáp án, cả hai lần đều có nguồn nhân viên và đúng 4 trục.

## Truy xuất và chất lượng

| Chỉ số | A | B |
|---|---:|---:|
| Đúng bản duyệt trong các câu có bản phù hợp | 3/9 | 4/9 |
| Số trục đã duyệt | 2/2 | 2/2 |
| RTCP đã duyệt, gồm đảo thứ tự | 1/2 | 2/2 |
| Tổng quan đã duyệt | 0/5 | 0/5 |
| Dùng nhầm bản duyệt khi đổi model, tính năng hoặc điều kiện | 0/5 | 0/5 |
| Trình bày bảng so sánh | 15/15 | 15/15 |
| Đủ 5 nhóm thông số ở 7 câu tổng quan, kể cả khởi tạo | 6/7 | 6/7 |
| Ghi đúng cảm ứng F10T | 3/3 | 3/3 |

- Khác với [lab P0.9](../2026-12-18-p09-lab/README.md), Agent thật viết lại các câu 5, 7, 9 và 10 theo dạng “So sánh tổng quan bộ điều khiển …”. Câu 6 thành “So sánh F54 và F86, nêu các điểm khác biệt chính”. Phát lại các chuỗi đó qua comparison_aliases và candidate_keys cho thấy cả 5 đều ngoài nhóm khóa, khớp với trace không tra bản duyệt nhóm. Vì vậy thông số cảm ứng trong 3 lượt có F10T đến từ tài liệu gốc. Chưa kiểm chứng hiệu quả bổ sung dòng màn hình khi đã lấy bản duyệt trên DEV.
- Câu 6 ở cả hai bản vẫn tập trung vào quản lý tuổi thọ dao, DWO, TWP và RTCP thay vì trục, giao tiếp, kích thước, màn hình và I/O. Ở câu 14, B tách thành dòng “Dùng chung” và hiển thị “Chưa xác nhận” cho F86. Câu 18 về cấu hình không dùng EtherCAT còn nêu số trục PLC, thiếu số trục điều khiển CNC. Chưa có chuyên gia chấm độc lập.
- Đề xuất tiếp theo là đối chiếu ý định từ câu gốc với câu sau khi Agent viết lại, cho phép thay đổi cách dẫn nhập khi giữ trọn model, tiêu chí, điều kiện và phủ định. Kiểm lại cả hai đường đọc và chọn bản sửa bằng các câu trong CSV. Không nới ngưỡng vector để khắc phục lỗi này.

## Chi phí và dữ liệu

Đã gửi 39/40 yêu cầu. Lần chạy đầu dừng sau 5 lượt vì khóa mẫu số trục đã tồn tại, kiểm tra bảo vệ chặn ghi đè. Hai lượt có số liệu 0,00151158 USD. Ba lượt thiếu số liệu đầy đủ, gồm một lượt bị ngắt, dự phòng 0,003 USD mỗi lượt. Sau khi rollback và xác minh bản nhân viên, chạy lại 34 lượt có trace đầy đủ. Ước tính theo bảng giá của dự án gồm chat và embedding là 0,00645892 USD ở A và 0,00626383 USD ở B. Tổng 36 trace là 0,01423433 USD. Kể cả dự phòng là 0,02323433 USD, dưới hạn mức 0,04 USD. Chưa đối chiếu hóa đơn.

Trong CSV, k là số của câu mẫu, thời gian tính bằng ms. ms là bước phân tích đầu, retrieve là tổng thời gian execution. expected và picked dùng mã 1 cho RTCP F54/F86, 2 cho tổng quan F54/F86, 3 cho số trục F54 và 4 cho tổng quan F10T/F86. correct chỉ đánh giá chọn hay bỏ bản duyệt. queries ghi câu thực tế tại repository và có truyền bộ lọc bản duyệt cho cả nhóm hay không. key_compatible kiểm lại câu đã viết bằng logic B ở cả hai nhánh. five và io_link là dấu hiệu văn bản để hỗ trợ đọc bảng, không phải điểm chính xác tổng thể.
