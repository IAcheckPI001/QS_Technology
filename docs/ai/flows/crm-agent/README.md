# Luồng crm-agent: agent gọi tool trên kênh CRM
[CRM DEV theo user_id](../../reports/crm_widget_embed.md) tách service key, schema và phiên khỏi demo. Không dùng token để xác minh ID. CRM DEV bổ sung CRM_DEV_EXTRA_AGENT_IDS. Chỉ đưa yêu cầu có token sang Agent, CRM quyết định quyền dữ liệu. Công cụ báo cáo là crm_schema và crm_query. [P0.6–7](../../reports/2026-12-18-comparison-lab/README.md) Khi bật RETRIEVAL_COMPARISON_FOCUS_ENABLED, product_docs_ask yêu cầu 5 tiêu chí chính cho tổng quan, thu hẹp theo tiêu chí khi hỏi chi tiết. Trường verified của AnswerComposer được bỏ trước bước kiểm DocsSource, vẫn giữ khóa duyệt trên hit. [P0.8 lab](../../reports/2026-12-18-p08-lab/README.md) CRM_REVIEW_EVIDENCE_LAB mặc định tắt. product_docs_ask dùng nhóm khóa so sánh có kiểm tra câu gốc. Hướng dẫn giữ bảng, ghép đúng I/O với giao tiếp và yêu cầu bằng chứng riêng cho điều kiện kết hợp. [P0.9 lab](../../reports/2026-12-18-p09-lab/README.md) CRM_COMPARISON_CONTEXT_LAB mặc định tắt, cần đủ cờ P0.8. product_docs_ask đối chiếu nguồn đã hiện trước khi bổ sung cảm ứng và tách bằng chứng riêng khỏi kết luận dùng chung trong bảng.
[Trạng thái](STATE.md) · [Nhật ký](LOG.md) · [Trước 2026-11-11](LOG-archive-2026-11-11.md). Phương án A đã gỡ (D-010).

## Phạm vi

`POST /chat/crm` thử nghiệm dùng `product_docs_ask` hoặc tool dữ liệu CRM. Xem [chat-platform](../chat-platform/README.md).
Với `qs_crm_widget` (D-018), chỉ tài khoản chỉ định có token qua BFF và runner đang bật dùng agent.
Nhân viên khác tra public cùng kiến thức CRM đúng quyền. Tool ghi dấu nguồn sau giới hạn token.
Lượt có dữ liệu nghiệp vụ CRM không xuất bản. Xem [D-019](../learning/README.md).

## Điểm vào

| Loại | Vị trí | Ghi chú |
|---|---|---|
| Route | `POST /chat/crm` (`chatbot/routers/chat.py`) | Rẽ sang agent trong `ChatbotService` khi kênh CRM và có `agent_runner` |
| Startup | `agent/setup.py` `build_agent_runner` (gọi từ `main.py`) | Chỉ khi `CRM_CHAT_FLOW=agent` và có OpenAI; thiếu capability/schema sai → dừng khởi động (`ToolConfigurationError`) |
| Eval tay | `backend/evals/run_crm_agent_eval.py`, `check_crm_query_tool.py`, `compare_agent_models.py` | Cần OpenAI, CRM thật, `CRM_EVAL_ACCESS_TOKEN`; không chạy trong CI |
| Script | `backend/scripts/build_crm_schema_index.py` | Sinh `reporting/raw/schema_index.py` từ `docs/ai/tool_instruction/database-structure.sql` |

## Pipeline

```text
ChatbotService (session/lease → security → context → prune: chat-platform)
 └─ AgentRunner.run (agent/runner.py)
     ├─ chờ slot (AGENT_MAX_CONCURRENT_RUNS), Deadline(AGENT_TURN_TIMEOUT_S)
     ├─ lặp ≤ AGENT_MAX_STEPS: provider.chat_complete_tools(tool_choice="auto"), hết giờ/429/5xx thử lại 1 lần
     │    ├─ ToolRegistry.invoke → tool (song song ≤ AGENT_PARALLEL_TOOLS khi read_only + concurrency_safe)
     │    └─ message tool kèm turn_budget; dừng sớm theo ToolSpec.progress; lỗi repairable_errors mà LLM trả lời ngay → bắt sửa 1 lần
     ├─ bước cuối tool_choice="none" (hết bước/lượt tool/giờ, dừng sớm: kèm khung đã xác minh / chưa lấy được / hỏi lại; rỗng lần đầu)
     └─ bỏ [S#] không thuộc nguồn đã gửi → một SSE delta → xác nhận commit completed → SSE done
```

