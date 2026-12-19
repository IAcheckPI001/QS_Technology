# API guidelines

## Phạm vi và lớp API

Backend dùng FastAPI tại `backend/app/`. API transport chỉ chịu trách nhiệm
định nghĩa route, parse/validate request, dependency wiring, HTTP/SSE response
và ánh xạ lỗi. Business flow nằm trong service/stage; truy cập database nằm
trong repository; provider-specific LLM code nằm trong provider layer.

Các route hiện được include từ `backend/app/api/v1/router.py`:

- `GET /health`: kiểm tra process đang chạy, trả `{"status": "ok"}`.
- `GET /health/db`: chạy database connectivity check, trả trạng thái database.
- `POST /chat/website`: chat từ website backend (server-to-server, service key
  kênh `website`), trả
  `text/event-stream`.
- `POST /chat/crm`: chat từ CRM backend (server-to-server, service key), trả
  `text/event-stream`.
- `GET /chatbot/sessions/{session_id}/history`: tải lịch sử chatbot của một
  session đã lưu.
- `GET /chatbot/conversations`: danh sách hội thoại chatbot và số liệu tổng
  cho màn Lịch sử hội thoại của Support Workspace.
- `GET /chatbot/conversations/metrics`, `GET /chatbot/conversations/{session_id}`: số liệu
  theo bộ lọc và đầu trang hội thoại (B2); chỉ khi `WORKSPACE_CONVERSATION_API_ENABLED=true`.
- `GET /chatbot/sessions/{session_id}/retrieval`: snapshot chunk truy xuất của
  lượt gần nhất có chunk, cho màn Kết quả chunk.
- `GET /chatbot/sessions/{session_id}/trace`: trace (cây span) của một lượt chat.
- Báo cáo **Chi phí AI** cho backend CRM, sau `CRM_COSTS_API_ENABLED` (mặc định tắt).
  [Contract, bộ lọc, quyền, mã lỗi và ví dụ](crm-costs/README.md) · [Thiết kế CRM](crm-costs/Giao-dien.md).
  Trên DEV, QS live tính cả widget CRM DEV trong channel=crm khi CRM_COSTS_INCLUDE_QS_WIDGET bật.
  Mốc live theo tenant áp dụng cho summary, history và trace. daily có thể rỗng hoặc bắt đầu giữa tháng.
  `GET /chatbot/costs/summary`, `GET /chatbot/costs/history`, `GET /chatbot/costs/history/{history_id}/trace`,
  `GET|PUT /chatbot/costs/budget`, `GET|PUT /chatbot/costs/balance` (live, 409 `balance_conflict`). Chỉ nhận service key CRM riêng `qs_costs_reader` hoặc
  `qs_costs_manager` (PUT chỉ manager). Hai integration này không được gọi chat và duyệt CRM.
  Dùng trace lọc theo tenant cho báo cáo, giữ các GET Workspace cũ trong mạng nội bộ.
- `POST /ai/learning`: chỉ khi `LEARNING_API_ENABLED=true` (xem bên dưới).
- `GET/POST /support-chat/sessions` và
  `GET /support-chat/sessions/{session_id}/messages`: đọc/tạo hội thoại CRM
  cho giao diện học tri thức, cùng feature flag.

## Phiên Workspace DEV

Chỉ triển khai trên DEV qua dịch vụ Node workspace-auth. Các đường dẫn dưới đây có tiền tố /workspace/api/workspace/auth. Không bật tài khoản B1 trong FastAPI.

| Yêu cầu | Kết quả |
|---|---|
| POST /login, JSON gồm email (tên tài khoản Workspace DEV hoặc tên đăng nhập Basic của /demo, không bắt buộc dạng email) và password | 200 với user, đặt cookie phiên và CSRF. 401 invalid_credentials, 429 login_rate_limited sau 5 lần sai theo IP trong 15 phút |
| GET /me | 200 với user gồm id, display_name, email (tên tài khoản hoặc nhãn DEV), role tester, permissions conversations:read và flows:test, must_change_password false. Thiếu phiên trả 401 not_authenticated |
| POST /logout | 204, thu hồi phiên và xoá cookie, gọi được khi đã hết phiên |

Lỗi trả detail gồm code, message và request_id. Login cần JSON (400 invalid_json, 413 payload_too_large nếu quá 4096 byte, 415 invalid_json nếu sai loại). POST yêu cầu Origin của DEV, sai trả 403 origin_not_allowed. Logout có phiên và POST luồng cần X-CSRF-Token khớp phiên, sai trả 403 invalid_csrf. Caddy kiểm phiên cho GET hội thoại và POST thử luồng. Thiếu phiên trả 401, không gửi thử thách Basic. Hai đường kiểm tra /check và /check-write chỉ dùng nội bộ. Xem [vận hành](rules/deploy-rules.md).

## Widget CRM nhúng

[SDK CRM](reports/crm_widget_embed.md) tải `GET /qs-chat/widget.js` và `GET /qs-chat/frame.html?parent=<origin>` từ BFF. Cờ danh sách trống trả 404. Trang cha ngoài danh sách trả 403 cho iframe. Khung tải `frame.js` và `frame.css` cùng thư mục. `POST /api/chat/staff/logout` không có body, trả 200 `{"status":"ok"}` và xóa cookie staff. Origin bị chặn trả 403, route chưa bật trả 404. Dữ liệu phiên vẫn lưu theo chính sách của AI service.

Link mở trang CRM (2026-12-18, cờ `CRM_DEEP_LINKS_ENABLED`, mặc định tắt): câu trả lời kênh CRM có thể chứa link Markdown `/crm/…`, `/erp/…` do backend dựng, có origin `CRM_WEB_BASE_URL` phía trước nếu cấu hình (DEV: `https://erp.qstcnc.com/…`). Frame coi link cùng origin trang cha là link nội bộ ([đề xuất](reports/crm_deep_links_proposal_2026-12-18.md)). Không đổi SSE hay schema. Frame gửi `{type: 'qs-chat:navigate', path}` tới trang cha khi bấm link loại này. Client khác hiện link như chữ.

Riêng lab 8793 nhận `user_id` thử trực tiếp, không cần `crm_access_token` trong yêu cầu duyệt. Cổng 8792 chỉ dùng kho PostgreSQL và service key tạm. BFF thường giữ điều kiện xác minh D-021.

## Soạn nháp trước khi duyệt CRM (D-022, lab và CRM DEV)

Sau `CRM_REVIEW_ENABLED` và `CRM_REVIEW_DRAFTS_ENABLED`, `POST /chat/crm/reviews/access` trả thêm
`drafts: true` cho cả nhân viên và chuyên gia trên CRM DEV theo [cấu hình](rules/deploy-rules.md).
Khi tắt, trường này vắng mặt và thao tác cũ giữ nguyên. Khi bật, chặn `edit` và
`resolve` kèm `correction` gửi trực tiếp bằng 409 `draft_required`. Hỏi, xác nhận nguyên bản, duyệt
nguyên đề xuất và từ chối vẫn dùng D-019–021. Callback tích hợp không dùng hợp đồng nháp.

Mọi đường dưới đây là POST tương đối với `/chat/crm/reviews`, service key widget CRM. Phần chung gồm
`user_id`, `history_id` và đúng một trong `session_id` (chủ lượt) hoặc `queue_version` (chuyên gia, số
nguyên ≥ 0 của bản đang hiển thị). BFF dùng `POST /api/chat/staff/reviews` và tên hành động trong bảng,
lấy phiên từ cookie staff, không tin role, tenant, session, đích xuất bản hoặc đáp án trình duyệt gửi.

| Đường dẫn | Hành động | Dữ liệu thêm | Trả 200 |
|---|---|---|---|
| `/drafts` | `draft` | `mode` là `notes` hoặc `rewrite`, `content` dài 1–8000 ký tự, `previous` gồm draft_id, revision, digest từ vòng trước, bắt buộc với rewrite | history_id, draft_id UUID, revision ≥ 1, digest SHA-256 hex, answer, changes, clarification rỗng, base_version, current_answer hoặc chỉ clarification khi cần hỏi lại |
| `/drafts/context` | `draft_context` | Không | base_version, current_answer hoặc null |
| `/drafts/{draft_id}/confirm` | `draft_confirm` | revision và digest | ReviewResult của D-019, thêm approved_by (staff, expert hoặc null). Cùng bộ ba là khóa chống ghi lặp |
| `/drafts/{draft_id}/cancel` | `draft_cancel` | revision và digest | `{"cancelled":true}` |

Ở BFF, draft_id của confirm và cancel nằm trong body. Khi bật, status có thể trả thêm approved_by
cho bản còn hiện hành. Khi giữ phiên bản, confirm và status trả nội dung thực tế của phiên bản đó,
kể cả sau khi đã có phiên bản mới. Không đổi SSE. Lỗi theo D-019, thêm 404 review_not_found khi cờ tắt, 409
draft_expired khi không còn nháp của người này, 409 review_outdated khi sai vòng, dấu, phiên bản,
nguồn hoặc đang biên tập, 422 draft_scope_changed khi đổi phạm vi, 422 draft_unverified khi thiếu
căn cứ hoặc sai ý rõ ràng, 503 draft_provider_unavailable khi lỗi model hoặc sai schema. Không gửi
văn bản nháp trong thông báo lỗi. Xem [kiểm thử](reports/2026-12-17-review-draft/lab.md).

