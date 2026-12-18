# Nhật ký luồng learning

Nhật ký phát triển, **mục mới nhất ở trên**. Chỉ thêm mục mới, không sửa mục cũ; nếu mục
cũ sai, thêm mục mới đính chính. Sau khi thêm mục, viết lại [STATE.md](STATE.md).
Mẫu mục: [../_template/LOG.md](../_template/LOG.md).

Thiết kế và backlog trước 2026-11-11 (nguyên văn): [LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md).
Mục kiểm thử 2026-10-19 (104 test `learning_ai` đạt) nằm trong archive của
[website-qa](../website-qa/LOG-archive-2026-11-11.md) vì ghi chung một lần chạy.

## 2026-12-18 · P0.8 và P0.9 trên DEV cô lập · loại: kiểm chứng

- [A/B DEV cô lập](../../reports/2026-12-18-p09-dev-isolated/README.md) So sánh 10c3278 với c57f649 qua BFF. Bản duyệt trúng 3/9 → 4/9, không ghi nhận ghép sai trong 5 đối chứng. Đã rollback dữ liệu mẫu. Không thay đổi API, SSE hay schema DB.

## 2026-12-18 · So sánh có bản duyệt và điều kiện kết hợp · loại: thử nghiệm

- [P0.9 lab](../../reports/2026-12-18-p09-lab/README.md) Khi sửa so sánh có dòng màn hình bổ sung, kiểm tra phiên bản, khóa và tập nguồn trước khi giữ lại toàn bộ tham chiếu của bản đã duyệt. Cờ CRM_COMPARISON_CONTEXT_LAB mặc định tắt. Không đổi HTTP, SSE, schema DB hoặc DEV.
- Xem [nhật ký website-qa](../website-qa/LOG.md) và báo cáo A/B để biết phạm vi áp dụng.

## 2026-12-18 · Bản duyệt trong so sánh và trả lời số trục · loại: thử nghiệm

- [P0.8 lab](../../reports/2026-12-18-p08-lab/README.md) Đường chọn đích sửa dùng chung nhóm khóa so sánh với đường đọc. Chặn nhiều khóa và không chọn bản khác theo vector cho so sánh catalog nhiều model. Cờ CRM_REVIEW_EVIDENCE_LAB mặc định tắt. Không thay đổi HTTP, SSE, schema DB hay DEV.
- Phương pháp và hạn chế trong [nhật ký website-qa](../website-qa/LOG.md) và báo cáo A/B.

## 2026-12-18 · So sánh theo nhu cầu · loại: thử nghiệm

- [P0.6–7](../../reports/2026-12-18-comparison-lab/README.md) Đã thử đọc lại so sánh đã duyệt trên PostgreSQL tạm. Chưa mở DEV. CRM_REVIEW_COMPARISON_EXACT_ENABLED cùng cờ xếp hạng và khóa ngữ nghĩa cho tra chính xác câu so sánh cùng tập model, tenant, quyền và domain. Không ghép bản của một model vào cặp. Không đổi quy trình ghi. Kiểm thử A/B với 983 chunk công khai và 6 bản duyệt mẫu. Không đổi HTTP, SSE hay schema DB.

## 2026-12-18 · P0 CRM DEV · loại: thử nghiệm

- P0.2 CRM DEV xác nhận câu đầy đủ và phiên bản trước khi tạo nháp từ câu nối tiếp đủ điều kiện. Kiểm lại nguồn và phiên bản khi ghi kể cả khi nới kiểm nháp. [A/B 20 cặp](../../reports/2026-12-18-dev-scope/README.md).
- Cờ mặc định tắt. Không đổi schema SQL. Kiểm pytest, widget và DB tạm.

## 2026-12-18 · BFF trả đúng 403 reviewer_forbidden · loại: thay đổi

- `widget-backend/src/routes.js`: `relayError` cho qua 403 có mã `reviewer_forbidden` (danh sách `RELAYED_FORBIDDEN`);
  401/403 khác vẫn ẩn thành 502 `chat_unavailable`. Test mới trong `chat_proxy.test.js`; widget-backend 34/34.
- Sửa ca chưa đạt của lần kiểm trước (chuyên gia gọi Xác nhận nhận 502). Contract: [API](../../api_guidelines.md).

## 2026-12-18 · Deploy 3f4967f và kiểm nhân viên, chuyên gia trên CRM DEV · loại: triển khai, kiểm chứng

