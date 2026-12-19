# Nhật ký chat-platform

Nhật ký phát triển, **mục mới nhất ở trên**. Chỉ thêm mục mới, không sửa mục cũ; nếu mục
cũ sai, thêm mục mới đính chính. Sau khi thêm mục, viết lại [STATE.md](STATE.md).
Mẫu mục: [../_template/LOG.md](../_template/LOG.md).

Các mục tới 2026-11-07 (nguyên văn từ `current-state.md` và `architecture.md`, gồm Finding
status, API gateway, service key, lease, tracing): [LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md).

## 2026-12-19 · Chi phí widget CRM DEV của QS · loại: triển khai, kiểm chứng

- QS cho phép gộp nguồn live riêng của widget CRM vào báo cáo QS và số dư. DEV 7672bd1, giữ nguyên mốc, không sao chép lịch sử. Tắt CRM_COSTS_INCLUDE_QS_WIDGET hoặc quay về a59c431 để bỏ nguồn này.
- Đối chiếu Supabase và HTTPS qua reader. Tổng quan, ngày 19/12 và lịch sử 2 trang khớp 4 lượt, 40377 token, 0.002319 USD. Xem được 4 trace, website 0 lượt. Số dư ước tính 19.977681 USD.

## 2026-12-19 · Đặt mốc báo cáo CRM · loại: triển khai, kiểm chứng

- DEV a59c431 áp mốc QS 07:33:16.843323 UTC cho báo cáo live, giữ nguyên dữ liệu và ngân sách. Lần đầu 164d132 tự khôi phục f641da4 do cấu hình tắt giải mã JSON. Đã bổ sung validator và thử trong container.
- HTTPS tháng 12 trả 0 lượt, daily bắt đầu 19/12, tháng 11 rỗng. Supabase còn 53 lượt cũ. Chưa kiểm giao diện ERP.

## 2026-12-19 · Số dư OpenAI ước tính · loại: triển khai, kiểm chứng

- DEV f641da4 thay api và Caddy trên nền 487722f. Supabase đã áp chat_cost_balance.sql, bật RLS. Có thể quay lại api và Caddy 487722f, giữ bảng.
- GET/PUT balance chỉ live. Kiểm PostgreSQL cục bộ theo tenant, mốc, nạp lặp và xung đột. HTTPS GET 200 unset, PUT reader 403 và manager 409 khi chưa nhập mốc.
- Chờ quản trị CRM cấu hình khóa, nhập số dư và thời điểm thực tế. Không đồng bộ trực tiếp Billing.

## 2026-12-19 · API Chi phí AI hoạt động trên DEV · loại: triển khai, kiểm chứng

- Người dùng yêu cầu triển khai, áp SQL và kiểm tra qua https://dev-ai.qstechnology.me. Supabase QS_knowledge đã áp add_chat_cost_budgets_and_history_index ngày 19/12, kiểm RLS và quyền anon/authenticated. Chỉ bật CRM_COSTS_API_ENABLED ở API chính DEV, chưa cấp dữ liệu thử.
- Bản 487722f trên nền 10c3278, Caddy giới hạn /chatbot/costs, chỉ tạo lại api, 6 container healthy. Tại /srv/qs-technology, costs-api.rev chỉ bản api riêng, deployed.rev giữ bản đầy đủ. Khôi phục bằng compose.yaml REV=10c3278 cho api và Caddyfile 10c3278. Khóa reader và manager riêng hết hạn 19/03/2027, cấp qua kênh bảo mật.
- Kiểm chứng: tháng 12/2026 tổng 53 lượt, 0.058393 USD khớp Supabase (3 lượt lỗi có gọi model nhưng không phát sinh tiền). HTTPS 200 tổng quan, lịch sử, trace hai kênh, ngân sách. Thử PUT kỳ trống 2099-12 rồi xóa và kiểm lại. Thiếu key 401, reader ghi 403, Workspace cũ 404. Test release 2088 đạt, 29 bỏ qua sau khi dùng CSV F86 LF đúng blob Git (lần đầu CRLF sai hash).
- Chưa kiểm / mở tiếp: chưa có yêu cầu từ máy chủ ERP được xác nhận. CRM cấu hình khóa đọc/ghi riêng. Không đưa key lên trình duyệt.

## 2026-12-18 · CSKH và quyền báo cáo CRM DEV · loại: triển khai

- CRM DEV dùng mã phản hồi xã giao nội bộ. BFF và API cùng đọc danh sách Agent bổ sung, không cấp quyền duyệt. [Vận hành](../../rules/deploy-rules.md). Kiểm bằng pytest và test BFF. Không đổi DB, HTTP hay SSE.

## 2026-12-18 · CSKH P0.3–P0.5 · loại: thử nghiệm

- P0.4 chọn lời đáp giao tiếp qua trạng thái nội bộ sau phân tích. Không đổi hợp đồng HTTP, SSE hoặc DB. [Lab CSKH](../../reports/2026-12-18-service-lab/README.md). Chạy riêng trong lab với ba cờ CRM_LAB_STYLE, CRM_LAB_SOCIAL và CRM_LAB_INDEPENDENT. Không triển khai DEV.

## 2026-12-17 · Mở nháp cho toàn bộ CRM DEV (D-022) · loại: thay đổi

- Theo yêu cầu người dùng, bỏ giới hạn hai ID tại FeedbackService.access. Giữ kiểm tra tenant và vai trò, không cấp thêm quyền duyệt hàng chờ. Tắt bằng crm-drafts nếu cần.
- Kiểm thử test_dev_drafts_for_all_roles_with_tenant_isolation bao gồm nhân viên ngoài nhóm cũ, chuyên gia, tenant khác và tắt cờ. Không thay đổi truy xuất hay schema.

## 2026-12-17 · Thử giới hạn trên CRM DEV (D-022) · loại: quyết định

- Người dùng yêu cầu deploy. Chỉ bật nháp cho widget Workspace dùng chung ID workspace-dev-staff và qs-p15-dev-test. Giữ quyền chuyên gia theo cấu hình hiện có.
- Kiểm cùng điều kiện tại access, soạn, xác nhận, sửa trực tiếp và status. Đã áp SQL trong qs_crm_dev, kiểm RLS và quyền trình duyệt. Chưa triển khai rộng vì truy xuất gần đúng còn bỏ sót.

## 2026-12-17 · Đánh giá D-022 trước khi bật DEV · loại: đánh giá

- Bổ sung cờ riêng cho crm-api, SQL qs_crm_dev, kiểm tách schema và dọn nháp hết hạn. Đã chạy migration hai lần trong Docker tạm. Chưa thay đổi máy chủ.
- [A/B trong lab](../../reports/2026-12-17-review-draft/ab.md) đạt 60/60 ca chặn lỗi. Bản B lấy được 4/20 cách hỏi lại ở 50.000 hàng. Giữ cờ tắt, cần kiểm tra tìm kiếm gần đúng với dữ liệu đại diện hơn.

## 2026-12-17 · D-022 thử sửa qua nháp AI · loại: quyết định

- Người dùng yêu cầu triển khai theo mock trong lab và dùng OpenAI. Mỗi lượt chỉ có một phiếu nên tách nháp khỏi đường ghi thật.
- Cờ CRM_REVIEW_DRAFTS_ENABLED mặc định tắt. Lab dùng 5286, 8893, 8892 và service key thử, bảng tạm có RLS. Không thay đổi SSE, lịch sử hay dịch vụ DEV.
- [Hợp đồng](../../api_guidelines.md) và [kiểm chứng](../../reports/2026-12-17-review-draft/lab.md) bằng Chromium, PostgreSQL, pgvector và OpenAI với dữ liệu mẫu.
- Chưa áp dụng cho dữ liệu dùng chung. Cần đánh giá thêm trước khi triển khai.