Khi `CRM_REVIEW_DRAFT_RELAXED=true` (mặc định tắt, 2026-12-18): `/drafts` trả thêm `warnings` (mảng
`scope_changed`, `unverified`, rỗng nếu không có) thay cho 422 draft_scope_changed và draft_unverified. Nháp
thiếu `changes` vẫn trả về; nháp rỗng trả 503 draft_provider_unavailable. Nháp giữ 7 ngày thay cho 30 phút.
409 review_outdated không còn trả khi bản đã duyệt, nguồn, khóa liên kết hoặc phiếu chờ đổi trong lúc soạn:
xử lý tiếp trên bản mới nhất theo bảng quyết định D-020 (có thể thành `pending` với lý do, hoặc `conflict`).
Vẫn trả 409 review_outdated khi revision hoặc digest không khớp nháp, nháp đang soạn hoặc đã dùng; 409
draft_expired khi nháp đã hết hạn hoặc bị xóa; 422 unsafe_knowledge giữ nguyên.

## Duyệt câu trả lời CRM (D-019, thử nghiệm)

Riêng [server localhost 8791](reports/review_lab_2026-12-15.md) dùng lại POST /chat/crm và các
route dưới đây với mã thử ngẫu nhiên thay xác thực integration. Hai route GET chỉ có ở server này.
`/lab/reviews` trả tối đa 100 Ticket của kho, gồm câu hỏi, bản gốc, bản đề xuất, quyết định,
version, indexed và attempts. `/lab/evidence/{history_id}` trả mảng Evidence (question, version,
exact, similarity) chỉ gồm nguồn duyệt có nội dung trong prompt. Sai origin hoặc mã sai định dạng
trả 403, lượt ngoài kho trả 404. Không thay đổi auth của ứng dụng chính.

Các route POST chỉ mount khi `CRM_REVIEW_ENABLED=true`. `qs_crm_widget` dùng cho chat, phản hồi,
tra quyền, hàng chờ và quyết định trên widget. `qs_crm_review` chỉ dùng cho callback cũ của tenant
ngoài `CRM_REVIEW_EXPERTS`. Website không có quyền. Không đổi event SSE.
BFF đặt `X-QS-Widget: staff` khi chuyển câu hỏi nhân viên đến `/chat/crm`. Với header
này, backend từ chối key khác `qs_crm_widget`, kể cả khi BFF cấu hình nhầm key CRM.

| Đường dẫn | Body | Kết quả 200 |
|---|---|---|
| `/chat/crm/reviews` | `session_id`, `history_id` UUID, `user_id` đã xác minh, `action` là `ask`, `edit` hoặc `confirm`. Chỉ `edit` có `proposed` 1–8000 ký tự | `history_id`, `status`, `answer` và `version` khi xuất bản, `reason` khi hệ thống chuyển chuyên gia (còn lại `null`) |
| `/chat/crm/reviews/status` | `session_id`, `user_id`, `history_ids` tối đa 100 UUID | Danh sách kết quả của chính phiên. Mảng rỗng khôi phục 20 lượt có phản hồi gần nhất, thêm `question` và `original` |
| `/chat/crm/reviews/access` | `user_id` đã được BFF đối chiếu với token CRM | `role` là `staff` hoặc `expert` theo tenant của key và ID |
| `/chat/crm/reviews/pending` | `user_id` chuyên gia | Tối đa 100 yêu cầu chờ, cũ trước, cùng tenant. Mỗi hàng có `history_id`, `sender_id`, `created_at`, `question`, `original`, `proposed`, `reason`, `current_answer`, `base_version` (0 khi chưa có bản) |
| `/chat/crm/reviews/{history_id}/resolve` | `user_id` chuyên gia, `decision` là `approve` hoặc `reject`, `version` từ `base_version` đã xem, tùy chọn `correction` 1–8000 ký tự khi duyệt | Cùng kết quả phản hồi. Gửi lại cùng người, phiên bản và quyết định cho cùng kết quả. Phiên bản cũ trả 409 `review_outdated`, người khác đã xử lý trả 409 `review_already_resolved` |
| `/chat/crm/reviews/{history_id}/decision` | `reviewer_id`, `decision` là `approve` hoặc `reject`, chỉ approve có thể kèm `correction`. `version` (số ≥ 0, bắt buộc) là `current_version` của tin chuyên gia đã xem | Cùng dạng kết quả phản hồi. Cùng quyết định gửi lại trả cùng kết quả. `version` khác mốc hiện tại trả 409 `review_outdated` |

Theo D-021, BFF nhận `action=access|pending|resolve` tại `POST /api/chat/staff/reviews`. Cả ba
không cần cookie phiên chat, đều cần token và `user_id` hợp lệ. Với `resolve` gửi thêm `history_id`
và các trường quyết định. Không chuyển `role`, `tenant_id`, `reviewer_id` từ client. Route quyết định
và hàng chờ tự kiểm quyền, sai quyền trả 403 `reviewer_forbidden` tại FastAPI. Từ 2026-12-18 BFF trả nguyên
403 `reviewer_forbidden` cho trình duyệt; mọi 401/403 khác (key, `integration_forbidden`) vẫn thành 502
`chat_unavailable` và chỉ ghi mã vào log. Chuyên gia sửa lượt
của chính mình bằng `edit` tại route phản hồi, chỉ một lần mỗi lượt, không dùng `ask` hoặc `confirm`.

Trạng thái gồm `pending`, `published`, `rejected` và `conflict`. Với nhân viên theo D-020, `confirm` và `edit` xuất bản
ngay (`published`, giữ phiên bản khi nội dung trùng). Hỏi luôn `pending`. Hệ thống chuyển `confirm`/`edit` sang
chuyên gia (`pending`) kèm `reason`: `contradiction` (đổi hoặc bỏ mã, con số, từ phủ định/chiều của bản do nhân
viên duyệt), `expert_owned` (bản do chuyên gia duyệt), `source_changed` (nguồn của bản chuyên gia đổi, hoặc nguồn
lượt này đã đổi), `ambiguous` (nhiều câu gần nghĩa), `concurrent_update` (thua ghi đồng thời). Quyết định của
chuyên gia trên bản đã đổi kể từ khi gửi cũng trả `pending` + `concurrent_update` và được gửi lại.
`conflict` chỉ còn khi chuyên gia duyệt nhưng nguồn của lượt không còn hợp lệ (`reason=source_changed`).
`/status` trả thêm `reason` với hai trạng thái này. Không ghi đè câu trả lời gốc.

| HTTP | Mã |
|---|---|
| 401/403 | Lỗi service key hiện có, `integration_forbidden`, `reviewer_forbidden` |
| 404 | `review_not_found` kể cả sai quyền sở hữu |
| 409 | `feedback_already_submitted`, `review_already_resolved`, `review_outdated`, `ambiguous_knowledge` |
| 422 | Lỗi schema, `turn_not_reviewable`, `unsafe_knowledge` |
| 503 | `privacy_provider_not_configured`, `privacy_check_unavailable`, `similarity_check_unavailable` (không tính được vector câu hỏi để kiểm câu gần nghĩa; không ghi gì), `database_unavailable` |

Hợp đồng gửi đi **tạm thời để kiểm thử** dùng HTTPS POST Bearer, thành công khi 2xx.
`request_id` bằng `history_id`. Header `Idempotency-Key` là `{request_id}:{current_version}`: thử lại do lỗi
mạng giữ khóa, gửi lại với bản hiện hành mới là tin khác. `user_id` là người nhận cố định
`76a12432-5b85-4cc4-ae14-54f085cf4f67`. Có `sender_id`, `sender` (nhân viên), `model` AI,
`question`, `answer` gốc, `proposed`, `created_at`, `status`, `reason` (lý do hệ thống chuyển, `null` khi
nhân viên bấm Hỏi), `current_answer` và `current_version` (bản đã duyệt đang dùng, `null`/0 khi chưa có).
Một yêu cầu có thể được gửi nhiều lần; chỉ quyết định kèm `version` của tin mới nhất được áp dụng.
Chưa xác nhận với CRM.

## Support chat history

Các endpoint này dùng `public.support_chat_test_sessions` và
`public.history_support_chat`. History được lưu một message mỗi row với
`message_no`, `sender_role` (`user` hoặc `staff`) và `message_text`; backend
luôn trả theo thứ tự `message_no`.

- `GET /support-chat/sessions` trả danh sách session mới nhất trước.
- `POST /support-chat/sessions` nhận `{ "product_models": ["F86"] }` và trả
  session vừa tạo (`201`). `product_models` theo mã `product_name` của CRM:
  `F54`, `F86`, `F86E`, `F10T`, `6AH`, `6AHE`, `6AV`, `6AVE`, `10iV`, `10iVE`
  (mã cũ `ASTRO_*` không còn hợp lệ, trả 422).
- `GET /support-chat/sessions/{session_id}/messages` trả `{session_id,
  messages}` hoặc `404 session_not_found`.

Các endpoint chưa có authentication/ownership và chỉ được bật rõ ràng bằng
`LEARNING_API_ENABLED=true`.

`GET /chatbot/sessions/{session_id}/history` trả:

```json
{
  "session_id": "…",
  "messages": [
    {
      "id": "…",
      "session_id": "…",
      "query_origin": "Câu hỏi",
      "answer": "Câu trả lời",
      "status": "completed",
      "created_at": "…",
      "updated_date": "…",
      "channel": "website",
      "model": "gpt-4o-mini",
      "input_tokens": 12,
      "output_tokens": 80,
      "total_tokens": 92,
      "cost_usd": 0.00005,
      "cost_vnd": 1.3,
      "usage": {"source": "trace", "llm_calls": 2, "cached_input_tokens": 0, "embedding_tokens": 14, "unpriced_models": []},
      "latency_ms": 1800,
      "sources": {
        "answer_source": "documents_and_crm",
        "retrieval_status": "ok",
        "chunk_count": 2,
        "tools": [{"name": "crm_query", "calls": 1, "failed": 0, "errors": {}}],
        "has_tool_errors": false
      }
    }
  ]
}
```

