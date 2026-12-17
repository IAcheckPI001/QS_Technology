# Nạp model kỹ thuật trên widget CRM DEV · 17/12/2026

**Giữ bản B trên DEV.** Trước sửa, chỉ F86 được nhận diện là có tài liệu kỹ thuật. Sau sửa, cả 6 model có tài liệu công khai đã duyệt đều được nạp. Trong 14 câu kỹ thuật có đích đối chiếu, số câu nhận đúng chunk và trích dẫn đúng chunk tăng từ 1 lên 14. Vẫn còn 4 câu kỹ thuật chưa đạt đầy đủ về nội dung.

## Thay đổi và phạm vi

- A chạy image `0c2a072`. B chạy `72fbc22` trên nhánh `feature/deploy_ai_service`. Cả hai giữ cấu hình p149, tắt C2. Thay đổi nằm trong [khởi động widget](../../../../backend/scripts/widget_dev.py), [hàm nạp dùng chung](../../../../backend/app/modules/chatbot/retrieval/coverage.py), [API chính](../../../../backend/app/main.py) và [kiểm thử](../../../../backend/tests/chatbot/test_retrieval_v2_wiring.py).
- CRM dùng cùng repository với retriever để đọc danh sách một lần khi khởi động, trước khi tạo AnalysisStage và agent. Chỉ xét chunk technical_docs đang hoạt động, công khai, đã duyệt. Chỉ thêm mã đã biết trong danh mục năng lực. Giữ danh sách tĩnh nếu truy vấn lỗi và ghi cảnh báo. Không phát sinh truy vấn danh sách theo từng tin nhắn. Model mới cần khởi động lại crm-api sau khi nạp và duyệt tài liệu.
- Đối chiếu DB và log dịch vụ thực tế xác nhận thêm 10iV, 6AH, 6AVE, F10T, F54 bên cạnh F86. API chính giữ cách nạp cũ. Demo giữ cách xử lý riêng. Không đổi quyền, HTTP, SSE, SQL, prompt hay ngưỡng truy xuất.

## Kết quả 20 cặp

| Trên cùng 20 câu | A trước | B sau |
|---|---:|---:|
| Trung bình tới chữ đầu | 2,404 s | 2,006 s |
| Trung bình tới hoàn tất | 2,741 s | 2,402 s |
| Trung vị tới hoàn tất | 2,924 s | 1,951 s |
| P90 tới hoàn tất | 3,272 s | 3,529 s |
| Phân tích trung bình | 1.425 ms | 840 ms |
| Thực thi truy vấn trung bình | 462 ms | 637 ms |
| Fast Path | 5/20 | 12/20 |
| Đạt / một phần / sai | 6 / 14 / 0 | 15 / 4 / 1 |
| Chi phí ước tính từ trace | 0,004276 USD | 0,004053 USD |

B nhanh hơn ở 14/20 cặp tới chữ đầu và 12/20 cặp tới hoàn tất. Trung bình giảm 16,5% và 12,4%. Bỏ lượt đầu, trung bình tới hoàn tất là 2,732 → 2,392 giây. P90 tăng 257 ms. Ca chậm nhất sau sửa là câu 15 về pin BAT của 6AVE, mất 5,431 giây. Có thêm 7 lượt đi theo luật khi kho kỹ thuật khả dụng. Mức giảm ở khâu phân tích bù cho thời gian truy vấn tăng. Chưa đủ mẫu để tách dao động nhà cung cấp và thay đổi do mã nguồn.

| 14 câu có mục kỹ thuật đối chiếu, ca 5–18 | A trước | B sau |
|---|---:|---:|
| Câu truy vấn kho kỹ thuật | 1/14 | 14/14 |
| Câu có chunk đích đưa vào prompt | 1/14 | 14/14 |
| Câu trích dẫn ít nhất một chunk đích | 1/14 | 14/14 |
| Câu trả lời đạt đầy đủ | 1/14 | 10/14 |
| Trung bình tới chữ đầu | 2,627 s | 2,170 s |
| Trung bình tới hoàn tất | 2,994 s | 2,619 s |

