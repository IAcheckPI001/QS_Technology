# Nhật ký luồng learning

Nhật ký phát triển, **mục mới nhất ở trên**. Chỉ thêm mục mới, không sửa mục cũ; nếu mục
cũ sai, thêm mục mới đính chính. Sau khi thêm mục, viết lại [STATE.md](STATE.md).
Mẫu mục: [../_template/LOG.md](../_template/LOG.md).

Thiết kế và backlog trước 2026-11-11 (nguyên văn): [LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md).
Mục kiểm thử 2026-10-19 (104 test `learning_ai` đạt) nằm trong archive của
[website-qa](../website-qa/LOG-archive-2026-11-11.md) vì ghi chung một lần chạy.

## 2026-12-16 · Nhúng CRM DEV theo user_id · loại: triển khai

- CRM DEV dùng qs_crm_dev, quyền duyệt theo CRM_REVIEW_EXPERTS. Không yêu cầu token cho thao tác duyệt.
- [Hợp đồng nhúng](../../reports/crm_widget_embed.md). Tắt mặc định, các luồng khác giữ nguyên.

## 2026-12-16 · Demo DEV có xác thực · loại: triển khai

- Bốn bảng qs_widget_dev tách khỏi public và localhost. Duyệt trực tiếp, chỉ lọc theo mẫu trong demo.
- [Vận hành DEV](../../rules/deploy-rules.md). Chạy thử F86 trong giao dịch rollback riêng.

## 2026-12-16 · Docker Compose DEV · loại: triển khai

- ID chuyên gia bổ sung lấy từ CRM_REVIEW_EXPERTS trên máy chủ. Lab dùng ID giả. DEV chưa bật ghi review.
- Cấu hình và kiểm tra tại [deploy/dev](../../../../deploy/dev/).

## 2026-12-16 · Widget localhost bỏ kiểm tra bằng Ollama · loại: thay đổi, kiểm chứng

- Theo yêu cầu chủ dự án, `scripts/widget_lab.py` dùng kiểm tra theo mẫu cho mọi chế độ lab nhúng. Không khởi chạy Ollama, vẫn chặn email, số điện thoại, giá theo mẫu. Tên, địa chỉ và chính sách riêng có thể lọt qua. Không thay đổi backend chính, scripts.review_lab, API hoặc SQL.
- Đã khởi động lại [trang 5186](../../reports/crm_widget_embed.md). Kiểm thử ASGI với OpenAI và Supabase, cấu hình Ollama trống. Gửi yêu cầu và duyệt thành công, hỏi lại dùng nguồn đã duyệt. Đã rollback giao dịch thử.
- `test_widget_lab.py` bổ sung kiểm tra nội dung. QS_REVIEW_DOCKER=1 pytest tests đạt 1.667, bỏ qua 16, cảnh báo Pydantic cũ. npm test 154 đạt. Build đạt, cảnh báo kích thước chunk. Lint toàn repo còn 1.059 lỗi và 5 cảnh báo cũ trong .claude và mock-preview.

## 2026-12-16 · Học từ bản sửa trên OpenAI và Supabase thật · loại: thay đổi, kiểm chứng

- [Lab --supabase](../../reports/crm_widget_embed.md) dùng scripts/widget_lab.py, scripts/widget_supabase.py và schema [qs_widget_lab](../chat-platform/LOG.md) cho hai vai thử. Chỉ đọc tài liệu public active approved. Không chạy tool CRM. Key tạm trong bộ nhớ. Không có thay đổi API production.
- Kiểm thử ASGI trong giao dịch rollback, OpenAI gpt-6-luna, embedding 1536, Ollama qwen3:1.7b. F86 lấy 5 đoạn tài liệu. Hỏi chuyên gia, đọc hàng chờ, sửa và duyệt trả published. Phiên mới có đúng một nguồn đã duyệt với prompt_chars dương. Đã kiểm cả bốn bảng trống sau rollback. Dữ liệu người dùng thử trên trang 5186 sẽ lưu lâu dài. Nhánh feature/deploy_ai_service, chưa commit.
- Thêm test_widget_lab.py kiểm tách schema và chạy SQL hai lần. Lần đầu lỗi thứ tự tạo phiên và thiếu quyền tài khoản thứ hai trong fixture, đã sửa. QS_REVIEW_DOCKER=1 pytest tests đạt 1.666, bỏ qua 16, cảnh báo Pydantic có sẵn.

