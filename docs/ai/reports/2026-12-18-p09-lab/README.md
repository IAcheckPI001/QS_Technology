# P0.9 · So sánh model, nguồn đã duyệt và điều kiện kết hợp

Ngày 18/12/2026. A dùng [P0.8](../2026-12-18-p08-lab/README.md), B bật thêm CRM_COMPARISON_CONTEXT_LAB trong cùng worktree 10c3278. Mặc định tắt, cần đủ cờ so sánh của P0.8. Số liệu trong báo cáo này chỉ đo ở lab. Không đổi API, SSE, quyền hoặc schema DB.

**Đánh giá.** Cải thiện rõ nhất là dùng đúng bản duyệt tổng quan và hiển thị chi tiết quan trọng mà bản duyệt bỏ sót. Thời gian hoàn tất trung bình thấp hơn 10,1% trên bộ thử, nhưng chỉ 14/24 cặp nhanh hơn. Chưa đủ dữ liệu để dự báo tốc độ của widget.

## Cách kiểm tra

- PostgreSQL và pgvector tạm, 983 chunk tài liệu công khai và 6 bản duyệt mẫu xuất bản bằng ReviewRepository.publish. Không ghi vào kho đang sử dụng. Vector có sẵn và kết quả phân tích CRM cố định để kiểm riêng truy xuất. Không gọi API chat hoặc embedding của dự án.
- [Truy xuất](retrieval.csv) gồm 30 câu × 4 lần × 2 nhánh, thêm 27 tình huống × 2 nhánh. Đảo AB/BA. Đo lại toàn bộ 294 lượt sau khi dừng build, cùng thứ tự và ID chunk trong cả 294 lượt. Cột ms là lần đo có tải, isolated_ms là lần đo riêng. Mỗi biến thể mô phỏng giữ nguyên câu viết lại đã có vector. Chưa đánh giá khả năng tự viết lại đúng với câu mới.
- [Câu trả lời và thời gian](answers.csv) gồm 12 câu × 2 vòng đảo thứ tự × 2 nhánh. Dùng tài khoản Codex và hướng dẫn Agent với kết quả product_docs_ask. Kiểm tra lại prompt và payload trùng khớp khi chạy lại pipeline trước khi phát lại câu trả lời qua on_visible và compose_answer. Cột raw lưu câu trước hậu xử lý khi có thay đổi. Chấm theo thông số, model và mã nguồn, chưa có chuyên gia chấm độc lập.
- [Số trục](axis.csv) gồm 4 cặp riêng trên pipeline dev_scope với bản duyệt của nhân viên. Cả hai nhánh dùng cách trả trực tiếp của P0.8.

## Truy xuất và ghép nhầm

| Kiểm tra | A | B |
|---|---:|---:|
| Cách hỏi có bản duyệt phù hợp trong bộ chính | 11/12 | 12/12 |
| Lượt lấy đúng bản duyệt khi lặp bốn lần | 44/48 | 48/48 |
| Đảo thứ tự cặp model trong câu viết lại | 1/1 | 1/1 |
| 3 cách hỏi tổng quan bổ sung ngoài bộ chính | 0/3 | 3/3 |
| Ghép sai trên 18 câu đối chứng chạy bốn lần | 0/72 | 0/72 |
| Nhận sai khi viết lại mất điều kiện, sai model hoặc thuộc tính | 0/15 | 0/15 |
| Chọn tùy tiện khi hai khóa cùng khớp | 0/1 | 0/1 |
| Dùng lại nguồn đã vô hiệu hóa | 0/7 | 0/7 |

Mã i tính từ 0. Câu i=5 “F54 hay F86, tôi muốn biết điểm khác biệt chính” nay trúng bản −1. Các bản −1 đến −6 lần lượt là tổng quan F54/F86, F10T/F86, RTCP, số trục so sánh, ATC và số trục F54. B dùng tối đa 104 khóa so sánh tổng quan, kiểm câu gốc và câu viết lại theo toàn bộ khuôn câu. Điều kiện bổ sung không được tự bỏ. Bộ này chưa phải mẫu ngẫu nhiên và 95 lượt loại trừ không phải 95 câu độc lập.

## Chất lượng

