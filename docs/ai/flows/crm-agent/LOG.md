# Nhật ký luồng crm-agent

Nhật ký phát triển, **mục mới nhất ở trên**. Chỉ thêm mục mới, không sửa mục cũ; nếu mục
cũ sai, thêm mục mới đính chính. Sau khi thêm mục, viết lại [STATE.md](STATE.md).
Mẫu mục: [../_template/LOG.md](../_template/LOG.md).

Các mục tới 2026-11-10 (nguyên văn từ `current-state.md` và `architecture.md`):
[LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md). Các mục 2026-11-10 đến 2026-11-19: [LOG-archive-2026-11-19.md](LOG-archive-2026-11-19.md).
Các mục 2026-11-20 từ gói A trở về trước: [LOG-archive-2026-11-20.md](LOG-archive-2026-11-20.md).

## 2026-12-18 · P0.8 và P0.9 trên DEV cô lập · loại: kiểm chứng

- [A/B DEV cô lập](../../reports/2026-12-18-p09-dev-isolated/README.md) So sánh 10c3278 với c57f649 qua BFF. Cả 5 câu tổng quan đều trượt bản duyệt sau khi Agent viết lại. Chưa mở cờ trên CRM chính. Không thay đổi API, SSE hay schema DB.

## 2026-12-18 · So sánh có bản duyệt và điều kiện kết hợp · loại: thử nghiệm

- [P0.9 lab](../../reports/2026-12-18-p09-lab/README.md) product_docs_ask đối chiếu nguồn đã hiện trước khi bổ sung cảm ứng và tách bằng chứng riêng khỏi kết luận dùng chung trong bảng. Cờ CRM_COMPARISON_CONTEXT_LAB mặc định tắt. Không đổi HTTP, SSE, schema DB hoặc DEV.
- Xem [nhật ký website-qa](../website-qa/LOG.md) và báo cáo A/B để biết phạm vi áp dụng.

## 2026-12-18 · Bản duyệt trong so sánh và trả lời số trục · loại: thử nghiệm

- [P0.8 lab](../../reports/2026-12-18-p08-lab/README.md) product_docs_ask dùng nhóm khóa so sánh có kiểm tra câu gốc. Hướng dẫn giữ bảng, ghép đúng I/O với giao tiếp và yêu cầu bằng chứng riêng cho điều kiện kết hợp. Cờ CRM_REVIEW_EVIDENCE_LAB mặc định tắt. Không thay đổi HTTP, SSE, schema DB hay DEV.
- Phương pháp và hạn chế trong [nhật ký website-qa](../website-qa/LOG.md) và báo cáo A/B.

## 2026-12-18 · So sánh theo nhu cầu · loại: thử nghiệm

- [P0.6–7](../../reports/2026-12-18-comparison-lab/README.md) Thử hướng dẫn theo mục đích và tách số trục điều khiển khỏi số trục PLC. Chưa mở DEV. Khi bật RETRIEVAL_COMPARISON_FOCUS_ENABLED, product_docs_ask yêu cầu 5 tiêu chí chính cho tổng quan, thu hẹp theo tiêu chí khi hỏi chi tiết. Trường verified của AnswerComposer được bỏ trước bước kiểm DocsSource, vẫn giữ khóa duyệt trên hit. Kiểm thử A/B với 983 chunk công khai và 6 bản duyệt mẫu. Không đổi HTTP, SSE hay schema DB.

## 2026-12-18 · Bảng so sánh và số nguồn · loại: sửa lỗi