## 2026-12-16 · Duyệt trên widget nhúng qua PostgreSQL tạm · loại: kiểm chứng

- `scripts/widget_lab.py` dùng lại review_lab với key tạm và provider mẫu đọc nguồn trong prompt. [Playwright](../website-qa/LOG.md) đã kiểm phiên nhân viên mới nhận đúng đáp án chuyên gia vừa sửa. Không ghi Supabase.
- `QS_REVIEW_DOCKER=1` và pytest tests đạt 1.665, bỏ qua 16, một cảnh báo Pydantic cũ. Chưa chạy tùy chọn --model.

## 2026-12-16 · Chuyên gia duyệt trong widget và xuất bản trực tiếp (D-021) · loại: thay đổi, kiểm chứng

- Chủ dự án chọn phương án B và thêm một ID chuyên gia cho tenant qs_technology. Giữ ID cũ, quyền Agent độc lập. API không nhận vai trò tự khai. Không chuyển ra CRM hay cho phép callback ở tenant dùng D-021.
- File: `app/core/config.py`, `chatbot/services/crm_widget.py`, `learning_ai/{feedback_router,schemas/feedback,review/feedback,review/worker,repositories/reviews}.py`. Test `test_learning_api.py`, `test_review_route.py`, `test_crm_review_postgres.py`. Thay đổi BFF và widget ở [website-qa](../website-qa/LOG.md).
- Kiểm chứng Supabase: chạy `widget_expert_scenario` qua ASGI với xác thực service key, privacy và embedding giả, tenant riêng, session bám cùng kết nối, commit qua savepoint. Kiểm quyền, sửa, duyệt, từ chối, chống ghi đè sai phiên bản, lấy lại theo khóa và vector. Rollback giao dịch ngoài, kết nối khác đếm 0 hàng thử trong `chat_sessions`, `crm_reviews`, `verified_answers`.
- Kiểm chứng PostgreSQL Docker: lượt nhân viên khác ở phiên mới nhận bản đã duyệt trong phần nguồn của prompt. Không dùng provider thương mại. Xem [API](../../api_guidelines.md) cho `access`, `pending`, `resolve`. Không cần đổi SQL.
- `QS_REVIEW_DOCKER=1 python -m pytest tests -q --tb=short`: 1.665 đạt, 16 bỏ qua, 1 cảnh báo Pydantic có sẵn. Một lần chạy trong lúc sửa tài liệu báo README website-qa dài 205 dòng, đã rút gọn và chạy lại. `check_ai_docs.py` đạt.
- Chưa kiểm / mở tiếp: tại thời điểm kiểm không có service key CRM hoạt động cho qs_crm_widget của qs_technology. Cần cấu hình BFF và API danh tính CRM rồi chạy bằng tài khoản thật. Chưa deploy hoặc xuất bản dữ liệu thử.

## 2026-12-16 · Đã áp `crm_reviews.sql` lên Supabase · loại: triển khai, kiểm chứng

