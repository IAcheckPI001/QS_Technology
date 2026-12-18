# Luồng learning: học tri thức từ hội thoại (`learning_ai`)
[CRM DEV theo user_id](../../reports/crm_widget_embed.md) tách service key, schema và phiên khỏi demo. Không dùng token để xác minh ID. P0.2 CRM DEV xác nhận câu đầy đủ và phiên bản trước khi tạo nháp từ câu nối tiếp đủ điều kiện. Kiểm lại nguồn và phiên bản khi ghi kể cả khi nới kiểm nháp. [A/B 20 cặp](../../reports/2026-12-18-dev-scope/README.md). [P0.6–7](../../reports/2026-12-18-comparison-lab/README.md) CRM_REVIEW_COMPARISON_EXACT_ENABLED cùng cờ xếp hạng và khóa ngữ nghĩa cho tra chính xác câu so sánh cùng tập model, tenant, quyền và domain. Không ghép bản của một model vào cặp. Không đổi quy trình ghi. [P0.8 lab](../../reports/2026-12-18-p08-lab/README.md) CRM_REVIEW_EVIDENCE_LAB mặc định tắt. Đường chọn đích sửa dùng chung nhóm khóa so sánh với đường đọc. Chặn nhiều khóa và không chọn bản khác theo vector cho so sánh catalog nhiều model. [P0.9 lab](../../reports/2026-12-18-p09-lab/README.md) CRM_COMPARISON_CONTEXT_LAB mặc định tắt, cần đủ cờ P0.8. Khi sửa so sánh có dòng màn hình bổ sung, kiểm tra phiên bản, khóa và tập nguồn trước khi giữ lại toàn bộ tham chiếu của bản đã duyệt.
Thiết kế của luồng. Trạng thái hiện tại ở [STATE.md](STATE.md), lịch sử ở [LOG.md](LOG.md).
Bản mô tả đầy đủ trước 2026-11-11: [LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md).

Bốn bảng qs_widget_dev tách khỏi public và localhost. Duyệt trực tiếp, chỉ lọc theo mẫu trong demo. [Vận hành](../../rules/deploy-rules.md).

## Thử nghiệm nhận lại bản duyệt

`CRM_REVIEW_SEMANTIC_KEY_ENABLED` mặc định tắt. [A/B CRM DEV](../../reports/2026-12-17-crm-dev-ab/README.md) dùng SQL 9a trong qs_crm_dev và kiểm bảng cùng schema ngay khi kết nối. Khi bật, luồng tìm nguồn và chọn bản sửa dùng cùng [tập khóa](../../../../backend/app/modules/chatbot/repositories/review_keys.py). Khóa chính vẫn tính theo câu viết lại. Khóa phụ dùng câu gốc, ý định, thuộc tính, giao tiếp và lịch sử, kèm model, domain, quyền và tenant. Với ba model Fast Path, chỉ nhóm mẫu đầy đủ hỏi số trục mới được tra chung các khóa cũ. Không tự chuyển đổi dữ liệu cũ.

Chỉ ghi ánh xạ khi xuất bản phiên bản trong cùng giao dịch, không tạo từ lần gần vector hoặc xác nhận giữ nguyên phiên bản. Hai khóa khác nhau cùng khớp khiến đường đọc quay về tài liệu và đường sửa báo `ambiguous_knowledge`. Khi bản đã hiện không còn khớp, từ chối ghi đè. Phải kiểm lại nguồn và phiên bản. [Đánh giá và giới hạn](../../reports/2026-12-17-review-lookup/README.md).

Trong [P1](../../reports/2026-12-17-p1-rerank/README.md), khi bật thêm `RETRIEVAL_EVIDENCE_ENABLED`, so bộ thuật ngữ kỹ thuật trước khi dùng một ứng viên gần nghĩa ở cả đường đọc và đường sửa. Nguồn duyệt duy nhất hợp lệ được giữ trước các nhóm tài liệu. Quyền, cách gắn khóa, ngưỡng 0,95 và phiên bản không đổi. [P1.4.5–6](../../reports/2026-12-17-p145-p146/README.md) thêm CRM_REVIEW_IO_ALIAS_ENABLED. Khi đã bật khóa phụ, chỉ thử nhãn rỗng và io cho một model vận hành có cùng câu gốc, lịch sử, đúng một chiều ngõ vào hoặc ra trùng bản viết lại. Không bỏ qua xung đột hoặc đổi domain. [P1.4.7](../../reports/2026-12-17-p147-paraphrase/README.md) Khi bật CRM_REVIEW_PARAPHRASE_ENABLED cùng khóa phụ, dùng cùng mẫu và sàn ứng viên ở đường đọc và chọn đích sửa. Không lưu khóa vĩnh viễn cho một lần gần nghĩa. [P1.4.8](../../reports/2026-12-17-p148-analysis/README.md) Dùng cùng phép chuẩn hóa cách hỏi tính năng, điện áp và phản hồi tốc độ ở đường đọc và tìm bản cần sửa. Không ghép chéo kho khi phân tích thay đổi. [P1.4.9](../../reports/2026-12-17-p149-conditions/README.md) Không mở rộng ngưỡng theo mẫu điều kiện mới. Kiểm tra riêng bản nằm sai kho, duyệt lại với nguồn kỹ thuật trong lab.

