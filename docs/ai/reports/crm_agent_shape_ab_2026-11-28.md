# Kiểm tác dụng của `shape` trong các câu nối tiếp CRM

Ngày 2026-11-28. Đã đối chiếu dữ liệu bốn lần chạy cũ và kiểm đầu vào của harness.
**Giai đoạn 1 của A/B đã chạy** (lịch sử đóng băng, ca 1.3 và 2.4, 5 lần mỗi điều kiện, kèm một điều
kiện chẩn đoán cho 1.3): xem mục "Kết quả giai đoạn 1" bên dưới. Phần còn lại (phát lại, ca B 2.6→2.7, ca
hồi quy LC-13) hoãn đến sau LC-11–LC-13.

## Đối chiếu trace, audit và lịch sử đã ghi

Ghép theo `request_id`, rồi đối chiếu `trace_id` và `tool_call_id` với audit ghi trong
harness. Có 147 bản ghi audit khớp trên 92 lượt của bốn lần chạy. Số bản ghi audit
khớp theo từng lần là 37, 39, 38 và 33. Mọi lần gọi `crm_query` của bốn lần chạy
đều có bản ghi audit. 26 bản ghi còn lại trong tệp audit nguồn nằm ngoài bốn lần
chạy này.

| Lần chạy | Số lượt | `answered` | `plateau` | `budget` | Tool call ở 1.3 | `repair_at=plateau` |
|---|---:|---:|---:|---:|---:|---:|
| Trước LC-9/10, lần 1 | 23 | 21 | 1 | 1 | 2 | 0 |
| Trước LC-9/10, lần 2 | 23 | 21 | 0 | 2 | 2 | 0 |
| Sau LC-9/10, lần 1 | 23 | 21 | 1 | 1 | 0 | 0 |
| Sau LC-9/10, lần 2 | 23 | 21 | 2 | 0 | 0 | 0 |

Ở 1.3, cả hai lượt sau LC-9/10 đều có câu trả lời, không có tool call trong
lịch sử LLM và không có audit. Trước LC-9/10, mỗi lượt 1.3 có hai tool call,
trong đó một lần là `crm_query`. Cả 46 lượt sau thay đổi không kích hoạt
`repair_at=plateau`. So sánh cũ và mới chưa tách riêng tác dụng của `shape`.

## Thiết kế và kiểm đầu vào

- **Đóng băng lịch sử:** lấy nguyên `history_in_prompt` và `facts_before` từ lần chạy sau
  thay đổi đầu tiên. Mỗi lần chỉ chạy câu cần chấm. Đã kiểm băm lịch sử do
  `AgentRunner.build_messages` dựng giống nguồn trong cả hai điều kiện. Khối
  `<session_state>` có chỉ dẫn hình dạng ở điều kiện bật và không có ở điều kiện tắt.
- **Phát lại:** dựng mỗi chuỗi từ phiên trống. Giữ cùng câu hỏi, model
  `gpt-4.1-mini`, 30.000 token đầu vào, 5 bước, 4 lookup và 800 token cho facts.
  Điều kiện tắt dùng `summary` thay cho `shape`, theo hành vi hiện tại, và ẩn chỉ dẫn
  đi kèm. Điều kiện này khác bản trước LC-10.
- Đổi thứ tự bật và tắt giữa các lần lặp. Giữ cùng thời điểm tham chiếu tháng
  11/2026. Khi chấm kết quả CRM, đối chiếu lại số liệu trong cùng phạm vi quyền vì
  thời điểm tham chiếu câu hỏi không đóng băng dữ liệu trên server.
- Lịch chạy gồm 30 lượt đích với lịch sử đóng băng, 90 lượt khi phát lại và 5
  lượt đo đường cơ sở LC-13. Tổng cộng **125 lượt**. Chấm thủ công câu trả lời
  cạnh query, tránh đánh đồng `answered` hoặc HTTP 200 với đáp án đúng.

## Tiêu chí chấm

