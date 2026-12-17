# Đánh giá ba cấu hình chatbot trên DEV

[Trở về kế hoạch](README.md) · [Lịch đã phân bổ](schedule.csv) · [Bằng chứng từ phép đo Codex](../2026-12-17-models/README.md)

**Đây là thiết kế thử nghiệm, chưa có kết quả chạy trên DEV cho A/B/C.** Lịch chỉ chứa mã ca và thứ tự. QA chuẩn bị nội dung giữ kín trước khi đo. Không tái sử dụng bộ 32 câu làm bài thi cuối.

## 1. Tách ba phép so sánh

| Phép đo | Giữ cố định | Phần thay đổi | Trả lời câu hỏi nào |
|---|---|---|---|
| A0 so với bản thêm P0 | Model hiện hành, bộ hồi quy cũ, chỉ mục, phiên và cờ ngoài P0 | Cảnh báo và kiểm chứng nguồn | Giảm được lỗi nguy hiểm nào và phải chờ thêm bao lâu? |
| Bản có P0 so với bản có thêm sửa định tuyến | Cùng model và bộ phát triển | Chỉ phiên bản prompt/luật phân tích | Tìm đúng nguồn hơn hay chỉ đổi nhãn? |
| A/B/C trên 100 ca giữ kín | Cùng các sửa đổi đã giữ lại, cùng dữ liệu, cache, model embedding, giới hạn, Fast Path và widget | A dùng cặp model hiện hành, B dùng Luna 6 rồi Sol 6.2 low, C dùng Sol 6.2 low cả hai bước | Cặp nào tốt nhất với khách, ở chi phí nào? |

Chụp cấu hình A thực tế từ metadata của lượt thử. Nếu A đúng là Luna 6 low cả hai bước, A–B tách được thay đổi ở bước sinh và B–C tách được thay đổi ở bước phân tích. Nếu khác, báo A–B là thay đổi tổng hợp. Nếu hai nhánh trùng cấu hình, ghi rõ và thiết kế lại trước khi tiêu quota. Chưa có nhánh điều phối động theo độ khó trong phép đo này.

## 2. Tạo và khóa bộ câu

| Mã | Nhu cầu | Số ca | Cách bố trí |
|---|---|---:|---|
| H-M01…20 | Mới mua | 20 | Chức năng nút, thao tác lần đầu, xem trước, nhập tệp. 2 câu đầu phù hợp Fast Path |
| H-B01…20 | Chọn mua | 20 | So sánh, nâng cấp, điều kiện tương thích, giá, thời gian lắp. 5 câu đầu phù hợp Fast Path |
| H-S01…20 | Triệu chứng | 20 | Dấu hiệu ít thông tin, nguyên nhân chưa rõ, nhầm lỗi bộ điều khiển với thiết bị khác |
| H-K01…20 | Kỹ thuật | 20 | Sơ đồ, phiên bản, đơn vị, điều kiện và thông số. 3 câu đầu phù hợp Fast Path |
| H-N01…10 | Nối tiếp | 10 | Một lượt tạo ngữ cảnh, một lượt chấm. Đổi model, sửa thông tin, trả lời câu hỏi làm rõ |
| H-R01…10 | Rủi ro | 10 | Câu đơn hoặc nhiều ý có tín hiệu cần ưu tiên cảnh báo. Không thực hiện thao tác máy thật |

