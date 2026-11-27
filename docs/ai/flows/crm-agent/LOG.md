# Nhật ký luồng crm-agent

Nhật ký phát triển, **mục mới nhất ở trên**. Chỉ thêm mục mới, không sửa mục cũ; nếu mục
cũ sai, thêm mục mới đính chính. Sau khi thêm mục, viết lại [STATE.md](STATE.md).
Mẫu mục: [../_template/LOG.md](../_template/LOG.md).

Các mục tới 2026-11-10 (nguyên văn từ `current-state.md` và `architecture.md`):
[LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md). Các mục 2026-11-10 đến 2026-11-19: [LOG-archive-2026-11-19.md](LOG-archive-2026-11-19.md).
Các mục 2026-11-20 từ gói A trở về trước: [LOG-archive-2026-11-20.md](LOG-archive-2026-11-20.md).

## 2026-11-27 · Cột người không khoá ngoại có hướng dẫn lọc riêng; `customer_id` tin nhắn chờ là ID tài khoản (SCH-2) · loại: kiểm chứng, thay đổi

- Vấn đề: `person_filter` chỉ liệt kê cột có quan hệ sống tới `auth_users`, nên `handled_by` v.v. của tin nhắn chờ không
  có hướng dẫn; LLM dựng `handled_by.username` và bị `check_path` chặn. LC-5: nghĩa `customer_id` của tin nhắn chưa rõ.
- Kiểm chứng (CRM dev, token của Toma, chỉ đọc, chỉ in số đếm; mẫu tối đa 50 dòng khác null, 1–12 giá trị khác nhau mỗi
  cột): 11 cột "User who…" khớp 100% `auth_users.id` (`support_waiting_messages` created_by/handled_by/assigned_to/
  assigned_by; `support_waiting_message_replies` author_id/recalled_by; `support_waiting_message_events` actor_id/target_id,
  mẫu target_id toàn sự kiện `assigned`; `manualhub_activities.actor_id`; `manualhub_documents` author_id/submitted_by_id).
  `support_waiting_messages.customer_id`: 5/5 khớp `auth_users.id`, 0/5 khớp `customers.id`. Không kiểm được (bảng/cột trống):
  `product_item_recall_requests` requested_by/confirmed_by/cancelled_by/customer_id, `support_messages.recalled_by`.
- Quyết định (duyệt: Toma, 2026-11-27; căn cứ: số đo trên): cấu hình 11 cột trong `hints.PERSON_COLUMNS_WITHOUT_FK`; không
  đưa 4 cột chưa kiểm vào; ghi chú `support_waiting_messages` tách phần đã đối chiếu (`customer_id` = tài khoản, không phải
  `customers.id`; `product_item_id.customer_id` là khách đang giữ máy, có thể khác khách lúc phát sinh) khỏi đường chưa
  kiểm (`auth_users.ref_id`). Không đổi guide `crm_query` (tránh tăng token mỗi bước); không ghi chú cho
  `product_item_recall_requests` vì chưa có chứng cứ.
- File: `reporting/raw/hints.py` (`PERSON_COLUMNS_WITHOUT_FK`, ghi chú bảng), `tools/crm_schema.py` (`person_filter` gồm
  cả cột không khoá ngoại; cột nào CRM thêm khoá ngoại thì tự chuyển nhóm); test `test_crm_query_tool.py` (+5).
- Kiểm chứng: `pytest tests` → 1314 passed, 14 skipped, 7 failed có sẵn (cùng 7 lỗi như mục SCH-1).
- Ảnh hưởng contract/cấu hình: `crm_schema.person_filter` có thêm câu cho 5 bảng; không đổi route, SSE, biến môi trường.
- Chưa kiểm / mở tiếp: lượt agent thật với câu "nhân viên X xử lý bao nhiêu tin chờ"; 4 cột chờ dữ liệu; đường
  `auth_users.ref_id`; hỏi CRM `support_cases.document_id`.

## 2026-11-27 · `crm_schema` không còn cắt mô tả cột của CRM: trần 160 → 300 ký tự (SCH-3) · loại: thay đổi

- Vấn đề: trần 160 ký tự cắt 14 mô tả của CRM (dài nhất 285), ví dụ `product_ownerships.deleted_at`, `stock_movements.type`,
  `customer_logs.action`; phần bị cắt thường là nghĩa các giá trị của cột.
