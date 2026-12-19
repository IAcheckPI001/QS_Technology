# Trạng thái chat-platform
Cập nhật: 2026-12-19 · [Lab CSKH](../../reports/2026-12-18-service-lab/README.md) · P0.4 chọn lời đáp giao tiếp qua trạng thái nội bộ sau phân tích. Không đổi hợp đồng HTTP, SSE hoặc DB. CRM DEV dùng mã phản hồi xã giao nội bộ. BFF và API cùng đọc danh sách Agent bổ sung, không cấp quyền duyệt. DEV bật SSE status trên api, demo-api và crm-api, [đo A/B](../../reports/widget_status_ab_2026-12-16.md). Dịch vụ demo dùng key riêng, API loopback và tenant qs_widget_dev. Xác thực Basic ở BFF. (D-021 phân quyền duyệt widget độc lập với quyền Agent. Đã tạo schema qs_widget_lab trên Supabase để thử localhost.) · Widget CRM DEV dùng service key riêng và schema qs_crm_dev. Chỉ nhận user_id do CRM truyền, không xác minh phiên.

Ảnh chụp trạng thái hiện tại. Viết lại khi có thay đổi; lịch sử ở [LOG.md](LOG.md).

Docker Compose DEV chạy API trên loopback và kiểm tra /health/db qua Supabase Session Pooler IPv4 với TLS verify-full.

## Tóm tắt
- [Chi phí AI cho CRM](../../crm-costs/README.md) đã bật trên DEV 7672bd1 gồm widget CRM DEV của QS (báo cáo live sau 14:33:16.843323 ngày 19/12/2026 giờ Việt Nam), có GET/PUT balance ước tính live, SQL đã áp Supabase. Tách reader và manager, chưa cấp nguồn thử, chờ ERP kết nối.

- [D-022](../../reports/2026-12-17-review-draft/ab.md) tắt mặc định. Đã kiểm SQL riêng qs_crm_dev, kiểm tra khóa ngoại, RLS và chặn rơi về public trong Docker. Đã áp SQL, bật nháp cho mọi nhân viên và chuyên gia trên CRM DEV.

- [A/B CRM DEV](../../reports/2026-12-17-crm-dev-ab/README.md) trên 0c2a072 giữ cấu hình p149 tại crm-api. Thử C2 rồi tắt. Bảng crm_review_lookups có RLS, tách schema CRM DEV. Không đổi API hay quyền. [Nạp model CRM DEV](../../reports/2026-12-17-crm-technical-coverage/README.md) ở 72fbc22 dùng cùng bước khởi động với API chính. Cần khởi động lại crm-api để nhận model mới sau khi nạp và duyệt.

- [Thử nghiệm nhận lại câu duyệt](../../reports/2026-12-17-review-lookup/README.md) thêm hai trường tùy chọn trong snapshot nội bộ. Container tạm trên DEV đã kiểm import và quy tắc tra khóa. Dịch vụ DEV đang chạy vẫn ở P1.1, chưa thêm bảng hay bật cờ.
- DEV đã nạp tokenizer trước khi phục vụ trên ba API. API chính lưu trace vào public, widget CRM lưu vào qs_crm_dev, demo tắt. Không có tác vụ tự xóa trace. [Kế hoạch so sánh model trên DEV](../../reports/2026-12-17-chatbot-plan/evaluation.md) chưa chạy.

- Nút chọn khi bot hỏi lại (D-017, 2026-12-04): event SSE `choice` (sau `sources`, trước `done`), `message.choice_ref` tùy chọn, `GET /history` trả `choice`; sau `CHAT_CHOICE_EVENTS_ENABLED` (mặc định tắt). Không SQL mới, không mã lỗi mới; code + test fake, chưa bật trên dev.
- Endpoint ảnh thử của Quản lý luồng và signer lịch sử riêng đã gỡ (2026-12-02); `get_asset_signer` chỉ ký ảnh Storage (D-014). Test đặt `APP_ENV_FILE=""` nên không phụ thuộc `.env` máy.
- Service key theo kênh, session theo principal, lease theo phiên, ghi history 4 trạng thái
  (`completed`, `error`, `blocked`, `cancelled`) và trace trong tiến trình đều có code và test.
