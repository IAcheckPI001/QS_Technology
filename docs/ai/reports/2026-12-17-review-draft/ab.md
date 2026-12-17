# D-022 · Kiểm tra trước triển khai, 17/12/2026

**Giữ cờ tắt trên DEV.** Vòng sửa và duyệt đạt mục tiêu trên bộ mẫu. Khi kho lớn, tìm kiếm gần đúng bỏ sót bản đã duyệt. Chưa áp SQL lên máy chủ, chưa ghi vào kho đang dùng. [Thiết kế và mock](README.md) · [Thử nghiệm ban đầu và ảnh widget](lab.md).

## Phạm vi

A là mã nháp cục bộ trước bước siết kiểm tra, gồm thay đổi chưa commit trên nền `0aa6b9a`. B dùng bộ kiểm thông số chung cho biên tập và D-020, kiểm bước đã sửa ở vòng trước, so cùng nội dung khi chuyên gia lưu và khôi phục đúng nội dung theo phiên bản. Mã xác nhận vẫn gắn với toàn văn chính xác. Thay đổi D-020 cũng tác động đến cách phân loại mâu thuẫn khi tắt nháp. Ví dụ thay 30 giờ bằng 30 phút sẽ chuyển chuyên gia nếu đụng bản nhân viên đã duyệt.

Cùng câu mẫu, model và cấu hình. Hai lần gọi độc lập, có biến động mạng và đầu ra. Các kho nằm trong Docker riêng, chỉ dùng dữ liệu mẫu. Không đổi Fast Path, prompt trả lời khách, thuật toán xếp hạng hay ngưỡng tương đồng. Đây là 145 tình huống gồm 15 lượt model, 60 đối chứng luật, 20 điểm kiểm giao dịch và 50 truy vấn. Các điểm trong cùng chuỗi có phụ thuộc lẫn nhau.

| Nhóm | A | B |
|---|---:|---:|
| Thêm câu, bỏ câu và sửa toàn văn qua OpenAI trên 5 chủ đề | 12/15 | 15/15 |
| Phát hiện đổi thông số, đơn vị, dấu, giới hạn hoặc mã | 10/20 | 20/20 |
| Phát hiện mất thao tác hoặc sai chỉ thị qua nhiều vòng | 8/15 | 15/15 |
| Phát hiện sai phủ định và cảnh báo | 3/10 | 10/10 |
| Phát hiện đổi model, chức năng, trục hoặc chiều | 9/15 | 15/15 |
| Quyền và vòng đời duyệt | 10/10 | 10/10 |
| Lỗi và cạnh tranh | 10/10 | 10/10 |
| Tìm lại ở 100 hàng, nguyên văn / diễn đạt lại / tránh ghép nhầm | 10/10 · 20/20 · 20/20 | 10/10 · 20/20 · 20/20 |

Bộ luật dùng các câu đầu ra sai có chủ đích. Với model, kiểm từ khóa chủ đề, ý bổ sung, trạng thái câu cần xóa và phản hồi API. A bỏ câu mẫu quá sớm ở hai lượt và bị 422 ở một lượt. B giữ đúng ý theo phép kiểm, vẫn có thể diễn đạt lặp như câu vệ sinh quạt. 15 mẫu chưa đủ chứng minh độ chính xác 98% ngoài thực tế. Nhân viên phải đọc lại trước khi xác nhận.

Các điểm kiểm trong `test_review_drafts.py::test_lifecycle` dùng editor xác định và PostgreSQL thật. Nhóm vai gồm quyền nhân viên, chặn gửi thẳng, chủ lượt, xác nhận v1, tách tenant, tách model, chuyên gia v2, yêu cầu chờ, từ chối, duyệt v3. Nhóm lỗi gồm rỗng, thông tin riêng, timeout, làm rõ, sai digest, hủy, hết hạn, kết quả trả muộn, bấm đôi và rút nguồn. B kiểm thêm trạng thái sau tải lại, thử lại sau nâng phiên bản và khác biệt trình bày ở ba đường duyệt. Kiểm riêng quyền SQL của anon và authenticated và việc chặn truy cập bảng public khi thiếu bảng DEV.

## Tốc độ và chi phí

| Bước qua API cục bộ | Trung vị A → B | p90 A → B | Trung bình A → B |
|---|---:|---:|---:|
| Soạn nháp, gồm bước kiểm và mạng, 15 lượt mỗi bản | 1.212 → 1.322 ms | 4.197 → 2.162 ms | 2.045 → 1.454 ms |
| Xác nhận thành công, 4 lượt A và 5 lượt B | 58 → 66 ms | 75 → 142 ms | 60 → 78 ms |