- Gộp với `01d0f5d` (sửa nháp F54 của phiên khác), đẩy `feature/deploy_ai_service`, chạy deploy.sh: 6/6 healthy;
  crm-api bật `CRM_REVIEW_DRAFT_RELAXED`, `RETRIEVAL_CATALOG_LISTING_ENABLED` qua Compose.
- Kiểm qua BFF 127.0.0.1:8787 (Origin dev-ai, cookie phiên, ID thử cho hai nhân viên, ID chuyên gia mặc định) với
  `QS_CRM_ROLLBACK=1`, rồi deploy lại chế độ thường; không còn dữ liệu thử. 18/19 đạt: câu đếm ra 7 dòng/11 mã;
  sửa thẳng bị `draft_required`; nháp ngoài nguồn có `warnings` và xuất bản; nhân viên B nhận bản đã duyệt; đổi số
  → `contradiction`; chuyên gia nháp với queue_version cũ vẫn duyệt v2; nháp mở trước đó → `expert_owned` thay cho 409;
  dấu nháp sai vẫn 409.
- Chưa đạt: chuyên gia gọi Xác nhận nhận 502 `chat_unavailable` vì BFF đổi mọi 403 thành 502 (backend trả đúng 403
  `reviewer_forbidden`). Widget không hiện nút này cho chuyên gia. Script: `/srv/qs-technology/dev_review_e2e.py`.

## 2026-12-18 · Nới luồng nháp D-022 sau cờ · loại: quyết định

- Toma yêu cầu tắt draft_scope_changed, draft_unverified, draft_expired, review_outdated trong luồng Sửa/Xác nhận.
- Thêm `CRM_REVIEW_DRAFT_RELAXED` (mặc định tắt). Bộ kiểm nội dung nháp (`check_scope`, `check_revision`,
  `validate_facts`) chuyển thành `warnings` trên nháp, widget hiện dòng lưu ý và vẫn cho lưu. Nháp giữ 7 ngày.
- review_outdated do bản đã duyệt, nguồn, khóa liên kết hoặc phiếu chờ đổi trong lúc soạn: đi tiếp trên bản mới
  nhất, bảng quyết định D-020 vẫn áp dụng (đổi số → chuyên gia, bản chuyên gia → chuyên gia, nguồn hỏng → conflict).
  Ghi vào câu khác thì chuyển chuyên gia (`ambiguous`) thay cho lỗi.
- Giữ lỗi vì không có nội dung hợp lệ để lưu: revision/digest lệch (hai tab, bấm lặp), nháp đang soạn hoặc đã dùng,
  nháp hết hạn hoặc đã xóa. unsafe_knowledge, quyền và callback CRM `/decision` không đổi.
- Test: `test_review_relaxed.py` (3 test đơn vị, 1 kịch bản PostgreSQL tạm); kịch bản chặt cũ vẫn đạt.

## 2026-12-18 · Kiểm vòng học/duyệt CRM với câu đếm bộ điều khiển · loại: sự cố

- Chạy `scripts/widget_dev.py` in-process theo cờ crm-api (p149, nháp, trace), `QS_CRM_ROLLBACK=1`, OpenAI và Supabase
  thật, 10 lượt chạy: hỏi → nhân viên Xác nhận → nhân viên khác hỏi lại → hỏi diễn đạt khác. Không ghi dữ liệu thật.
- Lỗi 1 (đã sửa): `_scope` chỉ kiểm `answer_source == documents`, lượt `retrieval_status=error` vẫn tính là tài liệu nên
  câu "Hiện tôi chưa tra cứu được tài liệu…" được Xác nhận và xuất bản v1. Nay `error`, `partial_error`, `incomplete`
  trả 422 `turn_not_reviewable` (mã đã có, widget đã xử lý), áp cho cả nháp. Test `tests/learning_ai/test_review_scope.py`.
- Lỗi 2 (chưa sửa, chờ quyết định): khóa bản duyệt tính từ câu LLM chuẩn hoá. Cùng câu gõ cho hai câu khác nhau
  ("…bộ điều khiển?" và "…bộ điều khiển CNC?") nên trượt khóa; nhánh gần nghĩa đạt luật chữ nhưng dưới ngưỡng vector 0,95.
  2/10 lần hỏi lại đúng câu không nhận bản đã duyệt. Diễn đạt khác không nhận ở 10/10 lần (giới hạn đã biết).