- P0-01 dùng giao dịch ngắn, phiên mới kèm lease, chỉ gửi `done` sau khi xác nhận commit. Đã kiểm với PostgreSQL 18 cục bộ và provider giả. Chưa kiểm bản này trên Supabase, kể cả `/health/db` và trigger tổng hợp.
- Các GET `/chatbot/...` của Support Workspace **chưa có xác thực hay ownership**.
- `Idempotency-Key` mới được lưu, chưa chống xử lý trùng.
- SQL `doc_chunks_v2.sql` thêm cột `audience` và tham số `p_audiences` (D-014, 2026-11-21): đã áp trên Supabase dev (xác nhận 2026-11-25, website-qa STATE); môi trường khác áp tay trước khi deploy.
- **WU-17 đợt 2 (2026-11-25, chưa commit, chưa kiểm Supabase thật):** lượt lưu `similarity`, tham chiếu ảnh `assets` và `error`
  trong snapshot; `/history` trả `error` + `cited_sources` (ảnh ký mới mỗi lần đọc), `/retrieval` trả `similarity`, `images`,
  `error`; SSE `done` có `history_id`.
- **Quản lý luồng (D-016), giai đoạn B xong (2026-11-29, chưa commit):** `sql/chat_origin.sql` đã áp trên Supabase;
  lượt ghi `RequestContext.origin` (route thật luôn `live`); Workspace và `/legacy` mặc định bỏ lượt thử; route
  `/workspace/flow-tests/{website,crm}` sau `FLOW_TEST_ENABLED` (tắt), giới hạn 2 lượt/1 mỗi người, phát event SSE `span`
  (route thật không). Website `origin=test` có thể chọn cấu hình model/prompt riêng ở backend. Môi trường khác phải áp SQL **trước** code B2.
- **Dọn code (2026-11-27):** đã xóa file và setting chết, gom giá ước tính về `core/pricing.py`, mixin `_session()` cho repository, tách `pytest` sang `requirements-dev.txt` (LOG cùng ngày). Còn mở: router import repository và gọi trực tiếp, 5 chỗ khởi tạo client LLM, 3 chỗ gọi CRM bằng httpx, `repositories` import `services.conversation_filters` (cần quyết định thiết kế).

## Độ chín từng phần

| Phần | Trạng thái | Ghi chú |
|---|---|---|
| Service key theo kênh | có | Chưa có scope theo integration, rate limit theo key, `last_used_at` |
| Session + ownership khi ghi | có | Xóa hội thoại chưa có |
| Turn lease | đã kiểm PostgreSQL cục bộ | Phiên mới giữ từ INSERT, phiên cũ lấy bằng UPDATE. Lượt đồng thời nhận 409. TTL chưa có mã chủ lease |
| Ghi `chat_history` | có | B3 (2026-11-18): token và chi phí thật, giá theo model (`core/pricing.py`); bản ghi cũ là ước tính (`usage.source`). Đợt 0 (2026-11-20, đã merge): đọc từ sổ `Trace.usage` (không mất khi vượt trần span), ước tính lời gọi bị ngắt (`usage.estimated_calls`), `model` của agent ở lượt CRM |
| Nạp context từ `chat_history` | có | D-015 giữ `CONTEXT_HISTORY_TURNS` (10) lượt hoàn tất gần nhất và facts. [P0-02.1/2](../../reports/crm_pages_p0_2026-12-14.md) thêm `crm_page` tùy chọn trong state, đã kiểm 42 lượt Supabase |
| Đọc history, retrieval, trace, conversations | có, không xác thực | Giữ nội bộ. B5 (2026-11-18): `sources` theo lượt, `/retrieval?history_id`, nguồn của chunk, mã lỗi nhà cung cấp trong trace; đã kiểm đọc với Supabase thật (hội thoại 95 lượt), chưa có lượt mới ghi nguồn chunk |
| Danh sách, tìm, số liệu hội thoại (B2) | có | 2026-11-18: bảng tóm tắt `chat_conversations` + trigger, cờ lượt do Python ghi, tìm không dấu mọi lượt, phân trang cursor, `/metrics` và `/{id}` sau cờ `WORKSPACE_CONVERSATION_API_ENABLED`; đã áp SQL, điền cờ, so lệch "Khớp" và gọi API trên Supabase thật. Rủi ro R1–R10: FRONTEND_REQUIREMENTS 19.11 |
| Tracing giai đoạn 0 | có | Chưa OpenTelemetry, chưa truyền `traceparent` sang CRM/OpenAI, chưa retention, chưa UI |
| Health | một phần | `/health/db` chỉ `SELECT 1`; chưa định nghĩa readiness, chưa kiểm schema |

