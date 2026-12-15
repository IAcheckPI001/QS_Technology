# Kiểm thử vòng duyệt CRM ngày 2026-12-15

Bản làm việc cục bộ trên `feature/deploy_ai_service`. Tính năng mặc định tắt, chưa triển khai lên
Supabase hoặc CRM. [Thiết kế](../flows/learning/README.md) · [API thử nghiệm](../api_guidelines.md).

## Cách tái hiện

Chạy từ `backend` trên máy có Docker và image `pgvector/pgvector:pg16`. Bài kiểm tạo container
mới, chỉ mở cổng loopback, dùng mật khẩu tạm, áp SQL CRM hai lần rồi dừng container. Không nhận
URL database ngoài. Bỏ biến `QS_REVIEW_BENCH` nếu chỉ cần kiểm đúng sai.

```powershell
$env:QS_REVIEW_DOCKER = '1'
$env:QS_REVIEW_BENCH = '1'
.\venv\Scripts\python.exe -m pytest -q -s tests/learning_ai/test_crm_review_postgres.py
```

Bài kiểm dùng PostgreSQL và pgvector thật, service chat, API FastAPI, kiểm service key, privacy
pipeline, truy xuất, worker và kho dữ liệu của dự án. Provider sinh câu trả lời, Ollama,
embedding, lookup service key và HTTP CRM được thay bằng dữ liệu kiểm thử có kiểm soát.
React và BFF được kiểm riêng. Không gửi yêu cầu tới người nhận thật.

## Kịch bản và kết quả

| Tình huống | Quan sát |
|---|---|
| Nhân viên bấm Xác nhận | Xuất bản trực tiếp. Không phát yêu cầu đi CRM. |
| Hỏi rồi nhắn tiếp trong cùng phiên | Ghi được lượt kế trong lúc pending. Kết quả về đúng mã lượt đầu. |
| Hai kết quả về ngược thứ tự trên widget | Câu thứ hai hiển thị bản chuyên gia sửa. Widget chỉ kiểm tiếp câu thứ nhất và dừng khi nhận từ chối. |
| Hai tab, bấm 8 lần cùng yêu cầu | Một phản hồi. Thay hành động trên lượt đã phản hồi trả 409. |
| 5 worker cùng gửi, có 2 yêu cầu | Hai request_id khác nhau. user_id là người duyệt, model là AI. |
| CRM trả 503 rồi nhận lại yêu cầu | Giữ trạng thái chờ. Không gửi lại trước hạn. Lần thử tiếp theo dùng cùng mã để CRM khử trùng. |
| 6 callback giống nhau, callback khác đến muộn | Một phiên bản, không ghi đè bằng quyết định khác. |
| Hai sửa đổi từ cùng phiên bản | Một bản mới, một conflict. Sửa từ câu diễn đạt khác có một nguồn duyệt dùng lại cùng ID. |
| Nguồn bị thu hồi giữa hai lần đọc | Bỏ chunk. Cha không có quyền đọc thì chỉ dùng con còn hợp lệ. |
| Thay tài liệu và duyệt lại | Bản cũ mất hiệu lực. Câu hỏi quay về tài liệu mới. Duyệt trên nguồn mới tạo phiên bản tiếp. |
| Sai chủ phiên, tenant, người duyệt, hoặc thiếu xác thực | Không lấy được kết quả của người khác. Key callback không được dùng để chat. |
| PII theo regex, không có pipeline riêng tư | Từ chối trước ghi, tương ứng 422 và 503. |
| Cùng vector nhưng khác mã, số, phủ định | Loại kiến thức gần vector. Luật chỉ bao phủ các điều kiện có trong test. |
| 1.000 revision cấu trúc với một lần đổi nội dung | Fake embedder nhận 1.000 văn bản trước sửa, 2 sau sửa. Đây là phép đếm đầu vào của indexer, không phải chi phí dịch vụ thật. |

## Độ trễ và dung lượng cục bộ

500 chunk tài liệu tổng hợp cộng một chunk thử luồng chat. Thêm lần lượt 100, 1.000 và 5.000
dòng vào bảng câu đã duyệt. Các hàng thử nghiệp vụ vẫn tồn tại. Mỗi nhánh chạy 33 lượt,
bỏ 3 lượt đầu, tính trung vị và p95 trên 30 lượt còn lại. Mỗi ô là **p50 / p95, đơn vị ms**.
Dung lượng tính bằng `pg_total_relation_size` cho bảng tìm kiếm, gồm index, không gồm lịch sử.

| Số dòng thêm | Chỉ tài liệu | Tìm kết hợp | Trùng khóa | Bảng tìm kiếm |
|---:|---:|---:|---:|---:|
| 100 | 13,35 / 15,83 | 19,41 / 23,54 | 7,95 / 28,19 | 1.843.200 byte |
| 1.000 | 13,77 / 17,13 | 15,75 / 49,70 | 8,70 / 12,08 | 16.982.016 byte |
| 5.000 | 13,14 / 35,80 | 18,21 / 36,65 | 11,32 / 15,09 | 84.361.216 byte |

Đây là lần chạy sau khi giới hạn 8 ứng viên trước kiểm tra nguồn. Ở 5.000 dòng, các lần đo
trong lúc phát triển cho trung vị kết hợp 13,11–18,21 ms. Chênh lệch nhỏ giữa các phiên bản
chưa đủ chứng minh phương án nào nhanh hơn. Dữ liệu ngắn, vector có cấu trúc nhân tạo, một
máy và số mẫu nhỏ. Phép đo gồm retriever và DB, chưa gồm CRM xác minh token, mạng WAN, chi phí
model, privacy, nhiều người dùng đồng thời hay tranh chấp tài nguyên với tác vụ khác.
Mỗi xác nhận vẫn thêm metadata trong bảng phản hồi. Kho vector tăng theo số câu độc lập.
Không ngoại suy SLA hoặc giá tiền theo số đo này.

## Độ đúng

Chấm lại 36 kết quả lưu sẵn của run `20261215-115423-gold-gen-current` theo
`backend/evals/retrieval_cases/gold_v1.yaml`. Sau sửa bộ so khớp khoảng điện áp ở G112/G113,
fact recall trung bình của 18 câu real đổi từ 0,537 thành 0,583 và 18 câu oracle từ 0,926
thành 0,972. Câu trả lời vẫn giữ nguyên. Chỉ thay cách đo. Chỉ số context mới đếm nguồn cha
một lần, chấp nhận nhãn ở cha hoặc ở con đã chọn. Thứ hạng ứng viên vẫn chấm theo chunk khớp.

Chưa có bằng chứng mô hình trả lời tốt hơn trên câu hỏi thực tế. Cần chạy đối chứng cùng bộ
câu có nhãn, đặc biệt khác mã gần giống, model, phạm vi hiệu lực, ngoại lệ và phủ định. Theo dõi
tỷ lệ dùng sai bản, tỷ lệ chuyên gia sửa lại, p95 thời gian tới chữ đầu, dung lượng, số lần
embedding và chi phí privacy. Mốc 0,95 là giá trị thử. Trước khi mở thật cần xác nhận contract
danh tính, gửi và callback, cơ chế khử trùng của CRM và phân quyền tài khoản DB trên staging.