- Thay đổi (Toma yêu cầu thực hiện SCH-3, 2026-11-27): `MAX_COLUMN_NOTE_CHARS` 160 → 300 (`tools/crm_schema.py`). Đo offline
  trên schema sống đã lưu (tiktoken o200k, `describe_table`): cả 116 bảng 35952 → 36054 token (+102, +0,3%); 4 bảng
  hay dùng 3203 → 3212; một call 4 bảng nặng nhất 3624 → 3633. Không đổi `referenced_by` (giữ 12) vì chú thích của
  `auth_users` đã hướng dẫn lấy bảng con làm bảng gốc.
- File: `tools/crm_schema.py`; test: `test_crm_query_tool.py` (thêm 1, sửa 1 test cũ đang giả định trần 160); README mục
  `crm_schema`.
- Kiểm chứng: `pytest tests` → 1309 passed, 14 skipped, 7 failed có sẵn (cùng 7 lỗi như mục SCH-1). Chưa đo token một lượt
  agent thật; mức tăng ≤ ~10 token/call nên không đụng trần lượt 30000.
- Chưa kiểm / mở tiếp: SCH-2 chờ Toma/CRM xác nhận `customer_id`.

## 2026-11-27 · SCH-1 kiểm trên CRM dev: code cũ chặn nhầm `purchase_orders.org_id`, code mới qua được · loại: kiểm chứng

- Kiểm chứng (token của Toma, chỉ đọc): gọi tool `crm_query` thật, cache rỗng, `purchase_orders` select
  `code, status, org_id.name`, limit 1. Code cũ (bỏ SCH-1): `tool_invalid_args` "purchase_orders has no relation org_id",
  không có lần gọi CRM nào. Code mới: `ok`, tải schema sống của `purchase_orders` (1 lần), CRM chấp nhận query
  (không 400).
- Giới hạn: query trả 0 dòng với token này (total 0), nên chưa thấy giá trị `org_id.name`; không in dữ liệu.
  Chưa thử qua bảng join thứ hai trên CRM thật (đã có test fake).

## 2026-11-27 · `crm_query` tải schema sống dọc đường dẫn khi index tĩnh thiếu khoá ngoại (SCH-1) · loại: thay đổi

- Vấn đề: `relation_target` rơi về index tĩnh với bảng chưa cache, nên khoá ngoại CRM mới thêm (21 bảng lệch, mục dưới)
  bị `check_path` báo "has no relation" ngay ở lần biên dịch đầu, trước cả bước tải schema bảng gốc.
- Thay đổi (Toma yêu cầu thực hiện SCH-1, 2026-11-27): khi lần biên dịch đầu báo "has no relation", `crm_query` đi từng
  đoạn khoá ngoại của các đường dẫn, tải schema sống của bảng chưa cache (tối đa 6, không tải bảng bị chặn, lỗi tải
  bỏ qua), rồi biên dịch lại đúng một lần; không tải được gì mới thì giữ lỗi cũ. Chỉ chạy ở nhánh lỗi nên query hợp lệ
  không tốn thêm lần gọi CRM. Phương án sinh lại `schema_index.py` chưa làm (cần dump mới từ CRM). Chưa xử lý chiều ngược:
  khoá ngoại đã bị CRM bỏ vẫn lọt qua `check_path`, CRM trả 400 → `crm_query_invalid`, sửa được như trước.
- File: `tools/crm_query.py` (`load_path_schemas`, `query_paths`, `MAX_PATH_SCHEMA_LOADS`); test mới trong
  `tests/chatbot/test_crm_query_tool.py` (5: khoá ngoại mới ở bảng gốc, ở bảng join, không có ở cả hai, tải lỗi, query
  thường không tải thêm); `api_guidelines.md` và README (thuộc tính span `path_schemas`).
- Kiểm chứng: `pytest tests\chatbot\test_crm_query_tool.py` → 88 passed; `pytest tests` → 1308 passed, 14 skipped, 7 failed
  có sẵn (cùng 7 lỗi khi bỏ thay đổi này: `test_cancelled_turn`, `test_chat_routes`, `test_crm_agent_flow`, 3 test
  `test_sources`, `test_documents_api`; baseline 1303 passed). Chưa kiểm trên CRM thật.