## Vấn đề mở

| Mức | Vấn đề |
|---|---|
| Cao | [Widget D-018](../../reports/widget_crm_website_plan_2026-12-14.md) có cookie staff riêng và kiểm chủ phiên. [D-021](../learning/STATE.md) dùng key qs_crm_widget, tenant và user_id đã xác minh. [BFF và SDK localhost](../../reports/crm_widget_embed.md) dùng key lab tạm. Chưa kiểm CRM thật, metadata của history website còn cần lọc. |
| Trung bình | Khi mất ACK và không đọc xác minh được thì trả lỗi dù DB có thể đã lưu. Client cần đối chiếu lịch sử trước khi gửi lại |
| Cao | Key CRM là tin cậy ủy quyền: `user_id` do CRM backend khẳng định; key lộ thì mạo danh được mọi nhân viên của integration (chỉ có thu hồi + cấp lại) |
| Trung bình | GET `/chatbot/...` không ownership; `/chatbot/conversations` liệt kê mọi session |
| Thấp | B2: chưa có job so lệch `chat_conversations` định kỳ (R1, chạy `scripts/check_conversation_summary.py` bằng tay sau mỗi lần triển khai); chưa `EXPLAIN` truy vấn tìm trên dữ liệu lớn; sửa/xoá `chat_history` bằng tay phải chạy `rebuild_chat_conversations()` |
| Trung bình | Retry sau khi lượt gốc xong vẫn chạy lại (không replay theo `Idempotency-Key`) |
| Thấp | Bảng giá model mặc định (`core/pricing.py`) cần đối chiếu định kỳ với giá OpenAI; bản ghi trước 2026-11-18 vẫn là chi phí ước tính |
| Thấp | ESLint còn 47 lỗi nền sau khi bỏ qua worktrees và cache pytest |

## Kết quả kiểm gần nhất

2026-12-16 [P0](../../reports/widget_p0_2026-12-16.md) và [P1.1](../../reports/analysis_fast_path_2026-12-16.md) trên DEV. Trace stage.analysis ghi analysis_mode, rule_id khi khớp và fallback. Backend 1692 đạt, 21 bỏ qua.

2026-12-14 [Báo cáo và kiểm thử P0](../../reports/chat_p0_2026-12-14.md). Đã kiểm thứ tự ASGI, lỗi ghi, hủy, mất xác nhận commit, phục hồi sau lỗi, nhả lease và đọc từ kết nối khác. Không còn phụ thuộc vào thời điểm FastAPI đóng dependency để commit history.

## Bước tiếp theo

1. Đo chi phí commit trước done và tỷ lệ lỗi xác minh trên staging.
2. Chạy backend với Supabase thật: `/health/db`, một lượt chat, kiểm dòng `chat_history`,
   lease trên khóa dòng thật.
3. Xác thực và ownership cho GET history (service key hoặc tài khoản; test cho cặp
   session/token khớp và không khớp).
4. Chống xử lý trùng theo `Idempotency-Key`.
5. Merge nhánh `claude/dot0-on-b3` (sổ usage); quyết định kiểu `retrieved_chunk_ids`.
6. Định nghĩa `/health/db` là readiness hay chẩn đoán; trả non-2xx có chủ đích; kiểm schema
   các cột `chat_history` bắt buộc.
7. Xử lý hoặc tách baseline lỗi lint frontend; loại `.claude/worktrees/` khỏi eslint.
