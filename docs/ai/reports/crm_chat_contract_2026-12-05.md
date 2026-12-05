# Contract tích hợp CRM ↔ dịch vụ AI: `POST /chat/crm`

Ngày: 2026-12-05. Đối tượng: đội CRM backend và CRM frontend.

Tài liệu này tóm tắt contract mà dịch vụ AI đang cung cấp cho kênh CRM. Nếu có chỗ lệch, nguồn chuẩn là
[api_guidelines.md](../api_guidelines.md), mục "`POST /chat/website` và `POST /chat/crm`" và mục "Response và SSE
contract". Schema đang ở `schema_version: "1.0"`.

## 1. Mô hình tích hợp

```text
Trình duyệt CRM ──► CRM backend ──(service key, server-to-server)──► POST /chat/crm ──► SSE stream
```

- Chỉ CRM backend được gọi dịch vụ AI. Service key **không** được đưa xuống JavaScript của trình duyệt.
- Nhân viên do CRM backend tự xác thực. Dịch vụ AI tin `user_id` mà CRM gửi lên vì tin service key.
- Response là luồng SSE. CRM backend chuyển tiếp các event cho frontend, hoặc tự gom lại rồi trả cho frontend.

## 2. Input

### 2.1 Header

| Header | Bắt buộc | Mô tả |
|---|---|---|
| `Authorization: Bearer qsk_<key_id>_<secret>` | Có | Service key cấp cho integration kênh `crm` |
| `Content-Type: application/json` | Có | |
| `Accept: text/event-stream` | Nên gửi | |
| `Idempotency-Key: <uuid>` | Không | Mỗi tin nhắn mới dùng một key; retry chính request đó thì giữ nguyên key. Hiện server chỉ lưu key, **chưa chống xử lý trùng** |

### 2.2 Body

```json
{
  "schema_version": "1.0",
  "user_id": "employee_456",
  "crm_access_token": "<token CRM của nhân viên>",
  "session_id": null,
  "message": {
    "text": "Doanh số tháng này của nhân viên Minh",
    "choice_ref": {"choice_id": "3f6c…", "key": "minhnv"}
  }
}
```

| Trường | Kiểu | Bắt buộc | Ràng buộc và ý nghĩa |
|---|---|---|---|
| `schema_version` | string | Không | `"1.0"` |
| `user_id` | string | Có | 1–128 ký tự sau khi strip. Là nhân viên đang chat; phiên gắn với `user_id` này |
| `crm_access_token` | string | Không | 1–4096 ký tự. Token CRM của chính nhân viên đó. Tool CRM dùng token này làm Bearer khi gọi Reporting API, nên phạm vi dữ liệu theo quyền của nhân viên. Server không log và không lưu token. Nếu bỏ trống, tool dùng `user_id` làm Bearer |
| `session_id` | UUID \| null | Không | `null` hoặc bỏ trống nghĩa là hội thoại mới. Từ lượt sau, gửi `session_id` lấy từ event `done` |
| `message.text` | string | Có | 1–4000 ký tự sau khi strip |
| `message.choice_ref` | object | Không | Chỉ gửi khi người dùng bấm nút của event `choice` (mục 3.4). `choice_id` (UUID) lấy từ event; `key` (1–128 ký tự) là `options[].key` của nút đã bấm. Khi gửi `choice_ref`, `text` vẫn bắt buộc và nên là `label` của nút |

Server bỏ qua các trường lạ, kể cả `client_context`. Server cũng bỏ qua `message_id` và `channel` nếu client gửi.

Nếu `choice_ref` sai dạng, server bỏ trường này đi và không trả 422. Nếu `choice_ref` đúng dạng nhưng không khớp, ví dụ
bấm nút của một lượt cũ, mã lạ, hoặc cờ đang tắt, server cũng bỏ nó và xử lý `text` như một tin nhắn thường.

## 3. Output

### 3.1 Lỗi trước khi mở stream (HTTP, JSON)

Body có dạng `{"detail": {"code": "...", "message": "...", "request_id": "..."}}`.

| HTTP | `code` | Khi nào | CRM nên làm gì |
|---|---|---|---|
| 401 | `invalid_service_key` | Key thiếu, sai, bị thu hồi, hết hạn, hoặc integration bị tắt | Báo lỗi cấu hình và kiểm tra key |
| 403 | `service_key_channel_mismatch` | Gọi `/chat/crm` bằng key của kênh khác | Kiểm tra key |
| 404 | `session_not_found` | `session_id` không thuộc integration và `user_id` này, hoặc đã hết hạn | Xóa `session_id` và bắt đầu hội thoại mới |
| 409 | `session_busy` | Phiên đang có một lượt khác chưa xong (gửi đúp, mở hai tab) | Chờ lượt trước xong rồi gửi lại |
| 422 | `invalid_idempotency_key` / lỗi schema | `Idempotency-Key` không phải UUID, hoặc body sai schema | Sửa request |
| 503 | `provider_not_configured`, `database_unavailable` | Dịch vụ AI chưa sẵn sàng | Thử lại sau |

