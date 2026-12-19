# Hướng dẫn thiết kế · Hệ thống → Chi phí AI

**QS ERP · Bản 1.0 · 19/12/2026**

Người quản lý xem chi phí, ngân sách và dự báo ngay khi mở trang. Người cần kiểm tra có thể chọn một ngày, lọc CRM hoặc Website rồi mở từng lần gọi AI. Xem [hợp đồng API](README.md) để biết phạm vi, cách tính và phản hồi lỗi.

**Widget CRM DEV trên QS.** Dùng kênh crm có sẵn. Khoản chi dương dưới 0,01 USD nên hiện đến 6 số lẻ hoặc ghi <0,01 USD. Ví dụ 0,002319 USD tương đương 60,29 đ. Khi xem chi tiết số dư, giữ đủ phần lẻ để thấy thay đổi.

## Thẻ Số dư OpenAI ước tính · bổ sung v1.1

Đặt ngay trên ngân sách tháng, toàn chiều rộng. Bản mẫu hình ảnh cũ chưa có thẻ này.

| Bên trái | Ở giữa | Bên phải |
|---|---|---|
| **28,00 USD** · Còn đủ | Mốc 20 USD + Nạp 10 USD − Đã dùng 2 USD | Ghi nhận nạp thêm · Đối soát |
| Cập nhật 11:00 | Từ 09:00 ngày 19/12/2026 · CRM và website | Làm mới |

1. Khi unset, hiện **Chưa nhập số dư** và nút **Nhập số dư ban đầu** cho người có quyền. Biểu mẫu đối soát gồm số dư USD, thời điểm kiểm tra Billing theo giờ Việt Nam và ngưỡng cảnh báo. Giữ ngưỡng hiện tại khi mở lại. Xác nhận rõ mốc mới thay mốc cũ.
2. Biểu mẫu nạp chỉ có số tiền đã nạp và thời điểm. Khóa nút khi lưu. Dùng phản hồi PUT để cập nhật thẻ, GET khi quay lại trang hoặc sau 60 giây khi trang đang mở. Lỗi tải giữ số cũ kèm thời gian và nút thử lại. Không tự trừ trên trình duyệt.
3. Hiện chữ **Sắp hết** màu cam khi low, **Đã hết** màu đỏ khi depleted, giữ nguyên số âm. Nếu incomplete_turns hoặc estimated_turns dương, hiện số lượt thiếu giá và ước lượng. Ghi chú thường trực “Ước tính từ lượt chat QS. Đối soát với OpenAI Billing để cập nhật.”
4. Trên điện thoại xếp ba cột thành ba hàng. Không đổi thẻ khi lọc tháng hoặc kênh. Backend CRM kiểm quyền quản lý trước mọi PUT. Xem [hợp đồng API](README.md).

## 1. Bố cục và thao tác

Giữ thanh trên và thanh bên của QS ERP. Đặt **Chi phí AI** sau **Thiết bị IoT**, biểu tượng ví, nền vàng cho mục đang chọn. Giữ nguyên tìm kiếm, tài khoản, ngôn ngữ và chế độ sáng tối của ERP. Không thêm ô tìm nội dung chat vì API này chỉ trả số liệu.

| Vị trí từ trên xuống | Thành phần | Hành vi |
|---|---|---|
| Tiêu đề | Chi phí AI · QS Chatbot | Dòng phụ hiển thị đầu tháng đến `through_date` và giờ cập nhật từ `as_of`. Không hiển thị nhãn “Dữ liệu mẫu” khi đã nối dữ liệu thật. |
| Góc trên phải | Nguồn · Tháng · Đơn vị | Mặc định Chat thực tế, tháng hiện tại theo giờ Việt Nam, VND. Thêm Kiểm thử khi được cấp quyền. Cho đổi USD ngay trên trang. |
| Hàng 1 | Ba thẻ số tiền ngang nhau | Chi phí ghi nhận · Ngân sách còn lại · Dự kiến cuối tháng. Không đưa token hoặc tên model lên thẻ. |
| Hàng 2 | Thanh ngân sách tháng | Số tiền, thanh tiến độ, tỷ lệ đã dùng và nút sửa cho người được phép. |
| Hàng 3 | Biểu đồ ngày trái, kênh phải | Rộng khoảng 64% và 36%. Chọn cột ngày lọc bảng phía dưới. |
| Hàng 4 | Lịch sử chi phí | Tiêu đề và tổng theo bộ lọc bên trái. Ngày và kênh bên phải. Bảng phân trang, mỗi lần mở một dòng. |
| Chân trang | Giờ Việt Nam, tỷ giá, cơ sở dự báo | Ví dụ “Giờ Việt Nam · 1 USD = 26.000 ₫ · Dự báo theo các ngày đã kết thúc”. Lấy tỷ giá thật từ API. |

## 2. Gắn trường dữ liệu vào màn hình

Bảng sau dùng trường trong `GET /summary`. Với Money, chọn `.vnd` hoặc `.usd` theo đơn vị đang xem.