- Rủi ro theo D-020: nhân viên Xác nhận câu sai ("4 bộ", "chưa xác nhận được") thì mọi người nhận "Phản hồi đã xác nhận".
- Kiểm CRM DEV thật (chỉ đọc) 3 ngày: 0 lượt lỗi, 2 phiếu duyệt. Truy xuất danh mục: [website-qa LOG](../website-qa/LOG.md).

## 2026-12-18 · Sửa nháp F54 và danh mục bộ điều khiển (D-022) · loại: thay đổi, triển khai, kiểm chứng

- CRM DEV trả 422 do nhầm thông số Feedrate override với chỉ thị và coi model có sẵn trong đáp án là đổi phạm vi. Lần thử đầu sau 90e175f còn gặp draft_unverified và thiếu nguồn thứ năm.
- Trong learning_ai, review/drafts.py chỉ chuẩn hóa nhãn khoảng phần trăm nguyên dòng ở trích đoạn. review/editor.py đối chiếu model gốc với nguồn khi câu hỏi không chỉ rõ model và yêu cầu giữ cách ghi số. repositories/drafts.py lấy 5 trích đoạn theo thứ tự. Thêm test trong test_review_drafts.py.
- Triển khai ce8ef79 lên DEV, 6 dịch vụ healthy. Nhúng widget từ localhost:3000 với ID thử. Hai lượt tạo nháp và xác nhận trả 200, xuất bản v1 có embedding. Hỏi lại cùng phiên và phiên mới ngày 18/12 lúc 11:35 UTC+7, cả 4 lượt có đúng khóa v1 trong prompt và trích S1. AI gộp 5 model thành một dòng dù bản lưu xuống dòng.
- Không đổi API, SSE, schema hay quyền duyệt. Chưa kiểm trên trang ERP có đăng nhập.

## 2026-12-17 · Mở nháp cho toàn bộ CRM DEV (D-022) · loại: thay đổi

- Theo yêu cầu người dùng, bỏ giới hạn hai ID tại FeedbackService.access. Giữ kiểm tra tenant và vai trò, không cấp thêm quyền duyệt hàng chờ. Tắt bằng crm-drafts nếu cần.
- Kiểm thử test_dev_drafts_for_all_roles_with_tenant_isolation bao gồm nhân viên ngoài nhóm cũ, chuyên gia, tenant khác và tắt cờ. Không thay đổi truy xuất hay schema.

## 2026-12-17 · Thử giới hạn trên CRM DEV (D-022) · loại: quyết định

- Người dùng yêu cầu deploy. Chỉ bật nháp cho widget Workspace dùng chung ID workspace-dev-staff và qs-p15-dev-test. Giữ quyền chuyên gia theo cấu hình hiện có.
- Kiểm cùng điều kiện tại access, soạn, xác nhận, sửa trực tiếp và status. Đã áp SQL trong qs_crm_dev, kiểm RLS và quyền trình duyệt. Chưa triển khai rộng vì truy xuất gần đúng còn bỏ sót.

## 2026-12-17 · Đánh giá D-022 trước khi bật DEV · loại: đánh giá

- Bộ kiểm thông số dùng chung cho soạn nháp và so sánh D-020. Giữ nhãn và cảnh báo khi định dạng. Khớp nội dung đã xuất bản giữa xác nhận, thử lại và mở lại phiên.
- [A/B trong lab](../../reports/2026-12-17-review-draft/ab.md) đạt 60/60 ca chặn lỗi. Bản B lấy được 4/20 cách hỏi lại ở 50.000 hàng. Giữ cờ tắt, cần kiểm tra tìm kiếm gần đúng với dữ liệu đại diện hơn.

## 2026-12-17 · D-022 thử sửa qua nháp AI · loại: quyết định

- Người dùng yêu cầu triển khai theo mock trong lab và dùng OpenAI. Mỗi lượt chỉ có một phiếu nên tách nháp khỏi đường ghi thật.
- Bổ sung dịch vụ soạn, bảng nháp riêng, API, kiểm quyền và phiên bản khi xác nhận. Nhân viên và chuyên gia dùng cùng đường xuất bản D-020–021. Đã tái hiện và thêm kiểm tra mất lệnh kỹ thuật khi định dạng lại.
- [Hợp đồng](../../api_guidelines.md) và [kiểm chứng](../../reports/2026-12-17-review-draft/lab.md) bằng Chromium, PostgreSQL, pgvector và OpenAI với dữ liệu mẫu.
- Chưa áp dụng cho dữ liệu dùng chung. Cần đánh giá thêm trước khi triển khai.

