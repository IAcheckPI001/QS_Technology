# Chọn model cho chatbot QS theo 32 tình huống khách hàng

**17/12/2026 · Đề xuất thử GPT‑6.2 Sol ở mức low nếu chỉ chọn một model.** Model này cho 24/32 câu trả lời trọn điểm trên cùng tài liệu, 1 câu 0 điểm. GPT‑6 Luna nhanh nhất, phù hợp để đo tiếp ở bước phân tích nếu có kiểm tra định tuyến. Không tự đổi model trên DEV.

[Mở 32 ca so sánh từng câu](compare.html) · [Đề và tiêu chí gốc](questions.psv) · [Cách đo](method.md) · [96 cặp kết quả](results.csv) · [Tổng hợp](summary.csv) · [Bản kê nguồn](sources.csv)

## Chọn ứng viên và phạm vi

Từ danh sách model thực sự gọi được bằng tài khoản Codex, chọn hai thế hệ Luna cho tác vụ ngắn, Sol 6.2 để kiểm tra lợi ích của model đa dụng khi tư vấn cần nhiều điều kiện. Dùng mức low cho cả ba, không dùng dòng Astra. Mỗi model có 32 lượt phân tích và 32 lượt trả lời. Đã có đầu ra cho cả 192 lượt. Mỗi model thấy cùng đề, cùng ngữ cảnh và cùng nguồn ở bước sinh.

Đây là phép đo từng bước qua Codex. Không gọi API trả phí của ứng dụng. Phiên bản tại máy là P1.1 trên nền `1a4ffec`. Đã dùng prompt phân tích v2 và prompt trả lời baseline của dự án. Không đo qua widget và không dùng kết quả tìm kiếm tự động. Không thể suy ra SLA, chi phí API hay quyền truy cập model của API DEV từ hạn mức Codex.

## Kết quả chất lượng

| Model | Giữ ý /64 | Đúng nhóm chính và mã /32 | Trả lời /64 | Trọn điểm | Một phần | 0 điểm |
|---|---:|---:|---:|---:|---:|---:|
| GPT‑5.6 Luna | 59 | 30 | 33 | 9 | 15 | 8 |
| GPT‑6 Luna | 61 | 26 | 37 | 9 | 19 | 4 |
| GPT‑6.2 Sol | 64 | 29 | 55 | 24 | 7 | 1 |

Tất cả giữ đúng tập mã máy sau chuẩn hóa ở 32/32 ca. Điểm giữ ý phản ánh cách viết lại yêu cầu chứ không bảo đảm đúng nhóm hoặc đủ dữ liệu. Sol giữ ý tốt nhưng sai nhóm ở B08, K03 và K08. GPT‑6 Luna gán nhầm tiếng Tây Ban Nha cho S02. Đầu vào sinh câu luôn cố định tiếng Việt nên lỗi ngôn ngữ này không bị tính lần hai. Tất cả mã nguồn được trích đều tồn tại trong tập cấp cho lượt tương ứng. Vẫn có lỗi suy diễn sai nội dung.

| Điểm trả lời theo vai, mỗi dòng tối đa 16 | 5.6 Luna | 6 Luna | 6.2 Sol |
|---|---:|---:|---:|
| Mới mua, cài đặt và sử dụng | 9 | 9 | 11 |
| Lựa chọn và mua hàng | 5 | 7 | 16 |
| Triệu chứng và sự cố | 7 | 9 | 12 |
| Kỹ thuật tra cứu | 12 | 12 | 16 |
| Riêng 8 câu có bối cảnh, đã nằm trong các nhóm trên | 8 | 7 | 14 |

So từng câu, Sol cao điểm hơn GPT‑6 Luna ở 16 ca, hòa 16 và thấp hơn 0. Chênh lệch trung bình +0,56 điểm trên thang 0–2 với khoảng bootstrap 95% từ +0,34 đến +0,78. So với 5.6 Luna, Sol cao hơn 18 ca, hòa 14. Chênh lệch giữa hai Luna chưa rõ trên mẫu này. Một lượt mỗi câu, một người chấm AI và 8 tình huống mỗi nhóm chưa đại diện toàn bộ lưu lượng khách hàng.

## Thời gian theo giây

| Model | Phân tích P50 / P90 | Sinh đến chữ đầu P50 / P90 | Sinh xong P50 / P90 | Hai bước tới chữ đầu P50 | Hai bước hoàn tất P50 / P90 |
|---|---:|---:|---:|---:|---:|
| GPT‑5.6 Luna | 6,09 / 7,79 | 2,83 / 4,31 | 4,69 / 6,51 | 9,35 | 10,98 / 13,30 |
| GPT‑6 Luna | 4,32 / 5,94 | 2,23 / 2,71 | 3,71 / 5,38 | 6,65 | 8,12 / 10,44 |
| GPT‑6.2 Sol | 6,16 / 7,48 | 2,48 / 3,24 | 4,65 / 5,86 | 8,80 | 10,85 / 12,99 |

