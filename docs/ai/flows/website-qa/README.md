# Luồng website-qa: tra cứu, hỏi đáp trên website

Thiết kế của luồng. Trạng thái hiện tại ở [STATE.md](STATE.md), lịch sử ở [LOG.md](LOG.md).
Mô tả chi tiết từng bước trước 2026-11-11 (vòng làm rõ, đa ngôn ngữ, bảng trách nhiệm
retrieve): [LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md).

## Phạm vi

Khách trên website hỏi qua widget; dịch vụ AI phân tích câu hỏi, tra `doc_chunks_v2` và stream
câu trả lời có trích `[S#]`. Kênh CRM cũng chạy luồng này khi `CRM_CHAT_FLOW=pipeline`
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
     AnalysisStage → QueryAnalyzer (LLM JSON strict; bỏ qua nếu đã resume)
     ExecutionStage → planner → ExecutionScheduler → handlers (không LLM)
        retrieve: Retriever → embedding → match_doc_chunks_v2 (vector + FTS, RRF; chỉ approved nếu
                  RETRIEVAL_APPROVED_ONLY) → mở rộng chunk cha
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
| Retrieval | `retrieval/retriever.py`, `repositories/doc_chunk_v2_repository.py`, `backend/sql/doc_chunks_v2.sql`; dựng ở `main.py` (`build_doc_repository`, `load_technical_coverage`) | Hybrid search có lọc, fallback, gán `S#`; coverage `technical_docs` nạp từ DB lúc khởi động |
| Trả lời | `stages/answer_composer.py`, `prompts/answer.py`, `prompts/direct_responses.py` | Một lần gọi LLM cho câu trả lời cuối; câu cố định cho chitchat/out_of_scope/handoff |
| Handoff | `providers/handoff.py` | Scaffold: `DisabledHandoffProvider` |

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
- Service key chỉ nằm ở widget-backend; trình duyệt không thấy `session_id`.

## Cấu hình

| Biến | Mặc định | Tác dụng |
|---|---|---|
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `EMBEDDING_MODEL` | rỗng, `gpt-4o-mini`, `text-embedding-3-small` | Thiếu key: không có provider, chat trả `provider_not_configured` |
| `OPENAI_REASONING_EFFORT`, `OPENAI_API` | rỗng, `chat_completions` | Effort (`none`…`high`) và API của provider `OPENAI_MODEL`: luồng website, stage phân tích của `product_docs_ask`, agent khi `AGENT_MODEL` trống. Effort chỉ áp cho model suy luận. `gpt-6-luna` với effort khác `none` bắt buộc `OPENAI_API=responses` (sai thì dừng khởi động). Quản lý luồng → Website ở `baseline` dùng cùng cấu hình này |
| `CONTEXT_TOKEN_BUDGET` | 2048 | Ngân sách Prune |
| `RETRIEVAL_VECTOR_CANDIDATE_K`, `RETRIEVAL_FTS_CANDIDATE_K`, `RETRIEVAL_RRF_K` | 20, 20, 60 | Giá trị khởi đầu, chưa tối ưu |
| `RETRIEVAL_FINAL_CHUNK_TOP_K`, `RETRIEVAL_MAX_CONTEXT_PARENTS`, `RETRIEVAL_MIN_SIMILARITY`, `RETRIEVAL_SPEC_BOOST` | 6, 5, 0,25, 0,005 | |
| `RETRIEVAL_APPROVED_ONLY` | `true` | Chỉ tìm chunk `review_status = approved` (D-009). Dev/staging đặt `false` để thử với chunk `draft`; chưa có chunk approved thì chat không có tài liệu |
| `FLOW_TEST_WEBSITE_ANALYSIS_EFFORT`, `FLOW_TEST_WEBSITE_ANSWER_EFFORT` | `baseline` | Chỉ cho Quản lý luồng → Website khi bật `FLOW_TEST_ENABLED`. `baseline` dùng `OPENAI_MODEL` theo đường hiện có; `none`, `low`, `medium` dùng `gpt-6-luna` qua Responses API. Hai bước chọn độc lập |
| `FLOW_TEST_WEBSITE_ANSWER_PROMPT` | `baseline` | `v1` dùng prompt sinh có chỉ dẫn đối chiếu model, điều kiện và `[S#]`. Prompt phân tích dùng khung mặc định `v2` |
| widget-backend: `CHATBOT_API_KEY`, `ALLOWED_ORIGINS`, `COOKIE_SECURE` | — | Xem `widget-backend/.env.example` |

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
