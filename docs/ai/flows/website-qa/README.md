# Luồng website-qa: tra cứu, hỏi đáp trên website
[Lab CSKH](../../reports/2026-12-18-service-lab/README.md) · P0.3 đổi giọng tư vấn, P0.4 phân biệt giao tiếp với nghiệp vụ, P0.5 thử câu độc lập có lịch sử. P0.3–5 bật riêng trên pipeline CRM DEV qua crm-style, crm-social và crm-independent. Các câu ngoài điều kiện dùng luồng cũ. [CRM DEV theo user_id](../../reports/crm_widget_embed.md) tách service key, schema và phiên khỏi demo. Không dùng token để xác minh ID. D-019 dùng lại pipeline này cho nhân viên widget CRM. Website chỉ tra tài liệu public và không có nút duyệt. Widget CRM có thêm [nguồn đã xác nhận](../learning/README.md). P0.1 CRM DEV kiểm câu trả lời trong một lần gọi có cấu trúc, chỉ phát sau khi đối chiếu đoạn nguồn. P0.2 tra đúng câu đã khôi phục khi đổi model, không dùng vector gần nghĩa để nối câu rút gọn. [A/B 20 cặp](../../reports/2026-12-18-dev-scope/README.md). [P0.6–7](../../reports/2026-12-18-comparison-lab/README.md) RETRIEVAL_COMPARISON_FOCUS_ENABLED phân biệt tổng quan với tiêu chí cụ thể theo câu gốc và câu viết lại. Xếp lại trong từng nhóm D-014, giữ nguyên hạn mức và điểm gốc. Chủ đề lạ không được tự nâng hạng thông tin tổng quan. [P0.8 lab](../../reports/2026-12-18-p08-lab/README.md) CRM_REVIEW_EVIDENCE_LAB mặc định tắt. Tra theo nhóm câu tương đương cho đúng cặp model và tiêu chí. dev_scope chỉ hiển thị thẳng một câu số trục đúng mẫu có nguồn đã xác nhận duy nhất. Các trường hợp còn lại giữ bước đối chiếu của model. [P0.9 lab](../../reports/2026-12-18-p09-lab/README.md) CRM_COMPARISON_CONTEXT_LAB mặc định tắt, cần đủ cờ P0.8. Thêm cách hỏi tổng quan, giữ bản duyệt đầu tiên. Chỉ lấy thêm dòng màn hình cùng nguồn khi đúng cột, phiên bản, hash và kích thước.
Theo D-020, `services/crm_widget.verified_context` cho website tra `verified_answers` khi bật cả `CRM_REVIEW_ENABLED` và `CRM_REVIEW_WEBSITE_ENABLED` (mặc định tắt). Chỉ lấy `internal_only=false` đúng tenant của service key, gồm cả câu nhân viên tự xác nhận.
Khi trùng khóa chỉ dùng câu đã duyệt. Nguồn hiện "Đã xác nhận · <câu hỏi>", không có trang hay ảnh. Retriever ưu tiên nguồn cha khác nhau trong hạn mức, chỉ dùng chunk còn hợp lệ khi đọc lại.
Snapshot lưu khóa phiên bản, chunk con và độ dài/hash văn bản sau khi cắt, không lưu thêm bản prompt.

Trên DEV, /demo dùng SDK và hai vai mô phỏng sau xác thực. Chưa cấp quyền cho CRM thật. [Vận hành](../../rules/deploy-rules.md).

