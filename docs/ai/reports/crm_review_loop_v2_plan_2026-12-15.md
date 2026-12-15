# Kế hoạch vòng duyệt v2: nhân viên xuất bản, chuyên gia giữ phần tranh chấp, website dùng chung

**15/12/2026 · đề xuất thay một phần D-019 · chưa triển khai.** Tài liệu dùng để chia việc và nghiệm thu.
Contract đang chạy vẫn theo [API hiện hành](../api_guidelines.md) và [thiết kế luồng learning](../flows/learning/README.md).
Mọi phần vẫn sau `CRM_REVIEW_ENABLED`, mặc định tắt. SQL `crm_reviews.sql` **chưa áp lên Supabase**, nên được sửa tại chỗ.

## 1. Quyết định đã chốt (chủ dự án, 15/12/2026)

| # | Quyết định | Khác D-019 |
|---|---|---|
| Q1 | Nhân viên **Xác nhận** hoặc **Sửa rồi Xác nhận** thì xuất bản trực tiếp | D-019: Sửa phải chờ chuyên gia |
| Q2 | **Hỏi** gửi chuyên gia; chuyên gia sửa và duyệt thì xuất bản | Giữ nguyên |
| Q3 | Nội dung đã duyệt nằm ở lớp chunk đã duyệt `verified_answers`; không sửa `doc_chunks_v2` | Giữ nguyên |
| Q4 | Website dùng **mọi** câu đã duyệt có nguồn public (`internal_only=false`), kể cả câu nhân viên tự xác nhận | D-019: website không dùng |
| Q5 | Hỏi lại câu đã duyệt vẫn hiện Hỏi, Sửa, Xác nhận; thay đổi đi theo cùng vòng | Đã đúng ở UI |
| Q6 | Nhân viên sửa câu **do chuyên gia duyệt** thì chuyển chuyên gia | Mới |
| Q7 | Câu hỏi cùng ý mà câu trả lời khác: phân loại bằng luật. **Bổ sung** thì nhân viên xuất bản; **mâu thuẫn** thì chuyển chuyên gia. Chấp nhận mâu thuẫn chỉ bằng lời có thể lọt | Mới |

Hệ quả cần ghi rõ khi nghiệm thu: nội dung nhân viên tự xác nhận lên website mà không qua chuyên gia.
Lớp chặn còn lại là regex PII, `SecurityStage`, privacy Ollama (fail-closed) và kiểm nguồn.

## 2. Vòng duyệt mới

```text
Nhân viên nhắn → chatbot trả lời (CRM: tài liệu + câu đã duyệt)
  ├─ Xác nhận ──────────┐
  ├─ Sửa → Xác nhận ────┤→ kiểm an toàn → tìm câu đã có → quyết định (bảng 3) → xuất bản | chuyển chuyên gia
  └─ Hỏi ───────────────────────────────────────────────────────────────────────→ chuyển chuyên gia
Chuyên gia (CRM) duyệt / sửa / từ chối → callback → xuất bản (approved_by=expert) | rejected
Câu đã xuất bản → CRM widget và website (chỉ internal_only=false) dùng khi truy xuất
```

## 3. Bảng quyết định khi nhân viên Xác nhận hoặc Sửa

"Câu đã có" là hàng `verified_answers` còn hiệu lực tìm theo thứ tự: trùng khóa câu hỏi chuẩn hóa;
nếu không có, đúng **một** hàng gần nghĩa (bảng 4). Nội dung so sánh là câu trả lời đã bỏ mã `[S1]`.

| Câu đã có | Người duyệt bản hiện hành | So nội dung (mục 5) | Kết quả | `review_route` |
|---|---|---|---|---|
| Không có | – | – | Xuất bản v1, `approved_by=staff` | `direct` |
| Có | bất kỳ | trùng | Giữ phiên bản, trả `published` | `direct` |
| Có, nguồn còn hiệu lực | staff | bổ sung | Xuất bản phiên bản mới trên hàng đó | `direct` |
| Có, nguồn còn hiệu lực | staff | mâu thuẫn | Chờ chuyên gia, lý do `contradiction` | `expert` |
| Có, nguồn còn hiệu lực | expert | khác | Chờ chuyên gia, lý do `expert_owned` | `expert` |
| Có, nguồn đã đổi hoặc rút | staff | khác | Xuất bản phiên bản mới với nguồn của lượt này | `direct` |
| Có, nguồn đã đổi hoặc rút | expert | khác | Chờ chuyên gia, lý do `source_changed` | `expert` |
| Nhiều hàng gần nghĩa | – | – | Chờ chuyên gia, lý do `ambiguous` | `expert` |
| Thua ghi đồng thời (`base_version` cũ) | – | – | Chờ chuyên gia, lý do `concurrent_update` | `expert` |

