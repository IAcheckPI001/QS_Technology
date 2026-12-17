# Widget CRM DEV · So sánh P1.1, P1.4.9 và P1.5 C2 ngày 17/12/2026

**Giữ B trên DEV, đã tắt C2.** Mã nguồn `8f5dc1e` và tích hợp `0c2a072` trên `feature/deploy_ai_service`. Script deploy đã tạo cả 6 dịch vụ từ `0c2a072`. Chỉ crm-api bật nhóm cờ P1.4.5–9. Mặc định ứng dụng vẫn là v2. Không thay đổi giao thức HTTP, SSE hoặc quyền duyệt.

## 60 lượt chat thật, 20 câu mỗi cấu hình

| Chỉ số | A · P1.1 | B · P1.4.5–9 | C2 · B kèm thử prompt |
|---|---:|---:|---:|
| Trung bình đến nội dung đầu | 2,764 s | 1,928 s | 2,420 s |
| Trung bình đến done | 3,059 s | 2,182 s | 2,757 s |
| Trung vị đến done | 3,115 s | 1,997 s | 2,243 s |
| p90 đến done | 3,610 s | 3,432 s | 4,688 s |
| Trung bình đến done, bỏ lượt đầu | 2,930 s | 2,170 s | 2,768 s |
| 8 câu phức tạp, trung bình đến done | 3,497 s | 2,728 s | 3,318 s |
| Phân tích trung bình | 1,320 s | 0,875 s | 1,067 s |
| Thực thi truy vấn trung bình | 590 ms | 573 ms | 558 ms |
| Đi theo luật thay cho gọi model phân tích | 7/20 | 11/20 | 11/20 |
| Đạt / một phần / sai | 13 / 6 / 1 | 15 / 5 / 0 | 13 / 7 / 0 |
| Chi phí ước tính từ trace, USD | 0,005144 | 0,004907 | 0,004504 |

[Thời gian, câu trả lời, điểm và lý do](turns.csv). B nhanh hơn A ở 17/20 cặp tới done, giảm trung bình 28,6%. Thời gian tới nội dung đầu giảm 30,2%. Khi bỏ lượt đầu giảm 26,0% tới done. P90 chỉ giảm 178 ms. Trong 8 câu phức tạp (13–20), thời gian thực thi truy vấn tăng 378 → 450 ms, phân tích giảm 2.082 → 1.475 ms. Hai câu có điều kiện về tuổi thọ dao hưởng lợi rõ nhất nhờ phân tích theo luật. Chưa đủ để kết luận cải thiện tương tự cho mọi câu phức tạp.

C2 dùng v4_compact trong 8 lượt, dùng prompt sinh ngắn trong 15 lượt. Độ trễ trung bình cao hơn B 575 ms, có một lượt PLC 7,73 giây. C2 xử lý đúng hai điều kiện tuổi thọ dao nhưng tránh kết luận khi bảng ghi rõ F54 không hỗ trợ RTCP, bỏ nhãn điều khiển đồng thời ở câu trục chính và quá dè dặt ở câu truyền thông.

Trợ lý chấm từng lượt dựa trên câu hỏi, tài liệu và điều kiện được xác nhận. Đạt khi trả lời đúng trọng tâm có căn cứ hoặc nêu đúng giới hạn khi không có căn cứ. Một phần khi thiếu thông tin có thể tra được, khẳng định trước khi nói thiếu căn cứ, hoặc không làm rõ tình huống chẩn đoán. Sai khi trả lời sai thông số do ghép nhầm nguồn. Chưa có chuyên gia chấm độc lập. B còn 5 câu chưa đạt đầy đủ, gồm 13, 15, 16, 18 và 20.

## Kiểm chứng học và duyệt

