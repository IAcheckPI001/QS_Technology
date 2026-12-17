# Trạng thái luồng learning

Cập nhật: 2026-12-17 · Bốn bảng qs_widget_dev tách khỏi public và localhost. Duyệt trực tiếp, chỉ lọc theo mẫu trong demo. · CRM DEV dùng qs_crm_dev, quyền duyệt theo CRM_REVIEW_EXPERTS. Không yêu cầu token cho thao tác duyệt.

Ảnh chụp trạng thái hiện tại. Viết lại khi có thay đổi; lịch sử ở [LOG.md](LOG.md).

CRM DEV đã bật ghi và đọc câu duyệt. Quyền chuyên gia lấy từ `CRM_REVIEW_EXPERTS`. API Website DEV tắt đọc kho duyệt. [P0.1–P0.2](../../reports/2026-12-17-review-lookup/README.md) và [P1](../../reports/2026-12-17-p1-rerank/README.md) mặc định tắt, đã bật trên crm-api. [A/B CRM DEV](../../reports/2026-12-17-crm-dev-ab/README.md) kiểm 3/3 cách hỏi số trục và chặn ghép sai trục chính. Các mốc sau thuộc lab. Hai nhánh giữ 75/75 bản khớp khóa hoặc cùng mẫu số trục, không ghép nhầm 33 ca đổi điều kiện nhưng chỉ nhận 6/18 biến thể ngoài nhóm số trục. Đã kiểm nhân viên → chuyên gia → phiên mới nhận v2. Vẫn kiểm ngưỡng theo tác vụ, không trả thẳng. [P1.4.5–6](../../reports/2026-12-17-p145-p146/README.md) phục hồi K02. K03 cần chuyên gia duyệt lại trong kho kỹ thuật để đạt 10/10 ở v3. [P1.4.7](../../reports/2026-12-17-p147-paraphrase/README.md) Giữ 75/75 ca trùng, nhận 22/30 biến thể khi kiểm soát phân tích. Chưa ghép nhầm 45 ca đổi điều kiện trong lab. [P1.4.8](../../reports/2026-12-17-p148-analysis/README.md) Trong kho tạm nhận đúng 21/24 câu. Duyệt lại bù mòn X với nguồn kỹ thuật đưa kết quả lên 23/24 trong thử nghiệm riêng. [P1.4.9](../../reports/2026-12-17-p149-conditions/README.md) Cùng kho đạt 30/33 ở cả hai nhánh. Sau hai bản duyệt kỹ thuật mô phỏng đạt 33/33 ở B.

## Tóm tắt

- `POST /ai/learning` chạy tới hết **privacy**: nạp hội thoại → prefilter → privacy A–D.
- Nhánh trích xuất hội thoại hỗ trợ còn dừng ở privacy. Các bước [4]–[8] có logic và test riêng.
  Các route sau `LEARNING_API_ENABLED` chưa có xác thực.
- [D-019](README.md) là nhánh phản hồi theo lượt CRM độc lập. Chỉ mount khi `CRM_REVIEW_ENABLED=true`,
  mặc định tắt. Có xác thực service key và kiểm chủ phiên, UI, hàng chờ, callback, phiên bản,
  job embedding và truy xuất CRM. [Đã kiểm PostgreSQL 16 cục bộ](../../reports/crm_review_validation_2026-12-15.md).
- Backend đã theo D-020: Xác nhận/Sửa xuất bản trực tiếp, kiểm câu gần nghĩa khi xuất bản, phân loại
  bổ sung/mâu thuẫn, bản chuyên gia chỉ chuyên gia thay. Widget hiện nút "Lưu và xác nhận" và lý do
  khi bị chuyển chuyên gia. Website dùng câu đã duyệt public sau `CRM_REVIEW_WEBSITE_ENABLED`. Tin gửi CRM có lý do và bản hiện hành;
  quyết định bắt buộc kèm `version` để chặn phát lại quyết định cũ.
- [D-021](README.md) kiểm quyền chuyên gia theo tenant và user_id. Hai chuyên gia mặc định của
  qs_technology duyệt trong widget, không dùng callback. Sửa và duyệt ghi actor thật, bản mới kèm vector.
  Đã áp `crm_reviews.sql` và kiểm API, ghi, tìm lại trên Supabase bằng tenant tạm, provider giả và rollback.
  [Widget lab](../../reports/crm_widget_embed.md) và CRM DEV lọc phản hồi theo mẫu, không gọi Ollama. Chưa xác minh token CRM thật.
- Có [kho PostgreSQL tạm cho widget](../../reports/review_lab_2026-12-15.md). Đã kiểm Ollama tại máy. [Bản nhúng](../../reports/crm_widget_embed.md) đã kiểm ghi, duyệt và hỏi lại qua hai vai, provider mẫu.