- Vấn đề: STATE ghi chưa áp SQL; người dùng đã áp tay lên Supabase.
- File: không đổi code. Kiểm chỉ đọc bằng script tạm qua `app.db.engine`.
- Kiểm chứng: có `crm_reviews` (cột `review_route`, `review_reason`, `base_version`) và `verified_answers` (`approved_by`, `embedding vector(1536)`, `sources jsonb`); đủ 7 index gồm `crm_reviews_expert_queue`, `verified_answers_vector`; RLS bật trên cả hai bảng; hàm `review_sources_valid` có và gọi được. Hai bảng đang rỗng.
- Ảnh hưởng contract/API/schema: không.
- Chưa kiểm / mở tiếp: `anon`/`authenticated` vẫn giữ quyền mặc định của Supabase trên hai bảng (`revoke ... from public` không gỡ). RLS không policy chặn đọc ghi qua PostgREST, giống `service_keys`; muốn chặt hơn thì `revoke all ... from anon, authenticated`. Chưa bật `CRM_REVIEW_ENABLED` trên server, chưa thử lượt duyệt thật trên Supabase.

## 2026-12-15 · Vòng duyệt v2 bước 6: widget, BFF, kho thử; bắt buộc `version` (D-020) · loại: thay đổi, kiểm chứng

- Vấn đề: nút Sửa vẫn ghi "Gửi chuyên gia duyệt", widget không thấy lý do chuyển (BFF bỏ `reason`), kho thử chưa gửi `version`.
- File: `src/chatbot/ReviewActions.jsx` (hiện lý do), `src/locales/{vi,en}.json` (nút "Lưu và xác nhận", `reviewReason.*`), `widget-backend/src/routes.js` (chuyển `reason`), `scripts/review_lab.py` (`base_version`, `reason`, `current_answer` trong `/lab/reviews`), `src/workspace/api/reviewLab.js` (gửi `version`), `src/chatbot/TestChat.jsx` (thẻ chuyên gia hiện bản đang dùng và lý do; chế độ trong tab: Sửa xuất bản luôn), `schemas/feedback.py` (`ReviewDecision.version` bắt buộc); test tương ứng.
- Kiểm chứng: `QS_REVIEW_DOCKER=1` `pytest tests\learning_ai` đạt 160; `npm test -- --maxWorkers=1 --testTimeout=60000 --hookTimeout=60000` đạt 141; `widget-backend` `npm test` đạt 25; eslint các file sửa đạt; `npm run build` đạt (cảnh báo dung lượng cũ). Chưa kiểm bằng trình duyệt.
- Ảnh hưởng contract/API/schema: `version` bắt buộc trong quyết định (thiếu thì 422); BFF trả thêm `reason`.
- Chưa kiểm / mở tiếp: bước 7–8 (rà tài liệu và validation tổng); kiểm giao diện với kho thử.

## 2026-12-15 · Vòng duyệt v2 bước 5: website dùng câu đã duyệt (D-020) · loại: thay đổi, kiểm chứng

- Vấn đề: D-020 cho website dùng câu đã duyệt có nguồn public.
- File: `chatbot/services/crm_widget.py` (`verified_context`), `core/config.py` (`CRM_REVIEW_WEBSITE_ENABLED`), test PostgreSQL thêm lượt website. Chi tiết ở [LOG website-qa](../website-qa/LOG.md).
- Kiểm chứng: `QS_REVIEW_DOCKER=1`, từ `backend/`: `python -m pytest tests` đạt (số liệu ở STATE).
- Ảnh hưởng: cấu hình mới trong [deploy-rules](../../rules/deploy-rules.md); `backend/.env.example` chưa thêm biến (agent không được đọc file này).
- Chưa kiểm / mở tiếp: bước 6 (widget, kho thử gửi `version`), bước 7–8.

## 2026-12-15 · Vòng duyệt v2 bước 4: tin gửi chuyên gia kèm bản hiện hành (D-020) · loại: thay đổi, kiểm chứng

