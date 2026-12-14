# Trạng thái toàn dự án

Cập nhật: 2026-12-14

Bảng tổng, mỗi luồng một dòng. Chi tiết, vấn đề mở và bước tiếp theo nằm ở `STATE.md` của
từng luồng; lịch sử ở `LOG.md`. File này không chứa lịch sử; cập nhật dòng của luồng khi
STATE của luồng đổi trạng thái tổng.

| Luồng | Trạng thái | Chưa kiểm trên hệ thống thật | Chi tiết |
|---|---|---|---|
| chat-platform | P0-01 đã kiểm commit trước `done` và lease với PostgreSQL 18 cục bộ. Có service key, session, history, trace. API Workspace B2/B3/B5 (bảng tóm tắt `chat_conversations`, tìm không dấu, phân trang, nguồn theo lượt, chi phí thật) đã kiểm với Supabase thật, có trên `feature/deploy_ai_service` (D-011–D-013); GET Support Workspace chưa xác thực; `Idempotency-Key` chưa chống trùng | `/health/db`, P0-01 trên Supabase | [STATE](flows/chat-platform/STATE.md) |
| workspace-ui | GĐ 0–2: khung app, đăng nhập (dữ liệu giả, chờ B1), Lịch sử/Chi tiết/Diễn biến hội thoại trên B2/B3/B5 (đã kiểm dữ liệu thật); câu trả lời Markdown + huy hiệu trích dẫn bấm tới nguồn, cả widget (WU-17 đợt 1, 2026-11-25, merge `a1de8e9`); Diễn biến dạng sơ đồ node kiểu n8n (WU-18, D-016, 2026-11-29, chưa commit; Quản lý luồng chưa làm); kiểm duyệt bằng playwright-cli; có trên `feature/deploy_ai_service`; GĐ 3–5 chờ B7, B1, B6 Chat thử và chi tiết lượt hỗ trợ xem ảnh nguồn. | Đăng nhập thật (B1) | [STATE](flows/workspace-ui/STATE.md) |
| website-qa | Đã kiểm P0-01 với provider giả, lịch sử commit trước `done` ở cuối luồng. Chat tra cứu trên `doc_chunks_v2` từ 2026-11-19 (D-009 bước 6; mọi chunk còn `draft`, production mặc định `RETRIEVAL_APPROVED_ONLY=true` nên chưa có tài liệu). Đang làm R-1 (tối ưu bước phân tích + định tuyến, [kế hoạch](reports/p3_r1_routing_plan.md)): công cụ đo và luật định tuyến `r1`/`r2` đã có code (chỉ eval dùng, production giữ `r0`), **chưa đo được vì OpenAI hết credit (2026-11-14)**; handoff là scaffold; chưa có SSE nguồn/ảnh; Quản lý luồng → Website có thể bật Luna Responses theo từng bước và prompt sinh v1; danh mục trích xuất chuẩn hóa Astro 10i thành `10iV`, nhận alias công khai và làm rõ bốn phiên bản Astro 6A. Lớp ảnh thử của Quản lý luồng (bộ chọn regex) đã gỡ 2026-12-02; hướng tiếp theo là chunk `figure` ([thử F54](reports/figure_chunk_pilot_f54.md)). | Chưa chạy Luna/prompt v1 trên môi trường thật; tra cứu v2 trong lượt thật (chờ credit OpenAI); số đo luật định tuyến | [STATE](flows/website-qa/STATE.md) |
| crm-agent | Thử nghiệm. [P0-02.1/2](reports/crm_pages_p0_2026-12-14.md) đã kiểm 36 lượt CRM và 6 lượt sau sửa, hai cờ tắt mặc định. Tool CRM (`crm_schema`/`crm_query`) sau `CRM_REPORT_ENABLED` (mặc định tắt); eval gpt-4.1-mini 78/81. Đã dọn 2026-11-16 (D-010). Đợt 0 và Đợt 1 bước 1 (so sánh 1 lần gọi, ép tra nguồn) đã merge, kiểm thật 2026-11-20; câu so sánh theo D-014 tạm (cắt cột đạt C1–C7, chọn bảng chung còn sai). Đợt 1 bước 2 (C1–C3), bước 3 (gói A: `facts`, lịch sử theo lượt, D-015) và sửa LC-2/4/7 đã merge (`0561487`); kiểm thật 7 câu CRM 5/7 (2026-11-20), 23 câu 14 đúng/5 lệch/4 sai (2026-11-28, [báo cáo](reports/crm_agent_run_2026-11-28.md); nghẽn mới LC-9–LC-13: plateau/budget cắt sớm, câu nối tiếp mất dữ liệu, chọn sai nguồn; LC-9 đã có code + test fake, chạy lại thật 2 lần: độ lệch giữa các lần lớn; A/B 2026-11-28: dòng `shape` của LC-10 làm câu 1.3 bỏ tool 5/5 so với 0/5 nên đã gỡ; guide định tuyến "liên hệ về vấn đề gì" tới `contact_messages` (1.3 đúng 5/5 trên một lịch sử); thêm LC-14 mất đồng hạng; đo danh mục 116 bảng có mô tả: chọn đúng bảng hơn nhưng +32–41% token và dừng `budget`, chưa đổi code, [báo cáo](reports/crm_agent_catalog_roles_2026-11-28.md); khối role tra tên đúng nhưng đếm nhân viên vẫn sai); trần token lượt môi trường kiểm thử 30000; lỗi mở: nhãn facts (LC-8), nghĩa "hộp tin nhắn chờ" (LC-6); còn mở: nghĩa "khách" của phiếu (r1); chưa phân quyền tool. Đo schema sống CRM 2026-11-27: mô tả đủ, index tĩnh lệch 21 bảng; SCH-1 (tải schema sống dọc đường dẫn) đã có code + test, kiểm CRM dev đạt (`purchase_orders.org_id`); SCH-3 (trần mô tả cột 300) và SCH-2 (11 cột người không khoá ngoại, ghi chú `support_waiting_messages`) có code + test, chưa kiểm lượt agent thật; có Responses API sau `AGENT_OPENAI_API=responses` và eval A/B Luna `low`/`medium` Quản lý luồng nhận caption và nhãn ảnh qua tool tài liệu. Lớp ảnh thử qua tool tài liệu đã gỡ 2026-12-02. Provider Claude (`AGENT_PROVIDER=anthropic`, mặc định tắt) và so sánh Luna/Sonnet trên CRM thật 2026-12-05 (43 câu × 3 vòng, [báo cáo](reports/crm_model_compare_luna_sonnet_2026-12-05.md)): độ đúng 78% so với 77%, Sonnet đắt gấp ~34 lần mỗi lượt và dừng `budget`/`plateau` 12/135 lượt. | Thử thêm biến thể phân trang và dữ liệu biến động, chọn model production, gửi dữ liệu CRM tới Anthropic (chờ Toma/CRM); A/B Luna trên CRM dev; eval lại sau Đợt 0/1 (G1); chốt D-014; audit log trên server thật | [STATE](flows/crm-agent/STATE.md) |
| learning | Tới hết bước privacy sau `LEARNING_API_ENABLED`, chưa xác thực; segment/extract, job, index chưa nối | Supabase, Ollama | [STATE](flows/learning/STATE.md) |
| doc-ingest | PDF → chunk nháp → `doc_chunks_v2`. CRM sync theo id đã tải QS Product Catalogue 1.1. Có CLI dùng lại run trùng, đối chiếu chữ và ảnh, stage bản inactive và chuyển bản sau duyệt. DB 2026-11-26: 983 active, 0 approved. CLI visual-build tạo gói thử 265 mục ảnh cho 10 manual public. Có cờ cắt ảnh phím theo hàng/ô sau build, khớp 11/11 mẫu 6AV và thử trên 6AH, 10iV, PDF raster. Đối chiếu 788 vùng nguồn với kho 371 mục. Nạp 396 mục đủ căn cứ vào kho thử riêng, giữ 87 mục cần xác minh. Hash nguồn và kho mốc giữ nguyên. Chat không còn đọc gói ảnh thử; thử chunk `figure` F54 đạt 9/15 câu mới. | Kiểm stage/activate ở DB dev; chọn máy chạy lịch; giải quyết I-53 và đo khả năng tra cứu I-61 | [STATE](flows/doc-ingest/STATE.md) |

