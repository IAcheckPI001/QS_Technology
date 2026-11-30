# Chạy 23 câu CRM qua agent thật và đối chiếu số liệu CRM (2026-11-28)

Kiểm chứng luồng [crm-agent](../flows/crm-agent/README.md) trên CRM dev bằng bộ câu của Toma, chia ba nhóm. Mỗi nhóm
chạy như một phiên chat liên tục (câu sau nối câu trước). Đối chiếu từng câu với số liệu gọi thẳng `POST /reports/query`
(không qua LLM) trong cùng ngày.

## Cách chạy

- Harness ngoài repo (`harness.py` trong scratchpad của phiên, dùng lại helper của `evals/run_crm_agent_eval.py`): gọi
  `AgentRunner` như `main.py` (model vòng lặp `gpt-4.1-mini`, `AGENT_MAX_STEPS=5`, `AGENT_MAX_TOOL_CALLS=8`,
  `AGENT_TURN_INPUT_BUDGET=30000`, `AGENT_HISTORY_TURNS=3`, `AGENT_TOOL_OUTPUT_TOKENS=3000`). Không ghi database; history,
  `facts` giữ trong bộ nhớ giữa các lượt.
- Mỗi lượt ghi: mọi lời gọi LLM (messages, tool call, usage, độ trễ), kết quả từng tool, bản ghi audit `crm_query` (argument LLM,
  body gửi CRM, `returned`/`total`, outcome), `AgentStep`, cây span (`Trace`), `facts` trước/sau, lịch sử đưa vào prompt.
- Token CRM của nhân viên dùng qua biến môi trường của tiến trình, không lưu. File thô (có tên khách, username nhân viên) nằm
  ở scratchpad của phiên, không đưa vào repo; báo cáo này chỉ có mã khách, số đếm và mã lỗi.
- Nhánh `feature/deploy_ai_service` (HEAD `07f7cdc` + thay đổi chưa commit), code ngày 2026-11-28.

## Tóm tắt kết quả

| Nhóm | Lượt | Đúng | Đúng nhưng lệch/may | Sai hoặc không trả lời |
|---|---|---|---|---|
| 1 (khách, nhân viên) | 7 | 1.1, 1.2, 1.4, 1.5, 1.7 | 1.6 | 1.3 |
| 2 (bán hàng, khách, phiếu) | 8 | 2.1, 2.2, 2.5, 2.6, 2.8 | 2.3 | 2.4, 2.7 |
| 3 (hỗ trợ, F54, tin chờ) | 8 | 3.1, 3.4, 3.6, 3.7 | 3.2, 3.5, 3.8 | 3.3 |
| Cộng | 23 | 14 | 5 | 4 |

- 21/23 lượt `answered`, 1 `plateau` (2.4), 1 `budget` (2.7). Không lượt nào hết giờ, LLM lỗi hay ném `AgentError`.
- 37 lần gọi `crm_query`: 6 bị từ chối ở bước kiểm argument (cột sai, đường join sai, ngày đặt trong `filters`), 5 trả rỗng
  (3 đúng thật: Hương không có khách, tên không có, chưa liên hệ = 0; 2 do lọc sai khoá: 1.3, 3.3).
- Trung vị 7,2 s mỗi lượt (trung bình 7,8 s, lớn nhất 21,6 s). LLM chiếm ~87% thời gian, tool CRM ~14% (trung bình 0,5 s/lần).
- Token vào trung bình 25,2k/lượt (75% cached), ra 318/lượt; 23 lượt ~580k vào, ~7,3k ra, ước ~0,11 USD theo giá gpt-4.1-mini
  công bố (0,005 USD/lượt, khớp ~0,033 USD cho 7 lượt của 2026-11-20).

## Từng lượt: truy vấn LLM dựng, dữ liệu CRM trả về, câu trả lời

