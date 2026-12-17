# Hỏi lại sau duyệt trên widget CRM · 17/12/2026

**Khuyến nghị giữ P1.1 trên DEV trong lúc kiểm thử thêm.** Hai thay đổi ưu tiên cho P21–P22 đã xử lý được lỗi lấy nhầm bản số trục và lỗi bỏ sót khi model viết lại câu hỏi trong bộ phát triển. Chưa có cơ sở công bố chatbot phản hồi nhanh hơn trên thiết bị khách. Cờ `CRM_REVIEW_SEMANTIC_KEY_ENABLED` mặc định tắt. Chưa áp SQL lên Supabase.

## 1. Trường hợp khách nhìn thấy

Khi nhân viên duyệt câu về số trục F54 và khách hỏi về **trục chính**, [thử nghiệm ban đầu](../2026-12-17-pipeline-audit/embedding/README.md) tìm bản số trục với cosine 0,989. Bước phân tích nhận đúng thuộc tính. Lỗi xảy ra khi ghép nguồn. Có 3/4 lần model trả về số trục điều khiển. Nếu dùng cùng cách ghép để sửa, nhân viên còn có thể vô tình sửa nhầm bản đã duyệt.

- P0.1 kiểm tra cùng một điều kiện ở bước lấy nguồn, bước chọn bản để sửa và trước xuất bản. Với câu có từ chỉ trục, cổng, thiết bị hoặc chiều tín hiệu trong danh sách bảo vệ, không dùng riêng độ gần vector để nối hai câu. Khi câu số trục chung và câu có điều kiện bị viết lại lẫn nhau, chỉ tra tài liệu và từ chối duyệt lượt đó. Với thuộc tính spindle, prompt yêu cầu phân biệt hai nhãn và hỏi rõ ý khách.
- P0.2 thêm một khóa phụ theo câu gốc NFC, thuộc tính, model, ý định, giao tiếp và ngữ cảnh. Tách tenant, domain và quyền nội bộ. Bỏ qua đường phụ khi làm rõ, so sánh, agent, nhiều truy vấn hoặc thiếu model xác định. Chỉ nhóm mẫu đếm số trục F54, F86 và F10T được gộp các cách nói đã liệt kê. Tra được các khóa cũ của nhóm này mà không ghi lại dữ liệu.
- Khóa phụ chỉ được gắn khi xuất bản phiên bản mới. Không nâng một lần gần vector thành khóa ổn định. Hai bản khác nhau cùng khớp thì tra tài liệu và báo xung đột khi sửa. Không thay đổi khóa chính, ngưỡng 0,95, quyền duyệt, Fast Path, prompt phân tích, API HTTP hay sự kiện SSE. Model vẫn sinh câu trả lời từ nguồn.

## 2. Kiểm tra từng cặp

Phát lại [82 cặp](p0-paired.csv) theo thứ tự ngẫu nhiên, đảo nhánh trước sau. [Lần xác nhận](p0-confirm.csv) khớp đủ 164 hàng về nguồn, hạng, số nguồn, đích sửa và cả các prompt dùng để sinh ở mục 3. Mỗi cặp dùng chung PostgreSQL tạm, 983 chunk công khai đã duyệt, 858 vector tài liệu, 13 bản duyệt giả lập. Bật cờ khi tạo các bản mới, tắt cờ sẽ bỏ qua bảng phụ. Không đo tác dụng tự động với bản cũ chưa có ánh xạ ngoài các mẫu số trục.

| Nhóm | Tắt → bật, cả đọc và chọn đích sửa | p50 thực thi, ms | p90 thực thi, ms |
|---|---:|---:|---:|
| Trùng câu chuẩn hóa | 13/13 → 13/13 đúng | 9,02 → 9,78 | 10,36 → 12,38 |
| Hỏi lại nguyên văn nhưng viết lại khác nhau | 10/30 → 30/30 đúng | 23,54 → 9,97 | 30,14 → 12,76 |
| Cách nói khác cùng hỏi số trục | 9/24 → 24/24 đúng | 13,91 → 9,77 | 15,93 → 12,02 |
| Đổi thuộc tính hoặc điều kiện | 3/15 → 0/15 **ghép sai** | 15,26 → 14,89 | 21,48 → 21,62 |

Thời gian đo từ đầu đến cuối ExecutionStage bằng vector đã lưu, gồm truy vấn và lấy nội dung qua PostgreSQL cục bộ. Không gồm mạng embedding, bước phân tích, sinh hay SSE. Khi lấy được đúng bản duyệt, thường chỉ cần một nguồn thay cho nhiều chunk. Lần chạy xác nhận chậm hơn ở cả hai nhánh. p50 nhóm hỏi lại 45,27 → 18,99 ms, p90 64,02 → 29,86 ms. p90 nhóm trùng khóa 22,60 → 21,75 ms. Hướng cải thiện của nhóm hỏi lại lặp lại được. Chênh lệch nhỏ ở nhóm trùng khóa và nhóm loại trừ chưa ổn định.

