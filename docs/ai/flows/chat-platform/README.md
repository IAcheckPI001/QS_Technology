# Nền tảng chat dùng chung (chat-platform)
[Lab CSKH](../../reports/2026-12-18-service-lab/README.md) · P0.4 chọn lời đáp giao tiếp qua trạng thái nội bộ sau phân tích. Không đổi hợp đồng HTTP, SSE hoặc DB. CRM DEV dùng mã phản hồi xã giao nội bộ. BFF và API cùng đọc danh sách Agent bổ sung, không cấp quyền duyệt. [CRM DEV theo user_id](../../reports/crm_widget_embed.md) tách service key, schema và phiên khỏi demo. Không dùng token để xác minh ID.
D-019 dùng `history_id` từ `done` đã commit. [Phản hồi CRM](../learning/README.md) kiểm lại
session, tenant, integration và nhân viên. Không lấy lease chat khi chờ hoặc nhận kết quả.
D-021 dùng key widget cho kiểm quyền và quyết định của chuyên gia. Callback cũ có key riêng
và bị chặn ở tenant dùng D-021. Route cũ của các integration khác giữ nguyên.
[D-022](../learning/README.md) chỉ thử trong PostgreSQL tạm. Cờ `CRM_REVIEW_DRAFTS_ENABLED`
mặc định tắt. Nháp không có trong lịch sử, trace hoặc truy vấn tri thức. BFF giữ cookie staff.
CRM DEV chỉ cho phép bảng nháp riêng với RLS, khóa ngoại nội bộ và tác vụ dọn định kỳ. [Điều kiện triển khai](../../rules/deploy-rules.md).
[SDK localhost](../../reports/crm_widget_embed.md) tạo key tạm cho lab. Đăng xuất xóa cookie staff, không xóa lịch sử trong DB. Chế độ Supabase lưu bốn bảng thử tách biệt với public trong schema qs_widget_lab.
Snapshot lưu `retrieval_domains` theo thứ tự tra cứu để chọn domain cho tri thức bổ sung khi không có hit. [A/B CRM DEV](../../reports/2026-12-17-crm-dev-ab/README.md) triển khai nhóm cờ riêng cho crm-api qua crm-profile, giữ nguyên giao thức SSE. [Nạp model CRM DEV](../../reports/2026-12-17-crm-technical-coverage/README.md) dùng hàm nạp model chung cho API chính và crm-api trước khi tạo agent, giữ nguyên demo.

Phần của lượt chat dùng chung cho [website-qa](../website-qa/README.md) và
[crm-agent](../crm-agent/README.md): khởi động, xác thực service key, session, lease, ghi
history, trace, health. Trạng thái ở [STATE.md](STATE.md), lịch sử ở [LOG.md](LOG.md). Bản mô
tả trước 2026-11-11: [LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md).

Dịch vụ demo dùng key riêng, API loopback và tenant qs_widget_dev. Xác thực Basic ở BFF. [Vận hành](../../rules/deploy-rules.md).

## Ba thành phần khi chạy

```text
Trình duyệt (widget src/chatbot)
  └─ cookie HttpOnly qs_visitor, qs_chat_session ─▶ widget-backend/ (Node, :8787)
       └─ Bearer qsk_… (key kênh website) + {session_id, message} ─▶ dịch vụ AI (:8000) POST /chat/website
CRM backend ─ Bearer qsk_… (key kênh crm) + {user_id, session_id, crm_access_token?, message} ─▶ POST /chat/crm
Support Workspace (trình duyệt) ─▶ GET /chatbot/... (chưa xác thực)
```

Dịch vụ AI chỉ xác thực service key và không biết khách website.

## Startup

`backend/app/main.py`: cấu hình logging, tạo FastAPI app, CORS, include
`api/v1/router.py`, bọc ngoài cùng bằng `RequestContextMiddleware` (request ID, access log có
`outcome`). Lifespan tạo `OpenAIProvider` và `Retriever` khi có `OPENAI_API_KEY`, dựng
`AgentRunner` khi `CRM_CHAT_FLOW=agent`, dựng pipeline privacy khi `LEARNING_API_ENABLED`.
Router không tự khởi tạo provider hay repository.

## Một lượt chat (phần dùng chung)