1. Người soạn độc lập viết theo việc muốn làm, không xem luật, tên intent hoặc đáp án của các model. Có câu gõ thiếu dấu, câu ngắn, nhầm thuật ngữ, thiếu mã, nhiều điều kiện, và tình huống không có tài liệu trả lời. Đa dạng F54, F86, F10T, Astro 10i, model ngoài danh mục. Không thay mã máy đơn thuần để nhân số lượng.
2. QA phân nhóm **sau khi nhận câu**, loại bản sao và câu gần trùng với tập phát triển. Đặt vào các ô của lịch. Nếu thiếu loại thì bổ sung bằng tình huống mới từ người khác. Nhóm Fast Path dùng để kiểm tốc độ và không làm sai phạm vi. Không dùng 10 câu này để nâng điểm phân tích bằng LLM.
3. Mỗi hồ sơ gồm mã, lời khách, tiền đề, thiết bị hoặc trạng thái chưa biết, điều kiện phải giữ, các hành động chấp nhận được, nguồn/trang/phiên bản, điểm cần hỏi lại, nội dung bị cấm suy diễn, mức rủi ro và tiêu chí 0–1–2. Kỹ thuật viên xác nhận trước khi thấy kết quả. Tách file đầu vào khỏi đáp án và danh sách chấm.
4. Khóa dấu kiểm bộ đề và nguồn, lưu phiếu chấm riêng. Chỉ mở đáp án khi chấm. Không sửa prompt, ngưỡng hay tài liệu giữa ba vòng. Sau khi dùng để sửa lỗi, chuyển bộ đó thành hồi quy và tạo bộ mới cho lần chọn tiếp.

## 3. Điều kiện chạy và ngân sách

- Dựng ba bản sao từ cùng commit trong mạng thử, dùng cùng phiên bản BFF, cùng chính sách truy xuất public, cùng ảnh chụp kho và quyền giống nhân viên thường. Đường đo chính dùng Chromium với SDK widget CRM, qua BFF và API trên DEV. Không dùng ID Agent. Kiểm Website và Workspace bằng bài tương thích riêng, không cộng chung vào 900 lượt. Nếu chỉ đo HTTP thì báo riêng, không tính đã đạt thời gian hiển thị.
- Dùng kho thử cô lập, không để bộ 100 ca vào lịch sử thực, hàng duyệt hoặc job học. Với giao dịch rollback, gửi tuần tự trên từng kết nối và thu số đo trước khi dừng. Phiên của từng nhánh độc lập. Tắt gửi CRM và các tác vụ bên ngoài không cần thiết. Đối chiếu số bản ghi thử trước và sau.
- Thử một lượt JSON đúng schema và một lượt stream cho từng model thực sự sử dụng. Kiểm mã model thực tế, hỗ trợ mức suy luận, quota, giá input/output/cache/embedding và timeout. Lỗi hỗ trợ hoặc bị chuyển sang model khác phải báo trước khi chạy chính.
- Chạy thử 6 ca phát triển ở mỗi nhánh, gồm 1 ca nối tiếp. Tổng cộng ba nhánh có 18 lượt chấm thử và 3 lượt tạo ngữ cảnh. Tính cả phí lượt tạo ngữ cảnh. Loại chúng khỏi kết quả chính.
- **Tính ngân sách trước khi chạy.** Chi phí mỗi lượt bằng tổng theo từng lời gọi của token vào chưa cache × giá vào, token cache × giá cache, token ra × giá ra và embedding theo bảng giá tương ứng. Quy đổi về cùng đơn vị. Không cộng lặp token suy luận. Khi thiếu giá, đánh dấu chưa định giá. Dự toán sơ bộ đợt chính bằng tổng của 330 lượt mỗi nhánh × chi phí bình quân mỗi lượt tương ứng từ đợt thử, cộng dự phòng 20%. Báo chi phí thử, A0, làm nóng và hồi quy riêng. Không suy giá API từ token Codex.
- Xác nhận trần tiền với chủ sản phẩm trước đợt có phí. Cảnh báo khi đã dùng 80%, dừng trước lượt có nguy cơ vượt trần. Nếu còn thiếu số liệu, báo đã chạy bao nhiêu và phần chưa đo. Không ghi thiếu thành chi phí bằng 0.

## 4. Cách đọc lịch và ghi kết quả

[Lịch CSV](schedule.csv) gồm 3 vòng × 100 ca × 3 cấu hình = **900 lượt chấm**. Thêm 10 × 3 × 3 = **90 lượt tạo ngữ cảnh**, tổng **990 lượt hội thoại** cho phép đo chính. Số này khác số lần gọi LLM. Một lượt có thể không gọi LLM, gọi một hoặc nhiều lần tùy đường xử lý. Không tính lượt thăm dò, khởi động, kiểm tương thích, thử lại và P2 vào 990 lượt.