| Vùng | File | Vai trò |
|---|---|---|
| Runner | `agent/runner.py`, `deadline.py`, `prompts.py`, `setup.py` | Vòng lặp tool-calling, giới hạn, deadline, prompt chung; `plan()` để trống |
| Tool contract | `tools/base.py`, `registry.py`, `schema.py` | `ToolSpec`, `ToolOutcome`, `ToolRejected`; chuẩn hóa JSON Schema duy nhất ở `to_provider_schema` |
| Tool tài liệu | `tools/product_docs.py`, `stages/catalog_lookup_stage.py`, `extraction/product_catalog.py` | Chạy `RetrievalPipeline` của website-qa trên RunState con + tìm model theo bảng capabilities |
| Truy vấn CRM | `tools/crm_schema.py`, `crm_query.py`, `crm_common.py` (credential, query song song), `reporting/raw/` (`compile`, `policy`, `values`, `render`, `schema`, `schema_index`, `hints`, `audit`), `reporting/dates.py`, `schemas/system/raw_query.py` | LLM tự dựng query trên mọi bảng Reporting API |
| CRM client | `providers/crm_api.py` | `CrmReportClient` (`POST /api/v1/reports/query`, `GET /api/v1/reports/tables/{t}`, `GET /api/v1/reports/datasets`) |
| Provider | `providers/base.py`, `openai.py` | `ToolCallingProvider` + `LLMCapabilities` |

## Tool