## 2026-12-17 · Bản mẫu sửa câu trả lời theo góp ý · loại: tài liệu

- [Sửa bằng góp ý](../../reports/2026-12-17-review-draft/README.md) chạy ngoại tuyến. Đề xuất tách góp ý, soạn nháp và xác nhận đúng phiên bản trước khi ghi hoặc chuyển chuyên gia. Giữ D-020 và D-021.
- Kiểm bằng Playwright trên Chromium ở 8 chiều rộng. Chưa đổi ứng dụng, dữ liệu, API hay DEV. Chưa gọi model thật.

## 2026-12-17 · Triển khai và đo P1.4.9, C2 trên CRM DEV · loại: đánh giá

- [A/B CRM DEV](../../reports/2026-12-17-crm-dev-ab/README.md) áp crm_review_lookups.sql trong qs_crm_dev, kiểm quyền và khóa ngoại. Bật khóa phụ, I/O và đối chiếu điều kiện.
- Hỏi chuyên gia, duyệt câu chỉnh rồi hỏi lại nhận 3/3 ở B. Hoàn tác giao dịch, giữ dữ liệu cũ. Còn 3 biến thể K03 sai kho ở bộ mô phỏng.

## 2026-12-17 · Rà soát kho của bản duyệt khi thay đổi định tuyến · loại: thay đổi

- [P1.4.9](../../reports/2026-12-17-p149-conditions/README.md) trong lab. Đổi review_paraphrase.py và test_review_paraphrase.py, kiểm đích sửa, duyệt v2 và nguồn hết hạn. Không tự chuyển kho.
- Cùng kho đạt 30/33 ở cả hai nhánh. Sau hai bản duyệt kỹ thuật mô phỏng đạt 33/33 ở B.
- Kiểm chứng: pytest tests với QS_REVIEW_DOCKER=1 đạt 1.889, bỏ qua 16. npm test đạt 159, build đạt. Lint còn 1.059 lỗi và 5 cảnh báo như P1.4.8.
- Chưa kiểm / mở tiếp: độ trễ widget và tính ổn định trên hội thoại chưa dùng để phát triển. Chưa bật DEV.

## 2026-12-17 · Đối chiếu bản duyệt sau khi phân tích lại · loại: thay đổi

- [P1.4.8](../../reports/2026-12-17-p148-analysis/README.md) trong lab. Kiểm cả đích sửa và đọc, 0/24 ca đổi điều kiện bị ghép sai. Không chuyển bản cũ tự động.
- Trong kho tạm nhận đúng 21/24 câu. Duyệt lại bù mòn X với nguồn kỹ thuật đưa kết quả lên 23/24 trong thử nghiệm riêng.

## 2026-12-17 · Bảo vệ đích sửa khi khách đổi cách hỏi · loại: thay đổi

- [P1.4.7](../../reports/2026-12-17-p147-paraphrase/README.md) trong lab. Kiểm hành trình nhân viên sửa, hỏi lại khác cách, chuyên gia duyệt v2 và nguồn hết hiệu lực trong test_review_paraphrase.py.
- Giữ 75/75 ca trùng, nhận 22/30 biến thể khi kiểm soát phân tích. Chưa ghép nhầm 45 ca đổi điều kiện trong lab.

## 2026-12-17 · Tra biến thể nhãn I/O khi hỏi lại · loại: thay đổi

- [P1.4.5–6](../../reports/2026-12-17-p145-p146/README.md) chỉ trong lab. review_lookup.py, review_keys.py và feedback.py tra tối đa hai digest cùng phạm vi. Đọc và đích sửa 8 → 9/10, đạt 10/10 sau duyệt lại K03 mô phỏng.
- Kiểm bằng test_review_sections.py và A/B trên pgvector tạm. Không tự chuyển kho. Vẫn chỉ khớp 6/18 biến thể diễn đạt. Không đổi dữ liệu DEV.

## 2026-12-17 · Kiểm bản duyệt khi xếp hạng lại (D-020) · loại: đánh giá

- [126 cặp qua 5 vòng](../../reports/2026-12-17-p1-rerank/README.md) không có trường hợp lệch giữa nguồn lấy được và đích sửa. Giữ 75/75, ghép sai 0/33 và nhận 6/18 khi diễn đạt lại. Cả 12 câu gần nghĩa còn thiếu có cosine dưới 0,95.
- `retrieval/review_lookup.py` kiểm thêm thuật ngữ khi bật P0 và P1. `test_crm_review_postgres.py` chạy hai nhánh nhân viên và chuyên gia, kiểm nhận lại v2 qua phiên mới. Không đổi schema hay quyền.