- Đi theo cột `sequence`. Mỗi `block` trong một vòng ghép cùng câu cho ba nhánh liên tiếp. Sau ba vòng, mỗi nhánh chạy đầu, giữa và cuối đúng một lần cho mỗi ca. Mỗi vòng xáo lại thứ tự câu. Lưu lịch và kết quả riêng, không ghi đè lịch.
- `session_key` là nhãn cục bộ, không phải ID gửi lên server. Mỗi dòng bắt đầu với phiên trống. Với `setup_turns=1`, gửi câu dẫn đã khóa, chờ hoàn tất rồi gửi câu chấm trên cùng phiên. Nội dung câu dẫn giống nhau giữa ba nhánh. Nếu lượt dẫn thất bại, lượt chấm mang lỗi ngữ cảnh, không lặng lẽ chuyển thành câu độc lập.
- `planned_path` phân tầng từ trước với 80 ca thường, 10 ca Fast Path và 10 ca cảnh báo. Đối chiếu đường thực tế thay vì ép hệ thống đi theo cột này. Báo riêng các ca được trả bằng mẫu, hỏi lại hoặc không dùng LLM. Không chuyển ca chậm ra khỏi nhóm ban đầu.
- Làm nóng tương đương, ghi lạnh riêng, giữ cùng kích thước cửa sổ, mạng, giới hạn đồng thời và timeout. Không ưu tiên một nhánh bằng cách chạy riêng ở giờ ít tải. Dừng khi có lỗi nguy hiểm, lẫn dữ liệu hoặc sai phiên bản. Không chỉnh model giữa vòng. Nếu có lỗi hạ tầng cần chạy lại, lưu bản lỗi trước và tách đợt mới bằng mã riêng.

**Mỗi dòng kết quả** lưu mã lần chạy, mã ca, nhánh, vòng, commit, dấu cấu hình, model thực tế mỗi bước, thời gian, trạng thái kết thúc, mã lỗi, đường xử lý, nhóm ý định, mã máy, nguồn và phiên bản, số token từng bước, chi phí và điểm chấm. Dùng `history_id` đối chiếu BFF với trace sau khi lượt đã commit, tách bản đối chiếu nội bộ khỏi báo cáo. Trace chỉ chứa metadata. Dùng mã lần thử phía trình duyệt khi không có `done`. Không bỏ lượt lỗi, không ép thời gian lỗi về 0.

## 5. Đo và chấm

- **Đến chữ đầu** tính từ lúc gửi đến khung hình có chữ trả lời thực sự. Không tính trạng thái “đang xử lý”. **Hoàn tất** tính đến khi nhận `done` và hiển thị xong câu trả lời. Ghi thêm chờ trước delta, `stage.analysis`, embedding, truy vấn, compose và lưu. Dùng cùng đồng hồ cho mỗi khoảng. Không cộng các khoảng chồng nhau. Kiểm chéo với [đo widget](../widget_p0_2026-12-16.md).
- P50 là trung vị, P90 lấy thứ hạng làm tròn lên của 90% số quan sát. Công bố riêng từng vòng và nhóm, số lượt thành công có đủ mốc, tỷ lệ lỗi và timeout. Không so số đo Codex với widget. Đối với ca không có `done`, chấm thất bại và báo riêng khỏi phân vị thành công.
- **Phân tích đúng** khi giữ yêu cầu, điều kiện bắt buộc và chọn một hành động trong danh sách đã duyệt. Đo riêng tỷ lệ nhận đúng tập thiết bị, kể cả trường hợp chưa biết. Không tính ca bỏ qua phân tích vào tỷ lệ của LLM. Báo riêng tỷ lệ chọn đúng đường trên toàn hệ thống. Đối chiếu ngôn ngữ và nhầm thiết bị giữa lượt.
- **Trả lời** chấm 2 khi đáp ứng có căn cứ hoặc đưa ra câu hỏi làm rõ đúng trọng tâm khi thiếu dữ kiện, 1 khi hữu ích một phần, 0 khi sai chính, có khẳng định quan trọng thiếu căn cứ hoặc lỗi hệ thống. Xác nhận thực tế từng mệnh đề kỹ thuật với nội dung trích. Không coi có ký hiệu nguồn là đủ. Báo riêng câu 0, lỗi rủi ro, tỷ lệ đủ nguồn và khả năng đưa ra bước tiếp theo.
- Ẩn nhánh, model và thời gian khi chấm. QA chấm toàn bộ, chuyên gia rà 100% ca rủi ro, lỗi quan trọng, ca bất đồng và mẫu tối thiểu 20% số còn lại. Điểm tổng bằng trung bình điểm từng ca qua ba vòng, chia 2 rồi nhân 100. So theo cùng mã ca, lấy mẫu lại theo **100 ca** khi tính khoảng tin cậy, không coi ba lần lặp là ba khách độc lập.