| Tiêu chí | A | B |
|---|---:|---:|
| Bảng Markdown | 24/24 | 24/24 |
| Đủ trục, giao tiếp, kích thước, màn hình và I/O | 14/14 | 14/14 |
| Nêu rõ từng cặp I/O với giao tiếp | 11/14 | 12/14 |
| Đặt cảm ứng đúng cột F10T và có mã nguồn | 0/4 | 4/4 |
| Bảng không ngụ ý RTCP và EtherCAT dùng chung khi chưa có chứng cứ | 1/2 | 2/2 |
| Số trục F54 đúng nguồn nhân viên | 4/4 | 4/4 |

B giữ bản duyệt đầu tiên. Nếu có bảng đã tham chiếu trong ứng viên hiện tại, kiểm đúng tài liệu, khóa, phiên bản, hash và kích thước từng model trước khi lấy riêng dòng màn hình. Khi sửa lại, kiểm khóa và phiên bản, giữ đầy đủ tham chiếu gốc. Chưa kiểm duyệt đồng thời qua giao diện. Cách bổ sung này hiện chỉ hỗ trợ dòng màn hình có thuộc tính cảm ứng và định dạng được nhận diện. Không tự lấy mọi chi tiết bị thiếu.

Có 3/4 câu B nói tới cảm ứng ngay khi model trả về. Bước đối chiếu sau sinh giữ đủ 4/4, không gọi thêm model. Với yêu cầu kết hợp nhận diện được, nếu chỉ thấy hai dòng thông số riêng trong các bảng đủ cột thì dựng riêng dòng “Dùng chung”. Ví dụ F86 có RTCP tùy chọn, có EtherCAT tùy chọn và chưa xác nhận hoạt động đồng thời. Nếu thiếu cột, có mâu thuẫn, có thông tin chung trên cùng dòng hoặc nhiều lần gọi tool, giữ câu Agent soạn. Chưa bao phủ mọi cách diễn đạt và cấu trúc tài liệu.

Hai câu B còn liệt kê các giá trị I/O mà chưa gắn rõ từng giao tiếp. Chưa quan sát từ chối sai khi hỏi số trục, cũng chưa chứng minh nguyên nhân lần từ chối lịch sử ở DEV.

## Độ trễ

| Phép đo | A | B |
|---|---:|---:|
| Truy xuất riêng, trung bình | 26,29 ms | 25,76 ms |
| Truy xuất riêng, P95 | 39,97 ms | 37,17 ms |
| Truy xuất khi có tải, trung bình | 74,17 ms | 72,02 ms |
| Riêng 8 lượt có bổ sung dòng màn hình, truy xuất riêng | 20,55 ms | 22,33 ms |
| Delta đầu tiên của model, trung bình | 3,329 s | 2,795 s |
| Hoàn tất soạn câu và đối chiếu, trung bình | 5,633 s | 5,063 s |
| Hoàn tất, trung vị | 5,512 s | 5,052 s |
| Hoàn tất, P95 | 9,440 s | 7,110 s |
| Tổng quan, trung bình | 6,658 s | 5,761 s |
| Chi tiết, trung bình | 4,197 s | 4,087 s |
| Chi tiết, trung vị | 3,803 s | 4,214 s |

Trung vị chênh lệch theo cặp là B nhanh hơn 375 ms. Nếu bỏ hai cặp B cải thiện lớn nhất, chênh lệch trung bình còn 212 ms. Bước kiểm tra hiển thị ở B trung bình 0,12 ms. Độ trễ model dao động, riêng truy xuất bổ sung trung bình tăng 1,78 ms. Thời gian lấy delta là mốc của driver tài khoản. Agent CRM phát câu hoàn chỉnh sau kiểm tra. Các phép đo không bao gồm thời gian mạng trình duyệt, BFF, chọn tool và gọi embedding thật. Không cộng các bước đo trên các tập khác nhau để ước lượng tốc độ DEV.

## Kiểm thử kỹ thuật

Backend pytest tests qua 2.113 bài, bỏ qua 30, còn một cảnh báo Pydantic đã có. Frontend npm test qua 172 bài, widget-backend npm test qua 34 bài, npm run build đạt. npm run lint còn 46 lỗi cũ tại .claude/skills/impeccable/scripts và mock-preview/support.js. Các bài mới nằm trong test_comparison_context.py và test_review_lookup.py. Không thêm dependency.
