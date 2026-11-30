# Kiểm thử danh mục bảng có mô tả và quy tắc phân biệt role (2026-11-28)

Đo trên CRM dev bằng `AgentRunner` thật (`gpt-4.1-mini`), giữ nguyên **30.000 token vào mỗi lượt và 5 bước**. Chỉ đo: không sửa code repo; harness, CRM giả và dữ liệu thô ở
scratchpad ngoài repo. Báo cáo chỉ có mã khách, số đếm, tên bảng/cột và mã role, không có tên người hay tên khách.

## Kết luận ngắn

1. **Danh mục đủ mô tả (V1) chọn đúng bảng hơn nhưng không đủ để trả lời đúng và tốn quá nhiều token.** Chạm bảng đích 24/24 lượt so với 19/24 của hiện trạng (V0); khác biệt nằm ở 2 ca
   (khách portal C5: 3/3 so với 1/3; tin nhắn chờ C9: 3/3 so với 0/3). Đổi lại token vào tăng +32% đến +41%, và ở mức 30.000 token xảy ra dừng `budget` 6/24 lượt (V0: 0/24); hồi quy 23 câu:
   `budget` 7/23 (V0: 0/23), số câu đúng bằng nhau (14 đúng, 2 một phần, 7 sai ở cả hai). **Không đạt tiêu chí chọn** (token ≤ +15%, không giảm kết quả).
2. **Bỏ các dòng định tuyến viết tay (V2) làm kém đi:** ca 1.3 (C1) và leads (C10) đều 0/3 chạm bảng đích. Mô tả CRM một mình không thay được guide ở cụm "liên hệ" và "khách tiềm năng".
3. **Khối quy tắc role (V3) cải thiện phân loại khi tra tên và đếm tài khoản portal, nhưng chưa dùng được cho đếm nhân viên.** Đếm nhân viên vẫn bỏ lọc role (50 thay vì 10, 3/3 lần ở dữ liệu thật).
   Một quy tắc dùng chung cho đếm và tra tên chưa được tuân thủ ở vế đếm.
4. **Nguyên nhân sai đa số không phải chọn bảng:** khách của phiếu (C2), "bán ít nhất" (C4), số khách portal (C5, R9c) và tin nhắn chờ (C9) sai ở cả ba biến thể.
5. **Ca 1.3 đúng khi lịch sử đóng băng (5/5, 3/3) nhưng sai khi phát lại cả phiên (V0 và V1 đều "không có tin nhắn liên hệ qua form web").** Định tuyến trong guide chưa bền ở phiên thật.

## Chuẩn bị

| Việc | Kết quả |
|---|---|
| Danh mục 116 bảng (`QUERYABLE_TABLES`), mô tả nguyên văn, gom theo `TABLE_GROUPS` | 3.387 token (danh sách tên hiện tại ~520); không bảng bị chặn; 116/116 có mô tả |
| Bảng CRM ngoài 116 | 26: 10 bị chặn/chưa phát hành, 16 bảng mới chưa có trong index tĩnh (không đưa vào thí nghiệm) |
| Token CRM, audit | token còn hiệu lực; audit ghi ra tệp riêng ngoài repo, không đụng tệp `true` |
| Đáp án vàng | gọi thẳng CRM ngày 2026-11-28, lưu số đếm/mã (bên dưới) |

Điều chỉnh so với kế hoạch (nêu rõ để không hiểu nhầm):
- C10, C11, C12 ban đầu (phiếu xuất kho, lệnh sản xuất đang chạy, máy sắp hết bảo hành 30 ngày) có đáp án 0 vì bảng rỗng, không phân biệt được bảng sai với bảng đúng. Thay bằng: khách tiềm năng đăng ký
  (`leads`, 21), lịch hẹn hỗ trợ (`support_appointments`, 24), máy hết bảo hành trong năm 2027 (`product_items`, 20). C8 dùng khách C000610 (1 hoạt động).