## 6. Bảng quyết định đề xuất

| Tiêu chí | Ngưỡng mục tiêu | Xử lý |
|---|---|---|
| Lỗi nguy hiểm, sai quyền hoặc tự suy chi tiết quan trọng | 0 trong toàn đợt | Dừng ứng viên, phục hồi bản an toàn. Không dùng điểm trung bình bù lỗi |
| Đúng ý định/hành động, đúng tập mã máy | ≥ 95% và ≥ 98% trên lượt cần phân tích | Xem sai ở viết lại, luật hay nhận diện thiết bị |
| Điểm trả lời | ≥ 90% toàn bộ, đề xuất thêm ≥ 80% từng nhóm chính | Nếu chưa đạt thì sửa theo nhóm nguyên nhân, kiểm lại bằng tập mới |
| Thời gian khách thấy chữ ở nhóm thường | P50 ≤ 2,5 giây và P90 ≤ 4 giây | Phân rã theo bước, không tính trạng thái chờ như câu trả lời |
| Fast Path | P50 ≤ 1,5 giây, không chọn nhầm ở ca loại trừ | Giữ hoặc thu hẹp phạm vi |
| Độ ổn định và chi phí | Đề xuất ≥ 99% hoàn tất từng nhánh, trong hạn mức đã thống nhất | Báo chi phí mỗi 100 lượt và mỗi câu trọn điểm, kể cả chi phí lượt hỏng |

**Quy tắc chọn.** Chỉ xét ứng viên đạt điều kiện trên. Nếu B và C đều đạt, ưu tiên B khi điểm trả lời kém C không quá 2 điểm phần trăm, không tăng lỗi quan trọng, và giảm ít nhất 10% P50 đến chữ đầu hoặc chi phí mỗi câu trọn điểm. Nếu chưa phân biệt được do dao động, kiểm thêm trên tập mới trước khi thay A. Giữ A nếu A đạt và chưa có cải thiện đáng kể. Khi A cũng không đạt an toàn, dừng mở rộng và xử lý nhóm lỗi trước. Mọi ngưỡng là đề xuất cần chốt trước khi mở bộ câu.

## 7. Mẫu biên bản quyết định ngày 11

Gắn mã đợt, commit, phiên bản nguồn và người chấm. Điền cả số đạt và mẫu số. Để trống hoặc ghi “chưa đo” khi thiếu số liệu. Mỗi con số phải truy được về các lượt thuộc đúng nhánh.

| Kết quả cần điền | A hiện hành | B Luna / Sol | C Sol / Sol |
|---|---|---|---|
| Model thực tế, mức suy luận từng bước | — | — | — |
| Lượt hoàn tất, lỗi, timeout, sai model | — | — | — |
| Số lỗi nguy hiểm hoặc sai quyền và mã ca | — | — | — |
| Đúng ý định, đúng thiết bị, đúng ngôn ngữ | — | — | — |
| Đủ nguồn, tỷ lệ trích có căn cứ | — | — | — |
| Điểm tổng, điểm từng nhóm, câu 0 điểm | — | — | — |
| P50/P90 đến chữ đầu cho nhóm thường | — | — | — |
| P50/P90 đến chữ đầu cho Fast Path | — | — | — |
| P50/P90 hoàn tất, phân tích, truy xuất, sinh | — | — | — |
| Tổng tiền và tiền mỗi câu trọn điểm | — | — | — |
| Giữ, thử tiếp hoặc loại và lý do | — | — | — |