## 2026-12-17 · Nạp danh sách model kỹ thuật cho widget CRM · loại: thay đổi

- [Nạp model CRM DEV](../../reports/2026-12-17-crm-technical-coverage/README.md) triển khai 72fbc22. crm-api đọc model theo cùng repository và phạm vi phiên khi khởi động, trước khi tạo các stage. Không đổi demo hay schema.
- Đã xác minh log thêm 5 model và 6 dịch vụ healthy. Hai giao dịch thử đã rollback.

## 2026-12-17 · Triển khai và đo P1.4.9, C2 trên CRM DEV · loại: đánh giá

- [A/B CRM DEV](../../reports/2026-12-17-crm-dev-ab/README.md) deploy.sh đọc crm-profile để cấu hình riêng crm-api. Giữ p149 sau thử C2. Không đổi auth hay SSE. Chuyển hằng tenant và integration sang schemas/security/principal.py để tránh import vòng.
- Kiểm 6/6 dịch vụ healthy và xác nhận trạng thái khóa phụ, trace, rollback. Chưa đo hiển thị trong trình duyệt.

## 2026-12-17 · Thử cờ kiểm điều kiện cho CRM · loại: thay đổi

- [P1.4.9](../../reports/2026-12-17-p149-conditions/README.md) trong lab. Thêm cờ trong app/core/config.py, không đổi Compose, SQL, HTTP, SSE hoặc snapshot.
- Mặc định tắt, không đổi cấu hình DEV.
- Kiểm chứng: pytest tests với QS_REVIEW_DOCKER=1 đạt 1.889, bỏ qua 16. npm test đạt 159, build đạt. Lint còn 1.059 lỗi và 5 cảnh báo như P1.4.8.
- Chưa kiểm / mở tiếp: độ trễ widget và tính ổn định trên hội thoại chưa dùng để phát triển. Chưa bật DEV.

## 2026-12-17 · Cờ phân tích nhanh câu độc lập trên CRM · loại: thay đổi

- [P1.4.8](../../reports/2026-12-17-p148-analysis/README.md) trong lab. Chạy đối chứng bằng PostgreSQL tạm, dùng vector đã tính cho cả hai nhánh. Không đổi Compose, SQL hoặc SSE.
- Chưa đưa lên DEV. Không đổi dữ liệu phiên hoặc API.

## 2026-12-17 · Cờ nhận diện câu cùng tác vụ · loại: thay đổi

- [P1.4.7](../../reports/2026-12-17-p147-paraphrase/README.md) trong lab. Không thêm migration, trường HTTP, SSE hoặc biến Compose. Giữ ngưỡng chung 0,95, cho mẫu đúng tác vụ lấy ứng viên từ 0,70.
- Tắt mặc định, chưa đưa lên DEV.

## 2026-12-17 · Lưu dấu nhận dạng phụ của câu I/O trong lab · loại: thay đổi

- [P1.4.5–6](../../reports/2026-12-17-p145-p146/README.md) chỉ trong lab. ChatbotService lưu review_io_alias tùy chọn trong snapshot nội bộ. RunState và RetrievalRequest loại trường này khỏi serialization.
- Kiểm bằng test_review_sections.py và A/B trên pgvector tạm. Hai cờ mặc định tắt. Không đổi API, SSE, Compose hoặc schema DB. Chưa triển khai DEV.

## 2026-12-17 · Cờ thử reranking trong lab · loại: thay đổi

- `app/core/config.py` thêm `RETRIEVAL_EVIDENCE_ENABLED` mặc định tắt. Có span nội bộ `retrieval.rerank` khi xếp lại. Không thay Compose, hợp đồng SSE hoặc dữ liệu đang phục vụ.
- [Kết quả](../../reports/2026-12-17-p1-rerank/README.md) backend với PostgreSQL tạm đạt 1.771 test, 16 bỏ qua. Chưa có số đo độ trễ từ trình duyệt.

## 2026-12-17 · Cờ thử tra khóa phụ của bản duyệt · loại: thay đổi

- Thêm `CRM_REVIEW_SEMANTIC_KEY_ENABLED` mặc định tắt, Compose DEV chỉ chuyển cờ cho crm-api. `widget_supabase.py` kiểm bảng đúng schema khi bật. Snapshot nội bộ có thể chứa `review_lookup` hoặc `review_blocked`. Không thay HTTP/SSE.
- [Kết quả](../../reports/2026-12-17-review-lookup/README.md) đã kiểm SQL trên PostgreSQL tạm và import bản thử trên DEV. Không bật cờ hay áp SQL cho dịch vụ đang chạy. Hướng dẫn ở [deploy-rules](../../rules/deploy-rules.md).

## 2026-12-17 · Đề xuất đo từng bước và diễn tập quay lui trên DEV · loại: tài liệu

- [Kế hoạch DEV](../../reports/2026-12-17-chatbot-plan/README.md) tách model phân tích và sinh trong thí nghiệm, giữ kiểm quyền, lease, lịch sử và SSE, đo thời gian hiển thị qua widget.
- Chưa thay đổi dịch vụ hoặc hợp đồng. [900 lượt trong lịch](../../reports/2026-12-17-chatbot-plan/schedule.csv) chưa chạy.

## 2026-12-16 · Cờ Fast Path và phân biệt lượt gọi LLM trong trace · loại: triển khai

- Bật CHAT_ANALYSIS_FAST_PATH_ENABLED trên api và crm-api của DEV theo [P1.1](../../reports/analysis_fast_path_2026-12-16.md), mặc định ứng dụng tắt. Không đổi API, schema lưu trữ hay loại sự kiện SSE.
- Kiểm chứng cả hai API healthy, pytest 1692 đạt, 21 bỏ qua. P0 đã push tại 1a4ffec. Còn theo dõi trích dẫn trục PLC và độ trễ khi tải cao.

## 2026-12-16 · Tokenizer sẵn sàng trước lượt đầu và trace CRM DEV tách biệt · loại: triển khai, kiểm chứng

- Theo yêu cầu P0, đã triển khai bản 4ddbfbe-p0 từ mã đang sửa trên feature/deploy_ai_service, chưa commit hoặc push. Dockerfile và deploy/dev đóng gói hai tokenizer, app/main.py và scripts/widget_dev.py nạp theo cấu hình trong lifespan.
- Áp backend/sql/crm_widget_dev_traces.sql sau khi kiểm tra schema. CRM dùng TraceRepository qua factory của qs_crm_dev. Không đổi SSE, tắt lưu ở demo. Cờ mới và rollback ở [quy tắc deploy](../../rules/deploy-rules.md).
- Kiểm chứng trên DEV và Supabase thật trong [báo cáo P0](../../reports/widget_p0_2026-12-16.md). Thêm test lifespan tại test_flow_tests.py. Pytest lần đầu có một timeout, chạy lại toàn bộ đạt 1670, bỏ qua 21. Cả sáu dịch vụ healthy.
- Chưa kiểm tải đồng thời. Chưa có retention cho trace.

## 2026-12-16 · Xem lại diễn biến sau khi kết thúc lượt trên DEV · loại: thay đổi