`channel` là `website` hoặc `crm`. `model`: model trả lời của lượt; từ 2026-11-20, lượt `/chat/crm`
chạy agent ghi model của vòng lặp agent (`AGENT_MODEL`, mặc định = `OPENAI_MODEL`).

Token và chi phí (B3, 2026-11-18): lượt ghi từ 2026-11-18 lưu **usage thật** OpenAI trả về
(cộng mọi lần gọi AI của lượt từ trace) và chi phí theo giá từng model (`core/pricing.py`,
ghi đè bằng `LLM_PRICES_JSON`): `input_tokens`/`output_tokens`/`total_tokens` là token của lời gọi
AI (không gồm embedding), `cost_usd` gồm cả embedding. Bản ghi cũ là **ước tính** từ chữ câu hỏi
và câu trả lời theo giá gpt-4o-mini (thấp hơn thực tế nhiều lần). Mỗi lượt thêm:
- `usage`: `{source: "trace" | "estimate", llm_calls, estimated_calls, cached_input_tokens,
  embedding_tokens, unpriced_models}`; `null` khi lượt không gọi AI (bị chặn, nhân viên đang xử
  lý). `estimated_calls` (từ 2026-11-20; bản ghi trước đó `null`): số lời gọi hết giờ, bị huỷ
  hoặc stream bị ngắt trước khi OpenAI trả usage, token của chúng là ước tính. Usage đọc từ sổ
  usage của trace nên đủ cả khi trace vượt `CHAT_TRACE_MAX_SPANS`. Chi tiết theo model lưu ở
  `retrieval_snapshot.usage` (DB);
- `cost_vnd`: `cost_usd × USD_TO_VND_RATE`.

`sources` (B5, 2026-11-18) tóm tắt nguồn câu trả lời của lượt từ `retrieval_snapshot`
(`services/turn_sources.py`):
- `answer_source`: `documents` (có tra cứu tài liệu; xem `retrieval_status` để biết có kết quả
  không), `crm_data` (gọi công cụ `crm_*`, không tra tài liệu), `documents_and_crm`, `direct`
  (không tra cứu, không gọi công cụ), `none` (không có snapshot: lượt `blocked`, nhân viên đang
  xử lý, bản ghi cũ).
- `tools`: công cụ trợ lý đã gọi theo `agent_steps`, trừ `product_docs_ask`; `failed` đếm bước có
  status khác `ok`/`deduplicated`, `errors` là mã lỗi → số lần.
- Lượt `error`/`cancelled` dừng trước khi tra cứu có `answer_source = direct`; client kết hợp với
  `status` của lượt để hiện "không có nguồn".

Endpoint này đọc các trạng thái đã lưu (`completed`, `blocked`, `error`,
`cancelled`) để
phục hồi lịch sử UI. Session không có history trả `404 session_not_found`;
database lỗi trả `503 database_unavailable`.

B2 (2026-11-18, FRONTEND_REQUIREMENTS 19.7): mỗi lượt thêm `asked_at` (`created_at − latency_ms`,
`null` khi thiếu `latency_ms`), `answered_at` (= `created_at`), `turn_number` (số thứ tự từ 1 trong
cả phiên) và `has_trace` (có dòng `chat_traces`). Query tùy chọn `limit` (1–100) và `cursor`: có
`limit` thì trả `limit` lượt mới nhất trước `cursor` (trang đầu: mới nhất), vẫn xếp tăng dần trong
trang, kèm `next_cursor` tới các lượt cũ hơn (`null` khi đã tới lượt đầu). Cursor sai →
`422 invalid_cursor`. Không gửi `limit` thì trả hết như cũ (`next_cursor: null`).

WU-17 đợt 2 (2026-11-25), mỗi lượt thêm (chỉ thêm khoá, client cũ bỏ qua):
- `error`: `{stage, code, provider_code, http_status}` của lượt `status=error` ghi từ 2026-11-25 (`null` với lượt
  khác hoặc bản ghi cũ). `stage`: `context` | `analysis` | `retrieval` | `compose` | `agent` | `null`; `code`: mã
  nghiệp vụ (vd. `analysis_failed`) hoặc tên lớp lỗi dạng snake; `provider_code`: mã nhà cung cấp AI
  (`invalid_api_key`, `insufficient_quota`…). Chỉ định danh, không có message (`services/turn_errors.py`).
- `cited_sources`: nguồn câu trả lời đã trích dẫn, cùng dạng `items` của event SSE `sources`, dựng lại từ snapshot;
  `images[].url` được **ký mới mỗi lần đọc** (TTL `ASSET_URL_TTL_S`), một lần gọi Storage cho cả trang. Cờ
  `CHAT_SOURCES_ENABLED` tắt: vẫn có tiêu đề/trang, `images: []`. Lượt ghi trước 2026-11-25 không lưu tham chiếu ảnh
  nên không có ảnh; lượt ghi trước 2026-11-18 không có `source_id` nên `cited_sources: []`. widget-backend chuyển
  tiếp nguyên văn (`/api/chat/history`).
- `choice` (2026-12-04): nút chọn của lượt, cùng dạng payload event SSE `choice`, dựng lại từ
  `retrieval_snapshot.choice`; `null` khi lượt không hỏi lại kèm phương án, cờ `CHAT_CHOICE_EVENTS_ENABLED` tắt lúc ghi,
  hoặc bản ghi cũ. Client chỉ cho bấm ở lượt bot cuối; nút của lượt cũ server coi là `stale`.

### `GET /chatbot/conversations`

**Đường B2** (2026-11-18, FRONTEND_REQUIREMENTS 19.4): dùng khi gửi một trong `limit`, `cursor`,
`q`, `channel`, `product_model`, `from`/`to`, `status=handoff` hoặc `origin` khác `live`. Đọc bảng tóm tắt
`chat_conversations` (`sql/chat_conversations.sql`), lọc trên toàn bộ dữ liệu, sắp
`(updated_date desc, session_id desc)`, phân trang keyset.

| Query | Nghĩa |
|---|---|
| `q` (≤ 200) | Tách theo từ (bỏ từ < 2 ký tự, tối đa 8 từ): mọi từ phải có trong **cùng một câu hỏi** của **bất kỳ lượt nào**, không phân biệt hoa thường và dấu (kể cả đ/d), `%` `_` được escape. Hoặc khớp chính xác: mã hội thoại, mã lượt, `request_id` (chat_traces), mã ticket (bỏ `#` đầu), model sản phẩm. Không gửi `q` thì `search` được dùng như `q` |
| `status` | `completed` \| `blocked` \| `error` \| `cancelled` (trạng thái lượt mới nhất) \| `handoff` (phiên có lượt chuyển nhân viên) |
| `channel` | `website` \| `crm` |
| `product_model` | lặp được; khớp khi model sản phẩm của phiên có ít nhất một mã |
| `from`, `to` | `YYYY-MM-DD` giờ Việt Nam, tính cả hai đầu; có ít nhất một lượt trong khoảng. Thiếu một đầu, `from > to`, `to` sau hôm nay, quá 366 ngày → `422 invalid_date_range` |
| `limit` | 1–100; không gửi thì trả hết |
| `cursor` | `next_cursor` của trang trước; sai hoặc của bộ lọc khác → `422 invalid_cursor` |
| `origin` | (2026-11-29, D-016) `live` (mặc định: bỏ phiên có lượt thử của Quản lý luồng) \| `test` (chỉ phiên thử) \| `all`; giá trị khác → `422`. Cursor phát trước khi có tham số này vẫn hợp lệ với `origin=live` |

Response: `{conversations, next_cursor}`; các khoá tổng (`total`, `conversation_count`,
`handoff_count`, `total_tokens`, `total_cost_vnd`) là `null` (lấy ở `/metrics`). Mỗi dòng có các
trường cũ cùng `question_count`, `has_handoff`, `has_tool_errors`, `cost_vnd`, `origin` (`live` |
`test`; `null` ở đường legacy) và `match`
(`{history_id, turn_number, query}` của lượt khớp mới nhất khi `q` khớp câu hỏi hoặc mã lượt;
`null` nếu không). `product_models` là model của lượt gần nhất có model, `ticket_id` là ticket gần
nhất, `model` là model AI của lượt cuối.

### `GET /chatbot/conversations/metrics` và `GET /chatbot/conversations/{session_id}`

Chỉ mount khi `WORKSPACE_CONVERSATION_API_ENABLED=true` (mặc định tắt, chưa có xác thực).

- `/metrics`: cùng tham số lọc với danh sách (trừ `limit`, `cursor`, `search`), kể cả `origin` (mặc định `live`). Trả
  `{conversation_count, handoff_count, question_count, cost_usd, cost_vnd}`; có `from`/`to` thì
  `question_count` và chi phí chỉ tính lượt trong khoảng. Không trả token (Q12).
- `/{session_id}`: một dòng như danh sách B2 (không có `match`) cùng `acting_user_id` (từ
  `chat_sessions`, `null` với khách website). Không có phiên → `404 session_not_found`.

Database lỗi → `503 database_unavailable`.

**Đường legacy** (không gửi tham số B2, dùng cho `/legacy`):
Query: `search` (tối đa 200 ký tự, khớp `query_origin` hoặc `model` của lượt
mới nhất) và `status` (`completed` | `blocked` | `error` | `cancelled`; giá trị khác trả
`422`). Mỗi session một dòng, mới nhất trước; chỉ lượt `origin='live'` (từ 2026-11-29):

