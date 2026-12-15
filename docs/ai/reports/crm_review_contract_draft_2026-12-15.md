# Bản nháp hợp đồng tích hợp CRM cho vòng duyệt (D-019, D-020)

**15/12/2026 · bản nháp để trao đổi với CRM · chưa chốt.** Mô tả đúng những gì code QS đang gửi và nhận
(`learning_ai/review/worker.py`, `schemas/feedback.py`, `feedback_router.py`, `widget-backend/src/ai_client.js`).
Contract đang chạy: [API](../api_guidelines.md). Điều kiện bật: [deploy-rules](../rules/deploy-rules.md).

## 1. Trạng thái hiện tại

- Code đọc và ghi cùng database với app chính (`DATABASE_URL`, Supabase). Nhưng `crm_reviews.sql` **chưa áp lên
  Supabase** và `CRM_REVIEW_ENABLED` mặc định tắt, nên vòng duyệt mới chỉ chạy trên PostgreSQL tạm trong Docker
  (test và `scripts.review_lab`). Chưa có lần gọi CRM thật nào.
- Bốn điểm tích hợp: (A) CRM nhúng widget và truyền `token`, `user_id` ([D-018](widget_crm_website_plan_2026-12-14.md));
  (B) QS xác minh danh tính nhân viên với CRM; (C) QS gửi yêu cầu cho chuyên gia trong CRM; (D) CRM gọi lại QS với
  quyết định của chuyên gia. Tài liệu này đặc tả B, C, D.

## 2. (B) Xác minh danh tính nhân viên: BFF QS → CRM

Gọi trước **mỗi** lượt chat của nhân viên và mỗi thao tác Hỏi/Sửa/Xác nhận.

| Mục | Giá trị |
|---|---|
| Cấu hình QS | `CRM_WIDGET_IDENTITY_URL` (widget-backend) |
| Phương thức | `GET`, không theo redirect, timeout 5 giây |
| Header | `Authorization: Bearer <token đăng nhập của nhân viên>`, `Accept: application/json` |
| 200 | `{"user_id": "<mã nhân viên>"}`; phải trùng `user_id` CRM truyền vào widget, nếu không QS trả 401 |
| 401 / 403 | Token không hợp lệ: QS trả 401 `invalid_identity` |
| Lỗi khác, timeout | QS trả 503 `identity_unavailable` |

## 3. (C) Gửi yêu cầu cho chuyên gia: worker QS → CRM

Chỉ yêu cầu chờ chuyên gia (`review_route=expert`): nhân viên bấm Hỏi, hoặc hệ thống chuyển vì xung đột.

| Mục | Giá trị |
|---|---|
| Cấu hình QS | `CRM_REVIEW_URL` (bắt buộc HTTPS, không query, không user:pass trong URL), `CRM_REVIEW_TOKEN` |
| Phương thức | `POST`, JSON UTF-8, timeout 10 giây, không theo redirect |
| Header | `Authorization: Bearer <CRM_REVIEW_TOKEN>`, `Content-Type: application/json`, `Idempotency-Key: <request_id>:<current_version>` |
| Thành công | Mọi mã 2xx; QS không đọc body. CRM chỉ trả 2xx **sau khi đã lưu** |
| Thất bại | Mã khác hoặc lỗi mạng: thử lại sau 30 s × 2^lần, tối đa 1 giờ, tối đa 8 lần |
| Lịch chạy | Mỗi đợt `python -m app.modules.learning_ai.review.worker deliver` gửi tối đa 32 yêu cầu |

Body:

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `request_id` | UUID | Mã lượt chat (`history_id`), cũng là id trong URL callback |
| `user_id` | chuỗi | Người nhận (chuyên gia). Hiện cố định `76a12432-5b85-4cc4-ae14-54f085cf4f67` |
| `sender_id` | chuỗi | Mã nhân viên đã gửi phản hồi |
| `sender` | `"nhân viên"` | Vai trò người gửi |
| `model` | chuỗi | Model AI đã trả lời |
| `question` | chuỗi | Câu hỏi gốc của nhân viên |
| `answer` | chuỗi | Câu trả lời gốc của AI |
| `proposed` | chuỗi \| null | Nội dung nhân viên sửa (1–8000 ký tự), null khi bấm Hỏi hoặc Xác nhận |
| `created_at` | ISO 8601 | Lúc nhân viên gửi |
| `status` | `"pending"` | Luôn pending |
| `reason` | chuỗi \| null | Vì sao hệ thống chuyển: `contradiction`, `expert_owned`, `source_changed`, `ambiguous`, `concurrent_update`; null khi nhân viên bấm Hỏi |
| `current_answer` | chuỗi \| null | Câu đã duyệt đang dùng cho câu hỏi này |
| `current_version` | số ≥ 0 | Phiên bản của `current_answer` (0 khi chưa có). CRM phải gửi lại trong quyết định |

Ví dụ:

```json
{
  "request_id": "6f1c0c55-3a0e-4a8e-9a57-1f4f1d1f2b10",
  "user_id": "76a12432-5b85-4cc4-ae14-54f085cf4f67",
  "sender_id": "hieu", "sender": "nhân viên", "model": "model-tra-loi",
  "question": "F86 có cần vệ sinh không?",
  "answer": "Có, vệ sinh quạt định kỳ.",
  "proposed": "Không cần vệ sinh quạt.",
  "created_at": "2026-12-15T09:30:00Z", "status": "pending",
  "reason": "contradiction",
  "current_answer": "Kiểm tra định kỳ. Vệ sinh quạt hằng tháng.", "current_version": 2
}
```