- Vấn đề: chuyên gia cần thấy vì sao yêu cầu được chuyển và bản đang dùng; CRM gửi lại quyết định cũ sau khi yêu cầu được gửi lần mới có thể ghi đè bản mới (rủi ro ghi ở bước 3).
- File: `repositories/reviews.py` (`claim` trả `reason`, `current_answer`, `current_version` và đặt `base_version` bằng bản chuyên gia sắp xem), `schemas/feedback.py` (`CrmReviewMessage` thêm ba trường; `ReviewDecision.version`), `review/feedback.py` (409 `review_outdated`), `review/worker.py` (`Idempotency-Key` = `{request_id}:{current_version}`), `tests/learning_ai/test_crm_review_postgres.py`.
- Quyết định/luật: `version` trong quyết định để trống vẫn nhận, chỉ cho kho thử (UI chuyên gia của kho thử chưa có phiên bản); hợp đồng ghi CRM phải gửi.
- Kiểm chứng: `QS_REVIEW_DOCKER=1`, từ `backend/`: test PostgreSQL phủ tin gửi kèm bản v1, quyết định với version cũ bị 409, bổ sung của nhân viên sau khi gửi làm quyết định thành `concurrent_update`, gửi lại với v2 và khóa mới, phát lại quyết định cũ bị 409, 6 quyết định đồng thời trên v2 cùng ra v3.
- Ảnh hưởng contract/API/schema: [API](../../api_guidelines.md): trường mới của tin gửi CRM, `version` của quyết định, mã 409 `review_outdated`, định dạng `Idempotency-Key`. Chưa chốt với CRM.
- Chưa kiểm / mở tiếp: bước 5 (website), 6 (widget, kho thử gửi `version`).

## 2026-12-15 · Vòng duyệt v2 bước 3: nhân viên xuất bản, kiểm câu gần nghĩa (D-020) · loại: thay đổi, kiểm chứng

- Vấn đề: áp bảng quyết định của [kế hoạch](../../reports/crm_review_loop_v2_plan_2026-12-15.md) vào runtime.
- File: `sql/crm_reviews.sql` (`review_route`, `review_reason`, `approved_by`, index hàng chờ chuyên gia), `repositories/reviews.py` (`nearest`, `sources_valid`, `escalate`, `publish` ghi người duyệt và vector, `claim` theo route), `review/feedback.py` (`decide_route`, `_target`, `_embed`), `schemas/feedback.py` (`reason`), `feedback_router.py` (truyền `chatbot_provider` làm embedder), test `test_review_route.py`, `test_crm_review_postgres.py`.
- Quyết định/luật: thêm so với kế hoạch: Xác nhận bản AI mâu thuẫn với bản đã duyệt cũng chuyển chuyên gia (kế hoạch ghi giữ phiên bản). Quyết định chuyên gia trên bản đã đổi thì gửi lại thay vì 409; bỏ mã `review_source_changed`. Chuyên gia duyệt khi nguồn lượt đã đổi thì `conflict` + `source_changed`.
- Kiểm chứng: `QS_REVIEW_DOCKER=1`, từ `backend/`: `python -m pytest tests` đạt 1.656, bỏ qua 16. Kịch bản PostgreSQL phủ: 503 khi không có embedder, nhân viên Sửa/Xác nhận xuất bản v1, bổ sung v2, mâu thuẫn, trùng, gộp câu gần nghĩa, câu khác điều kiện tạo hàng mới, bản chuyên gia, nguồn đổi, ghi đồng thời, gửi lại chuyên gia.
- Ảnh hưởng contract/API/schema/cấu hình: [API](../../api_guidelines.md) thêm `reason`, mã 503 `similarity_check_unavailable`; `CRM_REVIEW_ENABLED` cần embedding ([deploy-rules](../../rules/deploy-rules.md)). SQL chưa áp Supabase.
- Chưa kiểm / mở tiếp: widget chưa đổi chữ và chưa hiện lý do (bước 6); tin gửi CRM chưa kèm bản hiện hành, quyết định chưa kèm phiên bản đã xem (bước 4); website (bước 5). Chưa chạy `npm test`.

## 2026-12-15 · Vòng duyệt v2 bước 1–2: D-020, phân loại bổ sung/mâu thuẫn · loại: quyết định, thay đổi