- `read` cho biết có nhận nguồn duyệt, `intend` cho biết khớp khóa đã cài, `target` cho biết đích sửa trùng khóa đó. Với nhóm different cả ba phải bằng 0. `rank=0` là không nhận nguồn duyệt. Đích sửa dựa trên FeedbackService._target, không tạo 164 bản sửa.
- 10 [câu sửa mô phỏng](../2026-12-17-pipeline-audit/corrections.csv) gồm 5 nhân viên và 5 chuyên gia, trong đó K03 thiếu nguồn gốc gắn kèm. Lấy [30 câu viết lại của prompt A](../2026-12-17-pipeline-audit/embedding/queries.csv) từ lần đo trước, giữ nguyên câu khách và lịch sử. Cố định thuộc tính trích xuất theo lượt A đầu tiên. Đã đối chiếu 30/30 cùng intent, domain và model. Nếu bộ phân tích đổi thuộc tính hoặc định tuyến nhầm thì khóa phụ vẫn có thể trượt.
- Với mỗi model số trục, biến thể 0–11 theo mã axis trong bảng câu hỏi trên, 12 và 13 lần lượt là “có mấy trục?” và “có mấy trục ạ?”. Biến thể 7–11 kiểm PLC, nội suy đồng thời, trục chính, phủ định PLC và EtherCAT. Giữ cùng model và kho catalogue để ép thử lỗi, đặt spindle cho biến thể 9 và max_axis cho các biến thể còn lại. Các câu này không phải tất cả đều qua Fast Path.
- Gọi thêm 80 đầu vào embedding trong hai lô 40, lần lượt 800 và 1.999 token. Cộng [đợt trước](../2026-12-17-pipeline-audit/embedding/usage.csv) là **291/300 đầu vào, 11.534/50.000 token**, ước tính 0,00023068 USD theo đơn giá đã dùng 0,02 USD/triệu token. Các lần phát lại dùng cache. Không dùng API dự án để phân tích hoặc sinh câu.

## 3. Chất lượng trả lời sau khi tìm nguồn

Dùng GPT‑6 Luna low qua Codex với nội dung prompt thực tế, ẩn dòng có dấu hiệu nhạy cảm. Câu thử chỉ để so sánh, không phải hướng dẫn vận hành đã được QS xác nhận.

- [12 lượt trục chính](spindle.csv) gồm 4 lượt mỗi model. Cả 12 tách hai nhãn đúng giá trị được ghi trong đoạn nguồn. F54 có Max. Spindle 1 và Max. Spindle Simultaneous Control 2. F86 và F10T tương ứng 2 và 4. Không câu nào lấy số trục điều khiển thay thế. **Chỉ 9/12 hỏi lại**. Thiếu ở F86 lần 0, F10T lần 0 và 1. Một số câu gộp trích dẫn ở cuối, chưa gắn rõ từng số với từng đoạn. Không suy diễn đây là thông số thực tế của máy khách. Cần QS xác nhận cách đọc hai mục. Thay đổi cả nguồn lẫn prompt nên không thể quy riêng mức cải thiện cho prompt.
- [10 cặp lời đáp](repeat-answers.csv) dùng lần viết lại thứ hai của mỗi câu. Ở nhánh tắt, 2/10 có nguồn duyệt. Khi bật, 10/10 có nguồn duyệt ở hạng đầu. Đọc từng câu cho thấy K02 đổi từ trang PLC chưa chắc đúng sang nội dung nhân viên đã sửa, M07 đã hỏi ảnh và tên tệp, S08 phân biệt driver với bộ điều khiển và S04 cảnh báo ngừng dùng khi máy tự khởi động lại. K07 và M02 đã đúng ý ở cả hai nhánh. K03 giữ được sự dè dặt, nhưng gọi ý kiến chuyên gia là tài liệu dù bản thử này không gắn chunk. Cần phân biệt xuất xứ khi hiển thị và khi sinh. Số lượt lấy đúng bản không phải tỷ lệ chính xác kỹ thuật.
- Đo từ lúc gửi yêu cầu sinh tới delta đầu và hết lượt trên Codex, bỏ khởi tạo phiên. Với 10 cặp trên, p50 đến chữ đầu 2.173 → 2.138 ms và hoàn tất 3.685 → 3.462 ms. p90 lần lượt 2.934 → 2.741 ms và 4.490 → 4.016 ms. Trung vị input 11.116,5 → 10.093,5 token gồm cả chi phí phiên Codex. Mẫu nhỏ, mỗi câu sinh một lần mỗi nhánh. Không cộng các phân vị này với mục 2 để suy ra tốc độ widget.