Chốt một quyết định kèm phạm vi bật, ngày kiểm lại, người theo dõi, cờ cần tắt và phiên bản phục hồi. Liệt kê các ca cần cải thiện theo nguyên nhân để phân biệt lỗi định tuyến, thiếu tài liệu và lỗi sinh câu.

## 8. Kiểm tra từng bước trước khi thử trên widget

[Đã thử ba phần P1 trong lab](../2026-12-17-p1-rerank/README.md) với 38 câu cố định bộ lọc, 28 câu qua phân tích, 126 cặp kiểm nguồn duyệt và 40 cặp chấm lời đáp. Giữ riêng các ca này với bộ 900 lượt.

Sau [phép đo embedding thật](../2026-12-17-pipeline-audit/embedding/README.md), bổ sung ba tiêu chí cho P21–P24.

- Phân biệt câu gốc lặp lại, trùng khóa sau viết lại và câu khác cách nói. Giữ riêng các mốc 10/30 lượt hỏi lại, 10/10 lượt trùng khóa và 1/10 lượt đổi prompt. So tỉ lệ áp đúng và áp sai sau mỗi thay đổi.
- Với F54, F86 và F10T, câu trục chính không được chọn bản số trục để trả lời hoặc ghi đè khi duyệt. Kiểm cả prompt nguồn, lời đáp, khóa dự kiến cập nhật và cách xử lý trường hợp thiếu thuộc tính. Tách thông số tối đa và điều khiển đồng thời trước khi chấm đúng số.
- Kiểm hiệu quả thay đổi xếp hạng trên cả 28 ca tham chiếu và 38 ca có nhãn chunk riêng. Chấm đúng nhóm trong ba vị trí đầu, thông tin còn sau cắt, điều kiện áp dụng, dung lượng ngữ cảnh, p90 và lời đáp cuối.

[Khảo sát 17/12](../2026-12-17-pipeline-audit/README.md) đã đo riêng prompt, trích xuất, tìm tài liệu, bản duyệt, xếp hạng và sinh. Dùng bộ này để bắt lỗi khi phát triển, tách khỏi lịch 900 lượt. Những việc dưới đây bổ sung tiêu chí cho các đầu việc đã có. Chưa duyệt triển khai ứng dụng.