- Hướng dẫn product_docs_ask yêu cầu một bảng Markdown cho mỗi phần so sánh có dữ liệu, mỗi model một cột, giữ [S#] ngay sau từng giá trị. Kiểm quy tắc trong test_agent_guards.py. Chưa đo tỷ lệ tuân thủ bằng model thật. Chưa triển khai DEV. Giữ nguyên dữ liệu lưu, API và SSE.

## 2026-12-18 · Link CRM đầy đủ `https://erp.qstcnc.com/…` (`CRM_WEB_BASE_URL`) · loại: thay đổi

- Toma muốn link bắt đầu bằng `https://erp.qstcnc.com/`. Thêm `CRM_WEB_BASE_URL` (chỉ nhận origin; rỗng = đường dẫn tương đối); compose DEV đặt cho crm-api.
- `links.resolve`/`route` nhận `base`. Link `base + mẫu route + UUID` đi qua lại hậu kiểm được giữ (bảng đọc lại từ history), URL khác tới domain công ty vẫn bị bỏ link. Rủi ro còn lại: LLM chép đúng mẫu đó với UUID bịa thì link qua được, trang ERP báo không tìm thấy.
- Widget: `internalPath(href, origin)`; link cùng origin trang cha (`?parent=`) gửi phần đường dẫn qua `qs-chat:navigate`, không tải lại. Origin khác mở tab mới.
- Kiểm: `test_crm_links.py` 17/17, vitest `src/components src/chatbot` 50/50.

## 2026-12-18 · CSKH và quyền báo cáo CRM DEV · loại: triển khai

- CRM DEV bổ sung CRM_DEV_EXTRA_AGENT_IDS. Chỉ đưa yêu cầu có token sang Agent, CRM quyết định quyền dữ liệu. Công cụ báo cáo là crm_schema và crm_query. [Vận hành](../../rules/deploy-rules.md). Kiểm bằng pytest và test BFF. Không đổi DB, HTTP hay SSE.

## 2026-12-18 · Backend dựng link CRM (cách A, `CRM_DEEP_LINKS_ENABLED`) · loại: thay đổi

- Toma chọn cách A. Mới: `reporting/raw/links.py` gồm bảng `ROUTES` (20 bảng, theo danh sách CRM 18/12), `resolve` đổi `[nhãn](crm:<bảng>/<uuid>)` thành `/crm/…`, `/erp/…`, và `GUIDE`.
- Một link chỉ được dựng khi bảng có route, uuid có bằng chứng P4 đúng loại (output `crm_query` lượt này, facts, tin nhắn người dùng) và chưa quá 20 link. Không đạt thì chỉ giữ nhãn; trace root ghi `crm_links`, `crm_links_dropped` theo lý do (`no_route`, `unsourced`, `incompatible`, `limit`, `crm_url`, `disabled`). URL tuyệt đối tới domain công ty (`qstechnology.vn`, `qstechnology.me`, `qstcnc.com`) bị bỏ link, như link bịa ở hai lượt DEV.
- `crm_query`: thêm tham số `deep_links`. Guide có thêm phần link khi bật cờ. Bằng chứng P4 được ghi kể cả khi `CRM_IDENTIFIER_GUARD=off`. `compose_answer` luôn chạy, nên khi tắt cờ link `crm:` chỉ còn nhãn. Bảng backend dựng: ô mã/tên thành link khi query chọn `id`; có cờ thì id được giữ trong output nhưng bảng không hiện cột id.
- Chưa làm: chưa tự thêm `id` vào danh sách khi LLM không chọn (vướng trần số cột), chưa có link danh sách đã lọc.
- Kiểm: test mới `tests/chatbot/test_crm_links.py` 14/14; `pytest tests` (trừ doc_ingest) 1552 passed, 15 skipped. Chưa chạy với LLM và CRM thật, chưa bật trên DEV.
- Contract: không đổi HTTP/SSE. Văn bản câu trả lời kênh CRM có thể chứa link Markdown tương đối khi bật cờ; đã ghi vào api_guidelines và deploy-rules.

## 2026-12-18 · Widget gửi `qs-chat:navigate` khi bấm link nội bộ · loại: thay đổi

- ERP đã nhận `qs-chat:navigate`, chuyển trang bằng router, chặn link ngoài và sửa lỗi đổi ngôn ngữ (CRM báo 9/9 test). Widget thì chưa gửi tin này.
- Thay đổi: `src/components/internalPath.js` (mới), `Markdown.jsx` (prop `onNavigate`), `Chatbot.jsx`, `ChatbotWidget.jsx` (thu khung trên điện thoại), `src/embed/frame.jsx` gửi `{type: 'qs-chat:navigate', path}` tới `?parent=`. Chỉ áp cho khung CRM (`crmAuth`); website và Workspace vẫn hiện đường dẫn tương đối như chữ. Test mới `src/components/Markdown.test.jsx`.
- Kiểm: `vitest src/components src/chatbot` 44/44. `npm test` toàn bộ 160/162: 2 lỗi trong `conversations.test.jsx`, có sẵn (`@xyflow/react` lấy từ `node_modules` của repo chính, React bị nạp hai bản). Lint các file đã sửa sạch (cả repo còn 46 lỗi có sẵn). Build đạt. Chưa deploy, chưa thử với ERP thật.
- Còn mở: backend vẫn để LLM tự viết link (host bịa), cần bước 1 của [đề xuất](../../reports/crm_deep_links_proposal_2026-12-18.md). CRM chưa chặn gõ thẳng URL `/crm/service-requests`.
- Contract: thêm tin `qs-chat:navigate` từ frame lên trang cha, đã ghi ở [crm_widget_embed.md](../../reports/crm_widget_embed.md).

## 2026-12-18 · CRM xác nhận bảng route và cách điều hướng cho link CRM · loại: quyết định

- `work_orders` là phiếu dịch vụ, tính năng đã bỏ (ca hỗ trợ thay thế): không link. `/crm/waiting-messages/<id>` dùng `support_waiting_messages.id` của tin gốc; `/crm/waiting-messages/customer/<userId>` dùng `auth_users.id` của khách (để sau). Đại lý là `organizations`.
- CRM đồng ý: widget gửi `qs-chat:navigate`, ERP chỉ nhận đường dẫn bắt đầu bằng `/` (không phải `//`) và chuyển trang bằng router. CRM tự sửa lỗi đổi ngôn ngữ gọi logout rồi init: chỉ gọi `updateAuth`.
- Đã cập nhật [báo cáo](../../reports/crm_deep_links_proposal_2026-12-18.md). Còn chờ chọn A/B; chưa đổi code hay contract.

## 2026-12-18 · Link mở thẳng trang CRM: hai lượt DEV trả link sai, đề xuất bảng route + điều hướng qua SDK · loại: đánh giá, đề xuất

- Vấn đề: trên DEV, "trỏ link tới khách hàng có sđt …" và "trỏ link mở cuộc trò chuyện đó" tra đúng dữ liệu nhưng link sai. Host `crm.qstechnology.vn` do LLM bịa, đường dẫn do LLM đoán (`/customers/C000404` dùng `code`, `/chat/conversations/<id>`). Widget là iframe, `Markdown.jsx` chỉ mở `http(s)` sang tab mới, SDK không có lệnh điều hướng trang cha.
- Đề xuất: [báo cáo](../../reports/crm_deep_links_proposal_2026-12-18.md). LLM viết `crm:<bảng>/<id>`, backend dựng đường dẫn tương đối từ bảng route (nguồn: danh sách route do CRM gửi 18/12) và kiểm id bằng P4. Widget gửi `qs-chat:navigate` tới `widget.js`, CRM truyền `onNavigate` để `router.navigate`. Đặt sau cờ `CRM_DEEP_LINKS_ENABLED`, mặc định tắt.
- Chưa làm: chờ chọn cách A/B và CRM xác nhận `work_orders`, `support_waiting_messages`, `organizations`, `onNavigate`.
- Ảnh hưởng contract: chưa đổi gì.

## 2026-12-17 · Nạp danh sách model kỹ thuật cho widget CRM · loại: thay đổi

- [Nạp model CRM DEV](../../reports/2026-12-17-crm-technical-coverage/README.md) ở 72fbc22 nạp model trước khi dựng agent. Tool tài liệu dùng chung registry với pipeline, không đổi schema hay quyền.
- Đã kiểm 40 lượt pipeline widget. Chưa thử agent gọi CRM có token.

## 2026-12-16 · Nhúng CRM DEV theo user_id · loại: triển khai

- CRM DEV chọn Agent theo CRM_WIDGET_AGENT_IDS. Token nhân viên chỉ phục vụ tool, tra tài liệu luôn giới hạn public.
- [Hợp đồng nhúng](../../reports/crm_widget_embed.md). Tắt mặc định, các luồng khác giữ nguyên.

## 2026-12-15 · Widget chỉ mở agent cho tài khoản chỉ định (D-018, D-019) · loại: thay đổi

- `services/crm_widget.py` kiểm tài khoản, token và runner. `product_docs.py` ghi dấu phần nguồn sau giới hạn token. Chưa đổi hành vi integration cũ.
- Kiểm chứng: `tests/chatbot/test_crm_agent_flow.py` đạt với fake, gồm thiếu token và nhân viên khác. Xem [learning](../learning/LOG.md).
- Chưa kiểm / mở tiếp: xác minh với CRM thật, cờ thử nghiệm tắt.

## 2026-12-14 · Phạm vi agent trong widget CRM (D-018) · loại: tài liệu

- [Kế hoạch hai kênh](../../reports/widget_crm_website_plan_2026-12-14.md) yêu cầu chặn agent ngoài tài khoản đã xác minh. Nhân viên khác chỉ truy cập dữ liệu public, kể cả khi agent tắt.
- Xem [nhật ký website-qa](../website-qa/LOG.md). Chưa thay đổi runner hoặc contract CRM. Chờ cơ chế xác minh danh tính từ CRM.

## 2026-12-14 · Rà trước commit P0-02.x: dùng chung điều kiện dựng bảng, gộp helper lỗi tool · loại: thay đổi

- Vấn đề: `delivery_note` bảo LLM chỉ trả `[[CRM_TABLE]]` theo điều kiện lỏng hơn `compose` (thiếu kiểm kết quả cạnh tranh, `identity_blocked`), nên người dùng có thể nhận "Chưa xác định được một bảng" thay cho câu trả lời.
- Thay đổi: `table_candidate` trong `tools/crm_query.py` dùng chung cho hai hook; `_error_text` trong `tools/base.py` thay hai đoạn thu nhỏ JSON lỗi; đổi tên regex `_POSITION` trùng tên ở `paging.py`/`table.py`; bổ sung comment cho các hook `ToolSpec`. Không đổi contract.
- Kiểm chứng: `pytest tests` (không gồm doc_ingest) đạt; `check_ai_docs` đạt.
- Chưa kiểm / mở tiếp: tách hook phân trang khỏi `crm_query.py`, gom nhận diện ý câu tiếng Việt về một module có bỏ dấu.

## 2026-12-14 · Phân trang theo bảng đã xác minh và đọc lại dòng (P0-02.1/2) · loại: thay đổi, kiểm chứng

- X07 có thể đoán offset và bảng do model viết lại có thể sai liên hệ. Đã ký metadata, dựng bảng từ output đã giao và xác minh bảng trong lịch sử khi hỏi theo vị trí.
- `reporting/raw/{paging,table}.py`, `tools/{base,crm_query}.py`, runner, setup, state, cấu hình và eval. Cờ `CRM_PAGINATION_GUARD` và `CRM_DETERMINISTIC_TABLES` tắt mặc định. Không đổi HTTP, SSE hay SQL.
- Kiểm chứng bằng 52 ca backend, test Markdown và [đối chứng thật](../../reports/crm_pages_p0_2026-12-14.md). 36/36 đúng dữ liệu, hai lượt hỏi lại phát sinh truy vấn thừa. Sau sửa kiểm A/D đạt 6/6, ba lượt hỏi lại không dùng model hay CRM.
- Chưa kiểm / mở tiếp gồm biến động giữ nguyên tổng, câu ngoài mẫu và tải thực tế. Chưa deploy hay chuyển sang P0-03.

## 2026-12-14 · Trang tiếp nối từ dòng model đã thấy và loại bằng chứng bị cắt (P0-02) · loại: thay đổi, kiểm chứng

- Vấn đề: trang CRM bị rút gọn sau khi tính offset, agent có thể bỏ qua dòng và ghi cả ID bị lược.
- Thay đổi theo yêu cầu P0-02: phá hòa khi còn chỗ, tách output gốc và phần gửi, tính lại phân trang và ngân sách mỗi lô. Schema lớn có bản rút gọn. ID và nguồn đã lược không cấp bằng chứng cho agent.
- File: `reporting/raw/compile.py`, `tools/{base,crm_query,crm_schema,product_docs}.py`, `agent/runner.py`, `schemas/system/agent.py`, `test_tool_delivery.py` và test truy vấn, guard, catalog, trace.
- Kiểm chứng: 30 ca mới đạt. `pytest tests` có PostgreSQL tạm đạt 1.542, bỏ qua 15. [Báo cáo P0-01/02, cách đo và số liệu](../../reports/chat_p0_2026-12-14.md).
- Contract: message `crm_query` gửi LLM có số dòng lấy về, hiển thị, lược. `returned` trên message là số dòng hiển thị. Giữ schema đầu vào và các mã lỗi. Kết thúc lượt theo [P0-01](../chat-platform/LOG.md).
- Chưa kiểm / mở tiếp: CRM dev và model thật, dữ liệu thay đổi giữa trang, khóa ghép, độ trễ toàn lượt. Chưa commit hoặc deploy.

## 2026-12-11 · Đo sau khi tách `<now>`: bước 1 trúng prompt cache 17/20 lượt, lượt ấm 2,6–3,4 s; câu theo giờ chỉ lọc được theo ngày (LC-23) · loại: kiểm chứng

- Vấn đề: kiểm chứng mục tách `<now>` bên dưới trên CRM thật (10 câu × 2 vòng, Luna `responses`/`medium`, mỗi câu một phiên mới).
- Tốc độ: bước LLM 1 có `cached_input_tokens` ≈ 5554/5570 ở 17/20 lượt kể cả khi qua phút mới (trước: trượt mỗi khi sang phút); 3 lượt trượt (lượt đầu lạnh, 2 lượt rải rác phía nhà cung cấp). Lượt ấm C1–C4, Y1: 2,6–3,4 s (lần đo trước 3,1–3,8 s); C1 lạnh 9,3 s (schema 1,3 s + bước 1 không cache 4,0 s). `crm_query` 10–56 ms, đôi khi ~0,7–0,8 s phía CRM.
- Năm: Y1 "tháng 10" → 2026-10-01…31 cả hai vòng (37 khách); không lỗi năm khi ngày đứng trước guide và giờ ở cuối.
- Câu theo giờ (H1 "10 giờ trước có khách liên hệ", H2 "sáng nay khách mới", H3 "2 tiếng qua"): agent dùng `date_range` theo ngày (H1: 10–11/12; H2, H3: 11/12), kết quả đều rỗng nên kết luận "không có" đúng. Chưa thấy trường hợp có dòng cần lọc theo giờ, nên chưa kiểm được LLM dùng `<now>` ở cuối để cắt mốc. H1 vòng 1 nói rõ "chỉ lọc được theo ngày"; H3 vòng 1 dừng `plateau` và hỏi lại dù kết quả ngày hôm nay rỗng đã đủ trả lời "không". H1 vòng 1 mất 39,4 s: bước 2 15,6 s và một lần gọi treo 19 s không trả token rồi thử lại (giống LC-2).
- Khác: P1 "tiềm năng" giờ hỏi lại ngay không gọi tool (3,0–3,2 s; lần trước 18–26 s). Số liệu C1–C4, P2 khớp lần đo trước.
- File: không đổi code; kết quả ngoài repo (có dữ liệu khách).
- Chưa kiểm / mở tiếp: câu theo giờ có dữ liệu thật trong khung (cần ngày có liên hệ/khách mới); CRM chưa lọc được theo giờ (`date_range` chỉ ngày, ranh giới UTC) nên lọc giờ phụ thuộc LLM đọc thời điểm từng dòng; luật cho trường hợp rỗng cả ngày thì trả "không" (H3).

## 2026-12-11 · Tách `<now>`: ngày trước guide, giờ:phút cuối prompt, theo giờ Việt Nam (LC-23 b) · loại: thay đổi

- Vấn đề: `<now>` tới phút đứng trước guide làm phần đầu prompt đổi mỗi phút, bước LLM 1 trượt prompt cache (đo: 2,2 s so với 0,9 s). Bỏ hẳn giờ thì câu "10 giờ trước", "sáng nay" không tính được mốc (`date_range` chỉ theo ngày, LLM tự lọc dòng theo thời điểm). Toma duyệt phương án tách đôi.
- Đã làm: `build_system_prompt` ghi `<today>YYYY-MM-DD UTC+07:00</today>` ở vị trí cũ (chống lỗi năm 2026-11-12) và `<now>…T HH:MM+07:00</now>` ở cuối system prompt. Sửa thêm: `received_at` là UTC nên trước đây `<now>` in giờ UTC (từ 00:00 đến 07:00 giờ Việt Nam ra ngày hôm trước) trong khi dữ liệu CRM trả về theo giờ Việt Nam; nay runner đổi sang `CRM_REPORT_TIMEZONE` (`AgentLimits.timezone`). Mô tả filter (`values.py`) trỏ `<today>`.
- File: `agent/prompts.py`, `agent/runner.py`, `reporting/raw/values.py`; test `test_agent_runner.py` (sửa), `test_agent_prompt_time.py` (mới).
- Kiểm chứng: `pytest tests` → 1491 passed, 15 skipped. Chưa đo lượt thật.
- Ảnh hưởng contract/API/schema/cấu hình: không (prompt; dùng lại `CRM_REPORT_TIMEZONE`).
- Chưa kiểm / mở tiếp: đo lại 6 câu cũ + câu theo giờ (H1–H3) + câu năm (Y1): bước 1 trúng cache qua các phút, model đọc được `<now>` ở cuối, không lỗi năm.

## 2026-12-11 · Đo lại 6 câu tốc độ trên CRM thật sau khi dùng chung client: `crm_query` còn 11–62 ms, lượt ấm 3,1–3,8 s (LC-23) · loại: kiểm chứng

- Vấn đề: kiểm chứng mục cùng ngày bên dưới bằng lượt chạy mới (Toma cấp token; script trong tiến trình, cấu hình `.env`: Luna `responses`/`medium`, mỗi câu một phiên mới, 2 vòng).
- Kết quả (vòng 1 / vòng 2): C1 bán nhiều nhất 10,1 / 4,7 s; C2 khách mới trong tháng 3,6 / 3,1 s; C3 bán ít nhất 3,8 / 3,7 s; C4 khách mới tháng trước 3,5 / 3,7 s; P1 "tiềm năng" 26,0 / 18,1 s; P2 "có khách nào mới" 5,0 / 6,8 s. Mọi lượt `answered`; số liệu nhất quán giữa hai vòng và giữa C2/P2 (10 khách tháng 12, 24 khách tháng 11; F54 3, 6AH 2, F86 1 máy).
- `crm_query` 11–62 ms (trước 300–700 ms), `query.fetch` bằng `http.crm_report`: xác nhận nguyên nhân (a). Lượt lạnh C1: `crm_schema` 1,1 s (`http.crm_datasets` 1,1 s song song 2 × `http.crm_schema` 0,9 s), bước LLM 1 không cache 4,3 s. Lượt ấm: LLM ~95% thời gian (3 bước ~0,9–1,1 + 1,2–2,0 + 1,0–1,5 s).
- Prompt cache bước 1 trúng (5537 token) khi các lượt cùng phút, trượt khi sang phút mới (r1 C1, r2 P2: 2,2 s so với 0,9 s): xác nhận nguyên nhân (b).
- P1 không có cache, và câu này không cùng ý C1: agent hỏi lại tiêu chí "tiềm năng" (hợp lý). Vòng 1 có một lần gọi LLM treo 19 s không trả token (giống LC-2, rồi thử lại); vòng 2 gọi nhầm `product_docs_ask` (9,2 s) trước khi chuyển CRM. P2 không dùng lại kết quả C2: tool dựng `list` thay vì `aggregate` và liệt kê 10 khách, nên chậm hơn C2.
- File: không đổi code; script và kết quả ở ngoài repo (có dữ liệu khách).
- Chưa kiểm / mở tiếp: quyết (b) `<now>` chỉ ngày, (c) bỏ bước `crm_schema`; định tuyến câu "tiềm năng" sang CRM thay vì `product_docs_ask`.

## 2026-12-11 · Độ trễ lượt CRM: 3 bước LLM chiếm ~75%; client CRM dùng chung bỏ ~175 ms CPU mỗi lần gọi; không có cache câu hỏi diễn giải (LC-23) · loại: đánh giá, thay đổi

- Vấn đề: Toma yêu cầu đo độ trễ từng bước và tối ưu tốc độ với các câu "tháng này sản phẩm nào bán nhiều/ít nhất", "số khách hàng mới trong tháng/tháng trước", và xác nhận có cache cho câu cùng ý khác lời ("sản phẩm nào tiềm năng trong tháng này", "có khách nào mới trong tháng không").
- Số đo (trace đã lưu `chat_traces`, 10 lượt Luna `responses`/`medium` cùng dạng câu, 2026-11-27 → 12-10; chưa chạy lượt mới vì không có token CRM trong phiên): tổng p50 8,6 s (5,0–15,7 s). Mỗi lượt đúng 3 bước LLM tuần tự: (1) chọn `crm_schema` ~1,8–3,4 s (6,4 s một lần), (2) dựng `crm_query` ~1,3–2,3 s, (3) viết trả lời ~1,1–2,0 s; LLM Σ p50 6,7 s = 78% lượt. `crm_schema` p50 1,4 s (0 ms khi trúng cache 600 s; `http.crm_schema` 0,7–2,2 s/bảng, `http.crm_datasets` 0,5–1,3 s). `crm_query` p50 0,7 s, trong đó `http.crm_report` chỉ 30–60 ms. Trước agent ~0,3 s (lease ~0,15 s, context ~0,08 s), sau agent ~0,2 s (lease release ~0,14 s).
- Nguyên nhân: (a) `CrmReportClient` tạo `httpx.AsyncClient` mới mỗi lần gọi: dựng client tốn ~175 ms CPU (nạp chứng chỉ TLS, đo trên máy dev: 5 lần 876 ms) và chặn event loop, cộng bắt tay TLS lại; khớp khoảng trống ~300–350 ms trước span `http.*` trong trace. (b) Bước 1 luôn `cached_input_tokens=0`: `<now>` ghi tới phút nằm trước guide ~3k token trong system prompt nên tiền tố đổi mỗi phút, kể cả hai lượt cách nhau 36 s; bước 2–3 trúng cache ~99%. (c) Bước `crm_schema` là một vòng LLM riêng cho bảng quen thuộc (`product_ownerships`, `customers`), đúng LC-13. (d) Không có cache câu trả lời/ý định: câu "tiềm năng" chạy đủ 3 bước + 2 `crm_query` (13,6 s); cache duy nhất là schema/mô tả/known_values (`CrmSchemaCache`, theo bảng, 600 s, trong tiến trình) và prompt cache của nhà cung cấp.
- Đã làm (a): `CrmReportClient` giữ một `AsyncClient` dùng chung (tạo lần đầu dùng, `aclose()`), token theo header từng request, cookie jar không nhận cookie để phiên CRM của người này không lọt sang người khác. Ước lượng: bỏ ~0,7–1,0 s mỗi lượt có schema chưa cache (4–6 lần gọi CRM), chưa đo trên CRM thật.
- Chưa làm, cần Toma quyết: (b) `<now>` chỉ ghi ngày + múi giờ (giữ vị trí trước guide vì lỗi năm 2026-11-12) hoặc tách phút ra sau guide; ước lợi ~0,3–0,5 s và giảm chi phí bước 1. (c) Đưa tóm tắt cột của vài bảng hay dùng vào guide hoặc cho `crm_query` chạy thẳng (đã kiểm cột theo schema sống, LC-4) để bỏ một bước LLM: ước ~2–3,5 s/lượt (35–45%). (d) Không đề xuất cache câu trả lời theo độ giống câu hỏi: "tiềm năng" không cùng ý "bán nhiều nhất", và dữ liệu phụ thuộc quyền theo token và thời điểm; nếu cần, cache kết quả CRM theo body đã compile + token trong thời gian ngắn (câu khác lời ra cùng query thì bỏ được ~0,3 s, không bỏ bước LLM).
- File: `backend/app/modules/chatbot/providers/crm_api.py`; test mới `backend/tests/chatbot/test_crm_api_client.py`.
- Kiểm chứng: `pytest tests\chatbot` → 896 passed. Script đo 6 câu (trong tiến trình, CRM thật, 2 vòng để thấy cache schema) để ngoài repo, chờ token.
- Ảnh hưởng contract/API/schema/cấu hình: không.
- Chưa kiểm / mở tiếp: đo lại 6 câu sau sửa (a) với token CRM; quyết (b), (c); `CrmReportClient.aclose()` chưa gọi trong `lifespan` (client sống theo tiến trình).

## 2026-12-11 · Gom helper `_j` và `_elapsed_ms` về `app/util` · loại: thay đổi

- Vấn đề: `_j` (json.dumps không escape tiếng Việt) lặp 4 bản và `_elapsed_ms` 4 bản trong `answer_composer`, `tools/{base,crm_query,product_docs,registry}`, `agent/runner`, `learning_ai/ingestion/service`.
- File: thêm `app/util/json_text.py` (`to_json`) và `app/util/timing.py` (`elapsed_ms`); các file trên dùng chung, bỏ bản riêng và import `json` thừa. Giữ `_j` của `registry_render.py` vì nó dùng `separators` gọn, khác định dạng.
- Kiểm chứng: `pytest tests` → 1488 passed, 15 skipped. Hành vi đổi duy nhất: `learning_ai` log `elapsed_ms` làm tròn thay vì cắt phần thập phân.
- Chưa kiểm / mở tiếp: chuẩn hóa phản hồi lỗi router, gom `documents._assets` với `sources.chunk_assets`, `parseSse`/`streamSse` ở frontend.

## 2026-12-07 · Sandbox `crm_analyze`: có thiết kế, nhưng 66 lượt kiểm không có lượt sai nào cần tới nó; đề xuất làm trước ba việc rẻ hơn (LC-22) · loại: tài liệu, đánh giá

- Vấn đề: các câu cần anti-join, lọc ngưỡng trên cột ngày, top-N có đồng hạng hoặc tính trên > 50 dòng (LC-14, LC-15, LC-19, "khách chưa có máy") vượt khả năng của Reporting API (AND, join con → cha, `limit` ≤ 50, 4 lần gửi CRM mỗi lượt). Toma đề nghị xem có áp dụng được sandbox theo kiến trúc `run_code` của dự án MyAI không.
- Đề xuất (chưa duyệt): tool `crm_analyze { queries: 1–3 RawQuery, code }`. Mỗi query đi qua compile/policy/P4/audit như `crm_query`; host đếm trước rồi lật trang bằng token nhân viên, quá `CRM_SANDBOX_MAX_ROWS` thì từ chối (không cắt bớt); cache trong lượt để lần sửa code không gửi lại CRM. Code chạy trong container dùng một lần (`--network none`, `--read-only`, user không root, `cap-drop ALL`); dữ liệu qua stdin, không bind mount, không ghi đĩa host. Sau cờ `CRM_SANDBOX_ENABLED` (mặc định tắt). Interface `SandboxRunner` ở `providers/`; dev dùng `LocalDockerRunner` (subprocess trong thread, vì `uvicorn --reload` trên Windows dùng selector loop); production không mount `docker.sock` vào backend, runner chưa chốt. Chi tiết, mã lỗi mới, cấu hình, kế hoạch G0–G4: [thiết kế](../../reports/crm_sandbox_design_2026-12-07.md).
- Đối chiếu kiểm thử (báo cáo 2026-11-28, 2026-12-05, LOG 2026-12-04; mục 1 của thiết kế): đáp án chuẩn của cả 21 nhóm trong `crm_ground_truth.py` lấy được bằng `aggregate`/`list` thường (phức tạp nhất là `in` ≤ 100 id). Lượt sai do: luật ngày `compile_raw` đổi khoảng `last_contact_at` (t09, LC-19), chọn sai nguồn hoặc khoá (t02/t22 LC-15, LC-11), sai cột (t42), định nghĩa chưa chốt (LC-6, LC-17), trần token (2.7), chép UUID (2.3, 2.6, LC-13). Sandbox chỉ giúp được LC-13, mà LC-13 có cách tất định rẻ hơn. Bảng lớn nhất đã thấy `customers` ~570 dòng nên trần dòng hạ từ 5000 xuống 2000. Đề xuất (chờ Toma, Q0): chưa làm sandbox; làm trước sửa luật ngày "quá N ngày", guide portal `auth_users count_distinct:ref_id` + top-N đồng hạng, cho query tham chiếu tập id của query trước trong lượt.
- Dữ liệu tải về chỉ nằm trong RAM backend và tmpfs container; LLM chỉ nhận mô tả dataset, stdout và `result` trong trần `AGENT_TOOL_OUTPUT_TOKENS`, nên dữ liệu tới nhà cung cấp LLM không tăng so với `crm_query` (≤ 50 dòng mỗi lần).
- Loại một dòng: tách `crm_query(save_as)` + `run_code` tốn thêm một bước LLM (~8k token) trong khi trần token lượt đang bị chạm; xuất file (FileStore của MyAI) để giai đoạn 2 vì đổi contract.
- File: mới `docs/ai/reports/crm_sandbox_design_2026-12-07.md`; STATE (LC-22, bước tiếp theo). Không đổi code.
- Kiểm chứng: chỉ đọc code (`tools/base.py`, `crm_query.py`, `crm_common.py`, `crm_api.py`, `agent/setup.py`, `schemas/system/agent.py`: `tool_states` không vào snapshot); máy dev có Docker 29.10.1. `check_ai_docs.py` → đạt.
- Ảnh hưởng contract/API/schema/cấu hình: không (chỉ tài liệu). Khi làm: tool, mã lỗi trả LLM và cờ `CRM_SANDBOX_*` mới; không đổi route/SSE ở giai đoạn 1.
- Chưa kiểm / mở tiếp: Q0 (làm sandbox bây giờ hay sau) chờ Toma; nếu làm thì Q1–Q6 chờ Toma/CRM (giữ tới 2000 dòng trong RAM, trần `limit`/`offset` và tốc độ của CRM, runner production, model, bằng chứng P4 từ dữ liệu đã tải, hướng rẻ hơn không chạy code tuỳ ý). Chưa đo thời gian khởi động container trên máy dev.

## 2026-12-05 · So sánh Luna và Sonnet trên CRM thật: độ đúng ngang nhau (78% so với 77%), Sonnet đắt gấp ~34 lần mỗi lượt (LC-21) · loại: đánh giá, thay đổi

- Vấn đề: cần số đo trước khi chọn model cho vòng lặp agent. Hai cấu hình: `gpt-6-luna` Responses `medium` và `claude-sonnet-5-5` `medium`, cùng trần 40000 token lượt.
- Phương pháp: 43 câu rút từ 53 lượt thử `origin=test` (loại câu lặp), 45 lượt chạy kể cả chuỗi hỏi tiếp; 3 vòng, mỗi model 135 lượt; chấm mù 258 câu trả lời theo đáp án chuẩn từ CRM gọi thẳng. Chi tiết, bảng từng câu và cách tái lập: [báo cáo](../../reports/crm_model_compare_luna_sonnet_2026-12-05.md).
- Số đo: `dung` Luna 100/129, Sonnet 99/129; thêm `dung_so_co_van_de` 85% so với 88%; chi phí mỗi câu đúng 0,0015 so với 0,052 USD. Sonnet dừng `budget`/`plateau` 12/135 lượt (lặp ở t04, t22, t09, t29), Luna 0; token vào 23,7k so với 41,0k. Cả hai không lượt nào lỗi hạ tầng. Chấm chỉ do Claude, 43 câu: khác biệt vài điểm phần trăm nằm trong sai số.
- Phát hiện cho các vấn đề mở: LC-19 (khoảng ngày `last_contact_at` bị `compile_raw` đổi nên cả hai không đếm được "quá 30 ngày"); LC-6 (3 tin `waiting` đều đã bị nhân viên ẩn, cả hai model trả 3); LC-15 (Sonnet đếm portal bằng nguồn `Website/Account` ra 9, đúng là 40 theo `auth_users.ref_id`); t42 (cả hai nói khách chưa có số điện thoại vì chỉ xem `main_phone`). Cả hai hay ghi nhầm năm 2025.
- File: mới `evals/run_crm_model_compare.py` (run/sheet/report), `evals/crm_model_compare_cases.json`, `evals/crm_ground_truth.py` (21 nhóm truy vấn tay, chỉ đọc); test `tests/chatbot/test_crm_model_compare.py`, `test_crm_ground_truth.py` (14 ca, dữ liệu giả); `.gitignore` thêm `**/data/model_compare/` (trước đó `backend/data/` chưa bị ignore, file kết quả có tên khách).
- Kiểm chứng: 14 test mới đạt; chạy thật trên CRM `erp.qstcnc.com` bằng token của một tài khoản nhân viên (Toma chạy trong terminal, kết quả ở `backend/data/model_compare/`, không commit). Chưa chạy `pytest tests` đầy đủ sau khi thêm script.
- Ảnh hưởng contract/API/schema/cấu hình: không (chỉ script eval và `.gitignore`).
- Chưa kiểm / mở tiếp: người chấm thứ hai; guide `crm_query` chưa chỉnh cho Claude (Sonnet dò nhiều bước hơn); chưa đo `effort` khác hoặc model Claude khác; câu t18 (bảng `stock`) chưa có đáp án chuẩn; Toma/CRM xác nhận việc gửi dữ liệu CRM sang Anthropic (đợt này đã gửi khi chạy Sonnet trên CRM thật). Chọn model cho production: chờ Toma.

## 2026-12-05 · Đính chính LC-21: backend không khởi động với `AGENT_PROVIDER=anthropic` do dialect schema · loại: sự cố, thay đổi

- Vấn đề: lần khởi động đầu với cấu hình Claude, `registry.validate_for` ném `ToolConfigurationError: crm_query: RawQuery.filters[].value: union types are not supported by json_schema_basic`. Provider Claude khai báo nhầm dialect `json_schema_basic` (cấm union), trong khi tool Claude không strict nhận union. Test fake của mục LC-21 trước không dựng registry thật nên không bắt được lỗi này.
- Sửa: thêm dialect `json_schema_full` (chỉ bỏ `title`, `examples`; cho phép `anyOf`); `AnthropicProvider` khai báo dialect này. OpenAI giữ `openai_strict`, dialect `json_schema_basic` không đổi.
- File: `schemas/system/agent.py`, `tools/schema.py`, `providers/anthropic.py`; test `test_anthropic_provider.py::test_real_crm_query_schema_is_accepted_by_claude_dialect` (dùng `RawQuery` thật, kiểm cả việc dialect basic vẫn từ chối).
- Kiểm chứng: `pytest tests` → 1472 passed, 15 skipped. Chưa khởi động lại backend sau sửa, chưa gọi API Claude thật.
- Ảnh hưởng contract/API/schema/cấu hình: không đổi API; chỉ thêm một giá trị `SchemaDialect` nội bộ. Hành vi OpenAI không đổi.
- Chưa kiểm / mở tiếp: khởi động backend với Claude và chạy một lượt thật (lỗi khác có thể còn nằm ở lần gọi API đầu, ví dụ tên model hoặc tham số `thinking`/`output_config`).

## 2026-12-05 · Vòng lặp agent chạy được bằng model Claude (`AGENT_PROVIDER=anthropic`) (LC-21) · loại: quyết định, thay đổi

- Vấn đề: vòng lặp agent chỉ có `OpenAIProvider`; Toma muốn thử model Claude bằng API key riêng. Đây là bước 1 của kế hoạch chọn model theo người dùng (bước 2, 3: danh mục model và chọn theo request, chưa làm).
- Quyết định: Toma đồng ý thêm dependency `anthropic` (TR-08, 2026-12-05). Cấu hình cho cả server, chưa chọn theo người dùng. Mức thinking đi qua `thinking: adaptive` + `output_config.effort`, không dùng `budget_tokens` (model Claude đời mới trả 400 khi nhận `budget_tokens`; căn cứ: tài liệu skill claude-api). Chọn model nào để thử trước: chưa chốt, `AGENT_MODEL` để người vận hành đặt.
- File: `providers/anthropic.py` (mới: dịch message, `tool_use`/`tool_result`, giữ nguyên block thinking trong `continuation`, `cache_control` tự động, ánh xạ lỗi sang `TimeoutError`/`ProviderTransientError`); `core/config.py` (`AGENT_PROVIDER`, `ANTHROPIC_API_KEY`, kiểm khi khởi động); `main.py`; `core/pricing.py` (giá Claude); `schemas/system/run_context.py` (`ModelProvider.ANTHROPIC`); `requirements.txt`; test `tests/chatbot/test_anthropic_provider.py` (13 ca, client giả).
- Hành vi cần biết: `tool_choice="required"` thành `auto` (model đời mới từ chối `any`/`tool`; runner vẫn kèm ghi chú ép gọi tool). Ghi chú `system` giữa lượt thành message `user` có tiền tố. `usage.input_tokens` cộng cả phần đọc/ghi cache để `AGENT_TURN_INPUT_BUDGET` và bảng giá hiểu như với OpenAI. Chi phí chưa tính phí ghi cache (1,25 lần) nên hơi thấp. Chưa hỗ trợ Haiku 4.5 trở xuống (cần `budget_tokens`).
- Kiểm chứng: `pytest tests` (từ `backend/`, venv) → 1471 passed, 15 skipped; riêng `test_anthropic_provider.py` 13 passed. Chưa gọi API Anthropic thật, chưa chạy lượt CRM.
- Ảnh hưởng contract/API/schema/cấu hình: không đổi API; hai biến môi trường mới, mặc định `AGENT_PROVIDER=openai` nên hành vi hiện tại không đổi. Dữ liệu CRM sẽ tới Anthropic khi bật; chờ Toma/CRM xác nhận. Cần `AGENT_MAX_COMPLETION_TOKENS` từ 4000 (backend log cảnh báo nếu thấp hơn). `backend/.env.example` chưa thêm biến mới (đang có thay đổi chưa commit của người khác).
- Chưa kiểm / mở tiếp: chạy lượt thật và `run_crm_agent_eval.py` với Claude; đo token/lượt (số p50 18k hiện có đo trên gpt-4.1-mini); guide `crm_query` chưa chỉnh cho Claude; bước 2, 3 (danh mục model, chọn theo request, frontend).

## 2026-12-04 · Nút chọn khi hỏi lại: event SSE `choice`, `message.choice_ref` (D-017, G1 + G2) · loại: quyết định, thay đổi

- Quyết định: Toma duyệt theo đề xuất (D-017). Q1: `choice_id` = `history_id`. Q2: crm-agent đưa phương án vào `<session_state>`. Q3: pending không chặn của website hiện nút khi có ≥ 2 ứng viên. Q5: một cờ chung `CHAT_CHOICE_EVENTS_ENABLED`, mặc định tắt. Q4 (CRM frontend) để G4.
- Thay đổi backend:
  - `schemas/choice.py`: `ChoiceRef`, `ChoiceOut`, `ChoiceOptionOut`. `ChatMessageIn.choice_ref` tùy chọn, sai dạng thì bỏ (không 422). `MessageUser.choice_ref`, hai adapter chuyển tiếp.
  - `PendingChoice` và `PendingClarification` thêm `asked_history_id`. `RunState.chosen_option`.
  - `clarification/choice.py` (hàm thuần): `waiting_choice` (kiểm chủ facts), `resolve_choice_ref` (`absent`/`disabled`/`accepted`/`stale`/`unknown_key`), `choice_matches_answer`, `turn_choice_out`, `website_options` (nhãn bằng `display_name`).
  - `chat_service.py`: `_resolve_choice` trước pipeline/agent; `_collect_choice` sau khi trả lời. Ghi `turn_choice` và `snapshot["choice"]`. Trace gốc ghi `choice_ref_status`, `choice_options`, `choice_suppressed`.
  - `sse.py`: phát `choice` sau `sources`, trước `done`.
  - website: `ClarificationResumeStage` dùng `chosen_option.key`, không qua matcher. crm-agent: `render_session_state(chosen=…)` in dòng "đã bấm chọn"; `_clarify_limit` bỏ qua khi đã chọn; `merge_facts(history_id, chosen)`.
  - GET /history: trường `choice` (`turn_choice_info`).
- Thay đổi client:
  - `streamSse` thêm `onChoice`; `choiceRef` cho cả hai hàm stream.
  - Widget có `ChoiceButtons` (nút, "Khác…", chỉ lượt cuối bấm được, lượt cũ khóa); khôi phục `choice` từ lịch sử.
  - widget-backend `readChoiceRef` chuyển ref đúng dạng.
  - Quản lý luồng có nút chọn để chạy G3. Chi tiết hội thoại hiện "Nút chọn đã gửi" (chỉ xem).
- Tài liệu: `api_guidelines.md` (event, inbound, history, trace), `decisions.md` D-017, `deploy-rules.md` (cờ), README crm-agent và website-qa, thiết kế.
- Kiểm chứng:
  - `tests/chatbot/test_choice_events.py`: 17 test. Gồm schema, các trạng thái ref, nhãn, luật khớp câu trả lời, chỉ phát cho câu hỏi của lượt này, snapshot, `session_state`, `attempts`, end-to-end agent (Astro 6A → bấm 6AV), website (bấm phương án thứ 5 không gọi LLM; ref cũ hoặc cờ tắt đi đường văn bản), cờ tắt giữ SSE cũ.
  - `pytest tests` (backend): 1458 đạt, 15 bỏ qua.
  - widget-backend `npm test`: 23/23 (thêm test `choice_ref`).
  - `npm test` (gốc): 130/131. Lỗi sẵn có ở `Chatbot.test.jsx` (WU-17 status). Test nút chọn mới đạt sau khi giả cả hai hàm stream. Nguyên nhân suy ra (chưa đọc `.env`): môi trường test có `VITE_CHATBOT_CHANNEL=crm`, nên widget gọi `streamCrmChatbotResponse` thay vì hàm test WU-17 giả.
  - `npm run build` đạt. `npm run lint`: 1204 lỗi, bằng trước, file đã sửa không có lỗi mới.
- Lệch so với thiết kế:
  - Chưa thêm luật prompt "liệt kê đúng thứ tự `n`" (dựa vào `answer_rules` sẵn có, và `choice_matches_answer` chặn nút lệch).
  - Pending không chặn chưa có kiểu nút nhỏ hơn vì payload không mang `blocking`.
  - Chi tiết hội thoại ở Workspace chỉ hiện nhãn, không có nút.
- Chưa kiểm / mở tiếp:
  - Chưa bật cờ trên dev, chưa xem giao diện bằng trình duyệt (G3).
  - CRM frontend chưa biết contract (G4).
  - Chưa có ca eval.
  - Chưa commit.

## 2026-12-04 · Kế hoạch triển khai nút chọn khi hỏi lại; so với dừng rồi chạy tiếp · loại: đề xuất, kế hoạch

- Vấn đề: cần chốt cách làm cho thiết kế event `choice` / `choice_ref` (mục ngay dưới) và đánh giá có nên dừng tiến trình để hỏi rồi chạy tiếp hay không.
- Đề xuất mặc định cho các câu Q (chờ Toma):
  - Q1: `choice_id` = `history_id`.
  - Q2: đưa lựa chọn vào `<session_state>`, không cho code gọi tool trực tiếp.
  - Q3: có hiện nút cho pending không chặn của website, ở dạng gợi ý phụ, khi có ≥ 2 ứng viên.
  - Q5: một cờ chung.
- Bổ sung thiết kế: `choice_matches_answer`, chỉ gửi `choice` khi câu trả lời chứa ≥ 2 nhãn hoặc khóa của các phương án. Nếu không đạt thì không gửi, trace ghi `choice_suppressed`. Mục đích là chống lệch giữa nút do code dựng và câu hỏi do LLM viết.
- Dừng rồi chạy tiếp: chưa làm.
  - Cơ chế hỏi hiện nay là kết thúc lượt, câu hỏi nằm trong câu trả lời cuối, lượt sau chạy lại từ đầu với facts. Website đã nối lại từ `llm_raw`.
  - Dừng thật cần checkpoint vòng lặp có output tool thô (PII, kho mới, TTL). Một câu hỏi trải trên hai request phải làm lại history, usage, trace, lease, trần bước, token và deadline. Token mới phải khớp owner cũ. Context lúc chạy tiếp lớn hơn. Ước gấp 3–5 lần và chạm chat-platform.
  - Bước trung gian để sau: checkpoint nhẹ, chỉ lưu tên tool và argument bị mơ hồ.
  - Dừng đầy đủ làm cùng `crm_export` và LC-20 D.
- Kế hoạch ([thiết kế mục 12](../../reports/chat_choice_event_design_2026-12-04.md)):
  - G0: Toma chốt Q1–Q5, thêm dòng `decisions.md`.
  - G1: backend, một commit sau cờ `CHAT_CHOICE_EVENTS_ENABLED` (mặc định tắt). Gồm:
    - schema `ChoiceOut` / `ChoiceRef` và `asked_history_id`;
    - kiểm ref trong `chat_service.py`;
    - website dùng `key` trong `resume.py`;
    - crm-agent dòng "đã chọn" trong `prompts.py` và `state_update.py`;
    - event trong `sse.py`; `snapshot["choice"]` và GET /history;
    - `api_guidelines.md`, test.
  - G2: `streamSse` `onChoice`, widget, widget-backend, Workspace; so với mock bằng Playwright.
  - G3: bật cờ trên dev cho các ca trùng tên nhân viên, Astro 6A, đổi câu giữa chừng, nút cũ (`stale`), "bộ điều khiển A10"; mỗi ca 3–5 lần. Đo tỷ lệ nút khớp, `choice_suppressed`, số lượt hỏi lại, token; thêm ca eval.
  - G4: gửi contract cho CRM frontend; bật mặc định khi đạt ngưỡng (đề xuất nút khớp ≥ 95%, không hồi quy eval).
- Chưa kiểm / mở tiếp:
  - Toma chốt Q1–Q5 và ngưỡng bật cờ.
  - Rủi ro prompt đổi ở G1.6 (bài học LC-10), nên chạy eval hồi quy trước khi bật.
  - Code LC-18/19/20 A + C chưa commit, nên commit trước G1.

## 2026-12-04 · Thiết kế lựa chọn có cấu trúc khi hỏi lại: event SSE `choice`, `message.choice_ref` · loại: đề xuất

- Vấn đề: LC-20 A + C lưu `facts.pending_choice` nhưng câu hỏi lại vẫn chỉ là văn bản; người dùng phải gõ lại. Website (`PendingClarification`, `match_confirmation`) cũng vậy và chỉ hiểu số thứ tự 1–4, trong khi crm-agent có tới 6 lựa chọn. Không có nút chọn như chế độ hỏi của Claude/ChatGPT.
- Đề xuất (chờ Toma duyệt, chưa sửa code): [thiết kế](../../reports/chat_choice_event_design_2026-12-04.md).
  - Event `choice` gửi sau `sources`, trước `done`: `{choice_id, kind, source, question_type, options[n,label,key], allow_free_text}`. Dùng chung cho crm-agent (`final_reason=ambiguous`) và website (`confirm`/`choose`; `open` không gửi).
  - `ChatMessageIn.choice_ref {choice_id, key}` tùy chọn; `text` vẫn bắt buộc (nhãn đã bấm). Service kiểm tra với `asked_history_id` của lựa chọn đang chờ. Ref sai thì quay về đường văn bản, không thêm mã lỗi mới. Trace chỉ ghi `choice_ref_status`.
  - Website dùng thẳng `key` cho `patch_pending`. crm-agent đưa dòng "đã chọn" vào `<session_state>` (đề xuất) hoặc gọi tool trực tiếp.
  - Lưu `snapshot["choice"]` cho GET /history (không cần SQL). Widget, Workspace hiện nút và ô "Khác…"; widget-backend chuyển `choice_ref`. Cờ `CHAT_CHOICE_EVENTS_ENABLED`, mặc định tắt.
  - Không làm tạm dừng thật sự vòng lặp agent.
- Chưa kiểm / mở tiếp: Toma chốt Q1–Q5:
  - Q1: `choice_id` = `history_id`?
  - Q2: crm-agent đưa lựa chọn vào `<session_state>` hay gọi tool trực tiếp?
  - Q3: có hiện nút cho pending không chặn của website?
  - Q4: ai báo đội CRM frontend?
  - Q5: một cờ chung hay mỗi kênh một cờ?

  Phần code của LC-18/19/20 A + C cùng ngày chưa commit.

## 2026-12-04 · Trace đo message tool, họ tên ghép sẵn (LC-18), báo thiếu lượt phân trang (LC-19), lựa chọn đang chờ và trần hỏi lại (LC-20 A + C) · loại: thay đổi

- Vấn đề: thống kê cùng ngày không đo được output tool bị cắt (span không có trường); LC-18 ghép tên đảo ở câu trả lời; LC-19 phân trang 450 dòng với 4 lần gửi CRM; LC-20 không lưu lựa chọn của câu hỏi lại, không giới hạn số lần hỏi.
- Thay đổi:
  - `tools/base.py`: `ToolOutcome.render_message` trả `ToolMessage` (nội dung, `tokens`, `truncated`, `too_large`); `message_content` giữ API cũ. `agent/runner.py`: `_trace_tool_message` ghi `output_tokens`, `truncated`, `output_too_large` lên span `tool.*` của từng call (kể cả call gộp trùng, vượt trần), sau khi dựng message.
  - `tools/crm_query.py`: `with_full_names` thêm `<tiền tố>full_name` = "last_name first_name" khi chọn cả cặp, không đè cột thật (customers.full_name); guide dặn in họ tên bằng `full_name`.
  - `tools/crm_query.py`: `with_paging` thêm `pages_left`, `crm_queries_left` khi `has_more`, và `paging_hint` (đếm bằng aggregate hoặc lọc thêm, không phân trang tiếp, kể cả song song) khi số trang còn lại vượt số lần gửi CRM còn lại; đọc bộ đếm sau khi chờ CRM nên call song song thấy số thật. Span có `pages_left`/`crm_queries_left` khi có chỉ dẫn. Khoá rỗng không gửi LLM.
  - `schemas/system/facts.py`: `ChoiceOption`, `PendingChoice`, `ToolMemory.choice`, `SessionFacts.pending_choice`, `turn_choice`, `MAX_CHOICE_OPTIONS=6`, `MAX_CHOICE_ASKS=2` (đặt tên khác `MAX_CLARIFY_ATTEMPTS` của website). `docs_memory` lấy `clarification.candidates`; `query_memory` lấy người còn hoạt động khi tra tên ra nhiều người (nhãn họ tên, key username hoặc user_id; không email/SĐT). `merge_facts` (`next_choice`): ghi khi lượt kết thúc `ambiguous`, xoá khi không; cùng tập lựa chọn thì `attempts` + 1. `render_session_state` luôn in lựa chọn kèm luật khớp số/tên/mã.
  - `agent/runner.py`: lượt `ambiguous` với đúng tập lựa chọn đã hỏi 2 lần thì chèn `CLARIFY_LIMIT_NOTE` sau `final_step_note` (không hỏi nữa, liệt kê lựa chọn kèm mã); root span `clarify_limit`.
  - Tài liệu: README (bảng Tool, đoạn hỏi lại, facts, log runtime), `api_guidelines.md` (thuộc tính span tool, `clarify_limit`).
- Kiểm chứng: `tests/chatbot/test_agent_trace_names_paging_choice.py` (13 test: số đo message và span, họ tên qua join, không đè cột thật, chỉ dẫn phân trang, lựa chọn từ hai tool, sống một lượt, đếm lần hỏi, đổi nhân viên, round-trip state cũ, trần hỏi lại trong runner); thêm assert số trang vào `test_crm_query_tool.py`. `pytest tests` (backend) → 1441 đạt, 15 bỏ qua. Frontend (không đổi): `npm test` 129/130, lỗi sẵn có ở `src/chatbot/Chatbot.test.jsx` (event status WU-17); `npm run lint` 1204 lỗi sẵn có; `npm run build` đạt.
- Chưa kiểm / mở tiếp: chưa chạy lượt thật trên CRM dev (LLM có làm theo `paging_hint`, dùng `full_name`, chọn đúng lựa chọn hay không); chưa có ca eval cho LC-19/LC-20; LC-20 B (bảng thuật ngữ) và D chưa làm; tên thuộc tính `output_tokens` trên span tool trùng tên với token LLM, giao diện trace hiện nhãn "Token ra".

## 2026-12-04 · Kế hoạch khắc phục phần hỏi lại của agent (LC-20) · loại: đề xuất

- Vấn đề: agent hỏi lại qua tín hiệu tool (`product_docs_ask` `needs_clarification`; `crm_query` tra tên ra hơn một nhân viên còn hoạt động → `ambiguous`) và khung bước chốt khi dừng sớm; lượt sau hiểu câu trả lời qua history 3 lượt, `facts.pending_reason` và `ordinal`. Không có trạng thái hỏi lại như website (`PendingClarification`, `clarify_attempts`): lựa chọn model không được lưu (`docs_memory` chỉ ghi tóm tắt), không giới hạn số lần hỏi, không phát hiện từ mơ hồ trước khi truy vấn (LLM tự chọn cách hiểu và không nêu, vd so 4 ngày tháng 12 với cả tháng 11). Lượt `ambiguous`: 2/82 test, 3/121 live.
- Đề xuất (chờ Toma duyệt, chưa sửa code):
  - A. `SessionFacts.pending_choice` {kind model/person, source_tool, options ≤ 6 gồm số thứ tự, nhãn, key, asked_turn, attempts}: chỉ code ghi từ output tool khi `ambiguous`, sống một lượt; `<session_state>` liệt kê lựa chọn và luật "khớp số/tên/mã → gọi lại tool với key; không khớp → câu hỏi mới". File: `schemas/system/facts.py`, `tools/product_docs.py` (`docs_memory`), `tools/crm_query.py` (`query_memory`), `clarification/state_update.py` (`merge_facts`), `agent/prompts.py` (`render_session_state`).
  - B. Nêu cách hiểu thay vì luôn hỏi: bảng thuật ngữ mặc định (khách mới = `created_at` trong kỳ; "tháng này" = đầu kỳ tới hôm nay; so với kỳ trước cùng số ngày; "đang phụ trách" = được gán và người phụ trách còn hoạt động; "lâu chưa liên hệ" nêu riêng khách chưa từng liên hệ) đặt trong ghi chú bảng của `crm_schema`; `answer_rules` thêm "nêu kỳ và điều kiện chính đã áp" (dựa trên `applied`).
  - C. Hỏi lại cùng tập lựa chọn lần thứ hai (`attempts` = 2) thì runner chèn chỉ dẫn không hỏi tiếp, liệt kê lựa chọn.
  - D. Khi có xuất file/job báo cáo: dùng lại A với `kind: confirm` để người dùng duyệt kế hoạch trước khi chạy.
- Eval đề xuất (mỗi ca 3–5 lần): Astro 6A → "2"; trùng tên nhân viên → "người thứ 2"; đang chờ chọn mà hỏi câu khác; hai lần không khớp không hỏi lần ba; "khách mới tháng này so tháng trước" nêu kỳ và so cùng số ngày; hồi quy không hỏi thừa. Thứ tự: A + C (code, test fake) → B (prompt, eval hồi quy kỹ, bài học LC-10) → D cùng `crm_export`.
- Ghi nhận thêm: facts đã ghép nhãn `last_name first_name` đúng (`crm_query.py` `_row_entity`); LC-18 chỉ ở câu trả lời của LLM, hướng sửa nên là output tool trả sẵn cột họ tên đã ghép thay vì thêm luật vào guide.
- Chưa kiểm / mở tiếp: Toma chốt bảng thuật ngữ, trần 2 lần hỏi, lựa chọn sống một lượt, có cần cờ riêng cho A; chưa kiểm `ClarificationResumeStage` trong pipeline của `product_docs_ask` có tác dụng trên kênh CRM không.

## 2026-12-04 · Đính chính LC-19: lượt "lâu chưa liên hệ" phân trang, không gửi lặp cùng query · loại: kiểm chứng, đính chính

- Đính chính mục "Đính chính: phiên thử có 18 lượt…" bên dưới: trace lượt `6a0fb5de` (04/12 07:02) có `offset` 0 (bước 2), rồi 6 `crm_query` song song ở bước 3 với `offset` 50, 100, 150 (mỗi lần 50/450 dòng), `offset` 200, 250 bị chặn "tối đa 4 lần gửi CRM mỗi lượt", call thứ 6 bị chặn "tối đa 6 lần gọi". Các call khác nhau ở `offset`, không trùng; mục cũ đọc thiếu trường `offset`.
- Lỗi thật là chiến lược: mọi call chỉ lọc `last_contact_at not_null`, không áp ngưỡng 30 ngày; kéo danh sách 450 dòng (cần 9 trang, trần 4) thay vì `aggregate` có lọc ngày (CRM gọi thẳng: 404 khách quá 30 ngày, 120 chưa từng liên hệ); bước chốt 20,5k token. Câu trả lời nêu "chưa đầy đủ", không sai dữ liệu nhưng không trả lời được câu hỏi; trace không ghi `order_by` nên không biết 200 dòng có phải khách lâu nhất.
- Hướng sửa thay thế "cấm lặp query y hệt" (chờ Toma): guide đưa ngưỡng thời gian vào filter/`date_range`, câu "bao nhiêu/nào" có `total` lớn thì đếm trước rồi liệt kê top N theo thứ tự có nghĩa; output tool báo khi số trang còn lại vượt số lần gửi còn lại. Chưa kiểm `crm_query` nhận `lt` trên cột ngày hoặc `date_range` theo `last_contact_at`.

## 2026-12-04 · Thống kê `final_reason` và token của lượt CRM: trần 40000 token/lượt là giới hạn thực sự · loại: đo, đánh giá

- Vấn đề: cần số liệu trước khi bàn nới hay siết ngưỡng (trần token lượt, số bước, số lần gọi tool, trần output tool).
- Kiểm chứng: đọc (chỉ SELECT) `chat_history` kênh `crm` và span trong `chat_traces`: 82 lượt `origin=test` (29/11–04/12), 121 lượt `live` (20/11–02/12). `input_tokens` của lượt là tổng các lần gọi LLM, cùng đại lượng với `AGENT_TURN_INPUT_BUDGET`.
- `final_reason` test: `answered` 74, `plateau` 4, `ambiguous` 2, `budget` 2. Live: `answered` 81, `plateau` 7, `budget` 6, `limit` 5, `ambiguous` 3, không có trường 19 (chưa kiểm từng lượt); 2 lượt `error`.
- Token/lượt: test trung bình 19,1k, p50 17,5k, p90 30,4k, max 44,5k (33 lượt > 20k, 10 > 30k, 3 > 40k); live trung bình 19,5k, p90 30,3k, max 43,9k. Mỗi lần gọi LLM p50 5,5–6,3k, p90 ~8,3k (max 20,5k test). Phần lấy từ cache trung bình 67% (test), 55% (live), nhưng trần đếm cả phần cache.
- Bước và tool: gọi LLM trung bình 2,8/lượt (max 5 test, 6 live); gọi tool trung bình 1,9 (max 8 test, 6 live). `crm_query` lỗi `tool_invalid_args` live 19/119, test 2/61. Thời gian p50 ~7,7 s, p90 ~13,8 s, max 27 s.
- Đánh giá: ~8k token mỗi lần gọi nên 40k chỉ đủ khoảng 5 lần gọi; mọi lượt `budget` có 4–5 lần gọi, 35–44k. Câu đơn giản "Hiện có bao nhiêu nhân viên sales? Ai?" dừng `budget` ở 40,5k sau một lỗi argument; "Trong số đó ai phụ trách nhiều nhất?" gọi lại `crm_schema` ở bước 3. Trần chỉ kiểm sau bước tool nên bước chốt có thể vượt (lượt "lâu chưa liên hệ" 44,5k, `answered`). Lượt đó có 6 `crm_query` song song trong cùng bước 3, 3 lần bị `tool_call_limit` (LC-19). Lượt dừng `budget` ở 40,5–41,2k cho thấy môi trường thử đang chạy trần 40000, khác 30000 ghi trong STATE (suy ra từ số liệu, chưa xem cấu hình).
- Chưa kiểm / mở tiếp: span tool không ghi kích thước output và cờ `truncated`, nên chưa đo được trần `AGENT_TOOL_OUTPUT_TOKENS`. Hướng chờ Toma: giảm token mỗi lần gọi (system prompt + guide) trước khi nâng trần, hoặc chỉ đếm phần không lấy từ cache; thêm `output_tokens`/`truncated` vào span tool; chặn query trùng trong lượt (LC-19). Không sửa code.

## 2026-12-04 · Đính chính: phiên thử có 18 lượt dữ liệu CRM, và đánh giá query/bảng LLM dựng (LC-19) · loại: kiểm chứng, đánh giá

- Đính chính mục "Đối chiếu 24 lượt…" ngay dưới: số đúng là **18 lượt** dữ liệu CRM (đếm sai lúc ghi). Kết quả đúng: 14 lượt đúng hoàn toàn (đúng bảng, đủ dữ liệu, kết luận đúng); 2 lượt đúng số nhưng có vấn đề (sales: tên đảo, LC-18; "lâu chưa liên hệ": xem LC-19); 2 lượt kết luận thiếu căn cứ (khách đã gộp, LC-17; lead→official: không chạy `crm_query` nào).
- Kiểm chứng: đọc metadata span `tool.crm_schema` và `tool.crm_query` trong `chat_traces` của 18 lượt (file audit `CRM_QUERY_AUDIT_FILE` chỉ có dữ liệu 2026-11-27, không có 04/12). Bảng và cột LLM chọn đúng ở 16/18 lượt; query tổng hợp (`aggregate`) trả đủ; query danh sách có `total` bằng `returned` ở mọi lượt trừ một.
- LC-19: câu "lâu chưa liên hệ" gọi 4 lần cùng một query (`customers`, `last_contact_at not_null`, limit 50, không `offset`, không `date_range` theo `last_contact_at`) và nhận cùng 50/450 dòng; lần 5–6 bị chặn (4 lần tới CRM mỗi lượt). Câu lead→official gọi `crm_schema` bảng `leads` (không tồn tại) rồi `customers`, lần 3 bị `tool_call_limit`, không có `crm_query`; kết luận "không xác định" đúng với CRM nhưng không dựa trên truy vấn.
- Kiểm thêm: không có trạng thái khách mang nghĩa "lost" trong `customer_statuses`; `goods_issues` trống hoàn toàn nên `product_ownerships` là nguồn duy nhất cho câu "bán". Hai điều này xác nhận lựa chọn bảng của agent ở câu `lost` và câu model bán.
- Chưa kiểm / mở tiếp: trace không ghi `order_by` và giá trị filter nên chưa xác nhận từng giá trị (vd `customer_type eq lost`); bật `CRM_QUERY_AUDIT_LOG` có thời hạn nếu cần. LC-19 chờ Toma xem xét hướng sửa (guide: khi `total` > `returned` thì lọc theo ngày hoặc phân trang, không gọi lại y hệt). Không sửa code.

## 2026-12-04 · Đối chiếu 24 lượt thử CRM với CRM: 21 khớp số liệu, 3 lượt kết luận hoặc trình bày chưa đúng (LC-17, LC-18) · loại: kiểm chứng, đánh giá

- Vấn đề: cần biết câu trả lời của agent trong lượt thử Quản lý luồng (`chat_history.origin='test'`, kênh CRM, phiên `53962a25`, 04/12 06:48–07:12 UTC) có đúng dữ liệu CRM không.
- Kiểm chứng: đọc 24 lượt từ `chat_history` (chỉ SELECT) rồi truy xuất lại bằng `CrmReportClient` với token CRM của người dùng (biến môi trường, không lưu). Số liệu khớp: khách mới (7; so tháng trước 24), người phụ trách (3/3/1 chưa gán; nhận nhiều nhất 2/2), sales (2 đang hoạt động; 271 và 81 khách), admin (5), `lost` (0), phiếu hỗ trợ (0), tin nhắn chờ (3), model bán (3 model × 1), máy tồn (không có), 450 khách có liên hệ. Câu lead→official trả "không xác định" là hợp lý: 600 log gần nhất của `customer_logs` không ghi đổi `customer_type`.
- LC-17: câu khách trùng đã gộp trả "không có" dựa trên hành động log `customer_merge`, nhưng CRM không có loại hành động đó (9 loại) và dataset `customers` tự loại bản ghi đã gộp. Đúng ra phải trả "chưa xác định được" (cùng họ LC-11).
- LC-18: câu liệt kê sales ghép tên theo `first_name last_name`, ra "Hiếu Nguyễn Ngọc" thay vì "Nguyễn Ngọc Hiếu" (lượt có một lần `tool_invalid_args`, dừng `budget`). Các câu khác ghép đúng.
- Ghi nhận thêm: so tháng mới (4 ngày) với tháng trước (cả tháng) rồi kết luận "giảm 70,8%" thiếu công bằng; 3 tin nhắn chờ đều đã bị nhân viên ẩn (LC-6); câu "lâu chưa liên hệ" bị `tool_call_limit` 4 lần nên không nêu tổng 404 khách quá 30 ngày; câu lead→official gọi `crm_schema` 3 lần (LC-13); câu admin và câu nhận khách in email nhân viên (LC-12).
- Chưa kiểm / mở tiếp: chỉ quét 600 trong khoảng 665 log, chưa loại hẳn log cũ ghi gộp; chưa tính số khách 1–4/11 để so cùng kỳ; 19 lượt 02/12 hỏi tài liệu không đối chiếu CRM. LC-17, LC-18 chờ Toma xem xét hướng sửa (guide hoặc kiểm hành động tồn tại trước khi kết luận "không có"). Không sửa code.

## 2026-12-02 · Output `product_docs_ask` bỏ trường `visual` · loại: thay đổi

- Gỡ lớp ảnh thử ([website-qa LOG](../website-qa/LOG.md)): `tools/product_docs.py` và `agent/setup.py` trở về bản commit, README bỏ dòng `DocsSource.visual`. Kiểm chứng: `pytest tests` → 1428 đạt.

## 2026-12-02 · README ghi trường `visual` của `product_docs_ask` · loại: tài liệu

- Bảng Contract trong README thêm `DocsSource.visual` (tùy chọn, chỉ có ở lượt thử Quản lý luồng bật gói ảnh). Code giữ nguyên.

## 2026-12-02 · CRM đạt 12/13 câu ảnh với hybrid_natural · loại: kiểm chứng

- Kiểm chứng: dùng cùng kho 767 mục và chỉ thử tool tài liệu trong Quản lý luồng. [Báo cáo](../../reports/flow_visual_trial.md#thử-bộ-chọn-hybrid_natural).
- Chưa kiểm / mở tiếp: lượt hỏi cặp driver B/C F10T còn thiếu ảnh.

## 2026-12-02 · CRM bỏ sót 3 ảnh trong bộ câu hỏi tự nhiên · loại: đánh giá, kiểm chứng

- Kiểm chứng: 10/13 lượt qua Quản lý luồng đạt. Thiếu ảnh vị trí cổng F86, Feed Hold 6AH và ZERO ALL F10T. [Báo cáo](../../reports/flow_visual_trial.md#kiểm-thử-câu-hỏi-tự-nhiên-trên-kho-767-mục).
- Chưa kiểm / mở tiếp: tập câu nhỏ dùng lại từ Website. Đợt này chỉ thử tool tài liệu trên backend riêng.

## 2026-12-02 · CRM thử kho 767 mục bằng màn hình System F54 · loại: kiểm chứng

- Kiểm chứng: một lượt thật qua Quản lý luồng chọn ảnh 648, tải PNG, trích [S1] và gửi 0 crop. [Báo cáo](../../reports/flow_visual_trial.md#đối-chiếu-788-vùng-ảnh-và-bổ-sung-kho-thử).
- Chưa kiểm / mở tiếp: bộ truy vấn CRM trên các mục vừa bổ sung.

## 2026-12-02 · CRM thử hiển thị phím Page Down do doc-ingest cắt · loại: kiểm chứng

- Kiểm chứng: một lượt gọi thật qua Quản lý luồng chọn Page Down Astro 6AH, tải PNG, trích [S1] và gửi 0 crop. [Kết quả](../../reports/flow_visual_trial.md#thử-quy-tắc-cắt-ảnh-phím-tự-động).
- Chưa kiểm / mở tiếp: các câu CRM khác về ảnh phím tự động. Chat CRM chính giữ cấu hình hiện tại.

## 2026-12-02 · CRM thử hiển thị mặt trước ASTRO 6AV · loại: kiểm chứng

- Kiểm chứng: một lượt thật trong Quản lý luồng dùng kho 358 mục, chọn ảnh 271 từ PDF 6AV, trích [S1] và gửi 0 crop. [Kết quả](../../reports/flow_visual_trial.md#thử-kho-ảnh-astro-6av-đã-duyệt).
- Chưa kiểm / mở tiếp: các tình huống CRM khác của ASTRO 6AV. Chat CRM chính giữ cấu hình hiện tại.

## 2026-12-02 · Bộ chọn ảnh thử dùng chung nhận cặp Driver B/C · loại: thay đổi

- Kiểm chứng: bộ chọn dùng chung và endpoint Website đã kiểm kho 239 mục. Nhánh CRM thử dùng caption và ảnh nguồn như trước. [Kết quả](../../reports/flow_visual_trial.md#rà-lại-13-mục-ảnh-tạm-giữ-và-ghi-nhận-astro-6av).
- Chưa kiểm / mở tiếp: lượt CRM thật riêng cho kho 239 mục.

## 2026-12-02 · CRM thử hiện sơ đồ lắp đặt F54 đã thu hồi · loại: kiểm chứng

- Kiểm chứng: C mở rộng qua Quản lý luồng hiện sơ đồ tổng quan F54 có nguồn, 0 crop gửi model qua `product_docs_ask`. C cũ bỏ qua ảnh ở cùng câu. [Kết quả](../../reports/flow_visual_trial.md#thu-hồi-và-bổ-sung-ảnh-sau-rà-toàn-bộ-manual).
- Chưa kiểm / mở tiếp: phạm vi thử CRM mới chỉ có câu lắp đặt F54. Chưa áp dụng gói mở rộng vào chat CRM chính.

## 2026-12-02 · CRM thử hiển thị ảnh F54 qua ba bộ chọn · loại: kiểm chứng

- Kiểm chứng: qua endpoint Quản lý luồng, câu hỏi mặt sau F54 hiển thị mục 228 ở cả A, B và C, gửi 0 crop qua `product_docs_ask`. [Kết quả](../../reports/flow_visual_trial.md#phép-thử-abc-ngày-2026-12-02).
- Chưa kiểm / mở tiếp: các câu CRM về hình kỹ thuật khác vẫn cần đánh giá khi mở rộng thử nghiệm.

## 2026-12-01 · CRM thử truy xuất ảnh của Astro 6AVE · loại: kiểm chứng

- Kho ảnh thử mở rộng sang 10 manual. Qua cổng 5173, CRM tra tài liệu, trích nguồn và hiện ảnh mặt sau 6AVE qua product_docs_ask. URL ảnh trả 200 và trace ghi 0 ảnh gửi model.
- Chưa kiểm / mở tiếp: kiểm phạm vi áp dụng theo biến thể khi duyệt. Xem [runbook](../../reports/flow_visual_trial.md).

## 2026-12-01 · Nguồn ảnh thử qua product_docs_ask · loại: thay đổi

- Lượt CRM thử dùng caption và nhãn gắn nguồn từ gói ảnh public; ảnh được hiện theo trích dẫn.
- Cấu hình và câu kiểm thử trong [runbook](../../reports/flow_visual_trial.md).

## 2026-12-01 · Trace Responses và kiểm Luna medium qua tool mẫu · loại: kiểm chứng, thay đổi

- `llm.chat_tools` ghi `api` và `reasoning_effort` theo payload gửi đi. Test HTTP mô phỏng kiểm các mức `low` và `medium`.
- Lượt gọi OpenAI thật qua Responses ở mức `medium` chạy tool `echo` giả lập và trả đúng mã mẫu sau hai lời gọi model. Chưa gọi `crm_schema`/`crm_query` của CRM dev vì thiếu `CRM_EVAL_ACCESS_TOKEN`.

## 2026-12-01 · Tool tài liệu dùng khung phân tích v2 · loại: thay đổi

- Khung dùng chung với [Website](../website-qa/LOG.md). Test backend kiểm phiên bản mặc định. Chưa kiểm trên môi trường CRM đang chạy.

## 2026-12-01 · Tool tài liệu nhận alias thương mại và bốn bản Astro 6A · loại: thay đổi

- `product_docs_ask` dùng bộ nhận diện chung với [website-qa](../website-qa/LOG.md). Hồi quy kiểm kết quả làm rõ có đủ bốn mã và tên hiển thị của hai bản EtherCAT. Chưa kiểm trên CRM đang chạy.

## 2026-11-30 · Tra cứu tài liệu CRM dùng tên Astro đã chuẩn hóa · loại: thay đổi

- `product_docs_ask` dùng danh mục của [website-qa](../website-qa/LOG.md); danh sách theo giao tiếp gộp mục trùng `10i`/`10iV`. Kiểm chứng bằng test tool trả đúng hai lựa chọn Astro 6A và hồi quy danh mục theo giao tiếp. Chưa kiểm trên CRM đang chạy.

## 2026-11-30 · Responses API và phép đo Luna low/medium · loại: thay đổi, kiểm chứng

- Vấn đề Luna qua Chat Completions cần `none` để gọi tool. Cần đo `low` và `medium` qua Responses trên cùng bộ câu, prompt và giới hạn.
- `core/config.py`, `main.py` và `providers/openai.py` thêm `AGENT_OPENAI_API=responses` cho vòng lặp CRM, mặc định `chat_completions`. Runner chuyển tiếp item của lần gọi tool trong bộ nhớ để provider ghép qua `call_id` với `store=false`.
- `evals/compare_agent_models.py` nhận `--efforts low medium`, báo tỷ lệ đạt, số bước, p50/p95, token suy luận và chi phí ước tính trên mỗi ca đạt. `core/pricing.py` thêm giá Standard của Luna.
- Test mô phỏng trong `test_openai_responses.py` kiểm `low`, `medium`, phát lại item đã mã hóa, ghép kết quả tool và bỏ qua tool call chưa hoàn tất. `pytest tests` đạt 1388, bỏ qua 14, với cấu hình cờ tính năng của bộ test. `check_ai_docs.py` đạt.
- HTTP/SSE và schema database giữ nguyên. Trace có thêm `reasoning_tokens` nếu OpenAI trả số đo. Còn mở phép đo A/B trên CRM dev trước khi chọn mức suy luận cho triển khai.

## 2026-11-28 · P4: kiểm nguồn gốc và loại định danh trong filter `crm_query`, chế độ `log` mặc định; `enforce` chặn đúng 2/2 lỗi định danh đo được (P4) · loại: thay đổi, kiểm chứng

- Vấn đề: bịa UUID khách (1.3), username tự suy từ họ tên (1.5), id phiếu dùng làm id khách (3.3) cho kết quả rỗng rồi bị diễn giải thành "không có dữ liệu".
- Quyết định (Toma, 2026-11-28): P4 nằm trong `crm_query`, chỉ `eq`/`in` trên cột uuid và `username`; nguồn phải ở trường định danh có cấu trúc và khớp loại cột đích; đo ở `log` trước, chưa đặt `enforce` mặc định. LC-14 (tool riêng `crm_model_sales`)
  đã duyệt hướng nhưng chờ Toma chốt khách nội bộ và cách trả đồng hạng khi vượt trần output; chưa làm trong lần này.
- Thay đổi: `reporting/raw/provenance.py` (loại định danh của cột, thu bằng chứng từ output/facts/tin nhắn, kiểm filter, thông báo không có giá trị); `tools/crm_query.py` (gắn kiểm sau compile, trước khi gọi CRM; `QueryTurnState` giữ bằng chứng và
  điều đang bị chặn theo `dataset:cột`; lỗi `crm_identifier_unverified` sửa được); `ToolSpec.final_note` + `AgentRunner._tool_notes` (nhắc một lần trước khi nhận câu trả lời và ở bước chốt, theo dõi riêng không dùng `unrepaired` nên query khác thành công
  không xoá dấu hiệu); `core/config.py` `CRM_IDENTIFIER_GUARD` (`off`/`log`/`enforce`, mặc định `log`), `agent/setup.py`, `audit.py` (`identifier_check`).
- Kiểm chứng: `tests/chatbot/test_identifier_guard.py` 21 test (loại cột, nguồn từ output/facts/tin nhắn, `in` từng phần tử, `log`/`off`, chặn rồi tra lại, nhắc ở runner); `pytest tests\chatbot` → 780 passed, 6 failed có sẵn (psycopg/ProactorEventLoop).
  Chạy thật (harness ngoài repo): `log` 76 query/1 đánh dấu (`customers.id` nhận id phiếu, 3.3, đúng); `enforce` 48 query/2 chặn (1.3 bịa UUID, 3.3), 0 chặn nhầm. Lượt bị chặn trả "chưa xác định được" thay vì "không có"; 1.3 chưa phục hồi hết vì
  hết 30000 token/5 bước sau lần tra lại. Dữ liệu CRM đổi trong ngày (34 → 37 máy bán tháng 11): đáp án vàng cần chạy lại trước khi so.
- Ảnh hưởng contract/cấu hình: mã lỗi tool mới `crm_identifier_unverified` (`api_guidelines.md`, README), biến mới `CRM_IDENTIFIER_GUARD` (README, `deploy-rules.md`); chưa có dòng trong `.env.example` (file bị chặn đọc).
- Chưa kiểm / mở tiếp: ca khách thứ N, đổi nhân viên giữa phiên, username qua join, UUID người dùng gõ, cột uuid chưa biết đích (có test giả, chưa có lượt thật); 1.5 và 1.3 phiên liên tục không tái hiện lỗi gốc ở lần chạy `log`; chưa chặn trường hợp query song song phụ thuộc nhau ở cùng bước (query phụ thuộc bị chặn, LLM tra lại ở bước sau).

## 2026-11-28 · Đo danh mục 116 bảng có mô tả và khối quy tắc role: danh mục chọn đúng bảng hơn nhưng +32–41% token và dừng `budget`; khối role tra tên đúng, đếm nhân viên sai (LC-11, LC-12, LC-15, LC-16) · loại: kiểm chứng, đánh giá

- Vấn đề: LLM chọn bảng chỉ từ tên bảng và vài dòng guide; mô tả CRM chỉ hiện sau `crm_schema`. Cần biết danh mục có mô tả có chọn đúng hơn không và quy tắc phân biệt nhân viên/khách/đại lý có áp dụng nhất quán không.
- Quyết định (Toma, 2026-11-28): giữ 30000 token và 5 bước; chỉ đo, không sửa code; lặp 1 lần, ca chênh lệch mở rộng 3 lần. Nghiệp vụ chốt: role `customer` = khách portal, `agent_admin` = đại lý bán hàng (không phải khách, không phải
  nhân viên), nhân viên = có role trong danh sách nội bộ duyệt (đề xuất 10 mã, chờ Toma duyệt), một predicate cho đếm và tra tên; "nhân viên sales" = role sales, người phụ trách khách/người hỗ trợ = mọi role; khách = `customers`.
- Kiểm chứng (CRM dev, `AgentRunner` thật, ~210 lượt kể cả ~20 lượt loại do lỗi harness, ước ~1,3 USD): xem [báo cáo](../../reports/crm_agent_catalog_roles_2026-11-28.md). Chọn bảng: V0 19/24 chạm bảng đích, V1 (danh mục) 24/24,
  V2 (danh mục, bỏ định tuyến tay) 18/24 (C1 0/3, C10 0/3); token V1 +32–41%, `budget` 6/24 so với 0/24; hồi quy 23 câu V0 và V1 đều 14/2/7 (V1 `budget` 7/23). Role: V3 đúng 3/3 tra tên (R3, R4, R11, R12) và số tài khoản portal (R9a),
  sai đếm nhân viên (R1 50 so với 10, 3/3) và chỉ số portal 2, 3 (R9b, R9c).
- Phát hiện: mô tả CRM đủ nghĩa nhưng không thay được guide tay; phần lớn sai không do chọn bảng (khách của phiếu C2 0/9, C4 mất đồng hạng, số khách portal, tin nhắn chờ do LC-6). 1.3 đúng ở lịch sử đóng băng, sai khi phát lại cả phiên.
  `builder` không có trong `business_fields` (là giá trị chữ của `contact_messages.business_field`). Số bảng dùng được là 116; CRM có 16 bảng mới chưa có trong index tĩnh. Đáp án của LLM gần như tất định (cùng token khi lặp).
- File: chỉ tài liệu (báo cáo mới, STATE, LOG, current-state); không đổi code. Harness, CRM giả, danh mục và dữ liệu thô ở scratchpad ngoài repo.
- Chưa kiểm / mở tiếp: danh mục rút gọn hoặc tìm bảng phía server; trần token riêng (không thử 40000/6 bước theo quyết định); ca 2.6→2.7 phát lại và hồi quy LC-13 chưa chạy; quy tắc đếm nhân viên cần cơ chế chắc hơn khối guide
  (ghi chú `user_roles` hoặc lọc mặc định phía code, cần Toma duyệt); tệp audit `true` (PII) chưa xử lý; token CRM coi là đã lộ.

## 2026-11-28 · Gỡ `shape` (LC-10) khỏi thay đổi, giữ LC-9; guide `crm_query` định tuyến "khách liên hệ về vấn đề gì" tới `contact_messages` (LC-11) · loại: quyết định, thay đổi, kiểm chứng

- Quyết định (Toma, 2026-11-28): bỏ phần `shape` khỏi commit LC-9 và đưa cấu hình facts về mức trước LC-10: giữ tối đa 5 lookup, in 2, ngân sách `<session_state>`
  500 token (800 chỉ để chứa `shape`; giữ sẽ thêm một khác biệt prompt khi kiểm lại LC-9). Căn cứ: A/B ngay dưới (1.3 bỏ tool 5/5 khi bật `shape`, không lợi ở 2.4).
- Thay đổi: gỡ `SessionLookup.shape`, `lookup_shape`, `_SHAPE_RULE`, `LOOKUP_LINES`, `_PENDING_NOTE` bản mới và các test LC-10; `MAX_LOOKUPS` 5, `SESSION_STATE_TOKENS` 500.
  `facts`, `schemas/system/facts.py`, `tools/crm_query.py` (ngoài guide) và `test_agent_session_facts.py` về đúng bản HEAD. LC-9 (`runner.py`, luật bước chốt `applied`, câu sửa lỗi ở `prompts.py`) giữ nguyên.
  LC-11: thêm vào `CRM_QUERY_GUIDE` dòng định tuyến: nội dung/vấn đề khách liên hệ → `contact_messages` (filter `customer_id`, select `message`, `services`, `business_field`, `created_at`)
  và `customers.notes`, không kết luận "không có dữ liệu" khi chưa tra; `activities`/`customer_logs` tách riêng. Chưa thêm cơ chế bắt buộc tra CRM: `requires_call` chỉ xét lượt chưa có tool call
  nên một lần `crm_schema` đủ để bỏ qua; nếu thêm, tiêu chí đạt phải là đã chạy truy vấn dữ liệu phù hợp, không phải đã gọi tool bất kỳ.
- Kiểm chứng: `pytest` các file `test_crm_query_tool`, `test_agent_lc_fixes`, `test_agent_loop_control`, `test_agent_session_facts` → 146 passed; `pytest tests\chatbot` → 759 passed, 6 failed có sẵn
  (cùng 6 lỗi psycopg/ProactorEventLoop). Chạy thật ca 1.3 (lịch sử đóng băng từ lần chạy sau LC-9/10, trước khi gỡ `shape` ghi trong lookup, 5 lần): 5/5 gọi `crm_query` tới
  `contact_messages` (một số lần kèm `customers.notes`) và nêu đúng nội dung (bộ CNC retrofit); trước đó 0/15 lượt tra đúng nguồn.
- Chưa kiểm / mở tiếp: mới 1 lịch sử và 5 lần, chưa chạy lại 23 câu để xem guide mới có hồi quy ở câu khác; ca 2.4 sau khi gỡ `shape` chưa đo lại; LC-14 (đồng hạng/bán 0), 2.6→2.7, LC-12, LC-13.
  Tệp audit `true` (gốc repo, chứa PII, chưa trong `.gitignore`) phải loại khỏi stage và xử lý riêng sau khi xác định nơi lưu audit. Tệp audit 26 bản ghi/19 request_id server và tệp thứ hai
  (50 request_id) không trùng ID nào, nên chưa đủ để kiểm lượt server tương ứng.

## 2026-11-28 · A/B giai đoạn 1: `shape` (LC-10) làm ca 1.3 bỏ tool 5/5, không có lợi ở 2.4; thêm LC-14 · loại: kiểm chứng, đánh giá

- Vấn đề: sau LC-9/10, 1.3 trả "không có dữ liệu" mà không gọi tool ở cả hai lần chạy; chưa biết do `shape`. 2.4 đúng đường 2/2 nhưng bỏ sót đồng hạng.
- Kiểm chứng (CRM dev, lịch sử đóng băng từ lần chạy sau LC-9/10 thứ nhất, 30000 token, 5 bước, 5 lần mỗi điều kiện, 25 lượt, ~0,13 USD):
  1.3 bỏ tool 5/5 khi bật `shape`, 3/5 khi chỉ còn dòng hình dạng (chẩn đoán), 0/5 khi tắt; không điều kiện nào tra `contact_messages` hay
  `customers.notes` (0/15; tắt thì chỉ `activities` rỗng, 4/5 `plateau`). 2.4: đúng đường 5/5 cả hai điều kiện, 10/10 chỉ nêu 6AH (`limit=1`,
  `asc`), không đạt đáp án đã chốt. 0/25 lượt kích hoạt `repair_at=plateau`. Tệp audit `true` (173 bản ghi/109 request_id) ghép được 90 `eval-`; 19 UUID là của server.
  Chi tiết: [báo cáo](../../reports/crm_agent_shape_ab_2026-11-28.md).
- Phát hiện mới: LC-14 (mất đồng hạng do `limit=1`; model bán 0 chưa đối chiếu danh mục). Chưa quy kết cơ chế `shape` gây bỏ tool (chỉ dẫn và dòng hình dạng cùng góp phần).
- File: chỉ tài liệu (báo cáo, STATE, LOG, `current-state.md`). Harness và dữ liệu thô giữ ngoài repo; không đổi code.
- Chưa kiểm / mở tiếp: Toma quyết định phần prompt/`shape` của LC-10 (đề nghị bỏ khỏi commit); giai đoạn 2 (phát lại, ca B 2.6→2.7, hồi quy LC-13) sau LC-11–LC-13;
  tệp `true` chứa PII chưa xoá, chờ Toma.

## 2026-11-28 · Ghép xác nhận ca 1.3 bỏ tool sau LC-9/10, chưa có kết quả A/B · loại: kiểm chứng

- Kiểm chứng: ghép 147 bản ghi audit trên 92 lượt bằng `request_id` và đối chiếu `trace_id`, `tool_call_id`.
  Ca 1.3 có hai tool call mỗi lượt trước thay đổi và không gọi tool ở cả hai lượt sau. 0/46 lượt sau thay đổi
  có `repair_at=plateau`. Hai điều kiện A/B có cùng băm lịch sử đóng băng và chỉ dẫn `shape` hiện đúng.
  `python -X utf8 scripts/check_ai_docs.py` đạt từ `backend`.
- File: [báo cáo kiểm chuẩn bị A/B](../../reports/crm_agent_shape_ab_2026-11-28.md), STATE. Script và dữ liệu thô giữ ngoài repo.
- Chưa kiểm / mở tiếp: 120 lượt A/B và 5 lượt lấy đường cơ sở LC-13 chờ `CRM_EVAL_ACCESS_TOKEN` trong tiến trình.
  Chưa quy nguyên nhân bỏ tool ở 1.3 cho `shape`.

## 2026-11-28 · Một lần sửa bổ sung khi sắp plateau (LC-9) và `facts` ghi hình dạng query đã chạy được (LC-10) · loại: thay đổi, kiểm chứng

- Vấn đề: báo cáo [crm_agent_run_2026-11-28](../../reports/crm_agent_run_2026-11-28.md): câu 2.4 dừng `plateau` sau 2 lỗi argument sửa
  được dù thông báo lỗi đã nêu cách sửa; câu 2.7 dừng `budget`, bước chốt dùng danh sách chưa lọc làm câu trả lời; câu nối tiếp không
  dùng lại đường query đã chạy ở lượt trước (`SessionLookup.summary` không có cột chọn/nhóm/đo).
- Quyết định (Toma, 2026-11-28, theo kế hoạch): giữ trần 30000 (tổng token vào) và 5 bước để đo LC-9 trên cùng cấu hình, so 40000/6 bước
  chỉ khi cần; cho đúng một cơ hội sửa khi sắp plateau, dùng chung cờ `repair_forced` với nhánh ép sửa sau câu trả lời bỏ qua lỗi.
- LC-9: `runner.py` hoãn `plateau` một lần khi `unrepaired` không rỗng, chưa ép sửa trong lượt, còn bước (`step < max_steps - 1`), token và
  thời gian (`tool_choice=required` + `REPAIR_NOTE`, root span `repair_at=plateau`). `prompts.py`: bước chốt `limit`/`plateau`/`budget` thêm luật
  "chỉ dùng kết quả áp đủ điều kiện câu hỏi (`applied`)"; sửa câu "không thử lại quá một lần".
- LC-10: `SessionLookup.shape` (≤300 ký tự: bảng, cột chọn/nhóm/đo, cột lọc + toán tử, cột kỳ; không giá trị, `in` chỉ ghi số lượng) do
  `lookup_shape` trong `tools/crm_query.py` dựng; `MAX_LOOKUPS` 5→6; `render_session_state` in 4 lần tra kèm luật dùng lại đường cột,
  tính vào ngân sách `SESSION_STATE_TOKENS` 500→800; `_PENDING_NOTE` nêu cả trường hợp thử lại phần chưa lấy được.
- File: `agent/runner.py`, `agent/prompts.py`, `schemas/system/facts.py`, `tools/crm_query.py`; test: `test_agent_lc_fixes.py` (+5),
  `test_agent_session_facts.py` (+6, sửa `test_lookups_are_capped`); README luồng.
- Kiểm chứng: `pytest tests` → 1343 passed, 14 skipped, 7 failed có sẵn (6 trong tests/chatbot cũng fail khi tạm bỏ thay đổi: psycopg trên
  ProactorEventLoop; 1 ở tests/documents). Chạy thật 23 câu 2 lần (CRM dev, harness ngoài repo): 16/4/3 và 13/4/6 (chấm tay); câu 2.4 có
  dữ liệu 2/2 lần (trước 0/1); nhánh sửa mới của LC-9 không gặp lần nào trong 69 lượt (chỉ test fake); 2.7 chưa giải (LLM bỏ qua `shape`);
  token vào 24,0k và 23,5k/lượt (trước 25,2k), LLM 3,35 và 3,22 lần/lượt (trước 3,43), prompt hệ thống +~4% ký tự. Bản trước thay đổi chạy lại
  cũng sai ở 2.6 (36), 2.7, 3.3, 3.7: độ lệch giữa các lần lớn, chưa kết luận LC-9/10 hơn kém tổng thể.
- Ảnh hưởng contract/cấu hình: không đổi route, SSE, mã lỗi, biến cấu hình; `conversation_state.facts` thêm trường `shape` (mặc định rỗng, facts cũ
  đọc được).
- Chưa kiểm / mở tiếp: câu 1.3 trả lời không gọi tool 2/2 lần sau thay đổi (trước: gọi tool nhưng tra sai bảng) — theo dõi, chưa rõ do `shape`;
  `crm_schema` 4 bảng → `tool_output_too_large` không detail (3.3, gộp vào LC-13); chưa chạy `run_crm_agent_eval.py` (G1); chưa commit.

## 2026-11-28 · 23 câu CRM qua agent thật: 14 đúng, 5 đúng nhưng lệch, 4 sai; nghẽn ở plateau/budget và câu nối tiếp (LC-9–LC-13) · loại: kiểm chứng, đánh giá

- Vấn đề: chưa có lần kiểm nào đối chiếu từng bước agent (tool, body gửi CRM, dữ liệu trả về, câu trả lời) với số liệu CRM gọi
  thẳng; lần kiểm gần nhất là 7 câu ngày 2026-11-20 (trước SCH-1/2/3).
- Kiểm chứng: 3 nhóm câu của Toma (7 + 8 + 8), mỗi nhóm một phiên liên tục, `AgentRunner` như `main.py` (`gpt-4.1-mini`, 5 bước,
  8 tool, trần vào 30000, 3 lượt lịch sử), CRM dev, token nhân viên qua biến môi trường. Số thật lấy bằng `POST /reports/query`
  trực tiếp cùng ngày. Kết quả: 14/23 đúng; 5 đúng nhưng lệch hoặc may (1.6, 2.3, 3.2, 3.5, 3.8); 4 sai (1.3, 2.4, 2.7, 3.3).
  21 lượt `answered`, 1 `plateau`, 1 `budget`; 37 query (6 bị từ chối, 3 tự sửa được); trung vị 7,2 s/lượt; ~25k token vào
  (75% cached) mỗi lượt, ước ~0,005 USD/lượt. Audit `returned`/`total` khớp số gọi trực tiếp ở mọi lượt kiểm được.
  Chi tiết từng lượt, luồng xử lý và danh sách việc: [báo cáo](../../reports/crm_agent_run_2026-11-28.md).
- Phát hiện mới (ID vào STATE): LC-9 plateau cắt sau 2 lỗi argument sửa được dù thông báo đã nêu cách sửa, trần 30000 cắt trước bước
  join rồi bước chốt trả lời bằng dữ liệu lệch câu hỏi (2.4, 2.7); LC-10 câu nối tiếp mất dữ liệu/đường query lượt trước; LC-11 chọn sai
  nguồn/khoá rồi coi rỗng là "không có" (1.3, 3.3, 3.5); LC-12 danh tính nhân viên không lọc role `customer`, in username/email
  thay họ tên, "bán" tính cả khách nội bộ; LC-13 21/23 lượt tốn bước đầu cho `crm_schema`, LLM chép tay danh sách UUID (7,5–13 s).
  Thêm bằng chứng cho LC-6 (3 tin `waiting`, cả 3 đã bị nhân viên ẩn). SCH-2: `customer_id` của tin nhắn chờ chưa được agent hỏi lại.
- File: chỉ tài liệu (báo cáo mới, LOG, STATE, `current-state.md`); không sửa code. Harness chạy ở scratchpad, ngoài repo; file
  thô có tên khách và username nhân viên, không đưa vào repo.
- Chưa kiểm / mở tiếp: chưa chạy qua HTTP/SSE thật nên chưa có `chat_traces`; chưa sửa gì cho LC-9–LC-13 (chờ Toma chọn thứ tự,
  LC-9 và LC-10 ảnh hưởng nhiều lượt nhất); eval G1 vẫn chưa chạy lại; 1 lần chạy mỗi nhóm, kết quả LLM không tất định.

## 2026-11-27 · Audit `crm_query` ghi thêm file JSONL để tầng 2 đọc được (`CRM_QUERY_AUDIT_FILE`) · loại: thay đổi

- Vấn đề: audit chỉ ra console của server, `audit_crm_turns` (tầng 2) cần file; không có file nào trong repo sau khi Toma bật
  `CRM_QUERY_AUDIT_LOG`.
- Thay đổi (Toma chọn cách 2, 2026-11-27): khi `CRM_QUERY_AUDIT_LOG` bật, `QueryAudit` thêm `FileHandler` ghi mỗi bản ghi một
  dòng JSON vào `CRM_QUERY_AUDIT_FILE` (mặc định `data/crm_audit/query_audit.jsonl`, tính từ gốc repo; rỗng = chỉ console).
  Cùng file không thêm handler thứ hai; không ghi được file thì cảnh báo và vẫn ra console, không chặn khởi động. Console giữ
  nguyên. `audit_crm_turns.py` tự đọc file này khi không có `--audit-log`. Nội dung bản ghi không đổi (không rows, câu hỏi,
  câu trả lời). Eval bật audit trong tiến trình cũng ghi vào cùng file.
- File: `reporting/raw/audit.py`, `agent/setup.py`, `core/config.py`, `scripts/audit_crm_turns.py`; test +3 trong
  `test_audit_crm_turns.py`; README luồng, `deploy-rules.md`.
- Kiểm chứng: `pytest tests` → 1332 passed, 14 skipped, 7 failed có sẵn (cùng 7 lỗi như các mục trước).
- Ảnh hưởng cấu hình: biến mới `CRM_QUERY_AUDIT_FILE` (chỉ có tác dụng khi `CRM_QUERY_AUDIT_LOG` bật). File chứa giá trị filter
  có thể là PII; `data/` chưa trong `.gitignore`: không commit, xoá sau khi kiểm.
- Chưa kiểm / mở tiếp: cần khởi động lại backend để nhận code mới, đặt câu CRM rồi chạy tầng 2 với token; chưa chạy tầng 2 thật.

## 2026-11-27 · Script `audit_crm_turns` kiểm lượt CRM theo tầng 1 (quy trình) và tầng 2 (trung thực) · loại: thay đổi, kiểm chứng

- Vấn đề: không có cách lặp lại được để biết lượt CRM có đi đúng hướng, xử lý lỗi xong có chạy được không, và dữ liệu SQL
  có khớp câu trả lời không; các lần kiểm trước làm tay (mục 2026-11-20).
- Thay đổi: `scripts/audit_crm_turns.py` (chỉ đọc). Tầng 1 từ `chat_history` + `chat_traces` kênh `crm`: `final_reason`,
  chuỗi outcome `crm_query`, lỗi nào có lần chạy được sau đó, kết thúc ở lỗi, ép sửa/ép gọi tool, trả lời không qua tool,
  đường dẫn bảng/cột theo schema (sống nếu có token, không thì index tĩnh). Tầng 2 cần audit log (`CRM_QUERY_AUDIT_LOG`) và
  token: chạy lại đúng body đã gửi, so `returned`/`total`, so số trong câu trả lời với dữ liệu chạy lại. Báo cáo chỉ có mã
  lượt, tên bảng, số đếm, cờ; không có câu hỏi, câu trả lời, giá trị dòng. Tầng 3 (query có trả lời đúng câu hỏi) cố ý
  chưa có: lượt rủi ro chỉ được gắn `can_nguoi_xem`.
- Kiểm chứng: `tests/chatbot/test_audit_crm_turns.py` 15 passed (dữ liệu giả). Chạy thật tầng 1 (không token, không audit
  log) trên 50 lượt CRM từ 2026-11-15: 18 lượt cần người xem; cờ: lỗi tool 12, query rỗng 11, dừng `budget` 5, dừng
  `plateau` 4, trả lời không qua tool 3, kết thúc ở lỗi query 3, ép sửa 1, `ambiguous` 1, LLM lỗi 1. Tầng 2 chưa chạy.
- File mới: `scripts/audit_crm_turns.py`, `tests/chatbot/test_audit_crm_turns.py`. Báo cáo ra `data/crm_audit/` (`data/` chưa
  trong `.gitignore`: không commit).
- Chưa kiểm / mở tiếp: tầng 2 cần bật `CRM_QUERY_AUDIT_LOG` trên môi trường kiểm và có file log; so số trong câu trả lời là
  heuristic (có thể báo nhầm số trong định dạng lạ); chưa xem từng lượt gắn cờ để biết cờ nào là lỗi thật; tầng 3 cần bộ câu vàng.

## 2026-11-27 · Cột người không khoá ngoại có hướng dẫn lọc riêng; `customer_id` tin nhắn chờ là ID tài khoản (SCH-2) · loại: kiểm chứng, thay đổi

- Vấn đề: `person_filter` chỉ liệt kê cột có quan hệ sống tới `auth_users`, nên `handled_by` v.v. của tin nhắn chờ không
  có hướng dẫn; LLM dựng `handled_by.username` và bị `check_path` chặn. LC-5: nghĩa `customer_id` của tin nhắn chưa rõ.
- Kiểm chứng (CRM dev, token của Toma, chỉ đọc, chỉ in số đếm; mẫu tối đa 50 dòng khác null, 1–12 giá trị khác nhau mỗi
  cột): 11 cột "User who…" khớp 100% `auth_users.id` (`support_waiting_messages` created_by/handled_by/assigned_to/
  assigned_by; `support_waiting_message_replies` author_id/recalled_by; `support_waiting_message_events` actor_id/target_id,
  mẫu target_id toàn sự kiện `assigned`; `manualhub_activities.actor_id`; `manualhub_documents` author_id/submitted_by_id).
  `support_waiting_messages.customer_id`: 5/5 khớp `auth_users.id`, 0/5 khớp `customers.id`. Không kiểm được (bảng/cột trống):
  `product_item_recall_requests` requested_by/confirmed_by/cancelled_by/customer_id, `support_messages.recalled_by`.
- Quyết định (duyệt: Toma, 2026-11-27; căn cứ: số đo trên): cấu hình 11 cột trong `hints.PERSON_COLUMNS_WITHOUT_FK`; không
  đưa 4 cột chưa kiểm vào; ghi chú `support_waiting_messages` tách phần đã đối chiếu (`customer_id` = tài khoản, không phải
  `customers.id`; `product_item_id.customer_id` là khách đang giữ máy, có thể khác khách lúc phát sinh) khỏi đường chưa
  kiểm (`auth_users.ref_id`). Không đổi guide `crm_query` (tránh tăng token mỗi bước); không ghi chú cho
  `product_item_recall_requests` vì chưa có chứng cứ.
- File: `reporting/raw/hints.py` (`PERSON_COLUMNS_WITHOUT_FK`, ghi chú bảng), `tools/crm_schema.py` (`person_filter` gồm
  cả cột không khoá ngoại; cột nào CRM thêm khoá ngoại thì tự chuyển nhóm); test `test_crm_query_tool.py` (+5).
- Kiểm chứng: `pytest tests` → 1314 passed, 14 skipped, 7 failed có sẵn (cùng 7 lỗi như mục SCH-1).
- Ảnh hưởng contract/cấu hình: `crm_schema.person_filter` có thêm câu cho 5 bảng; không đổi route, SSE, biến môi trường.
- Chưa kiểm / mở tiếp: lượt agent thật với câu "nhân viên X xử lý bao nhiêu tin chờ"; 4 cột chờ dữ liệu; đường
  `auth_users.ref_id`; hỏi CRM `support_cases.document_id`.

## 2026-11-27 · `crm_schema` không còn cắt mô tả cột của CRM: trần 160 → 300 ký tự (SCH-3) · loại: thay đổi

- Vấn đề: trần 160 ký tự cắt 14 mô tả của CRM (dài nhất 285), ví dụ `product_ownerships.deleted_at`, `stock_movements.type`,
  `customer_logs.action`; phần bị cắt thường là nghĩa các giá trị của cột.
- Thay đổi (Toma yêu cầu thực hiện SCH-3, 2026-11-27): `MAX_COLUMN_NOTE_CHARS` 160 → 300 (`tools/crm_schema.py`). Đo offline
  trên schema sống đã lưu (tiktoken o200k, `describe_table`): cả 116 bảng 35952 → 36054 token (+102, +0,3%); 4 bảng
  hay dùng 3203 → 3212; một call 4 bảng nặng nhất 3624 → 3633. Không đổi `referenced_by` (giữ 12) vì chú thích của
  `auth_users` đã hướng dẫn lấy bảng con làm bảng gốc.
- File: `tools/crm_schema.py`; test: `test_crm_query_tool.py` (thêm 1, sửa 1 test cũ đang giả định trần 160); README mục
  `crm_schema`.
- Kiểm chứng: `pytest tests` → 1309 passed, 14 skipped, 7 failed có sẵn (cùng 7 lỗi như mục SCH-1). Chưa đo token một lượt
  agent thật; mức tăng ≤ ~10 token/call nên không đụng trần lượt 30000.
- Chưa kiểm / mở tiếp: SCH-2 chờ Toma/CRM xác nhận `customer_id`.

## 2026-11-27 · SCH-1 kiểm trên CRM dev: code cũ chặn nhầm `purchase_orders.org_id`, code mới qua được · loại: kiểm chứng

- Kiểm chứng (token của Toma, chỉ đọc): gọi tool `crm_query` thật, cache rỗng, `purchase_orders` select
  `code, status, org_id.name`, limit 1. Code cũ (bỏ SCH-1): `tool_invalid_args` "purchase_orders has no relation org_id",
  không có lần gọi CRM nào. Code mới: `ok`, tải schema sống của `purchase_orders` (1 lần), CRM chấp nhận query
  (không 400).
- Giới hạn: query trả 0 dòng với token này (total 0), nên chưa thấy giá trị `org_id.name`; không in dữ liệu.
  Chưa thử qua bảng join thứ hai trên CRM thật (đã có test fake).

## 2026-11-27 · `crm_query` tải schema sống dọc đường dẫn khi index tĩnh thiếu khoá ngoại (SCH-1) · loại: thay đổi

- Vấn đề: `relation_target` rơi về index tĩnh với bảng chưa cache, nên khoá ngoại CRM mới thêm (21 bảng lệch, mục dưới)
  bị `check_path` báo "has no relation" ngay ở lần biên dịch đầu, trước cả bước tải schema bảng gốc.
- Thay đổi (Toma yêu cầu thực hiện SCH-1, 2026-11-27): khi lần biên dịch đầu báo "has no relation", `crm_query` đi từng
  đoạn khoá ngoại của các đường dẫn, tải schema sống của bảng chưa cache (tối đa 6, không tải bảng bị chặn, lỗi tải
  bỏ qua), rồi biên dịch lại đúng một lần; không tải được gì mới thì giữ lỗi cũ. Chỉ chạy ở nhánh lỗi nên query hợp lệ
  không tốn thêm lần gọi CRM. Phương án sinh lại `schema_index.py` chưa làm (cần dump mới từ CRM). Chưa xử lý chiều ngược:
  khoá ngoại đã bị CRM bỏ vẫn lọt qua `check_path`, CRM trả 400 → `crm_query_invalid`, sửa được như trước.
- File: `tools/crm_query.py` (`load_path_schemas`, `query_paths`, `MAX_PATH_SCHEMA_LOADS`); test mới trong
  `tests/chatbot/test_crm_query_tool.py` (5: khoá ngoại mới ở bảng gốc, ở bảng join, không có ở cả hai, tải lỗi, query
  thường không tải thêm); `api_guidelines.md` và README (thuộc tính span `path_schemas`).
- Kiểm chứng: `pytest tests\chatbot\test_crm_query_tool.py` → 88 passed; `pytest tests` → 1308 passed, 14 skipped, 7 failed
  có sẵn (cùng 7 lỗi khi bỏ thay đổi này: `test_cancelled_turn`, `test_chat_routes`, `test_crm_agent_flow`, 3 test
  `test_sources`, `test_documents_api`; baseline 1303 passed). Chưa kiểm trên CRM thật.
- Ảnh hưởng contract/cấu hình: chỉ thêm thuộc tính trace `path_schemas`; không đổi route, SSE, biến môi trường.
- Chưa kiểm / mở tiếp: thử một query qua khoá ngoại mới trên CRM dev (ví dụ `purchase_orders.org_id`,
  `goods_receipts.supplier_id`) để xác nhận lỗi cũ có thật và cách mới qua được; chưa dedupe request schema song song;
  SCH-2, SCH-3 chờ Toma duyệt.

## 2026-11-27 · Schema sống của CRM: mô tả đủ 100%, nhưng index tĩnh lệch 21 bảng (không phải 13) và cột không khóa ngoại thiếu bảng đích (SCH-1…4) · loại: kiểm chứng, đánh giá

- Vấn đề: chưa có số đo về chất lượng thông tin `crm_schema` đưa cho agent (mô tả bảng/cột, khóa ngoại), STATE chỉ
  ghi "index tĩnh lệch 13 bảng" từ 2026-11-16.
- Kiểm chứng: script đọc-only gọi `GET /reports/datasets` + `GET /reports/tables/{t}` cho 116 bảng truy vấn được trên
  CRM dev, token của Toma (dán trong chat, dùng một lần qua biến môi trường, không lưu) → 116 ok, 0 lỗi; không gọi
  `/reports/query`, không có dòng dữ liệu. Số đo và đánh giá đầy đủ: [báo cáo](../../reports/crm_schema_audit_2026-11-27.md).
- Số đo chính: mô tả bảng 116/116; mô tả cột 926/927; 276 khóa ngoại sống (index tĩnh 253); lệch index 21 bảng
  (19 lệch thật, tập trung Mua hàng/kho, Sản xuất); 45 cột `*_id`/`*_by` không khóa ngoại, chỉ 6 mô tả nêu tên bảng đích;
  13/116 bảng có ghi chú trong `TABLE_NOTES`; 14 mô tả dài hơn trần cắt 160 ký tự.
- Đính chính: mục 2026-11-16 và STATE ghi "13 bảng lệch"; số đo hôm nay là 21 (19 lệch thật). Mô tả của CRM tốt hơn
  nhận định trước đó ("thiếu mô tả"): phần thiếu là tên bảng đích của cột không khóa ngoại và ghi chú nghiệp vụ.
- Đề xuất (chờ Toma duyệt, chưa làm; chi tiết trong báo cáo): SCH-1 tải schema sống cho các bảng dọc đường dẫn
  join (hiện `relation_target` rơi về index tĩnh với bảng đích chưa cache); SCH-2 hint bảng đích cho cột không khóa
  ngoại, cần Toma/CRM xác nhận `customer_id` của `support_waiting_messages`/`product_item_recall_requests` trỏ
  `customers` hay `auth_users`; SCH-3 nâng trần cắt mô tả cột 160 → ~300; SCH-4 đính chính số bảng lệch (đã làm).
- File: `docs/ai/reports/crm_schema_audit_2026-11-27.md` (mới), `flows/crm-agent/{LOG,STATE}.md`,
  `flows/crm-agent/crm-reporting-api-requests.md`, `docs/ai/current-state.md`. Không đổi code.
- Chưa kiểm / mở tiếp: ảnh hưởng của lệch index lên query qua bảng đích (suy từ code, chưa tái hiện bằng query thật);
  `person_filter` bỏ qua cột người không khóa ngoại (suy từ code); CRM production chưa đo; Toma duyệt SCH-1…3.

## 2026-11-20 · Tổng hợp ngày: Đợt 1 bước 1–3 và LC-2/4/7 đã merge; trần token lượt môi trường kiểm thử 30000 · loại: quyết định, tài liệu

- Quyết định: Toma đặt `AGENT_TURN_INPUT_BUDGET=30000` ở môi trường kiểm thử (`.env.example` của Toma, chưa commit);
  mặc định code giữ 40000 (`0561487`); tinh chỉnh tiếp theo kết quả kiểm thử (duyệt: Toma, 2026-11-20; căn cứ: lượt
  CRM 3 bước ~20k, 4 bước ~30k token vào, lần kiểm 09:57).
- Tổng hợp luồng xử lý hiện tại, 7 quyết định trong ngày, kết quả kiểm thử (so sánh C1–C7; 7 câu CRM 1/7 → 5/7),
  chi phí và vấn đề mở: [báo cáo 2026-11-20](../../reports/crm_agent_status_2026-11-20.md). Quyết định liên luồng
  về context phiên ghi ở `decisions.md` (D-015).
- Viết lại STATE theo trạng thái trên `0561487`; dòng crm-agent trong `current-state.md`; mục ngắn ở chat-platform
  và website-qa (ContextLoader chỉ đọc 10 lượt gần nhất, `conversation_state.facts`).
- Chưa kiểm / mở tiếp: chạy lại 7 câu sau LC-7 với trần 30000 khi tunnel CRM hoạt động lại; LC-8, LC-6 chờ Toma.

## 2026-11-20 · Trần token lượt 40k; bước chốt khi hết lượt gọi không còn nói thiếu dữ liệu (LC-7) · loại: thay đổi

- Vấn đề: lượt thật 09:57 (mục dưới): câu 5, 6 dừng `budget` ở ~21–24k vì trần 15k, và chỉ dẫn bước chốt ("… mà chưa
  đủ kết quả", khung "phần chưa lấy được") khiến LLM nói sai "chưa lấy được" và hỏi lại dù dữ liệu đủ.
- Thay đổi (Toma duyệt 2026-11-20): `AGENT_TURN_INPUT_BUDGET` mặc định 15000 → 40000 (lượt CRM 3 bước ~20k, mỗi bước
  ~6–8k). Lý do `budget` nêu trung tính ("đã dùng hết ngân sách gọi tool"). Với `budget`/`limit`, chỉ dẫn đặt điều
  kiện trước: kết quả đã đủ thì trả lời bình thường, không nhắc giới hạn, không nói thiếu, không hỏi lại; chỉ khi thiếu
  mới theo khung. `ambiguous`/`plateau` giữ khung cũ.
- File: `agent/prompts.py`, `core/config.py`, `agent/runner.py`; test `test_agent_loop_control.py` (+1).
- Kiểm chứng: `pytest tests` → 1165 passed, 14 skipped, 1 failed có sẵn (CSV CRLF). Chưa kiểm thật.
- Ảnh hưởng cấu hình: mặc định mới; `.env` đang đặt `AGENT_TURN_INPUT_BUDGET=15000` thì phải sửa tay.
- Chưa kiểm / mở tiếp: hỏi lại câu 5, 6; LC-8, LC-5, LC-6.

## 2026-11-20 · Kiểm lại 7 câu sau LC-2/LC-4: thử lại cứu được lượt hết giờ, gợi ý cột được LLM tự sửa; trần token lượt 15k quá thấp · loại: kiểm chứng

- Dữ liệu: phiên `45efd790…` 09:57–09:59 UTC, backend `a8da3c9`, gpt-4.1-mini; đối chiếu Reporting API (tunnel CRM
  offline từ 10:00, chưa đối chiếu được tên sale ở câu 6).
- 5/7 có số liệu đúng (trước: 1/7): 18 tin chờ (định nghĩa "mọi tin", LC-6); 7 tin mới nhất; 2 phiếu tháng 11 đều
  `closed`; 5 khách mới nhất đúng thứ tự (C000612…C000608) kèm sale; "khách thứ 2" = C000611, 0 thiết bị (ordinal
  của facts dùng đúng).
- LC-2: 1 lần hết giờ (câu 1, bước 2) có `timeout_phase=read` (request đã tới OpenAI, chờ phản hồi 19 s); thử lại
  xong 1,5 s (`provider_processing_ms` 863). Nguồn: phía OpenAI, không phải mạng hay CRM. 20 lần gọi còn lại 0,7–3,4 s.
- LC-4: câu 6 `name` bị chặn trước CRM với gợi ý `full_name`; câu 5 `created_at` đặt trong filters bị chặn; cả hai
  LLM tự sửa ở bước sau, không cần `forced_repair`.
- Sai 1 (câu 3, 4): lọc `title eq "<nội dung>"` thay vì `content`; 0 dòng nên kết luận "không tìm thấy". Facts có
  id của tin #3 nhưng **không có nhãn**: lượt liệt kê chỉ chọn `content` (không lưu vào facts) nên nhân viên gọi
  bằng nội dung thì LLM không khớp được.
- Sai 2 (câu 5, 6): `final_reason=budget` vì token vào cộng dồn 21–24k > `AGENT_TURN_INPUT_BUDGET=15000`; một lượt
  CRM 3 bước đã khoảng 20k (mỗi bước ~6–8k vì guide). Khung bước chốt khiến LLM nói sai "chưa lấy được…" và hỏi lại
  thừa dù dữ liệu đủ.
- Mở tiếp: (LC-7) nâng trần token lượt (đề xuất 40k) và sửa chỉ dẫn bước chốt khi dừng vì ngân sách; (LC-8) nhãn
  cho bản ghi không có cột tên/tiêu đề trong lượt liệt kê; LC-5, LC-6.

## 2026-11-20 · LLM hết giờ được đo và thử lại; lỗi cột bị chặn trước CRM, kèm gợi ý, và bắt sửa một lần (LC-2, LC-4) · loại: thay đổi

- Vấn đề: lượt thật 2026-11-20 (mục dưới): 4 lần gọi gpt-4.1-mini treo đúng 20 s (gửi lại cùng nội dung xong
  2–5 s); LLM đoán cột (`customers.name`, `product_ownerships.customer_id`) rồi trả lời ngay, không sửa.
- Nguồn LC-2: span hết giờ là `llm.chat_tools`, không phải tool CRM; client OpenAI để mặc định SDK (timeout 600 s,
  tự thử lại 2 lần) nên runner cắt ở 20 s không biết là OpenAI chậm, 429 hay mạng.
- Thay đổi (Toma duyệt hướng 2026-11-20, tham khảo `ModelRetry` của Pydantic AI, `sql_db_query_checker` của
  LangChain; không dùng `enum` cột động vì làm mất prompt cache):
  - LC-2: `OpenAIProvider(tool_call_timeout_s=AGENT_LLM_TIMEOUT_S − 1, max_retries=0)` cho `chat_complete_tools`;
    span ghi `provider_request_id`, `provider_processing_ms`, `timeout_phase` (connect/read). 429/5xx/mất kết nối →
    `ProviderTransientError`. Runner thử lại **một lần** mỗi bước (kể cả bước chốt) khi hết giờ hoặc lỗi tạm thời,
    nếu deadline còn đủ; hết lượt thử ở bước chốt thì ném lỗi gốc như trước.
  - LC-4 (chính): `crm_query` tải schema sống của bảng gốc nếu chưa cache, `compile_raw(known_columns=…)` báo
    `tool_invalid_args` khi cột không có, kèm cột gần đúng (`name` → `full_name, company_name`; `customer_id` →
    `owner_customer_id`) và danh sách cột; không gửi CRM. Chỉ dùng schema sống (index tĩnh có thể lệch); không tự sửa.
  - LC-4 (lưới an toàn): `ToolSpec.repairable_errors` (mặc định `tool_invalid_args`; `crm_query` thêm
    `crm_query_invalid`). LLM trả lời ngay sau lỗi đó mà chưa gọi lại thành công → bỏ câu trả lời, chèn `REPAIR_NOTE`,
    một bước `tool_choice=required`; chỉ một lần mỗi lượt (vẫn lỗi thì C1 dừng `plateau`).
- File: `providers/{base,openai}.py`, `agent/{runner,prompts}.py`, `tools/{base,crm_query}.py`,
  `reporting/raw/compile.py`, `core/config.py` (`agent_request_timeout_s`), `main.py`; test mới
  `test_agent_lc_fixes.py` (13).
- Kiểm chứng: `pytest tests` → 1164 passed, 14 skipped, 1 failed có sẵn (CSV CRLF). Chưa kiểm trên server thật.
- Ảnh hưởng contract: thuộc tính trace mới (api_guidelines mục trace); không đổi route, SSE, biến môi trường.
  Request tool-calling không còn được SDK tự thử lại ngầm (runner thử lại, thấy được trong trace).
- Chưa kiểm / mở tiếp: chạy lại 7 câu; khi còn hết giờ, tra `provider_request_id` trên OpenAI Dashboard; LC-5, LC-6.