### 3.2 Stream thành công

HTTP 200, `Content-Type: text/event-stream`. Kèm các header:

- `X-Request-ID`: mã request, dùng để tra log.
- `X-Session-ID`: phiên đã resolve, trùng `session_id` trong event `done`. CRM có thể lưu ngay từ header này.

Thứ tự event:

```text
[status]*  →  delta+  →  [sources]  →  [choice]  →  done
                                         (hoặc error ở bất kỳ điểm nào)
```

| Event | Số lần | Có khi nào | Payload |
|---|---|---|---|
| `status` | 0..n | Chỉ khi server bật `CHAT_STATUS_EVENTS_ENABLED` | `{id, step, state, …}`: bước xử lý, chỉ có mã và số đếm |
| `delta` | 1..n | Luôn có | `{"text": "..."}` |
| `sources` | 0..1 | Chỉ khi server bật `CHAT_SOURCES_ENABLED` và câu trả lời có trích dẫn `[S#]` | `{"items": [...]}` |
| `choice` | 0..1 | Chỉ khi server bật `CHAT_CHOICE_EVENTS_ENABLED` và lượt kết thúc bằng câu hỏi lại có phương án | Xem mục 3.4 |
| `done` | 0..1 | Lượt thành công | `{"request_id", "session_id", "history_id"}` |
| `error` | 0..1 | Lượt lỗi, thay cho `done` | `{"code", "message", "request_id"}` |

Quy tắc đọc stream:

- Đọc theo framing SSE (`event:` và `data:`, các event cách nhau bằng một dòng trống).
- Bỏ qua event lạ, vì server có thể thêm event mới mà không đổi phiên bản.
- Chỉ coi lượt là thành công khi nhận được `done`.

### 3.3 Payload chi tiết

**`delta`**: ghép `text` của mọi `delta` theo thứ tự để có câu trả lời Markdown đầy đủ. Ở luồng agent mặc định
(`CRM_CHAT_FLOW=agent`), câu trả lời cuối thường đến trong **một** `delta`. Câu hỏi lại dạng văn bản cũng nằm trong `delta`.

**`status`** (ví dụ): `{"id":"tool:call_1","step":"tool","state":"done","tool":"crm_query","rows":12}`.

- `step`: `security` | `context` | `analysis` | `retrieval` | `direct` | `handoff` | `tool` | `compose`.
- `state`: `running` | `done` | `warn` | `retry` | `error` | `skipped`.
- Các event có cùng `id` cập nhật cùng một dòng. Payload không có câu chữ để hiển thị; client tự dịch theo `step`.

**`sources`**:

```json
{"items": [{"source_id": "S1", "title": "F86 Installation", "doc_id": "f86-installation-en", "pages": "23-25",
            "images": [{"url": "https://…signed…", "page": 23, "printed_page": 24}]}]}
```

`images[].url` là URL đã ký, hết hạn sau khoảng 15 phút, nên không lưu lại. `pages` có thể là `null`.

**`done`**:

- `session_id`: gửi lại ở lượt sau.
- `history_id`: mã của lượt vừa ghi. Mã này trùng `choice_id` nếu lượt có event `choice`.

**`error`**:

- `message` luôn là câu tổng quát. Client nên hiện thông báo theo `code`.
- Phần câu trả lời đã stream trước khi lỗi vẫn được lưu lại.

| `code` | Ý nghĩa |
|---|---|
| `request_blocked` | Câu hỏi bị lớp bảo mật chặn |
| `context_error` | Không chuẩn bị được ngữ cảnh hội thoại |
| `analysis_error` | Lỗi ở bước phân tích hoặc lập kế hoạch (luồng pipeline) |
| `agent_error` | Lượt agent không hoàn tất (hết thời gian, câu trả lời rỗng) |
| `provider_error` | Lỗi nhà cung cấp AI, hoặc lỗi chưa phân loại |

Lỗi của từng tool CRM (`crm_auth_failed`, `crm_forbidden`, `crm_unavailable`…) **không** làm hỏng lượt. Agent nhận mã
lỗi đó rồi trả lời bằng lời, ví dụ báo nhân viên không có quyền xem dữ liệu.