- Ảnh hưởng contract/cấu hình: chỉ thêm thuộc tính trace `path_schemas`; không đổi route, SSE, biến môi trường.
- Chưa kiểm / mở tiếp: thử một query qua khoá ngoại mới trên CRM dev (ví dụ `purchase_orders.org_id`,
  `goods_receipts.supplier_id`) để xác nhận lỗi cũ có thật và cách mới qua được; chưa dedupe request schema song song;
  SCH-2, SCH-3 chờ Toma duyệt.

## 2026-11-27 · Schema sống của CRM: mô tả đủ 100%, nhưng index tĩnh lệch 21 bảng (không phải 13) và cột không khóa ngoại thiếu bảng đích (SCH-1…4) · loại: kiểm chứng, đánh giá

- Vấn đề: chưa có số đo về chất lượng thông tin `crm_schema` đưa cho agent (mô tả bảng/cột, khóa ngoại), STATE chỉ
  ghi "index tĩnh lệch 13 bảng" từ 2026-11-16.
- Kiểm chứng: script đọc-only gọi `GET /reports/datasets` + `GET /reports/tables/{t}` cho 116 bảng truy vấn được trên
  CRM dev, token của Toma (dán trong chat, dùng một lần qua biến môi trường, không lưu) → 116 ok, 0 lỗi; không gọi
  `/reports/query`, không có dòng dữ liệu. Số đo và đánh giá đầy đủ: [báo cáo](../../reports/crm_schema_audit_2026-11-27.md).
- Số đo chính: mô tả bảng 116/116; mô tả cột 926/927; 276 khóa ngoại sống (index tĩnh 253); lệch index 21 bảng
  (19 lệch thật, tập trung Mua hàng/kho, Sản xuất); 45 cột `*_id`/`*_by` không khóa ngoại, chỉ 6 mô tả nêu tên bảng đích;
  13/116 bảng có ghi chú trong `TABLE_NOTES`; 14 mô tả dài hơn trần cắt 160 ký tự.
- Đính chính: mục 2026-11-16 và STATE ghi "13 bảng lệch"; số đo hôm nay là 21 (19 lệch thật). Mô tả của CRM tốt hơn
  nhận định trước đó ("thiếu mô tả"): phần thiếu là tên bảng đích của cột không khóa ngoại và ghi chú nghiệp vụ.
- Đề xuất (chờ Toma duyệt, chưa làm; chi tiết trong báo cáo): SCH-1 tải schema sống cho các bảng dọc đường dẫn
  join (hiện `relation_target` rơi về index tĩnh với bảng đích chưa cache); SCH-2 hint bảng đích cho cột không khóa
  ngoại, cần Toma/CRM xác nhận `customer_id` của `support_waiting_messages`/`product_item_recall_requests` trỏ
  `customers` hay `auth_users`; SCH-3 nâng trần cắt mô tả cột 160 → ~300; SCH-4 đính chính số bảng lệch (đã làm).
- File: `docs/ai/reports/crm_schema_audit_2026-11-27.md` (mới), `flows/crm-agent/{LOG,STATE}.md`,
  `flows/crm-agent/crm-reporting-api-requests.md`, `docs/ai/current-state.md`. Không đổi code.
- Chưa kiểm / mở tiếp: ảnh hưởng của lệch index lên query qua bảng đích (suy từ code, chưa tái hiện bằng query thật);
  `person_filter` bỏ qua cột người không khóa ngoại (suy từ code); CRM production chưa đo; Toma duyệt SCH-1…3.

## 2026-11-20 · Tổng hợp ngày: Đợt 1 bước 1–3 và LC-2/4/7 đã merge; trần token lượt môi trường kiểm thử 30000 · loại: quyết định, tài liệu

- Quyết định: Toma đặt `AGENT_TURN_INPUT_BUDGET=30000` ở môi trường kiểm thử (`.env.example` của Toma, chưa commit);
  mặc định code giữ 40000 (`0561487`); tinh chỉnh tiếp theo kết quả kiểm thử (duyệt: Toma, 2026-11-20; căn cứ: lượt
  CRM 3 bước ~20k, 4 bước ~30k token vào, lần kiểm 09:57).
