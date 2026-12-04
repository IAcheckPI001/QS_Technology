# Thiết kế: lựa chọn có cấu trúc khi chatbot hỏi lại (event `choice`, `choice_ref`)

Ngày: 2026-12-04. Trạng thái: **đã duyệt (D-017), G1 + G2 đã làm sau cờ tắt** (2026-12-04);
G3 (bật trên dev) và G4 (CRM frontend) chưa làm. Kế hoạch ở mục 12, các lệch nhỏ khi làm ghi ở
LOG crm-agent.
Luồng chạm: crm-agent, website-qa, chat-platform (SSE, schema inbound), workspace-ui, widget.

## 1. Vấn đề

Khi chưa đủ thông tin, cả hai kênh đều kết thúc lượt bằng một câu hỏi dạng văn bản và chờ
lượt sau. Người dùng phải gõ lại câu trả lời:

| Kênh | Hỏi lại khi nào | Lưu gì | Lượt sau hiểu câu trả lời bằng |
|---|---|---|---|
| website-qa | model mơ hồ (VD "bộ điều khiển A10"), thiếu model | `ConversationState.pending` (`PendingClarification`: `focus`, `question_type` confirm/choose/open, `candidates`, `blocking`) | `match_confirmation`: mã, alias, số thứ tự **1–4**, "ok/đúng" khi chỉ có một ứng viên |
| crm-agent | `final_reason == "ambiguous"`: nhiều người hoặc nhiều model khớp | `facts.pending_choice` (`kind` model/person, `options` n/label/key, `attempts`), LC-20 A + C | LLM tự đối chiếu câu trả lời với `<session_state>` |

Hệ quả:

- Không có nút bấm như chế độ hỏi của Claude/ChatGPT; người dùng phải gõ "số 2" hay mã.
- website chỉ hiểu thứ tự 1–4, trong khi crm-agent có tới 6 phương án.
- crm-agent phụ thuộc LLM đối chiếu; trả lời ngắn như "2" có thể bị hiểu sai.

## 2. Mục tiêu và phạm vi

Làm:

1. Event SSE mới `choice`: server gửi danh sách phương án khi lượt kết thúc để chờ người
   dùng chọn.
2. Trường tùy chọn `message.choice_ref` trong tin nhắn gửi lên: client báo người dùng đã bấm
   phương án nào. Server kiểm tra lại với phương án đã lưu.
3. Widget website và Workspace: hiện nút cho từng phương án, kèm ô "Khác…" để tự nhập.
4. Lưu phương án vào lượt để khi mở lại hội thoại vẫn thấy.

Không làm:

- Tạm dừng thật sự vòng lặp agent rồi chạy tiếp (giữ cơ chế hiện tại: kết thúc lượt, rồi nối
  lại ở lượt sau).
- Chọn nhiều phương án, form nhập liệu.
- Đổi cách LLM quyết định khi nào hỏi lại.

## 3. Event SSE `choice`

### Thứ tự event

`delta`… → `sources` (nếu có) → **`choice`** (nếu có) → `done`.

- Chỉ gửi khi lượt thành công. Lượt lỗi thì không gửi.
- Gửi sau toàn bộ `delta`, nên câu hỏi dạng văn bản vẫn đầy đủ. Client cũ bỏ qua event lạ
  (`streamSse` trong `src/services/chatbot.service.js` và `pipeSse` của widget-backend).
  Vì vậy thay đổi này tương thích ngược.
- Cách gửi giống `sources`: `sse.py` đọc `getattr(service, "turn_choice", None)` sau vòng
  delta. Router chỉ chuyển dữ liệu (TR-01); service dựng `turn_choice` từ state của lượt.

### Payload

```json
{
  "choice_id": "3f2c…",                 // = history_id của lượt đang hỏi (xem Q1)
  "kind": "model",                      // model | person
  "source": "crm_agent",                // crm_agent | website_qa
  "question_type": "choose",            // confirm | choose
  "options": [
    {"n": 1, "label": "A10 Pro (A10P)", "key": "A10P"},
    {"n": 2, "label": "A10 Lite (A10L)", "key": "A10L"}
  ],
  "allow_free_text": true
}
```

Schema Pydantic `ChoiceOut` (OutboundModel, `extra="forbid"`):

- `options`: 1–6 phần tử (`MAX_CHOICE_OPTIONS`).
- `label` ≤ 120 ký tự; `key` ≤ 128 ký tự.
- `allow_free_text` luôn `true` ở phiên bản này.

