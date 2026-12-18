# Nhật ký luồng website-qa

Nhật ký phát triển, **mục mới nhất ở trên**. Chỉ thêm mục mới, không sửa mục cũ; nếu mục
cũ sai, thêm mục mới đính chính. Sau khi thêm mục, viết lại [STATE.md](STATE.md).
Mẫu mục: [../_template/LOG.md](../_template/LOG.md).

Các mục tới 2026-10-29 (nguyên văn từ `current-state.md` và `architecture.md`):
[LOG-archive-2026-11-11.md](LOG-archive-2026-11-11.md). Lịch sử session, service key, lease,
tracing: [chat-platform/LOG.md](../chat-platform/LOG.md).

## 2026-12-18 · P0.8 và P0.9 trên DEV cô lập · loại: kiểm chứng

- [A/B DEV cô lập](../../reports/2026-12-18-p09-dev-isolated/README.md) So sánh 10c3278 với c57f649 qua BFF. Trả trực tiếp số trục F54 đúng 2/2, giảm 1,865 → 0,473 s. Giữ nguyên DEV chính. Không thay đổi API, SSE hay schema DB.

## 2026-12-18 · So sánh có bản duyệt và điều kiện kết hợp · loại: thử nghiệm

- [P0.9 lab](../../reports/2026-12-18-p09-lab/README.md) Thêm cách hỏi tổng quan, giữ bản duyệt đầu tiên. Chỉ lấy thêm dòng màn hình cùng nguồn khi đúng cột, phiên bản, hash và kích thước. Cờ CRM_COMPARISON_CONTEXT_LAB mặc định tắt. Không đổi HTTP, SSE, schema DB hoặc DEV.
- Sửa comparison.py, retriever.py, table_columns.py và doc_chunk_v2_repository.py. Dùng lại ứng viên SQL và kiểm hash sau fetch. Truy xuất đúng 11/12 → 12/12 cách hỏi trên 983 chunk và 6 bản duyệt mẫu.
- So sánh 24 cặp câu trả lời. Phần bổ sung màn hình giữ đúng cột 4/4 lần. Kiểm thử 2.113 bài backend qua, 30 bỏ qua. Chưa đo từ trình duyệt trên DEV.

## 2026-12-18 · Bản duyệt trong so sánh và trả lời số trục · loại: thử nghiệm

- [P0.8 lab](../../reports/2026-12-18-p08-lab/README.md) Tra theo nhóm câu tương đương cho đúng cặp model và tiêu chí. dev_scope chỉ hiển thị thẳng một câu số trục đúng mẫu có nguồn đã xác nhận duy nhất. Các trường hợp còn lại giữ bước đối chiếu của model. Cờ CRM_REVIEW_EVIDENCE_LAB mặc định tắt. Không thay đổi HTTP, SSE, schema DB hay DEV.
- Sửa comparison.py, review_lookup.py, retriever.py, doc_chunk_v2_repository.py và answer_composer.py. PostgreSQL tạm có 983 chunk và 6 bản duyệt mẫu. Trúng 6/12 → 11/12 cách hỏi có bản duyệt phù hợp. Cả hai nhánh trả lời đúng 8/8 lượt số trục. Chưa tái hiện được từ chối tự phát.
- Kiểm thử backend qua 2.101 bài, bỏ qua 30. Cần kiểm thêm phiên thật và trường hợp có điều kiện trước khi mở rộng.

## 2026-12-18 · So sánh theo nhu cầu · loại: thử nghiệm

- [P0.6–7](../../reports/2026-12-18-comparison-lab/README.md) So sánh catalog ưu tiên độ phủ theo mục đích. Chỉ kích hoạt trong lab. RETRIEVAL_COMPARISON_FOCUS_ENABLED phân biệt tổng quan với tiêu chí cụ thể theo câu gốc và câu viết lại. Xếp lại trong từng nhóm D-014, giữ nguyên hạn mức và điểm gốc. Chủ đề lạ không được tự nâng hạng thông tin tổng quan. Kiểm thử A/B với 983 chunk công khai và 6 bản duyệt mẫu. Không đổi HTTP, SSE hay schema DB.

## 2026-12-18 · Bảng so sánh và số nguồn · loại: sửa lỗi

- Widget mặc định ẩn số nguồn khi câu trả lời có ít nhất 4 lần trích (có nút bật lại). Với nhân viên, danh sách so sánh cũ đúng mẫu hai model có đủ nguồn được dựng lại thành hai bảng. AnswerMarkdown.test.jsx kiểm tra 21 trích dẫn, thứ tự model và trường hợp giữ nguyên. Chromium kiểm bố cục thu gọn ở 320, 360 và 430 px. Chưa triển khai DEV. Giữ nguyên dữ liệu lưu, API và SSE.

## 2026-12-18 · CSKH và quyền báo cáo CRM DEV · loại: triển khai

- P0.3–5 bật riêng trên pipeline CRM DEV qua crm-style, crm-social và crm-independent. Các câu ngoài điều kiện dùng luồng cũ. [Vận hành](../../rules/deploy-rules.md). Kiểm bằng pytest và test BFF. Không đổi DB, HTTP hay SSE.

## 2026-12-18 · CSKH P0.3–P0.5 · loại: thử nghiệm

- P0.3 đổi giọng tư vấn, P0.4 phân biệt giao tiếp với nghiệp vụ, P0.5 thử câu độc lập có lịch sử. [Lab CSKH](../../reports/2026-12-18-service-lab/README.md). Chạy riêng trong lab với ba cờ CRM_LAB_STYLE, CRM_LAB_SOCIAL và CRM_LAB_INDEPENDENT. Không triển khai DEV.

## 2026-12-18 · P0 CRM DEV · loại: thử nghiệm

- P0.1 CRM DEV kiểm câu trả lời trong một lần gọi có cấu trúc, chỉ phát sau khi đối chiếu đoạn nguồn. P0.2 tra đúng câu đã khôi phục khi đổi model, không dùng vector gần nghĩa để nối câu rút gọn. [A/B 20 cặp](../../reports/2026-12-18-dev-scope/README.md).
- Cờ mặc định tắt. Không đổi schema SQL. Kiểm pytest, widget và DB tạm.

## 2026-12-18 · Danh mục chuẩn 7 dòng, 11 mã · loại: quyết định

- Toma chốt: 7 dòng theo thứ tự F54, F86, F10T, Astro 10S, Astro 6AH, Astro 6AV, Astro 10i; 11 mã kể cả bản EtherCAT
  (F86E, 6AHE, 6AVE, 10iVE). Ghi vào `REGISTRY["product_lines"]`; `validate_registry` buộc mỗi mã thuộc đúng một dòng.
- Sau `RETRIEVAL_CATALOG_LISTING_ENABLED`, câu liệt kê/đếm danh mục có khối `<catalog>` (thứ tự, tên, mã, số dòng, số mã)
  và chỉ dẫn lấy số theo danh mục, không đếm tên trong nguồn. Tra cứu theo dòng đi theo thứ tự này
  (`retrieval/catalog_listing.py`). Luồng agent không đổi (CatalogLookupStage).
- Kiểm in-process, rollback, 3 lần × 4 bước: 12/12 câu ra 7 dòng đúng thứ tự, 11 mã; hỏi lại và diễn đạt khác cũng đúng.
  Backend 1982 đạt, 29 bỏ qua, 1 lỗi có sẵn (`test_f86_baseline`, CRLF).

## 2026-12-18 · Tra cứu câu liệt kê danh mục theo từng dòng · loại: thay đổi

- Kiểm "hiện tại công ty có bao nhiêu bộ điều khiển" trên CRM DEV (in-process, rollback): top-k chung lấy 5 mảnh bảng
  chọn (similarity 0,37–0,53), câu trả lời dao động 2/4/"chưa xác nhận"; lượt thật 03:35 UTC đếm 8 vì tách "ASTRO 10i"
  và "ASTRO 10i Controller". Chưa có lỗi tiến trình hay lượt hỏng trong 3 ngày.
- Thêm `RETRIEVAL_CATALOG_LISTING_ENABLED` (mặc định tắt): `lookup.product_catalog` không model, không điều kiện → mode
  `catalog_listing`, tra từng dòng của coverage catalog (7), 1 chunk riêng mỗi dòng + 2 chunk chung; câu đã duyệt tra
  trước trên lần tìm không lọc; trace không ghi model để khóa duyệt giữ model rỗng.
- Bật cờ: 5/6 câu nêu đủ 7 dòng, 2 câu đếm "ASTRO 6AV/H" thành dòng thứ 8; bỏ chunk chung thì 2/4 câu chỉ ra 5 dòng.
  LLM vẫn đếm, chưa có số cố định. Test: 3 test mới trong `tests/chatbot/test_retrieval.py`.

## 2026-12-17 · Mở nháp cho toàn bộ CRM DEV (D-022) · loại: thay đổi

- Theo yêu cầu người dùng, bỏ giới hạn hai ID tại FeedbackService.access. Giữ kiểm tra tenant và vai trò, không cấp thêm quyền duyệt hàng chờ. Tắt bằng crm-drafts nếu cần.
- Kiểm thử test_dev_drafts_for_all_roles_with_tenant_isolation bao gồm nhân viên ngoài nhóm cũ, chuyên gia, tenant khác và tắt cờ. Không thay đổi truy xuất hay schema.

## 2026-12-17 · Thử giới hạn trên CRM DEV (D-022) · loại: quyết định

- Người dùng yêu cầu deploy. Chỉ bật nháp cho widget Workspace dùng chung ID workspace-dev-staff và qs-p15-dev-test. Giữ quyền chuyên gia theo cấu hình hiện có.
- Kiểm cùng điều kiện tại access, soạn, xác nhận, sửa trực tiếp và status. Đã áp SQL trong qs_crm_dev, kiểm RLS và quyền trình duyệt. Chưa triển khai rộng vì truy xuất gần đúng còn bỏ sót.

## 2026-12-17 · Đánh giá D-022 trước khi bật DEV · loại: đánh giá

- Đã thử Chromium trên widget lab với hai vai đến v3. Lần chạy riêng đo trung vị 1.277 ms khi soạn và 95 ms khi xác nhận. Không đổi Fast Path, prompt chat hay xếp hạng.
- [A/B trong lab](../../reports/2026-12-17-review-draft/ab.md) đạt 60/60 ca chặn lỗi. Bản B lấy được 4/20 cách hỏi lại ở 50.000 hàng. Giữ cờ tắt, cần kiểm tra tìm kiếm gần đúng với dữ liệu đại diện hơn.

## 2026-12-17 · D-022 thử sửa qua nháp AI · loại: quyết định

- Người dùng yêu cầu triển khai theo mock trong lab và dùng OpenAI. Mỗi lượt chỉ có một phiếu nên tách nháp khỏi đường ghi thật.
- Widget CRM và hàng chờ dùng chung khung nhập góp ý, đối chiếu, chỉnh toàn văn, mở rộng và xác nhận qua BFF. Giữ Hỏi và Xác nhận. Khi không có cờ, Sửa dùng hợp đồng cũ.
- [Hợp đồng](../../api_guidelines.md) và [kiểm chứng](../../reports/2026-12-17-review-draft/lab.md) bằng Chromium, PostgreSQL, pgvector và OpenAI với dữ liệu mẫu.
- Chưa áp dụng cho dữ liệu dùng chung. Cần đánh giá thêm trước khi triển khai.

## 2026-12-17 · Bản mẫu sửa câu trả lời theo góp ý · loại: tài liệu

- [Sửa bằng góp ý](../../reports/2026-12-17-review-draft/README.md) chạy ngoại tuyến. Bản mẫu widget có ô góp ý trống mở rộng được, kiểm nháp, sửa tiếp và đối chiếu trong cùng tin nhắn.
- Kiểm bằng Playwright trên Chromium ở 8 chiều rộng. Chưa đổi ứng dụng, dữ liệu, API hay DEV. Chưa gọi model thật.

## 2026-12-17 · Nạp danh sách model kỹ thuật cho widget CRM · loại: thay đổi

- [Nạp model CRM DEV](../../reports/2026-12-17-crm-technical-coverage/README.md) khắc phục trường hợp chỉ nhận F86 khi bắt đầu phục vụ. Chuyển hàm nạp sang retrieval/coverage.py, dùng lại tại app/main.py và scripts/widget_dev.py. Giữ quyền, API, SSE và SQL.
- Đã triển khai 72fbc22. 20 cặp chat DEV giảm trung bình 2,74 → 2,40 giây, p90 tăng 3,27 → 3,53 giây. Nhận đúng chunk đích 1 → 14/14, câu kỹ thuật đạt đầy đủ 1 → 10/14.
- Kiểm chứng bằng test_retrieval_v2_wiring.py và pytest tests với QS_REVIEW_DOCKER=1, đạt 1.910, bỏ qua 16. npm test đạt 159, build đạt. Lint còn 1.059 lỗi và 5 cảnh báo giống trước.
- Mở tiếp việc giải thích nguồn 6AVE, ràng buộc mô phỏng và điều kiện tuổi thọ dao. Chưa đo trình duyệt ERP.

## 2026-12-17 · Triển khai và đo P1.4.9, C2 trên CRM DEV · loại: đánh giá

- [A/B CRM DEV](../../reports/2026-12-17-crm-dev-ab/README.md) triển khai 8f5dc1e và 0c2a072 qua deploy.sh. Thêm lựa chọn thử trong dev_profile.py, dev_single_answer.py, AnalysisStage và AnswerComposer, kiểm bằng test_compact_analysis.py. Mặc định tắt, không đổi contract.
- B đạt 15/20 so với 13/20 của A. Trung bình tới done 3,06 → 2,18 giây. Đã tắt C2 sau khi đo 2,76 giây và 13/20. Giữ B trên CRM DEV.
- Kiểm chứng: pytest tests với QS_REVIEW_DOCKER=1 đạt 1.908, bỏ qua 16. npm test đạt 159, build đạt. Lint còn 1.059 lỗi và 5 cảnh báo giống trước. 60/60 lượt SSE hoàn tất trong giao dịch cô lập.
- Mở tiếp: widget chưa nạp thêm model có tài liệu kỹ thuật như API chính. Cần kiểm riêng F54 và F10T. Chưa kiểm trình duyệt ERP thật.

## 2026-12-17 · Thử model và prompt phân tích, trả lời trong lab · loại: thay đổi

- [P1.5.1–2](../../reports/2026-12-17-p15-model-prompt/README.md) thêm compact.py và evals/analysis_profiles.py, cập nhật prompt_builder.py, analyzer.py, analysis_stage.py và kiểm thử phiên bản, schema, chọn nhánh. Giữ v2 mặc định và contract bên ngoài.
- Trên 30 câu phức tạp, ước tính trung bình 7,89 → 7,16 giây với B3 nhưng giảm 30 → 29/33 bản duyệt. C khôi phục 30/33. C2 đạt 27/30 câu trả lời, mất 7,76 giây. Chưa triển khai DEV.
- Kiểm chứng: phát lại 120 câu, kiểm 372 lượt truy xuất và 120 câu trả lời. pytest tests với QS_REVIEW_DOCKER=1 đạt 1.905, bỏ qua 16. npm test đạt 159, build đạt. Lint còn 1.059 lỗi và 5 cảnh báo như P1.4.9.
- Chưa kiểm / mở tiếp: dữ liệu mới độc lập, chuyên gia chấm và đo trực tiếp ở widget. Cần tách triệu chứng khỏi điều kiện ở S08.

## 2026-12-17 · Kiểm điều kiện và phân tích câu kỹ thuật CRM · loại: thay đổi

- [P1.4.9](../../reports/2026-12-17-p149-conditions/README.md) trong lab. Đổi standalone_lookup.py, analysis_stage.py, answer_composer.py và thêm answer_conditions.py. Đo bằng 92 phản hồi và test_conditional_lookup.py.
- Trong lab, trung bình hoàn tất 30 câu phức tạp 10,14 → 8,52 giây. 20 câu vẫn qua v2 gần như không giảm.
- Kiểm chứng: pytest tests với QS_REVIEW_DOCKER=1 đạt 1.889, bỏ qua 16. npm test đạt 159, build đạt. Lint còn 1.059 lỗi và 5 cảnh báo như P1.4.8.
- Chưa kiểm / mở tiếp: độ trễ widget và tính ổn định trên hội thoại chưa dùng để phát triển. Chưa bật DEV.

## 2026-12-17 · Phân tích nhanh câu CRM có đủ thông tin · loại: thay đổi

- [P1.4.8](../../reports/2026-12-17-p148-analysis/README.md) trong lab. Thêm standalone_lookup.py và test_standalone_lookup.py. Giữ nguyên prompt, dùng cờ riêng. Gặp một hồi quy ở bản duyệt bù mòn trục X nằm sai kho.
- Trong lab, đúng ý định và kho 45 → 48/48, nhận bản duyệt 16 → 21/24 khi diễn đạt lại. Chưa bật DEV.

## 2026-12-17 · Kiểm câu hỏi diễn đạt lại khi lấy nguồn duyệt · loại: thay đổi

- [P1.4.7](../../reports/2026-12-17-p147-paraphrase/README.md) trong lab. Thêm review_paraphrase.py, truyền review_expand nội bộ và đối chiếu ứng viên trước rerank. Chưa đổi prompt hay widget.
- Với phân tích cố định, tăng 6 → 22/30 câu tương đương và chặn ca sai về tuổi thọ dao.

## 2026-12-17 · Ưu tiên mục kỹ thuật khi xếp hạng · loại: thay đổi

- [P1.4.5–6](../../reports/2026-12-17-p145-p146/README.md) chỉ trong lab. Retriever và evidence.py ưu tiên tiêu đề khớp nghiệp vụ với dấu hiệu trong bảng. Nguồn cuối 14 → 18/28 trên v3 và 16 → 17/28 trên v2.
- Kiểm bằng test_review_sections.py và A/B trên pgvector tạm. K04 có bảng tham số nhưng chưa xác nhận thứ tự. Giữ mặc định tắt và cần bộ câu hỏi độc lập.

## 2026-12-17 · Thử khung phân tích v3 · loại: thay đổi

- [P1.4](../../reports/2026-12-17-p14-analysis/README.md) thêm lựa chọn trong prompt_builder, analysis/refine.py và AnalysisStage. Không đổi mặc định v2 hoặc contract.
- 36 cặp phân tích, 28 cặp truy xuất, 10 cặp bản duyệt và 4 cặp lời đáp. K03 và K04 vào đúng kho nhưng mất nguồn dưới top-k. Giữ v2 vì B mất hai bản duyệt. Đã kiểm test_analysis_refine và test_analysis_prompt_version.
- Cần kiểm khóa K02, phân loại lại bản duyệt K03 với chuyên gia và kiểm ngữ cảnh B08 trước khi thử DEV.

## 2026-12-17 · Xếp hạng lại và kiểm tra nguồn sau cắt · loại: thay đổi

- [P1 trong lab](../../reports/2026-12-17-p1-rerank/README.md) chạy 5 vòng đối chứng. Giữ nguồn chính 24 → 34/38 khi cố định truy vấn và 11 → 14/28 khi qua phân tích. 40 cặp lời đáp có 10 tốt hơn, 28 ngang điểm và 2 kém hơn.
- `retrieval/evidence.py`, `retriever.py` và `stages/answer_composer.py` thêm quy tắc sau cờ mặc định tắt. Đã kiểm `tests/chatbot/test_evidence.py`, không thay giới hạn 6/5 hay HTTP và SSE.
- Còn lỗi nhận ngôn ngữ ở S02, thiếu ứng viên và nhầm xuất xứ nguồn ở M07. Chưa kiểm bộ giữ kín hoặc widget thật.

## 2026-12-17 · Tách nguồn số trục khỏi trục chính · loại: thay đổi

- `execution_stage.py`, `retrieval/review_lookup.py`, repository v2 và `retriever.py` dùng điều kiện chung với luồng duyệt. `answer_composer.py` chỉ thêm chỉ thị về hai nhãn cho truy vấn spindle khi bật thử nghiệm. Giữ nguyên API và Fast Path.
- [82 cặp trong lab](../../reports/2026-12-17-review-lookup/README.md) nhận đúng 30/30 câu hỏi lại và 24/24 biến thể số trục, ghép sai 0/15. Trong 12 câu sinh về trục chính, 9 câu hỏi rõ ý khách. Chưa đo trên trình duyệt.

## 2026-12-17 · Đo truy vấn thật của hai prompt trên kho thử · loại: đánh giá

- [Báo cáo embedding](../../reports/2026-12-17-pipeline-audit/embedding/README.md) ghi nhận 211 đầu vào, 8.735 token, đối chiếu 28 câu có đoạn tham chiếu và 38 câu có nhãn chunk. Nới giới hạn tăng số nguồn đúng trong ngữ cảnh nhưng không tăng số trúng trong ba vị trí đầu.
- Phân tích nhận đúng spindle ở cả hai prompt. Nguồn duyệt về số trục xuất hiện nhầm cho cả ba model, 3/4 lời đáp F54 lệch thuộc tính trong lab. Đã cập nhật phạm vi thử tiếp. Chưa đổi API, cấu hình, SQL hay dữ liệu DEV.

## 2026-12-17 · Kiểm tra theo bước bằng Codex và PostgreSQL tạm · loại: đánh giá

- [Khảo sát và số liệu](../../reports/2026-12-17-pipeline-audit/README.md) gồm 37 trace, 96 lượt phân tích, 60 câu có vector lưu sẵn, 30 lời đáp. B tăng nhãn đầu đúng từ 43 lên 47/48 nhưng p90 phân tích tăng. Tìm kết hợp có nhóm nguồn đích ở 41/48 ca, giữ trang đích ở 24/48.
- [Phạm vi thử tiếp](../../reports/2026-12-17-chatbot-plan/evaluation.md) tách tác động của prompt, điều kiện, chọn nguồn và bước sinh. Chưa có vector câu viết lại A/B. Không sửa prompt chạy thật, model, API hay dữ liệu DEV.

## 2026-12-17 · Lập kế hoạch kiểm an toàn và chọn model trên DEV · loại: tài liệu

- [Kế hoạch P0–P3](../../reports/2026-12-17-chatbot-plan/README.md) và [quy trình A/B/C](../../reports/2026-12-17-chatbot-plan/evaluation.md) tách số đo trước thay đổi, hồi quy an toàn và đợt so sánh model trên 100 ca giữ kín.
- [Danh sách việc](../../reports/2026-12-17-chatbot-plan/backlog.csv) và [lịch phân bổ](../../reports/2026-12-17-chatbot-plan/schedule.csv) là dữ liệu kế hoạch. Chưa xây bộ giữ kín, chạy API hay thay đổi model, schema, SSE hoặc cấu hình.
- Còn kiểm quyền và ngân sách API dự án, xác minh bằng kỹ thuật viên và đo widget thật.

## 2026-12-17 · Sol đạt điểm trả lời cao nhất, Luna 6 nhanh nhất qua Codex · loại: đánh giá, kiểm chứng

- Chốt [32 tình huống và tiêu chí](../../reports/2026-12-17-models/questions.psv) trước khi tham khảo prompt trong đợt đo. Tách 96 lượt phân tích khỏi 96 lượt sinh với tài liệu cấp cố định. Không gọi API của DEV, không đổi giao diện, contract, model hay cấu hình dịch vụ.
- Kiểm chứng [báo cáo và đầu ra từng ca](../../reports/2026-12-17-models/README.md). Sol 6.2 low đạt 55/64 điểm sinh, Luna 6 low 37/64, Luna 5.6 low 33/64. Trung vị tổng thời gian hai bước qua Codex lần lượt 10,85, 8,12 và 10,98 giây. Cả ba có lỗi nghiêm trọng ở S04.
- Chromium 1440 và 390 px kiểm 32 ca, 96 đáp án và bộ lọc. npm test 159 đạt, npm run build đạt, npm run lint còn 1.059 lỗi và 5 cảnh báo đã có từ trước trong bản sao cũ và mock-preview.
- Chưa kiểm tài khoản API dự án, chi phí API, kết quả truy xuất và thời gian widget với ba model. Cần kỹ thuật viên đánh giá độc lập và bộ câu mới trước khi triển khai.

## 2026-12-16 · Widget CRM truy xuất câu đã duyệt sau Fast Path · loại: kiểm chứng