## Kiểm thử toàn repo gần nhất

2026-11-16, sau đợt dọn crm-agent, trên `feature/deploy_ai_service` (`2178910`):
- Từ `backend/`: `.\venv\Scripts\python.exe -m pytest tests` → 1016 passed, 14 skipped.
  Trước dọn, `671fe22`: 1120 passed (số giảm là test của phương án A đã xoá).

Đợt trước, 2026-11-11:
- Từ `backend/`: `..\.venv-ingest\Scripts\python.exe -m pytest tests\doc_ingest` → 318 passed.
- `widget-backend` `npm test` → 22 pass.
- Từ root: `npm run build` đạt; `npm run lint` lỗi sẵn có (139 lỗi ở `src/`, 290 ở
  `.claude/worktrees/`).

## Nội dung cũ

Ngày 2026-11-11 các mục cũ của file này (Completion summary, Finding status, Implemented
behavior, Open risks, Next remediation order, Validation record, Architectural impact,
Context/RAG pipeline) được chép nguyên văn vào `LOG-archive-2026-11-11.md` của luồng tương
ứng (doc-ingest: `LOG-archive-2026-11-09.md`). Mỗi file archive ghi rõ đoạn nào lấy từ đâu.
Quyết định liên luồng: [decisions.md](decisions.md).