### Khi nào có `choice`

| Nguồn | Điều kiện | Nhãn và khóa |
|---|---|---|
| crm-agent | `final_reason == "ambiguous"` và `turn_choice(memory)` có phương án (đã có từ LC-20) | `ChoiceOption.label` / `key`: username, user_id hoặc mã model |
| website-qa | lượt tạo `PendingClarification` có `question_type` là `confirm` hoặc `choose` | nhãn = mã ứng viên (có thể kèm tên hiển thị từ registry), khóa = mã |

- `question_type == "open"` (không có ứng viên) thì không gửi `choice`; người dùng gõ như cũ.
- `confirm` (một ứng viên) gửi một nút. Câu hỏi văn bản đã có, ô "Khác…" thay cho "Không phải".
- Pending không chặn (`blocking=False`), tức câu hỏi model ở cuối câu trả lời chung: xem Q3.

## 4. Trường gửi lên `message.choice_ref`

```json
{"session_id": "…", "message": {"text": "A10 Pro (A10P)", "choice_ref": {"choice_id": "3f2c…", "key": "A10P"}}}
```

- Thêm vào `ChatMessageIn` (dùng chung cho `WebsiteChatIn` và `CRMChatIn`):
  `choice_ref: ChoiceRef | None = None`, với `ChoiceRef{choice_id: UUID, key: str(1..128)}`.
  `InboundModel` là `extra="ignore"`. Hệ quả:
  - Server cũ nhận `choice_ref` sẽ bỏ qua, không trả 422.
  - Client chỉ gửi `choice_ref` sau khi nhận được `choice`, và `choice` chỉ có khi server mới
    bật cờ. Thứ tự deploy vì thế an toàn.
- `text` vẫn bắt buộc. Client gửi đúng nhãn đã bấm, để lịch sử, prompt và các client không
  hiểu `choice_ref` vẫn đọc được.
- Truyền xuống `MessageUser.choice_ref` (SystemModel) để stage và agent đọc.

### Server kiểm tra

Kiểm tra trong service, không trong router:

| Trường hợp | Kết quả `choice_ref_status` | Xử lý |
|---|---|---|
| Không có `choice_ref` | `absent` | như hiện tại |
| `choice_id` khớp `asked_history_id` của phương án đang chờ, `key` có trong `options` | `accepted` | dùng `key` (mục 5) |
| Phương án đã hết hạn, đã bị thay, hoặc `choice_id` khác | `stale` | bỏ `choice_ref`, xử lý `text` như hiện tại |
| `key` không có trong `options` | `unknown_key` | như `stale` |

- Không thêm mã lỗi mới. Ref sai chỉ quay về đường văn bản.
- `key` chỉ dùng để chọn trong danh sách đã lưu, không bao giờ đi thẳng vào truy vấn.
- Trace ghi `choice_ref_status` và số phương án (chỉ metadata, theo rule chat-platform).

### Lưu `asked_history_id`

- `PendingChoice` (crm-agent) thêm `asked_history_id: str | None`.
- `PendingClarification` (website) thêm trường cùng tên, mặc định `None`.
  `context_loader` đã lọc field theo `model_fields`, nên state cũ vẫn đọc được.
- Giá trị là `message_id` của lượt đang hỏi, cũng là `history_id` trong event `done`.

## 5. Dùng lựa chọn đã kiểm tra

### website-qa

`ClarificationResumeStage` nhận `choice_ref` hợp lệ thì dùng thẳng `key` làm câu trả lời cho
`patch_pending`, bỏ qua `match_confirmation`. Hết giới hạn thứ tự 1–4 và không cần LLM đoán.

### crm-agent

Hai cách (Q2):

- **A. Đưa vào `<session_state>` (đề xuất).** Thêm dòng
  `Người dùng đã chọn phương án {n}: {label} (key={key}).` thay cho khối `pending_choice`.
  LLM vẫn gọi tool như thường, chỉ không còn phải đoán. Ít rủi ro, tận dụng `render_choice`
  đã có.
- **B. Gọi tool trực tiếp.** Code dựng sẵn lời gọi tool (VD `crm_query` lọc theo username)
  trước khi chạy LLM. Nhanh hơn một bước nhưng phải biết lại câu hỏi gốc. Dễ sai khi câu hỏi
  gốc có nhiều phần.

Dù chọn cách nào: lượt đã nhận lựa chọn thì `pending_choice` về `None` sau `merge_facts`, và
`attempts` không tăng.

## 6. Client