Riêng **Xác nhận** câu trả lời AI khi đã có bản hiện hành còn hiệu lực: giữ phiên bản (như hiện nay),
vì AI diễn đạt lại không phải đính chính. Mục 4 ở báo cáo rà soát trước (Xác nhận trên nguồn cũ ra `conflict`)
được thay bằng hai dòng "nguồn đã đổi" ở trên.

Trạng thái `conflict` không còn là ngõ cụt: mọi trường hợp tranh chấp vào hàng chờ chuyên gia ở CRM,
vì chưa có UI gỡ xung đột trong QS.

## 4. "Câu gần nghĩa" khi xuất bản

Dùng **cùng điều kiện** với lúc truy xuất để không lệch giữa lưu và tìm:

- cùng tenant, domain, tập model, `internal_only`;
- cosine câu hỏi ≥ `CRM_REVIEW_SIMILARITY`;
- cùng chữ ký điều kiện: mã, con số kèm đơn vị, từ phủ định/chiều (`_conditions` trong `chatbot/retrieval/retriever.py`).

Đổi so với hiện tại:

- Tính vector câu hỏi **trong request** bằng `app.state.chatbot_provider.embed` sau bước privacy, ghi luôn vào hàng
  khi xuất bản. Worker `embed` chỉ còn chạy lại các hàng lỗi. Embedding lỗi thì trả 503
  `similarity_check_unavailable` (fail-closed như privacy), không xuất bản khi chưa kiểm trùng.
- Khi gộp vào hàng gần nghĩa: giữ `knowledge_key`, `question` và vector của hàng đó, tăng `version`.
  Không tạo hàng thứ hai, vì hai hàng cùng chữ ký làm retrieval bỏ cả hai.
- Chuyển `_conditions` ra module dùng chung `chatbot/retrieval/conditions.py` để retriever và phần so sánh dùng một bản.

## 5. Phân loại bổ sung / mâu thuẫn (luật, không LLM)

Module mới `learning_ai/review/compare.py`, hàm thuần `compare_answers(old, new) -> same | supplement | contradiction`.

1. Chuẩn hóa: bỏ `[S#]`, NFC, chữ thường, gộp khoảng trắng. Bằng nhau → `same`.
2. Trích **dấu hiệu giá trị** từ mỗi bản: mã (`extract_codes`), con số kèm đơn vị quy về đơn vị gốc
   (dùng lại `_quantity`/`_SCALES` của `review/conflict_detector.py`), từ phủ định/chiều.
3. Thiếu hoặc đổi bất kỳ mã hay con số kèm đơn vị nào của bản cũ → `contradiction`.
4. Còn đủ, và (A) mọi câu cũ còn nguyên, câu thêm không phủ định một giá trị cũ (vd. "Không dùng 24V…");
   hoặc (B) viết lại nhưng số lần xuất hiện các từ phủ định/chiều không đổi → `supplement`. Còn lại → `contradiction`.

Giới hạn đã chấp nhận, ghi vào README: đổi ý bằng lời không có số/mã/từ điều kiện, hoặc xóa câu không chứa dấu hiệu,
vẫn được coi là bổ sung. Số thập phân dấu phẩy và "mhz" viết thường không quy đổi nên bị coi là khác (thận trọng).
Đã làm 15/12/2026: `review/compare.py`, test bảng `tests/learning_ai/test_review_compare.py` (16 trường hợp).

## 6. Thay đổi theo lớp

| Lớp | File | Việc |
|---|---|---|
| SQL | `sql/crm_reviews.sql` | `verified_answers.approved_by` (`staff`/`expert`); `crm_reviews.review_route` (`direct`/`expert`), `review_reason`, `target_key`. Thêm `alter table … add column if not exists` cho bản đã tạo ở máy dev. Index chờ gửi lọc `review_route='expert'` |
| Repository | `learning_ai/repositories/reviews.py` | Tìm gần nghĩa; `publish` nhận `approved_by`, vector; `claim` theo `review_route`; tải lại hàng chờ khi phiên bản đổi |
| Service | `learning_ai/review/feedback.py` | Áp bảng 3; `decide` của chuyên gia ghi `approved_by=expert`; phiên bản đã đổi kể từ khi gửi thì làm mới `base_version` và gửi lại, không trả 409 |
| So sánh | `learning_ai/review/compare.py` (mới) | Mục 5 |
| Schema | `learning_ai/schemas/feedback.py` | `ReviewResult.reason`; `CrmReviewMessage` thêm `reason`, `current_answer`, `current_version` |
| Router | `learning_ai/feedback_router.py` | Truyền embedder; mã lỗi mới |
| Retrieval website | `chatbot/services/crm_widget.py` → đổi tên `verified_context`, `execution_stage.py` | Kênh website: `verified_tenant` = tenant của key website khi bật `CRM_REVIEW_WEBSITE_ENABLED`; audience chỉ `public` |
| Cấu hình | `core/config.py`, `.env.example` | `CRM_REVIEW_WEBSITE_ENABLED=false`; bắt buộc tenant của key website trùng tenant CRM, kiểm khi khởi động |
| Widget | `src/chatbot/ReviewActions.jsx`, `locales/*.json` | Nút gửi sửa đổi thành "Xác nhận"; trạng thái chờ hiện lý do (`expert_owned`, `contradiction`…) |
| BFF | `widget-backend` | Không đổi đường dẫn; chỉ chuyển tiếp trường `reason` |

