# Quy tắc deploy (deploy-rules)

Cập nhật: 2026-12-19

**Hạ tầng deploy chưa chốt** (quyết định của Toma, 2026-11-11). File này chỉ gồm quy tắc
không phụ thuộc hạ tầng, rút từ code hiện có. Runbook theo hạ tầng (lệnh build, nơi chạy,
rollback cụ thể) bổ sung khi đã chốt. Các mục đánh dấu *(chưa có)* là khoảng trống, không
phải quy trình đang chạy.

## Thành phần triển khai

| Thành phần | Nguồn | Ghi chú |
|---|---|---|
| Dịch vụ AI | `backend/Dockerfile` (python:3.12-slim, `uvicorn app.main:app`, cổng 8000) | Image chỉ chép `app/`; `backend/.dockerignore` loại `doc_ingest`, test và venv |
| widget-backend | `widget-backend/` (Node.js ≥ 22, không dependency, cổng 8787) | Giữ service key; đặt cùng origin với giao diện widget, bật `COOKIE_SECURE=true`. [SDK CRM](../reports/crm_widget_embed.md) cần `CRM_WIDGET_PARENT_ORIGINS` cho trang cha (mặc định rỗng, tắt SDK) và `ALLOWED_ORIGINS` cho iframe gọi API |
| Frontend | `npm run build` (Vite), `vercel.json` rewrite SPA | Biến `VITE_*` bị đóng gói vào bundle trình duyệt |
| Database | Supabase Cloud | SQL áp thủ công, xem DR-04 |

`doc_ingest` là tool offline, không deploy cùng dịch vụ AI.

Riêng máy thử, [lab widget --supabase](../reports/crm_widget_embed.md) yêu cầu [widget_lab.sql](../../../backend/sql/widget_lab.sql) sau các bảng chat, tài liệu và duyệt. Widget lab lọc phản hồi theo mẫu, không cần Ollama. Dừng tiến trình để tắt lab. Bốn bảng thử vẫn lưu trên Supabase. Không mở cổng lab ra mạng.

## Quy tắc

| ID | Quy tắc | Căn cứ trong code |
|---|---|---|
| DR-01 | Mọi cấu hình đi qua biến môi trường khai báo trong `backend/app/core/config.py`. Thêm biến mới thì cập nhật `.env.example` và bảng bên dưới trong cùng thay đổi. | `Settings` |
| DR-02 | Không đưa secret vào image, bundle frontend, log hay tài liệu. Token trong biến `VITE_*` chỉ dùng cho môi trường kiểm thử. | `widget-backend/README.md` |
| DR-03 | Cờ thử nghiệm giữ giá trị mặc định (tắt) trên production cho tới khi có quyết định bật ghi trong [decisions.md](../decisions.md). | TR-16, bảng cờ bên dưới |
| DR-04 | Áp SQL trong `backend/sql/` lên Supabase **trước** khi deploy code cần nó. Mọi file phải idempotent. Ghi ngày áp vào `LOG.md` của luồng liên quan. | Chú thích đầu mỗi file SQL |
| DR-05 | Không mở công khai route chưa có xác thực: `/chatbot/conversations` (kể cả `/metrics`, `/{id}` khi bật `WORKSPACE_CONVERSATION_API_ENABLED`), `/chatbot/sessions/{id}/history`, `/chatbot/sessions/{id}/retrieval`, `/chatbot/sessions/{id}/trace` luôn được mount; phải chặn ở tầng mạng hoặc reverse proxy. | `chatbot/routers/workspace.py:1`, `routers/__init__.py` |
| DR-06 | Route kiểm thử `POST /api/chat/crm` của widget-backend không bật trên production (không đặt `CHATBOT_CRM_API_KEY`): `user_id` không được xác thực. | `widget-backend/README.md` |
| DR-07 | `CORS_ORIGINS` phải liệt kê đúng origin production; giá trị mặc định chỉ có localhost. Header request mới của frontend phải thêm vào `allow_headers`. | `config.py`, `main.py`, `backend/tests/api/test_cors.py` |
| DR-08 | Chỉ đặt `TRUST_PROXY_REQUEST_ID=true` khi reverse proxy luôn ghi đè `X-Request-ID`. | `main.py` |
| DR-09 | Trước deploy phải chạy đủ validation trong [AGENTS.md](../../../AGENTS.md) và ghi kết quả. Test backend hiện không chạy trong CI nên phải chạy tay. | `.github/workflows/ci-cd.yml` |
| DR-10 | Sau deploy kiểm `GET /health`, `GET /health/db`, rồi một lượt hỏi đáp qua widget (SSE có `delta` và `done`). | `api/v1/health.py`, `routers/sse.py` |
| DR-11 | Rollback kênh CRM từ agent về pipeline bằng `CRM_CHAT_FLOW=pipeline`, không cần đổi code. | `config.py:42` |

## Biến môi trường của dịch vụ AI