### Widget website (`src/chatbot/`) và Workspace (`src/workspace/`)

- `streamSse` thêm `onChoice(payload)`, giống `onSources`.
- Hiện nhóm nút dưới tin nhắn bot cuối cùng, mỗi nút một nhãn, cộng nút "Khác…" (focus vào ô
  nhập).
- Bấm nút thì gửi `text = label` và `choice_ref = {choice_id, key}`. Khóa cả nhóm nút sau khi
  gửi.
- Người dùng tự gõ tin nhắn thì gửi không kèm `choice_ref` và khóa nhóm nút.
- Accessibility: `role="group"` có `aria-label` là câu hỏi; mỗi nút là `<button>`; dùng được
  bằng bàn phím.

### widget-backend

`readMessageText` hiện chỉ chuyển `message.text`. Cần chuyển thêm `message.choice_ref` khi
đúng dạng (`choice_id` dạng UUID, `key` là chuỗi ≤ 128) và bỏ đi khi sai dạng. `pipeSse` đã
chuyển mọi event nên không cần sửa.

### CRM frontend (bên ngoài repo)

Client CRM bỏ qua event lạ, nên không hỏng. Muốn có nút thì đội CRM phải làm theo
`api_guidelines.md` (Q4).

## 7. Lưu và mở lại hội thoại

- Ghi `choice` vào `chat_history.retrieval_snapshot["choice"]` (JSON đã có, **không cần SQL
  mới**).
- `ChatHistoryItem` (GET /history) thêm `choice: ChoiceOut | None`, dựng trong `history_item`.
- Client chỉ cho bấm nhóm nút của lượt bot cuối cùng; các lượt cũ hiện nhãn ở dạng đã khóa.
  Server vẫn kiểm tra lại, nên nút cũ có bị bấm thì cũng chỉ thành `stale`.
- Nhãn có thể chứa họ tên hoặc username nhân viên. Thông tin này đã có trong câu trả lời lưu ở
  `chat_history`, nên không mở thêm dữ liệu mới. Trace không ghi nhãn.

## 8. Cờ cấu hình (TR-16)

- `CHAT_CHOICE_EVENTS_ENABLED`, mặc định `false`, ghi vào `deploy-rules.md`.
- Tắt: không gửi `choice`, không ghi `snapshot["choice"]`, bỏ qua `choice_ref`
  (`choice_ref_status = "disabled"`).
- Một cờ chung hay mỗi kênh một cờ: Q5.

## 9. Tài liệu và test (TR-06)

Tài liệu:

- `api_guidelines.md`: bảng SSE event (thêm `choice`, thứ tự), schema inbound (`choice_ref`),
  GET /history (`choice`), trace (`choice_ref_status`).
- README của crm-agent và website-qa: mục hỏi lại.
- STATE và LOG của các luồng chạm.

Test backend (`tests\chatbot`, `tests\api`):

- `sse.py` gửi `choice` sau `sources`, trước `done`. Không gửi khi cờ tắt, khi lượt lỗi, hoặc
  khi `question_type == "open"`.
- `ChoiceRef`: `choice_id` sai dạng thì bỏ qua (không 422); các trường hợp `accepted`,
  `stale`, `unknown_key`.
- website: `choice_ref` hợp lệ dùng `key`, kể cả phương án thứ 5–6.
- crm-agent: dòng "đã chọn" xuất hiện trong `<session_state>`; `pending_choice` bị xóa;
  `attempts` không tăng.
- GET /history trả `choice` từ snapshot; snapshot cũ không có thì trả `None`.

Test client:

- `npm test`: nhóm nút hiện, bấm thì gửi đúng payload, khóa sau khi gửi.
- widget-backend: chuyển `choice_ref` hợp lệ, bỏ `choice_ref` sai dạng.

## 10. Chống lệch giữa nút và câu hỏi văn bản

Nút do code dựng từ output tool. Câu hỏi văn bản do LLM viết, nên có thể đổi thứ tự, bỏ bớt
phương án, hoặc tự chọn luôn một phương án dù `final_reason` là `ambiguous`.

- Prompt: khi hỏi lại thì liệt kê đúng thứ tự `n` như trong `<session_state>`.
- Chặn ở code (`choice_matches_answer`, chỉ crm-agent): chỉ gửi `choice` khi câu trả lời chứa
  ít nhất 2 nhãn hoặc khóa của các phương án. Chỉ có 1 phương án thì cần chứa nhãn hoặc khóa
  đó. So sau khi chuẩn hóa chữ thường và bỏ dấu câu.