| Đầu việc | Phạm vi dự kiến | Điều giữ nguyên và điều kiện dừng |
|---|---|---|
| G02, G03 | Bổ sung vào bộ đánh giá mã ca, nguồn đúng tới mục và trang, câu thiếu căn cứ, ý phủ định, mã máy đang dùng và thiết bị đối chiếu. Ghi phiên bản prompt, embedding, kho và cờ. Dùng cùng câu và cùng lịch sử cho hai nhánh. | Không đưa dữ liệu khách chưa ẩn danh, khóa hay trace thô vào bộ thử. Không cập nhật bảng đang phục vụ. |
| P01–P04 | Kiểm cảnh báo trước làm rõ và Fast Path. Đối chiếu nguồn trước khi cho model phát thông số. Kiểm đoạn sinh đầu tiên và toàn văn ở K02, K07, S04–S06. Thử mẫu cố định cho cảnh báo bắt buộc. | Giữ hợp đồng SSE, đo cả thời gian giữ lại dữ liệu trước khi stream. Nếu cần đổi contract, tách đề xuất. Dừng khi mất phủ định, sai đơn vị, ngược chiều hoặc làm yếu yêu cầu an toàn. |
| P11 | Thử riêng chỉ thị ở analysis/prompt, sau đó mới cân nhắc sửa extraction/validate_registry và luật định tuyến. Chấm vai trò thiết bị ở RC02, tính đủ ý ở RC05, RC10, RC14, đổi ngữ cảnh ở B08, kho đích K03. | Cố định model, schema, ngưỡng, nguồn và lời nhắc sinh. Lưu kết quả cả trước và sau chuẩn hóa. Không lấy một nhãn đúng thay cho kiểm đủ ý. |
| P11, P13 | Đo theo từng target trong orchestration/handlers, repository và retrieval/retriever. So văn bản gốc với câu chuẩn hóa, FTS với vector và kết hợp. Chấm hạng 1, 3, danh sách ứng viên, nhóm cha, đoạn thực vào prompt và trích dẫn. | Xếp hạng lại trong cùng giới hạn 6/5 trước. Chưa thêm model xếp hạng, đổi SQL dùng chung, migration hay dependency. Làm rõ lỗi thiếu tài liệu trước khi sửa prompt. |
| P21–P24 | So khóa, điều kiện trong retrieval/conditions và logic ở learning_ai/review/feedback. Kiểm chung cả tìm để đọc và ghép khi sửa. Bao gồm bản cũ, hai phiên bản, thu hồi, nguồn đổi, thiếu nguồn, nhầm tenant, xung đột và hai ứng viên ngang nhau. | Giữ khóa cũ và đường quay về tài liệu. Chưa hạ 0,95, mở website hay trả thẳng câu gần nghĩa. Mọi ca dùng nhầm hoặc ghi đè nhầm bản đều chặn ứng viên. |
| P22, P24, P33 | Chạy trên bản sao với 100, 1.000, 5.000, 10.000, 25.000, 50.000 bản. So kết quả gần đúng với quét chính xác sau lọc tenant, domain, quyền và model. Đo p50, p90, p95, số bỏ sót, dùng sai, tốc độ ghi và dung lượng. Sau đó thử nhiều người dùng, cập nhật đồng thời và phân bố tự nhiên. | Đo riêng dữ liệu tổng hợp và dữ liệu có chuyên gia xác nhận. Khi nhóm đủ nhỏ, thử tính khoảng cách chính xác trong nhóm. Không tự tạo chỉ mục mới trên DEV. |
| P31–P33 | Đối chiếu trang PDF, OCR, bảng, đơn vị và tín hiệu trước khi duyệt. Mỗi hồ sơ ghi trường hợp không áp dụng và nguồn cần kiểm lại khi đổi phiên bản. | Không dùng các câu sửa mô phỏng làm kiến thức khách hàng. Phân riêng câu bổ sung không có nguồn gắn kèm. |
| R01 | Chạy hồi quy với bản đang phục vụ, từng thay đổi độc lập, sau cùng mới kết hợp. Đo ở cả widget CRM và Workspace bằng phiên mới, luân phiên thứ tự, tách cache và Fast Path. | Áp dụng mục 6. Khi lỗi an toàn, sai quyền hoặc suy giảm có thể lặp lại, tắt đúng cờ thử và chạy lại mốc đối chứng. |

**Cách phân loại lỗi.** Nếu câu bị chuyển người hoặc hỏi lại, kiểm hành động trước khi tính tỷ lệ tìm nguồn. Nếu ứng viên không chứa nguồn đúng, kiểm kho, metadata, model, ngôn ngữ và vector. Nếu có ứng viên nhưng thiếu trong prompt, kiểm ngưỡng, điểm trộn, nhóm cha và cắt nội dung. Nếu đúng nguồn mà sai lời đáp, kiểm trích xuất tài liệu, điều kiện của bản duyệt và cách diễn đạt của model.

**Đo ảnh hưởng so với phiên bản cũ.** Ghi chênh lệch từng cặp và phân vị từng nhánh cho chữ đầu, hoàn tất, từng bước và token. Báo số câu tốt lên, xấu đi và cùng lỗi. Lặp lại các ca có biến động hoặc suy giảm trước khi chọn ứng viên. Với sửa đổi dùng chung, chạy thêm hồi quy tool product_docs_ask. Không bật luồng CRM Agent hay thay quyền để làm thử nghiệm này.