| Biến | Bắt buộc | Mặc định | Ghi chú |
|---|---|---|---|
| `CRM_COSTS_API_ENABLED` | không | `false` | [Báo cáo CRM](../crm-costs/README.md). Áp `chat_costs.sql` rồi `chat_cost_balance.sql` trước. Yêu cầu `USD_TO_VND_RATE` dương, hữu hạn (mặc định 26000). [Vận hành](../flows/chat-platform/README.md#báo-cáo-chi-phí-cho-crm) |
| `CRM_COSTS_INCLUDE_QS_WIDGET` | không | false | Chỉ API chính DEV bật theo phê duyệt QS. Cần quyền đọc chat_history, chat_sessions và chat_traces của qs_crm_dev. Tắt để bỏ nguồn phụ. |
| `CRM_COSTS_REPORT_AFTER` | không | {} | JSON ánh xạ tenant sang ISO 8601 có múi giờ. Chỉ lọc báo cáo live theo created_at sau mốc. DEV đặt trong compose của api. |
| `CRM_COSTS_TEST_OWNER` | không | rỗng | Tenant duy nhất được đọc và đặt ngân sách cho nguồn thử dùng chung của Quản lý luồng. Để trống thì từ chối `origin=test`. Không cấp cho khách ngoài. |
| `DATABASE_URL` | có | không có | Thiếu thì ứng dụng không khởi động |
| `OPENAI_API_KEY` | có, cho chat | rỗng | Rỗng thì không tạo provider; chat trả `provider_not_configured` |
| `CORS_ORIGINS` | có, trên production | localhost:5173 | Danh sách cách nhau bằng dấu phẩy |
| `CRM_CHAT_FLOW` | không | `agent` | `pipeline` để rollback (DR-11). Mặc định `agent` là ngoại lệ tạm thời trong lúc kiểm thử (D-006); xem lại trước production |
| `CHAT_CHOICE_EVENTS_ENABLED` | không | `false` | Thử nghiệm (D-017): event SSE `choice` (nút chọn khi bot hỏi lại) và nhận `message.choice_ref`. Tắt thì không phát event, bỏ qua `choice_ref`, SSE như cũ. Bật cả hai kênh cùng lúc; client chưa làm nút bỏ qua event lạ |
| `CHAT_STATUS_EVENTS_ENABLED` | không | `false` | Bật event SSE `status` (dòng hoạt động AI của widget, WU-17 đợt 3A): mã bước + số đếm từ mốc span, không có nội dung. Compose DEV bật trên api, demo-api và crm-api từ 16/12/2026. Để tắt, đặt false và tạo lại các container API tương ứng. [Đo A/B](../reports/widget_status_ab_2026-12-16.md) |
| `CHAT_SOURCES_ENABLED` | không | `false` | Bật event SSE `sources` (nguồn trích dẫn + ảnh, D-014). Cần `SUPABASE_URL` và `SUPABASE_SERVICE_ROLE_KEY` (**bí mật, chỉ ở backend**, không đưa vào widget, log hay manifest); thiếu thì dịch vụ ghi cảnh báo và tắt. Bucket `doc-assets` phải **private** (`publish-assets` từ chối bucket public); `ASSET_URL_TTL_S` (60–3600, mặc định 900), `SOURCE_IMAGES_MAX` (mặc định 3) |
| `CRM_REPORT_ENABLED` | không | `false` | Bật `crm_schema` + `crm_query` (LLM tự dựng query mọi bảng CRM, D-005); bắt buộc `CRM_API_BASE_URL` và múi giờ IANA hợp lệ; thử nghiệm. Khi bật, dữ liệu nghiệp vụ kể cả liên hệ khách hàng đi tới nhà cung cấp LLM. `CRM_TOOLS`, `CRM_REPORT_MAX_ITEMS` đã bỏ (D-010): còn trong `.env` thì bị bỏ qua, nên xoá khỏi cấu hình môi trường |
| `AGENT_MODEL` | không | rỗng (= `OPENAI_MODEL`) | Model riêng cho vòng lặp agent kênh CRM; luồng website và stage phân tích giữ `OPENAI_MODEL`. Chọn theo `evals/compare_agent_models.py`. Khi bật tool CRM, đặt `gpt-4.1-mini` (quyết định 2026-11-12: guide `crm_query` được tinh chỉnh cho model này; gpt-4o-mini sai nhiều hơn ở hiểu tham số và ngữ cảnh qua lượt) |
| `OPENAI_REASONING_EFFORT`, `OPENAI_API` | không | rỗng, `chat_completions` | Effort và API cho provider `OPENAI_MODEL` (website, phân tích, agent khi `AGENT_MODEL` trống). `gpt-6-luna` + effort khác `none` cần `OPENAI_API=responses`, nếu không dịch vụ dừng khởi động |
| `AGENT_OPENAI_API` | không | `chat_completions` | API cho vòng lặp gọi tool CRM. Đặt `responses` để thử Luna ở `low` hoặc `medium`. `OPENAI_MODEL` vẫn điều khiển phân tích và luồng website |
| `AGENT_REASONING_EFFORT` | không | rỗng | `none`/`minimal`/`low`/`medium`/`high` tuỳ model và API. Luna qua Chat Completions gọi tool với `none`; qua Responses mặc định `low` nếu để trống |
| `AGENT_HISTORY_TURNS` | không | 3 | Số lượt (hỏi + đáp) gần nhất vòng lặp agent đưa vào prompt; thay `AGENT_HISTORY_MESSAGES` (đã bỏ khỏi config, `.env` cũ còn biến này vẫn chạy) |
| `CONTEXT_HISTORY_TURNS` | không | 10 | Số lượt hoàn tất gần nhất đọc từ `chat_history` cho context (website và CRM) |
| `AGENT_TURN_INPUT_BUDGET` | không | 40000 | Trần token vào cộng dồn của các bước LLM trong một lượt agent; vượt thì dừng gọi tool và trả lời phần đã có. `0` = tắt |
| `AGENT_MAX_COMPLETION_TOKENS` | không | 1200 | Token đầu ra mỗi bước LLM của agent; model suy luận tính cả token suy nghĩ, đặt khoảng 4000 |
| `CRM_IDENTIFIER_GUARD` | không | `log` | Kiểm nguồn gốc và loại định danh trong filter `crm_query` (P4): `off` không kiểm, `log` chỉ ghi metadata (cột, vị trí, lý do) vào audit/trace, `enforce` chặn. Chỉ có tác dụng khi `CRM_REPORT_ENABLED` bật. Giữ `log` cho tới khi đo xong dương tính giả; chưa bật `enforce` mặc định. Chưa có dòng trong `.env.example` (file bị chặn đọc khi làm việc này): thêm tay nếu cần đặt khác `log` |
| `CRM_PAGINATION_GUARD` | không | `off` | `log` chỉ ghi dấu kiểm tra, `enforce` chặn trang không có bằng chứng và điều chỉnh offset. Bật cùng bảng xác định để cấp trang tiếp |
| `CRM_PAGINATION_TTL_S` | không | `600` | 1–86400 giây từ lúc mở danh sách, không gia hạn khi xem tiếp |
| `CRM_DETERMINISTIC_TABLES` | không | `false` | Dựng bảng từ phần dữ liệu đã gửi. Khi đi cùng `enforce`, xác minh bảng đã lưu để trả lời theo vị trí. Hoàn tác bằng `false` và guard `off`, không cần SQL |
| `CRM_DEEP_LINKS_ENABLED` | không | `false` | Câu trả lời kênh CRM có link tương đối `/crm/…`, `/erp/…` mở trang CRM. Bật khi widget đã gửi `qs-chat:navigate` và ERP đã nhận (ERP xong 2026-12-18). Compose DEV bật ở crm-api từ 18/12/2026; tắt bằng `QS_CRM_DEEP_LINKS=false` khi chạy deploy.sh. Không cần SQL |
| `CRM_WEB_BASE_URL` | không | rỗng | Origin ERP ghép trước link (chỉ origin `https://…`, không có đường dẫn). Rỗng thì link là đường dẫn tương đối. Compose DEV đặt `https://erp.qstcnc.com` cho crm-api (đổi bằng `QS_CRM_WEB_BASE_URL`). Widget trong ERP cùng origin vẫn chuyển trang bằng router, không tải lại |
| `CRM_QUERY_AUDIT_LOG` | không | `false` | Khi bật, log server (logger `app.crm_query.audit`) và file JSONL `CRM_QUERY_AUDIT_FILE` (mặc định `data/crm_audit/query_audit.jsonl`, rỗng = tắt file; không commit, xoá sau khi kiểm) chứa giá trị filter và query gửi CRM, có thể là PII. Chỉ bật có thời hạn để đánh giá query, và giới hạn người được xem log và file |
| `RETRIEVAL_COMPARE_PER_MODEL`, `RETRIEVAL_COMPARE_SHARED` | không | `2`, `4` | Câu so sánh nhiều model: số chunk riêng của mỗi model, và số chunk chung (khớp nhiều model, vd bảng chọn model) giữ thêm, thay top-k chung. Áp cho cả website và `product_docs_ask`. Mặc định là quyết định **tạm** D-014 (2026-11-20); `.env` đặt giá trị khác sẽ ghi đè |
| `LEARNING_API_ENABLED` | không | `false` | Route chưa có xác thực; bật cần `OLLAMA_BASE_URL`, `OLLAMA_MODEL` |
| `CRM_REVIEW_ENABLED` | không | `false` | Phản hồi D-019–021, cần SQL bước 9, Ollama và embedding OpenAI 1536 chiều. Widget cần key CRM `qs_crm_widget`, BFF và API xác minh token CRM. Độc lập với LEARNING_API_ENABLED. |
| `CRM_REVIEW_DRAFT_RELAXED` | không | `false` | Nới luồng nháp D-022 (Toma 2026-12-18): bộ kiểm nội dung nháp thành cảnh báo, lệch phiên bản đi tiếp trên bản mới nhất, nháp giữ 7 ngày. Compose DEV bật ở crm-api từ 18/12/2026; tắt bằng `QS_CRM_DRAFT_RELAXED=false` khi chạy deploy.sh. Xem [API](../api_guidelines.md). |
| `CRM_REVIEW_DRAFTS_ENABLED` | không | `false` | [D-022](../reports/2026-12-17-review-draft/ab.md) cần CRM_REVIEW_ENABLED và bảng nháp riêng. Áp dụng cho mọi nhân viên và chuyên gia trên CRM DEV. Không bật production. |
| `QS_CRM_P149` | không | `false` | Biến Compose riêng crm-api. Trong /srv/qs-technology, chọn nội dung tệp crm-profile là `p149` hoặc `p149-c2` sau khi áp 9a. deploy.sh đặt cả khóa phụ và các cờ P1.4.5–9, gồm xếp hạng và kiểm nguồn. Để trở về P1.1 ghi `off` và chạy lại deploy.sh. |
| `CRM_DEV_C2_TESTER` | không | rỗng | Chỉ cấu hình p149-c2 đặt ID thử qs-p15-dev-test trên crm-api. Giới hạn cho pipeline công khai của widget CRM DEV. ID chỉ chọn prompt, không cấp quyền. Chuyển sang p149 và tạo lại crm-api để tắt C2. |
| `CRM_REVIEW_SEMANTIC_KEY_ENABLED` | không | `false` | [Thử nhận lại bản duyệt](../reports/2026-12-17-review-lookup/README.md) ở crm-api. Cần SQL 9a. Tắt và tạo lại crm-api để ngừng tra/ghi khóa phụ. Không xóa bảng hay sửa khóa cũ. |
| `CRM_REVIEW_CONDITIONS_ENABLED` | không | `false` | [P1.4.9](../reports/2026-12-17-p149-conditions/README.md) trên CRM DEV, cần ba cờ của P1.4.8. Chỉ thị sinh cần `RETRIEVAL_EVIDENCE_ENABLED`. Tắt cờ mới để về P1.4.8. |
| `CRM_REVIEW_PRESERVE_QUERY_ENABLED` | không | `false` | [P1.4.8](../reports/2026-12-17-p148-analysis/README.md) thử ở CRM với `CRM_REVIEW_SEMANTIC_KEY_ENABLED` và `CRM_REVIEW_PARAPHRASE_ENABLED`. Phân tích nhanh câu độc lập, giữ điều kiện khi đối chiếu bản duyệt. Tắt cờ này để về P1.4.7. |
| `CRM_REVIEW_PARAPHRASE_ENABLED` | không | `false` | [P1.4.7](../reports/2026-12-17-p147-paraphrase/README.md) cần khóa phụ P0. Trên CRM DEV, mở rộng truy vấn gần nghĩa với câu cùng tác vụ. Tắt cờ để trở về đối chứng P1.4.5–6. |
| `CRM_REVIEW_IO_ALIAS_ENABLED` | không | `false` | [P1.4.5 trong lab](../reports/2026-12-17-p145-p146/README.md) tra thêm biến thể nhãn I/O ở cả đọc và chọn đích sửa, cần CRM_REVIEW_SEMANTIC_KEY_ENABLED. Không đổi kho hoặc tự duyệt. |
| `RETRIEVAL_SECTION_RANK_ENABLED` | không | `false` | [P1.4.6 trong lab](../reports/2026-12-17-p145-p146/README.md) ưu tiên mục kỹ thuật trong nhánh rerank của RETRIEVAL_EVIDENCE_ENABLED. Bật cùng QS_CRM_P149 ở crm-api. |
| `RETRIEVAL_CATALOG_LISTING_ENABLED` | không | `false` | Câu liệt kê/đếm danh mục (`lookup.product_catalog`, không model, không điều kiện) tra riêng từng dòng trong coverage catalog, 1 chunk mỗi dòng + 2 chunk chung. Tra câu đã duyệt trước trên lần tìm không lọc. Câu trả lời lấy số dòng/mã từ `REGISTRY["product_lines"]` (7 dòng, 11 mã). Dùng chung Website và CRM. Thêm 7 lần gọi DB mỗi câu loại này. Compose DEV bật ở crm-api từ 18/12/2026 (`QS_CRM_CATALOG_LISTING=false` để tắt). Kiểm 2026-12-18 ở [learning LOG](../flows/learning/LOG.md). |
| `RETRIEVAL_COMPARISON_FOCUS_ENABLED` | không | `false` | [P0.6–7](../reports/2026-12-18-comparison-lab/README.md) chỉ thử trong lab. Xếp hạng theo phạm vi so sánh catalog và hướng dẫn CRM Agent. |
| `CRM_REVIEW_COMPARISON_EXACT_ENABLED` | không | `false` | Lab P0.7 cần cờ trên, `CRM_REVIEW_SEMANTIC_KEY_ENABLED` và quyền tra bản duyệt. Chỉ khớp chính xác câu chuẩn hóa và toàn bộ tập model. Không cần migration. |
| `CRM_REVIEW_EVIDENCE_LAB` | không | `false` | [P0.8 lab](../reports/2026-12-18-p08-lab/README.md) mở nhóm khóa đọc và sửa khi đủ cờ P0.7, bổ sung hướng dẫn khi bật xếp hạng. Trả trực tiếp câu số trục cần dev_scope và khóa ngữ nghĩa. Không cần migration. |
| `CRM_COMPARISON_CONTEXT_LAB` | không | `false` | [P0.9 lab](../reports/2026-12-18-p09-lab/README.md) cần P0.8 và các cờ P0.7. Mở rộng câu tổng quan, kiểm tra bảng so sánh và nguồn khi sửa. Không cần migration. |
| `RETRIEVAL_EVIDENCE_ENABLED` | không | `false` | [P1 trong lab](../reports/2026-12-17-p1-rerank/README.md) xếp lại tài liệu và kiểm nội dung đưa vào prompt. Để ưu tiên bản duyệt và kiểm thêm điều kiện gần nghĩa phải bật cả `CRM_REVIEW_SEMANTIC_KEY_ENABLED` trong kho thử. Tắt riêng P1 để về mốc A. Bật cùng QS_CRM_P149 ở crm-api. |
| `CRM_REVIEW_EXPERTS` | không | [hai ID của qs_technology](../flows/learning/README.md) | Object JSON dạng `{"qs_technology":["id1","id2"]}`. Ghi đè toàn bộ map. Mỗi tenant có trong map duyệt qua widget, bỏ qua worker deliver và chặn callback cũ. Mảng rỗng không có chuyên gia duyệt. Tenant không khai báo dùng callback cũ. Dùng cùng cấu hình trên API và worker, khởi động lại sau khi đổi. |
| `CRM_REVIEW_WEBSITE_ENABLED` | không | `false` | D-020: website tra câu đã duyệt có nguồn public (kể cả câu nhân viên tự xác nhận). Chỉ có tác dụng khi `CRM_REVIEW_ENABLED=true`; tenant của key website phải trùng tenant của key `qs_crm_widget`. Rollback: tắt cờ |
| `CRM_REVIEW_SIMILARITY` | không | `0.95` | Ngưỡng câu hỏi tương tự, dùng chung cho lúc tìm (CRM, website) và lúc kiểm trùng khi xuất bản |
| `CRM_REVIEW_URL`, `CRM_REVIEW_TOKEN` | chỉ worker gửi cũ | rỗng | Không dùng cho tenant duyệt trong widget. Chỉ cần khi còn tenant dùng callback cũ. |
| `CHAT_DOC_LINKS_ENABLED` | không | `false` | Mount `GET /chat/docs/{doc_id}/view` (key website) để số trích dẫn của widget mở PDF đúng trang qua widget-backend `GET /api/docs/{doc_id}`. Cần `crm_documents.sql` và `sync_crm_documents --tree --apply`; frontend bật kèm `VITE_CHAT_DOC_LINKS=true` (build-time). Tài liệu thiếu ánh xạ `doc_id` thì số trích dẫn mở trang báo 404. Rollback: tắt hai cờ |
| `WORKSPACE_DOCUMENTS_API_ENABLED` | không | `false` | Mount `GET /workspace/documents` (cây tài liệu CRM, mục lục, đoạn, link PDF; B6 phần đọc, **chưa có xác thực**). Bật cần áp `crm_documents.sql` rồi chạy `python -m app.modules.chunking_loader.sync_crm_documents --tree --apply`. `CRM_DOCS_TREE_URL`, `CRM_DOCS_BASE_URL` (mặc định CRM thật), `CRM_DOCS_CACHE_S` (300) cho link xem/tải PDF |
| `WORKSPACE_CONVERSATION_API_ENABLED` | không | `false` | Mount `GET /chatbot/conversations/metrics` và `/chatbot/conversations/{id}` (B2, chưa có xác thực). Bật cần áp `chat_conversations.sql` (bảng SQL mục 7); tham số B2 của `/chatbot/conversations` không phụ thuộc cờ này nhưng cũng cần bảng đó |
| `CHAT_TRACE_PERSIST` | không | `false` | DEV bật trên api (public) và crm-api (qs_crm_dev). Áp chat_traces.sql và crm_widget_dev.sql trước crm_widget_dev_traces.sql. Không có retention tự động. Demo tắt. |
| `CHAT_TOKENIZER_WARMUP` | không | `false` | Compose DEV bật trên cả ba API. Build backend với BUNDLE_CHAT_TOKENIZERS=1, đặt TIKTOKEN_CACHE_DIR=/opt/qs-tokenizers. Nạp tokenizer trước khi sẵn sàng. |
| `CHAT_ANALYSIS_FAST_PATH_ENABLED` | không | `false` | Compose DEV bật cho Website của api và nhân viên crm-api. Tắt bằng biến Compose cùng tên đặt false khi tạo lại hai dịch vụ và giữ giá trị đó cho các lần deploy sau. Xem [P1.1](../reports/analysis_fast_path_2026-12-16.md). |
| `CRM_WIDGET_TIMING_ENABLED` | không | `false` | BFF của widget CRM DEV ghi widget_timing theo history_id. Xem [hợp đồng](../api_guidelines.md) và [kết quả](../reports/widget_p0_2026-12-16.md). |
| `FLOW_TEST_ENABLED` | không | `false` | Mount `POST /workspace/flow-tests/{website,crm}` (Quản lý luồng, D-016): chạy lượt thử bằng `ChatbotService` thật, chung tiến trình, **tốn token OpenAI và gọi API CRM**, **chưa có xác thực** → chỉ bật ở môi trường kiểm thử, không bật trên server phục vụ khách. Cần `chat_origin.sql` (thứ tự 8). `FLOW_TEST_MAX_CONCURRENT` (2), `FLOW_TEST_MAX_PER_TESTER` (1) giới hạn lượt thử trong một tiến trình. Token CRM của lượt thử do frontend gửi (`VITE_CRM_TEST_TOKEN`, chỉ đặt ở `.env` máy kiểm thử vì biến `VITE_*` nằm trong bundle trình duyệt) |
| `FLOW_TEST_WEBSITE_ANALYSIS_EFFORT`, `FLOW_TEST_WEBSITE_ANSWER_EFFORT`, `FLOW_TEST_WEBSITE_ANSWER_PROMPT` | không | `baseline` cho cả ba | Chỉ áp dụng cho website `origin=test`. Hai mức suy luận nhận `none`/`low`/`medium` để dùng Luna Responses. Prompt sinh nhận `v1`. Có hiệu lực sau khi khởi động lại backend dev |
| `LLM_PRICES_JSON` | không | rỗng (dùng bảng giá trong `core/pricing.py`) | Ghi đè giá model (USD / 1 triệu token) để tính chi phí thật của lượt, JSON `{"gpt-4.1-mini": {"input": 0.4, "cached_input": 0.1, "output": 1.6}}`. Sai dạng thì ứng dụng không khởi động. Bảng giá mặc định cần đối chiếu định kỳ với giá OpenAI |
| `DATABASE_POOL_MODE`, `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW` | không | `session`, 5, 5 | Chọn theo kiểu kết nối Supabase |
| `APP_ENV_FILE` | không | `backend/.env` | Đường dẫn file `.env` mà `Settings` đọc; rỗng = chỉ dùng biến môi trường (test đặt rỗng trong `tests/conftest.py`) |
| `LOG_LEVEL` | không | `INFO` | Log ra stdout, mỗi dòng có `request_id` |

Danh sách đầy đủ (giới hạn agent, tham số retrieval, giá token): `backend/app/core/config.py`.
Biến của widget-backend: `widget-backend/.env.example` và `widget-backend/README.md`.

## SQL áp thủ công

Lab D-022 dùng `scripts.review_lab_db` điều chỉnh schema và vai trò riêng cho container PostgreSQL tạm.
SQL gốc `backend/sql/crm_review_drafts.sql` chỉ dành cho qs_crm_dev sau crm_widget_dev.sql, chạy trong
một giao dịch. Không đưa vào chuỗi migration public. Bảng unlogged, RLS, không cấp cho trình duyệt.
Sau khi áp SQL, file `/srv/qs-technology/crm-drafts` chứa `on` mới bật luồng qua
`deploy.sh` cho crm-api. Dịch vụ kiểm bảng, RLS và khóa ngoại lúc mở giao dịch, dọn nháp hết hạn mỗi phút.
Để quay lại, đặt file thành `off` và chạy lại deploy. Giữ dữ liệu đã duyệt. Dọn nháp hết hạn còn lại
trong schema DEV nếu tắt bộ dọn. Không thay đổi crm-profile hoặc quyền chuyên gia.
Widget Workspace dùng chung ID. Các bản đã duyệt dùng chung kho CRM DEV, chỉ dùng dữ liệu thử.

Repo chưa có migration tool. Thứ tự cho môi trường mới:

| Thứ tự | File | Cần trước khi |
|---|---|---|
| 1 | `chat_sessions.sql` | Deploy `POST /chat/website`, `POST /chat/crm` |
| 2 | `service_keys.sql` | Cấp service key bằng `python -m app.modules.chatbot.service_keys_cli create ...` |
| 3 | `chat_history_workspace.sql` | Deploy API workspace (`/chatbot/...`) |
| 4 | `doc_chunks.sql` | Dùng retrieval (`match_doc_chunks`) |
| 5 | `chat_traces.sql` | Đặt `CHAT_TRACE_PERSIST=true` |
| 6 | `doc_chunks_v2.sql` | Nạp chunk từ luồng chunking và retrieval v2 (D-009); tạo song song `doc_chunks`, cài `unaccent` vào schema `extensions`. Đã áp 2026-11-13 (Toma, SQL editor); áp lại cùng ngày cho tham số R-2/R-4 của `match_doc_chunks_v2`. **Áp lại 2026-11-21 trước khi deploy code mới (D-014):** thêm cột `audience` (dòng đã nạp thành `public`, dòng mới mặc định `internal`) và tham số `p_audiences` (mặc định chỉ `public`); code mới gọi hàm với `p_audiences` nên chạy trước SQL sẽ lỗi. Kiểm: `select audience, count(*) from doc_chunks_v2 group by 1` |
| 7 | `chat_conversations.sql` | Chạy code B2 (danh sách/tìm kiếm/số liệu hội thoại của QS AI Workspace). Sau khi áp: `scripts/backfill_history_flags.py` → `select public.rebuild_chat_conversations();` → chạy code → `scripts/check_conversation_summary.py`. Cần `pg_trgm`, `unaccent` trong schema `extensions`. **Sửa hoặc xoá `chat_history` bằng tay thì chạy lại `rebuild_chat_conversations()`** (bảng tóm tắt chỉ tự cập nhật khi INSERT). Rủi ro và cách giảm: FRONTEND_REQUIREMENTS 19.11 |
| 8 | `chat_origin.sql` | Chạy code có cột `origin` trong model `ChatHistory` (D-016, lượt thử của Quản lý luồng). Thêm `chat_history.origin`, `chat_conversations.origin` (mặc định `'live'`, không cần backfill), ràng buộc `CHECK` dạng `NOT VALID` + `VALIDATE`, thay hàm `chat_conversations_apply` (bản giống hệt trong `chat_conversations.sql`, test `test_sql_origin.py`). Khoá `chat_history` chốc lát khi thêm cột: áp lúc vắng. **Code đọc cột `origin` mà chưa áp SQL thì mọi câu đọc `chat_history` lỗi, kể cả đọc lịch sử của lượt chat thật** — luôn áp SQL trước, kiểm chat vẫn ghi được, rồi mới chạy code |
| 8a | `chat_costs.sql` | Sau 8 và các bảng phiên, khóa, trace. Trước khi bật CRM_COSTS_API_ENABLED. Tạo bảng ngân sách có RLS và index ngày trên lịch sử. Đã áp Supabase QS_knowledge 19/12/2026. |
| 9 | `crm_reviews.sql` | Trước khi bật CRM_REVIEW_ENABLED. Đã áp lên Supabase 2026-12-16 (đã kiểm bảng, index, RLS, hàm). Áp lại được: thêm cột D-020 (`review_route`, `review_reason`, `approved_by`) cho bảng đã tạo. Backend phải có quyền bảng, sequence và hàm review_sources_valid. Cả hai bảng bật RLS, không cấp cho trình duyệt. Tắt cờ, ngừng hai worker và bỏ key widget để rollback, giữ dữ liệu |
| 9a | `crm_review_lookups.sql` | Sau 9, đã áp cho CRM DEV 17/12/2026. Dùng giao dịch riêng, `SET LOCAL search_path = qs_crm_dev, extensions` và xác nhận `current_schema() = 'qs_crm_dev'` trước khi chạy SQL. Kiểm RLS, khóa ngoại cùng schema, quyền backend và không cấp quyền cho anon/authenticated. Khi bật cờ, widget_dev từ chối chạy nếu bảng tra cứu không thuộc schema đã chọn. |
| riêng | `migrate_product_models_crm.sql` | Chuyển dữ liệu một lần; chạy từng bước, có bước xem trước |

Bảng gốc `public.chat_history` đã có sẵn trên Supabase; repo *(chưa có)* file tạo bảng này.

## Khoảng trống cần xử lý khi chốt hạ tầng

- `docker-compose.yml` dựng `postgres:17` và Elasticsearch mà code không dùng, không có
  widget-backend, và không truyền các biến `CRM_*`, `AGENT_*`, `CHAT_TRACE_*`.
- `Dockerfile` ở root chạy `npm run dev` (Vite dev server), không phải bản build production.
- CI (`.github/workflows/ci-cd.yml`) chỉ build frontend, trigger nhánh `main` trong khi
  nhánh chính là `master`; không chạy lint, không chạy pytest, không có bước deploy.
- *(chưa có)* quy trình rollback image, sao lưu trước khi áp SQL, retention cho `chat_traces`.
- *(chưa có)* rate limit theo khách ở widget-backend; Idempotency-Key mới được nhận và
  lưu, chưa chống xử lý trùng.
- Header `ngrok-skip-browser-warning` (`providers/crm_api.py`) xoá khi CRM có domain thật.
  (`backend/.env.example` lệch `config.py` đã được Toma sửa 2026-11-16.)
- Các `print()` in dữ liệu CRM ra stdout đã gỡ 2026-11-16.

## DEV qua Docker Compose

Dùng [deploy/dev](../../../deploy/dev/) trên host LXC có Caddy, Docker Compose v2 hỗ trợ env_file raw và repo tại /srv/qs-technology/repo.
Đặt dev-api.env quyền 600 của root và prod-ca-2021.crt tại /etc/qs-technology. DATABASE_URL dùng postgresql+asyncpg, Session Pooler cổng 5432, ssl=verify-full. Truyền OPENAI_API_KEY, OPENAI_MODEL, OPENAI_API, EMBEDDING_MODEL và CRM_REVIEW_EXPERTS ngoài Git.
Chạy bash repo/deploy/dev/deploy.sh từ /srv/qs-technology. Script pull fast-forward nhánh feature/deploy_ai_service và build từ git archive. Khi Compose không healthy, script thử phục hồi image và compose.yaml của lần trước. Chỉ dùng Caddyfile này cho host DEV riêng.
Kiểm tra /health/db qua 127.0.0.1:8000, /qs-chat/widget.js qua 127.0.0.1:8787. Chưa mở chat hay review công khai.
Khi chưa khai báo CRM, Caddy phục vụ trực tiếp ba file tĩnh từ image widget. Iframe và API nhân viên vẫn đóng. Kiểm tra HTTPS sau deploy bằng GET /qs-chat/widget.js.

### Demo có xác thực trên DEV (16/12/2026)

Demo chỉ trả nguồn văn bản khi có trích dẫn, gồm người duyệt theo vai trò và phiên bản khi dùng câu đã duyệt. Không dùng service role của Storage để ký URL ảnh.

Bản này bổ sung /demo, /qs-chat/frame.html và POST staff, reviews, logout qua BFF riêng trên 8793. API demo dùng 8792. Cả hai chỉ nghe loopback. Các route này dành cho máy chủ DEV, không dùng làm API cho CRM thật. Tài khoản demo được thử cả hai vai. Dùng cửa sổ riêng tư và đóng cửa sổ để xóa Basic Auth. Nút Đăng xuất chỉ kết thúc vai mô phỏng.

Áp backend/sql/widget_dev.sql trong một giao dịch sau crm_reviews.sql. Chỉ demo đọc ghi bốn bảng qs_widget_dev. Chat tra cứu tài liệu public approved. Bộ lọc theo mẫu không phát hiện hết dữ liệu nhạy cảm. Không đưa thông tin cá nhân vào demo. Không bật ingestion hay callback. Worker xử lý embedding còn thiếu mỗi 30 giây.

Tạo /etc/qs-technology/demo.env quyền 600 của root với QS_DEMO_KEY ngẫu nhiên 32 byte dạng hex và QS_DEMO_DIGEST là SHA-256 hex của toàn bộ Authorization Basic (chuỗi Basic, dấu cách, base64 của demo và mật khẩu ngẫu nhiên ghép bằng dấu hai chấm). Không đưa mật khẩu hoặc digest vào Git.

Triển khai bình thường bằng bash repo/deploy/dev/deploy.sh. Khi kiểm thử riêng, đặt QS_DEMO_ROLLBACK=1 trước lệnh, kiểm /health trên 8792 báo rollback true. Mọi lượt thử dùng một transaction, không có worker. Dừng demo-api để rollback, kiểm lại số hàng rồi khởi động lại với QS_DEMO_ROLLBACK=0. Không dùng chế độ thử khi đang có người khác sử dụng.

### Widget ERP trên DEV

Trước khi triển khai lần đầu, chạy `backend/sql/crm_widget_dev_traces.sql` trong một giao dịch sau khi tạo schema CRM DEV và bảng trace public. Bảng riêng chỉ sao chép cấu trúc. Để tắt đo trình duyệt, đặt CRM_WIDGET_TIMING_ENABLED=false và tạo lại widget. Để tắt lưu trace CRM, đặt CHAT_TRACE_PERSIST=false riêng ở crm-api rồi tạo lại dịch vụ. Dữ liệu đã lưu được giữ nguyên.

Áp backend/sql/crm_widget_dev.sql trong một giao dịch sau crm_reviews.sql. Tạo /etc/qs-technology/crm-dev.env (root 600) với CRM_WIDGET_API_KEY ngẫu nhiên 32 byte hex riêng và CRM_WIDGET_AGENT_IDS dạng mảng JSON ID. Quyền duyệt lấy từ CRM_REVIEW_EXPERTS của qs_technology trong cấu hình backend, ánh xạ sang qs_crm_dev trong tiến trình riêng. Không đưa bí mật vào Git.

Trên DEV, tệp tùy chọn /etc/qs-technology/crm-agents.override (root 600, format raw) chỉ chứa CRM_DEV_EXTRA_AGENT_IDS dạng mảng JSON. Cả widget lẫn crm-api hợp danh sách này với CRM_WIDGET_AGENT_IDS, giữ nguyên quyền duyệt. Khi thu hồi, bỏ ID khỏi danh sách đã cấp rồi chạy lại deploy.sh. DEV tin ID từ trang nhúng, token dùng cho API báo cáo. Không dùng cơ chế này trên production.
Các tệp crm-style, crm-social, crm-independent ở /srv/qs-technology nhận on hoặc off, mặc định off. Deploy.sh truyền lần lượt CRM_LAB_STYLE, CRM_LAB_SOCIAL, CRM_LAB_INDEPENDENT cho crm-api qua Compose. Chỉ tác động pipeline widget CRM DEV có hồ sơ p149, không áp dụng cho vòng gọi công cụ Agent.

Compose DEV bật CRM_WIDGET_USER_ID_ONLY riêng trên widget và crm-api. BFF 8787 dùng 8794, chỉ cho iframe từ trang cha https://erp.qstcnc.com, http://localhost:3000 và https://dev-ai.qstechnology.me, cookie staff Secure, HttpOnly, SameSite=None và Partitioned. CRM xử lý đăng nhập. Giới hạn origin không ngăn giả mạo ID. Chỉ dùng dữ liệu thử, lọc theo mẫu và giới hạn tài liệu public. Token chỉ dùng cho tool gọi https://erp.qstcnc.com. Xem [hướng dẫn CRM](../reports/crm_widget_embed.md).

Để thử riêng, chạy QS_CRM_ROLLBACK=1 bash repo/deploy/dev/deploy.sh. Kiểm tra rollback trên 127.0.0.1:8794/health. Dừng crm-api để rollback rồi kiểm số hàng và chạy lại với QS_CRM_ROLLBACK=0. Dừng widget và crm-api để ngắt tích hợp. Demo nằm ở /demo và /demo/api, vẫn cần Basic Auth.

### Workspace trên DEV

Mở /workspace/login và dùng tài khoản Workspace DEV hoặc tài khoản /demo. Không chia sẻ tài khoản này ngoài nhóm được phép xem hội thoại, nguồn, trace và chạy lượt thử tính phí. /demo giữ Basic Auth. Không nhúng token CRM vào bản build.

- Dịch vụ workspace-auth ở 127.0.0.1:8795 đối chiếu QS_DEMO_DIGEST từ cấu hình demo, lưu hash phiên trong RAM, hết hạn sau 8 giờ không hoạt động hoặc tối đa 7 ngày. Khởi động lại dịch vụ thu hồi mọi phiên. Cookie phiên Secure, HttpOnly, SameSite=Strict, phạm vi /workspace/api. Dùng nút Đăng xuất để kết thúc phiên Workspace và đóng SDK. Chưa có tài khoản riêng B1.
- Trang và JS tĩnh phục vụ trước đăng nhập. Caddy kiểm cookie cho GET hội thoại và kiểm thêm CSRF cho POST thử Website và CRM. Chỉ chuyển request trong danh sách tới 8000, bỏ Authorization và Cookie. FLOW_TEST_ENABLED=true, X-Flow-Tester chung dev-workspace. Widget CRM dùng SDK, iframe và API staff độc lập với cookie Workspace. Lượt widget và thao tác duyệt đi vào kho CRM DEV, tránh dữ liệu nhạy cảm.
- Kiểm /workspace/login trả 200, /workspace/api/workspace/auth/me và /workspace/api/chatbot/conversations trả 401 khi chưa đăng nhập, /chatbot/conversations trả 404. Để đóng Workspace, gỡ khối @workspace và handle tương ứng rồi reload Caddy, dừng workspace-auth và gỡ origin Workspace khỏi CRM_WIDGET_PARENT_ORIGINS.

Tài khoản tester riêng chỉ trên DEV là tùy chọn. Compose chỉ nạp /etc/qs-technology/workspace-dev.account vào workspace-auth (root, quyền 600). Biến QS_WORKSPACE_DEV_ACCOUNT gồm tên đăng nhập, salt ngẫu nhiên 16 byte và kết quả scrypt 32 byte, phân cách bằng dấu hai chấm. Hai trường nhị phân dùng hex chữ thường. Scrypt dùng N=16384, r=8, p=1. Không ghi mật khẩu, salt hoặc giá trị băm vào Git. Khi thay đổi hoặc bỏ tệp, tạo lại riêng dịch vụ workspace-auth để thu hồi phiên. Tài khoản /demo độc lập.