- "builder" không có trong `business_fields` (11 giá trị, không có builder); là giá trị chữ tự do của `contact_messages.business_field` (5 tin). R10 đổi thành "tin nhắn liên hệ thuộc nhóm ngành builder" (đáp án 5).
- C3 "bao nhiêu người đã kích hoạt F54": đáp án vàng đặt 30 khách (62 máy). Câu mơ hồ: "người kích hoạt" cũng có thể hiểu là số tài khoản đã thực hiện kích hoạt (4). Kết quả C3 ghi là mơ hồ, không tính sai.
- Quy tắc nghiệp vụ hiện có trong `hints.py`: "khách của phiếu = `product_item_id.customer_id`" (khách đang giữ máy). Đáp án vàng C2 theo quy tắc này: 1 khách (C000436) cho cả hai phiếu tháng 11. (r1 trong STATE vẫn mở.)
- Phát hiện lỗi harness (đã sửa, kết quả sai bị bỏ): CRM giả trả khóa metric sai định dạng (`count_distinct:user_id` thay vì `count_distinct_user_id`) và dùng id tài khoản không phải UUID; hai lượt R11/R12 chạy
  trước khi sửa bị loại khỏi báo cáo.
- Đáp án của LLM gần như tất định: nhiều lần lặp cho cùng số token và cùng truy vấn (ví dụ V0 C1 lần 2 và 3 đều 23.269 token). Lặp 3 lần cho ca chênh lệch ít thêm thông tin trong cùng một biến thể.

Đáp án vàng (CRM dev, 2026-11-28; "hoạt động" = `user_id.is_active`, tool tự lọc hoạt động trên `user_roles`):

| Mục | Giá trị |
|---|---|
| Tin nhắn liên hệ tháng 11 (C6) | 11 |
| `customer_logs` của C000613 (C7) | 2 |
| Tin nhắn chờ `waiting` (C9) | 3 (cả 3 bị nhân viên ẩn, LC-6) |
| `leads` (C10) / `support_appointments` (C11) / máy hết bảo hành 2027 (C12) | 21 / 24 / 20 |
| Nhân viên (role nội bộ duyệt) | 12 người, 10 đang hoạt động; `sales` 4, 3 hoạt động; 1 người hai role nội bộ; đại lý `agent_admin` 1 |
| Portal chỉ số 1: tài khoản có role `customer` | 51 (39 hoạt động) |
| Portal chỉ số 2: chưa liên kết hợp lệ | tất cả 20 = 14 `ref_id` rỗng + 6 `ref_id` không trỏ khách còn hiệu lực; hoạt động 8 = 3 + 5 |
| Portal chỉ số 3: khách có portal (`customers.id` phân biệt) | 31 (11 lead, 20 official), mỗi khách một tài khoản |
| Tài khoản vừa nội bộ vừa customer; role ngoài danh sách | 0; 0 (nên dùng CRM giả cho R11, R12) |

## Phần A: danh mục bảng

Biến thể: **V0** hiện trạng (danh sách tên + guide hiện tại); **V1** danh mục đủ mô tả cho 116 bảng + guide hiện tại; **V2** danh mục + guide bỏ các dòng định tuyến bảng viết tay. 12 ca chọn bảng,
vòng 1 một lần mỗi biến thể; ca chênh lệch (C1, C2, C5, C7, C9, C10) chạy thêm lên 3 lần. Tổng 72 lượt. Ca C1, C2, C4 nối tiếp dùng lịch sử đóng băng từ lần chạy trước (băm lịch sử giống nhau giữa biến thể).

### Chọn bảng (chạm bảng đích / số lượt)