```text
RequestContextMiddleware (request_id) → dependency: RequestContext, ServiceAuthService (key đúng kênh), Idempotency-Key
 → router parse schema kênh (WebsiteChatIn / CRMChatIn); CRM: principal.acting_for(user_id)
 → SessionAccessService: INSERT phiên mới kèm lease hoặc kiểm quyền phiên cũ (khác → 404), commit
 → SessionTurnLease (phiên cũ): UPDATE nguyên tử chat_sessions.turn_lease_until, đang chạy → 409 session_busy
 → header X-Session-ID, TurnHistory đọc context bằng giao dịch riêng nếu qua security
 → ChatbotService.stream_reply: luồng website-qa hoặc crm-agent
 → routers/sse.py phát delta trong lúc sinh
 → TurnHistory ghi chat_history qua HistoryRepository và xác nhận commit
 → sources?, choice?, done {request_id, session_id, history_id} | error
 → giải phóng lease, đóng trace (log chat_trace, lưu chat_traces khi bật)
```

| Vùng | File | Vai trò |
|---|---|---|
| App, middleware | `main.py`, `api/middleware/request_context.py`, `core/request_context.py`, `core/logging.py` | Request ID, access log, log stdout có `[request_id]` |
| Route | `chatbot/routers/chat.py`, `sse.py`, `workspace.py`; `api/v1/health.py` | `POST /chat/*`, ánh xạ lỗi SSE, GET Support Workspace, health |
| Dependency | `chatbot/dependencies.py` | Service, repository, auth theo kênh, `Idempotency-Key` |
| Service | `chatbot/services/chat_service.py`, `session_access.py`, `service_auth.py`, `turn_history.py` | Điều phối lượt, session + lease, xác thực key, giao dịch đọc context và ghi lượt |
| Repository | `chatbot/repositories/history_repository.py`, `chat_session_repository.py`, `trace_repository.py` | `chat_history`, `chat_sessions`, `chat_traces` |
| Service key | `core/security/service_key.py`, `chatbot/service_keys_cli.py` | Băm, cấp, thu hồi key theo kênh |
| Tracing | `core/tracing.py` | Cây span trong tiến trình, chỉ metadata |
| DB | `db/engine.py`, `session.py`, `health.py`, `db/models/` | Engine, session, model ORM |
| Cấu hình | `core/config.py` | Một `Settings` cache dùng chung |