- Vấn đề: nhận span trực tiếp nhưng GET trace của lượt mới trả 404 sau khi kết thúc.
- Quyết định: bật CHAT_TRACE_PERSIST cho api trên DEV theo yêu cầu. Supabase đã có public.chat_traces, index, quyền đọc và ghi. Không áp SQL mới. Hai dịch vụ widget riêng tắt repository ghi trace trong widget_dev.py.
- File: deploy/dev/compose.yaml và rules/deploy-rules.md.
- Kiểm chứng: chạy hai lượt Website cùng phiên và một lượt CRM trong Quản lý luồng. Đăng nhập lại, cả ba trả has_trace=true và GET trace 200 đúng từng history_id (18, 19, 22 span). buildTraceGraph dựng thành công cả wide và compact. Hai lượt cũ thiếu trace vẫn trả has_trace=false. Test frontend 157 đạt, build và pytest nhóm trace, history, conversation, flow đạt. Lint toàn repo còn 1.059 lỗi, 5 cảnh báo có sẵn.
- Contract: giữ nguyên schema HTTP, SSE và DB. Chưa có cơ chế tự dọn trace.

## 2026-12-16 · Bật tiến trình SSE trên DEV · loại: thay đổi

- Vấn đề: widget chỉ hiện dòng chờ vì CHAT_STATUS_EVENTS_ENABLED tắt.
- Quyết định: theo yêu cầu bật trên api, demo-api và crm-api của DEV. Giữ mặc định chung tắt.
- File: deploy/dev/compose.yaml và [báo cáo A/B](../../reports/widget_status_ab_2026-12-16.md).
- Kiểm chứng: 12 cặp, status đầu tiên trung vị 23 ms, hoàn tất A 3.842 ms và B 3.855 ms. F54 qua HTTPS nhận đủ 10 status. Test frontend 157, BFF 32, pytest status và flow 17 đạt. Build đạt. Lint toàn repo còn 1.059 lỗi và 5 cảnh báo có sẵn.
- Contract: dùng sự kiện status đã có, không đổi schema. Chưa đo trình duyệt và tải đồng thời.

## 2026-12-16 · Nhúng CRM DEV theo user_id · loại: triển khai

- Widget CRM DEV dùng service key riêng và schema qs_crm_dev. Chỉ nhận user_id do CRM truyền, không xác minh phiên.
- [Hợp đồng nhúng](../../reports/crm_widget_embed.md). Tắt mặc định, các luồng khác giữ nguyên.

## 2026-12-16 · Demo DEV có xác thực · loại: triển khai

- Dịch vụ demo dùng key riêng, API loopback và tenant qs_widget_dev. Xác thực Basic ở BFF.
- [Vận hành DEV](../../rules/deploy-rules.md). Chạy thử F86 trong giao dịch rollback riêng.

## 2026-12-16 · Docker Compose DEV · loại: triển khai

- Docker Compose DEV chạy API trên loopback và kiểm tra /health/db qua Supabase Session Pooler IPv4 với TLS verify-full.
- Cấu hình và kiểm tra tại [deploy/dev](../../../../deploy/dev/).

## 2026-12-16 · Tách lịch sử và tri thức localhost khỏi schema public · loại: thay đổi

- Đã áp [widget_lab.sql](../../../../backend/sql/widget_lab.sql) trên Supabase. ORM dịch schema, SQL dùng search_path trong từng transaction. Kiểm bảng trước khi ghi. Không cấp quyền schema cho anon hoặc authenticated. [Kiểm thử](../learning/LOG.md).

## 2026-12-16 · BFF cấp iframe và xóa cookie khi đăng xuất · loại: thay đổi

- [SDK CRM](../website-qa/LOG.md) kiểm origin trang cha bằng allowlist và frame-ancestors. Logout xóa cookie staff. Không đổi key production, không xóa lịch sử. Lab dùng key tạm và tách khỏi máy chủ chính.

## 2026-12-16 · D-021 tách quyền chuyên gia khỏi Agent · loại: thay đổi

- `core/config.py` đọc map tenant → danh sách ID từ `CRM_REVIEW_EXPERTS`. `chatbot/services/crm_widget.py` giữ quyền Agent cũ, không cấp theo danh sách duyệt.
- Kiểm chứng: [learning](../learning/LOG.md) kiểm phân quyền, tenant và lưu trên Supabase bằng giao dịch rollback.
- Chưa kiểm / mở tiếp: service key widget và token CRM thật.

## 2026-12-15 · SQL `crm_reviews.sql` thêm cột vòng duyệt v2 (D-020) · loại: thay đổi

- Vấn đề: vòng duyệt v2 cần phân biệt hàng nhân viên xuất bản và hàng chờ chuyên gia, và người duyệt bản hiện hành.
- File: `backend/sql/crm_reviews.sql`: `crm_reviews.review_route`, `review_reason`, index `crm_reviews_expert_queue` thay `crm_reviews_pending`; `verified_answers.approved_by`. Dùng `add column if not exists`, áp lại được.
- Kiểm chứng: kho PostgreSQL tạm chạy file hai lần; `python -m pytest tests` với `QS_REVIEW_DOCKER=1` đạt 1.656, bỏ qua 16.
- Ảnh hưởng: chưa áp Supabase (bước 9 [deploy-rules](../../rules/deploy-rules.md)). Chi tiết ở [LOG learning](../learning/LOG.md).

## 2026-12-15 · Ghi domain và cho phép tiêm AnalysisStage trong kho tạm · loại: thay đổi

- `chat_service.py` ghi domain tra cứu vào snapshot để gắn nguồn bổ sung khi không có hit. `dependencies.py` dùng AnalysisStage được tiêm nếu có.
- Kiểm chứng: [hai phiên mới](../../reports/review_lab_2026-12-15.md) có nguồn v1. Timeout tăng riêng ở script 8791, giữ nguyên thiết lập app chính.

## 2026-12-15 · Phản hồi theo history_id có kiểm chủ phiên (D-018, D-019) · loại: thay đổi

- Tái dùng service key, session_accessible và done đã commit. Thêm key riêng widget và callback, metadata nguồn trong snapshot. [API](../../api_guidelines.md).
- Kiểm chứng: [PostgreSQL cục bộ](../../reports/crm_review_validation_2026-12-15.md) qua cả tình huống sai tenant, sai chủ phiên, nhắn tiếp khi chờ và callback trùng.
- Chưa kiểm / mở tiếp: danh tính CRM và Supabase thật. Chưa phát hành.

## 2026-12-14 · Yêu cầu cách ly phiên widget hai kênh (D-018) · loại: tài liệu

- [Kế hoạch hai kênh](../../reports/widget_crm_website_plan_2026-12-14.md) yêu cầu kiểm quyền trước khi đọc context, lịch sử và khi đổi nhân viên hoặc mức quyền.
- [Nhật ký website-qa](../website-qa/LOG.md) ghi kết quả BFF chuyển tiếp trường nội bộ trong từng tin. Chưa thay đổi API, schema hoặc cơ chế xác thực.

## 2026-12-14 · Xác minh lượt CRM trong lịch sử Supabase (P0-02.1/2) · loại: kiểm chứng

- Kiểm chứng 36 + 6 lượt `origin=test` có lịch sử khớp SSE sau `done`, trạng thái hoàn tất, lease đã nhả. Metadata tùy chọn `crm_page` trong JSON hiện có. [Báo cáo CRM](../../reports/crm_pages_p0_2026-12-14.md).
- Chưa kiểm / mở tiếp gồm proxy và trình duyệt thực. Không thêm SQL, route hay sự kiện.

## 2026-12-14 · Xác nhận commit lịch sử trước done trên cả hai kênh (P0-01) · loại: thay đổi, kiểm chứng