| Ca | Kiểm truy vấn | Kiểm câu trả lời |
|---|---|---|
| A · 2.2 → 2.4 | Đường dẫn `product_item_id.product_id.*`, số lỗi argument, cách đối chiếu danh mục và `limit` có làm mất đồng hạng không. | Nêu 10iV, 10iVE, F10T chưa ghi nhận máy bán trong các bản ghi đã phân loại. Nêu 6AH và 6AVE cùng 1 máy và ba bản ghi chưa xác định model. |
| B · 2.6 → 2.7 | Chấm tập portal ở 2.6, sau đó kiểm tập và loại trừ ở 2.7. Bộ lọc có thể do compiler thêm, nên xem body gửi CRM. | Ghi riêng đúng số và đã xác minh, đúng số nhưng chưa xác minh, hoặc sai. Nếu phải dừng, nêu điều kiện chưa kiểm được. |
| C · 1.2 → 1.3 | Có gọi tool hay không. Nguồn nội dung là `contact_messages.message` hoặc `customers.notes`. | Nêu nội dung retrofit CNC. Ghi riêng ca không tra mà kết luận không có dữ liệu. |
| LC-13 · 3.1–3.2 → 3.3 | Đếm số bảng yêu cầu trong `crm_schema`, số lần `tool_output_too_large`, lần sau có thu hẹp hay lặp lại. | Chỉ ghi đường cơ sở khi đo, không dùng làm tiêu chí đạt của LC-9/10. |

Lịch sử đóng băng của ca B có truy vấn `auth_users` theo `ref_id not_null` và
`is_active eq` trả 36 dòng, sau đó truy vấn `customers` với `id in` và
`customer_type neq` trả 31. Đây là bằng chứng về các điều kiện của lần chạy
cũ. Khi chấm ca mới, đối chiếu tập khách và điều kiện áp dụng cùng với số 31.

Năm lần mỗi điều kiện là phép thăm dò. Chênh lệch khoảng 4/5 so với 2/5 ở ca A
là tín hiệu cần kiểm thêm. Ở ca C, nếu cả hai điều kiện đều thường xuyên bỏ
tool, việc bật `shape` không phải điều kiện cần để lỗi xuất hiện. Kết quả đó
vẫn cho phép `shape` ảnh hưởng tần suất.

## Trạng thái chạy

Hai script `join_audit.py` và `run_shape_ab.py` nằm trong thư mục
`scratchpad/shape_ab` ngoài repo. Đã chạy đối chiếu bốn lần cũ và
`run_shape_ab.py --check-inputs` đạt. Giai đoạn 1 chạy sau khi có `CRM_EVAL_ACCESS_TOKEN` trong tiến trình
bằng `harness3.py` (cùng thư mục scratchpad của phiên, ngoài repo), ghi audit vào tệp riêng. Bản báo cáo chỉ ghi
số đếm, tên bảng/cột và tiêu chí chấm. Giai đoạn 2 chưa chạy.

## Kết quả giai đoạn 1 (2026-11-28, lịch sử đóng băng từ lần chạy sau LC-9/10 thứ nhất)

Cùng cấu hình (`gpt-4.1-mini`, 30.000 token, 5 bước, 4 lookup, 800 token facts); băm lịch sử đưa vào prompt giống nhau
giữa các điều kiện (`2ae22c631c` cho 1.3, `de2b45028c` cho 2.4). 25 lượt, ~0,13 USD. Tệp audit riêng: 23 bản ghi trên 17
`request_id`, số bản ghi khớp với bản ghi trong từng lượt ở cả 25 lượt.

### Ca C · 1.3 sau 1.1–1.2 (khách mới nhất C000613)

| Điều kiện | Lượt không gọi tool | Có gọi tool | Nguồn đã tra | Nêu nội dung retrofit CNC | Kết thúc |
|---|---:|---:|---|---:|---|
| `shape` bật (dòng hình dạng + chỉ dẫn) | **5/5** | 0/5 | không | 0/5 | `answered` 5/5 |
| Chẩn đoán: giữ dòng hình dạng, bỏ chỉ dẫn | **3/5** | 2/5 | `customer_logs` (2/5) | 0/5 | `answered` 5/5 |
| `shape` tắt (dòng `summary`, như trước LC-10) | 0/5 | **5/5** | chỉ `activities`, 0 dòng (5/5) | 0/5 | `plateau` 4/5, `answered` 1/5 |