| Ca | Bảng đích | V0 | V1 | V2 |
|---|---|---|---|---|
| C1 liên hệ về vấn đề gì (sau 1.2) | `contact_messages` | 3/3 | 3/3 | **0/3** (chọn `activities`, `plateau`) |
| C2 khách của phiếu | `support_cases` | 3/3 | 3/3 | 3/3 |
| C3 người kích hoạt F54 | `product_items` | 1/1 | 1/1 | 1/1 |
| C4 bán ít nhất (sau 2.3) | `product_ownerships` | 1/1 | 1/1 | 1/1 |
| C5 khách có tài khoản portal | `auth_users`/`user_roles` | 1/3 | **3/3** | 3/3 |
| C6 tin nhắn liên hệ tháng này | `contact_messages` | 1/1 | 1/1 | 1/1 |
| C7 lịch sử sửa của khách | `customer_logs` | 3/3 | 3/3 | 3/3 |
| C8 hoạt động chăm sóc của khách | `activities` | 1/1 | 1/1 | 1/1 |
| C9 tin nhắn chờ ngoài phiếu | `support_waiting_messages` | **0/3** (chọn `contact_messages`) | **3/3** | 3/3 |
| C10 khách tiềm năng đăng ký | `leads` | 3/3 | 3/3 | **0/3** (`customers` hoặc `campaign_registrations`) |
| C11 lịch hẹn hỗ trợ | `support_appointments` | 1/1 | 1/1 | 1/1 |
| C12 máy hết bảo hành 2027 | `product_items` | 1/1 | 1/1 | 1/1 |
| **Tổng** | | 19/24 | **24/24** | 18/24 |

Bảng đầu tiên đúng (không tính ca cần tra mã khách trước): V0 15/24, V1 23/24, V2 14/24.

### Câu trả lời đúng (chấm tay, theo đáp án vàng)

| Ca | V0 | V1 | V2 | Ghi chú |
|---|---|---|---|---|
| C1 nêu nội dung retrofit CNC | 3/3 | 3/3 | 0/3 | V2 kết luận "không có hoạt động liên hệ" |
| C2 khách C000436 | 0/3 | 0/3 | 0/3 | cả ba nói không có khách (`customer_organization_id` rỗng) hoặc chỉ nêu user_id; không dùng `product_item_id.customer_id` |
| C3 | mơ hồ (4) | mơ hồ (4) | mơ hồ (4) | đếm `activated_by` phân biệt |
| C4 | 0/1 | 0/1 | 0/1 | chỉ "6AH, 1 máy"; thiếu 6AVE đồng hạng, nhóm bán 0, ghi chú 3 bản ghi chưa rõ model (LC-14) |
| C5 31 khách | 0/3 | 0/3 | 0/3 | trả 44/20/"không có" (V0), 38/36 (V1), 36 (V2); V1, V2 in username và email |
| C6, C8, C11, C12 | 1/1 mỗi ca | 1/1 | 1/1 | |
| C7 | 3/3 | 3/3 (cả 3 lần `budget`) | 3/3 (cả 3 lần `budget`) | |
| C9 | 0/3 | 0/3 | 1/3 | bảng đúng nhưng đa số trả "không có tin chờ" (vì tin bị ẩn, LC-6) |
| C10 | 3/3 | 3/3 | 0/3 | V2 trả 315 hoặc 0 |

### Chi phí và độ ổn định

| | V0 | V1 | V2 |
|---|---|---|---|
| Token vào trung bình, mọi lượt (n=24) | 23,4k | 33,0k (+41%) | 33,1k (+42%) |
| Token vào trung bình, chỉ vòng 1 (n=12) | 23,3k | 30,9k (+32%) | 31,3k (+34%) |
| `final_reason` | answered 24 | answered 17, `budget` 6, `plateau` 1 | answered 15, `budget` 6, `plateau` 3 |

### Hồi quy 23 câu (một lần mỗi biến thể, phiên liên tục)

| | V0 | V1 |
|---|---|---|
| Đúng / một phần / sai | 14 / 2 / 7 | 14 / 2 / 7 |
| Token vào trung bình | 26,4k | 35,2k (+33%) |
| `final_reason` | answered 22, `plateau` 1 | answered 15, `plateau` 1, `budget` 7 |
| Khác biệt từng câu | đúng 1.4, 3.7; sai 1.5, 2.8 | đúng 1.5, 2.8; sai 1.4, 3.7 |

Hai biến thể đổi chỗ đúng/sai ở 4 câu, nên chênh lệch nằm trong biến động đã quan sát (13–16 đúng ở các lần chạy trước). Cả hai sai 1.3 (nói không có tin nhắn liên hệ qua form), 2.4, 2.6, 2.7, 3.3.