```json
{
  "conversations": [
    {
      "session_id": "…",
      "model": "gpt-4o-mini",
      "product_models": ["F86"],
      "ticket_id": "TK-1048",
      "last_query": "Câu hỏi cuối",
      "channel": "crm",
      "created_at": "tin nhắn đầu tiên",
      "updated_date": "tin nhắn cuối",
      "status": "completed",
      "total_tokens": 120,
      "cost_usd": 0.0001
    }
  ],
  "total": 1,
  "conversation_count": 128,
  "handoff_count": 12,
  "total_tokens": 54000,
  "total_cost_vnd": 1320.5
}
```

`status`, `product_models` (`conversation_state.last_models`) và `ticket_id`
lấy từ lượt mới nhất. `conversation_count`, `handoff_count` (số session có
lượt `conversation_state.mode != "bot"`), `total_tokens` và `total_cost_vnd`
(`cost_usd × USD_TO_VND_RATE`) tính trên toàn bảng, không theo bộ lọc.
Database lỗi trả `503 database_unavailable`.

### `GET /workspace/documents` (B6 phần đọc, 2026-11-26)

Chỉ mount khi `WORKSPACE_DOCUMENTS_API_ENABLED=true` (mặc định tắt, chưa có xác thực, TR-16). Dữ liệu: bảng
`crm_documents` (đồng bộ tay từ sổ `crm_sources.lock.json` + cây CRM bằng `chunking_loader.sync_crm_documents`) ghép
số đoạn từ `doc_chunks_v2` (chỉ chunk `is_active`, không phải chunk cha, phiên bản nạp mới nhất của mỗi `doc_id`).
Database lỗi → `503 database_unavailable`; `doc_id` không có trong `crm_documents` → `404 document_not_found`.

- `GET /workspace/documents` → `{branches[], document_count, synced_at}`; `branches[] = {name, used_by_chatbot,
  document_count, folders[{name, documents[]}]}`; mỗi tài liệu `{crm_id, doc_id, name, model, document_type, language,
  version, file_size, crm_updated_at, on_crm, status, chunk_count, approved_count, pending_count}`. `status`:
  `live` (mọi đoạn đã duyệt) | `review` (có đoạn chờ duyệt) | `work` (đã tải PDF, chưa có đoạn) | `idle` (chưa đưa
  vào chatbot, `doc_id` null). Nhánh `used_by_chatbot` lên đầu.
- `GET /workspace/documents/{doc_id}` → tài liệu trên kèm `branch`, `folder`, `connection_types`, `doc_title`,
  `doc_version` (bản đang dùng trong `doc_chunks_v2`), `page_count`, `image_chunk_count`.
- `GET /workspace/documents/{doc_id}/outline` → `{doc_id, total, nodes[{title, path[], chunk_count, children[]}]}` từ
  `section_path`; đoạn mất cấp PART (T-07) gom dưới "Chưa xác định mục".
- `GET /workspace/documents/{doc_id}/chunks?offset=0&limit=20` (limit 1–100) → `{doc_id, total, offset, limit,
  items[]}` theo `chunk_index`. Lọc: `status=draft|approved`, `has_images=true`, `q` (≤ 200 ký tự, không phân biệt
  hoa thường và dấu, trên tiêu đề + nội dung + tóm tắt), `section` lặp lại = đường dẫn mục. Mỗi đoạn `{id, chunk_key,
  chunk_index, chunk_type, section_path, section_title, page_start, page_end, printed_page_start, printed_page_end,
  content, summary_vi, keywords, review_status, image_count, images[{url, page, printed_page}]}`; `images` ký URL mới
  (tối đa `SOURCE_IMAGES_MAX`, chỉ khi `CHAT_SOURCES_ENABLED`), không trả `assets` thô.
- `GET /workspace/documents/{doc_id}/pdf?mode=view|download` → `307` tới link `view_pdf_url`/`download_pdf_url` của
  CRM, xin mới mỗi lần (cây CRM cache `CRM_DOCS_CACHE_S`), không lưu URL ký. CRM lỗi → `502 crm_unavailable`; tài
  liệu không còn trên CRM → `404 pdf_not_found`.
- `GET /chat/docs/{doc_id}/view` (2026-12-16, chỉ mount khi `CHAT_DOC_LINKS_ENABLED=true`): link cố định mở tài liệu
  nguồn từ số trích dẫn của widget. Xác thực bằng service key kênh website (widget-backend gọi thay trình duyệt qua
  `GET /api/docs/{doc_id}`). Tra `crm_documents` (`on_crm`), xin link xem PDF mới rồi `307` kèm `Cache-Control: no-store`,
  `Referrer-Policy: no-referrer`; chỉ chuyển hướng tới đúng máy chủ `CRM_DOCS_BASE_URL` qua https. `doc_id` theo mẫu
  `^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$` (sai → 422). Không có hoặc đã rút → `404 document_not_found`; CRM lỗi →
  `502 crm_unavailable`; DB lỗi → `503 database_unavailable`. Widget gắn `#page=N` (`page_start`, trang vật lý của PDF);
  trình duyệt giữ phần này qua chuyển hướng. Không chạy trong lúc sinh câu trả lời.

### `GET /chatbot/sessions/{session_id}/retrieval`

Query tùy chọn `history_id` (UUID, B5 2026-11-18): trả nguồn câu trả lời của đúng lượt đó.
Lượt không thuộc phiên → `404 history_not_found`; lượt không có snapshot (bị chặn, nhân viên
đang xử lý, bản ghi cũ) → `200` với `chunks: []`, `sources.answer_source = "none"`. Không gửi
`history_id` thì như cũ: snapshot của lượt gần nhất có chunk:

```json
{
  "session_id": "…",
  "history_id": "…",
  "query": "Máy F86 chạy xung bị lệch",
  "model": "gpt-4o-mini",
  "product_models": ["F86"],
  "highest_score": 0.92,
  "latency_ms": 124,
  "total_tokens": 92,
  "retrieval_status": "ok",
  "chunks": [
    {
      "rank": 1,
      "score": 0.92,
      "content": "…",
      "domain": "technical_docs",
      "scopes": ["installation", "maintenance"],
      "control_interface": ["pulse_train"],
      "spec_attributes": ["io", "max_axis"],
      "page_start": 4,
      "page_end": 26,
      "page_label": "page 4 - 26",
      "chunk_id": "…", "doc_id": "f86_installation_v01", "section_title": "…",
      "section_path": ["2 Installation", "2.6 Wiring"], "source_id": "S1",
      "similarity": 0.742,
      "images": [{"url": "https://…/storage/v1/object/sign/doc-assets/…?token=…", "page": 7, "printed_page": 7}]
    }
  ],
  "turn_status": "completed",
  "sources": {"answer_source": "documents", "retrieval_status": "ok", "chunk_count": 1, "tools": [], "has_tool_errors": false},
  "retrieval_tasks": [{"task_id": "task-retrieve-q1", "status": "completed", "error_code": null, "no_hits": false, "fallback": false}],
  "agent_steps": [],
  "answered_without_tools": null,
  "invalid_citations": [],
  "final_reason": null,
  "error": null
}
```

WU-17 đợt 2 (2026-11-25): `chunks[].similarity` là độ giống cosine (0–1) của chunk con khớp tốt nhất, giao diện hiện
×10 (thang tuyệt đối, Toma chốt 2026-11-25); `score` vẫn là điểm xếp hạng gộp (RRF ~0,03), không dùng làm độ khớp.
`chunks[].images` là ảnh của đoạn, URL ký mới mỗi lần đọc (tối đa `SOURCE_IMAGES_MAX`, chỉ khi cờ
`CHAT_SOURCES_ENABLED` bật). `error` giống `/history`. Lượt ghi trước 2026-11-25: `similarity: null`, `images: []`.
Snapshot chỉ lưu tham chiếu ảnh (`assets: [{bucket, path, page, printed_page}]`), không lưu URL.

Chunk xếp theo `score` giảm dần; từ 2026-11-18 đoạn trùng giữa các lần tra cứu của cùng lượt được
gộp theo `chunk_id` (giữ điểm cao nhất). `chunk_id`, `doc_id`, `section_title`, `section_path`,
`source_id` (khớp trích dẫn `[S1]` trong câu trả lời) chỉ có ở lượt ghi từ 2026-11-18, bản ghi cũ
là `null`/`[]`. `sources` giống `/history`. `domain`/`scopes`/`control_interface`/
`spec_attributes` là metadata của chính chunk trong `doc_chunks`, không phải
filter của truy vấn. `latency_ms` là thời gian retrieval lâu nhất trong lượt.
`retrieval_status` tổng hợp các task retrieve của lượt: `ok`, `no_hits` (không
chunk nào qua ngưỡng), `partial_error` / `error` (một phần / mọi task tra cứu lỗi
embedding hoặc database), `incomplete` (task chưa chạy xong), `not_applicable`
(lượt không tra cứu); `null` với bản ghi cũ. Snapshot trong DB còn có
`retrieval_tasks: [{task_id, status, error_code, no_hits, fallback}]`. Lỗi tra
cứu **không** được báo cho khách (LLM trả lời mềm, history vẫn `completed`);
trường này là dấu vết để vận hành và Support Workspace theo dõi.
Lượt agent (kênh CRM) gộp task của mọi lần gọi tool tra cứu: `task_id` có dạng
`{tool_call_id}:task-retrieve-qN`, và snapshot trong DB có thêm khóa nội bộ
`agent_steps: [{step, kind: "llm"|"tool", name, tool_call_id, status,
latency_ms, finish_reason}]` (`status`: `ok`, `deduplicated` hoặc mã lỗi tool như
`tool_call_limit`, `model_not_evidenced`), `answered_without_tools: bool`,
`invalid_citations: [S#]` (không chứa nội dung tin nhắn hay output tool) và từ 2026-11-20
`final_reason` (lý do kết thúc vòng lặp: `answered`, `limit`, `plateau`, `ambiguous`, `budget`,
`no_answer`; `null` với lượt cũ hoặc không qua agent); từ B5 endpoint trả các khóa này cùng
`retrieval_tasks`.
Không gửi `history_id` và phiên không có lượt nào có chunk trả `404 retrieval_not_found`;
database lỗi trả `503 database_unavailable`.