## Biên tập bằng góp ý trong lab (D-022)

Sau `CRM_REVIEW_DRAFTS_ENABLED` mặc định tắt. [Hợp đồng](../../api_guidelines.md) và
[cách chạy](../../reports/2026-12-17-review-draft/lab.md). Trong phiên riêng và hàng chờ chuyên gia,
`review/drafts.py` đọc lại lượt, kiểm quyền, nguồn và đích D-020. `review/editor.py` nhận câu hỏi,
bản gốc, trích đoạn có quyền, bản hiện hành, đề xuất, vòng gần nhất và góp ý. Model trả JSON.
Kiểm schema, riêng tư, điều kiện kỹ thuật và ý sửa. Cần làm rõ thì chưa có bản để lưu. [A/B](../../reports/2026-12-17-review-draft/ab.md). Khi câu hỏi không chỉ rõ model, chỉ giữ model có trong cả đáp án gốc và nguồn đã duyệt. Lấy tối đa 5 đoạn theo thứ tự của lượt, mỗi đoạn 900 ký tự. Chỉ chuẩn hóa nhãn Feedrate override có khoảng phần trăm nguyên dòng trong nguồn trước khi kiểm an toàn.

`crm_review_drafts` tách khỏi hàng chờ và truy xuất. Mỗi tenant, người, lượt và chế độ có một nháp,
hiệu lực 30 phút từ khi tạo hoặc cập nhật, dọn khi có thao tác nháp. Mỗi yêu cầu soạn có mã giữ chỗ
để loại kết quả trả muộn. Xác nhận kiểm mã, vòng, SHA-256 và phiên bản đích. Xóa nội dung và vector tạm
cùng giao dịch ghi phiếu, giữ mã để thử lại. Chỉ một bản trong `verified_answers` cho mỗi khóa.
Hủy xóa nháp. CRM DEV dọn mỗi phút khi bật cờ. Soạn và so sánh dùng chung `review/technical_values.py`.

## Phân quyền và duyệt trong widget QS (D-021)

Khi bật `CRM_REVIEW_ENABLED`, nhóm `CRM_REVIEW_EXPERTS` của `qs_technology` mặc định chỉ có DEFAULT_CRM_AGENT_ID. Khai báo thêm chuyên gia trong cấu hình riêng của từng môi trường.
Quyền Agent độc lập. Theo [hợp đồng API](../../api_guidelines.md), BFF xác minh token và ID,
FastAPI đối chiếu tenant của key `qs_crm_widget` và ID cho từng yêu cầu, kể cả duyệt.
[Lab nhúng](../../reports/crm_widget_embed.md) dùng ID thử và key tạm. Chuyên gia vào hàng chờ ngay cả khi chưa mở phiên chat. Chỉ có tối đa 100 lượt CRM live
đã hoàn tất, chờ duyệt, của cùng tenant. Xem bản hiện hành trước khi quyết định.

- Chuyên gia chỉ Sửa trên lượt chat riêng có đủ điều kiện như dưới đây, một lần/lượt. Kiểm
  nguồn, riêng tư, phiên bản và câu gần nghĩa. Gặp nhiều bản cùng ý trả 409. Không tạo ticket chờ.
- Hỏi hoặc tranh chấp của nhân viên vào **Chờ duyệt**. API `resolve` dùng phiên bản đã xem,
  không nhận ID người duyệt tự khai. Từ chối chỉ ghi kết quả. Duyệt và Sửa ghi actor thật vào
  `crm_reviews` và `approved_by=expert` vào `verified_answers` trong cùng giao dịch.
  Bản mới kèm vector ngay, đổi riêng đáp án giữ vector cũ. Lượt hỏi sau vẫn kiểm quyền và hiệu lực nguồn.