"Số thật" là kết quả gọi thẳng CRM. Cột "Bước" liệt kê tool theo thứ tự (S = `crm_schema`, Q = `crm_query`; ✗ = bị từ chối).

| Lượt | Câu hỏi | Bước (LLM / tool) | Query chính gửi CRM → dữ liệu | Số thật | Trả lời của agent | Kết luận |
|---|---|---|---|---|---|---|
| 1.1 | tháng này bao nhiêu khách | 3 / S, Q | `customers` đếm, `created_at` 01–28/11, `neq spam` mặc định → 24 | 24 | 24 khách tạo mới, không tính spam | Đúng |
| 1.2 | mới nhất là ai, liên hệ khi nào | 3 / S+Q✗, Q | `customers` list, `created_at desc`, limit 1 → C000613 | C000613, tạo 22/11 18:54Z, liên hệ 25/11 | tạo 23/11, liên hệ 25/11 (giờ VN đúng) | Đúng; lần Q đầu sai cột `name`, sửa ngay. Select kèm `phone`, `email` không cần |
| 1.3 | liên hệ về vấn đề gì | 3 / S, Q | `activities` theo khách, `contact_at` tháng này → 0 dòng | form web có nội dung (retrofit CNC) ở `contact_messages.message`, `customers.notes` | "chưa có ghi chú liên hệ cụ thể" | **Sai**: kết luận "không có" từ nguồn sai (LC-11) |
| 1.4 | ai phụ trách | 3 / S, Q | `customers` → `assigned_sales_id.username` → 1 dòng | nhân viên A (sales) | trả địa chỉ email đăng nhập | Đúng người, hiển thị username/email thay tên (LC-12) |
| 1.5 | Hiếu phụ trách bao nhiêu khách | 4 / S, Q, Q | `user_profiles` `first_name contains` → 1 người; `customers` đếm theo UUID → 4 | 4 | 4 khách | Đúng; dùng UUID, không dùng tên |
| 1.6 | trong công ty có ai tên Hương | 3 / S, Q | `user_profiles` `first_name contains Hương` → 1 | 1 (kế toán); "Phương" ở `last_name` bị loại vì chỉ tìm `first_name` | 1 người họ Huỳnh, kèm email Gmail đăng nhập | Đúng nhưng không lọc role `customer`, không nêu role (LC-12) |
| 1.7 | Hương phụ trách khách nào | 3 / S, Q | `customers` lọc `assigned_sales_id.username`, tháng 11 → 0 | 0 (cũng 0 toàn thời gian) | không phụ trách khách nào | Đúng |
| 2.1 | bao nhiêu sản phẩm được bán | 3 / S, Q | `product_ownerships` đếm tháng 11 → 34 | 34 (27 nếu bỏ khách nội bộ) | 34 (giao cho khách) | Đúng, nêu định nghĩa; không tách khách nội bộ |
| 2.2 | model bán chạy nhất | 3 / S, Q | dimensions `product_item_id.product_id.code/name`, `count desc`, limit 1 → F54 | F54 = 13 | F54, 13 máy | Đúng; limit 1 che hòa hạng. LLM chèn `[S1]`, guard bỏ |
| 2.3 | những ai mua | 4 / S, Q, Q | list 34 dòng sở hữu → LLM chép 21 UUID vào `customers id in` → 21 | 21 khách | liệt kê 21 khách | Đúng số; câu dẫn lộn ("khách mua sản phẩm bán chạy nhất…"), có khách nội bộ, 16,7 s, 1051 token ra |
| 2.4 | sản phẩm bán ít nhất | 4 / Q✗, S, Q✗, (chốt) | đường join tự nghĩ `products.code`, `product_items.product_id.code` → từ chối 2 lần | 10iV, 10iVE, F10T = 0; 6AH, 6AVE = 1 | "chưa lấy được phần model", hỏi lại | **Không trả lời** (LC-9, LC-10) |
| 2.5 | tổng công ty bao nhiêu khách | 3 / S, Q | `customers` đếm, `neq spam` → 563 | 563 (568 gồm 5 spam) | 563, không tính spam | Đúng |
| 2.6 | khách có tài khoản portal | 4 / S, Q, Q | `auth_users ref_id not_null` → 38; LLM chép 38 UUID vào `customers id in` → 31 | 31 | 31 khách, liệt kê 31 | Đúng; 21,6 s, 1401 token ra (chép UUID); kèm khách test |
| 2.7 | trừ khách bị xóa hoặc spam | 5 / Q✗, S, Q, Q, (chốt) | Q✗ join sai; Q liệt kê 50 khách đầu theo `code`; Q `auth_users` 38 | 31 | liệt kê 10 khách đầu (C000001–10) là khách có portal, "tổng 563, 38 có portal" | **Sai**: dữ liệu không liên quan trình bày như câu trả lời (LC-9, LC-10) |
| 2.8 | phiếu hỗ trợ tháng này, chưa gán/đã gán | 3 / S+Q+Q✗, Q | `support_cases` đếm → 2; `support_assignments` theo `is_current` → 1 | 2 / 1 / 1 | 2 phiếu, 1 đã gán, 1 chưa (2−1) | Đúng; suy ra bằng phép trừ, lọc theo ngày tạo của assignment chứ không theo phiếu |
| 3.1 | bao nhiêu lượt hỗ trợ kỹ thuật | 4 / S, Q✗, Q | `support_cases` đếm → 2 (lần đầu đặt ngày vào `filters`) | 2 phiếu; 1 buổi 1-1 31 phút | 2 lượt | Đúng nếu "lượt" = phiếu; không nêu giả định |
| 3.2 | ai là người hỗ trợ | 4 / S, Q, Q | `support_assignments` tháng 11 → 1; `user_profiles` → tên | 1 phiếu có người, 1 chưa gán | "1 lượt…, người hỗ trợ là Giang" | Một phần: bỏ phiếu chưa gán, mâu thuẫn "2 lượt" lượt trước |
| 3.3 | thông tin khách hàng là gì | 4 / S, Q, Q | `support_cases` list → 2; `customers id in [id phiếu]` → 0 dòng | khách = `created_by` (tài khoản portal) → `auth_users.ref_id` | "phiếu không liên kết khách hàng cụ thể" | **Sai**: truyền id phiếu làm id khách, rỗng bị kết luận là "không có" (LC-11) |
| 3.4 | bao nhiêu người đã mua F54 | 4 / S, Q, Q | `products code eq F54` → id; `product_ownerships count_distinct owner`, `is_current` → 30 | 30 | 30 | Đúng; thừa một bước tra id (join `product_item_id.product_id.code` làm được trong 1 query) |
| 3.5 | bao nhiêu người đã kích hoạt F54 | 3 / S, Q | `product_ownerships` theo mã F54, `deleted_at is_null` → 30 dòng | 30 (62 máy đều `active`) | 30 đã kích hoạt | Số đúng do trùng: không dùng `product_items.activated_at/status` (LC-11) |
| 3.6 | khách tên chawanthat? ai phụ trách | 3 / S, S, Q | `customers full_name contains` → 0 | 0 ở tên, công ty, email, ghi chú, tài khoản | không có | Đúng; chỉ tìm `full_name` |
| 3.7 | tháng này khách nào chưa liên hệ/chưa gán | 3 / S, Q ‖ Q | 2 query song song: `last_contact_at is_null` → 0; `assigned_sales_id is_null` → 1 | 0 / 1 (C… tạo 03/11) | 0 chưa liên hệ; 1 chưa gán, nêu tên và ngày | Đúng |
| 3.8 | tin nhắn đang chờ | 3 / S, Q | `support_waiting_messages status=waiting` → 3 | 3 `waiting`, cả 3 `staff_deleted_at` có giá trị (0 trong hộp thư nhân viên) | 3 tin, nêu tiêu đề | Đúng theo `status`; bằng chứng cho LC-6 |

