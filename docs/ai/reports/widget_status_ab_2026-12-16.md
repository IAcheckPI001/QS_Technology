# Đo thời gian phản hồi khi bật tiến trình widget CRM DEV

Ngày 16/12/2026, máy chủ DEV, image 0dbd2c4. A tắt và B bật `CHAT_STATUS_EVENTS_ENABLED`.

## Kết quả

Cả 24 lượt đo đều hoàn tất. Mỗi lượt B nhận 10 sự kiện `status`, sự kiện đầu sau 22–148 ms. Không lượt A nào có sự kiện này. Thời gian đến chữ đầu tính từ lúc gửi câu hỏi tới khi nhận `delta` đầu tiên có nội dung. Mốc kết thúc là `done`. Đơn vị trong các bảng là ms trừ cột ký tự.

| Mốc | A trung vị | B trung vị | A trung bình | B trung bình |
|---|---:|---:|---:|---:|
| Tiến trình đầu tiên | — | 23 | — | 33,8 |
| Nội dung đầu tiên | 2.778 | 2.663 | 2.867,5 | 3.079,6 |
| Hoàn tất | 3.842 | 3.855 | 3.642,4 | 3.912,0 |

Trung vị hoàn tất tăng 13 ms (0,34%). B hoàn tất sớm hơn A trong 7/12 cặp. Trung bình B chậm hơn 269,6 ms. Riêng cặp 6 chênh 3.216 ms, gần bằng tổng chênh lệch của 12 cặp. Giữ nguyên mọi lượt đo. Độ dài câu trả lời thay đổi giữa hai lần hỏi. Mẫu nhỏ và có biến động từ dịch vụ AI, truy xuất, mạng, nên chưa thể kết luận cờ gây chậm hoặc tăng tốc độ sinh câu trả lời.

## Phương pháp

- Hai container CRM tạm cùng cấu hình, cờ tiến trình khác nhau, dùng `QS_CRM_ROLLBACK=1` và cổng loopback riêng. Mỗi bên dùng một BFF cùng phiên bản với widget, gửi POST /api/chat/staff qua loopback. Tài khoản nhân viên thử của Workspace, không có quyền Agent. OpenAI và Supabase thật. Dừng container sau kiểm thử để rollback dữ liệu.
- Một câu khởi động “Xin chào” mỗi bên không tính vào kết quả. Chạy tuần tự 12 cặp, mỗi yêu cầu không mang cookie phiên cũ, đổi thứ tự sau từng cặp. Thời gian đo ở phía gọi BFF, không bao gồm đường truyền tới máy người dùng hoặc thời gian vẽ giao diện. Không đo tải đồng thời.
- Q1 “f54 có bao nhiêu trục”, Q2 “F86 có bao nhiêu trục?”, Q3 “F54 và F86 khác nhau như thế nào?”, Q4 “Bộ điều khiển F86 hỗ trợ những tính năng nào?”.

| Cặp | Câu | Thứ tự | B status | A delta | B delta | A done | B done | A ký tự | B ký tự |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Q1 | A→B | 25 | 3805 | 2336 | 3918 | 2524 | 31 | 33 |
| 2 | Q2 | B→A | 31 | 2422 | 3880 | 2534 | 4010 | 27 | 27 |
| 3 | Q3 | A→B | 23 | 2681 | 2361 | 3945 | 3700 | 447 | 489 |
| 4 | Q4 | B→A | 23 | 2740 | 3358 | 4405 | 5315 | 611 | 712 |
| 5 | Q2 | A→B | 23 | 2422 | 2787 | 2530 | 2910 | 27 | 27 |
| 6 | Q3 | B→A | 22 | 2854 | 6275 | 4288 | 7504 | 523 | 438 |
| 7 | Q4 | A→B | 22 | 3229 | 2560 | 4793 | 4169 | 686 | 705 |
| 8 | Q1 | B→A | 22 | 3221 | 2513 | 3335 | 2682 | 27 | 27 |
| 9 | Q3 | A→B | 23 | 2661 | 3208 | 3766 | 4441 | 513 | 435 |
| 10 | Q4 | B→A | 22 | 2976 | 2702 | 4525 | 4451 | 611 | 705 |
| 11 | Q1 | A→B | 148 | 2816 | 2624 | 2954 | 2751 | 27 | 27 |
| 12 | Q2 | B→A | 22 | 2583 | 2351 | 2716 | 2487 | 27 | 27 |

## Kiểm chứng bổ sung

- Đo cục bộ 1.000 cặp bằng `stream_chat`, sau 50 cặp khởi động. Cùng 5 bước giả lập, 30 đoạn văn bản cố định, không gọi mạng, AI hay DB. Trung vị từng nhánh A 0,3594 ms, B 0,5840 ms. Trung vị chênh lệch từng cặp +0,2167 ms. Đây chỉ là chi phí xử lý bên trong luồng SSE.
- Sau khi bật trên DEV, kiểm iframe cho origin ERP và gọi F54 từ server qua HTTPS đến /api/chat/staff. Lượt đầu sau khi tạo lại container nhận status, delta và done ở 0,10 / 8,30 / 8,46 giây. Lượt tiếp theo ở 0,07 / 2,68 / 2,82 giây. Cả hai có đủ trạng thái bắt đầu và kết thúc của security, context, analysis, retrieval và compose. Hai lượt này nằm ngoài mẫu A/B.
- Xác minh cờ bật trong cả ba tiến trình api, demo-api và crm-api. Chưa đo trực tiếp trong trình duyệt người dùng hoặc bằng tài khoản Agent có quyền gọi tool CRM.