- Worker `deliver` và callback `decision` dưới đây chỉ áp dụng với tenant ngoài map.
  Không dùng kênh localhost D-016 để ghi vào kho thật. Lab nhúng có tùy chọn `--supabase` với lịch sử, hàng chờ và tri thức ở schema qs_widget_lab, chỉ đọc tài liệu approved từ public. Riêng `scripts.widget_lab` giữ lọc regex, bỏ bước Ollama khi duyệt. Không áp dụng cho backend chính hoặc `scripts.review_lab`.

## Phản hồi của nhân viên CRM (D-019)

Nhánh này độc lập với trích xuất hội thoại hỗ trợ bên dưới. Xem [API](../../api_guidelines.md)
và [điều kiện bật](../../rules/deploy-rules.md). Cấu hình mặc định tắt.
Để [thử với PostgreSQL tạm](../../reports/review_lab_2026-12-15.md), chạy riêng
`python -m scripts.review_lab` từ backend. Script tái sử dụng router, service, repository,
pipeline riêng tư và worker embedding. Phiên chat nhân viên là lượt live bên trong container
tạm. Không chạy worker gửi ra CRM. Chuyên gia thử duyệt trực tiếp qua API quyết định.

1. Widget nhận `done.history_id` sau commit. BFF xác minh danh tính trước mỗi thao tác.
   `FeedbackService` kiểm chủ phiên, kênh, lượt hoàn tất và nguồn tài liệu. Lượt CRM lấy dữ liệu
   nghiệp vụ, lựa chọn làm rõ, nhiều câu hoặc nhiều nguồn đã xác nhận không được tự gộp.
2. Dùng lại `PrivacyPipeline` trước khi lưu phản hồi mới và trước khi nhận nội dung chuyên gia sửa.
   Có dữ liệu nhạy cảm, cờ riêng tư, kiểm tra không đủ hoặc lỗi provider thì dừng. Chạy ngoài lượt chat.
3. Mỗi lượt có tối đa một `crm_reviews` theo `history_id`. Theo [D-020](../../decisions.md), Xác nhận và
   Sửa của nhân viên xuất bản trực tiếp (`review_route=direct`); Hỏi tạo hàng chờ chuyên gia
   (`review_route=expert`) để duyệt theo D-021 hoặc gửi CRM ở tenant cũ. Callback phải qua integration riêng.
   Trạng thái trả về widget theo lượt, không giữ lease, không đổi tin lịch sử.
   Trước khi xuất bản, tìm bản đã duyệt cùng ý: trùng khóa, nếu không thì tính vector câu hỏi trong request
   (lỗi thì 503, không ghi) và lấy hàng gần nghĩa cùng tenant, domain, model, quyền và chữ ký điều kiện
   (`chatbot/retrieval/conditions.py`). Đúng một hàng thì gộp vào hàng đó, nhiều hàng thì chuyển chuyên gia.
   `review/feedback.decide_route` áp bảng quyết định: bản do chuyên gia duyệt (`approved_by=expert`) chỉ
   chuyên gia thay; bản của nhân viên nhận bổ sung, mâu thuẫn (`review/compare.py`) thì chuyển chuyên gia;
   trùng nội dung hoặc Xác nhận bản AI diễn đạt lại thì giữ phiên bản. Mọi trường hợp tranh chấp vào hàng chờ
   chuyên gia kèm `review_reason`, không dừng ở `conflict`.
4. `verified_answers` có một bản hiện hành mỗi tenant và khóa nội dung. Khóa gồm câu hỏi độc lập,
   domain, model sản phẩm và mức quyền. Khi chỉ dùng một câu đã duyệt, bám khóa và phiên bản của
   câu đó. Nếu dùng kèm tài liệu, chỉ cập nhật bản cũ khi trùng khóa, tránh sửa nhầm câu tương tự.
   Xác nhận lại giữ phiên bản. Sửa thay câu trả lời bằng phép ghi có điều kiện theo
   `base_version`. Nếu hai người ghi từ cùng bản, kết quả đến sau vào hàng chờ chuyên gia
   (`concurrent_update`) với mốc phiên bản mới. Bản cũ truy được qua `crm_reviews` cùng lượt gốc.
   Giới hạn của luật so sánh: đổi ý chỉ bằng lời, không có mã, số hay từ điều kiện, vẫn là bổ sung.
