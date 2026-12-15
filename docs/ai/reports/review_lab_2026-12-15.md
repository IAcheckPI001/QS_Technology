# Thử học và truy xuất trên PostgreSQL tạm

## Cách chạy

Giữ Workspace dev và backend thường chạy như cũ. Mở Docker Desktop. Trong PowerShell mới
từ gốc dự án, chạy lệnh sau và giữ cửa sổ mở đến hết lần thử.

```powershell
Set-Location backend
.\venv\Scripts\python.exe -m scripts.review_lab
```

Chờ Uvicorn báo sẵn sàng trên `127.0.0.1:8791`. Cần image `pgvector/pgvector:pg16`
đã có trên máy, Ollama có model `qwen3:1.7b` và cấu hình OpenAI của backend hỗ trợ vector 1536 chiều.
Script mở Ollama trên loopback nếu cần. Có thể chọn model đã cài bằng `QS_LAB_OLLAMA_MODEL`.
Chat và embedding dùng API có tính phí. Đợi kiểm tra riêng tư khi bấm duyệt, lần đầu model
có thể mất thời gian nạp. Không dùng thông tin khách hàng thật.

1. Mở http://localhost:5173/conversations với tài khoản được thử luồng. Mở widget, chọn
   **CRM – Nhân viên** và bật **Học với PostgreSQL tạm** trước khi hỏi. Chờ hiện Đã kết nối.
2. Hỏi **F86 có bao nhiêu trục?** Dữ liệu mặc định chỉ có một đoạn mẫu F86. Chọn Sửa,
   nhập câu đầy đủ rồi gửi duyệt. Có thể nhắn thêm ngay khi đang chờ. Xác nhận trực tiếp
   bỏ qua bước chuyên gia.
3. Chuyển sang **CRM – Chuyên gia**, kiểm tra nội dung, chọn Duyệt hoặc Từ chối trên thẻ yêu cầu.
   Ô chat riêng của chuyên gia vẫn đi qua D-016, có thể gọi CRM. Không cần gửi tin ở ô này.
4. Quay lại **CRM – Nhân viên**, chờ chỉ báo đã có vector. Bấm **Phiên mới** để tránh dùng lịch sử.
   Hỏi **Số trục của F86 là bao nhiêu?** hoặc **F86 hỗ trợ mấy trục?**
5. Xem nhãn nguồn bên dưới đáp án. Cosine cho biết tìm gần theo vector. Trùng câu chuẩn hóa
   nghĩa là backend đã quy về cùng khóa. Nếu không có nguồn duyệt trong prompt, widget báo rõ.
   Hãy thử thêm **Hướng dẫn cấu hình F86** hoặc đổi sang F54 để kiểm tra trường hợp khác ý.

Tải lại trang trong cùng tab và tài khoản vẫn lấy được danh sách duyệt. Nút Phiên mới xóa
ngữ cảnh chat trên màn hình và giữ kho học. Tab mới độc lập có thể dùng mã khác. Ctrl+C
ở terminal của kho thử sẽ dừng và xóa container cùng dữ liệu. Dừng cưỡng bức có thể để
lại container. Không mở cổng 8791 qua proxy công khai.

## Phạm vi

- Database được tạo bằng Docker trên cổng ngẫu nhiên ở loopback, dùng mật khẩu ngẫu nhiên.
  Không nhận URL DB từ người dùng. Các factory của chat, lịch sử, lease, review và retriever
  đều trỏ về container. Trong tiến trình này URL DB mặc định bị thay bằng địa chỉ vô hiệu.
- Server thử chỉ nhận origin Vite localhost cổng 5173 và định danh kho bằng mã UUID ngẫu nhiên
  trong sessionStorage. Hai vai trong cùng widget có thể tự duyệt. Đây là cách ly dữ liệu thử,
  không xác thực nhân viên thật. Không dùng key CRM, không chạy worker gửi tin ra ngoài.
- Script chạy worker tạo vector cho câu hỏi mới theo đợt, sử dụng hàng đợi của D-019.
  Mỗi 2 giây kiểm tra công việc. Giới hạn 8 lần thử. Widget đọc tối đa 100 phản hồi,
  ưu tiên yêu cầu đang chờ, kiểm lại khi đang tạo vector. Số lượt duyệt có thể cao hơn
  số vector do một câu có thể được xác nhận nhiều lần.
- Chỉ so sánh khi có một câu truy xuất, đúng tenant, domain, model, quyền và điều kiện kỹ thuật.
  Nếu nhiều câu đã duyệt cùng đủ điều kiện ở một lần tìm gần, hệ thống không chọn ngẫu nhiên.
  Ngưỡng thử mặc định 0,78 (`QS_LAB_SIMILARITY`), tách khỏi 0,95 của backend thường.
  Thời gian chờ phân tích ở kho thử là 30 giây. Việc đưa nguồn vào prompt không bảo đảm
  model sử dụng đúng mọi chi tiết.
- Tùy chọn `--catalog` chỉ dùng khi có quyền gửi nội dung catalog tới OpenAI. Nó nạp
  bản sao các đoạn public đang hoạt động từ `qs_catalog/curated-b3`, giả lập trạng thái
  approved trên bản sao và embedding lại khi khởi động. Không sửa bản gốc. Mặc định không
  đọc file này. Không có tài liệu lắp đặt hoặc vận hành đầy đủ trong kho tạm.

## Kết quả kiểm thử ngày 15/12/2026

Gọi router bằng HTTPX ASGI, PostgreSQL 16 và pgvector trong Docker, OpenAI của backend
và Ollama qwen3:1.7b ở máy cục bộ. Dữ liệu đầu vào là một đoạn mẫu F86, không gửi catalog.
Hỏi **F86 có bao nhiêu trục?** nhận câu “F86 điều khiển 6 trục.”. Nhân viên đề xuất
“Bộ điều khiển QS F86 điều khiển tối đa 6 trục.”, chuyên gia duyệt, nhận phiên bản 1.
Gọi worker embedding một đợt, một đầu vào. Mỗi câu kế tiếp mở phiên chat riêng.

| Câu mới | Nguồn thực tế trong prompt | Phản hồi |
|---|---|---|
| Số trục của F86 là bao nhiêu? | Chuẩn hóa trùng khóa câu đầu, v1 | QS F86 điều khiển tối đa 6 trục. |
| F86 hỗ trợ mấy trục? | Vector câu chuẩn hóa “F86 hỗ trợ tối đa bao nhiêu trục?” khớp v1 ở cosine 0,919, đoạn mẫu 0,6624 | F86 điều khiển tối đa 6 trục. |

Đo riêng embedding năm câu gốc bằng text-embedding-3-small. Cosine so với câu đầu lần lượt
là 0,831 và 0,871 cho hai câu trên, 0,638 cho câu cấu hình, 0,948 cho “F86 hỗ trợ bao nhiêu trục?”.
Đây là độ tương đồng trước chuẩn hóa, không phải xác suất trả lời đúng. Không dùng bộ nhỏ này
để chốt ngưỡng production. Một lần gọi bị timeout ở bước phân tích với mốc mặc định 8 giây.
Lần kiểm lại với 30 giây riêng trong kho thử đã đạt. UI và vòng chạy tự động của worker cần
phân biệt với lượt đo này. UI được kiểm riêng bằng Vitest và phản hồi HTTP mô phỏng.