Trung vị soạn tăng khoảng 9%, trong khi đuôi chậm và trung bình giảm. Mẫu ít, A chạy trước B. Chưa thể kết luận model nhanh hơn. Chi phí theo bảng giá dự án cho hai lượt benchmark sửa là 0,002446 USD, gồm 30 lần gpt-6-luna và 10 lần embedding. Ba lô embedding 50 câu của phép đo quy mô và chẩn đoán thêm 0,0000474 USD. Không gồm Playwright chưa gắn sổ usage, chưa đối chiếu hóa đơn.

Chromium chạy hai lần đến v3 qua widget, BFF, API, OpenAI và PostgreSQL. Chế độ source-probe đọc nguyên văn nguồn, không chấm chất lượng văn phong chat. Khi chạy riêng, 6 lượt soạn mất 2.433, 1.243, 1.064, 1.261, 1.293 và 1.304 ms. Bốn lần xác nhận mất 94, 81, 148 và 96 ms. Trung vị 1.277 và 95 ms, đạt ngưỡng 2.500 và 500 ms. Khi máy chạy kiểm thử khác đồng thời, có lượt soạn 4.443 ms và xác nhận 604 ms.

40 cặp chat xen kẽ sau làm nóng, provider và embedding giả lập, phiên mới, cùng câu F86 và cùng câu trả lời. Tắt → bật cờ trên B có trung vị 35,90 → 36,23 ms (+0,92%, dưới 5%), p90 40,82 → 41,20 ms. Số đo chỉ phản ánh chi phí xử lý cục bộ đến sự kiện done, không đại diện thời gian mạng hoặc model chat trên DEV.

## Truy xuất và giới hạn quy mô

10 mẫu được đưa qua đường soạn, kiểm không truy xuất được trước khi xác nhận, sau đó mới ghi. Mỗi câu có hai cách nói khác, một câu đổi điều kiện và một câu đổi model. Dùng text-embedding-3-small thật, tái sử dụng vector trong mỗi kho. Hàng bổ sung có vector tổng hợp chỉ dùng ba chiều đầu trong 1.536 chiều, cùng tenant, model và domain. Đây là phép thử bất lợi cho tìm gần đúng. Phân bố và độ phân cụm của kho thật có thể khác xa.

| Tổng hàng | Tìm đúng khi diễn đạt lại A → B | Trung vị truy xuất nhóm này A → B | Dung lượng B gồm chỉ mục |
|---:|---:|---:|---:|
| 100 | 20 → 20/20 | 111 → 216 ms | 1,7 MiB |
| 1.000 | 20 → 4/20 | 18 → 22 ms | 16,2 MiB |
| 10.000 | 17 → 4/20 | 44 → 20 ms | 160,8 MiB |
| 50.000 | 2 → 4/20 | 92 → 34 ms | 803,3 MiB |

Hai bản đều đạt 10/10 nguyên văn và 0/20 ghép nhầm ở từng mốc. Truy vấn bỏ sót cũng có thể rất nhanh. Mỗi kho dựng HNSW độc lập, kết quả khác nhau giữa các lần dựng. Không quy chênh lệch cho thay đổi biên tập.

Đo lại B ở 10.000 hàng, cả 16 câu bị bỏ sót đều không có đáp án đúng trong 8 ứng viên gần nhất. Cùng vector, điều kiện và bảng, khi buộc sắp xếp theo khoảng cách chính xác bằng cách cộng 0 vào biểu thức sắp xếp, cả 16 có đáp án đúng đứng đầu. Chưa đạt ngưỡng 18/20. Bước tiếp theo là đo lại trên nhiều phân bố vector đại diện, so sánh chi phí tìm chính xác và tăng phạm vi duyệt HNSW trong lab. Giữ kiểm tra model và điều kiện trước khi xét bật DEV.

## Chạy lại bản B

Từ backend, dùng venv hiện có và Docker với pgvector/pgvector:pg16. Các lệnh có `--openai` dùng khóa dự án và phát sinh phí. Xem [hướng dẫn Chromium](lab.md). Bản A chỉ được chụp cục bộ, không phải commit có thể checkout.

```powershell
$env:QS_REVIEW_DOCKER='1'
.\venv\Scripts\python.exe -m pytest tests -q
.\venv\Scripts\python.exe -m scripts.draft_benchmark
.\venv\Scripts\python.exe -m scripts.draft_benchmark --openai edits
.\venv\Scripts\python.exe -m scripts.draft_benchmark --openai scale
.\venv\Scripts\python.exe -m scripts.draft_benchmark --openai diagnose
```

Backend đạt 1.985, bỏ qua 16, có cảnh báo Pydantic sẵn ở test_flow_tests.py. Frontend và BFF đạt, build ứng dụng và widget thành công. Lint toàn kho còn 1.059 lỗi và 5 cảnh báo, trùng SHA-256 log mốc trước khi sửa. Dữ liệu thử, bản sao mã nguồn A, vector và log tạm nằm ngoài Git.