## Luồng xử lý đã quan sát

1. **Nạp ngữ cảnh.** System prompt 11,1k–12,5k ký tự (~5,4k–6,4k token) cộng lịch sử tối đa 3 lượt (chỉ văn bản hỏi/đáp, không
   có tool call hay dòng dữ liệu) và `<session_state>` từ `facts`. Prompt gửi lại ở mọi bước LLM.
2. **Bước 1 hầu như luôn là `crm_schema`** (21/23 lượt; ~36,7 s trên tổng ~180 s) dù schema đã cache ở phía server. Có lượt
   gọi `crm_schema` và `crm_query` song song trong cùng bước (1.2, 2.8, 3.7): query chạy khi LLM chưa đọc schema.
3. **Dựng `crm_query`.** LLM đưa `RawQuery` (dataset, mode, select, filters, `date_range` preset/tháng/năm). `compile` biến
   thành body CRM: đổi kỳ trong `filters` thành `date_range` (ghi `ignored`), thêm filter mặc định `customer_type neq spam`,
   quy "tháng này" ra ngày theo `Asia/Ho_Chi_Minh` (`this_month` đến hết hôm nay 28/11; `month=11` đến 30/11).
4. **Kiểm trước khi gửi.** Cột/đường join sai bị từ chối ngay (3–1000 ms, không chạm CRM) với thông báo kèm gợi ý
   ("join through product_item_id, e.g. …"). 6 lần từ chối: 3 lượt tự sửa ở bước sau (1.2, 2.8, 3.1); 3 lần không sửa được (2.4 ×2,
   2.7).