- Không đạt: không gửi event, `pending_choice` vẫn lưu như LC-20. Trace ghi
  `choice_suppressed=true`.

## 11. So với "dừng tiến trình rồi chạy tiếp"

Đã cân nhắc và **chưa làm**. Muốn dừng rồi chạy tiếp, phải lưu checkpoint của vòng lặp gồm
messages, output tool thô, số bước và token. Lượt sau nạp lại checkpoint và đưa câu trả lời vào
làm `tool_result` của tool `ask_user`.

Cách này kéo theo:

- Một kho mới chứa dữ liệu CRM thô (PII), cần TTL và duyệt bảo mật.
- Một câu hỏi trải trên hai request: phải làm lại history, usage, trace, lease, và tính số
  bước, trần token, deadline qua hai request.
- Token mới phải khớp owner cũ.
- Context lúc chạy tiếp lớn hơn, nên dễ chạm trần 40000.

Khối lượng ước gấp 3–5 lần và chạm chat-platform.

Thiết kế này dùng được lại về sau: `choice_id` có thể trỏ tới checkpoint.

Bước trung gian nếu cần (G2 bên dưới) là **checkpoint nhẹ**: chỉ lưu tên tool và argument của
lời gọi bị mơ hồ, không lưu output. Người dùng chọn thì code chạy lại lời gọi đó với `key`.
Cách này giống `llm_raw` của website.

Dừng rồi chạy tiếp đầy đủ chỉ đáng làm cùng job xuất báo cáo/Excel (LC-20 D).

## 12. Kế hoạch triển khai

Đề xuất mặc định cho Q1–Q5 (chờ Toma xác nhận; Toma đổi thì sửa bước tương ứng):

- Q1: `choice_id` = `history_id`.
- Q2: đưa lựa chọn vào `<session_state>`.
- Q3: có hiện nút ở dạng gợi ý phụ, chỉ khi có từ 2 ứng viên trở lên.
- Q5: một cờ chung.

### G0. Chốt (không code)

Toma trả lời Q1–Q5. Thêm dòng D-0xx vào `decisions.md` vì quyết định này chạm nhiều luồng.

### G1. Backend (một commit, cờ tắt)

| # | Việc | File |
|---|---|---|
| 1 | Cờ `CHAT_CHOICE_EVENTS_ENABLED` (mặc định `false`), ghi `deploy-rules.md` | `core/config.py` |
| 2 | `ChoiceOut`, `ChoiceRef`; `ChatMessageIn.choice_ref`; `MessageUser.choice_ref` | `schemas/channels/website.py`, `schemas/inbound.py`, file schema mới cho choice (tìm chỗ đặt theo prior art của `SourceItem`) |
| 3 | `asked_history_id` cho `PendingChoice` và `PendingClarification`; ghi bằng `message_id` của lượt | `schemas/system/facts.py`, `run_context.py`, `clarification/state_update.py` |
| 4 | Kiểm `choice_ref` → `accepted` / `stale` / `unknown_key` / `absent` / `disabled`; trace `choice_ref_status` | `services/chat_service.py` (một hàm thuần, test riêng) |
| 5 | website: ref `accepted` thì dùng `key` cho `patch_pending`, không qua matcher | `clarification/resume.py` |
| 6 | crm-agent: ref `accepted` thì `render_session_state` in dòng "đã chọn" thay khối lựa chọn; `next_choice` xóa `pending_choice`, không tăng `attempts`; thêm luật "dùng đúng key, không hỏi lại" | `agent/prompts.py`, `clarification/state_update.py` |
| 7 | `turn_choice` của service: dựng `ChoiceOut` từ `pending_choice` (crm-agent, qua `choice_matches_answer`) hoặc `PendingClarification` (`confirm`/`choose`; pending không chặn cần ≥ 2 ứng viên) | `services/chat_service.py` |
| 8 | `sse.py` gửi `choice` sau `sources`, trước `done` | `routers/sse.py` |
| 9 | Ghi `snapshot["choice"]`; GET /history trả `choice` | nơi ghi snapshot, `schemas/history.py`, `services/turn_sources.py` |
| 10 | Tài liệu: `api_guidelines.md` (event, inbound, history, trace), README crm-agent và website-qa | `docs/ai/` |

Test G1, mỗi việc có test riêng; danh sách ở mục 9 cộng thêm:

- `choice_matches_answer`: đủ nhãn, thiếu nhãn, LLM tự chọn một phương án.
- Pending không chặn có 1 ứng viên thì không gửi.
- Cờ tắt thì output SSE giống hệt trước khi sửa.

