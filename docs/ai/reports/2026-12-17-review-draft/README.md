# Sửa câu trả lời bằng góp ý trong widget QS Knowledge

**Đề xuất giao diện và quy trình học · 17/12/2026 · Đã thử trong lab riêng**

[Kết quả A/B trước triển khai](ab.md) · [Kịch bản kiểm thử và ảnh widget](lab.md)

[Triển khai và kết quả kiểm thử OpenAI](lab.md). Phần bên dưới giữ bản thiết kế và mốc kiểm ban đầu. Chưa triển khai DEV.

[Mở bản mẫu tương tác](mock.html) · [Xem ba màn hình](preview.png)

Khi bấm **Sửa**, nhân viên hoặc chuyên gia chỉ cần nêu ý muốn thêm, thay đổi hoặc bỏ. AI viết lại thành một câu trả lời hoàn chỉnh. Người dùng xem lại và quyết định có lưu hay không. **Chỉ bản cuối đã được người có quyền xác nhận mới được dùng cho những câu hỏi sau.**

![Ba bước góp ý, xem nháp và cập nhật kho](preview.png)

## 1. Thử giao diện

Mở `mock.html` trong trình duyệt. Bản mẫu bắt đầu ngay sau khi bấm **Sửa**. Chọn **Hủy** để thấy các nút trên tin nhắn ban đầu.

1. Chọn **Dùng góp ý mẫu**, bấm **Lưu và xác nhận**. Quan sát mã nháp và nhãn **Chưa lưu**. Chọn **Đối chiếu** để xem lại câu gốc và góp ý.
2. Chọn **Góp ý thêm** rồi dùng gợi ý chia hướng dẫn thành hai bước. Bấm **Lưu và xác nhận** để xem nháp mới. Có thể sửa trực tiếp nội dung nháp và kiểm tra rằng lần bấm kế tiếp vẫn chỉ tạo nháp.
3. Giữ nguyên bản mới nhất, bấm **Lưu và xác nhận** lần nữa. Xem nội dung cuối, vai trò và phiên bản trong kho.
4. Đổi tình huống sang **Bản cũ do chuyên gia duyệt**. Thử lưu bằng vai nhân viên rồi chuyển sang chuyên gia để duyệt, sửa thêm hoặc từ chối. Quay lại phía nhân viên xem kết quả.
5. Thử **AI bị gián đoạn một lần** và **Bản trong kho vừa thay đổi**. Không trường hợp nào được âm thầm ghi đè bản cũ.

Bản mẫu dùng tình huống F54 và các quy tắc minh họa cục bộ. Có thể thử “Bỏ lời mời liên hệ QS”, “Thêm bước OPEN FILE”, “Chia thành 2 bước” hoặc các mẫu “Thêm: …”, “Bỏ: …”, “Đổi … thành …”. Khi sửa trực tiếp, bản mẫu minh họa việc trình lại nội dung để xác nhận. Không có kết nối model, đăng nhập, ghi DB, chat mới hoặc lưu qua tải lại trang. Thanh chọn vai trò và tình huống phục vụ thiết kế, không đưa vào widget thật.

## 2. Hành vi đề xuất

Giữ khung sửa tại chính tin AI. Câu hỏi và câu gốc vẫn đọc được. Khung trắng có placeholder **Nhập nội dung cần sửa**, tự nhận con trỏ, kéo dọc được. Giữ quy tắc chiều cao hiện có ở widget thật, với 8 dòng cho nhân viên và 4 dòng cho chuyên gia, tối thiểu 88 px, tối đa 148 px hoặc 32% chiều cao màn hình tùy thiết bị. Thêm nút mở rộng và thu gọn cho cả bàn phím lẫn màn hình cảm ứng. Khi mở rộng trên điện thoại, ưu tiên toàn bộ vùng hiển thị cho nội dung và nút hành động.

| Người dùng thấy | Bấm Lưu và xác nhận | Tác động tới kho |
|---|---|---|
| Ô góp ý trống hoặc chỉ chứa khoảng trắng | Nút bị khóa | Không ghi |
| Đã nhập góp ý | Gửi yêu cầu tạo nháp, báo đang soạn và chặn bấm trùng | Chưa ghi |
| Bản nháp mới nhất có nhãn Chưa lưu | Nếu không thay đổi, xác nhận đúng nội dung đang xem | Kiểm quyền và phiên bản trước khi ghi |
| Đã chỉnh trực tiếp bản nháp | AI kiểm tra, biên tập và hiển thị bản mới. Cần xác nhận lại | Chưa ghi |
| Đã chọn Góp ý thêm | Ô nhập trống trở lại. AI áp dụng góp ý lên nháp gần nhất, đối chiếu câu gốc | Chưa ghi |
| Đang chờ chuyên gia | Theo dõi kết quả tại tin nhắn | Phiên bản cũ vẫn phục vụ |
| Bản đã lưu | Hiện nội dung, vai trò và phiên bản thực tế do máy chủ trả về | Chỉ phục vụ khi nguồn còn hiệu lực |