| Thành phần | Trường | Cách hiện |
|---|---|---|
| Chi phí ghi nhận | `total.cost`, `total.turns`, `total.estimated_turns` | Dòng phụ “2.700 lượt · 36 lượt ước tính”. Nếu có `total.incomplete_turns`, hiện “Còn N lượt chưa tính đủ phí” ngay dưới thẻ. |
| Ngân sách còn lại | `remaining` | Số âm đổi nhãn thành “Vượt ngân sách”, hiển thị trị tuyệt đối màu cam đỏ. Nếu bằng 0 ghi “Đã dùng hết”. Dòng phụ là số ngày còn lại hoặc “Đã kết thúc tháng”. |
| Dự kiến cuối tháng | `forecast`, `forecast_remaining` | Dương hiện “Dự kiến dư …”, âm hiện “Dự kiến vượt …”. Chưa đủ dữ liệu hiện “Chưa thể dự báo”. Tháng đã kết thúc dùng `average_per_day` với nhãn “Trung bình mỗi ngày”. |
| Thanh ngân sách | `budget.amount`, `used_pct` | Dưới 80% màu xanh, 80% đến dưới 100% màu hổ phách, từ 100% màu đỏ. Giới hạn chiều dài ở 100% nhưng giữ số thực, ví dụ 137,5%. Luôn ghi chữ kèm màu. |
| Biểu đồ cột | `daily[].date`, `daily[].cost`, `average_per_day` | Trục tiền bắt đầu tại 0. Ghi rõ USD hoặc nghìn đồng. Tô đậm ngày cao nhất, ghi ngày và số tiền bên dưới. Di chuột, chạm hoặc dùng phím để xem số tiền. Dùng daily[].date, không suy ngày theo vị trí mảng. Không tự thêm ngày trước mốc hoặc ngày tương lai. Mảng rỗng hiển thị “Chưa có chi phí trong kỳ”. |
| Phân bổ theo kênh | `channels[].channel`, `.turns`, `.cost`, `.share_pct` | Xác định theo mã kênh. CRM xanh dương, Website xanh lục. Hai thanh ngang kèm số tiền, số lượt và tỷ trọng. Dưới cùng hiện `average_per_turn`. |

**Bộ lọc hai cấp.** Tháng và nguồn chi phối toàn màn hình. Chọn cột biểu đồ cập nhật bộ chọn ngày và gọi lại lịch sử, giữ nguyên các thẻ tháng. Chọn lại cột để về “Tất cả ngày”. “Tất cả kênh” bỏ tham số `channel`. Luôn để dòng tổng ngay dưới tiêu đề bảng, ví dụ “160 lượt · 25.915 ₫”, lấy từ `history.total`. Người xem cần thấy rõ đây là số tiền của tập đã lọc.

## 3. Bảng lịch sử và trace

| Cột | Nguồn trong `history.items[]` | Trình bày |
|---|---|---|
| Thời gian | `created_at` | Giờ đậm, ngày nhỏ hơn, ví dụ 20:59 16/12. |
| Kênh | `channel` | Nhãn CRM hoặc Website, cùng màu biểu đồ. |
| Lần gọi AI | `usage.llm_calls` | Số nguyên căn phải. Chưa biết hiển thị “—”. |
| Chi phí | `cost`, `quality` | Căn phải, có đơn vị. Thêm nhãn “Ước tính” hoặc “Chưa đủ giá” nếu cần. |
| Chi tiết | `has_trace`, `history_id` | Có trace hiện “Xem trace”, thiếu hiện “Chi tiết”. Khi mở đổi thành “Thu gọn”. |

Mở một dòng ngay dưới lượt đã chọn, giữ vị trí cuộn và tiêu điểm bàn phím. Hiển thị mã lượt rút gọn, model chính, trạng thái, token vào/ra, token đã lưu đệm, embedding và tiền ở cả hai đơn vị. Cho sao chép UUID đầy đủ khi cần hỗ trợ.

1. Dùng ngay thông tin của dòng. Nếu `has_trace=false`, hiện “Chưa có trace chi tiết. Chi phí của lượt này vẫn được tính trong báo cáo.”
2. Nếu có trace, gọi `GET /history/{history_id}/trace` cùng `origin` dưới tiền tố `/chatbot/costs`. Khớp ID và nguồn trước khi gắn kết quả. Từng bước `llm` ghi “Gọi AI lần 1, 2…”, `embedding` ghi “Tìm tài liệu”. Hiển thị token, thời lượng và nhãn ước tính của từng bước.
3. Nếu `dropped_spans > 0`, báo “Trace đã lược bớt một số bước”. Nếu 404, giữ phần chi phí và cho tải lại. Không suy ra bước bị thiếu. Không cộng thêm token cache vào token đầu vào.
4. Phân trang bằng Trước / Sau và khoảng dòng, ví dụ “21–40 / 142 lượt”. Vô hiệu hóa Trước ở trang đầu, Sau khi hết con trỏ. Đóng chi tiết và xóa con trỏ cũ khi đổi ngày, kênh, nguồn hay tháng.