| Tool | Bật khi | Việc | Trần mỗi lượt |
|---|---|---|---|
| `product_docs_ask` | luôn | Tra tài liệu: clarification → analysis → `CatalogLookupStage` → execution, không compose. Agent trình bày từng phần so sánh bằng bảng Markdown, giữ [S#] ngay cạnh từng giá trị. Status `answered`, `matched`, `no_match`, `needs_clarification`, `no_docs`, `handoff`, `out_of_scope`, `failed` | theo spec |
| `crm_schema` | `CRM_REPORT_ENABLED` | Mô tả bảng và cột của CRM, quan hệ (kèm 1-1, tuỳ chọn), bảng con, nghĩa của `deleted_at`, giá trị hợp lệ, `known_values` (giá trị thật của bảng tra cứu) của 1–4 bảng; cột bị chặn không trả về | 2 |
| `crm_query` | như trên | `RawQuery`: `mode=list` (`select`) hoặc `aggregate` (`dimensions`/`metrics`), `filters` ≤ 20 (AND), `date_range` (preset tương đối, `month`/`year` do code tính, `custom`; giờ Việt Nam), `order_by`, `limit` ≤ 100, `offset` ≤ 1000, `include_inactive` (bỏ filter mặc định). Giá trị filter được kiểm theo kiểu cột (`reporting/raw/values.py`). Filter mặc định theo dataset (`hints.DEFAULT_FILTERS`: `user_roles` chỉ tài khoản còn dùng, `customers` không tính khách spam) được thêm khi LLM không tự lọc cột đó, ghi "(mặc định: …)" trong `applied.filters`. Danh sách chạy thêm query `count` song song để có `total`. Output: chọn cả `<tiền tố>first_name` và `<tiền tố>last_name` thì có thêm `<tiền tố>full_name` = "last_name first_name" ngay sau cặp đó, trừ khi đã chọn cột cùng tên (LC-18, `with_full_names`); `has_more` thì có `pages_left`, `crm_queries_left`, và `paging_hint` khi số trang còn lại vượt số lần gửi CRM còn lại (LC-19, `with_paging`; khoá rỗng không gửi LLM) | 6 lần thử, trong đó 4 lần tới CRM |

Tên bảng (`crm_schema.tables`, `crm_query.dataset`) kiểm trong code theo `QUERYABLE_TABLES`, không là enum trong JSON schema; tên lạ trả `tool_invalid_args` kèm gợi ý. Trần `crm_query` (2026-11-12): runner áp 6 lần thử; `run()` từ chối lần gửi CRM thứ 5 bằng `tool_call_limit`; lần bị compile chặn không tốn lượt CRM. Call bị `tool_call_limit` không trừ trần chung `AGENT_MAX_TOOL_CALLS`.

Sau khi cắt, `returned` và `next_offset` tính theo số dòng model thấy. Runner chỉ dùng phần đã gửi cho progress, facts và bằng chứng. Xem [phân trang, trần và schema rút gọn](../../reports/chat_p0_2026-12-14.md). Với P0-02.1/2, `reporting/raw/paging.py` kiểm phiên, chữ ký, TTL và truy vấn. `table.py` dựng bảng từ kết quả duy nhất đã gửi, ký bảng trong lịch sử rồi mới cấp offset. Câu hỏi vị trí rõ ràng đọc lại đúng bảng trước khi gọi model. [Cách kiểm 36 lượt](../../reports/crm_pages_p0_2026-12-14.md).

`ToolSpec.progress` (Đợt 1 gói C): `product_docs_ask` `needs_clarification`/`no_docs` → `ambiguous`/`empty`; `crm_query` 0 dòng → `empty`, tra `user_profiles` theo tên (`contains`) ra > 1 người còn hoạt động → `ambiguous`. `final_reason`: `ambiguous`; `plateau` (một tool rỗng/lỗi 2 bước liên tiếp); `budget` (nửa `AGENT_MAX_TOOL_CALLS` chưa có kết quả `ok`, hoặc token vào của vòng lặp > `AGENT_TURN_INPUT_BUDGET`); `limit`; `answered`; `no_answer`. LC-9 (2026-11-28): khi sắp `plateau` mà lỗi vừa rồi là lỗi argument sửa được (`ToolSpec.repairable_errors`), runner cho thêm đúng một lần sửa (`tool_choice=required` + `REPAIR_NOTE`, root span `repair_at=plateau`), dùng chung cờ với ép sửa sau câu trả lời bỏ qua lỗi (mỗi lượt tối đa một lần) và chỉ khi còn bước (`step < max_steps - 1`), token và thời gian. Bước chốt của `limit`/`plateau`/`budget` có luật "chỉ dùng kết quả áp đủ điều kiện câu hỏi (`applied`)". Hỏi lại (LC-20 A + C, 2026-12-04): output `ambiguous` để lại `ToolMemory.choice` (`PendingChoice`: `kind` model/person, `source_tool`, ≤ 6 `options` gồm `n`, `label`, `key`): `product_docs_ask` lấy `clarification.candidates` (tên hiển thị, mã model), `crm_query` lấy người còn hoạt động (họ tên, username hoặc user_id). Lượt kết thúc `ambiguous` thì `merge_facts` ghi `facts.pending_choice` (chỉ sống một lượt; hỏi lại đúng tập lựa chọn cũ thì `attempts` + 1); `<session_state>` liệt kê lựa chọn và luật "khớp số/tên/mã → gọi lại tool với mã; không khớp → câu hỏi mới". Lượt lại `ambiguous` với đúng tập lựa chọn đã hỏi `MAX_CHOICE_ASKS` (2) lần thì runner chèn `CLARIFY_LIMIT_NOTE` sau chỉ dẫn bước chốt: không hỏi nữa, liệt kê lựa chọn kèm mã. Nút chọn (D-017, 2026-12-04, sau `CHAT_CHOICE_EVENTS_ENABLED`, mặc định tắt; hàm thuần ở `clarification/choice.py`): lựa chọn mới ghi `asked_history_id` = `history_id` của lượt. Lượt kết thúc `ambiguous` mà câu trả lời chứa nhãn hoặc mã của ≥ 2 phương án (`choice_matches_answer`) thì service phát event SSE `choice` (`source: crm_agent`) và lưu `snapshot["choice"]`; không đạt thì không phát (`choice_suppressed`). Lượt sau có `message.choice_ref` khớp lựa chọn đang chờ (cùng `choice_id`, `key` có trong `options`, cùng chủ facts) thì `state.chosen_option` được đặt: `<session_state>` in "đã bấm chọn phương án N … (mã K)" thay danh sách, runner bỏ `CLARIFY_LIMIT_NOTE`, `merge_facts(chosen=True)` không cộng dồn `attempts`. LLM vẫn tự gọi tool với mã đó (không gọi tool từ code). Ref sai thì lượt đi đường văn bản như trên.

Phương án C (D-005) dùng `CRM_QUERY_DESCRIPTION` và `reporting/raw/hints.py` (D-010).

## Contract

- Route, SSE, mã lỗi stream (`agent_error`): [api_guidelines.md](../../api_guidelines.md)
  mục "`POST /chat/website` và `POST /chat/crm`" và "Response và SSE contract".
- Snapshot và trace của lượt agent (`agent_steps`, `final_reason`, `tool_errors`): api_guidelines.md mục
  "Support chat history". Mã lỗi trả lại LLM (không lộ ra client):

| Nhóm | Mã |
|---|---|
| Registry, runner | `tool_not_found`, `tool_not_allowed`, `tool_invalid_args`, `tool_timeout`, `tool_failed`, `tool_invalid_output`, `tool_output_too_large`, `tool_budget_exhausted`, `tool_call_limit` |
| Agent (→ SSE `agent_error`) | `agent_context_missing`, `agent_timeout`, `agent_empty_answer` |
| Nghiệp vụ tool | `model_not_evidenced`, `crm_user_missing` |
| CRM (`providers/crm_api.py`) | `crm_auth_failed` (401), `crm_forbidden` (403), `crm_query_invalid` (400 của query do LLM dựng, LLM sửa và gọi lại), `crm_report_contract_error` (400 của query do code dựng, vd `known_values`: lỗi phía dịch vụ AI), `crm_unavailable`, `crm_identifier_unverified` (P4, chỉ `enforce`: định danh trong filter không có nguồn hoặc sai loại; sửa được) |

## Bất biến của luồng

- Runner trung lập với tool: luật chung ở `agent/prompts.py`, luật riêng ở `ToolSpec.guide`,
  chỉ ghép guide của tool principal được dùng. Danh sách tool đi qua tham số `tools`.
- Thêm tool: input `extra="forbid"`, output kế thừa `ToolOutput` (tự cắt bằng `to_llm`),
  khai báo `read_only`/`concurrency_safe`/`deduplicate`/`max_calls_per_turn`/`required_scope`,
  đăng ký ở `agent/setup.py`. Tool gọi CRM chỉ qua `providers/crm_api.py`.
- `conversation_state.facts` (gói A, L2): chỉ code ghi qua `ToolSpec.remember` (id, mã, username, nhãn ≤ 80 ký tự từ cột cho phép; không số liệu, SĐT, email khách, nội dung); `merge_facts` ở `clarification/state_update.py`; prompt `<session_state>` ≤ 500 token (lựa chọn đang chờ `pending_choice` luôn được in); giữ tối đa 5 lần tra, in 2 lần gần nhất. (LC-10 ghi `shape` của query vào lookup đã thử và gỡ ngày 2026-11-28 vì làm câu 1.3 bỏ tool, xem LOG.)
- Mỗi `tool_call_id` có đúng một `ToolOutcome`; `CancelledError` không bao giờ bị bắt; tầng
  agent không tạo task chạy ngầm.
- Backend kiểm soát dữ liệu: model trong câu hỏi agent phải có bằng chứng (tin nhắn, history,
  ngữ cảnh model của phiên, `discovered_models`, hoặc nguồn qua `based_on_sources`).
- `crm_query`: query sai kiểu không tới CRM (CRM vẫn chạy và trả 0 dòng). `compile_raw` kiểm giá
  trị filter theo kiểu cột cuối của đường dẫn (schema sống trong cache trước, index tĩnh sau):
  - uuid chỉ nhận UUID, không `contains`;
  - số và bool được chuẩn hoá;
  - giá trị CHECK/ENUM so không phân biệt hoa thường;
  - cột ngày chỉ lọc qua `date_range`, trừ `is_null`/`not_null` và `contains "YYYY-MM"` trên cột ngày thứ hai;
  - `is_null`/`not_null` bỏ qua `value` (kể cả `""`);
  - `order_by` theo cột chưa chọn ở mode list được thêm vào `select`.
- `crm_query`, luật ngày trong `compile_raw` (mọi model, 2026-11-12): năm câu hỏi không nêu (`dates.stated_years`) bị bỏ, dùng kỳ gần nhất; kỳ đặt trong filters (gồm `<cột>_month eq "N"`) chuyển thành `date_range`; filter lặp đúng kỳ của `date_range` bị bỏ; có kỳ thì bỏ filter trong `hints.DROP_WITH_DATE_RANGE` (`support_assignments.is_current`). Đường dẫn dùng tên bảng thay khoá ngoại bị chặn kèm gợi ý khoá ngoại.
- `crm_query`: mọi đường dẫn qua `policy.check_path`; bảng/cột bị chặn
  (`reporting/raw/policy.py`: khóa, token, cấu hình hệ thống, khóa kích hoạt máy) không bao
  giờ tới CRM. CRM kiểm quyền và phạm vi dữ liệu theo token; dịch vụ AI không lọc thêm.
- `crm_access_token` là `SecretStr`, không log, không lưu; không có token thì Bearer là
  `acting_user_id` (bị log và lưu, nên không được là bí mật).
- Dữ liệu nghiệp vụ CRM (kể cả liên hệ khách hàng) đi tới nhà cung cấp LLM và có thể nằm
  trong câu trả lời lưu ở `chat_history` (D-005).

## Cấu hình

| Biến | Mặc định | Tác dụng |
|---|---|---|
| `CRM_CHAT_FLOW` | `agent` | `pipeline`: CRM chạy luồng website-qa (rollback) |
| `CRM_REPORT_ENABLED` | `false` | Bật `crm_schema` + `crm_query`; bắt buộc `CRM_API_BASE_URL`, múi giờ IANA. `CRM_TOOLS`, `CRM_REPORT_MAX_ITEMS` đã bỏ (D-010), còn sót thì bị bỏ qua |
| `CRM_SCHEMA_CACHE_S` | 600 | Cache schema sống của bảng CRM (dùng chung giữa người dùng) |
| `CRM_PAGINATION_GUARD` / `CRM_PAGINATION_TTL_S` | `off` / `600` | `log` chỉ ghi dấu kiểm tra. `enforce` xác minh offset, thời hạn tính từ trang đầu. Chỉ cấp trang tiếp khi có bảng do backend dựng |
| `CRM_DETERMINISTIC_TABLES` | `false` | Bật cùng `enforce` cho danh sách đơn và câu hỏi vị trí. Không có bằng chứng thì không cấp offset |
| `CRM_DEEP_LINKS_ENABLED` | `false` | Link mở trang CRM (`reporting/raw/links.py`). Guide cho LLM viết `[nhãn](crm:<bảng>/<id>)`; `compose_answer` đổi thành đường dẫn tương đối theo bảng `ROUTES` khi id có bằng chứng P4 đúng loại, tối đa 20 link. Link không đạt chỉ giữ nhãn; URL tuyệt đối tới domain công ty bị bỏ link. Bảng backend dựng: ô mã/tên thành link khi query chọn `id` (bảng không hiện cột id). Tắt cờ: link `crm:` chỉ giữ nhãn. Trace root `crm_links`, `crm_links_dropped` |
| `CRM_WEB_BASE_URL` | rỗng | Origin ERP ghép trước link (DEV: `https://erp.qstcnc.com`). Link `origin + mẫu route + UUID` đi qua lại hậu kiểm được giữ (bảng đọc lại từ history); URL khác tới domain công ty vẫn bị bỏ link |
| `CRM_IDENTIFIER_GUARD` | `log` | P4 (2026-11-28): kiểm filter `eq`/`in` trên cột uuid và `username` của `crm_query` (`reporting/raw/provenance.py`). Giá trị phải có nguồn ở trường định danh có cấu trúc của output `crm_query` trong lượt, `facts`, hoặc UUID/username người dùng gõ trong tin nhắn của lượt này, và loại nguồn (bảng mà id trỏ tới) phải khớp loại của cột đích (`support_cases.id` không dùng cho `customers.id`; `user_profiles.user_id` dùng được cho cột trỏ `auth_users`); loại chưa biết chỉ cần có nguồn. `off` = không kiểm; `log` = ghi `identifier_check` (cột, vị trí, lý do; không giá trị) vào audit và `crm_identifier_violations` vào root span, không chặn; `enforce` = chặn bằng `crm_identifier_unverified`. Chưa đặt `enforce` mặc định (Toma, 2026-11-28); `ToolSpec.final_note` nhắc LLM "chưa xác định được, không diễn giải thành không có dữ liệu" nếu còn query bị chặn chưa tra lại |
| `CRM_QUERY_AUDIT_LOG` | `false` | Audit `crm_query` có giá trị filter và body gửi CRM (có thể là PII) vào logger `app.crm_query.audit` và file JSONL `CRM_QUERY_AUDIT_FILE` (mặc định `data/crm_audit/query_audit.jsonl` từ gốc repo, rỗng = chỉ console; `data/` chưa trong `.gitignore`); chỉ bật có thời hạn |
| `CRM_API_TIMEOUT_S`, `CRM_REPORT_TIMEZONE`; `AGENT_MAX_STEPS`, `AGENT_MAX_TOOL_CALLS` | 10, `Asia/Ho_Chi_Minh`; 6, 8 | |
| `AGENT_TURN_INPUT_BUDGET` | 40000 | Trần token vào cộng dồn của các bước LLM trong vòng lặp; vượt thì dừng, `final_reason=budget`. 0 = tắt. 15k cũ quá thấp: lượt CRM 3 bước ~20k (LC-7) |
| `AGENT_OPENAI_API`, `AGENT_MODEL`, `AGENT_REASONING_EFFORT`, `AGENT_MAX_COMPLETION_TOKENS` | `chat_completions`, rỗng (= `OPENAI_MODEL`), rỗng, 1200 | Cấu hình riêng cho vòng lặp agent. Chat Completions của Luna chỉ hỗ trợ `none` khi gọi tool. Để thử trên CRM dev, đặt `responses`, `gpt-6-luna`, `low`, `4000`. Responses gửi `store=false`; provider nối reasoning đã mã hóa và output của tool theo `call_id` trong mỗi lượt. Trần đầu ra bao gồm token suy luận |
| `AGENT_PROVIDER`, `ANTHROPIC_API_KEY` | `openai`, rỗng | `anthropic`: vòng lặp agent gọi Claude qua `providers/anthropic.py` (`AGENT_MODEL` là id model Claude, bắt buộc; thiếu key hoặc model thì dừng khởi động). Chỉ vòng lặp agent đổi; stage phân tích của `product_docs_ask` và website vẫn `OPENAI_MODEL`. `AGENT_REASONING_EFFORT` thành `output_config.effort` (`none`/`minimal` → `low`), thinking `adaptive`; `AGENT_MAX_COMPLETION_TOKENS` nên từ 4000. `required` thành `auto`. Model Claude đời 4.6 trở lên; giá trong `core/pricing.py` |
| `AGENT_TURN_TIMEOUT_S`, `AGENT_LLM_TIMEOUT_S`, `AGENT_TOOL_TIMEOUT_S`, `AGENT_FINAL_RESERVE_S` | 60, 20, 20, 10 | Mọi timeout lấy từ deadline chung |
| `AGENT_TOOL_OUTPUT_TOKENS`, `AGENT_PARALLEL_TOOLS`, `AGENT_MAX_CONCURRENT_RUNS` | 3000, 3, 8 | |
| `AGENT_HISTORY_TURNS`, `CONTEXT_HISTORY_TURNS` | 3, 10 | Lượt (hỏi + đáp) agent đưa vào prompt; lượt ContextLoader đọc từ DB (chung website). `AGENT_HISTORY_MESSAGES` đã bỏ khỏi config (2026-11-27; `.env` cũ còn biến này vẫn chạy) |

## Test và eval

Từ thư mục `backend`:

```powershell
.\venv\Scripts\python.exe -m pytest tests\chatbot
```

Test riêng của luồng: `test_agent_*`, `test_crm_*` (gồm `test_crm_query_tool.py`, `test_crm_render.py`),
`test_report_dates.py`, `test_tool_*`, `test_product_docs_tool.py`, `test_catalog_lookup_tool.py`;
fake ở `agent_fakes.py`, `crm_fakes.py`. Eval tay trên CRM dev (cần `$env:CRM_EVAL_ACCESS_TOKEN`):

```powershell
.\venv\Scripts\python.exe evals\run_crm_agent_eval.py [case_id ...]
.\venv\Scripts\python.exe evals\check_crm_query_tool.py
.\venv\Scripts\python.exe -X utf8 evals\compare_agent_models.py --models gpt-6-luna --tool-api responses --efforts low medium --runs 3
```

Chạy lại `check_crm_query_tool.py` mỗi khi cập nhật dump schema CRM; lệch thì chạy lại
`scripts\build_crm_schema_index.py`. Bảng trong `NOT_EXPOSED_TABLES`/`UNRELEASED_TABLES` không
tính là lệch.

## Log runtime

- Dòng log `agent llm step=…`, `agent tool step=…`,
  `crm_query done attempt=… outcome=… dataset=… returned=… ignored=…`.
- Span `agent.run`, `llm.chat_tools`, `tool.<name>` (có `error_detail` đã che giá trị) trong
  trace của lượt; lưu `public.chat_traces` khi `CHAT_TRACE_PERSIST=true`. `llm.chat_tools` ghi `reasoning_tokens` nếu nhà cung cấp trả số đo. `tool.<name>` có `output_tokens`, `truncated` (và `output_too_large`) của message gửi lại LLM, ghi bổ sung sau bước vì message cần ngân sách còn lại (`_trace_tool_message`).

### Giám sát query LLM dựng (`crm_query`)

`build_agent_runner()` chỉ đăng ký tool lúc startup. Query được dựng trong từng lượt:
1. `AgentRunner._complete`: LLM trả `arguments_raw`.
2. `ToolRegistry.invoke`: validate thành `RawQuery`.
3. `compile_raw`: bỏ field thừa, đổi preset ngày, chặn đường dẫn.
4. CRM `POST /reports/query`.

Có hai tầng giám sát:

- **Metadata, luôn bật** (span `tool.crm_query`, log thường, không có giá trị):
  - `attempt`: lần gọi thứ mấy trong lượt;
  - `dataset`, `mode`, cột, `filters` (dạng `cột op`), `filter_value_counts`;
  - `date_from`/`date_to` đã đổi ra ngày;
  - `ignored`;
  - `outcome` ∈ `ok`, `empty` (0 dòng), `invalid_args`, `rejected` (bị compile/policy chặn), `crm_invalid` (CRM 400), `crm_error`.

  Root span có `crm_query_attempts`, `crm_query_outcomes`. Muốn tìm lượt phải sửa query hoặc ra rỗng thì lọc `chat_traces` theo hai trường này.

  Span `tool.crm_schema` có `tables`, `cache_hits`; `tool.crm_query` có `path_schemas` khi tải schema sống dọc đường dẫn vì index tĩnh thiếu khoá ngoại (SCH-1, tối đa 6 bảng, biên dịch lại một lần).
- **Audit, sau `CRM_QUERY_AUDIT_LOG`** (`reporting/raw/audit.py`): mỗi lần gọi `crm_query` sinh một dòng JSON `QueryAuditRecord` vào logger `app.crm_query.audit`.
  - Các trường: `trace_id`, `request_id`, `tool_call_id`, `attempt`, `phase` (`invalid_args`/`rejected`/`sent`), `outcome`, `arguments` (hoặc `arguments_raw` khi không validate được), `body`/`count_body` gửi CRM, `ignored`, khoảng ngày, lỗi, `returned`/`total`, `latency_ms`.
  - Không ghi `rows`, câu hỏi hay câu trả lời. Câu hỏi tra theo `request_id` trong `chat_history`.
  - Argument không validate được ghi qua hook `ToolSpec.on_invalid_args`.
- `crm_schema` trả cho mỗi bảng (`TableDescription`):
  - `description`: mô tả bảng của CRM, lấy từ `GET /reports/datasets` (cache cùng TTL; lỗi thì bỏ trống, không làm hỏng tool).
  - `columns`: `tên:kiểu[=giá trị hợp lệ] — mô tả của CRM` (bỏ mô tả của `id`, `created_at`, `updated_at`; cắt 300 ký tự).
  - `relations`: `fk->bảng`, thêm `(1-1)` khi CRM báo `one_to_one`, `(có thể trống)` khi khoá ngoại `nullable` (join giữ dòng con, cột của cha trống).
  - `referenced_by`: các bảng con trỏ tới bảng này (theo `referenced_by` của CRM, thiếu thì theo index tĩnh), tối đa 12. Join chỉ đi từ con lên cha, nên ví dụ họ tên nằm ở `user_profiles` thì phải lấy `user_profiles` làm dataset.
  - `deleted_at`: theo `deleted_at_meaning` của CRM. `deleted`: CRM tự loại dòng xoá mềm, kể cả dòng con qua khoá ngoại bắt buộc. `ended` (`product_ownerships`, `product_agents`, `product_user_access`): lúc kết thúc, CRM không lọc.
  - `person_filter`: có khi bảng có cột trỏ tới `auth_users`; cột có khoá ngoại: lọc theo username hoặc tên người (tra `user_profiles` trước); cột trong `hints.PERSON_COLUMNS_WITHOUT_FK` (11 cột, không khoá ngoại): không dùng `.username`, tra `user_id` rồi lọc `eq` UUID.
  - `known_values`: đường dẫn cột → giá trị thật hiện có của bảng tra cứu do admin tạo (`hints.LOOKUP_TABLES`: `roles` hệ thống, `customer_statuses`, `customer_status_groups`, `customer_groups`, `business_fields`), dạng `giá_trị = nhãn`, tối đa 60. Có cho chính bảng đó và cho khoá ngoại trỏ tới nó (vd `user_roles`: `role_id.code`). Lấy bằng `POST /reports/query` theo token người dùng, cache cùng TTL; lỗi (vd 403) thì báo "không lấy được danh sách", không cache.
- Định nghĩa nghiệp vụ "nhân viên <vai trò>" (Toma 2026-11-12): người được gán vai trò đó qua `user_roles` (nhân viên sales = vai trò code `sales`; admin có quyền sales nhưng không tính), đếm `count_distinct:user_id`, chỉ tài khoản còn dùng trừ khi hỏi kể cả người đã nghỉ (`include_inactive`).
- Định nghĩa "khách hàng" (Toma 2026-11-12): không tính khách `spam` (filter mặc định), khách `lost` vẫn tính; khách đã xoá và đã gộp do dataset `customers` của CRM tự loại.
- Guide `crm_query` viết cho `AGENT_MODEL=gpt-4.1-mini` (2026-11-12, khoảng 1.35k token): giữ định tuyến bảng, luật CRM model không tự biết (dấu tiếng Việt, ranh giới UTC, xoá mềm, cột ẩn) và cách trả lời; luật đã ép trong code (năm, kỳ trong filters, filter mặc định, `is_current`) không lặp lại trong guide.
- Bảng không dùng (`reporting/raw/policy.py`): `BLOCKED_TABLES` (khoá/bí mật), `NOT_EXPOSED_TABLES` (`sales_users`, `user_types`: CRM không còn trả), `UNRELEASED_TABLES` (8 bảng module CRM chưa triển khai). Quan hệ trỏ tới các bảng này bị ẩn và join bị chặn.
- Thời gian: CRM lưu UTC. `render_value` (`reporting/records.py`) đổi mọi thời điểm trả về sang `CRM_REPORT_TIMEZONE`; chuỗi không kèm múi giờ coi là UTC, chuỗi chỉ có ngày giữ nguyên. `date_range` gửi ngày lịch Việt Nam nhưng CRM cắt theo ngày UTC (ranh giới 07:00 giờ Việt Nam), nhóm `_day/_month/_year` cũng vậy (chấp nhận tạm, LOG 2026-11-12).
- `evals/run_crm_agent_eval.py` luôn bật audit và in từng lần thử. Case có thể đặt `queries_any`, `final_query_outcome_any`, `query_attempts_max` để chấm query, không chỉ chấm câu trả lời. `date_field`, `no_date_range`, `date_from`/`date_to`, `sent_filters` xét body gửi CRM (sau compile); `filters`, `filter_equals` xét argument LLM dựng. Username nhân viên thật nằm ở biến `CRM_EVAL_STAFF_USERNAME` (chỗ giữ `{staff_username}`), không ghi vào repo. `compare_agent_models.py` đo cùng prompt, ca và giới hạn cho `low`/`medium`, có thêm tỷ lệ đạt bỏ giới hạn gọi, p50/p95, token suy luận và chi phí ước tính trên mỗi ca đạt. Có thể chọn ca với `--cases` và ghi số đo với `--json`.
- `chat_history.retrieval_snapshot`: `agent_steps`, `answered_without_tools`,
  `invalid_citations`. `RunStats` của runner chỉ ở bộ nhớ.

## Ranh giới với luồng khác

- `product_docs_ask` dùng lại `RetrievalPipeline`, `Retriever` của
  [website-qa](../website-qa/README.md); đổi pipeline đó thì chạy cả test agent.
- Đầu lượt và cuối lượt (security, session, lease, ghi history) thuộc chat-platform.
- Registry model `chatbot/extraction/registry.py` dùng chung với website-qa.
- Tài liệu của repo CRM: `docs/ai/tool_instruction/` (chỉ grep, không đọc nguyên file).