- Vấn đề: flush trong stream, commit trong cleanup của FastAPI. Client có thể nhận done trước một lần rollback.
- Thay đổi theo yêu cầu P0-01: giao dịch mở phiên kết thúc trước stream, INSERT mới kèm lease. Đọc context và ghi lượt bằng các giao dịch riêng. Mất xác nhận commit thì kiểm lại đúng lượt. Hủy trong lúc ghi không tạo thêm bản ghi.
- File: `db/session.py`, `dependencies.py`, `services/{turn_history,chat_service,session_access}.py`, repository phiên và history, context loader, router chat và SSE. Thêm `test_turn_history.py`, `test_turn_postgres.py` và cập nhật test cũ.
- Kiểm chứng: 20 ca service/ASGI và 1 ca PostgreSQL 18 đạt. Toàn bộ `pytest tests` với `QS_TEST_PG_BIN` đạt 1.542, bỏ qua 15, 1 cảnh báo. Venv ingest đạt 465. [Báo cáo chung](../../reports/chat_p0_2026-12-14.md).
- Contract: giữ mã SSE `provider_error` khi không xác nhận được bản ghi, không phát done. Không đổi SQL, endpoint, dependency hoặc cờ chạy ứng dụng.
- Chưa kiểm / mở tiếp: Supabase và tải thực. Có thể còn phiên rỗng, lease chưa có mã chủ, chưa chống trùng theo idempotency key. Chưa commit hoặc deploy.

## 2026-12-11 · Mọi route trả lỗi JSON qua `sse.error_response` (có `request_id`) · loại: thay đổi

- Vấn đề: lỗi của `documents/router.py` và vài chỗ trong `workspace.py` (`session_not_found`, `history_not_found`, `retrieval_not_found`, `trace_not_found`) không có `request_id`/`X-Request-ID`; `learning_ai/router.py` tự dựng `_error` và sinh UUID riêng, lệch với ID của middleware.
- File: `routers/sse.py` (`error_response` nhận `request_id` tùy chọn, mặc định `request_id_of(request)`), `routers/workspace.py`, `documents/router.py`, `learning_ai/router.py` (bỏ `_error` và `uuid4`; handler thêm tham số `request`); test thêm assert `request_id` trùng header ở 3 route; `api_guidelines.md` mục Request ID.
- Kiểm chứng: `pytest tests` → 1488 passed, 15 skipped.
- Ảnh hưởng contract: thêm `detail.request_id` và header `X-Request-ID` vào lỗi workspace/documents (tương thích ngược). Learning: `request_id` giờ là ID của middleware thay vì UUID tự sinh trong route.
- Chưa kiểm / mở tiếp: `crm_query` và tool CRM không đổi; chưa chạy server thật.

## 2026-12-11 · Xóa scaffold `stages/default.py` và schema `OutboundResponse` không ai dùng · loại: thay đổi

- Vấn đề: `stages/default.py` (`Stage`, `Pipeline`, `StageAction`) không được import ở đâu; `schemas/outbound.py` chỉ được `schemas/__init__.py` re-export và test, trong khi regex trích dẫn `[1]` lệch với `[S1]` đang dùng (`sources.py`).
- File: xóa `stages/default.py`, `schemas/outbound.py`; sửa `schemas/__init__.py`; bỏ 5 test `test_outbound_*` và hằng `OUT` trong `tests/chatbot/test_chatbot_schema.py`; `docs/ai/security-stage-pipeline.md` ghi `default.py` đã xóa.
- Kiểm chứng: `pytest tests` → 1488 passed, 15 skipped.
- Ảnh hưởng contract/API/schema/cấu hình: không (`OutboundResponse` không phải contract HTTP đang chạy; SSE `done` và `/history` dùng schema khác).
- Chưa kiểm / mở tiếp: gom các helper trùng (`_j`, `_elapsed_ms`), chuẩn hóa phản hồi lỗi router.

## 2026-12-04 · Event SSE `choice`, `message.choice_ref`, trường `choice` của GET /history (D-017) · loại: thay đổi

- Thay đổi contract dùng chung, sau cờ mới `CHAT_CHOICE_EVENTS_ENABLED` (mặc định tắt, ghi ở `deploy-rules.md`):
  - `sse.py` phát `choice` sau `sources`, trước `done`, đọc `service.turn_choice` như `turn_sources`.
  - `ChatMessageIn.choice_ref` tùy chọn (sai dạng thì bỏ, không 422); `MessageUser.choice_ref`.
  - `ChatbotService` kiểm ref (`_resolve_choice`) và dựng event (`_collect_choice`), lưu `retrieval_snapshot.choice`. Trace gốc chỉ ghi metadata: `choice_ref_status`, `choice_options`, `choice_suppressed`.
  - `ChatHistoryItem.choice`. Không có SQL mới, không có mã lỗi mới.
  - Chi tiết: [LOG crm-agent](../crm-agent/LOG.md), `api_guidelines.md`.
- Kiểm chứng: `pytest tests` → 1458 đạt, 15 bỏ qua (thêm `tests/chatbot/test_choice_events.py`); cờ tắt giữ nguyên chuỗi event cũ.
- Chưa kiểm / mở tiếp: chưa bật trên dev.

## 2026-12-02 · Gỡ endpoint ảnh thử và signer lịch sử riêng · loại: thay đổi

- Cùng quyết định gỡ lớp ảnh thử ([website-qa LOG](../website-qa/LOG.md)): bỏ `GET /workspace/flow-tests/document-images/{sha}` và `get_history_asset_signer`; `dependencies.py`, `routers/flow_tests.py`, `routers/workspace.py` trở về bản commit. `APP_ENV_FILE` và `tests/conftest.py` giữ nguyên.
- Kiểm chứng: `pytest tests` → 1428 đạt.

## 2026-12-02 · Signer ảnh thử chỉ ở route lịch sử; test không đọc `.env` máy · loại: thay đổi

- Vấn đề (rà soát 2026-12-02): `get_asset_signer` bọc signer của gói ảnh thử cho mọi route dùng nó, kể cả `/workspace/documents`; 8 test backend lỗi theo `backend/.env` cục bộ.
- File: `dependencies.py` thêm `get_history_asset_signer` (chỉ `routers/workspace.py` dùng cho lịch sử và retrieval của lượt); `get_asset_signer` trở về chỉ trả signer Storage. `core/config.py`: biến `APP_ENV_FILE` (mặc định `backend/.env`; rỗng = không đọc file). `tests/conftest.py` đặt `APP_ENV_FILE=""` và `DATABASE_URL` giả; `evals/run_retrieval_eval.py` không `load_dotenv` khi `APP_ENV_FILE=""`.
- Kiểm chứng: `pytest tests` → 1442 đạt, 15 bỏ qua, 0 lỗi (trước: 8 lỗi theo `.env`).
- Ảnh hưởng cấu hình: thêm `APP_ENV_FILE` (tùy chọn, không đặt thì như cũ). API không đổi.
- Chưa kiểm / mở tiếp: chưa khởi động backend dev với cờ ảnh thử để xem lại lịch sử lượt thử trên Workspace.

## 2026-12-01 · Phục vụ ảnh public của lượt thử · loại: thay đổi

- Endpoint ảnh của Quản lý luồng chỉ trả PNG có trong gói thử public và lưu tham chiếu trong lịch sử.
- Cấu hình và câu kiểm thử trong [runbook](../../reports/flow_visual_trial.md).

## 2026-11-30 · Cấu hình riêng cho lượt Website có `origin=test` (D-016) · loại: thay đổi

- Dependency cung cấp stage thử cho `ChatbotService`. Service phân biệt `website`/`test` bằng `RequestContext`, tiếp tục dùng route, phiên và SSE theo contract hiện có. Kiểm tách luồng bằng HTTP mô phỏng. Cấu hình và phần chưa kiểm thật ở [website-qa](../website-qa/LOG.md).