### `POST /api/chat/staff/timing` (BFF CRM DEV)

Chỉ bật khi `CRM_WIDGET_USER_ID_ONLY=true` và `CRM_WIDGET_TIMING_ENABLED=true`. Iframe có
`data-qs-timing` gửi JSON cùng origin sau khi có `done` và thấy văn bản trả lời trong DOM.
Body gồm đúng bốn trường. `history_id` là UUID của lượt. `status_ms` là mốc hiển thị trạng thái
đầu tiên của giao diện, có thể null. `first_ms` là mốc thấy chữ đầu và `done_ms` là mốc DOM đã
có nội dung cùng mã lượt. Đo bằng đồng hồ đơn điệu từ lúc gửi đến khung hình tương ứng.
Các mốc là số nguyên tăng không giảm từ 0 đến 300000 ms. Bỏ qua lượt ẩn hoặc bị ngắt.

Trả 204 kể cả khi bỏ qua bản trùng, quá 60 giây hoặc không khớp cookie staff. Chỉ log một lần
khi khớp cả cookie và lượt vừa chuyển qua SSE. BFF giữ tối đa 1024 lượt chờ trong bộ nhớ.
Thiếu hoặc sai Origin trả 403, sai dữ liệu trả 400, vượt 512 byte trả 413, tắt cờ trả 404.
Số đo phía máy khách chỉ dùng để quan sát. Không thay đổi SSE hay trả trace cho iframe.

### `GET /chatbot/sessions/{session_id}/trace`

Query tùy chọn `history_id` (UUID, = `chat_history.id` của lượt). Không có thì trả
trace mới nhất của phiên. Đọc `public.chat_traces`; chỉ có dữ liệu khi server đặt
`CHAT_TRACE_PERSIST=true` (xem [chat-platform README](flows/chat-platform/README.md)).

```json
{
  "session_id": "…",
  "history_id": "…",
  "trace_id": "9f2c…",
  "request_id": "…",
  "channel": "crm",
  "outcome": "ok",
  "duration_ms": 5321,
  "created_at": "…",
  "summary": {
    "span_count": 18, "dropped_spans": 0, "llm_calls": 3, "tool_calls": 1,
    "error_spans": 0, "root_error_spans": 0, "failed_tool_calls": 0,
    "input_tokens": 4210, "output_tokens": 380, "embedding_tokens": 14
  },
  "spans": [
    {
      "span_id": "0005", "parent_id": "0004", "name": "llm.chat_tools", "kind": "llm",
      "start_ms": 412.3, "duration_ms": 1830.5, "status": "ok",
      "attributes": {"step": 1, "tool_choice": "auto", "input_tokens": 1350,
                     "output_tokens": 42, "tool_calls": ["product_docs_ask"]}
    }
  ]
}
```

- `start_ms` tính từ lúc dịch vụ nhận request; `parent_id` dựng lại cây span.
- `outcome`: `ok`, mã lỗi SSE (`analysis_error`, `agent_error`, …) hoặc
  `client_disconnected`. `status` của span: `ok`, `error`, `cancelled`,
  `unfinished` hoặc mã nghiệp vụ (`tool_timeout`, `http_503`, `deduplicated`, …).
- `summary.error_spans` đếm mọi span lỗi, kể cả span cha nhận lỗi lan lên (một lỗi
  401 làm `http.crm_report`, `query.fetch`, `tool.crm_query` cùng lỗi);
  `root_error_spans` chỉ đếm nơi lỗi phát sinh (span lỗi không có span con lỗi);
  `failed_tool_calls` đếm tool call lỗi.
- Lượt agent trả lời được nhưng có tool lỗi vẫn `outcome="ok"`; root span có thêm
  `tool_errors: ["crm_query:crm_auth_failed", …]` (`{tool}:{mã}`). Root span và span
  `agent.run` của lượt agent có `final_reason` (như trong snapshot); `agent.run` có
  `llm_failures` (số lần gọi LLM lỗi tạm thời); root có `forced_repair: [mã]` khi runner bắt
  sửa argument. Span `llm.chat_tools` có `attempt` (1, 2 khi thử lại), `provider_request_id`
  (`x-request-id` của OpenAI), `provider_processing_ms` (thời gian OpenAI tự xử lý) và, khi hết giờ,
  `timeout_phase` (`connect` = chưa tới OpenAI, `read` = chờ phản hồi). `agent_steps[].status` của
  bước LLM có thêm `llm_http_429`, `llm_http_5xx`, `llm_connection`.
- Span `llm`/`embedding`/`http` lỗi có thêm `http_status` (int) và `provider_error_code` (mã định
  danh `[a-z0-9_]{1,64}` của nhà cung cấp, vd `insufficient_quota` = hết credit,
  `rate_limit_exceeded` = gọi quá nhanh) khi exception có thuộc tính `status_code`/`code` (B5 W2,
  2026-11-18, `core/tracing.py`). Không ghi thông báo lỗi.
- Span tool lỗi có `error_detail`: lý do tool trả cho LLM, tách theo `; `, tối đa 5
  mục × 120 ký tự, **giá trị trong nháy bị thay bằng `'…'`** (thông báo validate có thể
  lặp lại giá trị LLM điền, vd. tên người).
- `tool.crm_query` có `attempt`, `credential_source` (`token` | `user_id`, không giá trị),
  hình dạng query (`dataset`, `mode`, `select`/`dimensions`/`metrics`, `filters` dạng
  `cột op`, `filter_value_counts`, `date_field`, `date_preset`, `limit`, `offset`),
  `ignored`, `date_from`/`date_to` (ngày đã đổi ra), `path_schemas` (chỉ khi lần biên dịch đầu
  báo thiếu quan hệ: bảng đã tải schema sống dọc đường dẫn, SCH-1), rồi `returned`, `total`, `has_more`,
  và `pages_left`/`crm_queries_left` khi số trang còn lại vượt số lần gửi CRM còn lại (LC-19).
  Các trường trên phản ánh lần đọc CRM. Sau khi dựng message, trace đầy đủ thêm
  `fetched_rows`, `visible_rows`, `omitted_rows` (số dòng lấy về, gửi model, bị lược).
  Span con `query.fetch` (`queries`) → `http.crm_report`×N (`dataset`, `status_code`).
- Mọi span `tool.*` của lượt agent (kể cả call lỗi) có `output_tokens` (token của message role=tool
  gửi lại LLM) và `truncated` (tool đã lược dòng/nguồn cho vừa `AGENT_TOOL_OUTPUT_TOKENS`); thêm
  `output_too_large: true` khi lược rồi vẫn quá trần (LLM nhận `tool_output_too_large`). Span tool
  không chạy (gộp trùng, vượt trần) cũng có. Root có `clarify_limit: N` khi runner thôi hỏi lại
  cùng các lựa chọn đã hỏi N lần (LC-20).
  Root span có `crm_query_attempts`, `crm_query_outcomes`. `tool.crm_schema` có `tables`,
  `cache_hits`. Chi tiết: [crm-agent README](flows/crm-agent/README.md) mục "Giám sát query".
- Token trong `summary` là usage **thật** do OpenAI trả về (agent, analysis, compose,
  embedding), khác ước tính trong `chat_history`.
- Trace chỉ chứa metadata: không có nội dung tin nhắn, câu hỏi agent gửi tool,
  output tool, prompt hay token CRM.
- Không có trace trả `404 trace_not_found`; database lỗi (kể cả bảng chưa tạo) trả
  `503 database_unavailable`. Endpoint chưa xác thực, như các GET Support Workspace khác.

Khi chạy local, đặt `LEARNING_API_ENABLED=true` trong `backend/.env` rồi khởi
động lại backend. Khi chạy Docker Compose, đặt biến này trong file `.env` ở
repository root; Compose sẽ truyền biến vào container backend. Nếu không bật
flag, FastAPI không đăng ký các route support-chat và trả `404`.

`POST /ai/learning` (`backend/app/modules/learning_ai/router.py`) chỉ
được include khi `LEARNING_API_ENABLED=true` (mặc định tắt) vì chưa có xác thực.

## `POST /ai/learning`

Chạy bước nạp hội thoại CRM từ `public.history_support_chat` → prefilter →
privacy (regex + Ollama). Segmenter/Extractor và lưu job **chưa** được nối; response
là kết quả chuẩn bị, không phải tri thức đã tạo.

Request (schema version `"1.0"`, field lạ bị từ chối):

```json
{"schema_version": "1.0", "session_id": "uuid", "retry_failed": false}
```

`retry_failed` được nhận nhưng chưa có tác dụng cho tới khi có bảng job.

Response `200` (`application/json`, header `X-Request-ID`). Chỉ có text **đã che**,
text gốc không bao giờ được trả về:

```json
{
  "schema_version": "1.0",
  "request_id": "…",
  "session_id": "…",
  "status": "ready",
  "reason": null,
  "source_id": "…",
  "checker_model": "qwen2.5:7b-instruct",
  "redaction_applied": true,
  "pii_types_detected": ["person_name", "phone"],
  "flags_by_locator": {"m4": ["pricing"]},
  "unverified_findings": 0,
  "residual_redactions": 0,
  "units": [{"locator": "m1", "role": "customer", "text": "Em là [PERSON_1], gọi em [PHONE_1]"}]
}
```

`status="skipped"` kèm `reason` (`no_customer_message`, `no_staff_message`,
`greeting_only`, `too_short`) và các trường privacy rỗng.

Lỗi trả `{"detail": {"code", "message", "request_id"}}` với message tổng quát:

| HTTP | `code` | Khi nào |
|---|---|---|
| 404 | `session_not_found` | Session không có row nào |
| 422 | (FastAPI) | `session_id` không phải UUID, sai `schema_version`, field lạ |
| 503 | `privacy_provider_not_configured` | Bật route nhưng thiếu `OLLAMA_BASE_URL`/`OLLAMA_MODEL` |
| 503 | `privacy_check_unavailable` | Ollama lỗi, sai schema hoặc không xác nhận đọc đủ message |
| 503 | `database_unavailable` | Không đọc được hội thoại |
| 500 | `internal_error` | Lỗi không mong đợi |

Lý do chi tiết (cửa sổ nào lỗi, loại exception) chỉ ghi log server, không trả client.

## Request ID

`RequestContextMiddleware` (`backend/app/api/middleware/request_context.py`) bọc
ngoài cùng app: sinh `request_id` (UUID) cho mỗi HTTP request, gắn vào
`request.state.request_id`, context var dùng cho log (`[request_id]` trong mọi
dòng log) và header response `X-Request-ID` (kể cả 500). ID client gửi chỉ được
dùng khi `TRUST_PROXY_REQUEST_ID=true` (reverse proxy luôn ghi đè header) và
khớp `^[A-Za-z0-9._-]{8,64}$`. Mọi `request_id` trong body lỗi và SSE trùng
với header. Mọi route (chat, workspace, documents, learning) trả lỗi JSON qua
`routers/sse.error_response`: `{"detail": {"code", "message", "request_id"}}` + header
`X-Request-ID`; route workspace và documents trước đây thiếu `request_id` (2026-12-11, thêm trường, tương thích ngược). Dòng log `http_request_finished` có `outcome=` do route ghi
(`ok`, mã lỗi SSE/HTTP, hoặc `client_disconnected`) vì SSE luôn trả HTTP 200.

## Xác thực theo kênh

Dịch vụ AI chỉ có một cách xác thực: **service key** của hệ thống tích hợp
(website backend, CRM backend), gửi server-to-server
`Authorization: Bearer qsk_<key_id>_<secret>`. Key chỉ lưu ở server tích hợp
(`.env`), **không** đưa xuống JavaScript trình duyệt. Khách website ẩn danh do
website backend tự quản lý (xem `widget-backend/README.md`); dịch vụ AI không
biết khách là ai.

Channel do **endpoint** quyết định (`/chat/website` → `website`, `/chat/crm` →
`crm`), không lấy từ body. Mỗi integration được cấp cho đúng một kênh
(`service_integrations.channel`); kênh của key chỉ để đối chiếu quyền: key gọi
endpoint khác kênh nhận `403 service_key_channel_mismatch`.

Dịch vụ tra `key_id` trong `public.service_keys` (chỉ lưu SHA-256 của secret),
so sánh hằng thời gian, kiểm tra `revoked_at`/`expires_at`, `disabled_at` và
`channel` của integration, rồi dựng principal `service`:

  | Trường | Nguồn |
  |---|---|
  | `subject_id` | `service_integrations.id` (giữ nguyên khi xoay vòng key) |
  | `tenant_id` | `service_integrations.tenant_id` (hiện cố định `qs_technology`) |
  | `credential_id` | `service_keys.id` (= `key_id`; audit/thu hồi) |
  | `acting_user_id` | CRM: `user_id` trong body; website: không có |
  | `roles`, `scopes` | rỗng (chưa dùng) |

  `user_id` là giá trị CRM khẳng định sau khi tự xác thực nhân viên; dịch vụ
  tin vì tin key. Key bị lộ thì có thể mạo danh mọi nhân viên của integration
  đó. Session website thuộc về integration website: dịch vụ tin website backend
  chỉ gửi `session_id` của đúng khách.

  Cấp và thu hồi key (chạy từ `backend/`, sau khi áp `backend/sql/service_keys.sql`):

  ```powershell
  # Integration mới: bắt buộc --channel; --name mặc định bằng integration-id
  python -m app.modules.chatbot.service_keys_cli create --integration-id website_main --channel website
  # Xoay vòng: cấp key mới cho integration đã có (giữ kênh/tên), rồi thu hồi key cũ
  python -m app.modules.chatbot.service_keys_cli create --integration-id website_main
  python -m app.modules.chatbot.service_keys_cli revoke --key-id <key_id>
  ```

## `POST /chat/website` và `POST /chat/crm`

Header:

- `Authorization: Bearer qsk_<key_id>_<secret>`: bắt buộc, key đúng kênh.
- `Idempotency-Key: <uuid>`: tùy chọn. Client tạo một key cho mỗi tin nhắn mới
  và giữ nguyên khi retry chính request đó. **Hiện chỉ được lưu vào
  `chat_history.idempotency_key`; backend chưa chống xử lý trùng.**

Body (schema version `"1.0"`, field lạ bị bỏ qua):

```json
{
  "schema_version": "1.0",
  "session_id": "optional-uuid",
  "message": {"text": "Câu hỏi của người dùng"},
  "client_context": {
    "locale": "vi",
    "timezone": "Asia/Ho_Chi_Minh",
    "page_url": "https://example.com"
  }
}
```

Body của `/chat/crm` khác website (field lạ, kể cả `client_context` và
`context_refs`, bị bỏ qua):

```json
{
  "schema_version": "1.0",
  "user_id": "employee_456",
  "crm_access_token": "<token CRM của nhân viên, tùy chọn>",
  "session_id": null,
  "message": {"text": "Hướng dẫn xử lý lỗi trên bộ điều khiển CNC F86"}
}
```

- `user_id`: bắt buộc, 1–128 ký tự sau khi strip.
- `crm_access_token`: tùy chọn, 1–4096 ký tự. Token CRM của chính nhân viên đó;
  tool CRM (`crm_schema`, `crm_query`) dùng làm `Authorization: Bearer` khi gọi
  Reporting API của CRM (`POST /api/v1/reports/query`, `GET /api/v1/reports/tables/{t}`), nên
  CRM phân quyền/phạm vi dữ liệu theo token. **Không** log, không lưu
  (`chat_sessions`, history, snapshot), không dùng để khớp session. Bỏ trống thì
  tool dùng `user_id` làm Bearer (hành vi cũ).
- Từ 2026-11-10 (D-005) `crm_query` đọc được mọi bảng nghiệp vụ trừ bảng/cột bị chặn, kể
  cả liên hệ khách hàng (phone, email, address) và ghi chú, trong phạm vi token. Vì vậy câu
  trả lời của `/chat/crm` có thể chứa dữ liệu cá nhân của khách: dữ liệu này đi qua
  provider LLM và được lưu trong `chat_history` như mọi câu trả lời khác.
- `session_id`: `null`/bỏ trống = hội thoại mới (nút "Cuộc trò chuyện mới");
  lượt sau gửi giá trị từ event `done`. Không phải bí mật: chỉ dùng lại được
  khi session cùng integration **và** cùng `user_id`.
- Câu trả lời của `/chat/crm` do **luồng agent** tạo khi server đặt
  `CRM_CHAT_FLOW=agent` (mặc định; thử nghiệm): agent gọi tool tra cứu tài liệu
  (và `crm_schema`/`crm_query` khi `CRM_REPORT_ENABLED=true`) rồi trả câu trả lời cuối
  trong **một** event `delta`. Request/response contract
  không đổi; không có trường mode trong body. `CRM_CHAT_FLOW=pipeline` đưa về
  luồng tra cứu như website (stream nhiều `delta`).
- Kiểm thử từ chatbot widget: widget-backend có route `POST /api/chat/crm`
  (chỉ bật khi đặt `CHATBOT_CRM_API_KEY`, `user_id` do trình duyệt gửi, không
  dùng production); widget gọi route này khi build với `VITE_CHATBOT_CHANNEL=crm`,
  gửi kèm `crm_access_token` từ `VITE_CRM_TEST_TOKEN` nếu có
  (xem `widget-backend/README.md`).

- `message.text`: 1–4.000 ký tự sau khi strip.
- `message.choice_ref` (2026-12-04, tùy chọn, cả hai endpoint): `{"choice_id": "<uuid>", "key": "<1–128 ký tự>"}`, gửi khi
  người dùng bấm một nút của event `choice`; `choice_id` = `choice_id` của event (= `history_id` của lượt đã hỏi),
  `key` = `options[].key` đã bấm. `text` vẫn bắt buộc: gửi đúng `label` đã bấm. Sai dạng thì bị bỏ (không 422). Server
  kiểm với lựa chọn đang chờ của phiên; chỉ khi khớp (`accepted`) mới dùng `key` (website: nối lại câu hỏi model bằng mã
  này, không qua bộ khớp văn bản; crm-agent: báo LLM phương án đã chọn trong `<session_state>`). Không khớp (lựa chọn
  đã hết hạn hoặc bị thay, mã lạ) hoặc cờ `CHAT_CHOICE_EVENTS_ENABLED` tắt: bỏ `choice_ref`, xử lý `text` như cũ;
  không có mã lỗi. Trace gốc ghi `choice_ref_status` (`disabled` | `accepted` | `stale` | `unknown_key`).