- Tổng hợp luồng xử lý hiện tại, 7 quyết định trong ngày, kết quả kiểm thử (so sánh C1–C7; 7 câu CRM 1/7 → 5/7),
  chi phí và vấn đề mở: [báo cáo 2026-11-20](../../reports/crm_agent_status_2026-11-20.md). Quyết định liên luồng
  về context phiên ghi ở `decisions.md` (D-015).
- Viết lại STATE theo trạng thái trên `0561487`; dòng crm-agent trong `current-state.md`; mục ngắn ở chat-platform
  và website-qa (ContextLoader chỉ đọc 10 lượt gần nhất, `conversation_state.facts`).
- Chưa kiểm / mở tiếp: chạy lại 7 câu sau LC-7 với trần 30000 khi tunnel CRM hoạt động lại; LC-8, LC-6 chờ Toma.

## 2026-11-20 · Trần token lượt 40k; bước chốt khi hết lượt gọi không còn nói thiếu dữ liệu (LC-7) · loại: thay đổi

- Vấn đề: lượt thật 09:57 (mục dưới): câu 5, 6 dừng `budget` ở ~21–24k vì trần 15k, và chỉ dẫn bước chốt ("… mà chưa
  đủ kết quả", khung "phần chưa lấy được") khiến LLM nói sai "chưa lấy được" và hỏi lại dù dữ liệu đủ.
- Thay đổi (Toma duyệt 2026-11-20): `AGENT_TURN_INPUT_BUDGET` mặc định 15000 → 40000 (lượt CRM 3 bước ~20k, mỗi bước
  ~6–8k). Lý do `budget` nêu trung tính ("đã dùng hết ngân sách gọi tool"). Với `budget`/`limit`, chỉ dẫn đặt điều
  kiện trước: kết quả đã đủ thì trả lời bình thường, không nhắc giới hạn, không nói thiếu, không hỏi lại; chỉ khi thiếu
  mới theo khung. `ambiguous`/`plateau` giữ khung cũ.
- File: `agent/prompts.py`, `core/config.py`, `agent/runner.py`; test `test_agent_loop_control.py` (+1).
- Kiểm chứng: `pytest tests` → 1165 passed, 14 skipped, 1 failed có sẵn (CSV CRLF). Chưa kiểm thật.
- Ảnh hưởng cấu hình: mặc định mới; `.env` đang đặt `AGENT_TURN_INPUT_BUDGET=15000` thì phải sửa tay.
- Chưa kiểm / mở tiếp: hỏi lại câu 5, 6; LC-8, LC-5, LC-6.

## 2026-11-20 · Kiểm lại 7 câu sau LC-2/LC-4: thử lại cứu được lượt hết giờ, gợi ý cột được LLM tự sửa; trần token lượt 15k quá thấp · loại: kiểm chứng

- Dữ liệu: phiên `45efd790…` 09:57–09:59 UTC, backend `a8da3c9`, gpt-4.1-mini; đối chiếu Reporting API (tunnel CRM
  offline từ 10:00, chưa đối chiếu được tên sale ở câu 6).
- 5/7 có số liệu đúng (trước: 1/7): 18 tin chờ (định nghĩa "mọi tin", LC-6); 7 tin mới nhất; 2 phiếu tháng 11 đều
  `closed`; 5 khách mới nhất đúng thứ tự (C000612…C000608) kèm sale; "khách thứ 2" = C000611, 0 thiết bị (ordinal
  của facts dùng đúng).
- LC-2: 1 lần hết giờ (câu 1, bước 2) có `timeout_phase=read` (request đã tới OpenAI, chờ phản hồi 19 s); thử lại
  xong 1,5 s (`provider_processing_ms` 863). Nguồn: phía OpenAI, không phải mạng hay CRM. 20 lần gọi còn lại 0,7–3,4 s.
- LC-4: câu 6 `name` bị chặn trước CRM với gợi ý `full_name`; câu 5 `created_at` đặt trong filters bị chặn; cả hai
  LLM tự sửa ở bước sau, không cần `forced_repair`.
- Sai 1 (câu 3, 4): lọc `title eq "<nội dung>"` thay vì `content`; 0 dòng nên kết luận "không tìm thấy". Facts có
  id của tin #3 nhưng **không có nhãn**: lượt liệt kê chỉ chọn `content` (không lưu vào facts) nên nhân viên gọi
  bằng nội dung thì LLM không khớp được.
- Sai 2 (câu 5, 6): `final_reason=budget` vì token vào cộng dồn 21–24k > `AGENT_TURN_INPUT_BUDGET=15000`; một lượt
  CRM 3 bước đã khoảng 20k (mỗi bước ~6–8k vì guide). Khung bước chốt khiến LLM nói sai "chưa lấy được…" và hỏi lại
  thừa dù dữ liệu đủ.
- Mở tiếp: (LC-7) nâng trần token lượt (đề xuất 40k) và sửa chỉ dẫn bước chốt khi dừng vì ngân sách; (LC-8) nhãn
  cho bản ghi không có cột tên/tiêu đề trong lượt liệt kê; LC-5, LC-6.

## 2026-11-20 · LLM hết giờ được đo và thử lại; lỗi cột bị chặn trước CRM, kèm gợi ý, và bắt sửa một lần (LC-2, LC-4) · loại: thay đổi

- Vấn đề: lượt thật 2026-11-20 (mục dưới): 4 lần gọi gpt-4.1-mini treo đúng 20 s (gửi lại cùng nội dung xong
  2–5 s); LLM đoán cột (`customers.name`, `product_ownerships.customer_id`) rồi trả lời ngay, không sửa.
- Nguồn LC-2: span hết giờ là `llm.chat_tools`, không phải tool CRM; client OpenAI để mặc định SDK (timeout 600 s,
  tự thử lại 2 lần) nên runner cắt ở 20 s không biết là OpenAI chậm, 429 hay mạng.
- Thay đổi (Toma duyệt hướng 2026-11-20, tham khảo `ModelRetry` của Pydantic AI, `sql_db_query_checker` của
  LangChain; không dùng `enum` cột động vì làm mất prompt cache):
  - LC-2: `OpenAIProvider(tool_call_timeout_s=AGENT_LLM_TIMEOUT_S − 1, max_retries=0)` cho `chat_complete_tools`;
    span ghi `provider_request_id`, `provider_processing_ms`, `timeout_phase` (connect/read). 429/5xx/mất kết nối →
    `ProviderTransientError`. Runner thử lại **một lần** mỗi bước (kể cả bước chốt) khi hết giờ hoặc lỗi tạm thời,
    nếu deadline còn đủ; hết lượt thử ở bước chốt thì ném lỗi gốc như trước.
  - LC-4 (chính): `crm_query` tải schema sống của bảng gốc nếu chưa cache, `compile_raw(known_columns=…)` báo
    `tool_invalid_args` khi cột không có, kèm cột gần đúng (`name` → `full_name, company_name`; `customer_id` →
    `owner_customer_id`) và danh sách cột; không gửi CRM. Chỉ dùng schema sống (index tĩnh có thể lệch); không tự sửa.
  - LC-4 (lưới an toàn): `ToolSpec.repairable_errors` (mặc định `tool_invalid_args`; `crm_query` thêm
    `crm_query_invalid`). LLM trả lời ngay sau lỗi đó mà chưa gọi lại thành công → bỏ câu trả lời, chèn `REPAIR_NOTE`,
    một bước `tool_choice=required`; chỉ một lần mỗi lượt (vẫn lỗi thì C1 dừng `plateau`).
- File: `providers/{base,openai}.py`, `agent/{runner,prompts}.py`, `tools/{base,crm_query}.py`,
  `reporting/raw/compile.py`, `core/config.py` (`agent_request_timeout_s`), `main.py`; test mới
  `test_agent_lc_fixes.py` (13).
- Kiểm chứng: `pytest tests` → 1164 passed, 14 skipped, 1 failed có sẵn (CSV CRLF). Chưa kiểm trên server thật.
- Ảnh hưởng contract: thuộc tính trace mới (api_guidelines mục trace); không đổi route, SSE, biến môi trường.
  Request tool-calling không còn được SDK tự thử lại ngầm (runner thử lại, thấy được trong trace).
- Chưa kiểm / mở tiếp: chạy lại 7 câu; khi còn hết giờ, tra `provider_request_id` trên OpenAI Dashboard; LC-5, LC-6.