## 2026-11-29 · Event SSE `span` cho sơ đồ thời gian thực, chỉ trên route lượt thử (B4 của D-016) · loại: thay đổi, kiểm chứng

- Thay đổi: `services/span_events.py` (mới, `SpanEmitter`: mốc mở/đóng span → event, bỏ span rời). `routers/sse.py`:
  `stream_chat(span_events=False)`; nhánh không có status/span giữ nguyên code cũ; khi bật, một bộ nghe gộp
  `StatusEmitter` và/hoặc `SpanEmitter` qua `listen()` (theo từng request); `_events` phát `span` như `status`.
  `routers/chat.py`: `_chat`/`_chat_traced` nhận `span_events` mặc định `False` truyền xuống (route thật không truyền).
  `routers/flow_tests.py` bật `span_events=True`. Duyệt: Toma 2026-11-29.
- Test: `test_flow_tests.py` +3 (lượt thử phát `span` đủ cặp mở/đóng, có status/duration ở `end`, không chứa câu hỏi/trả
  lời, trước `done`; `/chat/website` không phát `span`, chỉ `status|delta|sources|done`, ghi `origin='live'`; `SpanEmitter`).
- Kiểm chứng: `pytest tests --ignore=tests\doc_ingest` → 936 passed, 7 failed (đúng 7 lỗi có sẵn). Chạy lại 7 test đó cùng
  `test_flow_tests.py` với `CHAT_STATUS_EVENTS_ENABLED`, `CHAT_SOURCES_ENABLED`, `WORKSPACE_DOCUMENTS_API_ENABLED`,
  `CHAT_TRACE_PERSIST`, `CRM_REPORT_ENABLED` = false → 65 passed, 1 failed (`test_asset_signer_is_off_unless_flag_and_
  credentials_are_set`, phụ thuộc credential kho ảnh trong `.env`): các test SSE của route thật đạt với code mới.
- Ảnh hưởng contract: event SSE mới `span` chỉ trên route lượt thử (api_guidelines.md); route thật không đổi.
- Mở: chưa chạy lượt thử thật (cần bật `FLOW_TEST_ENABLED` trên backend dev); giai đoạn C (màn Quản lý luồng).

## 2026-11-29 · Route lượt thử `/workspace/flow-tests/{website,crm}` sau cờ, giới hạn 2 lượt (B3, B5 của D-016) · loại: thay đổi, kiểm chứng

- Thay đổi: `routers/flow_tests.py` (mới): body như route thật, principal `workspace_flow_test`
  (`AuthnMethod` thêm `workspace_flow_test`), `RequestContext.origin="test"`, gọi đúng `chat._chat` (phiên, lease, trace,
  SSE, `ChatbotService`); CRM `acting_for(user_id, crm_access_token)` từ body. `services/flow_test_slots.py` (mới): không
  chờ, tổng `FLOW_TEST_MAX_CONCURRENT` (2), mỗi người `FLOW_TEST_MAX_PER_TESTER` (1) theo header `X-Flow-Tester` (thiếu
  thì IP), nhả chỗ trong `finally` của body stream, thu hồi chỗ bỏ quá 10 phút; vượt → `429 flow_test_busy`.
  `core/config.py` thêm 3 cờ; `api/v1/router.py` chỉ mount khi `FLOW_TEST_ENABLED`. `routers/chat.py` không sửa.
- Test: `tests/chatbot/test_flow_tests.py` (6): chỉ mount khi bật cờ (route thật luôn có), lượt thử website ghi
  `origin='test'` và nhả chỗ, CRM nhận user/token từ body (token không lộ trong repr), 429 không chạy lượt, lỗi trước stream
  nhả chỗ, giới hạn tổng/mỗi người/hết hạn.
- Kiểm chứng: `pytest tests --ignore=tests\doc_ingest` → 933 passed, 7 failed (đúng 7 lỗi có sẵn); backend dev :8000
  (cờ tắt): `openapi.json` không có `/workspace/flow-tests/*`, vẫn có `/chat/website`, `/chat/crm`. Chưa chạy lượt thử thật.
- Ảnh hưởng contract/cấu hình: route mới + mã lỗi `flow_test_busy` (api_guidelines.md), cờ mới (deploy-rules.md); không
  đổi route chat thật. `backend/.env.example` chưa thêm 3 cờ (agent không được đọc file này).
- Mở: B4 (event SSE `span`, sửa `stream_sse` dùng chung) chờ Toma duyệt; giai đoạn C (màn Quản lý luồng).

## 2026-11-29 · Lượt ghi `origin`, danh sách và số liệu Workspace mặc định bỏ lượt thử (B2 của D-016) · loại: thay đổi, kiểm chứng

- Thay đổi: `ChatHistory.origin`, `ChatConversation.origin` (model); `RequestContext.origin: TurnOrigin = "live"`
  (route chat thật không đặt → luôn `live`); `ChatbotService` đưa `origin` vào `turn_ids` nên cả 5 lần ghi (completed,
  error, blocked, human mode, cancelled) mang cùng nguồn; `HistoryRepository.create/create_blocked/create_audit` nhận
  `origin`; `ConversationFilters.origin` + tham số `origin=live|test|all` (mặc định `live`) cho `GET /chatbot/conversations`
  và `/metrics`; dòng trả thêm `origin`; đường `/legacy` chỉ đọc lượt `live`. Dấu cursor chỉ đổi khi `origin` khác `live`
  (cursor cũ vẫn hợp lệ). Bước xử lý của `/chat/website`, `/chat/crm` không đổi.
- Test: `test_chat_history.py` (+2: lượt thật `live`, request `test` giữ `test` ở lượt xong và lượt lỗi; mặc định model),
  `test_conversation_api.py` (+3, sửa dữ liệu giả có `origin`; metrics mặc định `live`).
- Kiểm chứng: `pytest tests --ignore=tests\doc_ingest` → 927 passed, 7 failed — đúng 7 lỗi có sẵn ghi ở mục 2026-11-27
  (cờ trong `.env` máy: status events, sources, documents), không lỗi mới. Backend dev :8000 (đã nạp code mới) trên Supabase
  thật: `/chatbot/conversations?limit=3` trả `origin='live'`; `?origin=test` → 0 phiên; `/metrics` mặc định = `origin=all`
  (12 phiên, 191 câu hỏi) vì chưa có lượt thử.
- Ảnh hưởng contract: thêm tham số `origin` và trường `origin` (api_guidelines.md); không đổi route chat, SSE hay mã lỗi.
- Mở: chưa có route ghi lượt `test` (B3); chưa kiểm một lượt website mới sau khi đổi code.

## 2026-11-29 · `chat_origin.sql` đã áp trên Supabase, chat CRM vẫn ghi đúng (B1 của D-016) · loại: triển khai, kiểm chứng

- Triển khai: Toma áp `sql/chat_origin.sql` trên Supabase (2026-11-29, tối) rồi nhắn thử trên kênh CRM.
- Kiểm chứng (chỉ đọc, giao dịch read only): `chat_history` 191 lượt đều `origin='live'`; `chat_conversations` 12 phiên
  đều `'live'`; `chat_history_origin_check` đã validate; cột `origin` ở hai bảng `NOT NULL DEFAULT 'live'`; hàm
  `chat_conversations_apply` có `h.origin`; có `chat_conversations_origin_idx`. 3 lượt CRM mới (14:57–14:59 UTC) ghi
  `completed`, `origin='live'`, dòng tóm tắt trỏ đúng lượt mới nhất. `scripts/check_conversation_summary.py` → 12 phiên,
  thiếu 0, thừa 0, lệch 0, "Khớp".