5. Dùng chung lượt tìm SQL và vector câu hỏi. Hai bảng có chỉ mục riêng. Câu trùng khóa ưu tiên
   nội dung đã duyệt ở cùng target. Nếu không trùng, lấy tối đa 8 ứng viên gần nhất, kiểm phiên bản,
   trạng thái duyệt và quyền đọc các nguồn. Chỉ giữ một ứng viên phù hợp điều kiện kỹ thuật,
   đưa cùng tài liệu vào prompt. Mã âm chỉ dùng trong truy xuất để tách ID tài liệu và ID câu đã duyệt.
   Trước composer, đọc lại nguồn và kiểm quyền lần nữa. Website dùng kho này với audience `public` khi bật
   `CRM_REVIEW_WEBSITE_ENABLED` (xem [website-qa](../website-qa/README.md)).
6. Không sửa tài liệu gốc. `review_sources_valid` so `doc_id`, `chunk_key`, `doc_version`,
   `content_hash` của nguồn đã đưa vào prompt. Nạp lại cùng bộ khóa vẫn hợp lệ dù đổi bigint.
   Nguồn đổi hoặc bị rút khiến câu đã duyệt không còn được chọn. Chuyên gia có thể duyệt trên nguồn mới.
   Với câu bổ sung không có nguồn, không có mốc tài liệu để tự phát hiện thay đổi.

Hai job chạy từng đợt từ backend bằng `python -m app.modules.learning_ai.review.worker deliver`
và `python -m app.modules.learning_ai.review.worker embed`. Job gửi nhận tối đa 32 yêu cầu,
job embedding nhận 32 câu hỏi mỗi đợt. Claim dùng SKIP LOCKED, có hạn chờ và tối đa 8 lần thử.
Gọi mạng sau commit. CRM cần khử trùng theo `Idempotency-Key` khi mất xác nhận HTTP.
Job gửi chỉ nhận hàng `review_route=expert`. Nhân viên xuất bản thì vector ghi ngay; job embedding còn cho hàng
do chuyên gia tạo mới. Đổi riêng đáp án giữ vector câu hỏi. Câu trùng khóa dùng được trước khi có vector. Đổi model
embedding cần lập kế hoạch nạp lại vector khác model. Worker không tự bắt đầu khi bật web server.

## Phạm vi trích xuất hội thoại hỗ trợ

Biến hội thoại hỗ trợ giữa nhân viên CRM và khách thành `KnowledgeRecord` có cấu trúc, qua
người duyệt, rồi chia chunk và index cho chatbot truy xuất. Hiện chỉ chạy được tới hết bước
privacy (xem STATE).

## Điểm vào

Chỉ mount khi `LEARNING_API_ENABLED=true` (mặc định tắt); **chưa có xác thực**
(`backend/app/api/v1/router.py`).

| Route (`learning_ai/router.py`) | Việc |
|---|---|
| `GET /support-chat/sessions`, `POST /support-chat/sessions` | Liệt kê, tạo session support-chat |
| `GET /support-chat/sessions/{session_id}/messages` | Đọc tin nhắn của session |
| `POST /ai/learning` | Chạy ingestion → prefilter → privacy cho một session, trả `LearnResponse` |

Frontend: `src/pages/Chat.jsx` gọi `prepareLearning` trong `src/services/chatbot.service.js`.

## Pipeline

```text
[0] POST /ai/learning                     có; sau cờ, chưa xác thực
[1] Ingestion → SourceDocument            có (chưa có bảng job, kết quả không lưu)
      prefilter → privacy A..D            có; Ollama bắt buộc, fail-closed
[2] Pass 1 Segmenter (LLM)                chỉ có schema Segment/SegmentationOutput
[3] Pass 2 Extractor (LLM, strict)        có schema + to_strict_schema; chưa có prompt, chưa gọi provider
[4] assemble_draft → DRAFT record         có logic
[5] validate_record                       có logic
[6] detect_rule_conflicts                 có luật cho parameter/spec/wiring; chưa so ngữ nghĩa, chưa tra DB
[7] Review lifecycle + approval_gate      có logic thuần; chưa persistence/API/UI
[8] Outbox → sync_record                  đọc lại snapshot, so generation trước khi thay chunk. SearchIndex là Protocol
[9] Chatbot retrieval theo ChunkFilters   chưa nối
```