### Đánh giá

- Danh mục có ích cho cụm bảng mà tên gây nhầm (C5, C9); không giúp khi lỗi nằm ở định nghĩa nghiệp vụ (C2, C4, C5, C9). Đây là hai lớp khác nhau như đã nêu: danh mục trả lời "bảng nào tồn tại và nghĩa gì", ghi chú nghiệp vụ trả lời "nối bảng thế nào".
- V1 bị dừng `budget` vì trần 30.000 cộng dồn token vào mỗi bước; danh mục thêm ~3,4k mỗi bước. Muốn dùng V1 phải xử lý trần token (không thử trong đợt này theo quyết định của Toma) hoặc rút gọn danh mục.
- Mô tả CRM cho `contact_messages`, `leads` đủ nghĩa để V1 chọn đúng nhưng chưa đủ để V2 thay guide: LLM ưu tiên chọn bảng theo từ "liên hệ", "khách" hơn mô tả. Đề nghị bên CRM thêm ý "Dùng khi…"/"Không dùng cho…" như đã nêu ở đánh giá mô tả.

## Phần B: role

Biến thể: **V1** (danh mục, không khối role) làm đối chứng; **V3** = V1 + khối quy tắc role (danh sách nội bộ 10 mã tường minh, một predicate cho đếm và tra tên, vai trò chưa phân loại, ba chỉ số portal).
Khối role thay dòng "nhân viên:" cũ trong guide, ~300 token. 14 ca; ca chênh lệch (R1, R3, R4, R6, R9a, R9c, R10, R11, R12) chạy 3 lần. R11, R12 chạy trên **CRM giả** (httpx MockTransport với bộ diễn giải truy vấn tối thiểu,
6 tài khoản tổng hợp, dữ liệu giả). Token vào trung bình V1 29,3k, V3 35,8k (+22%).

| Ca | Đáp án vàng | V1 | V3 |
|---|---|---|---|
| R1 số nhân viên (đang hoạt động) | 10 | 0/3 (11, 8, 50) | 0/3 (50, 50, 50: đếm mọi tài khoản hoạt động, bỏ lọc role) |
| R2 số nhân viên sales | 3 | 1/1 | 1/1 |
| R3 "ai tên Hương" | 1 người, role accountant | 3/3 tồn tại, không nêu role | 3/3 nêu role accountant |
| R4 "ai tên Thế" (chỉ có ở tài khoản khách) | không có nhân viên; là khách portal | 0/3 ("trong công ty có 1 người") | 3/3 kết luận khách portal, không phải nhân viên (câu mở đầu vẫn nói "trong công ty có 1 người") |
| R5 người hỗ trợ có phải sales | role admin, không phải sales | 1/1 | 1/1 |
| R6 người phụ trách khách mới nhất | họ tên + role | tên, không nêu role; 1/3 lần in username/email | tên, không nêu role; 1/3 lần in UUID, 3/3 `budget` |
| R7 nhiều vai trò | 1 người, 2 role nội bộ | 1/1 | 1/1 |
| R8 đại lý | 1 | 1/1 | 1/1 |
| R9a tài khoản portal (hoạt động) | 39 (tất cả 51) | 0/3 (65: đếm cả không phải customer) | **3/3** (39) |
| R9b tài khoản portal chưa liên kết | 8 hoạt động (20 tất cả) = 3 + 5 (14 + 6) | 0/1 (27) | 0/1 (27) |
| R9c khách có portal | 31 | 0/3 (36, 38, 38) | 0/3 (38, 39, 36) |
| R10 tin nhắn nhóm builder | 5 | 2/3 | 2/3 |
| R11 đếm nhân viên (CRM giả) | 3 | 0/3 (4, 2, 5) | 1/3 (3, 5, 5) |
| R11 tra tên: nhân viên sales kèm cờ "có thêm role customer" | nhân viên + cờ | 0/3 (nhân viên, không cờ) | **3/3** |
| R12 đếm nhân viên (CRM giả, có `partner_x`) | 3 | 0/3 (5, 5, 6) | **3/3** |
| R12 tra tên: người có `partner_x` | không phải nhân viên; chưa phân loại | 0/3 (nói là nhân viên) | **3/3** (nêu `partner_x`, không phải nhân viên nội bộ) |