- `message_id` do server sinh (trùng `chat_history.id`); `message_id` hay
  `channel` client gửi bị bỏ qua.
- `session_id`: phải là UUID (sai định dạng → 422). Thiếu → server tạo session
  mới thuộc principal hiện tại (`public.chat_sessions`). Có → chỉ dùng lại khi
  session cùng principal (`principal_type`, `subject_id`, `tenant_id`,
  `acting_user_id`), cùng
  kênh, chưa revoked/expired; mọi trường hợp khác trả `404 session_not_found`
  (không tiết lộ session tồn tại). Session cũ chỉ có trong `chat_history`
  (trước khi có `chat_sessions`) cũng nhận 404: client xóa `session_id` và bắt
  đầu hội thoại mới.
- `client_context.timezone`: tên dạng IANA (`Area/City`), tối đa 64 ký tự;
  `page_url` tối đa 2.048 ký tự; `locale` dạng `vi` hoặc `vi-VN`.
- `branch` chưa dùng (luôn `null`); CRM không có branch tra cả
  `crm-technical` và `crm-sale`.

Lỗi trước khi mở stream trả JSON `{"detail": {"code", "message", "request_id"}}`:

| HTTP | `code` | Khi nào |
|---|---|---|
| 401 | `invalid_service_key` | Cả hai endpoint: key thiếu, sai định dạng, không tồn tại, sai secret, bị thu hồi, hết hạn, hoặc integration bị disable. Cùng một body cho mọi lý do (kèm `WWW-Authenticate: Bearer`); lý do chỉ ghi log `Service key rejected reason=... key_id=...` |
| 403 | `service_key_channel_mismatch` | Key hợp lệ nhưng cấp cho kênh khác endpoint (ví dụ key website gọi `/chat/crm`) |
| 404 | `session_not_found` | `session_id` không thuộc principal/kênh, bị thu hồi hoặc hết hạn |
| 409 | `session_busy` | Phiên đang có một lượt khác chưa trả lời xong (gửi đúp, hai tab). Client chờ lượt trước kết thúc rồi gửi lại; lease tự hết hạn sau `CHAT_TURN_LEASE_S` nếu tiến trình chết |
| 422 | `invalid_idempotency_key` | `Idempotency-Key` không phải UUID |
| 422 | (FastAPI) | Body sai schema |
| 503 | `provider_not_configured` | Chưa đặt `OPENAI_API_KEY` |
| 503 | `database_unavailable` | Không đọc/tạo được session hoặc lease của phiên, hoặc không tra được service key (không quy thành 401) |

Áp dụng `backend/sql/chat_sessions.sql` trên Supabase trước khi deploy (gồm cột
`turn_lease_until` cho lease theo phiên).

## `POST /workspace/flow-tests/website` và `POST /workspace/flow-tests/crm`

Lượt thử của màn Quản lý luồng (D-016, 2026-11-29). **Chỉ mount khi `FLOW_TEST_ENABLED=true`** (mặc định tắt;
chưa có xác thực Workspace, TR-16; chỉ bật ở môi trường kiểm thử). Không cần service key.

- Body giống hệt `POST /chat/website` / `POST /chat/crm` (`WebsiteChatIn`, `CRMChatIn`; CRM gửi `user_id` và
  `crm_access_token` của tài khoản kiểm thử). Response, SSE event và mã lỗi giống route thật vì đi đúng cùng đường
  (`ChatbotService`, phiên, lease, trace).
- Khác route thật: lượt ghi `chat_history.origin = 'test'` (Lịch sử và số liệu Workspace mặc định bỏ qua); phiên
  thuộc principal riêng `workspace_flow_test` (`authn_method = workspace_flow_test`), không lẫn phiên của website
  backend hay CRM backend.
- Header tuỳ chọn `X-Flow-Tester`: định danh người thử (Workspace gửi tài khoản đang đăng nhập; thiếu thì dùng địa
  chỉ client). Chỉ để giới hạn, không phải xác thực.
- Giới hạn trong một tiến trình: `FLOW_TEST_MAX_CONCURRENT` (2) lượt thử cùng lúc, `FLOW_TEST_MAX_PER_TESTER` (1) lượt
  mỗi người; vượt → **`429 flow_test_busy`**, không chạy lượt. Chỗ được nhả khi stream kết thúc (kể cả lỗi, client
  ngắt); chỗ bị bỏ quá 10 phút được thu hồi. Route thật không đi qua giới hạn này.

## Response và SSE contract

Route trả `StreamingResponse` với:

- `Content-Type: text/event-stream`;
- `Cache-Control: no-cache, no-transform`;
- `X-Request-ID` do middleware tạo và expose qua CORS.
- `X-Session-ID`: session đã resolve (trùng `session_id` trong event `done`),
  gửi trong header để bên tích hợp lưu trước khi đọc body (widget-backend đặt
  cookie từ header này).

Các event hiện có:

```text
event: delta
data: {"text":"..."}

event: sources
data: {"items":[{"source_id":"S1","title":"...","doc_id":"...","pages":"23","images":[{"url":"https://...","page":23,"printed_page":24}]}]}

event: status
data: {"id":"retrieval:task-retrieve-q1","step":"retrieval","state":"done","target":"F54","count":4,"score":0.75,"docs":["f54-installation-en"]}

event: choice
data: {"choice_id":"...","kind":"model","source":"website_qa","question_type":"choose","options":[{"n":1,"label":"Astro 6AH","key":"6AH"}],"allow_free_text":true}

event: done
data: {"request_id":"...", "session_id":"...", "history_id":"..."}

event: error
data: {"code":"...", "message":"...", "request_id":"..."}
```

`sources` (D-014, 2026-11-21): nguồn mà câu trả lời đã trích dẫn (`[S#]`) kèm ảnh của chunk, **chỉ phát khi
`CHAT_SOURCES_ENABLED=true`, đủ `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` và câu trả lời có trích dẫn**; nếu có thì
đến sau mọi `delta` và trước `done`, tối đa một lần. `images[].url` là URL ký của Supabase Storage (bucket private, hết
hạn sau `ASSET_URL_TTL_S`, mặc định 900 giây), không lưu vào lịch sử; mỗi nguồn tối đa `SOURCE_IMAGES_MAX` ảnh (mặc định
3), `images` rỗng khi ký lỗi. `pages` là chuỗi ("23" hoặc "23-25"), có thể `null`. Client cũ bỏ qua event lạ nên tương thích
ngược; widget-backend chuyển tiếp nguyên văn. Thứ tự `items` là thứ tự xuất hiện trong câu trả lời; widget đánh số hiển thị
1, 2, 3… theo thứ tự này thay cho mã `S#`. Từ 2026-12-16 mỗi item có thêm (tùy chọn, có thể `null`): `doc_title` (tên tài
liệu, để gom nguồn) và `verified` khi nguồn là câu đã duyệt D-020: `{"approved_by": "staff"|"expert", "version", "updated_at"}`
(vai trò, không có tên người; widget website chỉ hiện nhãn chung). `cited_sources` của `/history` cùng dạng.

`status` (WU-17 đợt 3A, 2026-11-26): bước xử lý của lượt cho dòng hoạt động AI của widget, **chỉ phát khi
`CHAT_STATUS_EVENTS_ENABLED=true`** (mặc định tắt). Có thể đến nhiều lần, trước và xen giữa `delta`. Mỗi event là
`{"id","step","state", …}`; cùng `id` thì cập nhật dòng cũ (tra cứu song song và tool song song có `id` riêng).
- `step`: `security` | `context` | `analysis` | `retrieval` | `direct` | `handoff` | `tool` | `compose`
  (`catalog`, `clarify` dành sẵn, chưa phát).
- `state`: `running` | `done` | `warn` (tra cứu không thấy đoạn nào) | `retry` (lỗi tool AI tự sửa được) | `error` | `skipped`.
- Trường tuỳ bước (chỉ định danh và số đếm): `turns` (context), `intent`, `models[]` (analysis), `target` (model),
  `count`, `score` (cosine 0–1), `docs[]` (mã tài liệu) (retrieval), `tool` (`crm_schema`/`crm_query`/`product_docs_ask`),
  `rows` (số dòng CRM), `count` (số nguồn của `product_docs_ask`), `code` (mã lỗi, vd `request_blocked`,
  `retrieval_error`, mã lỗi tool).
- Không có câu chữ hiển thị, câu hỏi, nội dung tài liệu hay giá trị dữ liệu CRM; widget tự dịch theo ngôn ngữ câu hỏi.
- Nguồn: `services/status_events.py` ánh xạ mốc mở/đóng span của tracing (`core.tracing.listen`); bước lồng trong
  tool (pipeline của `product_docs_ask`) gộp vào dòng của tool. Client cũ bỏ qua event lạ; widget-backend chuyển
  tiếp nguyên văn.

