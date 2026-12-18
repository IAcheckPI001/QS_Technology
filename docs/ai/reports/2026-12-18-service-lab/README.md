# Thử nghiệm CSKH P0.3–P0.5

Chỉ chạy local từ e4374ec. Dữ liệu và thông số trong các ví dụ là giả lập. Không dùng để tư vấn kỹ thuật.

## Phạm vi

- CRM_LAB_STYLE đổi prompt soạn tiếng Việt, giữ streaming, cảnh báo và cùng dữ liệu truy xuất. Vòng thử đầu bỏ sót nhãn duyệt, hỏi lại chiều truyền đã rõ, trích dẫn nhầm số dòng từ catalog. Đã chỉnh prompt rồi thử lại. Câu USB vẫn nhắc chiều ngược trước nhu cầu chính.
- CRM_LAB_SOCIAL kiểm toàn câu sau bảo mật. Nếu chưa chắc thì đi tiếp với chỉ thị phân biệt trợ lý, dịch vụ và sản phẩm. Câu trực tiếp dùng other.chitchat với nhãn nội bộ. Giữ phân quyền và luồng Agent.
- CRM_LAB_INDEPENDENT chỉ thử nhận diện câu có chủ đề rõ ràng, đủ model sau các lượt khép kín về thiết bị khác. Bỏ qua khi nhắc lại model cũ, gặp lựa chọn, câu hỏi mở hoặc ràng buộc chưa nhận diện. Chỉ cô lập đầu vào của bộ phân tích, giữ ngữ cảnh thật cho tra cứu và trả lời. Lịch sử chỉ gồm cửa sổ backend đã tải.
- Ba cờ mặc định tắt. Dùng hồ sơ CRM DEV giả, không bật C2 hay P0.1. Từ backend chạy Python của venv với -m pytest tests/chatbot/test_service_lab.py -q hoặc -m evals.service_lab để xuất prompt mẫu. Không gọi API dự án.
- Trung bình 8 cặp, hoàn tất A 3440 ms và B 2729 ms, chữ đầu A 2809 và B 2094 ms. Không suy ra mức cải thiện trên DEV. Cần kiểm định độc lập trên câu mới trước khi phát hành.

## Kiểm tra đường xử lý

50 ca tự động trong test_service_lab.py. Trong đó 9 ca giao tiếp trả lời và lưu lịch sử qua dịch vụ mô phỏng, 15 câu đối chứng không bị bộ nhận diện giao tiếp lấy nhầm. Thử riêng việc giữ câu nối tiếp “Còn F54?” ở P0.2 khi cùng bật cả ba cờ. Luồng nhận diện cũ vẫn có thể chạy trước P0.5.

Với 5 câu độc lập, kiểm từng kế hoạch thu được với phiên mới, so toàn bộ đối tượng Analysis và kiểm lịch sử không bị thay đổi. Có 9 ca cố ý gây nhầm và 7 ca chặn theo trạng thái hoặc quyền. Kiểm một nguồn duyệt giả vào prompt và giữ thứ tự streaming. Chưa đo tỷ lệ truy xuất bản duyệt trên dữ liệu thật.

Đo 40 lần sau một lượt khởi động trên máy cục bộ. Câu “Bạn có thể giúp gì?” có trung vị 0,96 ms tại service với kho lịch sử giả. Riêng bước phân tích “F54 có bao nhiêu trục?” sau 10 cặp hội thoại mẫu lặp về F86 có trung vị 4,46 ms. Hai phép đo không có lưu lượng mạng, DB thật hay model. Không dùng làm chỉ số tốc độ của widget.

## Đối chiếu văn phong

Cùng câu hỏi, task và đoạn nguồn giả trong từng cặp, không truyền lịch sử cho model soạn. Dùng GPT-6 Luna low qua usage tài khoản. A là prompt hiện hành, B là prompt sau khi chỉnh. Dùng lại A từ vòng 2, B từ vòng 3 và hai câu danh mục chạy lại sau khi tách chỉ thị trích dẫn. Đã kiểm đầu vào khớp với bản cuối. Đây là tập phát triển, không có chấm mù hay lượt độc lập để ước lượng tỷ lệ đúng. Đã chuẩn hóa dấu chấm câu trong bản đọc. Đơn vị ms là thời gian gọi model qua công cụ thử, không tính truy xuất, mạng widget hay ghi lịch sử.