- Mở: code chưa dùng cột (B2 chưa làm); chưa kiểm một lượt kênh website sau khi áp.

## 2026-11-29 · SQL cột `origin` cho lượt thử của Quản lý luồng, chưa áp (B1 của D-016) · loại: thay đổi, đánh giá

- Vấn đề: lượt thử từ màn Quản lý luồng (D-016) sẽ ghi vào `chat_history` như lượt thật; cần phân biệt để Lịch sử
  và số liệu Workspace mặc định bỏ lượt thử. Learning đọc `history_support_chat`, không đọc `chat_history`.
- File: `sql/chat_origin.sql` (mới, thứ tự 8): `chat_history.origin` và `chat_conversations.origin` text mặc định
  `'live'`; `CHECK (origin in ('live','test'))` dạng `NOT VALID` rồi `VALIDATE`; thay `chat_conversations_apply`
  (phiên thành `'test'` nếu có lượt thử, không đổi ngược); index một phần trên `chat_conversations` (`origin <> 'live'`),
  không index `chat_history`; `set lock_timeout = '3s'` để lệnh đổi bảng không xếp hàng chặn lượt chat (quá 3 giây
  thì báo lỗi, chạy lại sau). `sql/chat_conversations.sql`: thêm cột và cùng bản hàm cho môi trường mới.
  `tests/chatbot/test_sql_origin.py` (4 test tĩnh: hai bản hàm giống hệt, số cột khớp giá trị, lệnh idempotent,
  không index `chat_history`).
- Đánh giá ảnh hưởng chat thật: thêm cột mặc định hằng số chỉ sửa metadata (khoá `chat_history` chốc lát); trigger
  `chat_history_summary_trigger` đã bắt mọi lỗi của hàm cộng dồn nên hàm sai cũng không làm hỏng việc ghi lượt (chỉ
  thiếu dòng tóm tắt + warning); lượt cũ và code hiện tại nhận `'live'` từ mặc định, không cần backfill.
- Kiểm chứng: `pytest tests\chatbot\test_sql_origin.py` → 4 passed. **Chưa chạy SQL trên Postgres nào** (máy không có
  Postgres/Docker; không thử trên Supabase để tránh khoá bảng thật).
- Ảnh hưởng contract/cấu hình: SQL áp tay mới (`deploy-rules.md` thứ tự 8); chưa đổi code, model hay API.
- Mở: Toma duyệt rồi áp lên Supabase lúc vắng, chạy 3 câu kiểm trong đầu file; B2 (model, repository, `ChatService`
  ghi/đọc `origin`) chỉ làm sau khi SQL đã áp.

## 2026-11-27 · Dọn code thừa và trùng ở backend (kiểm duyệt toàn backend) · loại: thay đổi, đánh giá

- Vấn đề: kiểm duyệt `backend/` thấy file không ai gọi, import và setting chết, cấu hình và code trùng giữa các tool crm-agent, repository và tính phí ước tính.
- File xóa: `app/chunking/embedding_chunks.py`, `chunking_loader/import_chunk.py` (hỏng, thiếu `import os`), `chatbot/providers/100millionseek.py`, `chatbot/analysis/context_builder.py` (có `NameError`, bản sống là `AnalysisStage.build_context_analysis`), `util/uuid_generate.py`. Mỗi file đã grep: 0 tham chiếu trong `app`, `tests`, `scripts`, `evals`, docs đang dùng.
- File sửa: bỏ setting `EMBEDDING_INPUT_USD_PER_MILLION`, `AGENT_HISTORY_MESSAGES`, `GPT4O_MINI_*_USD_PER_MILLION` (`Settings.extra="ignore"` nên `.env` cũ vẫn chạy); `ChatbotService._usage` ước tính chi phí qua `core/pricing.price_for/cost_usd` (model lạ tính như gpt-4o-mini; với model mặc định kết quả không đổi); `TRUNCATION_MARGIN_TOKENS` về `tools/base.py`; mixin `repositories/session_factory.py` thay 3 bản `_session()`; gỡ 6 import thừa; tách `pytest` sang `requirements-dev.txt`.
- Test thêm: `tests/chatbot/test_normalize_code_parity.py` (30 ca, chặn `normalize_code` của chat và doc-ingest lệch nhau).
- Kiểm chứng: `pytest tests --ignore=tests\doc_ingest` → 863 passed, 7 failed (cùng 7 test fail trước khi sửa: `test_cancelled_turn`, `test_chat_routes`, `test_crm_agent_flow`, 3 trong `test_sources`, `test_documents_api`); `tests\doc_ingest` (venv ingest) → 454 passed; `import app.main` chạy được.
- Ảnh hưởng contract/API/schema: không. Biến môi trường bỏ đi chỉ bị bỏ qua.
- Mở tiếp: chưa làm (cần quyết định thiết kế) — router import repository và gọi thẳng, 5 chỗ khởi tạo client LLM, 3 chỗ gọi CRM bằng httpx, `repositories` import `services.conversation_filters`; còn `stages/default.py` (được `security-stage-pipeline.md` nhắc như scaffold), `backend/eval/`, `load_csv.py`, `spike/`, manifest legacy, scaffold `review/approval.py`, `doc_chunks.sql` v1.

## 2026-11-25 · Lượt lưu độ khớp, tham chiếu ảnh và mã lỗi; ảnh ký lại khi đọc; `done.history_id` (WU-17 đợt 2) · loại: thay đổi, quyết định

- Vấn đề: ảnh nguồn mất sau tải lại (URL ký 15 phút không lưu), độ khớp hiện điểm RRF ~0,03, lượt lỗi chỉ biết nguyên nhân
  khi có trace, client CRM không biết mã lượt để mở Workspace (đề xuất của Toma, workspace-ui LOG 2026-11-25).
- Quyết định: độ khớp = cosine × 10, thang tuyệt đối (Toma duyệt 2026-11-25). Lượt lưu tham chiếu ảnh, không lưu URL.
- Thay đổi (chỉ thêm khoá, không cần SQL: `retrieval_snapshot` là jsonb):
  - `ChunkHit.similarity` = cosine lớn nhất của chunk con (`retriever.py`); snapshot chunk thêm `similarity`, `assets`.
  - Lượt `error`: `snapshot.error = {stage, code, provider_code, http_status}` (`services/turn_errors.py`, chỉ định danh,
    duyệt chuỗi `__cause__`; lượt lỗi chưa có state vẫn có snapshot tối thiểu).
  - `GET /history`: mỗi lượt có `error`, `cited_sources` (dựng từ snapshot, ảnh ký mới, một lần gọi Storage cho cả trang);
    `GET /retrieval`: `chunks[].similarity`, `chunks[].images`, `error`. Ký ở `sources.py` (`attach_history_sources`,
    `attach_chunk_images`), router chỉ gọi; signer qua `dependencies.get_asset_signer` (None khi cờ tắt → không ảnh).
  - SSE `done` thêm `history_id` (= `message_id`); widget-backend giữ nguyên (chỉ gỡ `session_id`).
  - `api_guidelines.md` cập nhật (TR-06). Test: `tests/chatbot/test_sources.py` +4.
- Kiểm chứng: `pytest tests` (DATABASE_URL giả) → 1221 passed, 14 skipped, 1 failed có sẵn (`test_f86_baseline_csv_unchanged`,
  CSV CRLF trong worktree); `widget-backend` `npm test` → 22 pass.
- Ảnh hưởng contract: có, chỉ thêm khoá (`done.history_id`, `/history` `error`/`cited_sources`, `/retrieval` `similarity`/
  `images`/`error`); client cũ không đổi.
