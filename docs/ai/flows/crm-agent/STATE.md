# Trạng thái luồng crm-agent
Cập nhật: 2026-12-18 (đề xuất link CRM; trước đó P0-02.1/2 và phân quyền widget CRM thử nghiệm) · CRM DEV bổ sung CRM_DEV_EXTRA_AGENT_IDS. Chỉ đưa yêu cầu có token sang Agent, CRM quyết định quyền dữ liệu. Công cụ báo cáo là crm_schema và crm_query. Token nhân viên chỉ phục vụ tool, tra tài liệu luôn giới hạn public. [Nạp model CRM DEV](../../reports/2026-12-17-crm-technical-coverage/README.md) dùng chung danh sách 6 model kỹ thuật với pipeline, chưa đo riêng agent có token. [P0.6–7](../../reports/2026-12-18-comparison-lab/README.md) Thử hướng dẫn theo mục đích và tách số trục điều khiển khỏi số trục PLC. Đã đo trên DEV ở 10c3278. [P0.8 lab](../../reports/2026-12-18-p08-lab/README.md) CRM_REVIEW_EVIDENCE_LAB mặc định tắt. product_docs_ask dùng nhóm khóa so sánh có kiểm tra câu gốc. Hướng dẫn giữ bảng, ghép đúng I/O với giao tiếp và yêu cầu bằng chứng riêng cho điều kiện kết hợp. [P0.9 lab](../../reports/2026-12-18-p09-lab/README.md) CRM_COMPARISON_CONTEXT_LAB mặc định tắt, cần đủ cờ P0.8. product_docs_ask đối chiếu nguồn đã hiện trước khi bổ sung cảm ứng và tách bằng chứng riêng khỏi kết luận dùng chung trong bảng. [A/B DEV cô lập](../../reports/2026-12-18-p09-dev-isolated/README.md) Cả 5 câu tổng quan đều trượt bản duyệt sau khi Agent viết lại. Chưa mở cờ trên CRM chính.
Lịch sử ở [LOG.md](LOG.md). Tổng hợp luồng xử lý, quyết định và kiểm thử ở [báo cáo 2026-11-20](../../reports/crm_agent_status_2026-11-20.md). **Local 18/12.** Hướng dẫn product_docs_ask yêu cầu một bảng Markdown cho mỗi phần so sánh có dữ liệu, mỗi model một cột, giữ [S#] ngay sau từng giá trị.

## Tóm tắt

- **Thử nghiệm.** Mặc định `CRM_REPORT_ENABLED=false`, agent chỉ có `product_docs_ask`; bật thì có thêm `crm_schema` + `crm_query` (phương án C, D-005; phương án A đã xoá, D-010).
- `product_docs_ask` dùng danh mục chung với [website-qa](../website-qa/STATE.md). Astro 10i → `10iV`. Astro 6A có các lựa chọn `6AV`, `6AH`, `6AVE`, `6AHE`, nhận diện cả tên có ngoặc như `Astro-6A (V)`. Khung phân tích của `product_docs_ask` dùng `v2` như [Website](../website-qa/STATE.md).
- Nhánh `feature/deploy_ai_service`. Có Responses API, ép tra nguồn, dừng sớm, facts và sửa LC-2/4/7.
- P0-01 ghi trước `done`. [P0-02](../../reports/chat_p0_2026-12-14.md) dùng dữ liệu thực gửi. [P0-02.1/2](../../reports/crm_pages_p0_2026-12-14.md) kiểm trang đã dựng và đọc lại dòng có chữ ký. Đã kiểm CRM thật, Supabase và Luna. Hai cờ vẫn tắt mặc định.
- Kiểm thật 2026-11-28 (23 câu, CRM dev, [báo cáo](../../reports/crm_agent_run_2026-11-28.md)): số liệu khớp CRM gọi thẳng,
  14 đúng/5 lệch/4 sai (LC-9–LC-13). LC-9 có code + test fake (chưa commit). `shape` của LC-10 đã gỡ theo quyết định của Toma: làm 1.3 bỏ tool 5/5
  so với 0/5, không lợi ở 2.4 ([báo cáo](../../reports/crm_agent_shape_ab_2026-11-28.md)); facts về mức trước LC-10 (5 lookup, in 2, 500 token).
- Đo danh mục 116 bảng kèm mô tả và khối role ([báo cáo](../../reports/crm_agent_catalog_roles_2026-11-28.md)): danh mục chọn đúng bảng hơn (24/24 so với 19/24)
  nhưng +32–41% token và dừng `budget` 6–7 lần ở trần 30000; không thay được guide tay; khối role tra tên đúng, đếm nhân viên vẫn sai. Chưa đổi code.
- Môi trường kiểm thử của Toma: `AGENT_MODEL=gpt-4.1-mini`, `AGENT_TURN_INPUT_BUDGET=30000` (code 40000), so sánh 3 + 2 chunk. Từ `4602e94` `product_docs_ask` tra cả chunk `internal` trên kênh CRM; cần áp `backend/sql/doc_chunks_v2.sql` (chưa xác nhận đã áp). Dữ liệu CRM (kể cả liên hệ khách) đi tới nhà cung cấp LLM khi bật tool CRM.
- Schema sống CRM dev (2026-11-27, [báo cáo](../../reports/crm_schema_audit_2026-11-27.md)): mô tả bảng 116/116, cột 926/927;
  index tĩnh lệch 21 bảng; 45 cột `*_id` không khóa ngoại, đa số mô tả thiếu bảng đích.

## Độ chín từng phần

| Phần | Trạng thái | Ghi chú |
|---|---|---|
| `AgentRunner`: vòng lặp, deadline, giới hạn, thử lại LLM 1 lần | có; kiểm thật | Hết giờ có `timeout_phase` (lần đo: `read`, phía OpenAI) |
| Dừng sớm, `turn_budget`, bước chốt theo `final_reason` (C1–C3) | có; kiểm thật | Chỉ dẫn mới cho `budget`/`limit` (LC-7) chưa kiểm thật |
| Ép tra nguồn (D), ép sửa argument (LC-4) | có; kiểm thật | Lần kiểm 09:57 LLM tự sửa theo gợi ý, chưa cần ép |
| `product_docs_ask`, so sánh 1 lần gọi (E) | có; kiểm thật C1–C7 | Cặp khác nhiều thiếu bảng, gán sai nhãn |
| `crm_schema`, `crm_query` (kiểm cột theo schema sống) | có; kiểm thật | Eval 78/81 cũ (2026-11-12), chưa eval lại |
| `facts` của phiên (L2) + lịch sử theo lượt (L1), gói A | có; kiểm thật | UUID qua lượt và "khách thứ N" đúng; thiếu nhãn khi không chọn cột tên (LC-8) |
| Usage, chi phí, cached tokens | có; kiểm thật | `usage.source=trace` |
| Responses API + A/B Luna `low`/`medium` | có code và test mô phỏng; chờ chạy CRM dev | `AGENT_OPENAI_API=responses` để bật; mặc định `chat_completions`. Xem [lệnh đo](README.md#test-và-eval) |
| Provider Claude (`AGENT_PROVIDER=anthropic`, LC-21) | có; kiểm thật 135 lượt Sonnet `medium` trên CRM thật, không lỗi hạ tầng; độ đúng ngang Luna ([báo cáo](../../reports/crm_model_compare_luna_sonnet_2026-12-05.md)) | Mặc định tắt (`openai`). Dữ liệu CRM tới Anthropic khi bật: chờ Toma/CRM xác nhận. Chọn model theo người dùng: chưa làm |
| So sánh model: `evals/run_crm_model_compare.py`, `crm_ground_truth.py` | có; chạy thật 2026-12-05 | Thủ công; một người chấm (Claude); kết quả `backend/data/model_compare/` (gitignore, có PII) |
| Giám sát query (trace, audit `CRM_QUERY_AUDIT_LOG`) | có, test bằng fake | Chưa xem log server thật |
| Kiểm lượt CRM: `scripts/audit_crm_turns.py` | tầng 1 chạy thật (50 lượt, 18 cần người xem); tầng 2 có code + test fake, chưa chạy (cần file `CRM_QUERY_AUDIT_FILE` sau khi restart backend + token) | Tầng 3 (đúng câu hỏi) chưa có |
| Kiểm nguồn gốc giá trị (B), fan-out `split_by` (C4) | chưa có | Theo kế hoạch Đợt 1 |
| Phân quyền tool theo role/scope và SSE tiến trình | chưa có phân quyền theo scope, có SSE sau cờ | Điểm gắn `required_scope`, sự kiện `status` sau `CHAT_STATUS_EVENTS_ENABLED` |

## Vấn đề mở

| ID | Vấn đề | Ảnh hưởng / hướng |
|---|---|---|
| [D-018](../../reports/widget_crm_website_plan_2026-12-14.md) | Đã kiểm integration widget riêng. Một tài khoản có token dùng agent, còn lại public. [D-019](../learning/STATE.md) mặc định tắt | Chờ CRM xác nhận cách kiểm token và callback. Kiểm bằng fake, chưa đổi integration cũ. |
| Link CRM (2026-12-18) | Agent tự bịa host và đường dẫn khi được nhờ "trỏ link". Widget không điều hướng được trang CRM cha | [Đề xuất](../../reports/crm_deep_links_proposal_2026-12-18.md): bảng route + `crm:` + P4, `qs-chat:navigate` → router CRM. ERP và widget đã gửi/nhận `qs-chat:navigate` (widget chưa deploy). Backend cách A đã code sau `CRM_DEEP_LINKS_ENABLED` (tắt), chưa thử với LLM/CRM thật |
| LC-8 | Lượt liệt kê không chọn cột tên/tiêu đề thì facts không có nhãn; gọi bản ghi bằng nội dung không khớp | Chờ Toma: guide bắt chọn cột nhãn, hoặc nhãn từ đoạn đầu `content` |
| LC-9 | `plateau` cắt sau 2 lỗi argument sửa được (2.4); trần 30000 cắt trước bước join, bước chốt trả lời bằng dữ liệu lệch câu hỏi (2.7) | Đã làm: một lần sửa bổ sung khi sắp plateau + luật bước chốt; nhánh mới chưa gặp trong 69 lượt thật (chỉ test fake). Còn: so trần 40000/6 bước khi cần |
| LC-10 | Câu nối tiếp mất đường query lượt trước (2.4, 2.7); tập id nhiều dòng không lưu | Thử `shape` và đã gỡ (1.3 bỏ tool 5/5 khi bật, 0/5 tắt; 2.4 đúng đường 5/5 cả hai). Còn mở nếu cần: hướng khác, không đổi prompt facts |
| LC-11 | Chọn sai nguồn/khoá rồi coi rỗng là "không có": 1.3, khách của phiếu, "kích hoạt" (3.5) | Định tuyến 1.3 trong guide: 5/5 ở lịch sử đóng băng nhưng sai khi phát lại cả phiên. Danh mục đủ mô tả (V1): đúng bảng 24/24 so với 19/24 nhưng +32–41% token, 6–7 lần `budget`; bỏ định tuyến tay (V2) kém đi. Hướng: danh mục rút gọn hoặc tìm bảng phía server; bắt buộc tra CRM chỉ khi tiêu chí là đã chạy truy vấn phù hợp |
| LC-12 | Nhân viên/role: đếm bỏ lọc role (50 thay vì 10), tra tên đúng khi có khối role (V3: 3/3 R3, R4, R11, R12 so với 0 của V1); in username/email; "bán" tính cả khách nội bộ | Danh sách nội bộ duyệt (10 mã) + predicate chung; đặt quy tắc đếm vào ghi chú `user_roles` hoặc lọc mặc định phía code (Toma duyệt) |
| LC-15 | Ba chỉ số portal sai ở mọi biến thể: tài khoản 51 (39 hoạt động), chưa liên kết 20 = 14 + 6, khách có portal 31 (R9b/c, C5, 2.6) | Ghi chú `auth_users`: đếm riêng từng chỉ số, không lấy hiệu |
| LC-17, LC-18 | "Khách trùng đã gộp trong tháng" trả "không có" theo hành động log `customer_merge` không tồn tại (đúng ra "chưa xác định"); liệt kê sales ghép tên `first_name last_name` (ra "Hiếu Nguyễn Ngọc") | LC-17 chờ Toma (kiểm giá trị cột mã, ghi chú gộp khách). LC-18: output có `full_name` ghép sẵn + guide (code + test fake, chưa kiểm lượt thật) |
| LC-19 | "Lâu chưa liên hệ": phân trang `offset` 0–250 (6 call song song, 3 bị chặn) thay vì lọc ngưỡng 30 ngày và đếm (404); câu lead→official không chạy `crm_query` (`crm_schema` bảng `leads` không có) | Đã làm: `pages_left`, `crm_queries_left`, `paging_hint` (code + test fake, chưa kiểm lượt thật). Chờ Toma: guide đưa ngưỡng vào filter, đếm trước rồi top N |
| LC-20 | Hỏi lại: không lưu lựa chọn có cấu trúc (model), không giới hạn số lần hỏi, không nêu cách hiểu từ mơ hồ ("khách mới", "tháng này") | A + C đã làm: `facts.pending_choice`, trần 2 lần hỏi (code + test fake, chưa kiểm lượt thật). B (bảng thuật ngữ), D chờ Toma ([LOG](LOG.md)). Nút chọn (D-017): event `choice` + `message.choice_ref` sau `CHAT_CHOICE_EVENTS_ENABLED` (mặc định tắt), code + test fake (G1, G2); chưa bật trên dev (G3) ([thiết kế](../../reports/chat_choice_event_design_2026-12-04.md)) |
| LC-23 | Độ trễ: lượt CRM p50 8,6 s, 3 bước LLM tuần tự = ~78%; bước 1 không trúng prompt cache vì `<now>` tới phút đứng trước guide; bước `crm_schema` riêng (~2–3,5 s); không có cache câu hỏi cùng ý ([LOG](LOG.md) 2026-12-11) | Đã làm: client CRM dùng chung; đo CRM thật: `crm_query` 11–62 ms (trước 300–700), lượt ấm 3,1–3,8 s, lạnh 10 s. Tách `<now>` (ngày trước guide, giờ cuối, giờ Việt Nam): đo thật: bước 1 trúng cache 17/20, lượt ấm 2,6–3,4 s, năm đúng; câu theo giờ chỉ lọc theo ngày. Chờ Toma: `<now>` chỉ ngày, bỏ bước schema cho bảng quen; không làm cache câu trả lời theo độ giống câu |
| LC-22 | Sandbox Python cho câu cần tính ngoài khả năng Reporting API | Có [thiết kế](../../reports/crm_sandbox_design_2026-12-07.md) `crm_analyze` (Docker không mạng, sau `CRM_SANDBOX_ENABLED`), chưa có code. Đối chiếu 66 lượt kiểm: không lượt sai nào cần sandbox; đáp án chuẩn cả 21 nhóm lấy được bằng query thường; bảng lớn nhất ~570 dòng. Đề xuất làm trước: luật ngày "quá N ngày" (t09), định tuyến portal, query tham chiếu tập id lượt (LC-13). Chờ Toma (Q0) |
| LC-16 | "Khách của phiếu": 0/9 lần dùng `product_item_id.customer_id` dù ghi chú bảng có (C2) | Chờ r1; kiểm vì sao ghi chú không được dùng |
| LC-13 | Chi phí bước schema, chép UUID, schema 4 bảng quá trần | P0-02 có schema rút gọn và hướng dẫn chia nhỏ. Chưa đo lại CRM thật. Còn mở hướng dùng tập ID của lượt trước |
| LC-14 | "Ít/nhiều nhất" mất đồng hạng do `limit=1` + `asc` (2.4: chỉ 6AH, bỏ 6AVE cùng 1 máy); model bán 0 và 3 bản ghi chưa rõ model chưa được nêu (10/10 lượt A/B) | Guide: top-N có hòa hạng, đối chiếu `products` với số bán |
| LC-6 | "Hộp tin nhắn chờ": 18 tin (mọi tin) hay 7 (`staff_deleted_at` null); 2026-11-28: 3 tin `waiting`, cả 3 đã bị nhân viên ẩn, agent trả 3 | Chờ Toma/CRM chốt |
| LC-5, LC-7, LC-2, LC-1 | Khách của tin nhắn: `customer_id` là ID tài khoản (SCH-2, chưa kiểm lượt thật); trần token lượt và chỉ dẫn bước chốt; gpt-4.1-mini đôi khi treo 19–20 s; tra tên ra nhiều người → hỏi lại | LC-7: code đã merge, chỉnh theo kiểm thử (thống kê 04/12: môi trường thử có vẻ chạy 40000); thử lại cứu được LC-2; LC-1 đo bằng eval |
| CMP-1…CMP-4 | So sánh: bảng chung chọn theo điểm; "spindle đồng thời" gán sai 4/5 lượt; model không có tài liệu bị suy đoán; so 3 model sát trần output tool | Làm trước khi chốt D-014 |
| P4 | Định danh không kiểm nguồn gốc/loại (bịa UUID 1.3, username tự suy 1.5, id phiếu làm id khách 3.3) | Đã có code + 21 test: `CRM_IDENTIFIER_GUARD=off/log/enforce` (mặc định `log`), kiểm nguồn ở trường định danh và loại bảng. Đo: `log` 76 query/1 đánh dấu (3.3, đúng), `enforce` 48 query/2 chặn (1.3 bịa UUID, 3.3), 0 chặn nhầm; lượt bị chặn nói "chưa xác định" thay vì "không có", nhưng 1.3 chưa phục hồi hết (hết trần 30000/5 bước). Chưa bật `enforce` mặc định |
| G1, r1 | Eval `run_crm_agent_eval.py` chưa chạy lại sau Đợt 0/1; "khách được hỗ trợ" của phiếu: `customer_organization_id` hay `product_item_id.customer_id` | Toma chạy G1; Toma/CRM chốt r1 |
| – | Lượt tài liệu qua agent tốn ~3 lần pipeline ở câu so sánh; `update_agent_conversation_state` không ghi `language`; `Prune` đếm token theo model chung; `CRM_REPORT_ENABLED` đặt tên theo phương án A, `CRM_CHAT_FLOW` mặc định `agent` (D-006) | Chi phí, lệch nhỏ; xem lại trước production |
| SCH-1 | Index tĩnh lệch 21 bảng; khoá ngoại mới bị báo thiếu | Code + test fake; kiểm CRM dev 2026-11-27: `purchase_orders.org_id` qua được (code cũ chặn nhầm), query trả 0 dòng nên chưa thấy giá trị |
| SCH-2 | 11 cột người không khóa ngoại (5 bảng) đã vào `person_filter`, `customer_id` của tin nhắn chờ là ID tài khoản (mẫu 5/5, kiểm CRM dev 2026-11-27); code + test fake, chưa kiểm lượt agent thật | Còn: 4 cột `product_item_recall_requests`, `support_messages.recalled_by` (bảng trống); đường `auth_users.ref_id` chưa kiểm; `support_cases.document_id` hỏi CRM |
| – | CRM: `is_current`, `date_range` theo ngày UTC, token không làm mới | Chờ CRM |

## Kết quả kiểm gần nhất

- 2026-12-05 CRM thật, trần 40000, 43 câu × 3 vòng ([báo cáo](../../reports/crm_model_compare_luna_sonnet_2026-12-05.md)): Luna đúng 78% (0,0011 USD/lượt, 23,7k token vào, 0 lượt dừng sớm), Sonnet 77% (0,038 USD/lượt, 41,0k token, 12/135 lượt `budget`/`plateau`); chưa chỉnh guide cho Claude.
- 2026-12-14 kiểm CRM thật 36/36 câu trả lời đúng theo đối chứng, 2 lượt hỏi lại phát sinh thử truy vấn thừa. Đã chặn bằng xử lý tại backend, kiểm lại A/D đạt 6/6. Còn nguy cơ dữ liệu đổi mà tổng giữ nguyên, câu ngoài mẫu và trần token lượt. [Báo cáo](../../reports/crm_pages_p0_2026-12-14.md).

## Bước tiếp theo

1. LC-23: kiểm câu theo giờ khi có dữ liệu trong khung; Toma quyết bỏ bước `crm_schema`. Toma loại tệp audit `true` (PII, gốc repo) khỏi stage, duyệt danh sách role nội bộ và quy tắc nhân viên (đếm = tra tên), quyết hướng LC-11 (danh mục rút gọn hay tìm bảng phía server) và trần token riêng;
   chốt LC-14 (khách nội bộ có tính vào "bán" không, cách trả đồng hạng khi vượt trần output) rồi agent làm `crm_model_sales`; thêm ca P4 còn thiếu (khách thứ N, đổi nhân viên giữa phiên, UUID người dùng gõ) trước khi bật `enforce`.
2. Nút chọn: bật `CHAT_CHOICE_EVENTS_ENABLED` trên dev và chạy G3 ([kế hoạch](../../reports/chat_choice_event_design_2026-12-04.md): trùng tên nhân viên, Astro 6A, đổi câu giữa chừng, nút cũ, "bộ điều khiển A10"; đo nút khớp, `choice_suppressed`, số lượt hỏi lại); kiểm lượt thật LC-18/19/20 (A + C) và thêm ca eval; Toma quyết LC-8, LC-6, LC-17, LC-19 (guide), LC-20 B; agent làm LC-8; kiểm SCH-2 bằng câu "nhân viên X đã xử lý bao nhiêu tin chờ".
3. Toma/CRM xác nhận gửi dữ liệu CRM tới Anthropic và chọn model production; tuỳ chọn: người chấm thứ hai, guide `crm_query` cho Claude (Sonnet dò nhiều bước, `budget` 12/135), đo Luna `low` và Sonnet `low`/`high`. Chạy lại `run_crm_agent_eval.py` (G1) và `run_retrieval_eval.py`.
4. Hỏi CRM: `support_cases.document_id` trỏ bảng nào; `product_item_recall_requests` có dữ liệu thì kiểm 4 cột còn lại; gửi `timezone`, mô tả `is_current`, dump schema mới (21 bảng lệch). Sau đó: gói B, C4; CMP-1, CMP-2 rồi chốt D-014; danh mục model và chọn theo request (bước 2, 3 của LC-21). LC-22: Toma quyết Q0 của [thiết kế sandbox](../../reports/crm_sandbox_design_2026-12-07.md) (đề xuất: chưa làm sandbox, làm trước sửa luật ngày t09, định tuyến portal, tham chiếu tập id).