## 2026-12-17 · Chọn đúng bản khi sửa và hỏi lại (D-020) · loại: thay đổi

- [Thử nghiệm P21–P22](../../reports/2026-12-17-review-lookup/README.md) tách bản số trục và trục chính, giữ khóa phụ qua các lần viết lại. Có xung đột thì không chọn để ghi đè. Cờ mặc định tắt.
- `review/feedback.py` kiểm lại khi xuất bản, `repositories/reviews.py` lưu khóa cùng giao dịch. Thêm bảng tùy chọn `crm_review_lookups`. Không đổi API.
- `QS_REVIEW_DOCKER=1` và pytest toàn backend đạt 1.761 test, 16 bỏ qua. Đã kiểm hai vai và phiên mới nhận v2 trong lab. Chưa xác nhận trên CRM thật.

## 2026-12-17 · Kiểm ghép khi hỏi lại và khi sửa với embedding thật · loại: đánh giá

- [Kết quả PostgreSQL tạm](../../reports/2026-12-17-pipeline-audit/embedding/README.md) lấy lại 10/10 bản trùng khóa và 10/30 khi phân tích lại câu gốc. Trong 20 lượt bỏ sót, 19 dưới ngưỡng và 1 bị lọc điều kiện.
- FeedbackService._target chọn khóa số trục khi hỏi trục chính trên ba model. Không thử ghi đè. Cần chặn sai thuộc tính cả lúc đọc và lúc ghép bản sửa. 61 test backend liên quan đạt. Không thay D-020, D-021, quyền và kho DEV.

## 2026-12-17 · Kiểm bản duyệt và quy mô trên PostgreSQL tạm · loại: đánh giá

- [Khảo sát](../../reports/2026-12-17-pipeline-audit/README.md) đưa 10/10 bản trùng khóa và 6/10 bản khi đổi câu chuẩn hóa với vector giữ nguyên vào prompt. Thử đảo chiều tín hiệu lọt bộ lọc. HNSW có thể bỏ sót khi vector sai model tập trung gần truy vấn.
- Kiểm phiên bản, nguồn đổi, tenant khác và kho tới 50.000 bản. 41 test liên quan đạt, có Docker. Chưa đổi D-020, D-021, ngưỡng, dữ liệu DEV hoặc quyền. Cần đối chiếu đồng thời đường đọc và đường ghép khi sửa.

## 2026-12-17 · Đề xuất kiểm khóa theo nghĩa và trả lời trực tiếp · loại: tài liệu

- [Kế hoạch DEV](../../reports/2026-12-17-chatbot-plan/README.md) nêu cách bảo toàn khóa cũ, nguồn, quyền và lịch sử duyệt khi không gọi model, cùng đợt hồ sơ kỹ thuật thử.
- Chưa đổi D-020, D-021, dữ liệu hay cấu hình. Cần kiểm hai vai và thu hồi nguồn trước khi mở trả trực tiếp.

## 2026-12-16 · Fast Path dùng đúng bản đang hiệu lực khi hỏi lại trùng khóa · loại: kiểm chứng

- Đính chính STATE. CRM DEV đã bật ghi review trong `qs_crm_dev`. API Website DEV vẫn tắt đọc câu đã duyệt.
- Kiểm chứng qua BFF, CRM API và Supabase trên bản sao DEV `1a4ffec-p11`, giao dịch rollback. [Kết quả và cách đo](../../reports/analysis_fast_path_2026-12-16.md#hỏi-lại-sau-duyệt-trên-widget-crm-dev).
- 24/24 trace dùng Fast Path. 14/14 lượt hỏi lại trùng khóa trích đúng vai trò và phiên bản, gồm lúc chờ và sau khi từ chối đề xuất. Chỉ 2/6 biến thể đạt ngưỡng 0,95 và trích câu đã duyệt. Đổi chữ số thành chữ có thể gây cảnh báo mâu thuẫn.
- 55 test pytest về Fast Path, khóa nội dung, luật so sánh và duyệt đạt. Dừng hai container thử, số bản ghi trước và sau bằng nhau. Không đổi API hay cấu hình.
- Chưa kiểm thao tác trên trình duyệt, danh tính ERP thật hoặc lưu qua khởi động lại. Cần đánh giá thêm các cách hỏi cùng ý.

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
