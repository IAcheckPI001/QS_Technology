# CRM DEV ngày 18/12/2026 · kiểm nguồn và sửa câu nối tiếp

[A/B theo cặp](pairs.csv) trên máy DEV qua HTTP loopback BFF → CRM → DB và API thật. A dùng 20aa9f4, B dùng d9d4817. Cả hai dùng giao dịch tự hoàn tác, cùng 20 lượt mẫu mỗi nhánh, không ghi bản duyệt. Chạy A trước cho ca 1–18, B trước cho 19–20. Không đo tải đồng thời, thời gian mạng từ trình duyệt, hay vận hành thực tế sau phát hành. Bản phát hành thêm giới hạn người thử và sửa hợp đồng nháp sau phép đo. Không phát sinh thêm lượt trả phí để đo bản cuối.

| Chỉ số | A | B |
|---|---:|---:|
| Trạng thái đầu tiên trung bình | 41 ms | 32 ms |
| Chữ đầu tiên trung bình | 3097 ms | 3707 ms |
| Hoàn tất trung bình | 3422 ms | 3766 ms |
| Trung vị hoàn tất | 3151 ms | 3706 ms |
| P95 hoàn tất theo hạng 19/20 | 5940 ms | 5745 ms |
| Phân tích trung bình | 1437 ms | 942 ms |
| Truy xuất trung bình | 776 ms | 566 ms |
| Ước tính theo token trace, USD | 0,005640 | 0,006574 |

13/20 cặp chậm hơn. Phân tích và truy xuất dao động có lợi cho B, không thể quy kết cho P0.1. Thời gian còn lại sau khi trừ hai bước tăng khoảng 1,05 giây, bao gồm soạn và kiểm câu trả lời, SSE, chốt phiên. 12 lượt không dùng phân tích v2 tăng từ 2342 lên 3056 ms, 8 lượt v2 từ 5041 xuống 4831 ms. Đây là cách phân tuyến, không phải nhãn độ khó. P95 phụ thuộc từng mẫu. Cần lặp đảo thứ tự, tách hai cờ và chấm mù trước khi kết luận.

## Đánh giá nội dung

- P0.1 chạy 18/20 lượt, trung bình hoàn tất trên đúng 18 cặp tăng 3195 → 3794 ms. Hai ca 12 và 15 theo luồng cũ. 11 lượt qua kiểm chứng, 7 lượt từ chối gồm 4, 6, 7, 8, 10, 14, 16. Ở 14 cả hai đều chưa xác nhận được cảm ứng khi đeo găng. Sáu lượt còn lại mất toàn bộ hoặc một phần hướng dẫn. Cùng tập ID chunk tài liệu ở cả 7 cặp, nên không thể quy việc từ chối cho thiếu kết quả truy xuất.
- Ca 4 mất hai nhãn trục chính, ca 8 mất số trang dù A tách được phần chưa có sơ đồ chân. Ca 6 và 10 cần giữ cảnh báo vì có điều kiện không vận hành máy. Ca 16 A trả lời cho 10I khi hỏi 10iV, cần chuyên gia xác minh tương thích. Không xem mọi câu bị chặn là lỗi, cũng không coi câu có trích dẫn là đúng. Chưa có điểm chính xác do chuyên gia chấm.
- Nguồn staff v1 thực sự vào prompt cho 3/3 cách hỏi trực tiếp số trục F54 ở cả hai nhánh, không lẫn với trục chính. Hai ca nối tiếp đều trả 4 trục. A không lấy bản duyệt ở cả hai, B lấy ở ca 20 khi khôi phục đúng nguyên văn. Ca 18 dùng “mấy” thay “bao nhiêu” nên tra tài liệu. BFF draft_context kiểm thành công câu đầy đủ phiên bản 1 tại ca 20. Đây chỉ là một bản duyệt, chưa đo khả năng mở rộng hoặc tỷ lệ ghép sai tổng quát.
- Khuyến nghị giữ P0.1 trong nhóm thử. Lần tiếp theo nên tách ý trả lời được khỏi điều kiện chưa rõ, giữ số trang và cảnh báo có căn cứ. Đối chiếu riêng độ đúng và độ đầy đủ. P0.2 không gọi lại model chat khi mở xác nhận, dùng bản ghi đã truy xuất trong phiên hiện tại. Không chạy xuất bản dữ liệu trên DEV. Kiểm luồng nháp bằng PostgreSQL dùng một lần và model giả ở local.

## Vận hành

Trong /srv/qs-technology, crm-scope nhận off, workspace (ID workspace-dev-staff), on. crm-followup nhận off hoặc on. Thiếu tệp tương đương off. Chạy lại deploy/dev/deploy.sh sau khi đổi. Không thay đổi quyền người dùng qua cờ. Phụ thuộc cấu hình p149, quyền CRM DEV và nháp. Không dùng trên website công khai.
