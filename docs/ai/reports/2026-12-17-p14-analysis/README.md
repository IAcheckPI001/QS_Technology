# P1.4 · Phân tích câu hỏi và chọn kho, 17/12/2026

**Giữ v2.** B sửa được ba ý định nhưng làm mất hai bản duyệt và giảm số nguồn chính được giữ lại. Chỉ bật trong lab bằng `AnalysisStage(provider, prompt_version="v3")`. Bỏ tham số để quay lại A. Không đổi DEV, dữ liệu chung, API, SSE, model hay giới hạn truy xuất.

## Thiết kế và cách đọc

1. A dùng v2, B dùng v3 với cùng schema và 4 ví dụ. B đổi chỉ thị phân biệt tư vấn mua, bàn giao, cấu hình và vận hành, yêu cầu giữ điều kiện khi viết lại. Sau kiểm tra model, hai luật hẹp xử lý câu tiếng Việt rõ ràng và yêu cầu quy ước kỹ thuật một model. Bỏ qua bước sửa ở lượt chờ làm rõ, agent và truy vấn đã biến đổi. Trace có language_corrected và intent_corrected khi sửa. Không gọi thêm model.
2. [Phân tích](cases.csv) có 32 câu Việt từ [bộ trước](../2026-12-17-models/README.md) và 4 đối chứng Anh. GPT-6 Luna low qua tài khoản Codex, mỗi câu một lần mỗi nhánh, đảo thứ tự A/B xen kẽ sau khi trộn với seed 17122026. Đo từ khi gửi lượt tới khi hoàn tất, gồm chi phí công cụ Codex, không gồm khởi tạo phiên. Có chạy validation cùng máy. Không quy đổi thành thời gian chữ đầu widget hoặc hóa đơn chat API.
3. [Truy xuất](retr.csv) phát lại JSON qua AnalysisStage và ExecutionStage với P0 khóa phụ và P1 xếp hạng cùng bật. Dùng 28 câu có nguồn tham chiếu, snapshot 983 chunk trên PostgreSQL pgvector tạm, cùng tenant lab. Đo riêng 10 câu sau khi xuất bản bản sửa mô phỏng theo truy vấn chuẩn của P0. Không ghi vào kho chung. Dùng lại vector, chỉ gọi text-embedding-3-small cho 47 chuỗi mới, 2.728 token theo API. exec_ms loại thời gian gọi embedding.
4. C phát lại chính JSON của A trên 28 câu có nguồn, chỉ thêm hai luật B để tách tác động. Không phát sinh lượt LLM. Cột thời gian và token model để trống. Không có vòng sinh cho C.

| Chỉ số | A | B | C |
|---|---:|---:|---:|
| Ý định đầu trong tập chấp nhận | 32/36 | 33/36 | 26/28 |
| Đúng tập model, kể cả rỗng | 36/36 | 35/36 | 28/28 |
| Ngôn ngữ | 36/36 | 36/36 | 28/28 |
| Phân tích trung bình / p50 / p90 (ms) | 4647 / 4516 / 5301 | 4842 / 4621 / 6145 | — |
| Xử lý cục bộ p50 khi phát lại (ms) | 0,344 | 0,345 | 0,377 |
| Nhóm nguồn chính có trong ứng viên | 22/28 | 25/28 | 23/28 |
| Nhóm nguồn chính trong kết quả cuối | 16/28 | 14/28 | 16/28 |
| Tìm thấy 100 ký tự đầu nguồn trong 3.000 ký tự đầu một hit | 15/28 | 13/28 | 15/28 |
| Truy xuất tài liệu trung bình (ms) | 29,46 | 32,85 | 31,20 |
| Trả đúng khóa duyệt đã cài | 10/10 | 8/10 | 9/10 |

Các số đo nguồn tính theo câu có ít nhất một nguồn khớp. Kiểm chuỗi là chỉ báo gần đúng, không chứng minh đủ nội dung hoặc trích dẫn đúng. Mỗi nhánh có một mẫu mỗi câu, chưa đủ để kết luận chênh lệch tốc độ có ý nghĩa. A bỏ qua truy xuất B01. Trong 36 lượt B không có lần nào hai luật phải sửa đầu ra. S02 không tái hiện lỗi ngôn ngữ.

## Điều tra và kế hoạch tiếp

- B01, K03 và K04 đúng lại ý định, B03 và B04 sai mới, M05 vẫn sai. K03 và K04 đi vào technical_docs khi đã nạp coverage F10T và 10iV. Nguồn chính đã có nhưng bị loại dưới top-k. So với A, B giữ thêm S06 và B07, mất S07, B08, S04 và K02.
- K03 đổi kho nên khóa duyệt cũ gắn với catalogue không còn khớp, kể cả C. K02 vẫn là operation trên F86 nhưng phần viết lại thay đổi và không khớp bản duyệt. C giữ được K02. Cần ghi riêng lý do loại khóa và điểm tương đồng trước khi kết luận về ngưỡng.
- [Tám câu trả lời qua Codex](answers.csv) dùng thông điệp AnswerComposer trên tài liệu, đã lọc nội dung nhạy cảm. K03 và K04 cả hai bên đều chưa trả lời được chi tiết. S02 đều trả lời tiếng Việt. B08 mất F10T trong trường model, cả hai lời đáp đều suy diễn mức phù hợp máy phay từ số trục. B còn dùng số trục PLC. Không dùng các câu này làm hướng dẫn kỹ thuật hay suy rộng tỷ lệ đúng.
- Vòng tiếp theo giữ v2 và kiểm riêng luật cho câu kỹ thuật. Rà soát bản duyệt sai kho với chuyên gia, giữ nguyên ranh giới tenant, model và quyền. Kiểm thứ hạng trước và sau cắt ở K03/K04, bổ sung ca nối tiếp B08. Chỉ đề xuất thử widget DEV khi giữ đủ 10/10 bản duyệt, không mất model, cải thiện số nguồn cuối và kiểm lại câu trả lời trên tập độc lập. Chạy lặp xen kẽ để kiểm p90 trước khi đổi mặc định.