**Cách xác định “không có tín hiệu sửa nữa”.** Chỉ cho xác nhận khi ô đang hiển thị bản nháp gần nhất, nội dung khớp nguyên văn với bản máy chủ đã trả, không có góp ý mới, không có yêu cầu đang chạy và phiên bản nền vẫn còn hiệu lực. Nếu gõ rồi khôi phục đúng bản đã xem thì cho xác nhận. Không yêu cầu model đoán ý định lưu. Lần xác nhận cuối không gọi model viết lại lần nữa. Số thứ tự nháp độc lập với số phiên bản chính thức.

Giữ **Hỏi** và **Xác nhận** của nhân viên bên ngoài chế độ sửa. Khi đang sửa, tạm ẩn ô chat để tránh gửi nhầm góp ý thành tin nhắn khách. **Hủy** bỏ nháp, **Quay lại** từ ô góp ý bổ sung trở về nháp đang xem. Escape thu gọn trước khi hủy. Lỗi mạng giữ nội dung cho phép thử lại. Khi có xung đột, cho xem phiên bản mới và nháp cũ trước khi soạn lại.

## 3. Ví dụ một lượt

| Thành phần | Nội dung |
|---|---|
| Câu hỏi | Chép chương trình từ USB vào F54 thế nào? |
| AI ban đầu | Chọn chương trình trên USB rồi nhấn COPY. Liên hệ QS nếu cần hỗ trợ. |
| Nhân viên góp ý | Thêm bước nhấn OPEN FILE trước khi cắm USB và bỏ lời mời liên hệ QS. |
| AI trình lại | Trên F54, vào màn hình chương trình và nhấn OPEN FILE. Cắm USB vào bộ điều khiển, chọn chương trình cần chép rồi nhấn COPY. |
| Góp ý vòng sau | Chia hướng dẫn thành 2 bước. |
| Nội dung được duyệt | 1. Trên F54, vào màn hình chương trình và nhấn OPEN FILE.<br>2. Cắm USB vào bộ điều khiển, chọn chương trình cần chép rồi nhấn COPY. |

Khi hỏi lại “Làm sao chép file từ USB vào máy F54?”, kiểm tra truy xuất đúng bản duyệt còn hiệu lực. Với “Chép từ F54 ra USB” hoặc “Máy F86 thì sao?”, không lấy bản này chỉ vì gần nghĩa. Chatbot có thể diễn đạt lại theo câu hỏi, nhưng phải giữ đúng thao tác, điều kiện và căn cứ.

## 4. Quyền duyệt và dữ liệu học

Giữ quy tắc [D-019 đến D-021](../../flows/learning/README.md). Trong [giao diện hiện tại](../../../../src/chatbot/ReviewActions.jsx), lần mở Sửa chép sẵn câu trả lời và `edit` gửi thẳng `proposed`. Vì [FeedbackService](../../../../backend/app/modules/learning_ai/review/feedback.py) giới hạn một phản hồi mỗi lượt, cần đường tạo nháp độc lập. Không gọi đường ghi phản hồi thật ở vòng soạn.

| Tình huống sau khi xác nhận nháp | Xử lý |
|---|---|
| Nhân viên tạo câu mới hoặc bổ sung hợp lệ vào bản nhân viên | Dùng quy trình xuất bản hiện có sau khi kiểm tra |
| Nội dung trùng bản đang dùng | Giữ phiên bản, không tạo bản sao |
| Nhân viên thay đổi bản chuyên gia, có mâu thuẫn hoặc nhiều đích gần nghĩa | Chuyển đề xuất hoàn chỉnh vào Chờ duyệt, kèm lý do. Không tự chọn đích mơ hồ |
| Chuyên gia sửa lượt của mình | Vẫn qua bước xem nháp, kiểm đích, quyền và phiên bản trước khi xuất bản |
| Chuyên gia xử lý hàng chờ | Đọc câu gốc, đề xuất và bản đang dùng. Có thể duyệt nguyên đề xuất, từ chối hoặc chọn Sửa để đi qua vòng nháp. Dùng đúng phiếu đang mở |
| Nguồn mất hiệu lực, phiên bản đổi hoặc quyền không còn | Dừng ghi, hiển thị trạng thái phù hợp, yêu cầu xem lại hoặc chuyển chuyên gia theo quy tắc hiện hành |