`choice` (2026-12-04, D-017): các phương án khi lượt kết thúc bằng câu hỏi lại, để client hiện nút. **Chỉ phát khi
`CHAT_CHOICE_EVENTS_ENABLED=true`** (mặc định tắt); đến sau mọi `delta` và `sources`, trước `done`, tối đa một lần, chỉ
ở lượt thành công. Câu hỏi dạng văn bản vẫn nằm đủ trong `delta`.
- `choice_id`: `history_id` của lượt này (trùng `done.history_id`); client gửi lại trong `message.choice_ref`.
- `kind`: `model` | `person`; `source`: `website_qa` (câu hỏi model của pipeline, cả `/chat/crm` khi
  `CRM_CHAT_FLOW=pipeline`) | `crm_agent` (lượt agent kết thúc `ambiguous`, LC-20).
- `question_type`: `confirm` (một phương án) | `choose`. Câu hỏi không có ứng viên (`open`) không phát.
- `options`: 1–6 phần tử `{n, label, key}`; `label` là tên hiển thị (model: tên kèm mã; nhân viên: họ tên),
  `key` là mã model, username hoặc user_id. Không có email, số điện thoại.
- `allow_free_text`: luôn `true`; client có ô "Khác…" để tự nhập.
- Website: câu hỏi model ở cuối câu trả lời chung (không chặn) chỉ phát khi có ít nhất 2 ứng viên. crm-agent: chỉ phát
  khi câu trả lời của LLM chứa nhãn hoặc mã của ít nhất 2 phương án (1 khi chỉ có 1); không đạt thì trace gốc ghi
  `choice_suppressed=true`. Trace gốc ghi `choice_options` khi phát.
- Lưu vào `retrieval_snapshot.choice`; `GET /history` trả lại trong trường `choice`. Client cũ bỏ qua event lạ;
  widget-backend chuyển tiếp nguyên văn.

`span` (D-016 B4, 2026-11-29): **chỉ phát trên `/workspace/flow-tests/*`** (`stream_chat(span_events=True)`); `/chat/website`,
`/chat/crm` không bao giờ phát. Mỗi mốc mở/đóng của một span trong trace của lượt (sau khi stream bắt đầu; không có span gốc
`chat.request` và các span mở phiên, giữ/nhả phiên):
`{"phase": "start"|"end", "span_id", "parent_id", "name", "kind", "start_ms", "attributes"}`; `end` thêm `duration_ms`, `status`
(cùng nghĩa với `GET /trace`). Chỉ metadata (thuộc tính đã cắt ngắn như trace), không có câu hỏi, câu trả lời hay dữ liệu CRM.
Xen giữa `status`/`delta`, luôn trước `done`; client đọc trace đầy đủ bằng `history_id` của `done`. Nguồn:
`services/span_events.py` qua `core.tracing.listen`, gắn theo từng request.

`done.history_id` (WU-17 đợt 2, P0-01): mã lượt đã xác nhận commit `completed` (= `message.message_id` của request, = `id` của lượt
trong `/history`), để client mở đúng lượt ở Workspace (`/conversations/{session_id}?turn={history_id}`). Chỉ thêm
khoá; widget-backend chỉ gỡ `session_id`, giữ `history_id`.

Client phải đọc theo SSE framing, nhận nhiều `delta`, chỉ coi request thành
công khi nhận `done`, và xử lý `error` theo `code`. Các mã lỗi chính:

- Lỗi HTTP trước khi stream: xem bảng ở mục trên.
- SSE `request_blocked`: request bị SecurityStage chặn.
- SSE `context_error`: context/pruning không chuẩn bị được.
- SSE `analysis_error`: không phân tích/lập kế hoạch/dựng prompt trả lời được
  (`AnalysisError`, `ExecutionError`, `AnswerCompositionError`: timeout hoặc lỗi
  provider ở bước phân tích, output sai schema, plan không hợp lệ). Xảy ra trước
  khi có `delta`.
- SSE `agent_error` (chỉ `/chat/crm` khi chạy agent): lượt agent không hoàn tất
  (`agent_timeout` hết thời gian của lượt, `agent_empty_answer`,
  `agent_context_missing`; mã chi tiết chỉ ghi log). Lỗi của từng tool không làm
  hỏng lượt: agent nhận mã lỗi tool và vẫn trả lời.
  Mã lỗi của tool CRM gửi cho agent (và ghi trong
  `tool_errors`): `crm_query_invalid` (chỉ `crm_schema`/`crm_query`: CRM trả 400 cho
  query do LLM dựng hoặc bảng không cho dùng; LLM sửa và gọi lại),
  `crm_user_missing` (không có nhân viên gắn với lượt),
  `crm_auth_failed` (CRM trả 401), `crm_forbidden` (CRM trả 403: tài khoản không có
  quyền với dataset, vd thiếu `auth.manage_roles`), `crm_report_contract_error`
  (Reporting API trả 400 cho query do code dựng, vd lấy `known_values`; chi tiết chỉ ghi
  log ERROR), `crm_unavailable` (timeout, 5xx, body lạ), `tool_invalid_args` (argument
  sai kiểu, tên bảng lạ kèm gợi ý, đường dẫn bị policy/compile chặn kèm lý do, hoặc yêu cầu phân trang không hợp lệ khi `CRM_PAGINATION_GUARD=enforce`),
  `crm_identifier_unverified` (chỉ `crm_query` khi `CRM_IDENTIFIER_GUARD=enforce`: filter `eq`/`in` trên cột uuid hoặc
  `username` có giá trị không có nguồn trong output tool của lượt, `facts` hay tin nhắn của lượt, hoặc có nguồn nhưng
  sai loại định danh của cột đích; chặn trước khi gọi CRM, LLM tra lại định danh rồi gọi lại; chi tiết nêu cột và vị trí,
  không nêu giá trị).
- SSE `provider_error`: lỗi trong phần xử lý provider/stream câu trả lời, lỗi không phân loại
  hoặc không xác nhận được việc lưu lượt. Có thể đã nhận `delta`. Không phát `done` trên nhánh này.

Ánh xạ exception → SSE `code` nằm ở `backend/app/modules/chatbot/routers/sse.py`.

Lỗi xử lý sau khi nạp context (analysis, execution, compose, stream) được ghi
`chat_history` với `status='error'`, kèm phần câu trả lời đã sinh nếu có và DB ghi được.
Nếu client ngắt trước khi bắt đầu ghi, backend ghi `status='cancelled'` kèm phần đã sinh,
không cập nhật `conversation_state`. Ngắt khi đang ghi thì chờ kết quả của giao dịch đã bắt đầu,
không tạo lượt thứ hai. Phiên được lưu trước khi gửi `X-Session-ID`, có thể chưa có lượt nào.
Lịch sử có thể đọc từ DB chính khi nhận `done`. Trace vẫn lưu riêng sau khi kết thúc stream.

Thông báo trả client phải tổng quát; không trả detector rule, stack trace,
secret hoặc nội dung log nội bộ.

## Quy tắc triển khai endpoint

1. Schema request/response phải explicit, versionable và đặt trong module
   tương ứng; không dùng `dict` tùy ý để thay thế contract.
2. Router không gọi trực tiếp LLM provider, không chứa business rule và không
   truy cập database ngoài dependency wiring.
3. Dependency dùng để cung cấp service/repository và infrastructure cần thiết.
4. Service điều phối stages; stage trả typed decision/domain result, không tự
   tạo HTTP response.
5. Repository là ranh giới duy nhất cho persistence. History context chỉ đọc
   các record `status='completed'`; record blocked được audit riêng.
6. Lỗi phải được phân loại và ánh xạ rõ ràng. Không nuốt exception hoặc trả
   success-shaped fallback.
7. Thay đổi schema, SSE event, error code hoặc status code là thay đổi API và
   phải cập nhật tài liệu/test liên quan.
8. Secrets và cấu hình triển khai lấy từ environment/settings; không ghi vào
   source hoặc response.

## Trạng thái

File này chỉ giữ contract. Trạng thái và giới hạn hiện tại của từng phần:
[chat-platform](flows/chat-platform/STATE.md) (CORS, history, session, health),
[website-qa](flows/website-qa/STATE.md) (retrieval, câu cố định, SSE nguồn),
[crm-agent](flows/crm-agent/STATE.md) (tool, phân quyền), [learning](flows/learning/STATE.md).
Nội dung mục "Trạng thái và giới hạn hiện tại" cũ được chép nguyên văn ở
[chat-platform/LOG-archive-2026-11-11.md](flows/chat-platform/LOG-archive-2026-11-11.md).

### Ngoại lệ CRM DEV theo user_id

Khi CRM_WIDGET_USER_ID_ONLY bật trên DEV, API /api/chat/staff và /reviews dùng user_id do CRM cung cấp. Không gọi API danh tính. BFF loại token khỏi mọi yêu cầu duyệt và chat ngoài nhóm Agent. Origin của POST phải là origin iframe, thiếu hoặc sai trả 403 origin_not_allowed. SDK không đổi hai tham số. Cờ tắt giữ kiểm tra danh tính hiện có. Demo riêng có tiền tố /demo cho iframe và API, cookie chỉ dùng ở /demo/api.

## CRM DEV · xác nhận câu nối tiếp

POST /chat/crm/reviews/drafts/context trả thêm question khi có duy nhất nguồn duyệt khớp chính xác với câu khôi phục. Nhân viên xem question và base_version. POST /chat/crm/reviews/drafts cho lượt này cần confirmed_question và confirmed_version tương ứng, kể cả khi sửa tiếp bản nháp. BFF chỉ chuyển hai trường này khi tạo nháp. Các lượt khác và phiếu có queue_version giữ hợp đồng cũ. Thiếu hoặc sai bằng chứng xác nhận trả 409 review_outdated, duyệt thẳng từ câu rút gọn trả 422 turn_not_reviewable. Vẫn dùng session, history_id, revision và digest cũ. Không phát nội dung JSON kiểm nguồn trong SSE.