- Kiểm thật (2026-11-25, backend chạy từ worktree + Supabase dev, `CHAT_SOURCES_ENABLED=true`): Toma chạy
  `publish-assets --apply` F54 Installation `crm-1.4-a` → 16 ảnh `published` (bucket `doc-assets`). Lượt website
  `bd147866-…` (phiên `ed3e05c2-…`): `done` có `history_id`; `/history` có `cited_sources` (S1, tr. 11); `/retrieval`
  5 đoạn có `similarity` 0,57–0,75 (RRF 0,019–0,034), ảnh ký mới cho đoạn có ảnh (S2: 2, S5: 3, tải được); Workspace
  hiện "7,0/10"… và ảnh. Đoạn trúng chủ yếu từ `f54_operation_v02` (bản thử cũ, bucket `f54-docs`); đoạn của
  `f54-installation-en` (S4) không có ảnh trong DB.
- Chưa kiểm / mở tiếp: chưa thấy ảnh `doc-assets` trong lượt thật (chunk CRM trúng không mang `assets`; kiểm cột `assets`
  của 847 chunk CRM đã nạp); chưa kiểm `error` trên lượt lỗi thật. Lượt ghi trước 2026-11-25 không có similarity/ảnh/mã
  lỗi. Chưa commit.

## 2026-11-21 · SQL `doc_chunks_v2`: cột `audience`, tham số `p_audiences` (D-014) · loại: thay đổi

- Vấn đề: cần chặn chunk nội bộ khỏi kênh website ở lớp dữ liệu (chi tiết và quyết định: website-qa LOG 2026-11-21, D-014).
- Quyết định/luật: cột `audience` (check `public|internal`, mặc định `internal`); bảng đã tồn tại thêm cột với mặc định `public` rồi đổi
  mặc định về `internal` (dòng đã nạp đều là tài liệu công bố); `match_doc_chunks_v2` thêm `p_audiences text[] default array['public']`, lọc ở ba nhánh.
- File: `backend/sql/doc_chunks_v2.sql`, [deploy-rules.md](../../rules/deploy-rules.md) (hàng SQL số 6).
- Kiểm chứng: chỉ test phía Python (fake session, kiểm tham số và chuỗi SQL); **SQL chưa chạy trên Supabase**. Kiểm sau khi áp:
  `select audience, count(*) from doc_chunks_v2 group by 1` phải ra toàn `public` cho dữ liệu hiện có.
- Ảnh hưởng contract/API/schema/cấu hình: đổi chữ ký hàm SQL; áp SQL trước khi deploy, nếu không retrieval lỗi vì thiếu tham số `p_audiences`.
- Chưa làm / mở tiếp: áp SQL; giai đoạn B (bucket private, ký URL, SSE `sources`) sẽ đổi `api_guidelines.md`.

## 2026-11-20 · ContextLoader chỉ đọc 10 lượt gần nhất; `conversation_state` có thêm `facts` (D-015) · loại: thay đổi

- `HistoryRepository.list_for_context(limit)`: `CONTEXT_HISTORY_TURNS` (mặc định 10) lượt `completed` gần nhất, thứ tự
  cũ → mới; trước đây đọc cả phiên. `conversation_state` của lượt agent có khoá `facts` (định danh do tool trả); đọc
  state cũ không có khoá này vẫn đúng, `facts` hỏng bị bỏ riêng. Không cần SQL.
- Chi tiết: [crm-agent LOG](../crm-agent/LOG.md) mục "Gói A"; quyết định D-015.

## 2026-11-20 · B3 đọc usage từ sổ của trace, không mất khi vượt trần span · loại: thay đổi

- B3 cộng usage từ span nên span bị bỏ vì vượt `CHAT_TRACE_MAX_SPANS` không được tính, lời gọi hết
  giờ/bị huỷ không ghi gì. Nay `OpenAIProvider` ghi `Trace.usage` cho mọi lời gọi; `usage_by_model`
  đọc sổ (rỗng thì đọc span như cũ); lời gọi bị ngắt ghi ước tính, đếm ở `usage.estimated_calls`
  (snapshot và `/history`). History ghi `AGENT_MODEL` ở lượt CRM chạy agent.
- Chi tiết, file, kiểm chứng: [crm-agent LOG](../crm-agent/LOG.md) mục 2026-11-20 (Đợt 0).
- Kiểm chứng: `pytest tests` → 1107 passed, 14 skipped, 1 failed có sẵn (CSV CRLF). Chưa merge.

## 2026-11-18 · B2: bảng tóm tắt hội thoại, tìm không dấu, phân trang (Q29, Q30) · loại: thay đổi

- Vấn đề: danh sách hội thoại chạy window function trên toàn `chat_history` và đọc JSON mỗi request
  (100.000 lượt: vài giây); tìm kiếm chỉ trên lượt cuối, phân biệt dấu, không escape; số liệu không
  theo bộ lọc (F8); không phân trang.
- Quyết định/luật (Toma duyệt cách kết hợp Q30 và phạm vi tìm Q29):
  - Python tính cờ của lượt (`turn_sources.turn_flags`: `has_tool_errors`, `is_handoff`,
    `product_models`, `ticket_id`) và ghi vào cột mới của `chat_history` ở cả 4 nhánh ghi;
  - trigger `AFTER INSERT` chỉ cộng dồn vào bảng `chat_conversations` (`sql/chat_conversations.sql`),
    `NOWAIT`, bắt mọi lỗi để không làm hỏng việc ghi lượt; `rebuild_chat_conversations()` phát lại qua
    cùng hàm; rủi ro R1–R10 ở FRONTEND_REQUIREMENTS 19.11;
  - `GET /chatbot/conversations` đường B2 (`q`, `status=handoff`, `channel`, `product_model`,
    `from`/`to` giờ Việt Nam, `limit`, `cursor` keyset gắn dấu bộ lọc, `match`); không gửi tham số mới
    thì như cũ (`/legacy`);
  - `/conversations/metrics`, `/conversations/{id}` sau `WORKSPACE_CONVERSATION_API_ENABLED` (TR-16);
  - `/history` thêm `limit`/`cursor`, `asked_at`, `answered_at`, `turn_number`, `has_trace`;
  - bỏ `cost_source` của `/metrics` (spec 19.5 ghi lý do).
- File: `sql/chat_conversations.sql`, `db/models/history.py`, `repositories/{history,conversation}_repository.py`,
  `services/{turn_sources,conversation_filters,conversation_views,chat_service}.py`, `routers/workspace.py`,
  `api/v1/router.py`, `core/config.py`, `scripts/{backfill_history_flags,check_conversation_summary}.py`;
  test `test_conversation_api.py` (mới), `test_turn_sources.py`, `test_history_api.py`.
- Kiểm chứng: Toma áp SQL, chạy điền cờ (222 lượt, 169 lượt lệch được ghi), `rebuild_chat_conversations()`,
  script so lệch → "Khớp" (14 phiên). API thật: tìm không dấu/đảo thứ tự/đ, phân trang 5 dòng duyệt đủ 14
  phiên không trùng, lọc 7 ngày (3 phiên, khớp `/metrics`), lỗi ngày và cursor → 422, `/history?limit=3`
  đánh số 93–95 rồi 90–92. `pytest tests` → 1071 passed, 14 skipped, 1 failed có sẵn (CRLF).
- Ảnh hưởng contract/API/schema: có (api_guidelines mục conversations và history; deploy-rules SQL mục 7,
  biến `WORKSPACE_CONVERSATION_API_ENABLED`).