- Vấn đề: Chủ dự án đổi vòng duyệt: nhân viên Sửa rồi Xác nhận được xuất bản, website dùng câu đã duyệt public, câu trả lời khác nhau phải phân loại. [Kế hoạch](../../reports/crm_review_loop_v2_plan_2026-12-15.md).
- Quyết định/luật: [D-020](../../decisions.md) thay phần Sửa và phần website của D-019. Phân loại bằng luật: giữ đủ mã và con số kèm đơn vị, thêm câu không phủ định giá trị cũ, hoặc viết lại mà giữ nguyên từ phủ định/chiều thì là bổ sung; còn lại là mâu thuẫn.
- File: `learning_ai/review/compare.py` (mới, chưa nối vào `FeedbackService`), `chatbot/retrieval/conditions.py` (tách `_conditions` khỏi retriever, hành vi giữ nguyên), `review/conflict_detector.py` (`_quantity` thành `normalize_quantity`), `tests/learning_ai/test_review_compare.py`.
- Kiểm chứng: `QS_REVIEW_DOCKER=1`, từ `backend/`: `python -m pytest tests` đạt 1.641, bỏ qua 16.
- Ảnh hưởng contract/API/schema: chưa. Hành vi runtime không đổi.
- Chưa kiểm / mở tiếp: bước 3 (SQL, repository, service theo bảng quyết định), 4–8 của kế hoạch.

## 2026-12-15 · Rà soát nhánh duyệt: indexer async, khóa nội dung dùng chung · loại: thay đổi, kiểm chứng

- Vấn đề: `Embedder`/`SearchIndex` của KnowledgeRecord là sync trong khi provider và DB đều async. Chatbot import `knowledge_key` từ `learning_ai`, tạo phụ thuộc hai chiều.
- File: `learning_ai/indexing/indexer.py` (`sync_record`, `Embedder.embed`, `SearchIndex.*` thành async), `app/util/knowledge_key.py` (chuyển từ `schemas/feedback.py`, giữ nguyên sha256 nên khóa đã lưu vẫn khớp), `review/feedback.py`, `chatbot/repositories/doc_chunk_v2_repository.py`, `tests/learning_ai/test_chunking_indexer.py`, `tests/learning_ai/test_knowledge_key.py`.
- Đã kiểm lại, không đổi: lệch domain/model giữa lúc tìm và lúc xuất bản không xảy ra vì mọi target chung `model_filter`, lượt nhiều câu bị từ chối và khớp exact loại tài liệu. Xác nhận của nhân viên trên câu có nguồn cũ ra `conflict` là chủ ý trong code (chỉ chuyên gia duyệt lại trên nguồn mới); chờ quyết định có đổi hay không.
- Kiểm chứng: `QS_REVIEW_DOCKER=1`, từ `backend/`: `python -m pytest tests` đạt 1.625, bỏ qua 16; hai test PostgreSQL của phản hồi CRM chạy và đạt.
- Ảnh hưởng contract/API/schema: không. Chưa có runtime gọi `sync_record`.

## 2026-12-15 · Học và tìm câu gần nghĩa trên pgvector tạm (D-019) · loại: thay đổi, kiểm chứng