## 4. Tăng số lượng bản sửa

Trong [bản SQL đầu](p0scale_first.csv), điều kiện OR và mảng khóa khiến PostgreSQL quét 50.000 hàng khi tra các cách hỏi cũ. Đổi sang hợp các khóa, loại trùng và tìm theo chỉ mục tenant cùng knowledge_key. [Đo lại](p0scale.csv) ở 50.000 hàng giảm p90 nhánh này từ 20,25 xuống 2,16 ms. Đây là so hai cách viết SQL thử nghiệm.

[Bài đo có thể chạy lại](bench_lookup.py) dùng dữ liệu tổng hợp, một tenant, cùng model, không embedding, không tải đồng thời. Từ gốc repo chạy `backend\venv\Scripts\python.exe docs/ai/reports/2026-12-17-review-lookup/bench_lookup.py`. Cần Docker có sẵn pgvector:pg16. [Kết quả](scale.csv) gồm 6 mức từ 100 đến 50.000 bản, 5 loại truy vấn xáo trộn, bỏ 5 lượt đầu rồi đo 50 lượt mỗi nhóm. Đúng 1.500/1.500 kết quả mong đợi gồm cả trường hợp không khớp.

| Tra khóa ở 50.000 bản | p50 | p90 | p95 |
|---|---:|---:|---:|
| Khóa chính cũ | 1,32 | 2,57 | 3,91 |
| Khóa chính qua truy vấn mới | 1,26 | 2,33 | 3,02 |
| Khóa phụ | 1,36 | 2,83 | 4,51 |
| Các mẫu số trục cũ | 2,40 | 4,21 | 5,44 |
| Không có khóa khớp | 1,33 | 2,59 | 3,62 |

Đơn vị ms. Ánh xạ và chỉ mục chiếm 19,76 MiB khi có 50.000 khóa. Thêm lô cuối 25.000 ánh xạ mất 820 ms trong giao dịch, chưa gồm commit, ghi bản duyệt, kiểm nguồn hay embedding. Không dùng phép đo này để kết luận tìm gần bằng vector đã hết bỏ sót. Cần kiểm phân bố tự nhiên, nhiều tenant và tải đồng thời.

## 5. Phạm vi và quyết định

- [Mã nhận dạng](../../../../backend/app/modules/chatbot/retrieval/review_lookup.py), [truy vấn](../../../../backend/app/modules/chatbot/repositories/review_keys.py), [bước xuất bản](../../../../backend/app/modules/learning_ai/review/feedback.py) và [bảng ánh xạ](../../../../backend/sql/crm_review_lookups.sql). Bảng riêng bật RLS, lưu digest và khóa, không lưu thêm văn bản hội thoại. Không có dependency mới.
- [Test quy tắc](../../../../backend/tests/learning_ai/test_review_lookup.py) và [kiểm qua API trên pgvector](../../../../backend/tests/learning_ai/test_crm_review_postgres.py) dùng provider giả. Nhân viên xuất bản v1, chuyên gia duyệt v2, phiên mới nhận v2. Có kiểm khác tenant, đổi hash tài liệu, viết lại mất thuộc tính, hai ứng viên, hai giao dịch tranh cùng khóa. SQL áp hai lần trong container. Các bài test API không đo xác thực CRM thật hoặc giao diện.
- Trên máy DEV đã đối chiếu 317 tệp Python của image CRM `1a4ffec-p11` với bản nền khi bỏ phần sửa mới. Container tạm chỉ kiểm import, đường tắt cờ không cần bảng mới và mẫu ba model, không gắn dữ liệu hay cấu hình dịch vụ. Máy chủ từ chối tạo network namespace độc lập, đã dùng cấu hình mạng như Compose DEV, chạy không đặc quyền và chặn kết nối từ tiến trình Python. Không thay dịch vụ, không thay đổi dữ liệu DEV, chưa test giao dịch SQL trên Supabase.
- **Chưa đủ để bật mặc định.** Tập quy tắc bảo thủ có thể bỏ sót câu diễn đạt khác, nhất là các câu có USB, driver và tín hiệu. Chưa đo 30 cặp giữ kín, chưa đo mất nguồn do xếp hạng trên toàn bộ 28 và 38 ca tham chiếu, chưa đo widget CRM và Workspace qua trình duyệt. Tiếp theo cần kiểm riêng các câu bị bỏ sót, lọc ngữ cảnh, xếp hạng và cắt nguồn rồi đo A/B đầu cuối theo [kế hoạch](../2026-12-17-chatbot-plan/evaluation.md). Tắt cờ để quay về cách tra cũ, giữ nguyên bảng ánh xạ nếu đã có.