Khi thử [khóa phụ của bản duyệt](../learning/README.md#thử-nghiệm-nhận-lại-bản-duyệt), snapshot lưu digest `review_lookup` nếu đủ điều kiện, hoặc `review_blocked` khi câu viết lại đổi phạm vi số trục. Trong [P1.4.5–6](../../reports/2026-12-17-p145-p146/README.md), có thể lưu thêm digest `review_io_alias` cho biến thể nhãn I/O. Các trường đều tùy chọn. Snapshot cũ vẫn đọc được. [P1.4.7](../../reports/2026-12-17-p147-paraphrase/README.md) Cờ CRM_REVIEW_PARAPHRASE_ENABLED mặc định tắt. Trường review_expand chỉ dùng trong RetrievalRequest nội bộ, không đưa vào snapshot. [P1.4.8](../../reports/2026-12-17-p148-analysis/README.md) Cờ CRM_REVIEW_PRESERVE_QUERY_ENABLED mặc định tắt, cần cả khóa phụ và mẫu diễn đạt lại. Trace dùng rule_id crm_standalone. [P1.4.9](../../reports/2026-12-17-p149-conditions/README.md) CRM_REVIEW_CONDITIONS_ENABLED cần các cờ của P1.4.8. Chỉ thị bổ sung yêu cầu bật kiểm chứng nguồn.

## Contract

[api_guidelines.md](../../api_guidelines.md): "Request ID", "Xác thực theo kênh",
"`POST /chat/website` và `POST /chat/crm`", "Response và SSE contract", "Support chat history"
(gồm `/trace`).

## Bất biến

- Session chỉ dùng lại khi principal (`principal_type`, `subject_id`, `tenant_id`,
  `acting_user_id`) và kênh khớp, chưa revoked/expired; UUID khác → 404 `session_not_found`.
- Transaction của request **không** UPDATE dòng `chat_sessions` của phiên đã có: lease chạy
  trên connection riêng và sẽ bị chính khóa dòng chặn. Lệnh lease đặt `lock_timeout = 3s`.
  Triệu chứng khi vi phạm (sự cố 2026-10-30): mọi lượt trên phiên đã có treo ~30 giây tới
  `statement_timeout`, widget-backend trả 502. Test dùng fake nên không tái hiện được khóa
  dòng; nguyên nhân khác cần xét: phiên bản FastAPI (STATE), cạn pool kết nối DB.
- Lease được giải phóng khi stream kết thúc vì bất kỳ lý do gì (shield trước cancel của
  anyio); tự hết hạn sau `CHAT_TURN_LEASE_S` (phải lớn hơn `AGENT_TURN_TIMEOUT_S`).
- `get_chat_db_session` chỉ phục vụ auth và mở phiên. Phiên mới có lease ngay từ INSERT,
  commit trước header để lượt ngắt sớm vẫn có phiên. Có thể còn phiên rỗng nếu ghi lượt thất bại.
  Phiên cũ kết thúc giao dịch đọc trước khi lấy lease. Không giữ kết nối đọc context khi đợi model.
- Context chỉ đọc history `completed`. `conversation_state` hỏng field nào thì bỏ field đó. Trường [`crm_page`](../../reports/crm_pages_p0_2026-12-14.md) tùy chọn chỉ giữ metadata của bảng, không nhân bản hàng CRM.
  `TurnHistory` ghi cả bốn trạng thái bằng giao dịch ngắn độc lập, không dựa vào cleanup của FastAPI.
  Chỉ gửi `done` sau commit `completed`. Lỗi commit thì mở giao dịch mới kiểm tra một lần theo
  `session_id`, `history_id` và trạng thái. Không ghi lại. Không xác nhận được thì phát
  `provider_error` nếu còn kết nối. Trace có `history.verify`, `history_commit_recovered` khi
  xác nhận được, hoặc `history_status=write_failed` khi thất bại.
- Ngắt trước khi bắt đầu ghi thì ghi `cancelled` kèm phần đã sinh. Ngắt trong lúc ghi thì chờ
  giao dịch đang chạy kết thúc, không ghi thêm `cancelled`. Nhả lease trong finally sau đó.
  Trace lưu sau khi nhả lease, có thể chưa đọc được ngay khi nhận `done`.
- Trace và log chỉ chứa metadata: không có nội dung tin nhắn, prompt, argument/output tool,
  câu trả lời hay `crm_access_token`. Ngoại lệ duy nhất (2026-11-11) là audit `crm_query`, nằm sau `CRM_QUERY_AUDIT_LOG` (mặc định tắt):
  - ghi argument và body query vào logger riêng `app.crm_query.audit`;
  - không ghi vào trace;
  - xem [crm-agent README](../crm-agent/README.md#giám-sát-query-llm-dựng-crm_query).
- Số liệu tổng hợp hay UUID giả chỉ dùng trong fixture test, không bao giờ thành số đo
  production.

## Cấu hình

| Biến | Mặc định | Tác dụng |
|---|---|---|
| `DATABASE_URL` | bắt buộc | |
| `DATABASE_POOL_MODE`, `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`, `DATABASE_POOL_RECYCLE` | `session`, 5, 5, 1800 | Cân với số lượt agent × tool song song × task retrieve |
| `CHAT_TURN_LEASE_S` | 120 | |
| `CHAT_TRACE_PERSIST`, `CHAT_TRACE_MAX_SPANS` | `false`, 500 | API chính dùng public.chat_traces. CRM DEV dùng TraceRepository với factory riêng của qs_crm_dev sau khi áp crm_widget_dev_traces.sql. Demo không lưu. |
| `CHAT_TOKENIZER_WARMUP` | `false` | Khởi tạo bộ đếm theo OPENAI_MODEL trong lifespan. DEV đóng gói o200k_base và cl100k_base ở bước build theo [quy tắc deploy](../../rules/deploy-rules.md). |
| `FLOW_TEST_ENABLED`, `FLOW_TEST_MAX_CONCURRENT`, `FLOW_TEST_MAX_PER_TESTER` | `false`, 2, 1 | Route lượt thử Quản lý luồng (`routers/flow_tests.py`, D-016): dùng lại `chat._chat`, đặt `RequestContext.origin="test"`, principal `workspace_flow_test`; giới hạn ở `services/flow_test_slots.py`. Chỉ môi trường kiểm thử. Cấu hình model/prompt riêng cho Website ở [website-qa](../website-qa/README.md#cấu-hình-trên-quản-lý-luồng) |
| `CORS_ORIGINS`, `CORS_ALLOW_CREDENTIALS`, `TRUST_PROXY_REQUEST_ID`, `LOG_LEVEL` | localhost, `false`, `false`, `INFO` | Xem [deploy-rules.md](../../rules/deploy-rules.md) |

SQL áp tay (`backend/sql/`): `chat_sessions.sql`, `service_keys.sql`,
`chat_history_workspace.sql`, `chat_traces.sql`, `chat_conversations.sql`, `chat_origin.sql` (nguồn lượt
`live`/`test`, D-016); thứ tự ở deploy-rules.md.

## Báo cáo chi phí cho CRM

CRM_COSTS_REPORT_AFTER lọc tổng hợp, lịch sử và trace live sau mốc cố định theo tenant. Số dư dùng mốc đối soát riêng.

[API](../../crm-costs/README.md) · [Bàn giao giao diện](../../crm-costs/Giao-dien.md).
`routers/costs.py` nhận yêu cầu, `dependencies.py` kiểm tra service key, tenant và quyền,
`services/cost_report.py` tính tiền và dự báo, `repositories/cost_repository.py` tổng hợp SQL,
`schemas/costs.py` định nghĩa contract. Không gọi LLM. Không đổi SSE hoặc cách ghi chat.

1. Trên API chính, kiểm tra `public.chat_sessions` có chủ phiên và đúng tenant, `chat_history`
   có `origin`, `retrieval_snapshot`, `cost_usd`, đã có `service_keys` và `chat_traces`.
   Áp [chat_costs.sql](../../../../backend/sql/chat_costs.sql) rồi `chat_cost_balance.sql` (số dư ước tính từ mốc đối soát, nạp và lượt live, chống trùng theo tenant và event_id) thủ công trong đợt bảo trì trước khi bật.
   Có tạo index trên lịch sử. Bảng ngân sách bật RLS, backend phải dùng vai trò được phép đọc/ghi.
2. Dành riêng hai ID bên dưới. Kiểm tra chưa bị hệ thống khác dùng và cùng tenant với các phiên
   cần báo cáo. CLI tạo mới với tenant `qs_technology`. Từ `backend` chạy trong terminal bảo mật.

   ```powershell
   .\venv\Scripts\python.exe -m app.modules.chatbot.service_keys_cli create --integration-id qs_costs_reader --channel crm
   .\venv\Scripts\python.exe -m app.modules.chatbot.service_keys_cli create --integration-id qs_costs_manager --channel crm
   ```

3. Lưu hai khóa riêng tại backend CRM. Khóa đầy đủ hiện một lần. Chỉ cấp manager khi cần sửa.
   Hai ID dành riêng bị chặn ở chat và duyệt ngay cả khi báo cáo tắt. Không chuyển khóa qua gói UI.
4. Trên môi trường đã duyệt, đặt `CRM_COSTS_API_ENABLED=true`, kiểm tra `USD_TO_VND_RATE`.
   Chỉ đặt `CRM_COSTS_TEST_OWNER=qs_technology` nếu cho phép tenant này xem **toàn bộ** lượt
   `workspace_flow_test` của tenant `workspace`. Bật `CHAT_TRACE_PERSIST` nếu cần lưu bước từ nay.
   Không cần bật API Workspace. Khởi động lại, chỉ cho phép backend CRM gọi `/chatbot/costs/*`.
5. Kiểm `/health/db`, GET tổng quan, lịch sử và một trace. Kiểm 401 khi thiếu khóa, 403 khi
   dùng reader sửa ngân sách, tenant khác không đọc được trace. Thử PUT trên kỳ thử rồi khôi phục.
   So `total` với lịch sử cùng kỳ và nguồn, loại dữ liệu mồ côi hoặc chưa từng dùng AI.
6. Khi cần tắt, đặt cờ về false, khởi động lại và thu hồi các khóa bằng CLI `revoke --key-id`.
   Giữ bảng ngân sách và lịch sử. Ngoại lệ được QS duyệt ngày 19/12/2026 qua CRM_COSTS_INCLUDE_QS_WIDGET. Chỉ qs_technology live đọc thêm kênh crm của tenant qs_crm_dev trong schema qs_crm_dev. Dùng schema_translate_map cho từng truy vấn đọc, gộp theo thời gian và UUID. Không chuyển schema ghi ngân sách hay số dư. Không gộp demo hoặc tenant khác.

## Test

```powershell
# từ backend/
.\venv\Scripts\python.exe -m pytest tests\chatbot tests\api
```

Test riêng: `test_chat_routes`, `test_session_access`, `test_service_key`, `test_chat_history`,
`test_history_api`, `test_cancelled_turn`, `test_state_loading`, `test_tracing`, `test_config`,
`tests/api/test_cors.py`, `test_request_context_middleware.py`, `test_turn_history.py`.
Đặt `QS_TEST_PG_BIN` trỏ tới thư mục chứa `initdb` và `pg_ctl` để chạy thêm
`tests/chatbot/test_turn_postgres.py` trên PostgreSQL cục bộ. Test tạo cụm tạm riêng trên loopback,
tạo hai bảng từ ORM và trigger thử lỗi commit, dừng cụm và dọn thư mục khi kết thúc.

## Log runtime

- Một dòng `http_request_finished` mỗi request (outcome, thời gian).
- Một dòng `chat_trace` mỗi lượt; `public.chat_traces` khi bật; đọc qua
  `GET /chatbot/sessions/{id}/trace`.
- `public.chat_history` là audit của mọi lượt (`status`, token và chi phí ước tính,
  `retrieval_snapshot`).

