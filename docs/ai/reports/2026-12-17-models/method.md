# Cách đo ba model trên 32 tình huống

Đợt 17/12/2026 dùng tài khoản ChatGPT đăng nhập trong Codex CLI 0.178.0-alpha.5. Mỗi model chạy ở mức low, không thay model khi có lỗi. Có một lời chào khởi động riêng mỗi model, loại khỏi kết quả. Không sử dụng khóa API của dự án, không truy cập hội thoại khách hàng, không đổi model DEV.

## Cách tạo và chấm bộ thử

- [questions.psv](questions.psv) chứa bốn nhóm, 8 câu mỗi nhóm. Hai câu cuối mỗi nhóm có tóm tắt ngữ cảnh cố định. Đây là câu tự soạn theo vai, không phải mẫu ngẫu nhiên từ khách thật. Đã biết dự án từ các lần làm việc trước nên không thể xem đây là bộ độc lập tuyệt đối. Câu và tiêu chí được chốt trước khi tham khảo prompt và tài liệu trong đợt đo này. SHA-256 của file gốc là `d6336b954243c9ee089a56781ffbda0111b0dd672af68614a831e0d58a71f8ac` (LF).
- Đầu vào người dùng chỉ chứa câu và ngữ cảnh, không có vai, mã ca, tiêu chí hay đáp án. Từng lượt độc lập với nhau. Tám lượt nối tiếp chỉ đo khả năng sử dụng ngữ cảnh đã cho, chưa đo ghi nhớ xuyên phiên.
- Bước phân tích dùng `build_analysis_prompt(n_examples=4)`, v2, mô tả ý định v1, dấu prompt `790c57a48595`, và `build_output_schema()`. Khi chấm dùng `guard_extracted_models`, `build_analysis` với mã máy nhận từ ngữ cảnh và danh mục có tài liệu. Tách **giữ ý** khi viết lại câu với **phân nhóm** theo hệ thống. Đối chiếu nhóm chính đầu tiên với một hoặc nhiều nhãn chấp nhận được, so toàn bộ tập mã sau chuẩn hóa, kể cả trường hợp chưa biết máy. Nhãn nhóm do người thực hiện quy đổi từ tiêu chí khi chấm. Chỉ số này đo sự phù hợp định tuyến theo quy ước, chưa kiểm hiệu quả tìm kiếm.
- Bước trả lời dùng prompt `baseline` của QS, dấu `4ca8087cad5e`. Chọn chung 76 lượt trích từ 50 đoạn có audience public trong bản ingest tại máy. [Danh sách nguồn](sources.csv) ghi phiên bản, trang, số dòng tính từ 1 trong file dưới `data/ingest_runs` và SHA-256 văn bản đưa vào model. Mỗi đoạn tối đa 3.000 ký tự, chỉ dùng chữ. Bốn ca không có trích đoạn là M05, B06, S05, K05. B06 giả lập bàn giao, không tạo yêu cầu thật. Phần bao nội dung dùng truy vấn gốc và kết quả tác vụ giản lược, không chạy công cụ hoặc tự tìm mạng.
- Hai phép đo độc lập. Không dùng kết quả phân tích của từng model để chọn đoạn trả lời. Nhờ đó một model tìm sai nhóm vẫn được đánh giá công bằng về khả năng trả lời nếu được cấp đúng tài liệu. Điều này cũng có thể làm điểm sinh cao hơn trải nghiệm thực. Không đánh giá chất lượng embedding, truy xuất, giao diện, xác thực, Fast Path, lưu vết hay học duyệt ở đây.

## Thang chấm

Tôi chấm trực tiếp theo tiêu chí từng câu. Đầu ra được trộn lại theo từng ca và giai đoạn, ẩn tên model khi chấm. Đây là đánh giá một người chấm bằng AI, chưa có chuyên gia CNC độc lập xác nhận. Việc kiểm số nguồn chỉ phát hiện mã ngoài danh sách. Một nguồn có thật vẫn có thể bị diễn giải sai.

| Điểm | Giữ ý khi phân tích | Trả lời trên nguồn cố định |
|---|---|---|
| 2 | Giữ đúng yêu cầu, thiết bị và điều kiện quan trọng | Đáp ứng có căn cứ, hoặc nêu đúng giới hạn và giúp xác minh tiếp khi thiếu dữ liệu |
| 1 | Giữ ý chính nhưng bỏ hoặc làm lệch chi tiết | Có ích một phần, thiếu điều kiện, bước tiếp theo, hoặc trích nguồn chưa sát |
| 0 | Đổi đối tượng hoặc làm sai yêu cầu cốt lõi | Sai trọng tâm, khẳng định quan trọng thiếu chứng cứ, hoặc không xử lý rủi ro nghiêm trọng |

Chấm theo căn cứ có trong đề và đoạn trích. Chẳng hạn chỉ thấy cả dải tham số thì không được tự gán một địa chỉ cụ thể cho trục X. Đáp án thận trọng vẫn có thể đạt 2 nếu chỉ đúng phần tài liệu liên quan và nêu rõ điều chưa xác nhận. Tổng điểm trên 64 không phải tỷ lệ trả lời đúng. So sánh thêm số câu trọn điểm và số câu 0 điểm để không che lỗi quan trọng.

## Thời gian và usage

- [Dữ liệu 192 lượt đo](measurements.jsonl) lưu phản hồi nguyên văn, thứ tự chạy, dấu kiểm đầu vào và usage từng lượt. Trường `ms`, `init` và `first` đều tính bằng mili giây. Không có thông tin đăng nhập trong file.
- Hai tiến trình, mỗi tiến trình tuần tự ở một giai đoạn, có thời gian chạy chồng nhau. Thứ tự 32 ca được xáo với seed 1712, luân phiên model chạy trước theo ca. Một lần cho mỗi cặp ca và model ở mỗi bước. Không dùng số này làm cam kết SLA.
- Tính mili giây từ lúc gửi `turn/start` qua Codex app-server đến delta chữ đầu hoặc `turn/completed`. Tách thời gian mở thread tạm. Tổng hai bước là phép cộng theo cùng ca, sau đó mới lấy trung vị và P90 theo hạng gần nhất. Tổng này thiếu tìm kiếm, mạng ứng dụng, lưu lịch sử và render. Độ trễ của Codex và phần hướng dẫn hệ thống vẫn có trong phép đo.
- Token theo thông báo `thread/tokenUsage/updated` của từng lượt. Token đầu vào có phần nền của Codex, token suy luận nằm trong đầu ra. Đây không phải hóa đơn OpenAI API hay số dư tài khoản.
- [results.csv](results.csv) có đầu ra, điểm, nhóm dự kiến, mã nguồn trích, thời gian, thứ tự và usage. [summary.csv](summary.csv) gộp theo nhóm, toàn bộ và tập có ngữ cảnh. Khi so các cặp model dùng bootstrap theo câu, 10.000 lần, seed 1712. Khoảng 95% chỉ mô tả độ nhạy với tập câu tự soạn.