5. **Dữ liệu SQL trả về.** CRM trả `rows` (+ `totals`); mode list gửi thêm query đếm để có `total`. Số `returned`/`total` trong
   audit trùng số gọi trực tiếp ở mọi lượt kiểm được (24, 34, 563, 38→31, 30, 3...).
6. **Chốt.** Khi đã có dữ liệu LLM trả lời ngay (21 lượt). Dừng sớm: `plateau` (2.4), `budget` (2.7) → bước chốt `tool_choice=none`.
7. **Ghi nhận.** `facts` giữ id + nhãn thực thể (khách mới nhất, nhân viên, phiếu) qua lượt, hiệu quả ở 1.3–1.4 (UUID khách) và
   3.2. Không giữ tập id nhiều dòng hay hình dạng query đã thành công.

## Phần đã xử lý đúng

- Số đếm, lọc kỳ, múi giờ (22/11 18:54Z → ngày 23/11), mặc định loại spam và bản ghi xóa mềm/gộp; số khớp CRM gọi trực tiếp.
- Truy vấn nhiều bước bằng UUID (1.5: tên → id → đếm; 3.2: phiếu → nhân viên → tên); không lọc theo tên người khi có id.
- Join dạng đường dẫn (`product_item_id.product_id.name`, `assigned_sales_id.username`) và `count_distinct` (3.4).
- Lỗi argument được báo kèm gợi ý, 3/6 lần tự sửa trong một bước; call song song (2.8, 3.7); guard trích nguồn bỏ `[S1]` bịa (2.2).
- Giả định ghi trong câu trả lời ở nhiều lượt ("không tính spam", "giao cho khách"); trả lời "không có" đúng khi dữ liệu thật rỗng (1.7, 3.6, 3.7).
- Trace, audit, `AgentStep` nhất quán nhau (số bước, tool_errors, `final_reason` trên root); `tool_errors` đánh dấu đúng 5 lượt có lỗi.

## Phần còn nghẽn và cần cải thiện