Ca 5 là đối chứng F86. Riêng 13 câu thuộc 5 model mới, số câu nhận chunk đích tăng 0 → 13. A có 11 câu chỉ tra catalogue và 2 câu không tra được. B nhận đúng mục mô phỏng F10T trang 62, trang tọa độ F54 trang 37 và sơ đồ tay quay vi sai F54 trang 16. Với sơ đồ, câu trả lời nêu giới hạn phần văn bản và không tự gán chân. Hai ca chuyển màn hình 10iV và 6AH trích đúng trang 52 và 44 của từng tài liệu.

## Chất lượng và kiểm tra ghép nhầm

- Chấm từng câu theo yêu cầu, mã thiết bị, điều kiện và tài liệu. Đạt khi có căn cứ cho phần trả lời hoặc hỏi lại đúng chỗ thiếu. Một phần khi nguồn còn thiếu, trả lời mâu thuẫn, thiếu điều kiện tiên quyết hoặc chưa xác nhận được yêu cầu cụ thể. Sai khi khẳng định điều kiện không có căn cứ mà không đính chính. Trợ lý chấm, chưa có chuyên gia QS kiểm độc lập.
- Câu 6 và 10 có đúng trang mô phỏng nhưng chưa đủ căn cứ để đảm bảo máy không chuyển động. Câu 14 và 15 lấy đúng tài liệu 6AVE nhưng câu trả lời nhắc 6AV hoặc mở đầu bằng việc phủ nhận có tài liệu. Không dùng các câu thử làm hướng dẫn vận hành.
- Câu 20 hỏi tính tuổi thọ dao **theo thời gian**. A mở đầu khẳng định rồi mới nói chưa rõ. B chỉ khẳng định tính năng chung và bỏ qua điều kiện, chấm sai. Hai bên cùng tra catalogue. Chưa thể quy lỗi này cho việc nạp danh sách kỹ thuật.
- Ở mỗi nhánh, nhân viên gửi hỏi chuyên gia và chuyên gia duyệt nội dung chỉnh cho F54. Hỏi lại nguyên văn và đổi cách hỏi trong phiên mới đều nhận bản chuyên gia v1, 2/2 mỗi nhánh. Không ghép bản đó sang câu trục chính. Câu 19 có nguồn chép từ USB vào máy, B phân biệt chiều ngược lại và không tự đảo quy trình. Tất cả thao tác duyệt nằm trong giao dịch thử đã rollback. Sau thử kho vẫn có 1 bản duyệt, 2 review và 0 khóa phụ, không còn review mang ID thử.

## Phương pháp và kiểm chứng

[40 lượt và điểm từng câu](turns.csv) được đo tuần tự theo nhánh, một lần mỗi câu, mỗi lượt chat trong phiên mới. Dùng BFF và CRM API riêng trên loopback DEV từ đúng image trước và sau deploy. Dùng GPT-6 Luna low và embedding thật, không chạy thêm chat ngoài 40 lượt. Chi phí theo trace là 0,00832887 USD, dành thêm 0,0001 USD cho embedding ngoài chat khi duyệt. Dưới ngưỡng 0,04 USD theo giá của dự án, chưa đối soát hóa đơn.

Đo từ POST qua BFF tới SSE delta có nội dung và done, không tính render hoặc mạng trình duyệt. P90 lấy hạng 18/20. 23 ID chunk đích cho 14 câu được chọn trước, kiểm lại trạng thái đã duyệt trên DEV. Cột target là tập ID chấp nhận theo câu. Cột chunks lấy từ snapshot có prompt_chars, cited đối chiếu ID nguồn có trong cả SSE và văn bản trả lời. Mỗi câu tính một lần khi giao với tập đích khác rỗng. Bộ thử tập trung vào lỗi kỹ thuật, không đại diện cho tỷ lệ sử dụng toàn hệ thống.

Chạy [check.py](check.py) từ Python để tính lại từ CSV không gọi dịch vụ. Backend đạt 1.910 test, bỏ qua 16, một cảnh báo Pydantic. Frontend đạt 159, build đạt. Lint còn 1.059 lỗi và 5 cảnh báo với log giống trước. Sau deploy cả 6 dịch vụ healthy, /workspace, /health, /widget/health và /qs-chat/widget.js trả 200, /demo trả 401 khi không gửi Basic Auth. Chưa đo giao diện ERP thật.