Khi có tenant tra cứu duyệt và bật `CRM_REVIEW_SEMANTIC_KEY_ENABLED`, ExecutionStage kiểm tra câu gốc và câu viết lại trước khi tìm. Nếu câu số trục chung bị đổi thành câu có điều kiện hoặc ngược lại, chỉ tìm tài liệu và chặn duyệt lượt đó. [Quy tắc chọn khóa](../learning/README.md#thử-nghiệm-nhận-lại-bản-duyệt) áp dụng cho cả đọc và sửa. Với các từ chỉ trục, thiết bị và chiều tín hiệu được bảo vệ, không lấy nguồn duyệt chỉ dựa vào độ gần vector. Prompt cho spindle yêu cầu tách hai nhãn catalogue và hỏi rõ ý khách. Cờ mặc định tắt. Không mở rộng Fast Path, không trả thẳng.

## CRM đã xác thực (D-021)

`ChatbotWidget` có `crmAuth` dùng `CrmChat` gọi BFF kiểm quyền. Chuyên gia lưu [bản sửa](../learning/README.md) một lần mỗi lượt đủ điều kiện. Hàng chờ cập nhật mỗi 30 giây khi mở. Quyết định kèm phiên bản đã xem.
[Lab D-022](../../reports/2026-12-17-review-draft/lab.md) dùng chung DraftEditor cho nhân viên, chuyên gia và hàng chờ khi access trả drafts. Nhập góp ý, mở rộng, đối chiếu hoặc sửa nhiều vòng. Chỉ xác nhận nháp nguyên vẹn qua BFF. SSE giữ nguyên.
[SDK CRM](../../reports/crm_widget_embed.md) dùng iframe và BFF. Trên DEV, cả ERP, localhost:3000 và Workspace có thể nhúng SDK theo ID. Workspace dùng ID nhân viên thử riêng, gọi trực tiếp /api/chat/staff và dùng cùng kho CRM DEV. Trang /demo dùng kho riêng.

### Thử ba nút trên máy phát triển

Workspace localhost dev, quyền `flows:test`, trang `/conversations`. Chọn **CRM – Nhân viên**, gửi câu rồi bấm **Hỏi**.
Mở **CRM – Chuyên gia → Chờ duyệt** để sửa, duyệt hoặc từ chối. Trở lại Nhân viên xem kết quả.
Xác nhận và Sửa theo D-020. Muốn hỏi gần nghĩa, bật [Học với PostgreSQL tạm](../../reports/review_lab_2026-12-15.md) trước khi hỏi.

- Chuyên gia thử bấm **Sửa** chỉ lưu trong tab trình duyệt, không tạo ticket hay gửi sang kho nhân viên, kể cả khi bật kho tạm.
  Đổi tab chức năng giữ nháp, Escape hủy sửa. Tải lại trang hoặc đổi kho sẽ mất bản sửa.
- Mặc định hai vai dùng API [Quản lý luồng](../workspace-ui/README.md) và hai phiên test riêng.
  Chỉ bật `FLOW_TEST_ENABLED=true` trên backend thử nghiệm cục bộ. Lượt hỏi mới được ghi
  `origin=test`, có thể tốn token và gọi CRM. Vai chuyên gia dùng cấu hình CRM thử sẵn có.
- Khi **không** chọn kho tạm, chỉ mô phỏng duyệt trong bộ nhớ widget. Tải lại trang hoặc tháo widget
  sẽ mất các quyết định thử. Không dùng callback, kiểm riêng tư hay bảng kiến thức thực.
  Hỏi trùng văn bản trả đáp án trong tab, không bổ sung vào lịch sử server. Không so ngữ nghĩa.
- Khi chọn kho tạm, câu hỏi nhân viên và thao tác duyệt chạy trên dịch vụ riêng ở cổng 8791.
  Không tự chuyển về kênh thật khi mất kết nối. Nguồn có `verified=true` được ưu tiên trong
  prompt khi khớp ý, model và điều kiện. Nhãn nguồn cho biết dữ liệu thực sự đi vào prompt.
  Ô nhập chat riêng của chuyên gia vẫn gọi API CRM thử D-016.
- Chọn Website để chat website thông thường. Widget CRM đã xác thực và bản build production
  không có bộ chọn này.

Thiết kế của luồng. Trạng thái hiện tại ở [STATE.md](STATE.md), lịch sử ở [LOG.md](LOG.md).
Mô tả chi tiết từng bước trước 2026-11-11 (vòng làm rõ, đa ngôn ngữ, bảng trách nhiệm
retrieve): [LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md).

## Phạm vi

Khách trên website hỏi qua widget; dịch vụ AI phân tích câu hỏi, tra `doc_chunks_v2` và stream
câu trả lời có trích `[S#]`. Widget thu gọn toàn bộ huy hiệu khi có ít nhất 4 lần trích, vẫn cho xem số và danh sách nguồn. Widget nhân viên dựng lại bảng từ danh sách so sánh hai model đúng mẫu qua `comparison.js`. Kênh CRM cũng chạy luồng này khi `CRM_CHAT_FLOW=pipeline`
(rollback). `RetrievalPipeline` của luồng được tool `product_docs_ask` của
[crm-agent](../crm-agent/README.md) dùng lại. Phần chung của lượt chat (service key, session,
lease, ghi history, trace) thuộc [chat-platform](../chat-platform/README.md).

## Điểm vào

| Loại | Vị trí | Ghi chú |
|---|---|---|
| Widget | `src/chatbot/Chatbot.jsx` → `src/services/chatbot.service.js` | Chỉ gọi `/api/chat`, `/api/chat/history` cùng origin |
| BFF | `widget-backend/` (Node ≥ 22, :8787) | Giữ service key, cookie `qs_visitor` và `qs_chat_session`; xem [widget-backend/README.md](../../../../widget-backend/README.md) |
| Route | `POST /chat/website` (`chatbot/routers/chat.py`) | Service key kênh `website` |

## Pipeline

```text
widget → widget-backend → POST /chat/website
 → adapter website.py → InboundRequest
 → SecurityStage (normalize, InjectionGuard, ContentPolicy; block → history blocked, SSE request_blocked)
 → ContextLoader (history completed + ConversationState) → [mode ≠ bot] câu cố định agent.*, dừng
 → Prune (CONTEXT_TOKEN_BUDGET)
 → RetrievalPipeline
     ClarificationResumeStage (khớp chắc chắn → vá sub-query, không LLM)
     AnalysisStage → nếu chưa resume, thử axis_lookup khi bật cờ, còn lại dùng QueryAnalyzer (LLM JSON strict). [P1.4](../../reports/2026-12-17-p14-analysis/README.md) chỉ thử prompt_version="v3" và hai luật sửa ngôn ngữ, ý định trước build_analysis. Mặc định v2.
     ExecutionStage → planner → ExecutionScheduler → handlers (không LLM)
        retrieve: Retriever → embedding → match_doc_chunks_v2 (vector + FTS, RRF; chỉ approved nếu
                  RETRIEVAL_APPROVED_ONLY) → xếp hạng lại nếu bật thử nghiệm → mở rộng chunk cha
 → chỉ chitchat/out_of_scope/handoff: câu cố định (vi, en) | AnswerComposer → stream_chat
 → HandoffProvider (disabled) + update_conversation_state → TurnHistory xác nhận commit completed → SSE done
```

| Vùng | File | Vai trò |
|---|---|---|
| Adapter | `adapters/website.py` | Schema kênh → `InboundRequest` |
| Security | `stages/security/` (`stage`, `injection_guard`, `content_policy`, `detectors`, `policies/`) | Chặn trước context và provider; không log nội dung thô |
| Context | `stages/context_loader.py`, `stages/prune_stage.py` | History completed, `ConversationState`, ngân sách token |
| Làm rõ | `clarification/`, `stages/clarification_resume_stage.py` | Pending, tối đa 2 lần hỏi, `ttl`. Nút chọn (D-017, cờ `CHAT_CHOICE_EVENTS_ENABLED`): pending `confirm`/`choose` mới ghi `asked_history_id` và phát event `choice` (`source: website_qa`; pending không chặn cần ≥ 2 ứng viên); `message.choice_ref` khớp thì dùng thẳng mã cho `patch_pending`, không qua `match_confirmation` |
| Phân tích | `stages/analysis_stage.py`, `analysis/analyzer.py`, `analysis/prompt/`, `extraction/registry.py` | Intent, entity, `standalone_query` tiếng Việt, `language` |
| Thực thi | `stages/execution_stage.py`, `orchestration/{planner,scheduler,handlers,collector}.py` | Một task retrieve mỗi sub-query; giữ sub-query đang chờ làm rõ |
| Retrieval | `retrieval/retriever.py`, `repositories/doc_chunk_v2_repository.py`, `backend/sql/doc_chunks_v2.sql`; `main.py` và `scripts/widget_dev.py` dùng `retrieval/coverage.py` khi chạy CRM | Hybrid search có lọc, fallback, gán `S#`; [Nạp model CRM DEV](../../reports/2026-12-17-crm-technical-coverage/README.md) đọc một lần theo bộ lọc công khai của repository lúc khởi động, lỗi DB giữ danh sách tĩnh |
| Trả lời | `stages/answer_composer.py`, `prompts/answer.py`, `prompts/direct_responses.py` | Một lần gọi LLM cho câu trả lời cuối; câu cố định cho chitchat/out_of_scope/handoff |
| Handoff | `providers/handoff.py` | Scaffold: `DisabledHandoffProvider` |

Thử nghiệm [P1](../../reports/2026-12-17-p1-rerank/README.md) sau cờ `RETRIEVAL_EVIDENCE_ENABLED` mặc định tắt. Chỉ xếp lại tài liệu ở nhánh thường trước khi chọn nhóm. Giữ điểm gốc trong trace. Khi truy vấn kho duyệt cần thêm cờ khóa phụ P0 để áp dụng ưu tiên. AnswerComposer cảnh báo thiếu bằng chứng trên nội dung sau cắt, không thay source_id. [P1.4.5–6](../../reports/2026-12-17-p145-p146/README.md) thêm RETRIEVAL_SECTION_RANK_ENABLED để ưu tiên mục kỹ thuật theo tiêu đề và nội dung khi đã bật P1, không áp dụng nhánh so sánh. [P1.4.7](../../reports/2026-12-17-p147-paraphrase/README.md) Chỉ cho phép mở rộng khi câu gốc và câu viết lại khớp cùng mẫu, một model và có khóa phụ. Giữ giới hạn 8 ứng viên gần nhất. [P1.4.8](../../reports/2026-12-17-p148-analysis/README.md) Sau quy tắc số trục, nhánh crm_standalone chỉ xử lý câu CRM đầu phiên có một model và tác vụ khớp trọn mẫu. Luôn kiểm kế hoạch qua registry và bộ định tuyến chuẩn. Nếu thiếu điều kiện, dùng v2. [P1.4.9](../../reports/2026-12-17-p149-conditions/README.md) Sau P1.4.8, kiểm riêng mẫu có điều kiện, đối chiếu ý định kỹ thuật với câu gốc và thêm chỉ thị sinh khi có nguồn. Giữ nguyên khung phân tích v2. [P1.5.1–2](../../reports/2026-12-17-p15-model-prompt/README.md) được thử có giới hạn trên CRM DEV. Bộ đánh giá chọn v4, v4_examples hoặc v4_compact, khôi phục tên trường trước khi kiểm schema và ghi dấu prompt sau khi chọn ví dụ. Mặc định vẫn là v2. [A/B CRM DEV](../../reports/2026-12-17-crm-dev-ab/README.md) giới hạn C2 bằng CRM_DEV_C2_TESTER, đúng tenant, integration và pipeline. Chỉ chọn compact cho câu độc lập đủ điều kiện. Nếu JSON trả về không hợp lệ, thử lại v2 một lần. Prompt trả lời ngắn chỉ áp dụng khi một tác vụ tra cứu hoàn tất có nguồn đầy đủ.
## Contract

- Request, header, SSE (`delta`, `done`, `error`) và mã lỗi: [api_guidelines.md](../../api_guidelines.md)
  mục "`POST /chat/website` và `POST /chat/crm`" và "Response và SSE contract".
- Code phát SSE (`routers/sse.py`) thuộc [chat-platform](../chat-platform/README.md): thêm
  event mới thì đọc cả README đó, cập nhật api_guidelines.md và kiểm widget-backend
  (`widget-backend/src/routes.js`) có chuyển tiếp event lạ hay không.
- Snapshot retrieval của lượt (`GET /chatbot/sessions/{id}/retrieval`): api_guidelines.md mục
  "Support chat history".
- Thiết kế SecurityStage: [security-stage-pipeline.md](../../security-stage-pipeline.md).
- Cột `doc_chunks_v2` do doc-ingest sinh (D-009): [p2_chunk_contract.md](../../reports/p2_chunk_contract.md).

## Bất biến của luồng

- Handler orchestration không gọi LLM; mỗi lượt chỉ một lần LLM cho câu trả lời cuối (ngoài
  analysis).
- `standalone_query` luôn tiếng Việt (embedding/FTS chạy trên `embed_text` tiếng Việt); ngôn
  ngữ trả lời = `analysis.language` → ngôn ngữ phiên → locale client → `vi`.
- Model trong câu hỏi phải có trong câu, lịch sử hoặc `last_models` (`guard_extracted_models`);
  không âm thầm đổi model.
- `Astro 10i`, `QS Astro 10i`, `10i` và `Astro 10iV` chuẩn hóa về `10iV`; retriever catalog nhận thêm tag
  `10i` của các chunk đã nạp. `Astro 6A`/`6A` có bốn lựa chọn `6AV`, `6AH`, `6AVE`, `6AHE`.
  `Astro-6A (V)` và `Astro-6A (H)` lần lượt khớp bản dọc và ngang. Hậu tố E chỉ cấu hình EtherCAT
  đã xác nhận theo model. Bộ quét ưu tiên tên đầy đủ, ví dụ `Astro 10i VE` khớp riêng `10iVE`.
- Prompt phân tích có hai phiên bản riêng: `PROMPT_VERSION` (khung: các khối quy tắc + ví dụ mẫu,
  `analysis/prompt/prompt_builder.py`) và `INTENT_DESC_VERSION` (mô tả intent, `extraction/registry.py`). Không sửa
  nội dung tại chỗ: thêm bản mới và tăng phiên bản (`test_analysis_prompt_version` ghim dấu nội dung từng bản).
  Mặc định dùng khung `v2` để phân biệt tên dòng mơ hồ với mã cụ thể như `6AHE`; bản khác do `evals/run_retrieval_eval.py --prompt-version / --intent-desc-version`
  chọn, báo cáo eval ghi phiên bản + sha256 của prompt đã gửi.
- Luật định tuyến bằng code (áp sau khi LLM chọn intent, `validate_registry.resolve_sub_query`) có phiên bản:
  `registry.ROUTING_VERSION` (production, hiện `r0` = không luật) và `ROUTING_RULES`. Luật mới thêm vào một phiên bản
  mới, chỉ eval chọn (`--routing-version`) tới khi được duyệt làm mặc định; luật chạy ghi `routing_rule:<mã>` vào
  `warnings` của sub-query. Một sub-query có thể có nhiều target; `RetrievalTarget.boost` ưu tiên target chính khi gộp.
- Sub-query cần làm rõ bị giữ, không tra cứu; các ý đã rõ vẫn chạy.
- Context chỉ đọc history `status='completed'`.
- Service key chỉ nằm ở widget-backend. BFF gỡ `session_id` khỏi SSE `done` nhưng còn chuyển tiếp trường này trong từng tin của lịch sử. Cần lọc phản hồi trước khi mở [widget nhúng hai kênh (D-018)](../../reports/widget_crm_website_plan_2026-12-14.md).

## Cấu hình
| Biến | Mặc định | Tác dụng |
|---|---|---|
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `EMBEDDING_MODEL` | rỗng, `gpt-4o-mini`, `text-embedding-3-small` | Thiếu key: không có provider, chat trả `provider_not_configured` |
| `OPENAI_REASONING_EFFORT`, `OPENAI_API` | rỗng, `chat_completions` | Effort (`none`…`high`) và API của provider `OPENAI_MODEL`: luồng website, stage phân tích của `product_docs_ask`, agent khi `AGENT_MODEL` trống. Effort chỉ áp cho model suy luận. `gpt-6-luna` với effort khác `none` bắt buộc `OPENAI_API=responses` (sai thì dừng khởi động). Quản lý luồng → Website ở `baseline` dùng cùng cấu hình này |
| `CONTEXT_TOKEN_BUDGET` | 2048 | Ngân sách Prune |
| `CHAT_ANALYSIS_FAST_PATH_ENABLED` | `false` | Phân tích số trục cho Website và widget nhân viên CRM trên DEV theo [P1.1](../../reports/analysis_fast_path_2026-12-16.md). |
| `RETRIEVAL_VECTOR_CANDIDATE_K`, `RETRIEVAL_FTS_CANDIDATE_K`, `RETRIEVAL_RRF_K` | 20, 20, 60 | Giá trị khởi đầu, chưa tối ưu |
| `RETRIEVAL_FINAL_CHUNK_TOP_K`, `RETRIEVAL_MAX_CONTEXT_PARENTS`, `RETRIEVAL_MIN_SIMILARITY`, `RETRIEVAL_SPEC_BOOST` | 6, 5, 0,25, 0,005 | |
| `RETRIEVAL_APPROVED_ONLY` | `true` | Chỉ tìm chunk `review_status = approved` (D-009). Dev/staging đặt `false` để thử với chunk `draft`; chưa có chunk approved thì chat không có tài liệu |
| `FLOW_TEST_WEBSITE_ANALYSIS_EFFORT`, `FLOW_TEST_WEBSITE_ANSWER_EFFORT` | `baseline` | Chỉ cho Quản lý luồng → Website khi bật `FLOW_TEST_ENABLED`. `baseline` dùng `OPENAI_MODEL` theo đường hiện có; `none`, `low`, `medium` dùng `gpt-6-luna` qua Responses API. Hai bước chọn độc lập |
| `FLOW_TEST_WEBSITE_ANSWER_PROMPT` | `baseline` | `v1` dùng prompt sinh có chỉ dẫn đối chiếu model, điều kiện và `[S#]`. Prompt phân tích dùng khung mặc định `v2` |
| widget-backend: `CHATBOT_API_KEY`, `ALLOWED_ORIGINS`, `COOKIE_SECURE` | — | Xem `widget-backend/.env.example` |
| `CRM_WIDGET_TIMING_ENABLED` | `false` | Chỉ BFF CRM DEV ở chế độ ID. Iframe đo hiển thị qua useWidgetTiming, gửi [số đo](../../api_guidelines.md) để đối chiếu với trace riêng theo history_id. |

### Cấu hình trên Quản lý luồng

Đặt trong môi trường backend dev rồi khởi động lại dịch vụ. Ví dụ cho Luna `low` ở cả hai bước:

```dotenv
FLOW_TEST_ENABLED=true
FLOW_TEST_WEBSITE_ANALYSIS_EFFORT=low
FLOW_TEST_WEBSITE_ANSWER_EFFORT=low
FLOW_TEST_WEBSITE_ANSWER_PROMPT=v1
```

Chọn **Website** trong Quản lý luồng. Để chỉ đổi prompt sinh v1, đặt hai mức thành `baseline`. Nếu đổi cấu hình giữa các đợt, dùng **Phiên mới** để mỗi phiên dùng cùng thiết lập. Sơ đồ ghi `prompt_version` ở bước phân tích và sinh, cùng `model`, `api` và `reasoning_effort` của lời gọi Responses. Route thật chọn cấu hình mặc định. Pipeline vẫn dùng embedding, kho tài liệu và điều kiện `audience=public` hiện hành.

`evals/run_generation_eval.py` tách `--prompt-version` (phân tích) và `--answer-prompt-version baseline|v1` (sinh). Khi dùng Luna, chỉ định `--model gpt-6-luna --reasoning-effort low` để gọi Responses API với cùng mức suy luận ở hai bước. Giữ nguyên model, mức suy luận và danh sách ID giữa hai lượt eval. Chế độ `--modes oracle` chọn chunk chuẩn đã gắn trong bộ câu hỏi để so bước sinh.

## Test

```powershell
# từ backend/
.\venv\Scripts\python.exe -m pytest tests\chatbot tests\api
# từ widget-backend/
npm test
```

Routing eval có thể dùng tạm provider OpenAI-compatible `100milionseek.top` mà không
đụng provider production hoặc embedding:

```powershell
.\venv\Scripts\python.exe evals\run_retrieval_eval.py `
  --cases evals\retrieval_cases\routing_intent.yaml --mode routing `
  --analysis-provider 100milionseek `
  --analysis-model deepseek-v4.1-flash-free `
  --analysis-timeout-s 120 --repeat 1 --split test
```

Yêu cầu `HMS_API_KEY`; provider này chỉ được phép trong `--mode routing`.

Test riêng của luồng trong `tests/chatbot/`: `test_security_*`, `test_context_pipeline`,
`test_retrieval*`, `test_analysis_contract`, `test_orchestration_*`, `test_answer_composer`,
`test_clarification`, `test_normalize_input`, `test_product_catalog`, `test_registry_snapshot`.
Chưa có eval cho luồng này.

## Log runtime

- `chat_history`: `status`, `normalized_query`, `conversation_state`, `retrieval_snapshot`
  (`retrieval_status`, task, chunk).
- Span `stage.*`, `retrieval.search`, `embedding`, `db.match_doc_chunks`, `llm.stream_chat`
  trong trace của lượt.

## Ranh giới với luồng khác

- crm-agent chạy `RetrievalPipeline` trên RunState con (thêm `CatalogLookupStage`, không
  compose); đổi pipeline thì chạy cả test agent.
- `doc_chunks_v2` do [doc-ingest](../doc-ingest/README.md) nạp (`chunking_loader/load_ingest_run.py`);
  migration schema là thay đổi của luồng này. Bảng cũ `doc_chunks` không còn được chat dùng
  từ 2026-11-19.
- Eval `evals/run_retrieval_eval.py` dùng cùng `DocChunkV2Repository` và
  `registry.extend_technical_coverage` với production, nhưng `approved_only=False`.
- Registry model `extraction/registry.py` dùng chung với crm-agent; bản chép ở
  `doc_ingest/profiles/registry_snapshot.json` được test kiểm khớp.