- Mỗi nhánh dùng BFF và API trên loopback DEV, chạy từ image tương ứng, bật QS_CRM_ROLLBACK=1 trong container riêng và dùng cùng schema CRM DEV. Tạo yêu cầu hỏi chuyên gia sau lượt 1, chuyên gia thử gửi nội dung chỉnh và duyệt thành phiên bản 1 theo thông số F54 trang 8. Hỏi lại trong phiên mới. Kiểm tra chunk được đưa vào prompt qua snapshot sau khi lưu trace. Kết thúc từng nhánh bằng rollback. Không chỉnh bản F86 đang có. Sau thử vẫn có 1 bản duyệt, 2 dòng review, 0 khóa phụ và 0 review của ID thử.
- A nhận 1/3 lượt hỏi lại số trục F54, trượt cả hai cách diễn đạt khác và còn dùng sai bản này cho câu trục chính. B và C2 đều nhận 3/3, không ghép sai ở 3 đối chứng gồm trục chính, PLC và F10T. A trả lời sai 4 trục cho câu trục chính. B tách đúng Max. Spindle là 1 và Max. Spindle Simultaneous Control là 2 theo trang 8 và 6. Hai lượt F86 ở mỗi nhánh dùng catalogue, không tính vào ba lượt có đích xác nhận F54.
- [Kiểm bổ sung trên PostgreSQL tạm](review.csv) với 983 chunk, 21 bản duyệt mô phỏng và 62 câu theo [bộ P1.5](../2026-12-17-p15-model-prompt/README.md). Giữ nguyên phân tích của P1.4.9 và vector đã lưu, bật/tắt nhóm cờ khi tìm và chọn đích sửa. Mỗi cấu hình lặp 3 vòng, lưu một hàng mỗi câu sau khi kiểm trùng kết quả. Cùng dữ liệu có khóa phụ, A bỏ qua khóa này. Đúng khi đọc, hiện trong nguồn và chọn đích sửa tăng từ 5/33 lên 30/33. Đọc nhầm và chọn nhầm đích sửa giảm từ 2/29 xuống 0/29, cụ thể là ngõ ra F86 và điều kiện tuổi thọ dao F10T. Ba câu K03 trượt do bản cũ khác kho. Đây là phép đo riêng của truy xuất, không gộp với 60 lượt DEV và không dự báo tỷ lệ trên toàn bộ kho thực tế.

## Giới hạn và cách kiểm lại

- GPT-6 Luna low, Responses và text-embedding-3-small qua cấu hình DEV. Từng nhánh chạy tuần tự A → B → C2, một lần mỗi câu, cùng thứ tự. A dùng image P1.1 trước deploy. B và C2 dùng image đã deploy, kích hoạt riêng C2 bằng ID thử. Mỗi lần tính từ POST /api/chat/staff tới delta có chữ và SSE done qua BFF. Bao gồm mạng tới nhà cung cấp. Không tính mạng từ trình duyệt, Caddy hay render trong iframe. Bộ thử có nhiều câu số trục, khác phân bố khách hàng. Độ trễ mạng, cache và thời điểm khác nhau có thể ảnh hưởng kết quả.
- Tổng từ token chat và embedding ghi trong trace theo bảng giá dự án là 0,01455471 USD. Dành thêm 0,0001 USD cho embedding ngoài chat khi duyệt. Dừng ở 60 lượt, thấp hơn ngân sách 0,06 USD theo ước tính, chưa đối soát hóa đơn. Chạy `backend\venv\Scripts\python.exe docs\ai\reports\2026-12-17-crm-dev-ab\check.py` từ repo để tính lại mà không gọi API.
- [Widget DEV](../../../../backend/scripts/widget_dev.py) không nạp danh sách model có tài liệu kỹ thuật từ DB lúc khởi động như [API chính](../../../../backend/app/main.py). Kiểm trong tiến trình riêng của image DEV thấy registry tĩnh chỉ có F86. Truy vấn kho có thể bổ sung F54, F10T, 10iV, 6AH và 6AVE. Đã kiểm các trang công khai đã duyệt về mô phỏng F10T trang 62, tọa độ F54 trang 37 và tay quay F54 trang 16–18, 26, 28, 30. Các câu 15, 16 và 20 vẫn chỉ có thông tin chung. Cần đo riêng bước nạp danh sách này trước khi thay đổi cách định tuyến. Chưa thử thêm chat sau giới hạn 60 lượt.
- Kiểm sau triển khai thấy 6/6 dịch vụ healthy. /health, /widget/health, /workspace và /qs-chat/widget.js trả 200, /demo trả 401 khi không gửi Basic Auth. Không kiểm bằng tài khoản ERP thật. Đã áp SQL 9a riêng cho qs_crm_dev, kiểm RLS, quyền và khóa ngoại cùng schema. Xem [quy tắc deploy](../../rules/deploy-rules.md). Cấu hình cuối trong /srv/qs-technology/crm-profile là `p149`. Tắt nhóm cờ bằng `off` rồi chạy lại deploy.sh, giữ nguyên bảng và dữ liệu. Mốc cũ 1a4ffec-p11 được giữ trên máy.