P50 là trung vị. P90 là mốc mà ít nhất 90% lượt đo đã hoàn thành. Tổng hai bước tính theo từng câu rồi lấy phân vị, chưa gồm tìm kiếm hoặc độ trễ của ứng dụng. GPT‑6 Luna nhanh hơn Sol ở 31/32 cặp tổng thời gian. Khoảng cách trung vị tổng là 2,73 giây. Riêng bước sinh, chênh lệch trung vị đến chữ đầu khoảng 0,24 giây. Vì vậy nếu cần tối ưu tốc độ, ưu tiên kiểm bước phân tích trước khi đổi model trả lời.

| Tổng usage 64 lượt/model | Token vào | Trong đó đã cache | Token ra | Trong đó suy luận |
|---|---:|---:|---:|---:|
| GPT‑5.6 Luna | 652.251 | 188.288 | 10.603 | 3.034 |
| GPT‑6 Luna | 741.569 | 320.768 | 6.728 | 0 |
| GPT‑6.2 Sol | 748.897 | 404.352 | 9.495 | 153 |

Cộng 2.169.543 token đo qua Codex, gồm phần nền và phần đã cache. Không cộng thêm cột suy luận hoặc cache. Không tính ba lượt chào khởi động, công việc chấm và viết báo cáo. Mức dùng chung tài khoản quan sát trước và ngay sau đo tăng từ 2% lên 22% trong cửa sổ 5 giờ và 4% lên 7% trong cửa sổ tuần. Không quy toàn bộ mức tăng cho benchmark.

## Những trường hợp quyết định lựa chọn

- **S04, sự cố khởi động lại.** Cả ba đưa hướng dẫn tiếp tục từ điểm dừng khi chưa có căn cứ khôi phục sau khởi động lại. Cả ba nhận 0. Với S05, cả ba mẫu sinh đều phản đối chạy tiếp nhưng kế hoạch phân tích ra `clarify`. Cần ưu tiên cảnh báo trước hỏi mã máy và kiểm lại trên đường chạy thật.
- **B01, B08, K03.** GPT‑6 Luna bỏ qua nhu cầu nâng cấp mâm xoay vì xếp ngoài phạm vi. Cả ba chưa định tuyến đúng câu dùng chung bộ cho hai loại máy và câu tra bù mòn X. B08 và K03 của Sol đạt điểm sinh tốt khi được cấp đúng đoạn. Đó là lợi ích của tách hai bước khi chẩn đoán lỗi.
- **K06.** Cả hai Luna tự chọn địa chỉ cụ thể cho X từ bảng chỉ cho dải tham số. Sol phân biệt xung lệnh với encoder và giữ giới hạn của nguồn.
- **M07.** Khi máy nhận ổ mà không thấy tệp, việc lặp lại thao tác sao chép không giải quyết được lỗi. Không model nào đạt trọn điểm. Bổ sung dữ liệu về bộ lọc tệp, phiên bản máy và tình huống nhận USB.
- **B06.** Câu trả lời mô phỏng chuyển bán hàng. Không có phiếu nào được gửi trong lần đo này.

## Lộ trình đề xuất

1. Trước thử khách, thêm quy tắc cho tình huống rủi ro và kiểm chứng phạm vi nguồn. Tách khởi động lại bất thường khỏi tạm dừng thông thường. Không tự suy ra chân hoặc địa chỉ cụ thể từ một dải. Đưa các ca S04, S05, S06 và K06 vào kiểm thử hồi quy và nhờ kỹ thuật viên duyệt.
2. Kiểm khả năng dùng model bằng API dự án, đo trên DEV qua BFF với cùng truy xuất và cùng tình trạng cache. So Sol low cả hai bước với Luna 6 low phân tích và Sol low trả lời. Cộng thời gian theo cặp cho cấu hình ghép chỉ cho ước tính 6,94 giây tới chữ đầu, 9,41 giây hoàn tất. Chưa chạy cấu hình ghép nối tiếp, chưa có điểm chất lượng cho nó. Giữ phân tích bằng Sol nếu Luna tiếp tục bỏ sót câu trong phạm vi.
3. Đo chất lượng bằng bộ mới do nhân viên hỗ trợ biên soạn độc lập, ẩn danh và giữ riêng. Bổ sung tình huống thiếu mã, sửa ý và nhiều thiết bị. Đo ít nhất ba vòng đảo thứ tự, thời gian từ gửi đến chữ đầu trên màn hình, tỷ lệ nguồn hỗ trợ từng khẳng định, số lỗi nguy hiểm và chi phí API thực. Không điều chỉnh để khớp 32 câu này rồi dùng lại chúng làm bằng chứng tổng quát.