## Độ chín của trích xuất hội thoại hỗ trợ

| Bước | Trạng thái |
|---|---|
| [0] Route | có; chưa xác thực |
| [1] Ingestion, prefilter, privacy | có; kết quả không lưu |
| [2] Segmenter | chỉ có schema |
| [3] Extractor | chỉ có schema strict; chưa có prompt và lời gọi provider |
| [4] Ghép draft, [5] validate | có logic, chưa nối runtime |
| [6] Xung đột | Có so đơn vị, chặn mâu thuẫn cùng điều kiện, trả ứng viên mơ hồ cho review. Chưa so ngữ nghĩa |
| [7] Duyệt | có logic thuần; chưa persistence, API, UI |
| [8] Index | Có kiểm generation, dùng lại vector, xác thực batch. `Embedder` và `SearchIndex` của KnowledgeRecord là Protocol async, chưa có adapter |
| [9] Retrieval của chatbot | chưa nối |

## Vấn đề mở

| Vấn đề | Ảnh hưởng |
|---|---|
| Registry chatbot thiếu `topics`, `connectors`, `parameters`, `alarm_codes`; `learning_ai/extraction/registry.py` rỗng | `validate_registry` báo `unknown_code` với registry thật |
| Chưa có bộ đánh giá tiếng Việt cho Ollama; mặc định `qwen3:1.7b` trong `.env.example` có thể quá nhỏ | Recall privacy chưa đo; đề xuất bắt đầu từ `qwen2.5:7b-instruct` |
| Bảng `history_support_chat` cần cột `created_at timestamptz not null default now()` | ORM cần cột này; chưa kiểm trên bảng thật |
| `retry_failed` trong request chưa có tác dụng | Chờ bảng job |
| Hỏi với câu gần nghĩa mơ hồ: chuyên gia duyệt tạo hàng mới, các câu gần nghĩa vẫn trùng ý | Retrieval bỏ qua cả nhóm cho tới khi gộp tay |
| Câu số trục đổi cách hỏi hoặc cách ghi số | Có thể dưới ngưỡng 0,95 khi truy xuất hoặc bị chuyển chuyên gia khi đổi chữ số thành chữ |
| Hàng gửi CRM quá 8 lần thử vẫn `pending`; một lỗi HTTP dừng cả đợt | Widget hiện chờ mãi |

## Kết quả kiểm gần nhất

CRM DEV P1.1, [kiểm thử qua BFF có rollback](../../reports/analysis_fast_path_2026-12-16.md#hỏi-lại-sau-duyệt-trên-widget-crm-dev). 14/14 lượt trùng khóa trích đúng bản đang hiệu lực, 2/6 biến thể trích câu đã duyệt. 55 test liên quan đạt.

Sau bước 5 vòng duyệt v2: backend đạt 1.659 test, bỏ qua 16 với `QS_REVIEW_DOCKER=1`;
hai bài PostgreSQL và pgvector Docker đều đạt. Frontend đạt 141 test khi chạy tuần tự (lần trước, chưa chạy lại).
Xem [nhật ký](LOG.md) và [cách chạy lại](../../reports/crm_review_validation_2026-12-15.md).

## Bước tiếp theo cho CRM

0. [Kế hoạch vòng duyệt v2](../../reports/crm_review_loop_v2_plan_2026-12-15.md) theo D-020: nhân viên xuất bản,
   chuyên gia giữ phần tranh chấp, website dùng câu public. Đã xong bước 1–6 (quyết định, phân loại, SQL, repository,
   `FeedbackService`, tin gửi CRM, website, widget). Tiếp theo: bước 7–8, rà tài liệu và validation tổng.
1. Chốt API danh tính CRM, cấp key BFF. Đo độ chính xác và chi phí với model thật.
2. Thử trên staging, xác minh quyền service key, RLS, worker, luồng từ chối và xử lý conflict.

## Bước tiếp theo cho trích xuất hội thoại

1. Thêm key registry còn thiếu, dựng một `RegistrySnapshot` dùng chung với query extraction.
2. Bộ đánh giá hội thoại CRM tiếng Việt có nhãn; đo recall của Ollama theo loại finding trước
   khi chọn model.
3. Prompt và lời gọi Segmenter/Extractor qua tầng provider, do learning service điều phối.
4. Bảng Supabase cho job (có `source_content_hash`), record/revision, outbox, chunk/vector;
   cần quyết định schema trước.
5. Thứ tự service: extract → assemble → validate → conflicts → `pending_review`.
6. Review API/UI, so xung đột ngữ nghĩa, `Embedder`/`SearchIndex`, worker outbox, retrieval
   theo `ChunkFilters`.