**Chunk chính thức** trong phạm vi này là tri thức hỏi đáp đã duyệt ở `verified_answers`. Giữ nguyên tin nhắn lịch sử và các chunk tài liệu gốc trong `doc_chunks_v2`. Lưu bản hoàn chỉnh, câu hỏi độc lập, mã thiết bị, kho, quyền đọc, nguồn, người duyệt và phiên bản theo cơ chế hiện hành. Không lập chỉ mục góp ý, nháp hay đề xuất chờ duyệt. Tạo hoặc dùng lại vector **câu hỏi** theo cơ chế sẵn có, không tạo vector cho từng lần gõ. Đây là cập nhật tri thức truy xuất, không phải huấn luyện lại trọng số model.

## 5. Thiết kế xử lý dự kiến

### Tạo nháp

- Widget gửi mã lượt, góp ý và mã nháp trước nếu có. Phân biệt góp ý bổ sung với thay đổi trực tiếp toàn văn. BFF xác minh danh tính theo kênh. Backend đọc lại lượt gốc, trạng thái phiếu, quyền, đích tri thức và nguồn từ máy chủ.
- Kiểm tra dữ liệu nhạy cảm và tính hợp lệ trước khi gọi model. Đầu vào gồm câu hỏi, câu trả lời gốc, bản duyệt đang dùng nếu có, đoạn nguồn được phép đọc, nháp gần nhất và góp ý mới. Với hàng chờ, lấy đề xuất đang chờ làm điểm xuất phát. Góp ý mới không được làm mất các chỉnh sửa hợp lệ ở vòng trước.
- Yêu cầu model viết nội dung tự đủ nghĩa, giữ phần đúng, thực hiện đúng thao tác thêm, sửa, bỏ. Phân biệt tên thiết bị gần nhau, chiều truyền dữ liệu, số liệu, đơn vị, phủ định và cảnh báo. Không tự tạo mã, số trang hoặc nguồn. Không đưa lời nhắc của người sửa vào đáp án. Khi chỉ thị mâu thuẫn hay thiếu dữ kiện thiết yếu, trả về điểm cần làm rõ thay vì bịa dữ kiện.
- Kiểm schema đầu ra gồm nội dung đề xuất, phần thay đổi và điểm cần xác minh. Kiểm lại quyền riêng tư, an toàn, độ dài, phạm vi và nguồn. Hiển thị cảnh báo tách khỏi văn bản sẽ học. Khi ý sửa đổi hẳn model, kho hoặc chiều tác vụ, chặn dùng khóa cũ. Khi có căn cứ mâu thuẫn cần chuyên gia, giữ nguyên thông tin để người có quyền đối chiếu.
- Lưu nháp ngắn hạn tách khỏi bảng tri thức và phiếu chính thức, giới hạn theo tenant, người sửa, lượt hoặc phiếu, số vòng, phiên bản nền và thời hạn. Đề xuất 30 phút không hoạt động, xóa khi hủy, kết thúc hoặc hết hạn. Không ghi văn bản góp ý vào log hay trace.

### Xác nhận

- Dự kiến thêm `POST /chat/crm/reviews/drafts` và `POST /chat/crm/reviews/drafts/{draft_id}/confirm`. Đây là hợp đồng đề xuất, chưa có trên DEV. BFF có thể tiếp tục dùng `/api/chat/staff/reviews` với hành động mới, phân biệt phiên chat cá nhân với phiếu hàng chờ mà chuyên gia có quyền xử lý.
- Server trả mã nháp, số vòng, dấu nội dung, phiên bản nền và trạng thái. Khi xác nhận, gửi mã nháp, số vòng, dấu nội dung và khóa chống lặp. Máy chủ chỉ xuất bản văn bản của nháp đã trình. Loại nháp cũ nếu có vòng mới hoặc góp ý chưa xử lý. Không nhận quyền, mã đích hay nội dung chính thức do trình duyệt tự quyết.
- Chạy lại kiểm tra đích, nguồn, điều kiện và phiên bản ngay trước khi ghi. Dùng lại `submit`, `decide_widget` và đường xuất bản trong giao dịch hiện có. Bấm đôi, thử lại sau mất kết nối hoặc hai tab cùng thao tác không tạo hai phiên bản. Chỉ báo đã lưu khi server xác nhận. Khi mất phản hồi sau ghi, kiểm tra trạng thái trước khi thử lại.
- Cờ thử nghiệm mặc định tắt. Khi bật cho widget mới, chặn bỏ qua khâu nháp bằng đường `edit` cũ trong cùng phạm vi. Giữ tương thích cho tích hợp cũ ngoài phạm vi triển khai. Tắt cờ để quay lại giao diện hiện tại, không xóa tri thức đã duyệt.