| Vùng | File | Vai trò |
|---|---|---|
| Route | `router.py` | Transport; service làm việc thật |
| Nguồn | `repositories/support_chat_repository.py` | Đọc `public.support_chat_test_sessions`, `public.history_support_chat` theo `message_no` (chỉ đọc) |
| Ingestion | `ingestion/source_document.py`, `prefilter.py`, `service.py` | Document có locator `m1..mN`, lọc hội thoại vô giá trị, điều phối nạp → lọc → privacy |
| Privacy | `privacy/` (`pipeline`, `pii_patterns`, `sensitivity_checker`, `redactor`) | A regex → B Ollama → C thay placeholder → D regex lại |
| Schema | `schemas/knowledge_record.py`, `content.py`, `common.py`, `llm_output.py`, `registry.py`, `api.py` | Record 5 loại nội dung, DTO hai pass LLM, `RegistrySnapshot`, contract API |
| Trích xuất | `extraction/assembler.py`, `validators.py` | Ghép DTO thành draft, kiểm hậu-LLM |
| Duyệt | `review/conflict_detector.py`, `lifecycle.py` | Xung đột theo luật, state machine, approval gate |
| Index | `chunking/`, `indexing/indexer.py` | Chunk theo loại tri thức, đồng bộ index idempotent |
| Provider | `chatbot/providers/ollama_model.py` | Ollama (endpoint OpenAI-compatible), dựng trong `main.py` khi bật cờ |

## Contract

`POST /ai/learning` và các route support-chat: [api_guidelines.md](../../api_guidelines.md)
mục "`POST /ai/learning`" và "Support chat history".

## Bất biến của luồng

Indexer của bản ghi có cấu trúc chỉ dùng ID từ event. Đọc bản đang có hiệu lực, dùng lại vector
theo model, số chiều và hash nội dung. `replace_if_current` kiểm tra generation và thay cả tập
trong một giao dịch, kể cả khi thu hồi. `sync_record`, `Embedder` và `SearchIndex` là async, cùng dạng
với `QueryEmbedder` của chatbot. Chưa có adapter Postgres cho `KnowledgeRecord`. `knowledge_key` nằm ở
`app/util/knowledge_key.py`, dùng chung cho lúc lưu phản hồi và lúc truy xuất.

- Privacy chạy **trước** khi bất kỳ dữ liệu nào rời server. Fail-closed: provider lỗi, output
  sai schema hoặc `reviewed_locators` thiếu message → cả document `privacy_unavailable`, không
  có kết quả một phần.
- Ollama chỉ báo cáo finding; hệ thống quyết định: `pii`, `pricing` bị thay placeholder
  (`[PERSON_1]`, `[PRICE_1]`); `policy`, `customer_specific` giữ text và gắn cờ. Finding không
  phải chuỗi con nguyên văn bị loại (`unverified_findings`). Giá trị gốc của placeholder không
  được lưu.
- Prefilter chỉ skip khi chắc chắn; message có từ khác chào hỏi, chữ số hoặc mã registry thì giữ.
- `source_id` là UUIDv5 của `session_id` + hash nội dung: ổn định khi nội dung không đổi.
- Hệ thống gán ID, provenance, privacy, `source_id` cho record; LLM không gán.
- `approval_gate` không tự chạy `validate_record` hay conflict detection; service điều phối
  (chưa có) phải bảo đảm thứ tự extract → assemble → validate → conflicts → `pending_review`.
- Segment có chủ đề chính là giá dùng `skip_reason="pricing"`; giá chính thức lấy từ tài liệu
  catalog.

## Cấu hình

| Biến | Mặc định | Tác dụng |
|---|---|---|
| `LEARNING_API_ENABLED` | `false` | Mount route; route chưa có xác thực |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | rỗng | Thiếu thì `POST /ai/learning` trả 503 |
| `OLLAMA_TIMEOUT_SECONDS`, `OLLAMA_NUM_CTX`, `OLLAMA_WINDOW_TOKENS` | 180, 8192, 2500 | `OLLAMA_NUM_CTX` phải khớp `PARAMETER num_ctx` trong Modelfile; cửa sổ phải nhỏ hơn `num_ctx` |

## Test

```powershell
# từ backend/
.\venv\Scripts\python.exe -m pytest tests\learning_ai
```

Kiểm thử PostgreSQL tạm và cách chạy benchmark ở [báo cáo](../../reports/crm_review_validation_2026-12-15.md).

## Log runtime

Chỉ dòng log `learning ingestion … status=` (`ingestion/service.py`); chưa có bảng job, chưa
có trace cho `/ai/learning`.

## Ranh giới với luồng khác

- Privacy thông thường dùng `chatbot/providers/ollama_model.py`. Phản hồi CRM dùng OpenAI cho embedding và có thể dùng cho biên tập nháp trong lab D-022. Widget lab chỉ lọc theo mẫu.
- `RegistrySnapshot` cần dùng chung với registry của chatbot (`chatbot/extraction/registry.py`),
  nhưng registry đó chưa có key `topics`, `connectors`, `parameters`, `alarm_codes`.
- Bước [9] sẽ đưa tri thức vào retrieval của [website-qa](../website-qa/README.md); chưa nối.