### 3.4 Event `choice`: nút chọn khi bot hỏi lại (D-017, mới 2026-12-04)

Mặc định cờ đang tắt; khi cờ tắt, event này không xuất hiện. Event `choice` phát sau `delta`/`sources` và trước `done`.

```json
{
  "choice_id": "3f6c…",
  "kind": "person",
  "source": "crm_agent",
  "question_type": "choose",
  "options": [
    {"n": 1, "label": "Nguyễn Văn Minh", "key": "minhnv"},
    {"n": 2, "label": "Trần Minh", "key": "minht"}
  ],
  "allow_free_text": true
}
```

| Trường | Giá trị |
|---|---|
| `choice_id` | Bằng `history_id` của lượt này. Gửi lại trong `message.choice_ref.choice_id` |
| `kind` | `model` (model sản phẩm) \| `person` (nhân viên) |
| `source` | `crm_agent` (luồng agent) \| `website_qa` (khi server chạy `CRM_CHAT_FLOW=pipeline`) |
| `question_type` | `confirm` (1 phương án, hỏi "có phải…?") \| `choose` (2–6 phương án) |
| `options[]` | 1–6 phần tử. `n` là số thứ tự, `label` là nhãn hiển thị, `key` là mã model, username hoặc user_id. Không có email hay số điện thoại |
| `allow_free_text` | Luôn `true`. Hiện thêm nút "Khác…" để người dùng tự nhập |

Khi người dùng bấm nút:

```json
{"user_id": "employee_456", "crm_access_token": "…", "session_id": "<session_id>",
 "message": {"text": "Nguyễn Văn Minh", "choice_ref": {"choice_id": "3f6c…", "key": "minhnv"}}}
```

- Chỉ cho bấm nút của lượt bot **mới nhất**. Nút của lượt cũ hiện ở dạng khóa; nếu vẫn bị gửi, server coi là hết hạn và
  xử lý `text`.
- Chọn "Khác…" thì gửi tin nhắn thường, không kèm `choice_ref`.
- Câu hỏi văn bản vẫn đầy đủ trong `delta`, nên client chưa hỗ trợ nút vẫn dùng được, chỉ cần gõ câu trả lời.

## 4. Ví dụ stream đầy đủ

```text
event: delta
data: {"text":"Có 2 nhân viên tên Minh, bạn muốn xem của ai?\n1. Nguyễn Văn Minh\n2. Trần Minh"}

event: choice
data: {"choice_id":"3f6c…","kind":"person","source":"crm_agent","question_type":"choose","options":[{"n":1,"label":"Nguyễn Văn Minh","key":"minhnv"},{"n":2,"label":"Trần Minh","key":"minht"}],"allow_free_text":true}

event: done
data: {"request_id":"a1b2…","session_id":"9e8d…","history_id":"3f6c…"}
```

## 5. Phiên và đồng thời

- Mỗi `session_id` chỉ chạy một lượt tại một thời điểm. Lượt thứ hai gửi khi lượt trước chưa xong nhận `409 session_busy`.
- Phiên chỉ dùng lại được khi cùng integration **và** cùng `user_id`. Nút "Cuộc trò chuyện mới" chỉ cần gửi `session_id: null`.
- Nếu client ngắt kết nối giữa chừng, lượt được lưu với trạng thái `cancelled` kèm phần câu trả lời đã có.
- Server dùng 10 lượt hoàn tất gần nhất của phiên làm ngữ cảnh. CRM không cần gửi lại lịch sử.

## 6. Dữ liệu và bảo mật

- Câu trả lời có thể chứa dữ liệu khách hàng (điện thoại, email, địa chỉ) trong phạm vi quyền của token. Dữ liệu này
  đi qua nhà cung cấp LLM và được lưu trong lịch sử chat.
- `crm_access_token` không bị lưu, không bị log và không dùng để khớp phiên.
- Nếu service key bị lộ, người giữ key có thể mạo danh mọi nhân viên của integration. Khi đó cần thu hồi key và cấp key mới.

## 7. Phần chưa có trong contract

- Đọc lại lịch sử: `GET /chatbot/sessions/{id}/history` (có trường `choice` cho từng lượt) hiện **chưa có xác thực**,
  chỉ dùng nội bộ. CRM chưa nên gọi endpoint này từ production.
- Chống xử lý trùng theo `Idempotency-Key`: chưa có.
- Các cờ `CHAT_STATUS_EVENTS_ENABLED`, `CHAT_SOURCES_ENABLED`, `CHAT_CHOICE_EVENTS_ENABLED`: bên vận hành dịch vụ AI
  bật theo từng môi trường. CRM nên viết client chịu được cả khi có lẫn khi không có các event này.