- Kiểm chứng trên bản sao DEV có rollback. 14/14 lượt trùng khóa trích đúng bản hiện hành. 2/6 biến thể trích câu duyệt, 4/6 chỉ trích tài liệu. [Chi tiết kiểm thử](../../reports/analysis_fast_path_2026-12-16.md#hỏi-lại-sau-duyệt-trên-widget-crm-dev).
- Chưa kiểm trên trình duyệt trong đợt này. API Website DEV tắt đọc kho duyệt. Không đổi hành vi ứng dụng.

## 2026-12-16 · Fast Path giảm thời gian chờ ở câu số trục trên DEV · loại: triển khai, kiểm chứng

- Theo yêu cầu P1.1, thêm analysis/axis_lookup.py, nối AnalysisStage qua main.py và widget_dev.py, cấu hình trong core/config.py và deploy/dev/compose.yaml. Chỉ nhận câu hỏi độc lập khớp toàn văn về F54, F86, F10T. Giữ nguyên câu truy xuất, kiểm model, lập kế hoạch và sinh theo tài liệu. Không áp cho Agent, demo hoặc đoạn hội thoại có chủ đề khác trong lịch sử đã nạp.
- Kiểm chứng [A/B và lần kiểm lại](../../reports/analysis_fast_path_2026-12-16.md). Bản chọn 1a4ffec-p11 trên DEV từ mã chưa commit. P0 đã push tới feature/deploy_ai_service ở 1a4ffec. Bỏ phiên bản chuẩn hóa câu truy xuất vì một ca nối tiếp sai ý định.
- test_axis_lookup.py 22 đạt. Pytest toàn bộ 1692 đạt, 21 bỏ qua. npm test 159 đạt, npm run build đạt, npm run lint còn 1059 lỗi và 5 cảnh báo trong bản sao cũ và mock-preview.
- Chưa kiểm tải thực tế của khách. Theo dõi chất lượng trả lời về tùy chọn PLC, còn 14/60 lượt có dấu hiệu lẫn thông số.

## 2026-12-16 · Đo thời gian hiển thị thật trong iframe CRM DEV · loại: triển khai, kiểm chứng

- Chatbot.jsx và useWidgetTiming.js đo khung hình có trạng thái, nội dung đầu tiên và lượt có history_id. BFF config.js, embed.js, routes.js và Caddy DEV chỉ nhận số đo theo [hợp đồng](../../api_guidelines.md). Ghép theo history_id với trace riêng của [chat-platform](../chat-platform/LOG.md).
- Kiểm chứng bằng useWidgetTiming.test.jsx và chat_proxy.test.js. Frontend 159 đạt, BFF 33 đạt, build đạt. Lint các file sửa đạt, toàn repo lỗi ở bản sao và mock-preview. Đã đối chiếu 7/7 lượt sau deploy trong [báo cáo P0](../../reports/widget_p0_2026-12-16.md).
- Chưa kiểm trên thiết bị thật của khách. Không suy diễn tác động đến độ chính xác hay tải cao.

## 2026-12-16 · Bật tiến trình SSE trên DEV · loại: thay đổi

- Vấn đề: widget chỉ hiện dòng chờ vì CHAT_STATUS_EVENTS_ENABLED tắt.
- Quyết định: theo yêu cầu bật trên api, demo-api và crm-api của DEV. Giữ mặc định chung tắt.
- File: deploy/dev/compose.yaml và [báo cáo A/B](../../reports/widget_status_ab_2026-12-16.md).
- Kiểm chứng: 12 cặp, status đầu tiên trung vị 23 ms, hoàn tất A 3.842 ms và B 3.855 ms. F54 qua HTTPS nhận đủ 10 status. Test frontend 157, BFF 32, pytest status và flow 17 đạt. Build đạt. Lint toàn repo còn 1.059 lỗi và 5 cảnh báo có sẵn.
- Contract: dùng sự kiện status đã có, không đổi schema. Chưa đo trình duyệt và tải đồng thời.

## 2026-12-16 · Tài khoản riêng trên Workspace DEV · loại: thay đổi

- Vấn đề: cần đăng nhập bằng tên riêng và giữ nguyên tài khoản /demo.
- Quyết định: chủ dự án duyệt ngoại lệ mật khẩu chỉ trên DEV. Giá trị băm scrypt và salt nằm ngoài Git, chỉ workspace-auth nhận cấu hình. Không áp ngoại lệ cho B1.
- File: deploy/dev/compose.yaml, widget-backend/src/workspaceDev.js, widget-backend/test/workspace_dev.test.js, src/workspace/strings.vi.js.
- Kiểm chứng: 157 test frontend, 32 test BFF và build đạt. Lint toàn repo còn lỗi cũ.
- Contract: giữ nguyên API, quyền tester và widget CRM. /me trả đúng danh tính của từng phiên.
- Mở tiếp: dùng mật khẩu riêng đủ mạnh, không triển khai cơ chế tạm này lên production.

## 2026-12-16 · Widget CRM trong Workspace DEV · loại: thay đổi

- Vấn đề: cần dùng cùng SDK, iframe, BFF và kênh SSE với nhân viên trên CRM DEV.
- Quyết định: cho phép trang cha https://dev-ai.qstechnology.me, dùng ID workspace-dev-staff, không có token Agent. Phiên đăng nhập Workspace dùng tài khoản /demo nhưng tách cookie.
- File: deploy/dev, widget-backend/src/{workspaceDev,routes}.js, widget-backend/test/workspace_dev.test.js và DevCrmWidget.jsx.
- Kiểm chứng: npm test trong widget-backend đạt 31. Kiểm iframe ba origin. Gửi F86 qua /api/chat/staff từ DEV, delta 4,76 giây, sources 4,95 giây, done 4,96 giây cho một lượt.
- Contract: thêm [phiên Workspace DEV](../../api_guidelines.md#phiên-workspace-dev). SDK, route chat, quyền Agent và schema giữ nguyên.
- Mở tiếp: cần kiểm riêng tốc độ qua trình duyệt CRM có đăng nhập.

## 2026-12-16 · Nhúng CRM trên localhost · loại: triển khai

- Thêm http://localhost:3000 vào danh sách trang cha của widget DEV, giữ ERP. VPS vẫn phục vụ SDK qua HTTPS.
- Kiểm tra tải iframe từ cổng 3000 và từ chối cổng khác.

## 2026-12-16 · Nhúng CRM DEV theo user_id · loại: triển khai

- Widget CRM DEV cho phép https://erp.qstcnc.com. Iframe và cookie demo tách bằng tiền tố /demo.
- [Hợp đồng nhúng](../../reports/crm_widget_embed.md). Tắt mặc định, các luồng khác giữ nguyên.

## 2026-12-16 · Demo DEV có xác thực · loại: triển khai

- Trên DEV, /demo dùng SDK và hai vai mô phỏng sau xác thực. Chưa cấp quyền cho CRM thật.
- [Vận hành DEV](../../rules/deploy-rules.md). Chạy thử F86 trong giao dịch rollback riêng.

## 2026-12-16 · Kiểm tra SDK DEV · loại: kiểm chứng

- BFF đóng tài nguyên khi chưa cấu hình CRM. Caddy phục vụ ba file tĩnh từ image, iframe và API vẫn đóng. Docker cp xuất tar để tài khoản deploy tự dọn file tạm.
- Kiểm tra HTTPS widget.js và truy vấn chỉ đọc F86 qua OpenAI, Supabase từ container API.

## 2026-12-16 · Docker Compose DEV · loại: triển khai

- Image widget DEV chỉ build SDK và frame. Caddy chỉ chuyển tiếp tài nguyên nhúng và health. Route chat và review chưa công khai.
- Cấu hình và kiểm tra tại [deploy/dev](../../../../deploy/dev/).

## 2026-12-16 · Rà soát điều kiện phát hành widget CRM · loại: đánh giá, kiểm chứng

- [Báo cáo trước deploy](../../reports/crm_widget_predeploy_2026-12-16.md) trên feature/deploy_ai_service, HEAD 4031681 và mã chưa commit. Chỉ cập nhật tài liệu. Chưa phát hành.
- BFF npm test 28/28. Máy chủ BFF chuẩn dùng upstream giả kiểm tệp build và iframe, ID sai 401, origin ngoài danh sách 403, Hỏi thiếu cookie 404. Supabase chỉ đọc, không có key qs_crm_widget hoạt động cho qs_technology. Chưa kiểm staging với tài khoản CRM thật.

## 2026-12-16 · Trang thử với OpenAI và Supabase thật · loại: thay đổi, kiểm chứng

- [Chế độ --supabase](../../reports/crm_widget_embed.md) trong widget-backend/lab.js và sample.html chỉ nhận hai vai trò mẫu trên trang 5186. Không dùng tool CRM. Playwright CLI đã mở khung, chuyển vai, kiểm hàng chờ sạch rồi trở lại Nhân viên.
- [1.057 chunk đã duyệt](../doc-ingest/LOG.md), [kiểm thử học](../learning/LOG.md). npm test 154 đạt, BFF 28 đạt. Build đạt, còn cảnh báo chunk Workspace. Lint phạm vi sửa đạt, lint toàn repo vẫn còn 1.059 lỗi và 5 cảnh báo cũ.

## 2026-12-16 · SDK CRM nhúng qua iframe, kiểm thử hai origin localhost · loại: thay đổi, kiểm chứng

- [Cách nhúng](../../reports/crm_widget_embed.md). `src/embed`, `vite.widget.config.js`, `ChatbotWidget`, `CrmChat`, `chatbot.service.js`, `widget-backend/src`, trang mẫu và lab riêng. Chỉ lab tin ID từ trình duyệt, token dùng ở chat. BFF chuẩn giữ xác thực. Không đổi FastAPI production hoặc SQL.
- `npm run test:widget` Chromium 1 đạt. Nhúng trùng, thu mở, refresh, đổi vai, sửa và duyệt, hỏi lại ở phiên mới, đăng xuất và đổi tài khoản đồng thời. Đã sửa bộ chọn Playwright và dùng 8793 vì cổng 8787 có dịch vụ khác. Ảnh máy tính và điện thoại trong test-results/qs-review-20261216-0219. Lần chạy Playwright đầu dọn đầu ra mặc định, ảnh lần này chụp lại trên bản nhúng.
- `npm test` 154 đạt, BFF 28 đạt, build đạt (chunk Workspace >500 kB), ESLint src, widget-backend và config SDK đạt. Lint toàn repo còn 1.059 lỗi và 5 cảnh báo đã có trong .claude và mock-preview. Backend xem [learning](../learning/LOG.md).
- Nhánh feature/deploy_ai_service, chưa commit hoặc phát hành. Chưa kiểm mô hình thật, CRM thật, xác thực production hoặc thiết bị thật.

## 2026-12-16 · Widget xác thực dùng hàng chờ và lưu quyết định D-021 · loại: thay đổi, kiểm chứng

- `ChatbotWidget` có crmAuth dùng `CrmChat`. Tách `ReviewQueue.jsx` và CSS khỏi `TestChat`, cập nhật `Chatbot`, `ReviewActions`, locale, `Chatbot.test.jsx`. BFF `ai_client.js`, `routes.js`, `chat_proxy.test.js` kiểm token và ID mỗi thao tác kể cả khi chưa mở phiên. Không dùng bộ chọn thử để cấp quyền.
- Kiểm chứng: npm test 154 đạt, widget-backend 27 đạt, ESLint src và widget-backend đạt. Build đạt, cảnh báo chunk chính >500 kB. Lint toàn repo còn 1.059 lỗi, 5 cảnh báo có sẵn trong .claude và mock-preview.
- Chưa kiểm / mở tiếp: cần API danh tính và key BFF thật. Test trình duyệt trước đó chỉ dành cho mock localhost. [Backend và kiểm Supabase](../learning/LOG.md).

## 2026-12-16 · Widget thử tách Trò chuyện và Chờ duyệt cho chuyên gia · loại: thay đổi, kiểm chứng

- Phạm vi: `src/chatbot/TestChat.jsx`, `ReviewActions.jsx`, `Chatbot.jsx`, `SourceList.jsx`, CSS của TestChat và Chatbot, `src/locales/{vi,en}.json`. Giữ layout widget, chuyên gia chỉ có Sửa dưới câu trả lời. Duyệt hoặc xác nhận từ chối ở tab riêng. Không dùng bản sửa riêng của chuyên gia cho nhân viên.
- Playwright CLI trên localhost:5186 với dữ liệu mẫu và SSE giả ở 1440×900 và 390×844. Đã thử hover, giảm chuyển động, Enter, Escape, hủy, lưu, đổi tab giữ nháp, duyệt, từ chối và nhận kết quả. Đã sửa và thử lại vị trí con trỏ khi sửa câu dài, cuộn khi lưu lượt cũ, Escape và bấm trích dẫn. Không có lỗi console ở lần kiểm cuối.
- Kiểm chứng: `Chatbot.test.jsx` bổ sung ca hai vai, `SourceList.test.jsx` kiểm Escape và đặt rõ trường hợp không có cờ link (lần đầu 1 ca lỗi do phụ thuộc cấu hình máy). `npm test` 152 đạt, widget-backend 27 đạt, `npm run build` đạt (cảnh báo chunk chính >500 kB), `eslint src` đạt. `npm run lint` toàn repo còn 1.059 lỗi, 5 cảnh báo trong .claude và mock-preview, chạy lại bỏ hai thư mục đó đạt.
- Chưa kiểm / mở tiếp: chưa thử máy thật, CRM hay Supabase thật. Chỉ giao diện localhost với quyền thử luồng. Không đổi API, xác thực, schema hay cấu hình. Cần backend xác minh quyền chuyên gia trước khi xuất bản bản sửa riêng. Chưa phát hành.

## 2026-12-16 · Kiểm thử đầu-cuối link tài liệu trên trình duyệt · loại: kiểm chứng

- Cách chạy: backend tạm cổng 8010 (`CHAT_DOC_LINKS_ENABLED=true`, `FLOW_TEST_ENABLED=true`), widget-backend tạm 8797, Vite tạm 5174 (`VITE_CHAT_DOC_LINKS=true`, cấu hình ngoài repo); dùng Supabase và cây CRM thật; server 5173/8000/8787 của người dùng giữ nguyên. Đã dừng server tạm và xoá cấu hình tạm.
- Kết quả: `/api/docs/f86-installation-en` và `f54-operation-en` → 302 tới `erp.qstcnc.com/.../view-pdf` (`no-store`, `no-referrer`), lần đầu 1,1 s, sau đó khoảng 0,2 s; `qs_product_catalogue`, `nope` → trang 404 ngắn hai thứ tiếng; `..%2Fhealth` → 404 không gọi backend. Chrome mở `#page=8` đúng trang 8/26 (bảng CN7–CN9) qua hai lần chuyển hướng. Trong widget (kênh CRM – Nhân viên), câu "Sơ đồ chân cổng CN9 trên F86" có số trích dẫn, tên mục và số trang trỏ `/api/docs/f86-installation-en#page=8`; bấm số mở tab mới đúng trang 8.
- Còn mở: nguồn catalogue (`qs_product_catalogue`) mở ra trang 404 cho tới khi thống nhất `doc_id`; mỗi lần bấm tra cả bảng `crm_documents` (66 dòng, ~0,2 s qua Supabase), có thể đổi sang truy vấn theo `doc_id` nếu cần nhanh hơn.

## 2026-12-16 · Số trích dẫn mở tài liệu PDF đúng trang · loại: thay đổi, kiểm chứng

- Vấn đề: người dùng muốn bấm số trích dẫn để mở tài liệu gốc. Link `view_pdf_url` của cây CRM công khai là PDF `inline`, không chặn nhúng, nhưng có chữ ký hết hạn nên không lưu được.
- File: backend `modules/documents/links.py` (`GET /chat/docs/{doc_id}/view`, key website, tra `crm_documents`, link mới từ `CrmDocumentTree` có cache, chỉ chuyển hướng tới host CRM), `api/v1/router.py`, `core/config.py` (`CHAT_DOC_LINKS_ENABLED`); widget-backend `routes.js` (`GET /api/docs/:docId` → 302), `ai_client.js` (`documentLink`); frontend `sourceModel.documentHref` (sau `VITE_CHAT_DOC_LINKS`, link `/api/docs/{doc_id}#page=N`), `SourceList.jsx` (số trích dẫn là link mở tab mới, từng trang trong danh sách nguồn là link; câu đã duyệt giữ hành vi mở danh sách). Test: `tests/documents/test_doc_links.py`, `widget-backend/test/chat_proxy.test.js`, `src/chatbot/SourceList.test.jsx`.
- Kiểm chứng: backend 1.663 đạt (`QS_REVIEW_DOCKER=1`), frontend 150, widget-backend 27, eslint, build đạt. Chạy đúng đường route (chỉ đọc) với Supabase và cây CRM thật: `f86-installation-en`, `f54-operation-en` ra link `erp.qstcnc.com/.../view-pdf` trả `200 application/pdf inline`. Đo cây CRM 49–199 ms, cache 5 phút; không thêm bước nào vào lúc sinh câu trả lời.
- Chưa kiểm / mở tiếp: chưa bấm thử trên trình duyệt (cần khởi động lại backend với `CHAT_DOC_LINKS_ENABLED=true` và Vite với `VITE_CHAT_DOC_LINKS=true`). Catalogue chưa mở được: chunk dùng `doc_id` `qs_product_catalogue`, sổ nguồn và `crm_documents` dùng `qs-catalogue` (chờ quyết định tên chuẩn). `crm_documents` đồng bộ lần cuối 2026-11-26; `qs-company-profile` không còn trong cây CRM. Điện thoại: Android Chrome thường tải file, Safari iOS bỏ qua `#page`.

## 2026-12-16 · Widget: ô nhập nhiều dòng, nguồn gọn theo tài liệu, xem ảnh trong khung, điện thoại toàn màn hình · loại: thay đổi, kiểm chứng

- Vấn đề: thử với vai nhân viên (playwright-cli, localhost:5173): ô nhập một dòng (Shift+Enter gửi luôn), widget mặc định tiếng Anh, số trích dẫn lộn xộn (4, 6, 3…), danh sách nguồn dài và lặp, ảnh mở tab mới, khung chat điện thoại còn viền.
- File: `src/i18n.js` (`pickLanguage`: lựa chọn đã lưu → `<html lang>` → trình duyệt), `components/ChatbotWidget.jsx` (prop `lang`, khóa cuộn trang khi mở trên điện thoại), `workspace/layout/AppShell.jsx` (`lang="vi"`), `chatbot/Chatbot.jsx` (textarea tự giãn, Enter gửi, Shift+Enter xuống dòng, bỏ qua khi bộ gõ đang ghép chữ, không khóa ô nhập khi chờ, đếm ký tự từ 80%), `chatbot/SourceList.jsx` + `sourceModel.js` (đánh số lại theo thứ tự xuất hiện, thu gọn mặc định và nhớ lựa chọn, gom theo tài liệu, gộp cùng mục khác trang, nhóm "Đã xác nhận", bấm số thì mở và đánh dấu nguồn, tối đa 3 ảnh thu nhỏ + "+N"), `chatbot/ImageViewer.jsx` (xem ảnh trong khung: phóng to, Ctrl+lăn, nháy đúp, mũi tên, vuốt, Esc chỉ đóng trình xem, "Mở ảnh gốc"), `chatbot/ReviewActions.jsx` (bỏ `[S#]` khỏi bản nháp, tự cuộn và đặt con trỏ, ô sửa rộng), `Chatbot.module.css` (điện thoại `inset: 0`, `100dvh`, vùng an toàn), `locales/{vi,en}.json` (sửa "AI Furture", chuỗi mới). Backend: `SourceItem.doc_title`, `SourceItem.verified`, `_FETCH_SQL` lấy `doc_title`, câu đã duyệt mang `verified_by`/`verified_at`, snapshot lưu các trường này.
- Kiểm chứng: `npm test` (tuần tự) 148 đạt; eslint file sửa và `npm run build` đạt; `QS_REVIEW_DOCKER=1 pytest tests` 1.660 đạt, bỏ qua 16. Trình duyệt: hỏi thật 2 câu (ô 2 dòng, số 1–6, gom "QS Product Catalogue"); trình xem ảnh và nhóm "Đã xác nhận" kiểm bằng phản hồi giả lập qua `page.route` vì dữ liệu hiện chưa có ảnh ký; khổ 390×844 phủ toàn màn hình.
- Ảnh hưởng contract/API/schema: event `sources` và `cited_sources` thêm `doc_title`, `verified` tùy chọn ([API](../../api_guidelines.md)).
- Chưa kiểm / mở tiếp: chưa thử trên điện thoại thật (bàn phím ảo, vùng an toàn); chưa có nút quay lại của điện thoại để đóng trình xem; chụm hai ngón để phóng to chưa làm (dùng nút hoặc nháy đúp).

## 2026-12-15 · Widget và BFF theo vòng duyệt v2 (D-020 bước 6) · loại: thay đổi, kiểm chứng

- Vấn đề: nút Sửa ghi "Gửi chuyên gia duyệt" dù nay xuất bản trực tiếp; BFF bỏ `reason` nên widget không hiện lý do chuyển chuyên gia.
- File: `src/chatbot/ReviewActions.jsx`, `src/locales/{vi,en}.json`, `src/chatbot/TestChat.jsx`, `widget-backend/src/routes.js`; test `src/chatbot/Chatbot.test.jsx`, `widget-backend/test/chat_proxy.test.js`.
- Kiểm chứng: `npm test` (tuần tự) đạt 141; `widget-backend` `npm test` đạt 25; eslint file sửa và `npm run build` đạt. Chưa kiểm bằng trình duyệt.
- Ảnh hưởng contract/API/schema: BFF trả thêm `reason` cho `/api/chat/staff/reviews`. Chi tiết ở [LOG learning](../learning/LOG.md).

## 2026-12-15 · Website dùng câu đã duyệt public (D-020 bước 5) · loại: thay đổi, kiểm chứng

- Vấn đề: D-020 cho website dùng tri thức đã duyệt từ CRM.
- File: `core/config.py` (`CRM_REVIEW_WEBSITE_ENABLED`, mặc định tắt), `services/crm_widget.py` (`widget_context` đổi tên `verified_context`, thêm nhánh website), `services/chat_service.py`; test `tests/chatbot/test_crm_agent_flow.py`, `tests/learning_ai/test_crm_review_postgres.py`.
- Quyết định/luật: website chỉ dùng khi bật cả `CRM_REVIEW_ENABLED`, để tắt một cờ là gỡ toàn bộ. Tenant lấy từ service key website, phải trùng tenant của key widget CRM. Audience vẫn chỉ `public`, nên câu `internal_only` không được chọn.
- Kiểm chứng: `QS_REVIEW_DOCKER=1`, từ `backend/`: lượt website thật qua `ChatbotService` + PostgreSQL thấy câu đã duyệt trong prompt; tắt cờ, hoặc đổi câu thành `internal_only`, thì quay về tài liệu public. `python -m pytest tests` đạt (số liệu ở LOG learning).
- Ảnh hưởng contract/API/schema: không đổi route, SSE hay schema; chỉ khác nguồn trong prompt.
- Chưa kiểm / mở tiếp: chưa có cách gỡ một câu khỏi website ngoài tắt cờ; chưa kiểm với website và Supabase thật.

## 2026-12-15 · Tách chữ ký điều kiện của retriever (D-020) · loại: thay đổi

- Vấn đề: vòng duyệt v2 cần so câu trả lời bằng cùng danh sách từ điều kiện với lúc tìm câu đã duyệt.
- File: `chatbot/retrieval/conditions.py` (mới: `question_conditions`, `condition_terms`), `retrieval/retriever.py` dùng lại; hành vi không đổi.
- Kiểm chứng: test giữ nguyên kết quả chữ ký trong `tests/learning_ai/test_review_compare.py`; `python -m pytest tests` đạt 1.641, bỏ qua 16.
- Ảnh hưởng contract/API/schema: không. Website vẫn chưa dùng câu đã duyệt (bước 5 kế hoạch D-020).

## 2026-12-15 · Truy xuất bản đã duyệt trong phiên mới · loại: thay đổi, kiểm chứng

- `TestChat.jsx` có chế độ dùng DB. `Chatbot.jsx` hiển thị phiên bản và loại khớp. `answer_composer.py` đánh dấu nguồn đã duyệt, chỉ ưu tiên khi đúng câu hỏi và điều kiện.
- Kiểm chứng: [lượt F86](../../reports/review_lab_2026-12-15.md) dùng pgvector với cosine 0,919. Chưa hiệu chỉnh trên bộ đủ lớn.

## 2026-12-15 · Duyệt thử trên widget localhost (D-016, D-019) · loại: thay đổi, kiểm chứng

- Thêm `TestChat.jsx` và CSS. Tái dùng `Chatbot`, `ReviewActions` và `flowTestsApi`. Người dùng chọn vai thử trong Workspace. Quyết định duyệt và đáp án trùng câu nằm trong bộ nhớ, không gọi API duyệt thật.
- Kiểm chứng: npm test đạt 140/140 sau khi sửa thứ tự nạp mock Web Speech. Test đổi vai, hỏi lại, thiếu quyền và backend tắt. Build đạt có cảnh báo bundle trên 500 kB. Lint file thay đổi đạt. npm run lint toàn kho còn 1.060 lỗi và 5 cảnh báo có sẵn.
- Xác nhận OpenAPI localhost có cả hai endpoint test. Chưa gửi câu hỏi thật hay kiểm thử CRM ngoài.

## 2026-12-15 · Kiểm lại nguồn và tách widget staff khỏi website (D-018, D-019) · loại: thay đổi, đánh giá

- Sửa `retriever.py`, repository v2, composer và eval. Xếp nguồn khác cha trong hạn mức, bỏ nguồn đã mất quyền. Lưu metadata của nội dung sau giới hạn. UI phản hồi chỉ cho nhân viên, dùng BFF có xác minh.
- Kiểm chứng: npm test ở root 137 đạt, gồm xuất bản trực tiếp và trả kết quả ngược thứ tự. Widget-backend 25 đạt, build đạt và có cảnh báo bundle. Lint riêng file sửa đạt. Lint toàn repo còn lỗi ngoài phạm vi, xem [learning](../learning/LOG.md).
- [Chấm lại 36 kết quả và đo pgvector](../../reports/crm_review_validation_2026-12-15.md). Chưa kiểm / mở tiếp: đối chứng câu hỏi thật, xác minh endpoint CRM, SDK nhúng.

## 2026-12-15 · Nguyên nhân chunk đúng không vào ứng viên (G106, G109, G111, G116, G117, G118) · loại: kiểm chứng

- Cách làm: dùng script chỉ đọc (scratchpad, không commit) đo trên tập ứng viên đã lọc (`technical_docs`, `public`, đúng model, không tính chunk cha). Mỗi câu đo hạng vector và FTS của chunk đúng, chạy hai lần: với câu gốc tiếng Việt và với câu viết lại bằng thuật ngữ tiếng Anh của tài liệu. Script gọi thẳng `websearch_to_tsquery`, không qua `fts_clean`.
- **Nguyên nhân 1, lệch ngôn ngữ câu hỏi (Việt) và chunk (Anh).** Đây là nguyên nhân chính. Hạng vector theo câu gốc → câu viết lại:
  - G106: 57/146 → 4
  - G109: 61/102 → 6 (chunk con overview)
  - G111: 42/129 → 1
  - G117: 71/102 → 7
  - G118: 46/102 → 26

  Ngược lại, tài liệu tiếng Việt F10T (G116) đứng hạng 1 ngay với câu gốc, dù chữ bị mất dấu do OCR. Trong kho có 601/786 chunk lá kỹ thuật là tiếng Anh. Chỉ 23 chunk có `summary_vi` trong `embed_text`.
- **Lệch giữa tài liệu và dữ liệu:** README ghi "embedding/FTS chạy trên `embed_text` tiếng Việt", nhưng `embed_text` của tài liệu tiếng Anh thực tế là tiếng Anh, chỉ thêm "Từ khóa" là mã.
- **Nguyên nhân 2, nhãn trỏ vào chunk cha.** Bốn nhãn G109, G111, G116, G117 trỏ vào chunk cha, trong khi `match_doc_chunks_v2` chỉ tìm chunk lá và `score_case` chỉ khớp theo chunk lá. Eval vì vậy không bao giờ tính trúng cho bốn câu này. G116 thực ra đã tìm đúng ở hạng 1–2 (chunk con #1723, #1724).
- **Nguyên nhân 3, chữ bị hỏng khi trích.** Chunk G118 (`10iv-operation-en:B0114`) mất chữ "m": "Axis ho e direction(AX.HDR)", "li it". FTS không khớp được "home", và câu viết lại vẫn chỉ lên hạng 26.
- **Nguyên nhân 4, chunk bảng dài.** G105 và G106 cùng trỏ vào bảng `B0033` gồm 16 chân. Hàng cần tìm bị loãng trong cả bảng, nên chunk xếp hạng 8–9 ngay cả khi tìm thấy.
- Kết luận: trong 6 câu xếp vào nhóm "không có trong ứng viên", 1 câu là lỗi chấm (G116); 4 câu chủ yếu do lệch ngôn ngữ; 1 câu do lệch ngôn ngữ cộng chữ bị hỏng (G118). Chưa sửa code, nhãn hay dữ liệu.
- Hướng sửa (chờ Toma chọn), đều phải đo bằng biến thể eval trước khi áp:
  - (a) Bước Analysis sinh thêm cụm tìm kiếm tiếng Anh theo thuật ngữ tài liệu ngay trong lần gọi sẵn có, rồi tìm bằng cả hai câu.
  - (b) doc-ingest bổ sung tóm tắt hoặc từ khóa tiếng Việt vào `embed_text` của chunk tiếng Anh.
  - (c) Thử embedding mạnh hơn về đa ngôn ngữ.
  - (d) Sửa nhãn cha thành nhãn con, hoặc cho `score_case` tính trúng khi chunk con thuộc chunk cha được gắn nhãn.
  - (e) doc-ingest sửa lỗi mất chữ "m" và tách bảng dài thành nhóm hàng.

## 2026-12-15 · Mốc nhanh tra cứu tài liệu kỹ thuật trên gold_v1 (18 câu nháp) · loại: kiểm chứng

- Mục đích: kiểm tra trước khi thiết kế luồng duyệt và học ([báo cáo](../../reports/review_learning_loop_research_2026-12-15.md) §4.7). Dùng DB dev `approved_only=false`, `r0`, khung phân tích `v2`.
- Nhãn: kiểm điểm G106 thì `f54-operation-en:B0033` còn trong DB, hash khớp. Nghĩa là câu trượt do tìm kiếm, không phải do nhãn lệch.
- Kết quả:
  - Core (không LLM, `20261215-115106-gold-core-recheck`): recall@5 0,444, MRR 0,387, ctx_precision 0,085.
  - Lặp điều kiện 25/11 (gpt-4o-mini, 12 câu dev, 2 lần, `20261215-115535-gold-web-4omini-rerun`): recall@5 web1 0,417 → 0,5 và web2 0,5 → 0,583. Mức tăng tương đương 1 câu trên 12, nằm trong nhiễu.
  - Cấu hình hiện tại (gpt-6-luna, 18 câu, 3 lần, `20261215-120022-gold-web-current`): đúng cả ba web1 0,722 và web2 0,833; recall@5 web1 0,389 và web2 0,463; ctx_precision 0,07–0,09; Analysis p50 1,97 s.
  - Sinh (`20261215-115423-gold-gen-current`, Luna, prompt `baseline`): fact recall oracle 0,926 và real 0,537. Real đưa trung bình 5,7 chunk mỗi lượt, trong đó 0,44 chunk đúng.
- Theo câu, chỉ 5/18 câu luôn có chunk đúng ở hạng 1 (G101, G108, G110, G113, G115). Có 8–10 câu không đưa chunk đúng vào ngữ cảnh, chia ba nhóm:
  - Định tuyến sang catalog: G103, G117.
  - Chunk đúng xếp ngoài top 6: G102 hạng 7, G105 hạng 8, G107 khoảng hạng 20.
  - Chunk đúng không có trong ứng viên: G106, G109, G111, G116, G118.
- Kết luận: bước sinh không phải điểm nghẽn. Truy xuất tài liệu kỹ thuật vẫn kém, chưa đạt cổng đề xuất recall@5 ≥ 0,85.
- Chưa làm: nhãn vẫn là bản nháp; chưa chấm tay `grading.csv`; chưa tìm nguyên nhân của nhóm không có trong ứng viên. Giả thuyết là chunk bảng dài và lệch ngôn ngữ Việt–Anh, chưa kiểm.

## 2026-12-14 · Phạm vi widget nhúng website và CRM đã xác định (D-018) · loại: tài liệu, quyết định

- Theo yêu cầu chủ dự án, QS cung cấp một script và điều khiển bong bóng. Website ẩn danh và nhân viên CRM thường dùng luồng public. Chỉ tài khoản được chỉ định đã xác minh mới dùng agent.
- [Kế hoạch và 12 ca nghiệm thu](../../reports/widget_crm_website_plan_2026-12-14.md) cùng [D-018](../../decisions.md). Đính chính README luồng và BFF về ID phiên trong từng tin, STATE về `cited_sources` khi tải lại.
- Kiểm chứng cục bộ với dữ liệu giả cho thấy BFF vẫn trả `messages[].session_id` và `cost_usd`. Sau khi chạy lại ngoài sandbox do lỗi quyền, frontend `npm test` đạt 132/132, `npm run build` đạt có cảnh báo chunk lớn, BFF 23/23. `npm run lint` có sẵn 1.060 lỗi và 5 cảnh báo, bỏ qua bản sao worktree còn 47 lỗi. `check_ai_docs.py` đạt.
- Chưa đổi runtime, API hay cấu hình. Chưa thử nhúng thật. Tiếp theo chốt xác minh token, bảo vệ lịch sử và làm hai trang mẫu.

## 2026-12-14 · So sánh Analysis với Compose và retrieval cố định · loại: kiểm chứng

- Kiểm chứng 45 lượt website trên 9 phiên Supabase test. [Kết quả theo lượt và cách đo](../../reports/website_analysis_ab_2026-12-14.md). Luna low đúng định tuyến đầy đủ 15/15, Luna none và GPT-4.1-mini cùng 12/15. Hai cấu hình sau đều sai W03 khi đổi sản phẩm.
- Luna none giảm trung bình 539 ms ở Analysis. GPT-4.1-nano trả 404 khi kiểm riêng nên dùng mini cho nhánh thứ ba. Không đổi cấu hình phục vụ hoặc mã nguồn.
- Chưa kiểm / mở tiếp gồm bộ câu đa dạng hơn, tải đồng thời có kiểm soát và định tuyến kết hợp theo độ phụ thuộc ngữ cảnh.

## 2026-12-14 · Website chỉ nhận done khi đã lưu lượt (P0-01) · loại: thay đổi, kiểm chứng

- Luồng dùng chung của [chat-platform](../chat-platform/LOG.md) xác nhận commit sau delta, trước done. P0-02 giới hạn trích dẫn của tool tài liệu ở kênh CRM. Giữ nguyên retrieval Website.
- Kiểm chứng: `pytest tests` đạt 1.542, bỏ qua 15. `npm test` gốc đạt 131, widget-backend đạt 23, build đạt, lint còn 47 lỗi nền. [Báo cáo](../../reports/chat_p0_2026-12-14.md).
- Chưa kiểm / mở tiếp: lượt Website trên Supabase và nhà cung cấp thật. Chưa deploy.

## 2026-12-07 · Prune rút gọn lượt cuối thay vì báo lỗi (phiên CRM kẹt) · loại: sự cố, thay đổi

- Vấn đề: phiên CRM `cc6f30b7` (85 lượt) lỗi ở mọi lượt mới. Lượt cuối (bảng chi tiết 8 khách) cùng câu hỏi mới là 1.139 token, vượt `CONTEXT_TOKEN_BUDGET=800` của môi trường dev; `Prune` luôn giữ 2 tin cuối nên ném `ContextBudgetError`, lượt lỗi không được ghi nên phiên kẹt mãi. Áp cho cả hai kênh.
- Thay đổi: `stages/prune_stage.py` sau khi bỏ lượt cũ mà vẫn vượt thì rút gọn nội dung (câu trả lời trước, rồi câu hỏi), giữ phần đầu, thêm dấu ` …[đã rút gọn]`; chỉ còn câu hỏi hiện tại mà vẫn vượt thì mới báo lỗi. Test trong `tests/chatbot/test_context_pipeline.py`.
- Kiểm chứng: `pytest tests` 1495 đạt, 15 bỏ qua. Chưa chạy lại phiên `cc6f30b7` trên backend thật.
- Chưa kiểm / mở tiếp: đề xuất `CONTEXT_TOKEN_BUDGET=4000` (khớp 3 lượt của agent CRM; một lượt có bảng ~1.100 token), chưa đo trên dữ liệu thật.

## 2026-12-07 · Sửa đếm token cho gpt-6-luna (ContextBudgetError sau khi chuyển sang Luna) · loại: sự cố, thay đổi

- Vấn đề: sau khi đặt `OPENAI_MODEL=gpt-6-luna`, lượt chat lỗi `ContextBudgetError: mandatory context exceeds token budget` ở `Prune`. tiktoken không biết `gpt-6-luna` nên `count_tokens` rơi về `cl100k_base`; cùng đoạn tiếng Việt đo 2121 token so với 1382 của `o200k_base` (+53%), vượt `CONTEXT_TOKEN_BUDGET` 2048. Ảnh hưởng cả kênh CRM (Prune dùng model của provider chung).
- Thay đổi: `app/util/token_counter.py` dùng `o200k_base` cho model OpenAI tiktoken chưa biết có tiền tố `gpt-4o`, `gpt-4.1`, `gpt-5`, `gpt-6`, `o1`/`o3`/`o4`; model khác giữ `cl100k_base`. Test `tests/chatbot/test_token_counter.py`.
- Kiểm chứng: `pytest tests` 1493 đạt, 15 bỏ qua. Chưa chạy lại lượt thật sau khi sửa. Tokenizer chính thức của Luna chưa xác minh, `o200k_base` là giả định theo họ model đời mới.
- Chưa kiểm / mở tiếp: phiên có 2 tin cuối quá dài vẫn lỗi mãi (2 tin cuối không bị cắt), có từ trước; nên cắt nội dung thay vì báo lỗi.

## 2026-12-07 · Cấu hình effort và API cho OPENAI_MODEL (chuyển chat website sang Luna) · loại: thay đổi

- Vấn đề: chat website thật dùng `OPENAI_MODEL=gpt-4.1-mini`; cần chuyển sang `gpt-6-luna` effort `medium`, nhưng provider `OPENAI_MODEL` không có cấu hình effort/API (chỉ agent và lượt thử Quản lý luồng có).
- Thay đổi: `config.py` thêm `OPENAI_REASONING_EFFORT`, `OPENAI_API` (mặc định giữ hành vi cũ) và kiểm Luna + effort phải đi với `responses`; `main.py` truyền vào provider chung (`chat_api`, `tool_api`) và log cấu hình lúc khởi động; test trong `tests/chatbot/test_config.py`.
- Ảnh hưởng: provider chung còn phục vụ stage phân tích của `product_docs_ask` và agent CRM khi `AGENT_MODEL` trống; Quản lý luồng → Website ở `baseline` cũng theo cấu hình này nên đồng bộ với widget.
- Kiểm chứng: `pytest tests` 1487 đạt, 15 bỏ qua. Chưa chạy lượt thật với Luna `medium` trên widget; `.env` do người dùng sửa.
- Chưa kiểm / mở tiếp: độ trễ và chi phí của Luna `medium` trên website; chưa đo chất lượng so với gpt-4.1-mini.

## 2026-12-04 · Nút chọn cho câu hỏi model (D-017) · loại: thay đổi

- Thay đổi:
  - `PendingClarification.asked_history_id` được ghi khi lượt tạo pending mới (`update_conversation_state`).
  - Service phát event `choice` (`source: website_qa`, `kind: model`) cho pending `confirm`/`choose`; pending không chặn cần ≥ 2 ứng viên; nhãn bằng `display_name`.
  - `message.choice_ref` khớp (cùng `choice_id`, mã có trong ứng viên) thì `ClarificationResumeStage` dùng thẳng mã cho `patch_pending`, không qua `match_confirmation` (hết giới hạn thứ tự 1–4).
  - Widget hiện nút và ô "Khác…"; widget-backend chuyển `choice_ref`.
  - Sau cờ `CHAT_CHOICE_EVENTS_ENABLED` (mặc định tắt).
  - Chi tiết chung ở [LOG crm-agent](../crm-agent/LOG.md) và [thiết kế](../../reports/chat_choice_event_design_2026-12-04.md).
- Kiểm chứng: `tests/chatbot/test_choice_events.py`: phát `choice` confirm cho F84; bấm phương án thứ 5 nối lại không gọi LLM; ref cũ hoặc cờ tắt đi đường văn bản. `pytest tests` 1458 đạt; widget-backend 23/23.
- Chưa kiểm / mở tiếp: chưa bật cờ và chưa thử ca "bộ điều khiển A10" trên dev (G3).

## 2026-12-04 · Thiết kế nút chọn khi hỏi lại model (event `choice`, `choice_ref`) · loại: đề xuất

- Vấn đề: lượt hỏi lại model (VD "bộ điều khiển A10") chỉ có câu hỏi văn bản. `match_confirmation` chỉ hiểu số thứ tự 1–4.
- Đề xuất chung với crm-agent (chờ Toma, chưa sửa code): [thiết kế](../../reports/chat_choice_event_design_2026-12-04.md).
  - `PendingClarification` có `confirm`/`choose` thì gửi event `choice` với ứng viên làm nút.
  - Lượt sau nhận `message.choice_ref` hợp lệ thì `ClarificationResumeStage` dùng thẳng `key` cho `patch_pending`, không qua matcher.
  - `PendingClarification` thêm `asked_history_id`.
  - Widget hiện nút và ô "Khác…"; widget-backend chuyển `choice_ref`.
- Chưa kiểm / mở tiếp: Q3 trong thiết kế (pending không chặn có hiện nút không) và các câu Q1, Q2, Q4, Q5 chờ Toma.

## 2026-12-02 · Gỡ lớp ảnh thử và bộ chọn regex khỏi chat · loại: quyết định, thay đổi

- Quyết định (người dùng, 2026-12-02; căn cứ: 5/15 trên câu F54 mới, [báo cáo](../../reports/figure_chunk_pilot_f54.md)): bỏ bộ chọn ảnh lúc hỏi và toàn bộ lớp ảnh thử. Giữ phần doc-ingest (phân loại, cắt ảnh, dữ liệu duyệt 767 mục) và đường hiển thị D-014.
- File xóa: `retrieval/visual_test.py`, `visual_reviewed.py`, `visual_natural.py`, `scripts/eval_flow_visual.py`, `scripts/build_flow_visual_reviewed.py`, `tests/chatbot/test_flow_visual.py`, `tests/test_visual_corpus_contract.py`. Trở về bản commit: `main.py`, `dependencies.py`, `agent/setup.py`, `orchestration/handlers.py`, `retrieval/retriever.py`, `routers/flow_tests.py`, `routers/workspace.py`, `schemas/system/retrieval.py`, `services/chat_service.py`, `stages/answer_composer.py`, `stages/execution_stage.py`, `tools/product_docs.py`, `prompts/answer.py`, `api_guidelines.md`, `.env.example`. `config.py` bỏ 3 cờ `FLOW_TEST_DOCUMENT_IMAGES`, `FLOW_TEST_VISUAL_SELECTOR`, `FLOW_TEST_VISUAL_CORPUS` (giữ `APP_ENV_FILE`). Giữ `OpenAIProvider.text_part/image_part` (helper chung; `scripts/pilot_figure_chunks.py` dùng).
- Kiểm chứng: `pytest tests` → 1428 đạt, 15 bỏ qua; `.venv-ingest` `pytest tests\doc_ingest` → 465 đạt.
- Ảnh hưởng contract: bỏ route `GET /workspace/flow-tests/document-images/{sha}`, bỏ `ChunkHit.visual_use/visual_model`, `ChunkAsset.visual`, `DocsSource.visual`; tất cả chưa từng commit.
- Chưa kiểm / mở tiếp: hướng chunk `figure` chờ Toma quyết.

## 2026-12-02 · `hybrid_natural` chỉ đạt 5/15 câu F54 mới · loại: đánh giá

- Chạy offline selector (không analysis LLM) trên 15 câu F54 chưa dùng để chỉnh luật: 5/15 đúng ảnh, 9/15 không có ứng viên. Hướng chunk `figure` của doc-ingest đạt 9/15. Xem [báo cáo](../../reports/figure_chunk_pilot_f54.md) và mục cùng ngày ở [doc-ingest LOG](../doc-ingest/LOG.md).
- Chưa kiểm / mở tiếp: không đổi code selector; chờ quyết định hướng.

## 2026-12-02 · Ảnh thử không ghi đè định tuyến; prompt ảnh về `prompts/answer.py` · loại: thay đổi

- Vấn đề (rà soát 2026-12-02): `VisualTestCorpus.apply` đổi task `handoff` thành `retrieve` cho câu hỏi ảnh hộp đóng gói, tức tầng retrieval ghi đè quyết định của orchestration; chỉ dẫn LLM cho ảnh viết thẳng trong `answer_composer.py`.
- File: `retrieval/visual_test.py` bỏ nhánh ghi đè handoff (task `retrieve`/`no_docs` vẫn nhận ảnh). `prompts/answer.py` thêm `VISUAL_PROMPT_SUFFIX`, `VISUAL_SOURCE_INSTRUCTION`, `visual_image_caption`; nội dung giữ nguyên. `retrieval/visual_reviewed.fold` dùng `app/util/normalize.make_accent_folded_view` (thêm NFKC).
- Kiểm chứng: `pytest tests` → 1442 đạt. H08 (ảnh hộp đóng gói F10T) vốn đã "lỗi endpoint" ở lượt `hybrid_natural` nên số đạt 70/75 không đổi theo tính toán; chưa chạy lại lượt thật.
- Chưa kiểm / mở tiếp: chạy lại bộ 75 câu sau thay đổi; gộp bốn bảng từ khóa chủ đề (cần chạy lại eval thật, chưa làm).

## 2026-12-02 · Bộ chọn thử nhận diện đúng ba ca chọn nhầm ban đầu · loại: thay đổi, kiểm chứng

- Kiểm chứng: `hybrid_natural` đạt 70/75 Website và 10/10 đối chứng trên Quản lý luồng riêng. Feed Hold, Page Down và bản vẽ F10T đúng nguồn. [Báo cáo](../../reports/flow_visual_trial.md#thử-bộ-chọn-hybrid_natural).
- Chưa kiểm / mở tiếp: H07, E16, S08, S09 và lỗi endpoint H08. Cờ thử mặc định tắt.

## 2026-12-02 · Câu hỏi tự nhiên bỏ sót ảnh và nhầm phím hoặc tài liệu · loại: đánh giá, kiểm chứng

- Kiểm chứng: 75 lượt Website trên Quản lý luồng, 32 đạt trọn vẹn. Có 37 bỏ sót, 3 chọn sai thay ảnh đúng và 3 gửi crop dư. Cả 10 ca chặn đều đạt. Đối chứng lặp lại lỗi Cycle Start/Feed Hold và chọn sai tài liệu F10T. [Báo cáo](../../reports/flow_visual_trial.md#kiểm-thử-câu-hỏi-tự-nhiên-trên-kho-767-mục).
- Chưa kiểm / mở tiếp: bộ câu theo mẫu chủ đích. Phần lớn ca thiếu xảy ra trước bước sinh, riêng S19 có hit ảnh nhưng không xuất qua SSE. Code và kho thử giữ nguyên.

## 2026-12-02 · Website thử kho 767 mục đã đối chiếu vùng ảnh · loại: kiểm chứng

- Kiểm chứng: 15/15 ca chọn ảnh, 174/174 ca giữ cùng kết quả kho 371. Website chạy thật 11/11 ở `vision` và 1/1 ở `display`. Ca PNP F86 dùng vùng đã cắt lại. [Báo cáo](../../reports/flow_visual_trial.md#đối-chiếu-788-vùng-ảnh-và-bổ-sung-kho-thử).
- Chưa kiểm / mở tiếp: 379 ảnh hiển thị mới đã tra đúng theo mã mục. Chưa đo độ phủ truy vấn tự nhiên cho mọi ảnh.

## 2026-12-02 · Quản lý luồng hiển thị ảnh phím cắt tự động · loại: kiểm chứng

- Kiểm chứng: 10/10 lượt qua endpoint Quản lý luồng Website, gồm ba manual, PDF raster hai trang và ca chặn 6AVE. Các lượt gửi 0 crop vào LLM. [Kết quả](../../reports/flow_visual_trial.md#thử-quy-tắc-cắt-ảnh-phím-tự-động).
- Chưa kiểm / mở tiếp: bảng không kẻ ô hoặc scan lệch/bị mờ. Phạm vi là gói thử riêng, contract và chat chính giữ nguyên.

## 2026-12-02 · Quản lý luồng chọn ảnh từ kho ASTRO 6AV đã duyệt · loại: đánh giá, kiểm chứng

- Kiểm chứng: kho riêng 358 mục đạt 49/49 câu mới (mốc 17/49), giữ 100/105 bộ cũ. Website thật đạt 11/11 và 1/1 display. 6AVE giữ ngoài kết quả, Astro 6A hỏi lại phiên bản. [Kết quả](../../reports/flow_visual_trial.md#thử-kho-ảnh-astro-6av-đã-duyệt).
- Chưa kiểm / mở tiếp: 40 mục giữ lại ngoài kho và phạm vi diễn đạt của 119 mục mới chưa được kiểm hết qua endpoint. Chat chính và hợp đồng HTTP giữ nguyên.

## 2026-12-02 · Kho ảnh thử chọn phím 6AH, màn hình F54 và từng Driver F10T · loại: thay đổi, đánh giá, kiểm chứng

- File: `retrieval/visual_reviewed.py`, `retrieval/visual_test.py`, `tests/chatbot/test_flow_visual.py`. Bộ chọn chỉ lấy nhánh bổ sung khi yêu cầu rõ cặp trục/cổng tương ứng. Cờ và contract HTTP giữ nguyên.
- Kiểm chứng: kho 239 mục đạt 22/22 lượt chọn ảnh mới, Website dev riêng đạt 9/9 lượt về ảnh và số crop. Ba câu F10T B/C có ảnh mới. [Đối chiếu](../../reports/flow_visual_trial.md#rà-lại-13-mục-ảnh-tạm-giữ-và-ghi-nhận-astro-6av).
- Validation: backend 1437 đạt và 14 bỏ qua với cờ kiểm thử mặc định (cấu hình dev gây 8 lỗi). Frontend 130 đạt khi đặt kênh Website, build đạt. Lint toàn repo vẫn 1198 lỗi và 6 cảnh báo có sẵn.
- Chưa kiểm / mở tiếp: phần chữ vẫn có thể trích chú thích cổng từ manual lắp đặt ở ca trục C/CN14. Kho đã chỉnh giới hạn trong Quản lý luồng.

## 2026-12-02 · C mở rộng thêm nguồn ảnh kỹ thuật sau rà 10 manual · loại: thay đổi, đánh giá, kiểm chứng

- `retrieval/visual_reviewed.py` nhận cụm từ đã duyệt riêng cho mục ảnh/thao tác. Ảnh thao tác khớp chính xác thay icon rời cùng model. Sơ đồ vẫn đối chiếu cổng, trục và biến thể. `visual_test.py` cho phép ảnh có nguồn trang PDF và khóa chunk null trong gói thử.
- Kiểm chứng: C 63/105, C mở rộng 100/105, cùng 55/60 câu hồi quy. Website/CRM thật C 2/9 và C mở rộng 9/9. Kiểm riêng hai lượt display C mở rộng đạt. [Kết quả](../../reports/flow_visual_trial.md#thu-hồi-và-bổ-sung-ảnh-sau-rà-toàn-bộ-manual).
- Chưa kiểm / mở tiếp: 13 vùng mới liên quan 6AVE vẫn tạm giữ. Năm câu cũ còn bỏ sót. Chưa đánh giá kết quả trên bộ câu độc lập hoặc bật kho mới cho chat chính.

## 2026-12-02 · Tìm theo nghĩa lấy lại ảnh thiếu nhãn trong Quản lý luồng · loại: thay đổi, đánh giá, kiểm chứng

- Bộ chọn ảnh thử A (`rules`), B (`reviewed`) và C (`hybrid`) dùng cùng pipeline trích dẫn. B/C kiểm cổng, trục, chiều tín hiệu, mức và đối tượng riêng. C dùng vector đã tính của câu hỏi chuẩn hóa.
- File: `retrieval/visual_reviewed.py`, `visual_test.py`, `ExecutionStage`, `Retriever`, script dựng kho và script eval. Cấu hình `FLOW_TEST_VISUAL_SELECTOR` mặc định `rules`. Contract HTTP, schema DB và chunk hiện tại giữ nguyên.
- Kiểm chứng: 60 câu cho A/B/C đạt 22/48/55. Lượt thật ở endpoint Quản lý luồng đạt 3/5/6 trên 6 câu mỗi nhánh và 1/1 khi chạy C display. Backend 1434 đạt, 14 bỏ qua. Frontend 130 đạt, build đạt, lint giữ 1198 lỗi và 6 cảnh báo có sẵn. [Kết quả](../../reports/flow_visual_trial.md#phép-thử-abc-ngày-2026-12-02).
- Chưa kiểm / mở tiếp: C còn bỏ qua 5 câu thiếu nhãn. Chưa đo trên bộ câu độc lập hay nghiệm thu đọc số liệu trên mọi ảnh. Chưa áp dụng lên chat chính.

## 2026-12-01 · Quản lý luồng chọn ảnh của 10 manual · loại: triển khai, kiểm chứng

- Gói thử riêng được nạp trên hai backend dev. Cổng 5173 kiểm bảy manual mới, sáu lượt hiện ảnh và một lượt đọc crop.
- Bộ chọn loại sơ đồ sai trục, mức tín hiệu hoặc NPN/PNP. Lượt một ý giữ chỉ dẫn xem ảnh từ câu gốc.
- Kiểm chứng: 7/7 ca nguồn ảnh đúng qua cổng 5173. Backend 1431 đạt, 14 bỏ qua. Frontend 130 đạt, build đạt, lint toàn repo giữ 1198 lỗi và 6 cảnh báo đã biết.
- Chưa kiểm / mở tiếp: đọc số chân và định dạng lời đáp cần đánh giá sâu trước khi phát hành. Tính năng giữ trong Quản lý luồng.
- Chi tiết trong [runbook](../../reports/flow_visual_trial.md).

## 2026-12-01 · Chọn ảnh theo câu hỏi trong Quản lý luồng · loại: thay đổi

- Nguồn ảnh public có thể bổ sung cho catalogue theo đúng model, chọn hiện hoặc chuyển crop tới bước sinh Website.
- Cấu hình và câu kiểm thử trong [runbook](../../reports/flow_visual_trial.md).
- Kiểm chứng trên localhost: ảnh F54, F86 và Astro 10iV tải được, ca CN10 loại đúng ảnh CN1. Ca F54 khoét lỗ cần sửa chỉ thị sau một lần model đọc sai số trên ảnh. Lượt thử lại nêu chưa xác nhận kích thước khoét.

## 2026-12-01 · Hồi quy route Website thử và chọn prompt sinh trong eval · loại: kiểm chứng, thay đổi

- `test_flow_tests.py` dùng SDK OpenAI với HTTP mô phỏng để kiểm Luna Responses ở từng bước, JSON strict, stream, model đã lưu và tách cấu hình với route Website thật và route CRM thử.
- `run_generation_eval.py` nhận `--answer-prompt-version` riêng với prompt phân tích. `--reasoning-effort` cho phép chạy eval qua Responses API, và báo cáo ghi API, mức suy luận, phiên bản prompt sinh.
- Trace `llm.chat_tools` ghi API và mức suy luận thực gửi để đối chiếu với lượt CRM.
- Kiểm bước phân tích bằng Luna `low`: Astro 10i → `10iV`, Astro 6A → làm rõ bốn phiên bản, Astro 10i VE → `10iVE`.
- So hai câu F54 trên Luna `medium`, giữ nguyên nguồn mẫu: cả hai prompt trả đúng kích thước có [S1] và báo thiếu khi điện áp chỉ có ở chunk F86. V1 thêm 350 token đầu vào mỗi lượt. Chưa đo bộ vàng với kho tài liệu thật.
- Validation: backend 1416 đạt, 14 bỏ qua; doc-ingest 454 đạt; frontend 130 đạt và build thành công. Lint còn 1198 lỗi và 6 cảnh báo đã có.

## 2026-12-01 · Khung phân tích v2 nhận 6AHE là mã cụ thể · loại: thay đổi

- Quy tắc model của khung v2 phân biệt alias chỉ đúng một model, tên dòng mơ hồ và tên lạ. Astro 6AHE được nhận là mã cụ thể. Khung v1 giữ nguyên dấu nội dung để đối chiếu.
- Kiểm chứng: test ghim dấu hai phiên bản và kiểm quy tắc ở bản mặc định.
- Chưa kiểm / mở tiếp: chưa đo trên LLM thật hoặc triển khai.

## 2026-12-01 · Alias thương mại khớp đúng model và biến thể Astro · loại: thay đổi

- Danh mục nhận `QS Astro 10i`, `QS F54`, `Astro-6A (V/H)` và `F10T (Touch/Cảm ứng)`. Astro 10i tra theo `10iV`. Astro 6A hỏi chọn `6AV`, `6AH`, `6AVE` hoặc `6AHE`; hai mã E hiển thị rõ EtherCAT.
- Bộ so khớp dùng một lượt quét, ưu tiên alias dài cùng vị trí. `Astro 10i VE` khớp riêng `10iVE`. Mã này vẫn nhận khi gọi đích danh; lựa chọn tên dòng chung chỉ có các model đã xác nhận. `10iH` chưa thêm. Từ EtherCAT trong câu hỏi không tự đổi mã model.
- Kiểm chứng: `pytest tests` 1408 đạt, 14 bỏ qua; `pytest tests/doc_ingest` 454 đạt; `npm test` 130 đạt và build đạt. Lint còn 1198 lỗi và 6 cảnh báo có sẵn.
- Chưa kiểm / mở tiếp: chưa chạy lượt Website/CRM với LLM thật hoặc triển khai lên server.

## 2026-11-30 · Astro 10i tra theo mã 10iV, Astro 6A làm rõ hai phiên bản · loại: thay đổi

- Astro 10i từng được trích thành `10i` nên một số câu như G108/G118 vào `no_docs` trước khi tìm tài liệu kỹ thuật. Registry chuẩn hóa Astro 10i, Astro 10iV và `10i` về `10iV`; `Astro 6A`/`6A` đưa ra Astro 6AV (Vertical) và Astro 6AH (Horizontal). Mã biến thể có sẵn vẫn được nhận diện khi ghi đích danh.
- `extraction/registry.py`, `analysis/prompt/registry_render.py` cập nhật từ vựng của phân tích; `context_loader.py` chuẩn hóa model của các phiên cũ khi đọc; `doc_chunk_v2_repository.py` thêm tag cũ `10i` vào bộ lọc chỉ ở domain catalog.
- Kiểm chứng: `pytest tests` đạt 1393, bỏ qua 14; hồi quy kiểm định tuyến kỹ thuật `10iV`, bộ lọc catalog cũ và hai lựa chọn làm rõ của tool CRM. `npm test` đạt 130, build và `check_ai_docs.py` đạt. Lint còn 1198 lỗi và 6 cảnh báo sẵn có.
- Ảnh hưởng: enum model của schema trích xuất LLM đổi theo registry; HTTP, SSE và schema DB giữ nguyên.
- Chưa kiểm / mở tiếp: chưa triển khai backend hoặc chạy lại G108/G118 bằng LLM thật; lỗi OCR I-55 của tài liệu 10iV còn mở.

## 2026-11-30 · Luna và prompt sinh v1 có cấu hình riêng cho Quản lý luồng → Website · loại: thay đổi

- `ChatbotService` chọn cấu hình thử trên lượt `website` có `origin=test`. Backend giữ mặc định `baseline` và có thể chọn Luna Responses ở `none`, `low` hoặc `medium` cho từng bước. `AnswerComposer` nhận prompt `v1` có quy tắc đối chiếu model, nguồn, thông số và phần thiếu căn cứ.
- `main.py`, `dependencies.py`, `providers/openai.py` và các stage nối JSON strict, stream văn bản, usage và metadata cho từng bước. Lịch sử ghi model sinh. Cấu hình để bật ở [README](README.md#cấu-hình-trên-quản-lý-luồng).
- Kiểm chứng: gọi SDK qua HTTP mô phỏng xác nhận lượt Website thử dùng hai mức độc lập và đúng prompt, Website thật và CRM thử dùng cấu hình sẵn có.
- Validation: `pytest tests` đạt 1388, bỏ qua 14 với cấu hình test và `AGENT_MAX_COMPLETION_TOKENS=1200` (cấu hình dev 4000 làm lệch một test mặc định sẵn có). `npm test` đạt 130 với kênh website, build và `check_ai_docs.py` đạt. `npm run lint` còn 1198 lỗi và 6 cảnh báo đã có trong repo.
- Contract HTTP, SSE và schema DB giữ nguyên. Chưa chạy eval chất lượng hoặc bật cấu hình trên môi trường đang chạy.

## 2026-11-27 · Đối chiếu trường analysis ↔ cột chunk ↔ `match_doc_chunks_v2`: lọc cứng chỉ còn domain và model, nhánh mã tắt · loại: đánh giá
- Chỉ đọc code (analysis, registry, retriever, repository, SQL) và phân bố metadata 858 chunk lá active trên Supabase. Không đổi code/DB. [Báo cáo](../../reports/chunk_vs_query_mapping_2026-11-27.md).
- Phát hiện: (1) chỉ `domain` (từ intent) và `product_models` là lọc cứng, scope +0,003, spec +0,005; (2) tên model lệch giữa catalog và tài liệu kỹ thuật (`6AV`/`6AVE`, `10i`/`10iV`) → lọc ra 0 chunk kỹ thuật; (3) `troubleshoot.error` nhắm scope `maintenance` nhưng chỉ 1 chunk có scope này;
  (4) 457/786 chunk kỹ thuật có `codes` nhưng production không truyền `p_codes` (nhánh mã chỉ eval dùng); (5) `chunk_type`, `applies_to_models` không được dùng; `control_interface` của chunk kỹ thuật gần như rỗng.
- Chưa làm: 7 đề xuất trong báo cáo §4 chờ Toma quyết, mỗi mục cần đo trên bộ vàng.

## 2026-11-26 · Kho tra cứu thật: 983 chunk active, chunk "đạt" chưa bảo đảm tìm được (doc-ingest I-61) · loại: đánh giá
- Supabase (chỉ đọc): `doc_chunks_v2` 983 active, 0 approved (911 CRM + 72 catalog phương án C); số "1.203 dòng" trong STATE cũ đã hết đúng. 14 lượt website từ 2026-11-25 10:00 UTC, tra cứu chỉ trúng catalog và F54; trace không ghi id chunk trong ngữ cảnh → lượt thật không dùng để đo được.
- Ảnh hưởng: cổng chất lượng chunk của doc-ingest không đo khả năng được tìm thấy; đề xuất câu vàng theo tài liệu (GD1) làm cổng trước khi mở `approved`, và điền `retrieved_chunk_ids`. Mục đầy đủ: [doc-ingest LOG 2026-11-26](../doc-ingest/LOG.md), [báo cáo](../../reports/chunk_pass_vs_retrieval_2026-11-26.md).

## 2026-11-26 · Backend phát event `status` từ mốc span; kiểm thật trên widget (WU-17 đợt 3A) · loại: thay đổi, kiểm chứng

- Thay đổi (sau cờ `CHAT_STATUS_EVENTS_ENABLED`, mặc định tắt):
  - `core/tracing.py`: `listen()` + bộ nghe gọi ở mốc mở/đóng mọi `span()` (cả span rời/bị bỏ vì max_spans; lỗi bộ nghe
    chỉ log). `services/status_events.py`: `StatusEmitter` ánh xạ span có sẵn → event; pipeline lồng trong tool gộp vào
    dòng của tool. Đổi/thêm bước chỉ sửa bảng ánh xạ.
  - Span/thuộc tính mới (metadata): `task.retrieve` mỗi tác vụ tra cứu (`hits`, `best_similarity`, `doc_ids`, `target`;
    `no_docs` cho tác vụ không có tài liệu), `stage.analysis.product_models`, `tool.*.repairable`, `stage.direct.code`.
  - `routers/sse.py`: cờ bật thì `stream_reply` chạy trong task riêng, delta và status cùng một hàng đợi (lỗi chuyển về
    luồng SSE, ánh xạ mã lỗi như cũ; client ngắt thì huỷ task). Cờ tắt: như cũ.
  - Widget: chữ chờ (khi backend chưa phát `status`) theo ngôn ngữ câu hỏi ("Đang soạn câu trả lời…" / "Preparing a reply…").
  - Contract: `api_guidelines.md` (event `status`); cờ: `deploy-rules.md`. Test: `tests/chatbot/test_status_events.py` (4).
- Kiểm chứng: `pytest tests` → 1253 passed, 14 skipped, 1 lỗi có sẵn (`test_f86_baseline_csv_unchanged`, CSV CRLF).
  Kiểm thật (Playwright, frontend 5173 + backend worktree, cờ bật, Supabase dev): câu EtherCAT F54 → security, context
  (1,6 s), analysis (5,1 s, `guide.configuration`, F54), 2 tra cứu song song (5 đoạn, cosine 0,72/0,65, `f54-operation-en`,
  `f54-installation-en`), compose, delta đầu ở 11,2 s, `sources` có 3 ảnh `doc-assets`, tóm tắt "Đã xử lý 6 bước · 15,7 giây";
  "Xin chào" → analysis `other.chitchat` → direct, "Đã xử lý 4 bước · 2,6 giây".
- Chưa kiểm / mở tiếp: kênh CRM trên CRM thật; hai ý con cùng model hiện hai dòng cùng nhãn "Tìm trong tài liệu F54";
  chip tài liệu là mã (`f54-operation-en`), chưa có tên hiển thị; tên nghiệp vụ bảng CRM chưa có (hiện "Lấy dữ liệu từ CRM").
  Chưa commit.

## 2026-11-26 · Widget: dòng hoạt động AI, nhập bằng giọng nói, nút thêm ảnh (giao diện, chờ backend) (WU-17 đợt 3A) · loại: thay đổi, quyết định

- Quyết định (Toma 2026-11-26): làm giao diện trước; backend (`status`, nhận ảnh) Toma làm sau. Mock duyệt: canvas v83 (W1/W2).
- Thay đổi (chỉ frontend, không thêm thư viện):
  - `src/chatbot/activity/` (`activityModel.js`, `ActivityTimeline.jsx`, `Activity.module.css`): đọc event SSE `status`
    (service `onStatus`), dịch mã bước sang câu vi/en theo ngôn ngữ câu hỏi (quy tắc dấu tiếng Việt), đúng trạng thái và
    hiệu ứng của mock: Đang bắt đầu (≤1,5 s, sau đó về chữ cũ nếu backend chưa phát `status`), từng bước, bộ đếm >3 s, cảnh
    báo >15 s, thu gọn khi có chữ đầu tiên, "✓ Đã xử lý N bước · x giây" bấm mở lại, cảnh báo/lỗi mở sẵn, reduced-motion.
  - **Contract đề xuất** (chưa có backend; backend làm theo hoặc báo lệch): `event: status`, `data: {id, step, state, …}`;
    `step` ∈ security, context, analysis, direct, catalog, retrieval, tool, compose, handoff, clarify; `state` ∈ running,
    done, warn, retry, error, skipped; tuỳ bước: `count`, `docs[]`, `score` (cosine 0–1), `models[]`, `intent`, `target`,
    `turns`, `tool` (crm_schema/crm_query/product_docs_ask), `entities[]` (tên nghiệp vụ), `rows`, `code` (mã lỗi tool).
    Cùng `id` thì cập nhật dòng cũ. Không có chữ hiển thị trong event. Sau khi có backend: ghi vào `api_guidelines.md` (TR-06).
  - Giọng nói: `useSpeechInput` (Web Speech API, vi-VN/en-US theo ngôn ngữ giao diện): chữ vào ô nhập, khách tự gửi; trình
    duyệt không hỗ trợ thì ẩn nút; micro bị chặn thì báo. Chrome gửi âm thanh lên máy chủ Google để nhận dạng.
  - Thêm ảnh: chọn ≤3 ảnh JPG/PNG/WebP ≤5 MB, xem trước, bỏ từng ảnh, ảnh hiện trong tin của khách. **Chưa gửi lên máy chủ**
    (backend chưa nhận) nên sau cờ `VITE_CHAT_IMAGE_INPUT=true`, mặc định tắt (TR-16).
  - Sửa lỗi có sẵn: lịch sử tải xong sau khi khách đã gửi tin thì ghi đè mất tin đó; nay ghép lịch sử vào trước.
- Kiểm chứng: `npm test` → 15 file, 106 đạt (`activity.test.jsx`, `Chatbot.test.jsx` mới); eslint → chỉ lỗi có sẵn
  `ChangeLanguage.jsx`; build đạt. Preview 5174 với luồng SSE giả có độ trễ: bước chạy → ✓ + chip → thu gọn "Đã xử lý 4
  bước · 8,9 giây" → mở lại đủ chi tiết. Nút micro hiện (Chrome).
- Chưa kiểm / mở tiếp: backend phát `status` (Toma); backend nhận ảnh + model đọc ảnh, thời hạn lưu ảnh, kênh nào bật (Toma);
  chưa thử micro thật (cần quyền micro); dòng hoạt động không lưu khi tải lại. Nút ảnh đã xem trên preview với cờ bật
  (cấu hình `frontend-worktree-images`). Commit `05cb1ea`.

## 2026-11-25 · Mock dòng hoạt động AI của widget (WU-17 đợt 3A) · loại: quyết định, tài liệu

- Quyết định (Toma 2026-11-25): thay "Preparing a reply…" bằng các bước xử lý dễ hiểu, trực quan; trả lời xong thu gọn
  thành một dòng "Đã xử lý N bước · x giây", bấm để mở lại. Chữ do giao diện dịch từ mã bước + số đếm của event SSE
  mới `status` (backend phát ở ranh giới stage/tool), không do LLM sinh; không gửi lập luận, prompt, giá trị dữ liệu CRM.
- Mock: canvas version 81, bảng W1 (website: đang chạy tương tác, đã trả lời thu gọn/mở, không thấy tài liệu, tiếng Anh
  so sánh 2 model) và W2 (CRM: tự sửa truy vấn, đã trả lời, lỗi quyền CRM + tra tài liệu).
- Chưa chốt: hiện tên dữ liệu nghiệp vụ CRM đã đọc; kênh website đủ bước hay 3 bước. Chưa có code.

## 2026-11-25 · Bộ vàng tài liệu kỹ thuật (bản nháp 18 câu) và baseline dev: tài liệu kỹ thuật kém hơn catalog rõ rệt · loại: đánh giá, thay đổi

- Thêm `scripts/find_chunks.py` (tìm chunk theo từ khóa/doc/model/id, in sẵn mục `expected` YAML; test `test_find_chunks.py`) và 18 câu `G101`–`G118` vào `evals/retrieval_cases/gold_v1.yaml`
  (`source: draft`, nguồn mới trong `SOURCES`): Claude soạn từ nội dung chunk tài liệu kỹ thuật (F54, F86, 6AVE, F10T, Astro 10i), mỗi fact đã kiểm có trong chunk đúng, dev 12 / test 6. **Chưa QS duyệt;** câu soạn từ
  chunk dễ hơn câu khách thật; chỉ là phần của bộ vàng 60 câu, còn thiếu 24 câu `staff` và 18 câu `real`/`legacy` (xem `crm_real_candidates.yaml`).
- Baseline dev (12 câu, pipeline thật `gpt-4o-mini`, `r0`, 2 lần; `20261125-182039-gold-dev-baseline`): web1:base recall@1 0,25, recall@5 0,42, MRR 0,335, chunk đúng nằm trong ngữ cảnh LLM 0,5, ctx_precision 0,13, khoảng 5,3 chunk
  không đúng trên 6 chunk/lượt; web2:base recall@5 0,5, MRR 0,41. Định tuyến đúng cả ba 0,667 (web1) / 0,75 (web2). **Kém catalog rõ rệt** (catalog recall@5 ≈ 1,0, ctx_precision 0,4–0,46) → điểm nghẽn thật nằm ở tài liệu kỹ thuật, không phải catalog.
- Bước sinh dev (12 câu × oracle/real, kiểm tự động; `20261125-182256-gold-dev-baseline`): fact recall oracle 0,75 / real 0,71; 7 và 6 câu bị cờ; 4 câu thiếu fact; 3 câu abstain lệch; trung bình real đưa 4,1 chunk, 0,5 chunk đúng.
- **Nguyên nhân cụ thể tìm thấy (mỗi điểm là một câu hoặc một truy vấn DB, chưa phải tần suất):**
  1. **Tên model lệch kho tài liệu:** tài liệu `10iv-operation-en` gắn `product_models=['10iV']`; người dùng nói "Astro 10i" → bước phân tích ra `10i` (chỉ catalog) → route `no_docs`, bot trả "chưa có tài liệu" cho G108, G118 dù tài liệu có (hỏi: 10i và 10iV có phải cùng một sản phẩm không?).
  2. **Intent `lookup.product_info` chỉ tìm catalog (R-1a):** G114 (6AVE, CN1 cấp nguồn) ra `no_docs`, trong khi `6ave-installation-vi` có cổng CN1.
  3. **Nhận nhầm hãng khác là model:** G113 ("biến tần INVT") bị coi là model lạ `unknown_product_model`, câu bị giữ, bot hỏi "mã model biến tần INVT" ở lượt đầu.
  4. **Chữ trong tài liệu bị hỏng khi trích:** `10iv-operation-en` có 7/16 chunk bảng/tham số mất chữ số (`# - # 7` thay cho `#0000 - #0007`; G118 không thể trả lời đúng); `f10t-operation-vi` có ít nhất 49/147 chunk mất dấu tiếng Việt
     (`Buc 1`, `Chn vào nút`; G116 không tìm ra chunk đúng ở top). Đây là lỗi doc-ingest.
  5. **Câu quy trình dài xếp rất thấp:** G107 (đo chiều dài dao, chunk nhiều giai đoạn) hạng 29 hoặc không thấy; G102 (giới hạn tốc độ cung tròn) hạng 6–9.
- Hạn chế của công cụ phát hiện qua bộ này: (a) fact tiếng Anh bị dịch (G104 oracle: câu trả lời đúng "AX.HDR từ 0 sang 1" nhưng thiếu `#0024` và từ "Reverse" bị dịch) → fact nên là mã/số, không là từ tiếng Anh; (b) nhãn chunk quá chặt
  (G116 real trả lời đúng từ chunk khác); (c) chỉ 12 câu dev nên chưa dùng để quyết tham số.
- Chưa làm: QS duyệt/viết thêm câu; sửa 4 vấn đề trên (chưa đổi code production); phần test (6 câu) chưa chạy (đóng băng). Chưa commit.

## 2026-11-25 · Thí nghiệm tách nhánh vector/FTS/hybrid; đính chính mục "nguyên nhân gốc rễ" · loại: đánh giá, đính chính

- Thí nghiệm (27 câu có nhãn hợp lệ: `catalog_f54_astro` 20 + `dual_source` 7; chế độ core như production gồm lọc `model_filter`; câu Việt và bản dịch tiếng Anh): hạng của chunk đúng nếu chỉ dùng nhánh vector, chỉ nhánh FTS, hoặc hybrid.
  Câu Việt: vector-only R@1 0,667, R@6 0,963, MRR 0,791; FTS-only R@1 0,519, R@6 0,704, MRR 0,609, không tìm ra chunk đúng ở 7/27 câu; hybrid R@1 0,704, R@6 0,963, MRR 0,794. Hybrid xấu hơn vector-only ở K03, K15, tốt hơn ở K11, K12, K18.
  Bản dịch tiếng Anh: vector-only R@1 0,593, FTS-only 0,519, hybrid 0,667 (thấp hơn câu Việt 0,704).
- **Đính chính:** (1) mục "Nguyên nhân gốc rễ" ngay dưới ghi FTS "gần như vô tác dụng với câu Việt" và "cộng điểm tên model" — sai/chưa kiểm: trên catalog song ngữ FTS tìm đúng ở 20/27 câu (R@1 0,52) và câu hỏi đã được làm sạch tên model
  (`fts_clean`); hybrid ≈ vector-only (chênh ±2–3 câu, trong nhiễu). (2) Sau lọc `model_filter` mỗi câu catalog chỉ còn khoảng 13 ứng viên (FTS khoảng 7), nên recall cao (R@20 = 1,0) và `ctx_precision` ≈ 0,4 phần lớn do cấu trúc:
  top-6 chiếm khoảng một nửa số chunk của model đó, các chunk còn lại cùng model/gần nghĩa, không phải do hàm tìm kiếm sai. Khuyến nghị đổi `top_k` ở mục "Đo thăm dò" phải đo lại trên kho đủ tài liệu và nhãn nhiều chunk chấp nhận. (3) Dịch sang tiếng Anh không cho cải thiện nhất quán
  (hai cách đo ra chiều ngược nhau) → không phải nguyên nhân chủ yếu trên catalog.
- Kết luận cập nhật: hàm tìm kiếm không phải điểm nghẽn trên catalog (chunk đúng luôn nằm trong ứng viên, vector-only đã đạt R@6 0,96, hybrid không thêm đáng kể); chunk đúng không ở hạng 1 chủ yếu do chunk anh em cùng model chứa nội dung chồng lấn
  (3 chunk gần trùng/model + bảng nhiều model) và nhãn quá chặt. Vấn đề tìm kiếm thật (kho 948 chunk, câu không nêu model, tài liệu kỹ thuật tiếng Anh) vẫn chưa đo vì nhãn cũ lệch DB.

## 2026-11-25 · Nguyên nhân gốc rễ chunk đúng xếp thấp / nhiễu: hàm tìm hay nội dung chunk · loại: đánh giá

- Mẫu: `catalog_f54_astro` (20 câu, chunk catalog), chưa đo được tài liệu kỹ thuật (nhãn cũ lệch DB). Kết quả thăm dò, không đủ để đổi cấu hình.
- Tần suất/vị trí (core:base): chunk đúng (mong đợi hoặc chấp nhận) ở hạng 1: 13/20; trong top 5: 18/20; hạng 6 và 9 ở K06, K19. Chunk **mong đợi** (đúng nhất) ở hạng 1 chỉ 8/20. web2:base: hạng 1 14/20.
- Trong 7 câu có chunk đúng không ở hạng 1: 2 câu chunk thắng cũng chứa đáp án (K15 điện áp nguồn, K19 hệ tọa độ: nhãn quá chặt); 2 câu chunk thắng không chứa đáp án (K10 tuổi thọ dao: đáp án chỉ ở bảng
  "Selection table › Tool Manager"; K16 Mechatrolink: chunk F54/F10T không có từ khóa này); 3 câu chưa kiểm (K03, K06, K09).
- **Nội dung chunk:** (1) catalog chia 3 chunk gần trùng nhau cho mỗi model (tổng quan, thông số, trang "CONTROLLER") + chunk bảng chọn model nhiều cột (F54|F86|F10T|10S); thông tin của một model nằm ở cột
  của bảng chung, `embed_text` pha 4 tên model; (2) tài liệu lắp đặt/vận hành: 8–10% chunk dưới 80 ký tự, riêng lắp đặt `f54-installation-en` 13/17, `6ave-installation-vi` 18/35, `f86-installation-en` 12/23 là chunk
  ngắn và gần như tất cả có ảnh đính kèm (thông tin đấu nối nằm trong ảnh, không có chữ) → tra cứu trả về chunk tiêu đề và bước sinh không có gì để dựa vào (xem H13, RC02).
- **Hàm tìm kiếm:** kênh FTS (`to_tsvector('simple', embed_text)`) chỉ khớp tên model/mã/chữ trùng: 34/100 chunk trong top 5 không có hạng FTS; chunk đúng của K10 không có hạng FTS. Câu Việt, nội dung 699/948 chunk tiếng Anh,
  nên hybrid thực chất là vector + cộng điểm tên model. Cosine của `text-embedding-3-small` giữa câu Việt và chunk dao động 0,4–0,65 nên `min_similarity` không tách được. Dịch câu hỏi sang tiếng Anh: recall@1 0,65 → 0,70,
  MRR 0,747 → 0,793 nhưng vector của chunk đúng giảm (trung vị 0,54 → 0,49); K10 và K19 tốt hơn, K15 xấu hơn → ngôn ngữ không phải nguyên nhân chủ yếu trên catalog song ngữ (chưa kiểm trên tài liệu tiếng Anh).
- Kết luận tạm: nguyên nhân chủ yếu nằm ở **cấu trúc/nội dung chunk** (bảng nhiều model, chunk trùng, thông tin trong ảnh); hàm tìm kiếm (FTS vô tác dụng với câu Việt, RRF chỉ theo hạng, ngưỡng cosine không có tác dụng) làm trầm trọng
  thêm nhưng không phải gốc. Chưa làm thí nghiệm tách vector-only/FTS-only và chưa đo tài liệu kỹ thuật.

## 2026-11-25 · Prompt sinh câu trả lời (`prompts/answer.py`): tuân thủ quy tắc và câu ngoài tài liệu · loại: đánh giá

- Đo mức tuân thủ các quy tắc ghi trong prompt bằng kiểm tự động trên 54 câu trả lời (27 câu × oracle/real, `gpt-4o-mini`) và 3 câu ngoài tài liệu (RC02, RC08, RC12). Chỉ là mẫu nhỏ,
  chưa chấm tay đúng/sai nội dung; prompt trả lời chưa có hằng số phiên bản (`PROMPT_VERSION` thuộc bước phân tích) nên chưa A/B được.
- **Quy tắc "không thêm câu mời chào ở cuối" bị vi phạm:** câu kết kiểu "Nếu bạn cần…/xin vui lòng…" ở 14/27 câu real và 4/27 câu oracle (regex trên câu cuối; có thể báo nhầm vài câu).
- **Trích dẫn:** câu chứa số/mã không có `[S#]` thật sự thiếu ở vài câu (K05 oracle, H15 oracle, K07 real in đậm cả câu); phần lớn câu "không có [S#]" chỉ là câu dẫn ("như sau:"). Không có `[S#]` sai mã, không có câu
  hoàn toàn không trích. Không dùng tiêu đề `#`; bảng chỉ dùng ở 4/27 câu (K05, K06, K09, K16), đúng loại câu so sánh/thông số.
- **Quy tắc grounding/"chưa đề cập" thất bại khi ngữ cảnh có chunk không liên quan:** RC02 (bootSplash F86, tài liệu không có nội dung này): oracle (ngữ cảnh rỗng) nói đúng "chưa có tài liệu";
  real (7 chunk F86 không liên quan, điểm vượt ngưỡng 0,25) viết 4 bước khắc phục — hai bước đầu không có nguồn, hai bước sau trích `[S6]`, `[S7]` (trang chẩn đoán/bảo trì) cho điều chúng không nói → bịa quy trình
  và trích sai chỗ, đúng loại lỗi mà `<grounding>` cấm. H13 oracle: chunk chỉ có tiêu đề "2.8 POWER CONNECTION" nhưng câu trả lời nêu "24V [S1]".
- RC08 và RC12: định tuyến ra `clarify` (hỏi model, liệt kê F54, F86… dù khách dùng hãng khác) và `handoff`; câu trả lời không bịa nhưng RC08 hỏi model thay vì nói không có tài liệu về hệ thống khác.
- Hệ quả: lỗi bịa xảy ra khi retrieval trả chunk không liên quan; `min_similarity` 0,25 không chặn được (điểm chunk không liên quan vẫn 0,45–0,65). Hướng sửa cần đo trước khi áp dụng, chưa đổi code:
  nhắc rõ hơn/đưa ví dụ trong prompt cho "đoạn không trả lời thì không liệt kê bước", gỡ câu mời chào bằng hậu xử lý, chunk chỉ-có-tiêu-đề ở doc-ingest, và đo lại bằng bộ vàng có câu bẫy.

## 2026-11-25 · Đo thăm dò ngưỡng min_similarity, top_k và bước sinh trên các câu có nhãn còn hợp lệ · loại: đánh giá, thay đổi

- Phạm vi: chỉ 27 câu có nhãn chunk còn khớp DB (`catalog_f54_astro` 20 câu, `dual_source` 7 câu H13–H15, HC1–HC4). Các bộ cũ khác không dùng được: `section_path` cũ không còn trong DB
  (khớp theo `section_path` bỏ `content_hash`: `sample_f54_f86` 0/23, `diverse_40` 0/81, `scope_f54` 0/23, `dual_source` 0/17 chunk không khớp nguyên vẹn) → không map lại tự động được.
  **Là số thăm dò (dev, 20+7 câu, 1–2 lần, nhãn legacy), không đủ để đổi mặc định production.** Chạy: `run_retrieval_eval.py --mode all --repeat 2` (`20261125-173941-expl-catalog`,
  `20261125-174214-expl-dual`) và `run_generation_eval.py` (`data/generation_eval/20261125-174527-expl-gen-catalog`, `20261125-174628-expl-gen-dual`).
- Thêm vào `run_retrieval_eval.py`: `threshold_analysis`/`render_threshold` (phân tích `min_similarity` × `top_k` ngoại tuyến trên các ứng viên đã có, không truy vấn thêm; mức chunk con, chưa gộp cha) + test.
- Kết quả `catalog_f54_astro` (20 câu × 2 lần, `gpt-4o-mini`, `r0`): định tuyến đúng cả ba 1,0 cả hai lượt, ổn định 1,0; `web1:base` recall@5 1,0, MRR 0,749, `mong_doi@1` 0,35, ctx_precision 0,465,
  2,75 chunk sai trên 5,15 chunk/lượt; `web2:base` recall@5 0,95, MRR 0,785, ctx_precision 0,455. `dual_source` (7 câu): domain đúng 0,571 (H13, H14, H15 chỉ tìm catalog thay vì cả hai nguồn), recall@5 web 0,857; H14 không có chunk đúng trong ứng viên.
- **`min_similarity` không tách được đúng/sai:** vector chunk mong đợi trung vị 0,545 (nhỏ nhất 0,422); vector cao nhất của chunk sai trung vị 0,579 (lớn nhất 0,655); chunk mong đợi cao hơn mọi chunk sai chỉ 16/40.
  Ngưỡng 0,25–0,40 không lọc gì (recall 1,0, precision 0,39 ở k=6); từ 0,45 recall giảm 0,9 → 0,7 (0,50) → 0,45 (0,60) trong khi precision chỉ tăng tới 0,55. **`top_k` là đòn bẩy:** k=6 recall 1,0/precision 0,39; k=5 0,95/0,45; k=4 0,9/0,51; k=3 0,8/0,62.
  Lưu ý: precision thấp một phần vì mỗi câu chỉ có 1–3 chunk đúng được gắn nhãn, chunk "sai" có thể vẫn liên quan (cùng model); chưa kết luận bỏ hẳn ngưỡng hay đổi `top_k`.
- Bước sinh (27 câu × oracle/real, 1 lần, kiểm tự động, chưa chấm tay): cả hai chế độ không có câu "không biết" nhầm và không thiếu trích dẫn; tỉ lệ chunk được trích trên chunk đưa vào: oracle 0,97, real 0,36 (chunk thừa trong ngữ cảnh không được dùng).
  Kiểm tự động chỉ cờ 1/54: H13 oracle — chunk đúng chỉ có tiêu đề "2.8 POWER CONNECTION" (nội dung bảng/hình không có trong chunk) mà câu trả lời nêu "24V [S1]" → nghi nói ngoài chunk; xác nhận bằng chunk chỉ-có-tiêu-đề (doc-ingest) chứ không phải lỗi prompt.
  Chưa có fact vàng nên không đo fact recall; câu trả lời đúng/sai về nội dung cần người chấm (`grading.csv`).
- Chưa làm: chấm tay `grading.csv`, `facts` cho bộ này, so `top_k` 4/5 trên bộ vàng đầy đủ; chưa đổi code production. Chưa commit.

## 2026-11-25 · 16 câu khách hàng thật từ CRM làm ứng viên bộ vàng; định tuyến thử · loại: đánh giá, thay đổi

- Toma chắt lọc 16 câu khách hỏi thật từ CRM. Thêm `evals/retrieval_cases/crm_real_candidates.yaml` (`source: real`, đã ẩn danh số điện thoại, địa chỉ web, tên
  công ty khách) và `tests/chatbot/test_crm_real_candidates.py` (hợp lệ + không còn thông tin cá nhân). Nhãn intent/route/domain là **đề xuất của Claude, chưa QS duyệt**;
  chưa có chunk đúng và fact vàng nên 7 câu gắn `can_gan_nhan_chunk` chưa dùng được cho đo tra cứu/sinh. Tìm từ khóa trong `doc_chunks_v2`: không thấy bootsplash/logo,
  Fanuc/Solex/Hexagon, Inovance/SV660, Modbus, MICRO DNC2 → 3 câu `expect_abstain` (RC02, RC08, RC12); homing/decelerat/soft limit, ATC/thay dao, RTCP có trong tài liệu.
- Định tuyến thử (`--mode routing`, `gpt-4o-mini`, `r0`, 1 lần, `20261125-172605-crm-real-routing`): theo nhãn đề xuất, đúng cả ba 7/16 (web1), 9/16 (web2); chưa phải số đo
  tin cậy (1 lần, nhãn chưa duyệt). **Điểm đáng xem:** câu báo giá/mua bán ngắn bị xếp `other.chitchat` → route `chitchat` ở 5/16 câu web1 (RC06 bộ kit retrofit, RC09 QSM-215,
  RC11 máy 5/9 trục, RC13 đầu dò tâm, RC15 QSM-R4020), 3/16 ở web2 (RC13, RC15 đổi sang handoff giữa hai lượt → không ổn định); bên `handoff` kỳ vọng. RC10 (Astro 10i, hỏi
  RTCP/drive + muốn gặp kinh doanh) ra cả 3 sub-query `handoff.human`, không tra tài liệu; RC04 ra `retrieve` dù không có model.
- Chưa làm: QS duyệt nhãn đề xuất, gắn chunk/fact vàng cho các câu `can_gan_nhan_chunk`, chạy `--repeat 3`; chưa tìm nguyên nhân (prompt hay mô tả intent) và chưa đổi code production. Chưa commit.

## 2026-11-25 · GD0 kế hoạch đánh giá: công cụ đo bước sinh, ngữ cảnh, bộ vàng · loại: thay đổi, đánh giá

- Vấn đề: chưa đo được chunk đúng/nhiễu trong ngữ cảnh và chất lượng bước sinh (bịa, nhầm, thiếu dù có trích nguồn). Quyết định (Toma 2026-11-25): kế hoạch
  tối thiểu không LLM-judge ([báo cáo](../../reports/website_qa_retrieval_eval_plan_2026-11-25.md) §9), bắt đầu GD0.
- Thay đổi (chỉ công cụ đánh giá, không đổi hành vi production): `evals/run_retrieval_eval.py` thêm trường câu `source`, `facts`, `perturb_of`,
  `expect_abstain`, chỉ số `ctx_precision`/`nhieu`/`ctx_chunks`, bảng theo nguồn câu, `chunk_id` trong chi tiết, `audiences=["public"]` ở chế độ `core`,
  số biến thể đã đo; `evals/run_generation_eval.py` (chế độ `oracle` = chunk đúng, `real` = tra cứu như production; xuất `results.json`, `report.md`,
  `grading.csv`); `evals/gen_checks.py` (fact vàng, số/mã không có trong ngữ cảnh, `[S#]` hợp lệ, câu trích sai chỗ, nhận "không biết"); `evals/grading.py`
  (bảng chấm CSV, mã lỗi, ghép oracle↔real để tách lỗi sinh và lỗi ngữ cảnh); `scripts/export_chat_log.py` (xuất câu thật ẩn danh); `evals/retrieval_cases/gold_v1.yaml`
  (khung rỗng). Test mới: `test_gen_checks.py`, `test_gen_eval.py`, `test_export_chat_log.py`, thêm vào `test_retrieval_v2.py`.
- Phát hiện: nhãn chunk của các bộ câu cũ đã lệch DB sau khi nạp lại tài liệu (chunk `expected` khớp: `sample_f54_f86` 0/24, `diverse_40` 3/84, `scope_f54` 0/23,
  `dual_source` 8/25; `catalog_f54_astro` 24/24) → số đo 14/11 trên các bộ này không tái lập; "30% câu legacy" của bộ vàng phải gắn nhãn lại, chỉ `catalog_f54_astro` dùng được ngay.
- Kiểm chứng: 3 bộ test mới + `test_retrieval_v2.py` đạt; `pytest tests\chatbot tests\api` → 700 đạt, 1 lỗi `test_sources::test_asset_signer_is_off…` (có sẵn: test đọc `.env`
  cục bộ; nạp `test_retrieval_v2` làm `load_dotenv` ghi đè môi trường; chưa kiểm trên checkout sạch). Smoke thật (DB + `gpt-4o-mini`, vài cent): `catalog_f54_astro` K01, K02 và
  `sample_f54_f86` Q1 chạy đủ oracle/real; Q1 nhãn cũ lệch nên oracle không có chunk.
- Ảnh hưởng contract/API/schema: không. Mở tiếp: GD1 (QS viết và gắn nhãn 60 câu + 15 câu bẫy); `gen_checks` có thể báo nhầm (chưa đo tỉ lệ báo nhầm trên bộ thật);
  `.gitignore` đã thêm `data/generation_eval/` và `data/gold_candidates/` (chứa câu hỏi thật).

## 2026-11-25 · Đối chiếu STATE với eval tra cứu và kết quả đo gần nhất · loại: tài liệu, đánh giá

- Đối chiếu `evals/run_retrieval_eval.py` và `data/retrieval_eval/`; không chạy lại eval, không đổi code.
- Bổ sung vào STATE kết quả chưa được ghi: 2026-11-16, 48 câu `split=test`, luật `r2`, deepseek (100milionseek), 1 lần: đúng cả ba 0,542 (web1) / 0,5 (web2), intent 0,917 / 0,958, 1 lỗi phân tích; chưa có đối chứng `r0` cùng model nên chưa kết luận. Các run 11-16 khác là thử công cụ 1 câu.
- Ghi rõ: chưa có số đo sau khi chuyển v2 (11-19) và thêm `audience` (11-21); eval vẫn `approved_only=False`.
- Mở tiếp: chạy `r0` và `r2` cùng model, `--repeat 3`; eval chưa lọc `audience`.

## 2026-11-25 · Widget giữ nguồn và ảnh sau khi tải lại (WU-17 đợt 2) · loại: thay đổi

- Widget khôi phục `cited_sources` của từng lượt từ `/api/chat/history` (backend ký ảnh mới mỗi lần đọc; chi tiết
  chat-platform LOG cùng ngày), nên huy hiệu có lại "tiêu đề · trang" và ảnh sau khi tải lại. `retriever.py` gắn
  `ChunkHit.similarity` (cosine, chỉ thêm trường; không đổi xếp hạng). File: `src/chatbot/Chatbot.jsx`.
- Kiểm chứng: `npm test` 97 đạt; `pytest tests\chatbot tests\api` đạt. Chưa kiểm với Supabase thật. Chưa commit.

## 2026-11-25 · Widget hiện bảng Markdown và huy hiệu trích dẫn tròn có chú thích (WU-17 đợt 1) · loại: thay đổi

- Vấn đề: prompt trả lời (`prompts/answer.py`) yêu cầu bảng cho thông số/đấu dây nhưng widget dùng `react-markdown`
  không có GFM nên bảng hiện thành chữ `| … |`; `[S1]` là chữ thô, nguồn chỉ có ở danh sách cuối câu trả lời.
- Thay đổi: widget dùng component chung `src/components/Markdown.jsx` (thêm dependency `remark-gfm` ^4.0.1, Toma duyệt
  2026-11-25): bảng cuộn ngang trong khung, bong bóng có bảng dùng hết bề ngang; không render HTML thô; link chỉ http(s).
  `[S#]` → huy hiệu tròn xám; di chuột, chạm hoặc Tab tới thì hiện "tiêu đề · tr. N" lấy từ event `sources` (chú thích gắn
  vào `body` để khung bảng không cắt). Danh sách nguồn cuối câu trả lời dùng cùng số tròn. Chuỗi `chatbot.source`,
  `chatbot.sourcePage` (vi/en). File: `src/chatbot/{Chatbot,SourceList}.jsx`, `Chatbot.module.css`, `src/locales/*.json`;
  test `src/chatbot/SourceList.test.jsx`. Mục đầy đủ: [workspace-ui LOG](../workspace-ui/LOG.md) cùng ngày.
- Kiểm chứng: `npm test` → 95 đạt; eslint file đã sửa → 0; `npm run build` đạt. Preview 5174 + backend thật (kênh website,
  một lượt thật "EtherCAT F54"): huy hiệu ②③ và danh sách nguồn có trang; bảng kiểm bằng luồng SSE giả trong trình duyệt.
- Ảnh hưởng contract/API: không (đọc event `sources` sẵn có).
- Chưa kiểm / mở tiếp: lịch sử tải lại không có nguồn nên huy hiệu chỉ có số, ảnh mất sau tải lại (WU-17 đợt 2: lưu tham chiếu
  ảnh theo lượt, ký lại khi đọc); "Preparing a reply…" chưa thay bằng dòng hoạt động (đợt 3, event `status`); `npm test`
  của `widget-backend/` không chạy (không đổi). Chưa commit.

## 2026-11-21 · Event SSE `sources`: nguồn trích dẫn kèm ảnh có URL ký (D-014, giai đoạn B) · loại: thay đổi

- Vấn đề: ảnh của chunk chỉ là metadata `bucket/path`; chat không trả ảnh, người dùng không thấy hình trong khung chat.
- Quyết định/luật (Toma 2026-11-21, D-014): ảnh trong bucket private `doc-assets`; backend ký URL ngắn hạn theo lượt; model không sinh URL, backend
  đính ảnh của chunk mà câu trả lời trích dẫn (`[S#]`). Event `sources` sau mọi `delta`, trước `done`; sau cờ `CHAT_SOURCES_ENABLED` (mặc định tắt).
  Ảnh thừa hưởng điều kiện của chunk (cờ `RETRIEVAL_APPROVED_ONLY` quyết định có trả chunk draft và ảnh của nó).
- File: `providers/supabase_storage.py` (`AssetSigner`, httpx, ký theo lô một lần mỗi bucket, lỗi chỉ ghi loại lỗi), `sources.py` (`cited_source_ids`,
  `build_sources`), `services/chat_service.py` (`turn_sources`), `routers/sse.py`, `dependencies.py`, `main.py`, `core/config.py` (5 biến mới);
  `src/services/chatbot.service.js` (`onSources`), `src/chatbot/SourceList.jsx`, `Chatbot.jsx`, `Chatbot.module.css`; test `tests/chatbot/test_sources.py`.
- Kiểm chứng: `pytest tests` (venv chính) → 1140 passed, 14 skipped, 1 failed có sẵn (CRLF CSV baseline); event `sources` kiểm qua luồng agent thật với signer giả.
  **Chưa chạy:** `npm test`, `npm run lint`, `npm run build` (worktree không có `node_modules`); chưa xem giao diện trên trình duyệt; chưa ký URL với Supabase thật.
- Ảnh hưởng contract/API/schema/cấu hình: thêm event SSE `sources` ([api_guidelines.md](../../api_guidelines.md)); biến `CHAT_SOURCES_ENABLED`, `SUPABASE_URL`,
  `SUPABASE_SERVICE_ROLE_KEY` (bí mật), `ASSET_URL_TTL_S`, `SOURCE_IMAGES_MAX` ([deploy-rules.md](../../rules/deploy-rules.md)); client cũ bỏ qua event lạ.
- Chưa làm / mở tiếp: ảnh lấy từ `ChunkHit.assets` (chunk cha khi mở rộng) nên nếu hình nằm ở chunk con mà chunk cha không có thì chưa hiện (cần kiểm trên dữ liệu thật);
  màn lịch sử của Workspace chưa hiển thị nguồn/ảnh (URL hết hạn nên cần ký lại khi tải lịch sử); đo `<answer_format>`; widget-backend chưa có test riêng cho event `sources` (chạy `npm test` khi có `node_modules`).

## 2026-11-21 · Đối tượng xem `audience` ở retrieval và prompt định dạng câu trả lời (D-014, giai đoạn A) · loại: quyết định, thay đổi

- Vấn đề: chuẩn bị tài liệu nội bộ chỉ cho CRM. `doc_chunks_v2`/`match_doc_chunks_v2` không có bộ lọc đối tượng xem và
  `Retriever` không biết kênh (một retriever dùng chung website và agent CRM): nạp chunk nội bộ sẽ lộ ra website.
- Quyết định/luật (Toma 2026-11-21): `audience` `public|internal`, mặc định `internal`; website tra `public`, CRM tra cả hai
  (D-014). Ảnh sẽ ở bucket private + URL ký (giai đoạn B, chưa làm). Prompt trả lời thêm `<answer_format>` (danh sách đánh số cho quy trình,
  bảng cho thông số/cổng, cảnh báo ở đầu); chưa đo chất lượng, chưa đổi `PROMPT_VERSION`.
- File: `backend/sql/doc_chunks_v2.sql` (cột `audience`, tham số `p_audiences` mặc định `public`, lọc cả ba nhánh),
  `retrieval/audience.py` (kênh → tập), `schemas/system/retrieval.py` (`RetrievalRequest.audiences`), `orchestration/handlers.py`,
  `stages/execution_stage.py` (lấy kênh từ `state.request_context`), `retrieval/retriever.py` (giao các target cho `fetch_by_ids`),
  `repositories/doc_chunk_v2_repository.py` (truyền `audiences`, coverage chỉ tính chunk public), `prompts/answer.py`;
  test mới `tests/chatbot/test_retrieval_audience.py`, sửa các fake repository.
- Kiểm chứng: `pytest tests` → 1129 passed, 14 skipped, 1 failed có sẵn (CRLF CSV baseline); `pytest tests\doc_ingest` (venv ingest) → 413 passed,
  cùng 1 lỗi có sẵn. Chưa áp SQL trên Supabase, chưa smoke lượt thật.
- Ảnh hưởng contract/API/schema/cấu hình: đổi SQL và chữ ký hàm `match_doc_chunks_v2` (thêm tham số cuối có mặc định); repository
  `match`/`fetch_by_ids` thêm tham số `audiences` (mặc định `public`); không đổi route hay SSE. **Áp SQL trước khi deploy code.**
- Chưa làm / mở tiếp: giai đoạn B (`publish-assets`, bucket private, ký URL, event SSE `sources`, giao diện); coverage `technical_docs` là
  registry chung nên model chỉ có tài liệu nội bộ không được nhận cho kênh CRM (cần registry theo kênh nếu thật sự cần).

## 2026-11-20 · Website cũng chỉ nạp 10 lượt gần nhất làm context (D-015) · loại: thay đổi

- `ContextLoader` dùng chung: lịch sử của phiên website giới hạn `CONTEXT_HISTORY_TURNS` (10) lượt; `Prune` (2.048 token)
  vẫn cắt tiếp như cũ, nên câu trả lời không đổi với phiên ngắn. Chi tiết: [chat-platform LOG](../chat-platform/LOG.md).

## 2026-11-20 · C7: so sánh F86–F54 qua widget đúng cột nhưng thiếu nhiều khác biệt · loại: kiểm chứng

- Phiên `97fa9b85…` 07:29 UTC, pipeline gpt-4o-mini, hạn mức 3 + 2: cắt cột bảng đúng; 7.063 token, 0,00085 USD.
- Câu trả lời chỉ có số trục, màn hình, RTCP, kèm câu "không có tài liệu chi tiết" gây hiểu nhầm: chunk chung lấy
  bảng Compensation (giống nhau) và Multi axis thay General/Hardware. Chi tiết: [crm-agent LOG](../crm-agent/LOG.md)
  mục "Bộ câu so sánh C1–C7". Hướng sửa CMP-1 (chọn bảng có dòng khác nhau) áp chung cho website.

## 2026-11-20 · Câu so sánh: chunk riêng trước chunk chung, cắt cột bảng (D-014, tạm) · loại: thay đổi

- Retriever dùng chung đổi cách chọn chunk khi so sánh: mỗi model 2 chunk riêng, 4 chunk chung (bảng chọn
  model), và bảng markdown chỉ giữ cột của model được hỏi. Mặc định là quyết định tạm D-014.
- Chi tiết và kiểm chứng: [crm-agent LOG](../crm-agent/LOG.md) các mục 2026-11-20. Website cần kiểm câu C7
  (so sánh qua widget) và `run_retrieval_eval.py` trước khi chốt D-014.

## 2026-11-20 · Câu so sánh: hạn mức chunk theo từng model · loại: thay đổi

- Retriever: chế độ `comparison` giữ `RETRIEVAL_COMPARE_PER_MODEL` (mặc định 3) chunk và nhóm ngữ cảnh
  cho mỗi model, thay top-k chung 6 → 5 nhóm (2 model: 6 nhóm; 3 model: 9). Áp cho cả pipeline website.
- Lý do và chi tiết: [crm-agent LOG](../crm-agent/LOG.md) mục 2026-11-20 (Đợt 1 gói E+D).
- Kiểm chứng: `pytest tests` → 1112 passed (test retriever mới). Chưa chạy `run_retrieval_eval.py`
  (cần OpenAI + DB): Toma chạy `dual_source`, `routing_intent` trước khi merge.

## 2026-11-19 · Lượt kiểm thử v2 chưa tới bước tra cứu; đính chính current-state (B-1) · loại: sự cố, kiểm chứng

- Vấn đề: hai lượt kiểm thử sau khi merge PR #3 đều không chạy tra cứu. Lượt 10:12 (kênh crm): server
  chạy checkout chưa pull (`7599b30`, code cũ). Lượt 10:26 (trace `295fa2aa…`, checkout `d2c907e` có v2):
  `llm.chat_tools` 429 `credit_balance_exhausted`, agent 0 bước, `retrieval_status=not_applicable`.
- Kiểm chứng: chạy lại bước khởi động của `main.py` trên Supabase thật, không gọi OpenAI →
  `DocChunkV2Repository`, `approved_only=False`, model `technical_docs` trong DB: F54, F86; coverage
  `[F86]` → `[F54, F86]`; `doc_chunks_v2` active: 356 chunk, đều `draft`.
- Đính chính: mục "Chat chuyển sang doc_chunks_v2" bên dưới quên sửa dòng website-qa trong
  `current-state.md` (vẫn ghi "chat vẫn dùng bảng cũ"); đã sửa.
- Chưa kiểm / mở tiếp: tra cứu v2 trong một lượt thật (span `db.match_doc_chunks`, chunk id thuộc
  `doc_chunks_v2`), chờ nạp credit OpenAI (B-1).

## 2026-11-19 · Chat chuyển sang doc_chunks_v2 (D-009 bước 6) · loại: thay đổi, cấu hình

- Quyết định của Toma: thay hẳn bảng cũ (không có cờ chọn bảng; rollback bằng revert); thêm
  `RETRIEVAL_APPROVED_ONLY` (mặc định `true`); coverage `technical_docs` nạp từ DB lúc khởi động.
- `main.py`: `build_doc_repository()` → `DocChunkV2Repository(MatchV2Options(approved_only=...))`, các option khác
  giữ mặc định production; `load_technical_coverage()` gọi `DocChunkV2Repository.technical_docs_models()` rồi
  `registry.extend_technical_coverage()`; lỗi DB chỉ ghi cảnh báo. Tool `product_docs_ask` dùng chung retriever.
- Xoá `repositories/doc_chunk_repository.py`; `_row`, `_vector_literal` chuyển sang repository v2.
  `backend/sql/doc_chunks.sql` ghi chú không còn được chat dùng.
- Eval giữ nguyên hành vi: `run_retrieval_eval.py` vẫn `approved_only=False` và đủ biến thể; `_patch_coverage`
  và truy vấn model dùng chung code với production; báo cáo ghi thêm `RETRIEVAL_APPROVED_ONLY` của production.
  `run_crm_agent_eval.py`, `compare_agent_models.py` dựng retriever như production.
- Test mới: `tests/chatbot/test_retrieval_v2_wiring.py`.
- Chưa làm: smoke trên Supabase thật; chưa có chunk `approved` nên production mặc định không có tài liệu.

## 2026-11-19 · Tổng hợp baseline định tuyến 120 câu `v1/r0` · loại: đánh giá

- Vấn đề: số tổng hợp trong STATE chưa nêu rõ độ phủ từng nhóm, khác biệt intent với route, và hạn chế của chế độ routing.
- Kết quả: tổng hợp run ngày 14/11 (gpt-4.1-mini, 3 lần, split=all) thành [báo cáo](../../reports/website_qa_routing_eval_v1_r0_2026-11-14.md); tách intent đúng khỏi trường hợp `unknown_product_model` khiến pipeline không tìm.
- Phát hiện tái lập: artifact có 120 câu/R120 nhưng YAML hiện tại chỉ còn 119 câu, không còn R120.
- File: báo cáo mới, `STATE.md`.
- Kiểm chứng: đối chiếu `report.md`, `results.json`, `routing_intent.yaml`; không chạy lại eval.
- Ảnh hưởng contract/API/schema: không.
- Mở tiếp: duyệt bộ câu và đồng bộ lại bộ nguồn với artifact; đo split `test` riêng khi chạy lại.

## 2026-11-16 · Dùng 100milionseek cho eval routing · loại: thay đổi, kiểm thử

- Thêm lựa chọn `--analysis-provider 100milionseek` vào `evals/run_retrieval_eval.py`; provider chỉ được phép
  với `--mode routing`, đọc `HMS_API_KEY` từ môi trường/.env và không thay đổi provider production.
- Chạy R002 với `deepseek-v4.1-flash-free`: bước phân tích thành công, 0 lỗi, độ trễ 12,4–25,6 giây; intent
  `guide.configuration` đúng. Route `no_docs` vẫn sai do đang đo luật `r0`, không phải lỗi API.

## 2026-11-14 · Bàn giao phiên: tổng hợp trạng thái R-1 và vấn đề tồn đọng · loại: tài liệu

- Toma chưa nạp được credit OpenAI → dừng ở đây. Viết lại [STATE.md](STATE.md) làm điểm vào cho phiên sau: bảng tiến
  độ R-1 theo giai đoạn, quyết định đã chốt, kết quả đo, danh sách vấn đề mở (B-1 hết credit, R-1 a–d, R-1a/b/c, C-1,
  C-2, T-1…), lệnh chạy tiếp khi có credit.
- Chép kế hoạch R-1 đã duyệt vào repo: [p3_r1_routing_plan.md](../../reports/p3_r1_routing_plan.md) (trước đó chỉ nằm
  ngoài repo). Cập nhật dòng website-qa, doc-ingest trong `current-state.md`; doc-ingest STATE (catalog chờ verdict,
  `--vi-keywords`, test 376 passed).
- Việc chờ Toma: nạp credit; duyệt `routing_intent.yaml`, `dual_source.yaml`; chọn RT-3 hay RT-3b (+ danh sách
  `non_model_terms` nếu RT-3); quyết `--vi-keywords`; verdict 37 chunk catalog.
- Chưa commit: toàn bộ thay đổi từ catalog `curated/` tới R-1 còn ở working tree (nhánh `feature/deploy_ai_service`).
- Kiểm: `tests` 1120 passed, 14 skipped; `tests\doc_ingest` 376 passed; `check_ai_docs` đạt.

## 2026-11-14 · R-1 giai đoạn B: luật định tuyến có phiên bản (code + test), chưa đo được vì hết credit OpenAI · loại: thay đổi

- **Chặn:** tài khoản OpenAI hết credit (429 `credit_balance_exhausted`) lúc chạy mốc bộ 14 câu, catalog 20 câu, bộ
  "hai nguồn" → ba lượt đó **chưa có số**; mọi phép đo `r1`/`r2` cũng chờ nạp credit. Dịch vụ chat dùng cùng key cũng
  sẽ lỗi cho tới khi nạp. Các lượt đã ghi trước đó (40 câu, 120 câu) có 0 lỗi phân tích nên không bị ảnh hưởng. Eval
  giờ **dừng hẳn** khi bước phân tích lỗi provider (không ghi thành "câu sai").
- A3 (Toma duyệt kế hoạch 2026-11-14): D01 chỉ thêm chunk catalog C0000 vào `acceptable`, giữ `expected` + domain
  `technical_docs` (là phép đo của RT-1); K09 chấp nhận cả hai intent tra catalog (cùng domain, cùng bộ lọc model →
  kết quả tìm y hệt; kênh CRM cũng vậy vì `CatalogLookupStage` chỉ chạy khi không có model).
- A5 nháp `evals/retrieval_cases/dual_source.yaml` (chờ Toma duyệt): 15 câu thông số/đặc điểm F54, F86 có câu trả lời ở
  manual hoặc cả hai nguồn (H01–H15, có gán chunk) + 4 câu đối chứng chỉ-catalog (HC1–HC4).
- Cơ chế: `registry.ROUTING_VERSION = "r0"` (production, không luật), `ROUTING_RULES` (`r1` = RT-1+RT-2+RT-3, `r2` =
  r1+RT-4), `routing_rules()` nhận cả chuỗi thử nghiệm "RT-1+RT-3b". Tham số `routing_version` đi qua
  `resolve_sub_query` → `resolve_with_raw` → `build_analysis` → `AnalysisStage`, `ClarificationResumeStage`. Luật chạy
  ghi `routing_rule:<mã>` vào `warnings`. Eval: `--routing-version`, ghi `meta.routing`.
- Luật (`validate_registry._also_technical` + bước chuẩn hóa model):
  - RT-1: sub-query tra catalog (không phải so sánh) có model có tài liệu kỹ thuật → thêm target `technical_docs`;
    catalog là target chính (`boost` 0,003). Theo điều kiện, không theo tên intent (bao cả `lookup.product_catalog` có
    model: D39, K09).
  - RT-2: câu có mã (`ROUTING_CODE_PATTERN`: `#số`, `CNn`, `Xn`/`Yn`, `ALn`, `Enn`, `Mn`/`Gn`; không khớp RS485, USB2,
    24VDC, mã model) → `technical_docs` là target chính. RT-4 (chỉ `r2`): cụm cấu hình trên câu đã bỏ dấu.
  - RT-3: `REGISTRY["non_model_terms"]` (nháp: 08_RLTR, RBT-01 — chờ Toma duyệt) không phải model lạ.
  - **RT-3b (ngoài kế hoạch, đề xuất thay RT-3):** cụm lạ không có model nào gần giống (`suggest_models` rỗng) không
    phải model lạ. Bằng chứng (thăm dò 12 câu × 3 lần): LLM ghi "08_RLTR", "RBT-01", "driver servo QS", "Yaskawa
    Sigma-7", "Delta VFD-M" vào `unresolved_mentions`, tất cả không có gợi ý; "F84" có gợi ý (F86, F54) nên vẫn hỏi
    lại. Danh sách RT-3 không thể liệt kê hết thiết bị hãng khác.
- Gộp kết quả: `RetrievalTarget.boost`, `RetrievalRequest.boost` (mặc định 0), `handlers.build_retrieval_requests`
  chuyển tiếp, `Retriever._merge` xếp theo `fused_score + boost` (nhánh so sánh giữ round-robin; boost 0 = y như cũ).
  Eval thêm biến thể `sb0.003_tb0`, `sb0.003_tb0.005` (dò điểm cộng target chính).
- R-2 áp vào code: `MatchV2Options` mặc định `scope_mode="boost"`, `scope_boost=0.003` (repository v2, chỉ eval dùng).
  Trong báo cáo eval từ nay `base` = cộng điểm 0,003; hành vi cũ ở biến thể `scope_filter`.
- **Ước tính không gọi LLM** (áp luật lên intent/model LLM đã chọn ở lượt mốc; không ước tính được thứ hạng): 40 câu
  "domain đúng" 0,90 → **1,0**, "đúng cả ba" 0,867 → 0,925 (đổi: D01, D26, D39; còn lại là câu sai nhãn intent nhưng
  đã tìm đúng nguồn: D21, D30, D06); 120 câu "đúng cả ba" 0,936 / 0,942 → 0,975 / 0,961. Ước tính coi mọi hàng "không
  tìm" là được sửa, nên **cao hơn thực tế với `r1`** ("driver servo QS" chỉ RT-3b xử lý). Chưa phải số đo.
- Production không đổi hành vi: `r0` cho kết quả y hệt trước thay đổi (test). Test mới
  `tests/chatbot/test_routing_rules.py` (22); `tests` 1120 passed, 14 skipped.
- Tiếp (khi có credit): mốc 3 bộ còn thiếu; đo `r0`/`r1`/`r2`/RT-3b × 3 lần trên 5 bộ; dò `target_boost`; cổng B.

## 2026-11-14 · R-1 giai đoạn A: công cụ đo định tuyến, bộ câu 120 (nháp), mốc v1/r0 · loại: triển khai, phân tích

- Kế hoạch R-1 (Toma duyệt 2026-11-14), 4 giai đoạn có cổng duyệt: A công cụ đo + bộ câu; B luật định tuyến bằng code
  có phiên bản (`r0` = hiện tại; RT-1 `lookup.product_info` tìm thêm `technical_docs`, RT-2 câu có mã → tài liệu kỹ thuật
  là target chính, RT-3 tên board/phụ kiện không phải model, RT-4 cụm cấu hình); C mô tả intent + khung prompt `v2`
  (tiêu chí: intent chỉ tồn tại khi đổi hành vi; mô tả rút từ nội dung nguồn; câu ranh giới cho cặp dễ nhầm; registry
  là nguồn định nghĩa duy nhất); D so model. Production giữ `v1`/`v1`/`r0` tới khi Toma chốt từng bản.
- A1 `evals/run_retrieval_eval.py`: `--repeat N` (trung bình các lần, **ổn định**, biên "đúng cả ba" giữa các lần),
  `--analysis-model`, `--mode routing` (retriever giả, không tìm), `--split dev|test|all`, bảng nhầm intent, định tuyến
  theo tag, độ trễ p50/p95 + đếm lỗi bước phân tích (không làm dừng eval), `expected_domain` dạng danh sách (một trong
  các domain). Sửa: coverage `technical_docs` chỉ thêm cho model có chunk domain đó (trước thêm nhầm 10S, 10i, 6AH, 6AV,
  F10T). **Chấm chặt hơn:** route `retrieve` mà execution không phát lệnh tìm (sub-query bị
  `planner.held_sub_query_ids` giữ lại) = route sai, ghi "không tìm" → số "route đúng" không so trực tiếp được với các
  báo cáo trước mục này.
- A2 nháp `evals/retrieval_cases/routing_intent.yaml`: 120 câu chỉ chấm định tuyến, 10 nhóm (9 cặp dễ nhầm `cap:…` +
  đối chứng), 72 `dev` / 48 `test`. **Chờ Toma duyệt** (nên thêm câu `test` theo cách hỏi thật).
- Mốc `v1`/`v1`/`r0`, gpt-4.1-mini, 3 lần:
  - 40 câu (`20261114-154614-baseline-v1-r0-diverse40`): đúng cả ba web1 0,867 / web2 0,867; ổn định 0,925 / 0,95; biên
    0,85–0,90 → **nhiễu 2,5–5 điểm %**. Nhầm: D21, D30 → `lookup.product_info` (11/12 lần), D06 → troubleshoot (6/6).
    Không ổn định: D21, D26, D32, D12. Tìm kiếm web2 cộng điểm 0,003: recall@5 0,853 / MRR 0,798. Độ trễ p50 1,4 s,
    p95 1,9 s, 0 lỗi.
  - 120 câu nháp (`20261114-155459-draft-v1-r0-routing120`): đúng cả ba 0,936 / 0,942; ổn định 0,975 / 0,983. Nhóm yếu:
    **`cap:phu_kien` 0,292 / 0,708** — tên board/phụ kiện ("08_RLTR", "RBT-01", cả "Driver servo QS") bị coi là model
    lạ → `unknown_product_model` → không tra cứu (R107, R108, R110, R112–R114): lỗi D26 là **có hệ thống**, không hiếm.
    Còn lại: R008 "công thức tính số xung/mm", R022 "chân X40 là tín hiệu gì", R004 "tham so #12100 la gi" →
    `lookup.product_info`; R104 "phụ kiện" → `lookup.company_info` (2/3 lần). 6 cặp đạt 1,0 ở web1 (lắp đặt↔cấu hình,
    vận hành↔sự cố, công ty↔chuyển người…) → lỗi tập trung ở câu có mã/"là gì" và tên phụ kiện.
- A3 (chưa áp dụng, chờ Toma): D01 chấp nhận thêm chunk catalog C0000 + `expected_domain` cả hai; K09 chấp nhận cả
  `lookup.product_info` và `lookup.product_catalog`; Q12, D39 giữ nguyên.
- Test: `tests/chatbot/test_retrieval_v2.py` thêm 2 test (lặp, ổn định, nhầm intent, split, provider đo giờ, retriever
  giả). `tests` 1097 passed, 14 skipped.

## 2026-11-14 · Gắn phiên bản cho prompt phân tích và mô tả intent (bản hiện tại = v1) · loại: thay đổi

- Lý do (Toma): cần so sánh bản prompt/mô tả intent nào chọn intent tốt hơn (R-1). Lịch sử git: khung prompt đã sửa 3
  lần (pending 10-21; `language`/`model_dependency`/`active_model` 10-29; lọc catalog 11-02), **chưa lần nào nhắm vào
  chọn intent**; mô tả intent (`desc`) vẫn là bản đầu 2026-10-17. Trước đây không có nhãn phiên bản.
- `analysis/prompt/prompt_builder.py`: `PROMPT_VERSION = "v1"` (khung = các khối quy tắc gồm `<intent_rules>` + ví dụ
  mẫu), `_FRAMES`, `build_analysis_prompt(n_examples, version=, intent_desc_version=)`, `analysis_prompt_info()` (phiên
  bản + `n_examples` + sha256 12 ký tự của prompt gửi LLM). `extraction/registry.py`: `INTENT_DESC_VERSION = "v1"`,
  `INTENT_DESC_VARIANTS` (bản thử nghiệm, chỉ ghi intent đổi), `intent_descriptions(version)`.
  `QueryAnalyzer`/`AnalysisStage` nhận hai tham số phiên bản (None = production), `analyzer.prompt_info`, log lúc khởi tạo.
- Không đổi hành vi: prompt sinh ra giống từng byte bản đã commit (so với `git show HEAD`, n_examples None/4/5).
- `evals/run_retrieval_eval.py`: `--prompt-version`, `--intent-desc-version`; báo cáo + `results.json`
  (`meta.analysis_prompt`) ghi nhãn. Kiểm: `data/retrieval_eval/20261114-151457-prompt-v1-check` (K01, K09) → "khung
  `v1`, mô tả intent `v1`, n_examples=4, sha256 `8e431a735a4c`", analysis=gpt-4.1-mini.
- Test mới `tests/chatbot/test_analysis_prompt_version.py` (5): ghim dấu nội dung từng phiên bản (sửa tại chỗ mà không
  tăng phiên bản → đỏ), bản thử nghiệm chỉ đè intent liệt kê, phiên bản lạ bị từ chối. `tests` 1095 passed, 14 skipped.
- Còn mở: (1) công cụ eval thêm coverage `technical_docs` cho mọi model có chunk trong `doc_chunks_v2` kể cả model chỉ
  có chunk catalog (10S, 10i, 6AH, 6AV, F10T) — chưa ảnh hưởng bộ câu hiện tại, cần lọc theo domain trước khi thêm câu
  hướng dẫn cho các model đó; (2) trace production chưa ghi phiên bản prompt (mới có log); (3) đề xuất tiêu chí xác
  định intent + cách đo (chạy lặp, so model) đã gửi Toma, chờ quyết định trước khi soạn `v2`.

## 2026-11-14 · Nạp catalog 7 bộ điều khiển + eval catalog 20 câu, hồi quy 14/40 câu · loại: triển khai, phân tích

- Toma đồng ý nạp: `load_ingest_run --apply` 37 dòng `product_catalog` (`qs_product_catalogue` / `2026-11-14`, draft,
  có embedding) vào `doc_chunks_v2`.
- Bộ câu mới `evals/retrieval_cases/catalog_f54_astro.yaml` (K01–K20; thông số, so sánh, "model nào có RTCP /
  Mechatrolink", giá trị đã chốt C-xx, model mới 10S/10i, không dấu, tiếng Anh). Kết quả
  `data/retrieval_eval/20261114-142557-catalog`: định tuyến đúng cả ba 0,95 (K09 "trọn bộ hệ thống của F54" →
  `lookup.product_catalog`, vẫn đúng domain); tìm kiếm web2 recall@5 **1,0** / MRR **0,839**, web1 0,95 / 0,804, core
  0,9 / 0,747. Hạng thấp: K19 "Số hệ tọa độ chương trình tối đa" (4–9), K10 "quản lý tuổi thọ dao" (4–5) — câu tiếng
  Việt, chunk bảng chọn chỉ có nhãn tiếng Anh như in ("Max.Number Of Program Coordinate", "Tool-life management") →
  ứng viên đo `--vi-keywords` / làm giàu.
- Hồi quy (cùng code, có catalog): bộ 40 câu `20261114-143132-diverse40-catalog` web2 cộng điểm 0,003: 0,853 → 0,824 do
  D26 (hạng 1 → không tìm) — chạy lại D26 riêng (`…-d26-recheck`): hạng 1 → **dao động LLM**, không do catalog. Bộ 14
  câu `…-sample14-catalog`: không đổi (Q13 3 → 2). D02, D13, D15 (tư vấn/so sánh) nay có dữ liệu catalog thật.
- R-1 xác nhận trên dữ liệu thật: D21 (#12100), D30 (không dấu) vẫn bị xếp `lookup.product_info` → giờ **nhận chunk catalog
  (sai)** thay vì rỗng → fallback "khi rỗng" không cứu; cần luật/fallback theo kế hoạch R-1.
- Quan sát mới (chờ kiểm): lần D26 lỗi, bước phân tích đưa "08_RLTR" vào `unresolved_mentions` → hỏi lại
  `unknown_product_model` và **không tra cứu** dù đã có F54 (clarification không chặn nhưng không có lệnh tìm) — ghi để
  kiểm ở R-1.

## 2026-11-14 · Registry: thêm model 10S, 10i (catalog QS) · loại: thay đổi

- `extraction/registry.py`: `product_models` + `10S`, `10i` (ASTRO 10S, ASTRO 10i trong catalog QS; Toma 2026-11-14).
  Tên chuẩn model đang được CRM chuẩn hóa → tạm: alias "Astro 10S" → 10S, "Astro 10i" → 10i; `display_names` "Astro
  10S", "Astro 10i". `ambiguous_aliases`: bỏ "10i", "Astro 10i" (trước trỏ 10iV/10iVE); "Astro 10" và "Astro" thêm 10S,
  10i. `capabilities`: 10S pulse_train+ethercat, 10i pulse_train+ethercat+mechatrolink (bảng chọn catalog trang 6–7).
  `coverage.product_catalog` + 10S, 10i (giữ 10iV theo Toma).
- Ảnh hưởng hành vi: khách gõ "10i"/"Astro 10i" → model 10i, không hỏi lại giữa 10iV/10iVE; tìm theo tiêu chí trả thêm
  10S/10i ("EtherCAT" 9 → 11 model; "EtherCAT, không Mechatrolink" 3 → 4 model → `ask_selection` thay `lookup_each`);
  báo cáo CRM (`reporting/datasets/tickets.py`) nhận product_name "10S"/"10i" là model hợp lệ. Prompt phân tích và schema
  strict lấy danh sách model từ registry (tự cập nhật).
- Đồng bộ `doc_ingest/profiles/registry_snapshot.json`. Test cập nhật: `test_product_catalog.py`,
  `test_catalog_lookup_tool.py`, `test_crm_catalog_flow.py` (kịch bản 3 model dùng fixture tạm gán 10S có Mechatrolink),
  `test_report_validate.py` (alias mơ hồ dùng "Astro 10"). `tests\chatbot` 597 passed.
- Catalog: 37 chunk `product_catalog` (7 bộ điều khiển) đã sinh, chưa nạp (doc-ingest LOG cùng ngày).

## 2026-11-14 · Chốt scope cộng điểm 0,003 (R-2) · loại: quyết định

- Toma chốt **scope cộng điểm, mức 0,003** (vùng tốt đã dò 0,003–0,005), thay lọc cứng. Căn cứ:
  - Dò mức (mục 2026-11-13 dưới), web2 trung bình 3 bộ: lọc 0,807 / 0,736 → 0,003: **0,856 / 0,803**; bộ 8 câu scope
    MRR 1,0 (lọc 0,938); từ 0,007 mất 1 câu ở bộ 40 câu.
  - Eval 40 câu đa dạng (`20261113-180934-diverse40`): định tuyến đúng cả ba 0,875 (sai D21, D30 → product_info;
    D06 → troubleshoot; D01/D39 nhãn mơ hồ). Tìm kiếm web2 lọc 0,735 / 0,673 → cộng điểm 0,003 **0,853 / 0,798**;
    cứu D04, D06, D33 (hạng 1), D09 (4), D12, D22. Khách hàng recall@5 0,667 → 0,867; nhân viên 0,789 → 0,842.
- Đánh đổi đã biết: khi intent đúng (core), lọc vẫn tốt hơn ở S8 (1,0 vs 0,887); định tuyến LLM dao động giữa các lần
  chạy (lọc 40 câu 0,735 rồi 0,706) → đo lại khi bộ định tuyến chuẩn hơn (R-1).
- Chưa đổi code: `MatchV2Options` vẫn mặc định `filter`; đổi mặc định sang `boost` 0,003 (và biến thể `scope_filter`
  trong eval) làm cùng kế hoạch R-1; Settings cho website khi chuyển sang v2 (bước 6).
- Tiếp: R-1 — trước tiên rà soát độ phủ intent/trường trích xuất ↔ chunk hiện có (Toma yêu cầu), rồi mới sửa luật
  code (có phiên bản), fallback khi kết quả yếu, mô tả intent.

## 2026-11-13 · Dò mức điểm cộng scope (0,001–0,01) trên 3 bộ câu · loại: phân tích

- Eval thêm `--scope-sweep` (biến thể: lọc, bỏ qua scope, cộng điểm 0,001/0,002/0,003/0,005/0,007/0,01). Chạy 14 câu,
  8 câu scope, 40 câu: `data/retrieval_eval/20261113-182431-sweep_sample_f54_f86`, `…182602-sweep_scope_f54`,
  `…183217-sweep_diverse_40`.
- Web2 (recall@5 / MRR; trung bình 3 bộ): lọc 0,807 / 0,736; bỏ scope 0,856 / 0,751; 0,001 0,856 / 0,783; 0,002
  0,856 / 0,776; **0,003 và 0,005: 0,856 / 0,803** (cao nhất); 0,007 và 0,01: 0,846 / 0,803 (mất 1 câu ở bộ 40 câu).
  Bộ 8 câu scope: 0,001–0,002 MRR 0,917, từ 0,003 trở lên 1,0. → vùng tốt **0,003–0,005**.
- Core (giả lập intent đúng): bộ 8 câu scope lọc 1,0 / 1,0, mọi mức cộng điểm 0,875 / 0,887 (S8: chunk lỗi chỉ phân
  biệt được bằng scope; cộng điểm không đủ kéo lên) → khi intent đúng, lọc vẫn tốt hơn; khi intent sai (thực tế web),
  cộng điểm tốt hơn.
- Lưu ý dao động: web2 lọc trên 40 câu lần này 0,706 (lần trước 0,735) — định tuyến LLM khác nhau giữa các lần chạy.

## 2026-11-13 · Eval 40 câu đa dạng (khách hàng + nhân viên): định tuyến chưa chuẩn → lọc scope cứng làm trượt · loại: phân tích

- Bộ câu `evals/retrieval_cases/diverse_40.yaml` (Claude soạn theo yêu cầu Toma, chờ duyệt): D01–D20 khách hàng
  (web), D21–D40 nhân viên tra tài liệu hỗ trợ khách (cấu hình, tư vấn, lỗi). Gồm câu không dấu, tiếng Anh, có mã
  (#12100, M1950, Y41, CN9), không nêu model, F86, so sánh, tư vấn sản phẩm, giá/bảo hành, chào hỏi. Chunk đúng xác
  định theo số mục trên `eval-m`; 7 câu chỉ chấm định tuyến. Eval mở rộng: câu không có chunk đúng chỉ chấm định tuyến;
  `expected_route`, `expected_domain` riêng từng câu. Kết quả `data/retrieval_eval/20261113-180934-diverse40`.
- **Định tuyến** (2 lượt như nhau): intent 0,925 · route 1,0 · domain 0,9 · đúng cả ba 0,875. Sai: D21 "tham số #12100
  là gì" và D30 (không dấu, tốc độ G00) → `lookup.product_info` (R-1: câu có mã/câu cấu hình không dấu bị xếp tư vấn
  sản phẩm); D01 (điện áp nguồn) → product_info (nhãn chấp nhận 2 intent nhưng domain kỳ vọng tài liệu kỹ thuật — cần
  Toma xem); D39 (board I/O link) → `lookup.product_catalog` (nhãn mơ hồ); D06 ("mất điện, chạy tiếp chương trình")
  → `troubleshoot.error` thay vì `guide.operation`. Đúng: 3 câu không nêu model hỏi lại (lượt 1), tư vấn/so sánh →
  catalog, giá/bảo hành → handoff, chào hỏi → chitchat.
- **Tìm kiếm**:

| Biến thể | web2 recall@5 | web2 MRR | web1 recall@5 | core recall@5 / MRR |
|---|---|---|---|---|
| lọc scope (base) | 0,735 | 0,673 | 0,735 | 0,971 / 0,88 |
| bỏ qua scope | **0,853** | **0,81** | 0,794 | 0,971 / 0,88 |
| cộng điểm 0,003 | **0,853** | 0,798 | 0,794 | 0,971 / 0,88 |
| cộng điểm 0,01 | 0,824 | 0,797 | 0,765 | — |
| nhánh mã (core) | — | — | — | 0,971 / **0,911** |

  - Lọc cứng trượt khi **intent sai hoặc scope của intent hẹp**: `troubleshoot.error` → chỉ scope `maintenance` (F54
    mới 2 lá có) → D04 (đấu nút START), D06 (chạy tiếp sau mất điện), D33 (màn hình lịch sử lỗi, nhãn `operation`)
    không tìm thấy; fallback chỉ chạy khi rỗng nên không cứu. D09 (wifi xếp `guide.installation`) hạng 11 → bỏ scope 1.
    Cộng điểm 0,003 cứu D04, D06, D33 (hạng 1), D09 (4), D12, D22.
  - Gộp với bộ 8 câu scope (I-46): cộng điểm 0,003 = 1,0 / 1,0 (lọc 1,0 / 0,938; bỏ qua 1,0 / 0,833) → **cộng điểm
    0,003 cân bằng tốt nhất** giữa hai bộ (giữ được phân biệt khi intent đúng, không mất câu khi intent sai). Chờ Toma.
  - Theo người hỏi (web2 lọc → cộng điểm 0,003): khách hàng recall@5 0,667 → 0,867; nhân viên 0,789 → 0,842.
  - Nhánh mã lần đầu có tác dụng (core MRR 0,88 → 0,911: D22 2→1, D35 2→1, D21 10→8) nhưng chunk chỉ khớp mã vẫn thua
    chunk khớp cả vector + FTS (D21 hạng 8) → trọng số mã cần > 1 nếu bật (đo sau).
  - D08 (chỉnh ngày giờ): lượt 1 hạng 1, lượt 2 hạng 12 cùng intent — câu hỏi do bước phân tích viết lại khác nhau giữa
    hai lượt (ngữ cảnh hội thoại) → kéo về các thủ tục "cài tham số" chung (dao động viết lại câu, ghi để đo lặp).
- Từ `backend/`: `pytest tests` → 1077 passed, 14 skipped.

## 2026-11-13 · Trạng thái phương án scope sau I-46 · loại: quyết định

- (1) **Duyệt**: giữ I-46 (scope theo nội dung, `eval-m` đã nạp); `CP-I46` giữ để đối chiếu.
- (2) **Chưa chốt** lọc cứng hay cộng điểm: bộ trích xuất/điều phối (bước phân tích) chưa chắc chính xác hoàn toàn →
  cần đo thêm với bộ câu hỏi đa dạng (khách hàng + nhân viên tra cứu để hỗ trợ khách: hướng dẫn cấu hình, tư vấn sản
  phẩm, khắc phục lỗi). Production dự kiến vẫn `filter` cho tới khi chốt.
- (3) Siết luật `maintenance` (B0175): chưa làm, chờ sau khi đo bộ câu hỏi đa dạng.
- Tiếp: Claude soạn 40 câu đa dạng → chạy eval → đánh giá.

## 2026-11-13 · I-46 nạp lại + đo: scope theo nội dung đạt; lọc cứng có lợi khi nhãn đúng · loại: triển khai

- Toma duyệt bảng scope (`eval-m`); nạp lại `doc_chunks_v2` bằng loader: F54 thay 296/296 (`--embed-parents`), F86
  thay 23/23; đủ embedding, 150/150 `parent_id`. Checkpoint khôi phục: `data/checkpoints/CP-I46/` (nạp lại `eval-l`).
- Đo (`--label i46`): `data/retrieval_eval/20261113-175122-i46` (14 câu), `20261113-175232-i46_scope` (8 câu scope).
  So với mốc trước I-46 (`20261113-172639`, `20261113-173701-scope_test`):

| Bộ câu · biến thể (web2) | recall@5 trước → sau | MRR trước → sau |
|---|---|---|
| 14 câu · lọc scope (base) | 0,643 → **0,714** | 0,521 → **0,600** |
| 8 câu scope · lọc scope | 0,75 → **1,0** | 0,757 → **0,938** |
| 8 câu scope · bỏ qua scope | 1,0 → 1,0 | 0,833 → 0,833 |
| 8 câu scope · cộng điểm 0,003 | 1,0 → 1,0 | 0,817 → **1,0** |

  - 14 câu web2: Q2 không tìm thấy → hạng 2; Q5 3 → 1; không câu nào trong top 5 bị tụt; Q10 8 → 14 (vẫn ngoài ngữ
    cảnh cả trước và sau — gốc là thuật ngữ "đo dao"; chunk soft limit/so dao vừa có `configuration` chen lên).
  - 8 câu scope, core (giả lập phân tích chọn đúng intent): lọc 1,0 / 1,0; bỏ qua scope 0,875 / 0,761 (S8 hạng 11);
    cộng điểm 0,875 / 0,887 (S8 hạng 10). Web2: lọc S8 hạng 2 vì **B0175 (quy trình M100) được gán thêm
    `maintenance`** (luật "reports an error" — điểm Claude đã nêu cần xem) và đứng trên chunk lỗi B0177.
- Kết luận: I-46 **đạt** (không quay lại CP-I46). Khi nhãn đúng, **lọc scope có lợi rõ** so với bỏ qua scope (S3, S7,
  S8); cộng điểm 0,003 ngang lọc ở web, kém lọc ở core. Đề xuất: giữ `filter`; siết luật `maintenance` (bỏ "reports
  an error" đứng riêng, chỉ giữ "the cause is/of", troubleshoot + loại `alarm`) để B0175 không thành chunk bảo trì.

## 2026-11-13 · THỬ NGHIỆM: scope có giúp chọn đúng phần không (I-46/R-2) · loại: thử nghiệm

Bản kiểm thử (Toma yêu cầu) để xác định scope có giúp xác định rõ hơn và cải thiện chất lượng không. Không sửa luật
chunking, không ghi DB; nhãn scope trong `doc_chunks_v2` giữ nguyên (gán theo phần tài liệu).

- Thống kê nhãn (script thử nghiệm, luật từ khóa thô theo tiêu đề mục + nội dung; chỉ là chỉ báo):
  `data/retrieval_eval/scope_test/scope_audit_f54.md` — 138/243 lá lệch; thiếu `configuration` 85 (hiện 34, theo nội
  dung ≈ 119), thiếu `operation` 47 (một phần là nhiễu: thủ tục cài tham số có "press", "screen"), thiếu `maintenance`
  21, thừa `installation` 55.
- Bộ câu thử `evals/retrieval_cases/scope_f54.yaml` (8 câu, cùng chủ đề khác loại công việc; chunk đúng + intent do
  Claude gán, chờ Toma duyệt): về home — S1 đấu cảm biến (installation), S2 cài tốc độ, S3 cài kiểu DOG/INDEX
  (configuration), S4 chạy Auto home (operation); bộ so dao — S5 đấu dây (installation), S6 cài tọa độ
  (configuration), S7 quy trình M100 (operation), S8 lỗi (maintenance). Eval: câu mang `scopes` đúng của nó (core lọc
  theo scope đó = giả lập phân tích chọn đúng intent); biến thể `scope_none` (bỏ qua scope), `scope_boost0.003/0.01`;
  báo cáo ghi scope hiện tại của chunk mong đợi; `--label` cho thư mục kết quả.
- Kết quả `data/retrieval_eval/20261113-173701-scope_test`: định tuyến 8/8 đúng. Tìm kiếm:
  - **Không cần scope** (câu tự phân biệt bằng từ ngữ): S1, S2, S4, S5, S6 hạng 1 ở mọi biến thể — lọc không hại.
  - **Scope có ích khi nhãn đúng**: S8 (chunk lỗi có `maintenance`) — lọc: hạng 1; bỏ scope: hạng 11 (core; các chunk
    "alarm signal wiring", "maintenance screen" chen lên).
  - **Scope có hại khi nhãn sai**: S7 — chunk M100 B0175 chỉ có `installation` → lọc `operation` **không tìm thấy**;
    bỏ scope: hạng 2–3. S3 — chunk mô tả kiểu home B0143/B0146/B0147 chỉ `installation` → lọc `configuration`: hạng
    15 (bảng tham số chiếm top); bỏ scope: hạng 2 nhưng hạng 1 là "3.1 Auto home" (chunk vận hành) — tức không scope
    thì lẫn sang phần vận hành.
  - Tổng (core): lọc recall@5 0,75 · MRR 0,758; bỏ scope 0,875 · 0,761; cộng điểm 0,003: 0,875 · 0,742. Web2: lọc
    0,75 · 0,757; bỏ scope 1,0 · 0,833; cộng điểm 0,003: 1,0 · 0,817.
- Kết luận thử nghiệm: scope **có giá trị phân biệt** (S8; S3 không scope lẫn sang Auto home) nhưng chỉ khi nhãn đúng;
  với nhãn hiện tại lọc cứng làm mất câu (S3, S7) → hướng đã duyệt đúng: sửa I-46 (gán scope theo nội dung, nhiều scope
  khi đúng) rồi đo lại `filter`/`boost`/`none` trên cả 14 câu + 8 câu scope trước khi chốt.

## 2026-11-13 · Bật làm sạch câu FTS; scope giữ lọc cứng; đo song song theo loại câu · loại: quyết định

- Toma: **bật làm sạch câu FTS** (`MatchV2Options.fts_clean` mặc định `True`) nhưng tiếp tục kiểm thử song song với
  câu hỏi đa dạng; **scope giữ `filter`** tới khi sửa I-46, rồi đo lại `filter`/`boost` với câu hỏi phân biệt theo
  scope mới chốt (hướng đã duyệt, chốt sau kiểm thử). Trọng số RRF giữ 1.
- Chỉ ảnh hưởng `DocChunkV2Repository` (eval); retriever của dịch vụ chat (web + agent CRM) vẫn bảng cũ — áp dụng khi
  chuyển sang v2.
- Eval: `base` = mặc định mới; biến thể `no_fts_clean` (đo song song R-4), `scope_boost0.003`/`0.01` (R-2); bỏ biến thể
  giảm trọng số FTS. Báo cáo thêm bảng **theo loại câu (tag)**: recall@5 / MRR cho core/web2 × có/không làm sạch,
  scope boost.
- Mốc `data/retrieval_eval/20261113-172639`: core base recall@1 0,786 · MRR 0,861 (không làm sạch: 0,429 · 0,643);
  web2 base recall@1 0,429 · recall@5 0,643 · MRR 0,521 (không làm sạch: 0,286 · 0,643 · 0,426); web2 scope boost
  recall@5 0,714 · MRR 0,59. Theo tag (core): làm sạch nâng MRR `tu_khoa` 0,312 → 0,762, `dau_day` 0,59 → 1,0,
  `loi_go` 0,25 → 1,0, `kich_thuoc` 0,5 → 1,0; không tag nào giảm. Lưu ý: `core:unaccent` kèm làm sạch thấp hơn base
  (MRR 0,79). Tag `tham_so` yếu ở mọi biến thể (Q5, Q10 — thuật ngữ). Bộ câu hỏi còn thiếu: câu tiếng Anh, so sánh,
  tên nút, phân biệt scope, câu không dấu (mới 1 câu).
- Test: `tests` → 1076 passed, 14 skipped.

## 2026-11-13 · R-4 (làm sạch câu FTS, trọng số RRF) và R-2 (scope cộng điểm): triển khai + đánh giá · loại: thay đổi

- SQL `doc_chunks_v2.sql`: `match_doc_chunks_v2` thêm `vector_weight`, `fts_weight`, `code_weight` (mặc định 1) và
  `p_scope_mode` (`filter` mặc định | `boost`) + `scope_boost` (mặc định 0) — mặc định = hành vi cũ. **Toma áp lại trên
  Supabase 2026-11-13** (DR-04); kiểm: còn một chữ ký v2 (23 tham số), `SET hnsw.*` giữ, dữ liệu 319 dòng.
- Code: `chatbot/retrieval/fts_query.py` (`clean_fts_query`: bỏ model đang lọc, từ chức năng VI/EN có và không dấu,
  cụm "bộ điều khiển", "hướng dẫn", "như thế nào"…; **giữ** "vào", "ra" (đầu vào/đầu ra), "không" (triệu chứng);
  câu sạch rỗng → câu gốc; chỉ nhánh FTS, embedding vẫn câu gốc); `MatchV2Options` thêm `fts_clean`, trọng số,
  `scope_mode`, `scope_boost` (mặc định tắt). Eval: chế độ web chạy bước phân tích **một lần** mỗi câu mỗi lượt rồi
  **phát lại** đúng các lệnh tìm với từng biến thể (so sánh không lẫn dao động LLM). Test `test_retrieval_v2.py` 7.
- Kết quả `data/retrieval_eval/20261113-171149` (14 câu):

| Biến thể | recall@1 | recall@5 | MRR | mong đợi @1 |
|---|---|---|---|---|
| core: base | 0,429 | 0,929 | 0,643 | 0,357 |
| **core: fts_clean** | **0,786** | 0,929 | **0,861** | **0,571** |
| core: fts_w0.5 | 0,571 | 0,857 | 0,691 | 0,357 |
| core: fts_clean+w0.5 | 0,643 | 0,857 | 0,756 | 0,357 |
| web2: base | 0,357 | 0,643 | 0,473 | 0,286 |
| web2: scope_boost (0,01 / 0,003 như nhau) | 0,357 | 0,714 | 0,494 | 0,214 |
| web2: fts_clean | 0,5 | 0,643 | 0,568 | 0,357 |
| **web2: r2+fts_clean** (boost 0,003 + làm sạch) | **0,571** | **0,714** | **0,637** | 0,357 |

- Đánh giá R-4: **làm sạch câu FTS** sửa đúng gốc — core không câu nào tụt, 5 câu lên hạng 1 (Q9 2→1, Q11 5→1, Q12
  2→1, Q13 4→1, Q14 2→1). **Giảm trọng số FTS có hại**: Q9 2→21 (chunk đúng chỉ FTS tìm ra), Q10 21→26 → không dùng
  (giữ trọng số 1).
- Đánh giá R-2: chế độ boost tìm lại được Q2 (không có → hạng 2–3), Q3 2→1, Q5 4→3, nhưng **Q10 8→23** (12 khi kèm
  làm sạch): bỏ lọc scope cho chunk tổng quan và chunk soft limit cùng chủ đề "giới hạn hành trình" vào ứng viên;
  Q11 4→5, Q13 1→2. Hai mức 0,01 và 0,003 cho cùng hạng chunk đúng trên 14 câu (đã kiểm hàm: điểm cộng có áp dụng).
  Bộ 14 câu chưa có câu phân biệt theo scope → chưa đủ để kết luận boost an toàn; gốc là gán scope (I-46).
- Định tuyến (chạy lại 2 lần): như lần trước (đúng cả ba 0,786); một lần chạy, web1 Q7 không nêu model lại đi
  `retrieve` (LLM coi câu là chung) thay vì hỏi lại — dao động của LLM, ghi để đo lặp sau này.
- Đề xuất (chờ Toma): bật `fts_clean` khi chuyển retriever sang v2; trọng số giữ 1; scope: giữ `filter` tới khi sửa
  I-46, đo lại `filter` và `boost` với câu hỏi phân biệt scope rồi mới quyết.

## 2026-11-13 · Eval 14 câu: nguồn gốc lỗi định tuyến và tìm kiếm · loại: phân tích

Chạy `evals/run_retrieval_eval.py --mode all` → `data/retrieval_eval/20261113-163914` (chỉ đọc DB; `doc_chunks_v2`:
F54 296 + F86 Installation 23, đều draft; không có chunk danh mục sản phẩm).

- **Định tuyến** (lượt 1 và lượt 2 như nhau): intent đúng 0,857 · route đúng 1,0 · domain đúng 0,786 · đúng cả ba
  0,786. Sai domain: Q8, Q9, Q12 → `lookup.product_info` → `product_catalog`.
- **Tìm kiếm**: core recall@1 0,429 · recall@5 0,929 · MRR 0,643 · mong đợi @1 0,357; web lượt 1 recall@5 0,214 (Q1–Q7
  hỏi lại model, đúng thiết kế); web lượt 2 recall@1 0,286 · recall@5 0,643 · MRR 0,426. Các biến thể (mã, bỏ dấu,
  tìm cả cha) vẫn không khác biệt.

Nguồn gốc lỗi (mỗi câu trượt/kém có ít nhất một):

| # | Nguyên nhân | Bằng chứng | Câu | Hướng khắc phục |
|---|---|---|---|---|
| R-1 | Ranh giới intent: câu cách làm/công thức/kích thước/chức năng cổng có model bị xếp `lookup.product_info` (tìm `product_catalog`, không fallback `technical_docs`) | intent product_info ở cả 2 lượt | Q8, Q9, Q12 | Luật code: câu có mã (CN10, #…) hoặc hỏi cách làm/công thức → tìm cả `technical_docs`; fallback `technical_docs` cho product_info; chỉnh mô tả intent ("cổng", "nguyên lý", "kích thước") |
| R-2 / I-46 | Scope là bộ lọc cứng; chunk cài tham số 2.6.4.x chỉ có scope `installation` | `guide.configuration` lọc `configuration` → Q2 không có chunk đúng trong ứng viên; Q5 hạng 4 vì bảng 5.1/5.2 (có `configuration`) chiếm top | Q2, Q5 | Tra cứu: scope là cộng điểm hoặc tìm lại không lọc scope khi ít kết quả; chunking: gắn scope theo nội dung |
| **R-4 (mới)** | Trộn RRF bằng trọng số ngang nhau + FTS dạng OR với từ phổ biến ("bộ điều khiển", "F54", "cách", "đấu") → chunk tổng quan có mặt ở cả hai nhánh (B0000 1.1 Overview, B0001, B0004/B0005 2.1 I/O ports, B0009 2.3 bảng input) thắng chunk đúng chỉ mạnh ở vector | Q11: chunk mong đợi vector hạng 3–4 (0,674, cao hơn mọi chunk sai trong top 5) nhưng không khớp FTS → hạng trộn 13; Q12, Q13, Q14 hạng 1 là chunk tổng quan | Q11, Q12, Q13, Q14 | Đo: trọng số vector/FTS trong RRF, bỏ tên model và từ phổ biến khỏi câu FTS (model đã là bộ lọc), ngưỡng điểm FTS tối thiểu |
| D | Thuật ngữ/làm giàu: người dùng gọi khác tài liệu | Q10 "đo dao" ≠ "bộ so dao" (hạng 21); Q9 "tỷ số truyền điện tử" (đã thêm bảng thuật ngữ, chưa làm giàu lại); Q5 "lần thứ hai" ≠ "2nd"; Q13 lỗi gõ "tính hiệu" | Q5, Q9, Q10, Q13 | Bảng thuật ngữ + prompt v5 + làm giàu lại; thêm cách gọi đồng nghĩa ("đo dao") |
| T | Chunk "mỏng" (chỉ tiêu đề + caption hình): ít chữ cho FTS, tóm tắt VI dễ thiếu từ người dùng gõ | B0082/B0083 sơ đồ servo (Q11) | Q11 | Mô tả ảnh (hướng C, vision) đưa vào `embed_text` — đo ở Bước 4 |
| E | Môi trường đo: v2 chưa có chunk danh mục sản phẩm | Định tuyến sang catalog → 0 ứng viên | Q8, Q9, Q12 | Chỉ ảnh hưởng đo; xử lý khi có chunk danh mục thật |

## 2026-11-13 · Bộ câu hỏi đánh giá thêm Q11–Q14 (14 câu) · loại: thay đổi

- Toma bổ sung: Q11 "Hướng dẫn đấu nối Servo trong bộ điều khiển F54" (mong đợi các sơ đồ 2.6: B0080–B0083), Q12
  "Kích thước bản vẽ lắp của bộ điều khiển F54" (B0002, scope `operation`; intent chấp nhận `guide.installation` hoặc
  `lookup.product_info` — nhưng product_info tìm `product_catalog`, nên câu này kiểm ranh giới intent), Q13 "Cách đấu
  tính hiệu so dao…" (giữ lỗi gõ "tính hiệu"; mọi sơ đồ bộ so dao 2.3.3.x), Q14 "Cách đấu cảm biến về home…" (sơ đồ
  2.3.2.x). Chunk đúng và intent do Claude gán theo `f54/eval-l`. Chưa chạy.

## 2026-11-13 · Xóa bản chép chunk viết tay khỏi v2; duyệt nhãn intent và hướng tối ưu bộ định tuyến · loại: quyết định

- Toma: xóa 3 chunk viết tay đã chép sang v2 (chỉ bản chép; bảng cũ `doc_chunks` giữ nguyên vì retriever của dịch vụ
  chat còn đọc). Đã chạy `load_ingest_run --delete --doc-id <id> --doc-version v1-manual` cho 2 tài liệu: xóa 1 + 2
  dòng; `doc_chunks_v2` còn 319 dòng (F54 296, F86 Installation 23), bảng cũ vẫn 3 dòng.
- Toma duyệt nhãn `expected_intent` của 10 câu mẫu và hướng tối ưu bộ định tuyến (R-1 ranh giới intent, R-2 scope
  lọc cứng, R-3 coverage viết cứng). Bộ định tuyến là bản thiết kế đầu, chưa kiểm thử/tối ưu; 10 câu mới là điểm
  khởi đầu — tối ưu **dần dần** theo câu hỏi đa dạng thực tế của nhân viên và khách hàng (bộ câu hỏi lớn dần, mỗi
  thay đổi đo trước/sau).
- Hệ quả đo: không còn dòng `product_catalog`/`company_info` trong v2 → định tuyến sang danh mục sản phẩm sẽ không có
  dữ liệu để tìm cho tới khi có chunk danh mục thật.

## 2026-11-13 · Eval tách định tuyến / tìm kiếm + lượt 2; chép 3 chunk viết tay sang v2 · loại: thay đổi

- Nguồn lỗi chế độ website (lần chạy trước): (A) eval chỉ giả lập lượt đầu — câu không nêu model bị hỏi lại model
  (đúng thiết kế `model_policy: required`); (B) định tuyến: mô tả intent `lookup.product_info` ("cổng/giao tiếp",
  "nguyên lý") chồng `guide.installation`/`guide.configuration`, intent này không có fallback sang `technical_docs`;
  (C) v2 chưa có dòng `product_catalog`; registry `coverage` viết cứng chỉ F86; (D) chất lượng tìm (thuật ngữ).
- Sửa eval: `evals/run_retrieval_eval.py` thêm chế độ `website_ctx` (người dùng đã nêu model ở lượt trước:
  `active_model` + 2 tin nhắn); chấm định tuyến (intent theo `expected_intent` của câu — nhãn Claude đề xuất, chờ Toma
  duyệt; route mong đợi `clarify` khi câu cần model mà chưa có, `retrieve` khi đã có; domain `technical_docs`).
  Test `test_retrieval_v2.py` 4 → 5.
- Loader thêm `--copy-v1`: chép chunk viết tay của `doc_chunks` sang v2 (`source=manual`, `doc_version=v1-manual`,
  giữ embedding, khóa `<doc_id>:M<index>`, chạy lại không trùng). **Đã chạy (Toma đồng ý)**: 3 dòng (F86 spec
  `product_catalog`, giới thiệu công ty `company_info`); lần hai chép 0. Lưu ý: `doc_id f86_installation_2024-04-25` giờ
  có 2 phiên bản trong v2 → xóa phải kèm `--doc-version`.
- Kết quả `data/retrieval_eval/20261113-161427`:
  - **Định tuyến** (`website` và `website_ctx` như nhau): intent đúng 0,8 · route đúng 1,0 · domain đúng 0,8. Sai: Q8
    ("Cổng CN10 … dùng để làm gì?"), Q9 ("công thức tính tỷ số truyền điện tử") → `lookup.product_info` →
    `product_catalog`. Lượt đầu Q1–Q7 hỏi lại model đúng như mong đợi.
  - **Tìm kiếm**: core như lần trước (recall@5 0,9); `website_ctx` recall@1 0,4 · recall@5 0,6 · MRR 0,487 · trong
    ngữ cảnh 0,6. Ngoài Q8/Q9 (định tuyến) và Q10 (hạng 8): **Q2 định tuyến đúng mà không tìm thấy** — intent
    `guide.configuration` lọc scope `configuration`, chunk 2.6.4.7 chỉ có scope `installation` (F54: 34/243 lá có
    `configuration`; mục cài tham số 2.6.4.x phần lớn chỉ `installation`). Nguyên nhân thứ năm: **(E) scope là bộ lọc
    cứng mà gán scope ở chunking chưa khớp cách router chia intent**.
- Từ `backend/`: `.\venv\Scripts\python.exe -m pytest tests` → 1074 passed, 14 skipped.

## 2026-11-13 · Công cụ đánh giá tra cứu + chạy 10 câu mẫu trên `doc_chunks_v2` · loại: thay đổi

- Code mới: `chatbot/repositories/doc_chunk_v2_repository.py` (`DocChunkV2Repository` + `MatchV2Options`, cùng giao
  diện với `DocChunkRepository`; mặc định = hành vi production dự kiến: chỉ approved, không tìm cha); `chatbot/
  retrieval/codes.py` (`extract_codes`, cùng luật chuẩn hóa với adapter doc-ingest); `ChunkMatch` thêm trường tùy
  chọn `chunk_key`, `chunk_role`, `chunk_type`, `code_score`, hạng từng nhánh. Retriever của dịch vụ chat **chưa đổi**
  (vẫn bảng cũ).
- `evals/run_retrieval_eval.py`: chế độ `core` (bộ lọc cố định, `Retriever` thật, biến thể base/codes/unaccent/
  codes+unaccent/parents) và `website` (`RetrievalPipeline` thật; coverage technical_docs của model đã nạp được thêm
  **trong bộ nhớ tiến trình**). Chỉ đọc DB; `p_approved_only = false`. Bộ câu hỏi `evals/retrieval_cases/
  sample_f54_f86.yaml` (Toma duyệt Q1–Q8, đổi Q2 sang bước vít me, thêm Q9–Q10). Kết quả `data/retrieval_eval/`
  (gitignore). Test `tests/chatbot/test_retrieval_v2.py` (4).
- Kết quả `data/retrieval_eval/20261113-155833`: **core** base recall@1 0,6 · recall@5 0,9 · MRR 0,755 · mong đợi @1
  0,5 · trong ngữ cảnh 0,9; biến thể không khác biệt đáng kể (chỉ Q8 có mã và đã hạng 1; bỏ dấu làm Q9 2→3; tìm cả cha
  không đổi) → 10 câu chưa đủ để quyết các điểm "Đ". Trượt: **Q10** "tham số giới hạn hành trình đo dao tự động" hạng
  21 (chunk soft limit chiếm top; "đo dao" ≠ "bộ so dao"); Q9 "tỷ số truyền điện tử" chunk mong đợi hạng 5, vector
  0,436 (tóm tắt VI viết "tỉ số bánh răng điện tử"); Q5 chunk tham số Homing Feedrate **1st** hạng 1 ("lần thứ hai" ≠
  "2nd"); Q3 hạng 1 là B0096 "2.6.4.3 Software limit" (có thể cũng đúng → Toma xem lại nhãn).
- **website**: recall 0 — Q1–Q7 không nêu model → analysis `route=clarify` (hỏi lại model; đúng thiết kế
  `model_policy`), chưa tới bước tìm; Q8, Q9 bị xếp intent `lookup.product_info` → tìm `product_catalog`, không tìm
  tài liệu kỹ thuật; Q10 `guide.configuration` → hạng 8, ngoài top 6.
- Từ `backend/`: `.\venv\Scripts\python.exe -m pytest tests` → 1072 passed, 14 skipped.

## 2026-11-13 · Nạp F54 + F86 Installation vào `doc_chunks_v2` (Cổng 2) · loại: triển khai

- Toma đồng ý nạp. `load_ingest_run --apply --embed-parents` cho `f54/eval-l` (296 dòng: 150 con, 53 cha, 93 độc lập;
  embed cả cha để đo biến thể "tìm cả cha") và `--apply` cho `f86_italliation/eval-l` (23 độc lập). Tất cả `draft`.
  Embedding `text-embedding-3-small` ≈ 0,0022 USD.
- Kiểm (`inspect_doc_chunks.py --table doc_chunks_v2`): mọi dòng có embedding; 150/150 con có `parent_id`; 0 liên kết
  cha hỏng; 177 + 11 dòng có `codes`; bảng 8 MB. Bảng `doc_chunks` cũ không đổi. Rollback: `load_ingest_run --delete
  --doc-id <doc_id>`.
- Thử tìm (chỉ đọc, `p_approved_only => false`, model F54; ví dụ lẻ, chưa phải đo): "Cách đấu dây báo lỗi servo loại
  PNP?" → B0040 hạng 1 (vector 0,686); "Tham số #12010 dùng để làm gì?" với `p_codes = {#12010}` → B0111 (chunk có
  "#12010 = 1") lên hạng 1 nhờ nhánh mã (vector hạng 14, FTS hạng 13); câu không dấu "cach cai dat gioi han hanh trinh
  mem soft limit" → B0161 hạng 1 khi tắt bỏ dấu, hạng 4 khi bật. `vector_score` của chunk đúng 0,45–0,69 (ngưỡng
  `min_similarity` hiện 0,25). Không chunk cha nào được trả (mặc định).
- Tiếp: công cụ đánh giá `evals/run_retrieval_eval.py` (chế độ core + website); bộ câu hỏi chờ Toma.

## 2026-11-13 · Loader `doc_chunks_v2` sẵn sàng (chưa nạp) · loại: thay đổi

- `app/modules/chunking_loader/load_ingest_run.py` nạp `build/doc_chunks_v2.jsonl` của luồng chunking vào
  `doc_chunks_v2` (kiểm model theo registry, embed lá trước, một transaction, gán `parent_id`). Chi tiết, số liệu
  dry-run: doc-ingest LOG cùng ngày. Chưa ghi DB (Cổng 2).

## 2026-11-13 · Áp `doc_chunks_v2.sql` lên Supabase (Cổng 1) · loại: triển khai

- Toma dán và chạy `backend/sql/doc_chunks_v2.sql` trong SQL editor của Supabase, thành công (DR-04: áp ngày
  2026-11-13).
- Kiểm bằng `scripts/inspect_doc_chunks.py --table doc_chunks_v2` (chỉ đọc): bảng có đủ 40 cột (`embedding`
  vector(1536); `fts`, `fts_unaccent` generated), 14 ràng buộc, 13 index (10 tạo mới + khóa chính + 2 unique);
  `match_doc_chunks_v2` đúng chữ ký, có `SET hnsw.iterative_scan = relaxed_order`, `hnsw.ef_search = 100`;
  `unaccent` 1.1 ở schema `extensions`; `immutable_unaccent` là IMMUTABLE; 0 dòng; `doc_chunks` cũ vẫn 3 dòng.
- Gọi thử (transaction READ ONLY): hàm chạy với tham số mặc định và với mọi tham số bật (bảng rỗng → 0 dòng);
  `immutable_unaccent('Đấu dây báo lỗi servo, cài đặt dầu')` → "Dau day bao loi servo, cai dat dau" (xác nhận rủi ro
  "đấu"/"dầu" cùng thành "dau" — đo ở Bước 4); `websearch_to_tsquery('simple', '#12010 X41')` → `'12010' & 'x41'`
  (xác nhận S-02: FTS bỏ `#`).
- Chưa nạp dữ liệu (Cổng 2 sau bước 3b, 4).

## 2026-11-13 · SQL `doc_chunks_v2.sql` (bước 3a, chưa áp) · loại: thay đổi

- File mới `backend/sql/doc_chunks_v2.sql` (idempotent): extension `unaccent` (schema `extensions`; `vector` đã ở
  `public`), hàm `immutable_unaccent`, bảng `doc_chunks_v2` 40 cột theo §10 của
  [p2_doc_chunks_schema_review.md](../../reports/p2_doc_chunks_schema_review.md) (check: con có cha, lá có embedding,
  có embedding thì có `embedding_model`; không check danh sách model), 10 index, hàm `match_doc_chunks_v2` (lọc
  giống nhau mọi nhánh, `[]` = không lọc — sửa E-05; `p_approved_only` mặc định bật; chỉ tìm lá trừ khi
  `p_include_parents`; nhánh vector `hnsw.iterative_scan = relaxed_order`, `ef_search = 100`; FTS có/không bỏ dấu;
  nhánh mã; RRF 3 nhánh + `spec_boost` + `type_boost`; trả thêm khóa, vai trò, loại, trang in, điểm và hạng từng nhánh).
- `scripts/inspect_doc_chunks.py`: thêm `--table doc_chunks_v2`, schema của extension, kiểm liên kết cha.
- **Chưa áp lên Supabase** (Cổng 1); chưa kiểm cú pháp trên Postgres thật (repo không có Postgres cục bộ).
  `deploy-rules.md` thêm dòng 6 cho file này.

## 2026-11-13 · D-009: bảng `doc_chunks_v2`, retriever chỉ dùng chunk approved · loại: quyết định

- Toma duyệt các điểm "C" của đề xuất, tạo bảng mới `doc_chunks_v2` song song bảng cũ, và quy tắc retriever chỉ dùng
  chunk `review_status = approved` (tham số `p_approved_only`, Settings `RETRIEVAL_APPROVED_ONLY` mặc định bật; đánh
  giá được tắt). Danh sách 40 cột, cách đo bỏ dấu, định nghĩa `approved`:
  [p2_doc_chunks_schema_review.md](../../reports/p2_doc_chunks_schema_review.md) §10–§12; sổ: D-009.
- Chưa đổi SQL trên Supabase, chưa đổi code.

## 2026-11-13 · Kiểm `doc_chunks` trên Supabase thật + đề xuất bảng/hàm v2 · loại: phân tích

- Toma: Supabase chỉ một môi trường, chưa có người dùng thật, `doc_chunks` có 3 chunk thử; bảng/hàm là bản thiết kế
  trước, cần đánh giá lại trước khi nạp chunk từ luồng chunking.
- Script mới `backend/scripts/inspect_doc_chunks.py`: chỉ đọc (transaction READ ONLY), in cột, ràng buộc, index, định
  nghĩa hàm, extension, số dòng. Windows cần `WindowsSelectorEventLoopPolicy` cho psycopg async.
- Kết quả: Postgres 17.11, pgvector 0.8.2 (iterative scan có, đang tắt), `unaccent` chưa cài; 3 dòng thử đều không
  phải `technical_docs`. Lệch repo ↔ DB: `embedding` nullable; check `product_models` còn ASTRO_* (chưa áp
  `migrate_product_models_crm.sql`); `match_doc_chunks` thật dùng `p_models is null` ở **cả hai nhánh** → `[]` trả
  rỗng toàn bộ (E-05 nặng hơn ghi chép).
- Đề xuất v2 (bảng `doc_chunks_v2` song song, `match_doc_chunks_v2` có tham số bật/tắt để đo A/B):
  [p2_doc_chunks_schema_review.md](../../reports/p2_doc_chunks_schema_review.md). Chờ Toma duyệt → D-009.
- Không đổi SQL trên Supabase, không đổi code retrieval.

- Quyết định (duyệt: Toma, từ I-43 của doc-ingest): tra cứu tài liệu (vector + FTS) chỉ khớp chunk con và độc
  lập; chunk cha chỉ để `Retriever._expand_parents` mở rộng ngữ cảnh. Chi tiết: [decisions.md](../../decisions.md)
  D-008, contract C2 S-03.
- Lý do: hiện `match_doc_chunks` tìm trên mọi chunk; cha + con cùng khớp chiếm 2 trong 6 suất `final_chunk_top_k`
  dù LLM chỉ nhận nội dung cha một lần.
- Chưa đổi code/SQL: cần cột `chunk_role` trong `doc_chunks` và điều kiện lọc trong `match_doc_chunks`; làm cùng
  loader mới khi xuất bản chunk builder (E-01: loader hiện ghi `parent_id = null`). Đo xác nhận ở Bước 4 của
  doc-ingest (biến thể "không tìm cha").
- Ảnh hưởng contract/API/schema: sẽ đổi schema `doc_chunks` (SQL idempotent, áp tay trước deploy).

## 2026-11-11 · Tách tài liệu luồng website-qa (D-002) · loại: thay đổi

- Vấn đề: thiết kế nằm trong `architecture.md` (143 dòng), trạng thái và lịch sử rải trong
  `current-state.md` (P5, rủi ro 4a và 9, việc 12c, Validation record, Context/RAG pipeline).
- Quyết định/luật: tách thành README, STATE, LOG; phần cũ chép nguyên văn vào archive (duyệt:
  Toma, D-002).
- File: `docs/ai/flows/website-qa/*`; `architecture.md`, `current-state.md` rút gọn;
  `api_guidelines.md` bỏ mục trạng thái (chuyển vào STATE).
- Kiểm chứng: từ `backend/`, `.\venv\Scripts\python.exe -m pytest tests` → 938 passed,
  14 skipped; `widget-backend` `npm test` → 22 pass.
- Ảnh hưởng contract/API/schema: không. Không đổi code.