- Mở tiếp: chưa kiểm `EXPLAIN` (index trigram có được dùng) trên dữ liệu lớn; chưa có job so lệch định kỳ
  (R1); lượt bị ngắt ghi bằng session riêng chưa kiểm khoá dòng thật (R5).

## 2026-11-18 · Kiểm B3 và W2 với lượt thật: khóa OpenAI hết hạn · loại: sự cố

- Vấn đề: Toma gửi một câu hỏi qua widget (phiên `10507a81…`) để kiểm B3; lượt lỗi `analysis_error`.
- Kết quả: span `llm.chat_json` có `http_status=401`, `provider_error_code=expired_secret_key` (W2 chạy
  đúng): **khóa `OPENAI_API_KEY` của backend đã hết hạn**, mọi lượt chat hiện đều lỗi. B3 ghi
  `usage.source=trace`, 1 lần gọi AI, 0 token, 0 USD (OpenAI không tính lời gọi bị từ chối; cách ước
  tính cũ vẫn tính tiền lượt lỗi).
- Chưa kiểm được: chi phí của một lượt thành công (cần khóa mới).
- Mở tiếp: Toma cấp khóa mới trong `.env` của backend, gửi lại một câu hỏi.
- Cập nhật cùng ngày: Toma thay khóa và khởi động lại backend (15:47); lượt `59264f2d…` lỗi 429
  `credit_balance_exhausted`: khóa hợp lệ nhưng tài khoản OpenAI hết credit. B3 vẫn ghi 0 token,
  0 USD. Chi phí lượt thành công vẫn chưa kiểm được (cần nạp credit).

## 2026-11-18 · B3: ghi usage và chi phí thật của lượt · loại: thay đổi

- Vấn đề: `chat_history` lưu token/chi phí ước tính từ chữ câu hỏi + câu trả lời theo giá gpt-4o-mini;
  dữ liệu thật: lượt CRM 12/11 lưu 54 token / 0,000026 USD trong khi trace ghi 31.168 / 259 token qua
  6 lần gọi gpt-4.1-mini (khoảng 0,013 USD, gấp ~500 lần).
- Quyết định/luật (Toma yêu cầu làm B3):
  - `Trace.usage_by_model()` gom `input_tokens`/`cached_input_tokens`/`output_tokens` của span `llm`,
    `embedding` theo model; `services/turn_usage.py` đổi ra chi phí theo `core/pricing.py` (giá từng
    model, phần input cache tính giá cache, khớp tiền tố cho tên có phiên bản; ghi đè `LLM_PRICES_JSON`);
  - ghi vào cột cũ (`input_tokens`/`output_tokens` = token gọi AI, `cost_usd` gồm embedding), chi tiết
    ở `retrieval_snapshot.usage`: **không cần SQL**; không có trace thì giữ ước tính cũ (`source=estimate`);
  - `/history` thêm `usage` (nguồn số liệu) và `cost_vnd`.
- File: `core/pricing.py` (mới), `core/tracing.py`, `core/config.py`, `services/turn_usage.py` (mới),
  `services/chat_service.py`, `services/turn_sources.py`, `schemas/history.py`, `routers/workspace.py`;
  test `test_turn_usage.py` (mới).
- Kiểm chứng: `pytest tests` → 1045 passed, 14 skipped, 1 failed có sẵn (CSV F86, CRLF trong worktree).
- Ảnh hưởng: nghĩa của cột token/chi phí đổi từ lượt mới (bản ghi cũ giữ ước tính, phân biệt qua
  `usage.source`); tổng chi phí của `/chatbot/conversations` trộn cả hai. Biến mới `LLM_PRICES_JSON`
  (deploy-rules). Bảng giá mặc định cần đối chiếu với giá OpenAI hiện hành.
- Mở tiếp: kiểm một lượt mới với backend thật; cân nhắc tính lại bản ghi cũ từ `chat_traces` (sửa
  dữ liệu production, cần duyệt riêng); span vượt `CHAT_TRACE_MAX_SPANS` không được tính.

## 2026-11-18 · B5: nguồn câu trả lời theo lượt cho QS AI Workspace · loại: thay đổi

- Vấn đề: màn Chi tiết hội thoại cần biết từng lượt dùng tài liệu, dữ liệu CRM hay không tra cứu
  (Q28); `/retrieval` chỉ trả lượt mới nhất có chunk, snapshot không lưu nguồn của đoạn, trace
  không phân biệt "hết credit" với "gọi quá nhanh".
- Quyết định/luật (duyệt: Toma, kế hoạch FRONTEND_REQUIREMENTS 19.15, mock version 49):
  - W1: snapshot lưu `chunk_id`, `doc_id`, `section_title`, `section_path`, `source_id`; gộp đoạn
    trùng theo `chunk_id`, giữ điểm cao nhất;
  - hàm thuần `services/turn_sources.py` tóm tắt nguồn (`answer_source`, `tools` từ `agent_steps`);
  - `/retrieval?history_id` (lượt phiên khác → `404 history_not_found`, lượt không snapshot → 200
    rỗng); `/history` thêm `sources`; repository `get_turn`, `latest_retrieval_turn` (logic chọn
    lượt rời router);
  - W2: span `llm`/`embedding`/`http` lỗi ghi `http_status`, `provider_error_code` (đọc chung bằng
    getattr, chỉ nhận mã định danh).
  - Chỉ thêm trường; không gửi `history_id` thì như cũ (bản `/legacy`).
- File: `services/chat_service.py`, `services/turn_sources.py` (mới), `schemas/history.py`,
  `repositories/history_repository.py`, `routers/workspace.py`, `core/tracing.py`; test
  `test_history_api.py`, `test_retrieval_snapshot.py`, `test_tracing.py`, `test_turn_sources.py` (mới).
- Kiểm chứng: từ `backend/` của worktree, `pytest tests` → 1033 passed, 14 skipped, 1 failed
  có sẵn (`test_f86_baseline_csv_unchanged`: CSV bị git đổi LF→CRLF khi checkout worktree; bản ở
  checkout chính đúng hash). Chưa chạy với Supabase thật.
- Ảnh hưởng contract/API/schema: `api_guidelines.md` (history `sources`, retrieval `history_id`,
  mã `history_not_found`, thuộc tính span). Không SQL mới, không dependency mới. GET vẫn chưa xác
  thực (chờ B1).
- Mở tiếp: kiểm với backend thật; B2.

## 2026-11-11 · Tách phần dùng chung của chat thành chat-platform (D-002) · loại: thay đổi

- Vấn đề: session, service key, lease, persistence, tracing và backlog P1–P4 nằm rải trong
  `architecture.md` và `current-state.md`, trộn với nội dung của từng luồng.
- Quyết định/luật: thư mục riêng `flows/chat-platform/` theo cùng mẫu (duyệt: Toma,
  2026-11-11); phần cũ chép nguyên văn vào archive.
- File: `docs/ai/flows/chat-platform/*`; `architecture.md`, `current-state.md` rút gọn;
  `api_guidelines.md` bỏ mục trạng thái.
- Kiểm chứng: từ `backend/`, `.\venv\Scripts\python.exe -m pytest tests` → 938 passed,
  14 skipped; `widget-backend` `npm test` → 22 pass; `npm run build` đạt; `npm run lint`
  429 lỗi sẵn có (139 ở `src/`, 290 ở `.claude/worktrees/`).
- Ảnh hưởng contract/API/schema: không. Không đổi code.
- Mở tiếp: số đếm test đầy đủ trước đó được ghi lần cuối là 885 passed (2026-11-10, trong
  worktree); 938 là số mới nhất.