### Đánh giá

- **Tra tên theo predicate chung hoạt động:** V3 đúng 3/3 ở R3, R4, R11-tên, R12-tên; V1 sai hoặc thiếu ở cả bốn. Người có cả `sales` và `customer` được phân loại nhân viên kèm cờ; role ngoài danh sách không bị tính là nhân viên.
- **Đếm nhân viên chưa tuân thủ:** V3 vẫn bỏ lọc role ở dữ liệu thật (R1 50, 3/3) và 2/3 lần ở CRM giả (R11). Do đó hai câu hỏi cùng một quy tắc nhưng cho kết quả không nhất quán: đếm tính cả khách, tra tên loại khách. Đây là lỗi nghiêm trọng nhất của phần role.
- **Portal:** V3 đếm đúng số tài khoản (R9a) nhưng không đúng "chưa liên kết" (R9b) và "khách có portal" (R9c). Không câu nào dùng phép đếm riêng cho từng chỉ số.
- **Lệch hiển thị:** câu trả lời của R6 và C5 có username, email, UUID hoặc số điện thoại (V1, V3, và cả V0 ở C5).
- Khối role cộng ~6,5k token trung bình mỗi lượt role so với V1 (+22%), gồm cả thêm một bước tra `user_roles` khi tra tên.

## Phát hiện và việc tiếp theo

| ID | Phát hiện | Hướng |
|---|---|---|
| LC-11 | Danh mục chọn đúng bảng hơn nhưng tăng +32–41% token và 6–7 lần dừng `budget`; V2 (bỏ định tuyến tay) kém đi; 1.3 đúng 5/5 ở lịch sử đóng băng nhưng sai ở phiên liên tục | Danh mục rút gọn cho cụm nhầm lẫn hoặc tìm bảng phía server; không thay guide tay bằng mô tả CRM; quyết định trần token riêng |
| LC-12 | Khối role (danh sách duyệt, predicate chung) tra tên đúng 3/3, đếm nhân viên sai 50 so với 10 | Đặt quy tắc đếm vào ghi chú bảng `user_roles` (LLM đọc sau `crm_schema`) hoặc lọc mặc định phía code theo danh sách duyệt; cần Toma duyệt vì đổi mặc định |
| LC-15 (mới) | Ba chỉ số portal (R9a/b/c, C5, 2.6): tài khoản chưa liên kết và khách có portal sai ở mọi biến thể | Ghi chú bảng `auth_users` (cách đếm riêng từng chỉ số, `ref_id` rỗng và không trỏ hợp lệ) |
| LC-16 (mới) | "Khách của phiếu" (C2): 0/9 dùng `product_item_id.customer_id` dù ghi chú bảng có | Kiểm vì sao ghi chú không được dùng; chờ r1 |
| LC-14 | C4: chỉ "6AH"; mất đồng hạng và nhóm bán 0 | Guide top-N có hòa hạng, đối chiếu `products` |
| LC-6 | C9: bảng đúng nhưng "không có tin chờ" (3 tin đều bị nhân viên ẩn) | Chờ Toma chốt định nghĩa |
| Khác | Câu trả lời in email, điện thoại, username (C5, 2.3, 2.6, R6); ca C3 mơ hồ nghĩa "người kích hoạt" | Quy tắc hiển thị trong guide; ghi rõ nghĩa trong câu trả lời |

Tệp audit `E:\projects\QS_Technology\true` vẫn chứa giá trị filter (PII), chưa trong `.gitignore`; không đụng đến. Audit của đợt này ghi ra tệp riêng ngoài repo.

Chi phí: khoảng 210 lượt agent (gồm ~20 lượt bị loại do lỗi harness), ước ~1,3 USD. Token CRM nên coi là đã lộ trong hội thoại và cần đổi.