## 4. Cập nhật ngân sách

- Chỉ hiện **Ngân sách** hoặc **Đặt ngân sách** với quyền quản lý của CRM. Khi chưa đặt, hiển thị “Chưa đặt”, ẩn phần trăm, giữ nguyên chi phí và dự báo nếu có.
- Mở khung ngay dưới thanh tiến độ. Ghi rõ tháng, nguồn và đơn vị USD. Nạp giá trị từ `budget.amount.usd`. Cho nhập USD dương với tối đa hai số lẻ. Nếu xem VND có thể ghi thêm giá trị quy đổi phụ.
- **Lưu** gửi PUT với số USD, khóa nút khi chờ. **Hủy** đóng khung, giữ dữ liệu. **Bỏ ngân sách** yêu cầu xác nhận trước khi gửi `null`. Không dùng chuỗi rỗng để bỏ ngân sách.
- Sau khi thành công, làm mới tổng quan của đúng kỳ. Lỗi giữ nguyên dữ liệu cũ và cho nhập lại. Nếu hai người cùng sửa, lần ghi thành công sau cùng có hiệu lực. CRM ghi nhật ký người thao tác và thời gian phía máy chủ.

## 5. Kích thước và khả năng đọc

- Ưu tiên bộ thành phần hiện có của QS ERP. Nền trang sáng `#F5F8FD`, thẻ trắng, viền `#D9E3EF`, chữ chính `#0A172A`, phụ `#53657B`. CRM `#2065D5`, Website `#078355`, cảnh báo `#BC431E`. Dùng màu tương ứng của ERP khi ở chế độ tối.
- Tiêu đề 28–32 px, số tiền lớn 24–30 px, đề mục 16 px, nội dung 13–14 px. Dùng chữ số có độ rộng đều. Cách thẻ 12–16 px, đệm trong 16 px, bo góc 12–14 px.
- Khi vùng nội dung hẹp dưới 610 px, xếp biểu đồ theo chiều dọc. Dưới 560 px, thẻ chi phí chiếm cả hàng, hai thẻ sau chia đôi. Dưới 340 px, xếp cả ba thẻ dọc. Thu menu theo cơ chế ERP. Chuyển số lần gọi vào chi tiết trên điện thoại. Đảm bảo có thể chọn ngày qua danh sách khi cột quá nhỏ.
- Định dạng `vi-VN`. Tổng VND làm tròn đến đồng, USD thường 2 số lẻ. Ở từng lượt giữ đủ chữ số, đến 8 số lẻ USD và 2 số lẻ VND. Khoản dương quá nhỏ hiện “< 0,01 USD” hoặc “< 1 ₫” thay vì 0. Không làm tròn trước khi nhận tổng.

## 6. Trạng thái và nghiệm thu

Hiện khung chờ riêng cho tổng quan và lịch sử. Khi một phần lỗi, giữ phần còn lại. Ngày trống ghi “Không có lượt dùng AI trong khoảng đã chọn”. Nếu API chưa tải được, hiện “Chưa tải được chi phí” kèm Thử lại. Chỉ hiện 0 khi API xác nhận. Không để phản hồi chậm của tháng cũ ghi đè tháng mới.

| Kịch bản kiểm tra | Kết quả mong đợi |
|---|---|
| Vào trang với quyền đọc | Hai GET cho cùng tháng và nguồn. Không tự tải trace. Không có nút sửa ngân sách. |
| Chọn một cột rồi chọn CRM | Bảng chỉ còn lượt CRM trong ngày. Tổng tháng không đổi. Chọn lại cột bỏ lọc ngày. |
| Đổi tiền tệ | Không gọi lại API. Thẻ, thanh, biểu đồ, số trung bình và lịch sử cùng đổi. |
| Xem một lượt nhiều bước hoặc bị ngắt | Đúng UUID, chỉ một dòng chi phí. Bước ước tính có nhãn. Không cộng lại token. |
| Chuyển nguồn hoặc sang tháng khác | Không rò số liệu, ngân sách hoặc chi tiết cũ. Khóa không có quyền thử không xem được dữ liệu thử. |
| Tháng không có lượt, lượt thiếu giá hoặc không có trace | Phân biệt 0, thiếu dữ liệu và chưa có trace. Bảng vẫn sử dụng được. |
| Tạo, sửa, bỏ ngân sách | Thẻ và thanh đồng bộ. Thử mốc 80%, 100%, vượt 100%, chưa đặt và dự báo vượt. |
| Kiểm tra quyền | Thử PUT với quyền đọc bị chặn. Không có khóa AI trong trình duyệt, mã nguồn giao diện hoặc URL. |
| Màn 1440 px và điện thoại 390 px | Không cắt số tiền, nút hoặc biểu đồ. Bảng và chi tiết không buộc cuộn ngang toàn trang. |