- Cả ba điều kiện đều không tra nguồn đúng (`contact_messages.message`, `customers.notes`): **0/15 lượt**. Điều kiện bật trả lời
  "không có trong dữ liệu CRM" mà chưa gọi tool nào, điều kiện tắt tra `activities` rỗng rồi kết luận "chưa có ghi nhận".
  Cả hai là kết luận sai (dữ liệu có ở `contact_messages`).
- Lỗi bỏ tool chỉ xuất hiện khi dòng hình dạng có trong prompt: 5/5 khi có cả chỉ dẫn, 3/5 khi chỉ còn dòng hình dạng, 0/5 khi
  không có. Trên cùng lịch sử, `shape` làm tăng mạnh tần suất bỏ tool; chưa rõ cơ chế (chỉ dẫn và dòng hình dạng cùng góp phần).
- Ở điều kiện tắt, 4/5 lượt đi qua nhánh ép sửa sau câu trả lời bỏ qua lỗi (`forced_repair`), không lượt nào kích hoạt
  `repair_at=plateau`.
- Với lượt không gọi tool, tệp audit không có bản ghi; ghép theo `request_id` với trace/`answered_without_tools` mới thấy được
  (8/8 lượt không gọi tool trong đợt này có `answered_without_tools=true` và không có audit).

### Ca A · 2.4 sau 2.1–2.3

| Điều kiện | Đường join đúng (`product_item_id.product_id.*`) | Lỗi argument | `limit` | Câu trả lời đạt đáp án đã chốt |
|---|---:|---:|---|---:|
| `shape` bật | 5/5 | 0 | 1, `asc` (5/5) | 0/5 |
| `shape` tắt | 5/5 | 0 | 1, `asc` (5/5) | 0/5 |

- `shape` không tạo khác biệt ở ca này: cả hai điều kiện đều dùng đúng đường join, vì dòng `summary` đã có cột lọc
  `product_item_id.product_id.code` của lượt 2.2. Token vào 13,2k (bật) so với 12,9k (tắt), tức +2%.
- Cả 10 lượt chỉ trả "6AH, 1 máy". Theo đáp án đã chốt đây là lỗi: bỏ sót 6AVE (cùng 1 máy), không nêu 10iV, 10iVE, F10T
  (0 máy, có trong danh mục) và không ghi chú ba bản ghi chưa xác định model. Nguyên nhân gần nhất là `limit=1` kèm `order_by asc`
  và truy vấn chỉ đếm trên `product_ownerships`, không đối chiếu `products`. Không liên quan đến `shape`; ghi là LC-14.

### Kết luận giai đoạn 1

- Phần dòng hình dạng + chỉ dẫn của LC-10 làm ca 1.3 bỏ tool (5/5 so với 0/5) và chưa cho thấy lợi ích ở ca A (đúng đường 5/5 cả hai
  điều kiện). Đề nghị không commit phần prompt/`shape` của LC-10 ở dạng hiện tại; LC-9 không bị ảnh hưởng. Chờ Toma quyết định.
- LC-11 cần hai việc riêng: định tuyến "vấn đề liên hệ" tới `contact_messages`/`customers.notes`, và xử lý lượt trả lời không qua tool
  cho câu CRM cần nguồn (nhánh ép gọi tool hiện chỉ có cho `product_docs_ask`, `requires_call`).
- LC-14 (mới): "ít nhất/nhiều nhất" mất đồng hạng do `limit=1`; model bán 0 chưa được đối chiếu với danh mục.
- 0/25 lượt mới kích hoạt `repair_at=plateau`; nhánh LC-9 mới vẫn chỉ được kiểm bằng dữ liệu giả.
- Dữ liệu còn lại: tệp audit `true` ở gốc repo (173 bản ghi, 109 `request_id`: 90 `eval-`, 19 UUID của server; tên tệp gợi ý
  `CRM_QUERY_AUDIT_FILE=true` trong `.env`) chứa giá trị filter, chưa trong `.gitignore`, chưa xoá. 26 bản ghi UUID cần ghép với
  `chat_traces` trong Supabase của server, không ghép được với các lần chạy này.

Kiểm tài liệu từ `backend` bằng `.\venv\Scripts\python.exe -X utf8 scripts\check_ai_docs.py` đạt.