### Phạm vi mã khi được duyệt

| Phần | Vị trí dự kiến |
|---|---|
| Widget | `src/chatbot/ReviewActions.jsx`, `ReviewQueue.jsx`, `CrmChat.jsx`, CSS, bản dịch Việt/Anh và `src/services/chatbot.service.js` |
| BFF | `widget-backend/src/routes.js`, `ai_client.js` |
| Backend | `backend/app/modules/learning_ai/feedback_router.py`, schema, dịch vụ soạn nháp, repository tạm và `review/feedback.py` |
| Cấu hình, DB, tài liệu | Cờ tắt mặc định, vòng đời nháp, chính sách truy cập tách schema DEV, [hợp đồng API](../../api_guidelines.md), hướng dẫn triển khai và rollback |

Không cần thêm thư viện ở bước thiết kế. Tạo nháp sẽ phát sinh một lượt model cho mỗi vòng sửa. Chat thông thường và thao tác xác nhận nháp không cần gọi thêm model biên tập.

## 6. Kế hoạch triển khai và nghiệm thu

| Đợt | Công việc | Điều kiện chuyển bước |
|---|---|---|
| 1 · Duyệt thiết kế | Thử mock ở hai vai và hai kích thước, thống nhất cách báo Chưa lưu và Chờ duyệt | Người dùng phân biệt được lúc nào AI soạn, lúc nào kho được cập nhật |
| 2 · Widget và hợp đồng | Xây khung nhập, xem lại, đối chiếu, sửa nhiều vòng, hàng chờ và lỗi với API giả | Ô trống đúng placeholder, giữ kích thước và nội dung khi mở rộng, không gửi trùng, không lưu khi đang soạn |
| 3 · Dịch vụ soạn nháp | Xây schema, lọc dữ liệu, prompt, kiểm nguồn, thời hạn và quyền | Thêm, bỏ, đính chính số liệu, giữ phủ định và xử lý góp ý mâu thuẫn. Không lọt nháp vào truy xuất |
| 4 · Duyệt và học | Kiểm tra phiên bản, khóa, quyền và giao dịch bằng PostgreSQL tạm | Nhiều vòng nháp chỉ tạo tối đa một lần xuất bản hợp lệ. Đề xuất bị từ chối hoặc hết hạn không thay kho |
| 5 · A/B có giới hạn trên DEV | So với sửa nguyên văn ở nhân viên và chuyên gia, đo riêng lần soạn và lần lưu | Không mất quyền kiểm soát, không ghép nhầm ca đối chứng, đo thời gian thao tác, tỷ lệ phải sửa lại, chi phí và chất lượng hỏi lại |

Bộ kiểm phải bao gồm phiên mới trước và sau duyệt, sửa rồi hủy, hai tab, yêu cầu đến sai thứ tự, nguồn bị rút, nhấn hai lần, lỗi model, hết hạn, đổi người dùng, F54 nhập và xuất USB, 6AV/6AVE, trục/trục chính, tuổi thọ dao theo thời gian và mô phỏng có điều kiện an toàn. Chấm riêng việc làm đúng ý sửa, giữ phần đúng ban đầu và chất lượng câu trả lời khi hỏi lại. Đo độ trễ trung vị và p90 cho từng bước, không cộng thời gian người đọc vào thời gian xử lý model.

**Đã kiểm ở mức mock** bằng Playwright trên Chromium, chiều rộng 320–1366 px. Đã thử góp ý nhiều vòng, sửa trực tiếp, mở rộng, chuyển chuyên gia, từ chối, AI lỗi, phiên bản cũ và kiểm tra không có yêu cầu mạng. Chưa chạy model thật hay kiểm thử giao dịch của tính năng mới.