- Vấn đề: Duyệt trong bộ nhớ tab chỉ phát lại câu trùng. Cần kiểm luồng DB thật và hỏi lại ở phiên mới.
- File: `scripts/review_lab.py`, `scripts/review_lab_db.py`, `review/feedback.py`, `tests/learning_ai/test_crm_review_postgres.py`. Dùng chung factory container với bài test, tái sử dụng router, lưu phiên, kiểm riêng tư, embedding và retrieval.
- Kiểm chứng: [thử trên mẫu F86](../../reports/review_lab_2026-12-15.md) với OpenAI và Ollama. Đã duyệt v1, truy xuất ở hai phiên độc lập, một câu trùng sau chuẩn hóa và một câu cosine 0,919. Sửa lỗi chờ DB 57P03 và timeout phân tích riêng môi trường thử.
- Validation: `python -m pytest tests --tb=short -q` đạt 1.622, bỏ qua 18, một cảnh báo Pydantic cũ. Chạy riêng `test_crm_review_postgres.py` với `QS_REVIEW_DOCKER=1` đạt cả 2. `npm test` gặp timeout, sửa chờ tải TestChat và chạy lại `npm test -- --maxWorkers=1 --testTimeout=60000 --hookTimeout=60000` đạt 141/141. Build đạt, cảnh báo bundle 578,37 kB. Lint file sửa đạt, toàn kho còn 1.060 lỗi và 5 cảnh báo cũ.
- Ảnh hưởng: API chỉ trên 127.0.0.1:8791, ngưỡng 0,78 riêng kho tạm. Không thay đổi schema production hoặc gọi CRM khi duyệt.
- Chưa kiểm / mở tiếp: Kiểm thêm độ nhầm trên sản phẩm và điều kiện khác. Chưa gửi catalog cục bộ cho dịch vụ embedding. Chưa kiểm trình duyệt với CRM thật.

## 2026-12-15 · Xuất bản từ phản hồi CRM theo lượt (D-019) · loại: thay đổi, quyết định, kiểm chứng

- Vấn đề: Nhân viên cần tiếp tục nhắn khi chờ chuyên gia. Việc duyệt lại cùng câu không nên nhân bản vector hoặc ghi đè một bản mới hơn.
- Quyết định/luật: Người dùng cho phép nhân viên CRM xuất bản trực tiếp bằng Xác nhận. Hỏi và Sửa cần người phụ trách duyệt. Website không tham gia. Giữ tài liệu gốc, kiểm phiên bản và các nguồn trước khi dùng lại.
- File: `learning_ai/feedback_router.py`, `schemas/feedback.py`, `review/{feedback,worker}.py`, `repositories/reviews.py`, `sql/crm_reviews.sql`, `tests/learning_ai/test_crm_review_postgres.py`. Nhánh KnowledgeRecord kiểm thêm xung đột đơn vị và tái dùng vector khi nội dung không đổi.
- Ảnh hưởng contract/API/schema/cấu hình: [Ba API](../../api_guidelines.md) sau cờ `CRM_REVIEW_ENABLED` mặc định tắt. Hai bảng `crm_reviews`, `verified_answers` và hàm kiểm nguồn. Job gửi và embedding chạy riêng.
- Kiểm chứng: `QS_REVIEW_DOCKER=1` và `python -m pytest tests` đạt 1.623, bỏ qua 16, còn một cảnh báo Pydantic cũ. `npm test` đạt 137 ở gốc và 25 ở widget-backend. Build đạt, có cảnh báo dung lượng. Lint các tệp JS/JSX thay đổi đạt. Lint toàn repo còn 1.060 lỗi và 5 cảnh báo ở các tệp có sẵn. Xem [báo cáo](../../reports/crm_review_validation_2026-12-15.md).
- Chưa kiểm / mở tiếp: Chốt danh tính, gửi yêu cầu, callback và khử trùng với CRM. Chưa đo model, privacy, embedding thật, chưa áp SQL lên Supabase. Chưa có giao diện xử lý conflict.

## 2026-11-11 · Tách tài liệu luồng learning (D-002) · loại: thay đổi

- Vấn đề: thiết kế nằm trong `architecture.md` (101 dòng), trạng thái và backlog trong
  `current-state.md` (P6, việc 19–24).
- Quyết định/luật: tách thành README, STATE, LOG; phần cũ chép nguyên văn vào archive (duyệt:
  Toma, D-002).
- File: `docs/ai/flows/learning/*`; `architecture.md`, `current-state.md` rút gọn.
- Kiểm chứng: từ `backend/`, `.\venv\Scripts\python.exe -m pytest tests` → 938 passed,
  14 skipped.
- Ảnh hưởng contract/API/schema: không. Không đổi code.