Một `request_id` có thể được gửi **nhiều lần**: thử lại do lỗi mạng (cùng `Idempotency-Key`), hoặc gửi lại
khi bản đã duyệt đổi trong lúc chờ (`reason=concurrent_update`, `current_version` mới, khóa mới). CRM khử trùng
theo `Idempotency-Key` và hiển thị bản mới nhất cho chuyên gia.

## 4. (D) Quyết định của chuyên gia: CRM → QS

| Mục | Giá trị |
|---|---|
| URL | `POST {QS_API}/chat/crm/reviews/{request_id}/decision` |
| Header | `Authorization: Bearer <service key integration qs_crm_review do QS cấp>`, `Content-Type: application/json` |
| Điều kiện | Chỉ mount khi `CRM_REVIEW_ENABLED=true`; tenant của key phải trùng tenant của yêu cầu |

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `reviewer_id` | chuỗi | Phải bằng người nhận ở mục 3 (hiện là một mã cố định) |
| `decision` | `approve` \| `reject` | |
| `correction` | chuỗi \| null | Nội dung chuyên gia sửa (1–8000 ký tự), chỉ với `approve`; null thì xuất bản `proposed`, nếu không có thì câu AI |
| `version` | số ≥ 0 | `current_version` của tin chuyên gia đã xem. Bắt buộc; thiếu thì 422 |

Kết quả 200: `{"history_id", "status", "answer", "version", "reason"}`.

| Kết quả | Ý nghĩa với CRM |
|---|---|
| 200 `published` | Đã xuất bản phiên bản `version`. Gửi lại cùng body trả cùng kết quả |
| 200 `rejected` | Đã từ chối |
| 200 `pending` + `concurrent_update` | Bản đã đổi kể từ tin chuyên gia xem: chưa áp dụng, chờ tin mới |
| 200 `conflict` + `source_changed` | Tài liệu nguồn của lượt đã đổi; không xuất bản |
| 409 `review_outdated` | `version` cũ: bỏ qua, chờ tin mới nhất |
| 409 `review_already_resolved` | Đã có quyết định khác |
| 422 `unsafe_knowledge` | `correction` có dữ liệu nhạy cảm hoặc nội dung bị chặn |
| 401 / 403 / 404 | Sai key, sai `reviewer_id`, sai tenant hoặc yêu cầu không phải của chuyên gia |
| 503 | Kiểm tra riêng tư hoặc DB không sẵn sàng: thử lại cùng body |

## 5. Câu hỏi cần CRM trả lời

1. URL và dạng trả về của API danh tính; `user_id` có trùng mã truyền vào widget không.
2. URL nhận yêu cầu, cách khử trùng theo `Idempotency-Key`, giới hạn kích thước body.
3. Định tuyến chuyên gia: một người nhận cố định hay danh sách; CRM có gửi mã chuyên gia thật trong `reviewer_id` không.
4. CRM lưu service key callback ở đâu, có xoay key, có giới hạn IP gọi vào QS không.
5. Tenant của CRM trên QS (`qs_technology`?) dùng chung cho key widget, key callback và key website.

## 6. Rủi ro

**An toàn**

| Rủi ro | Hiện trạng | Đề xuất |
|---|---|---|
| Ai có key callback là duyệt được như chuyên gia | `reviewer_id` là hằng số nên không phân biệt người | QS cấu hình danh sách chuyên gia; CRM gửi mã thật; giới hạn IP hoặc mTLS |
| Lộ token | Token CRM chỉ trong biến môi trường; token nhân viên chỉ gửi tới API danh tính, không theo redirect | Xoay định kỳ, không log, mỗi môi trường một token |
| Nội dung chuyên gia hoặc nhân viên lên website (D-020) | Đã qua regex PII, privacy Ollama, `SecurityStage`; prompt bảo model không làm theo chỉ thị trong nguồn | Kiểm thử chèn chỉ thị trước khi bật website |
| Dữ liệu gửi sang CRM | Câu hỏi, câu AI, đề xuất đã qua privacy trước khi lưu | CRM phân quyền xem theo chuyên gia |
| Gửi lại quyết định cũ | Chặn bằng `version` (409) và khóa theo phiên bản | CRM luôn gửi `version` |

**Lỗi vận hành**

| Lỗi | Hệ quả | Cách tránh |
|---|---|---|
| Bật `CRM_REVIEW_ENABLED` trước khi áp SQL | Truy vấn tra cứu của widget nhân viên (và website nếu bật) gộp tài liệu với `verified_answers` trong một câu SQL nên lỗi cả lượt: mất toàn bộ nguồn | Áp `crm_reviews.sql` trước, kiểm bằng một lượt rồi mới bật cờ |
| Role backend không có quyền hoặc bị RLS chặn | Bảng bật RLS, không có policy: role không phải chủ bảng sẽ không đọc/ghi được | Chạy bằng role chủ bảng hoặc có BYPASSRLS; kiểm trên staging |
| Ollama hoặc embedding lỗi | Hỏi/Sửa/Xác nhận trả 503, không ghi gì | Giám sát; nhân viên thử lại |
| CRM lỗi quá 8 lần | Yêu cầu nằm `pending` mãi, chưa có trạng thái thất bại; một lỗi HTTP dừng cả đợt gửi | Thêm trạng thái thất bại và cảnh báo trước khi lên production |
| CRM xử lý chậm hơn 10 giây | QS coi là lỗi và gửi lại cùng khóa | CRM khử trùng theo khóa |
| CRM trả 2xx khi chưa lưu | Mất yêu cầu, QS không gửi lại | CRM chỉ trả 2xx sau khi lưu |
| Kết nối Supabase qua pooler | Chưa kiểm câu SQL mới (vector, hàm) qua pooler | Kiểm trên staging |