| ID | Vấn đề (bằng chứng) | Hướng |
|---|---|---|
| LC-9 | `plateau` cắt sau 2 lỗi argument *sửa được* ở bước cách nhau, dù thông báo thứ hai đã nêu đúng cách sửa (2.4: dùng ~4/5 bước, 3/8 tool). `budget` 30000 cắt ở 2.7 sau bước 4 (đã vào 33,5k) trước khi join, rồi bước chốt trả lời bằng dữ liệu khác câu hỏi | Không tính lỗi trong `repairable_errors` vào `plateau` khi còn bước; trần token tính theo phần tăng thêm (prompt hệ thống ~6k gửi lại mỗi bước), hoặc nâng trần; bước chốt `budget` phải nói rõ dữ liệu nào chưa lấy được thay vì dùng kết quả lệch câu hỏi |
| LC-10 | Câu nối tiếp mất dữ liệu: lịch sử chỉ có văn bản; `facts` có id người nhưng không có tập id khách của 2.6 hay đường join đã chạy ở 2.2. 2.7 làm lại từ đầu, 2.4 đoán sai đường join dù 2.2 vừa chạy đúng | Lưu vào `facts`/lịch sử một dòng "query đã thành công" (dataset, đường dẫn cột, điều kiện) và tên tập id lớn; LLM tham chiếu thay vì chép lại |
| LC-11 | Chọn sai nguồn hoặc khoá rồi coi kết quả rỗng/thiếu là sự thật: 1.3 (chỉ `activities`, bỏ `contact_messages.message`, `customers.notes`), 3.3 (id phiếu dùng làm id khách), 3.5 ("kích hoạt" = `product_ownerships` thay vì `product_items.activated_at/status`) | Guide: bảng định tuyến cho "vấn đề liên hệ", "khách của phiếu" (`created_by` → `auth_users.ref_id`), "kích hoạt"; kết quả rỗng khi tra bằng `id in` mà các id lấy từ bảng khác thì tool/guide nhắc kiểm lại khoá |
| LC-12 | Danh tính nhân viên: 1.4, 1.6 không lọc role khác `customer`, trả username (email đăng nhập, có Gmail cá nhân) thay vì họ tên; 2.1/2.3 "bán/mua" tính cả khách nội bộ (7/34 dòng). 1.6 đúng nhờ chỉ tìm `first_name` (không dính "Phương") | Guide: hiển thị `first_name`/`last_name`, không in email nhân viên; câu "trong công ty có ai…" join `user_roles` loại `customer`; nêu khách nội bộ khi tính bán |
| LC-13 | Chi phí/độ trễ: bước đầu `crm_schema` ở 21/23 lượt (~20% thời gian); LLM chép tay danh sách UUID (2.3, 2.6: 7,5–13 s, ~1000 token ra, nguy cơ chép sai); `crm_schema` chạy song song `crm_query` (1.2, 2.8) nên query sai cột | Nhúng bản tóm tắt cột các bảng hay dùng vào prompt (hoặc tool chạy schema trước query), cho phép query tham chiếu tập kết quả lượt trước (`in` từ kết quả), hoặc join bằng đường dẫn khi có quan hệ |
| LC-6 | 3.8: 3 tin `waiting`, cả 3 đã bị nhân viên ẩn (`staff_deleted_at`); agent trả 3 | Chờ Toma chốt định nghĩa "tin chờ" |
| – | Câu trả lời ngắn không đối chiếu với số đã nói ở lượt trước (3.2 "1 lượt" sau "2 lượt"); `limit 1` che hòa hạng (2.2); `select` thừa `phone`, `email` (1.2) gửi tới nhà cung cấp LLM | Guide: đối chiếu số đã nêu; "nhiều nhất/ít nhất" lấy top-N có hòa hạng; chỉ chọn cột cần |

Chưa kiểm: eval `run_crm_agent_eval.py` (G1), phiên chạy qua HTTP/SSE thật và lưu `chat_traces`; `usage_by_model` chỉ có từ trace trong tiến trình.