Chạy `pytest tests` (backend). Ghi rõ chỗ nào là lỗi sẵn có.

### G2. Client (sau G1, có thể làm song song)

| # | Việc | File |
|---|---|---|
| 1 | `streamSse` thêm `onChoice` | `src/services/chatbot.service.js` |
| 2 | Widget: nhóm nút, "Khác…", khóa khi gửi hoặc khi người dùng tự gõ; dạng gợi ý phụ cho pending không chặn | `src/chatbot/` |
| 3 | widget-backend chuyển `choice_ref` đúng dạng | `widget-backend/src/routes.js` + test |
| 4 | Workspace: nút ở lượt cuối, lượt cũ hiện dạng khóa từ GET /history | `src/workspace/` |

Kiểm: `npm test`, `npm run lint`, `npm run build`, `npm test` trong `widget-backend/`. So bố cục
với mock bằng Playwright. Dừng và hỏi trước khi thử trên chat thật.

### G3. Kiểm thật trên dev (bật cờ)

- crm-agent:
  - Trùng tên nhân viên → bấm người thứ 2.
  - Astro 6A → bấm `6AHE`.
  - Đang chờ chọn mà gõ câu khác.
  - Bấm nút của lượt cũ (phải ra `stale`).
- website: "bộ điều khiển A10" → bấm; câu chung có hỏi model ở cuối.
- Mỗi ca chạy 3–5 lần. Đo:
  - tỷ lệ nút khớp câu hỏi văn bản;
  - tỷ lệ `choice_suppressed`;
  - số lượt phải hỏi lại;
  - token của lượt sau khi chọn.

  So với lúc tắt cờ.
- Thêm ca vào eval của crm-agent.

### G4. Sau kiểm thật

- Gửi contract cho đội CRM frontend (Q4).
- Bật cờ mặc định chỉ khi G3 đạt. Ngưỡng do Toma chốt; đề xuất nút khớp ≥ 95% và không có hồi
  quy ở eval.

### Để sau

- Checkpoint nhẹ (mục 11): làm khi G3 cho thấy lượt sau khi chọn vẫn chọn sai tool hoặc sai
  argument.
- Dừng rồi chạy tiếp đầy đủ: cùng `crm_export` và LC-20 D.

### Rủi ro

- Prompt đổi ở việc G1.6 có thể làm LLM đổi hành vi ở câu không liên quan (bài học LC-10),
  nên phải chạy eval hồi quy trước khi bật cờ.
- Việc G1.5 chạm đường nối lại của website; nhánh matcher phải giữ nguyên.
- Phần code LC-18/19/20 A + C chưa commit; nên commit trước G1 để diff tách bạch.

## 13. Câu hỏi cho Toma

- **Q1. `choice_id`.** Dùng `history_id` của lượt đang hỏi (đề xuất; đã có trong `done`, không
  thêm định danh mới) hay một UUID riêng?
- **Q2. crm-agent dùng lựa chọn thế nào.** Cách A, đưa vào `<session_state>` (đề xuất), hay
  cách B, gọi tool trực tiếp?
- **Q3. Pending không chặn của website** (câu hỏi model ở cuối câu trả lời chung): có hiện nút
  không? Đề xuất có, nhưng nút nhỏ hơn, vì người dùng có thể bỏ qua.
- **Q4. CRM frontend.** Ai báo đội CRM, và họ có làm cùng đợt không?
- **Q5. Cờ.** Một cờ chung (đề xuất, dễ vận hành) hay mỗi kênh một cờ?

## Tham chiếu code

- SSE: `backend/app/modules/chatbot/routers/sse.py` (khối `sources`/`done`).
- Inbound: `schemas/channels/website.py` (`ChatMessageIn`), `schemas/channels/crm.py`,
  `schemas/inbound.py` (`MessageUser`), `schemas/default.py` (`InboundModel`).
- website: `schemas/system/run_context.py` (`PendingClarification`),
  `clarification/{matcher,resume,state_update}.py`.
- crm-agent: `schemas/system/facts.py` (`PendingChoice`, `turn_choice`),
  `agent/prompts.py` (`render_choice`), `agent/runner.py` (`_clarify_limit`).
- History: `services/turn_sources.py` (`history_item`).
- Client: `src/services/chatbot.service.js` (`streamSse`), `widget-backend/src/routes.js`
  (`readMessageText`, `pipeSse`).