## 7. Contract thay đổi (cập nhật `api_guidelines.md` cùng lúc, TR-06)

- `POST /chat/crm/reviews`: `edit` có thể trả `published` ngay. Kết quả thêm `reason` khi `pending`.
- Mã lỗi mới: 503 `similarity_check_unavailable`.
- `conflict` chỉ còn cho dữ liệu cũ; trường hợp mới trả `pending` kèm `reason`.
- Tin gửi CRM thêm `reason`, `current_answer`, `current_version`. **Vẫn chờ CRM chốt hợp đồng.**
- Website: không đổi route, event SSE hay schema; chỉ khác nguồn trong prompt.

## 8. Thứ tự làm và nghiệm thu

| Bước | Việc | Nghiệm thu |
|---|---|---|
| 1 | Ghi D-020 trong `decisions.md` (thay phần Sửa và website của D-019) | Chủ dự án duyệt |
| 2 | `compare.py` + test bảng mục 5 | Test đơn vị đạt |
| 3 | SQL + repository + service (bảng 3, mục 4) | Test PostgreSQL mở rộng: mọi dòng bảng 3, hai nhân viên sửa đồng thời, gộp gần nghĩa, embedding lỗi. **Xong 15/12** (thêm: Xác nhận bản AI mâu thuẫn cũng chuyển chuyên gia) |
| 4 | Gửi chuyên gia theo `review_route`, callback ghi `approved_by` | Test worker với MockTransport. **Xong 15/12** (thêm: quyết định kèm `version`, 409 `review_outdated`, khóa idempotency theo phiên bản) |
| 5 | Retrieval website sau cờ | Test: website thấy câu public, không thấy `internal_only`, tenant khác, cờ tắt. **Xong 15/12** (cờ website chỉ có tác dụng khi `CRM_REVIEW_ENABLED` bật) |
| 6 | Widget và BFF | Vitest; kiểm bằng kho thử `scripts.review_lab`. **Xong 15/12** về code và test; chưa kiểm bằng trình duyệt. `version` của quyết định thành bắt buộc |
| 7 | Tài liệu: README/STATE/LOG của learning, website-qa, chat-platform; `api_guidelines.md`; `deploy-rules.md` | `check_ai_docs` đạt |
| 8 | Validation đầy đủ: `pytest tests` với `QS_REVIEW_DOCKER=1`, `npm test`, `npm run build`, lint file sửa | Ghi số liệu vào LOG |

Ước lượng: bước 2–5 là phần lớn công việc backend; bước 6 nhỏ.

## 9. Điều kiện lên staging (ngoài phạm vi code, làm song song)

- CRM: API xác minh token nhân viên, endpoint nhận yêu cầu chuyên gia, callback, khử trùng theo `Idempotency-Key`.
- Supabase: áp `crm_reviews.sql`, kiểm quyền role backend trên bảng, sequence và `review_sources_valid`.
- Hai service key `qs_crm_widget`, `qs_crm_review`; tenant website trùng tenant CRM.
- Ollama truy cập được từ server; scheduler cho worker `deliver` và `embed`.
- Thay `REVIEWER_ID` viết cứng bằng cấu hình danh sách chuyên gia.
- Bộ câu hỏi thật để chốt `CRM_REVIEW_SIMILARITY` (hiện 0,95 backend, 0,78 kho thử) và lưu kết quả kho thử ra file.

## 10. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Nội dung nhân viên sai lên website | Cờ website riêng, mặc định tắt; có `approved_by` để lọc hoặc gỡ theo nhóm nếu cần |
| Luật bỏ sót mâu thuẫn bằng lời | Ghi giới hạn; mọi phiên bản truy được qua `crm_reviews`; chuyên gia sửa lại được |
| Thêm một lần gọi embedding mỗi phản hồi | Chạy ngoài lượt chat, sau privacy; đo độ trễ ở staging |
| Ngưỡng gần nghĩa chưa có số liệu thật | Giữ 0,95 mặc định; chỉ hạ sau khi đo |