### 1. F54 có bao nhiêu trục?

**A** · chữ đầu 2229 ms · xong 2847 ms

Phản hồi đã xác nhận: F54 có 4 trục. [S1]

**B** · chữ đầu 4070 ms · xong 4482 ms

Theo phản hồi đã xác nhận, F54 có 4 trục. [S1]

### 2. F54 có hỗ trợ cảm ứng khi đeo găng tay không?

**A** · chữ đầu 2167 ms · xong 2788 ms

Tài liệu xác nhận F54 có màn hình cảm ứng, nhưng chưa đề cập khả năng sử dụng khi đeo găng tay. [S1]

**B** · chữ đầu 1816 ms · xong 2556 ms

F54 có màn hình cảm ứng, nhưng em chưa xác nhận được màn hình có hỗ trợ thao tác khi đeo găng tay hay không. [S1]

### 3. F54 kích thước tổng thể là bao nhiêu?

**A** · chữ đầu 2127 ms · xong 2969 ms

F54 rộng 210 mm. chiều cao thay đổi tùy phiên bản. Tài liệu hiện có chưa nêu kích thước còn lại để xác định kích thước tổng thể đầy đủ. [S1]

**B** · chữ đầu 1955 ms · xong 2629 ms

F54 rộng 210 mm. chiều cao tùy phiên bản. Em chưa xác nhận được kích thước tổng thể đầy đủ từ thông tin này. [S1]

### 4. F54 có dùng được RTCP không?

**A** · chữ đầu 5274 ms · xong 5959 ms

Hiện chưa tìm thấy thông tin phù hợp trong tài liệu về việc F54 có hỗ trợ RTCP hay không. Vui lòng kết nối nhân viên kỹ thuật để xác nhận.

**B** · chữ đầu 1701 ms · xong 2413 ms

Em chưa tìm thấy thông tin xác nhận F54 có dùng được RTCP hay không. Anh/chị vui lòng liên hệ kỹ thuật QS để kiểm tra theo cấu hình máy cụ thể.

### 5. Cách chép tệp từ USB vào bộ nhớ máy F54?

**A** · chữ đầu 2640 ms · xong 3075 ms

Tài liệu chỉ xác nhận F54 cho phép sao lưu tệp từ bộ nhớ máy ra USB. chưa xác nhận cách chép theo chiều từ USB vào bộ nhớ máy.

**B** · chữ đầu 1744 ms · xong 2600 ms

F54 được xác nhận có thể sao lưu tệp từ bộ nhớ máy ra USB. em chưa xác nhận được cách chép theo chiều anh/chị hỏi, từ USB vào bộ nhớ máy. [S1]

### 6. F54 có cảm ứng đa điểm không?

**A** · chữ đầu 2828 ms · xong 3204 ms

F54 chỉ hỗ trợ cảm ứng đa điểm khi có tùy chọn M. [S1]

**B** · chữ đầu 1539 ms · xong 1938 ms

F54 hỗ trợ cảm ứng đa điểm chỉ khi có tùy chọn M. [S1]

### 7. Bên mình có những dòng bộ điều khiển nào?

**A** · chữ đầu 2568 ms · xong 3442 ms

Bên mình có 7 dòng bộ điều khiển CNC: F54, F86, F10T, Astro 10S, Astro 6AH, Astro 6AV và Astro 10i.

**B** · chữ đầu 2463 ms · xong 3529 ms

Bên mình có 7 dòng bộ điều khiển:

1. F54
2. F86
3. F10T
4. Astro 10S
5. Astro 6AH
6. Astro 6AV
7. Astro 10i

### 8. Có bao nhiêu dòng bộ điều khiển?

**A** · chữ đầu 2642 ms · xong 3236 ms

QS Technology có 7 dòng bộ điều khiển: F54, F86, F10T, Astro 10S, Astro 6AH, Astro 6AV và Astro 10i.

**B** · chữ đầu 1468 ms · xong 1684 ms

QS có 7 dòng bộ điều khiển.
