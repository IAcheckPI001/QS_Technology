# Trạng thái luồng workspace-ui

Cập nhật: 2026-12-16 (DEV /workspace đăng nhập bằng form với tài khoản riêng hoặc tài khoản /demo, đọc hội thoại, thử luồng và dùng widget nhân viên CRM DEV, vẫn chờ B1)

Lịch sử ghi ở [LOG.md](LOG.md). Giới hạn: 80 dòng.

## Tóm tắt
- DEV đọc lại được sơ đồ lượt thử Website và CRM của Quản lý luồng. Widget CRM lưu trace ở qs_crm_dev tách khỏi danh sách Workspace. Demo không lưu.
- Tài khoản có quyền Quản lý luồng trên localhost dev có thể chuyển Website, CRM – Nhân viên và CRM – Chuyên gia, chọn [học trên PostgreSQL tạm](../../reports/review_lab_2026-12-15.md) và mở phiên mới.
- Đã xóa 31 file website cũ không còn đường vào (2026-12-11); còn `/legacy` chờ GĐ 6. Quản lý luồng render bằng `Markdown` chung với widget (2026-12-07); `[S#]` chỉ hiện số. Tải trang dev (2026-12-07): `/legacy` và `ChatbotWidget` tải lười, `optimizeDeps.include` thêm; ~5,7 → ~4,3 MB, `DOMContentLoaded` lần đầu vẫn ~2,6 s (còn ~100 module `src/workspace` và barrel `lucide-react`), có cache ~1,5 s.
- Nút chọn (D-017, 2026-12-04): widget (`ChoiceButtons`), Quản lý luồng (chip bấm được) và chi tiết hội thoại (chỉ xem) hiện phương án của event `choice`; chỉ có khi backend bật `CHAT_CHOICE_EVENTS_ENABLED`. Test fake; chưa xem trong trình duyệt, chưa có mock.
- Hiển thị nguồn/ảnh thử trong Quản lý luồng (SourceList, `resolveFlowImage`) đã gỡ 2026-12-02 cùng lớp ảnh thử ở backend; `SourceList`, `RetrievalDocs` và `FlowStudioPage` trở về bản đã commit.
- Giao diện v1 đã duyệt (mock version 47, Q1–Q27; Q28 khung nguồn version 49).
- **GĐ 0 xong** (khung app, lớp API, component dùng chung, test); **GĐ 1 xong phần giao diện** (đăng nhập, đổi và đặt lại mật khẩu; dữ liệu giả, chờ B1).
- **GĐ 2 xong phần đọc trên B2, B3, B5** (D-011, D-012, D-013): Lịch sử hội thoại có bộ lọc, tìm không dấu, phân trang
  ở máy chủ; Chi tiết mở đúng lượt khớp; nguồn câu trả lời theo lượt; chi phí thật. Đã kiểm duyệt với dữ liệu thật.
- **Diễn biến dạng sơ đồ (WU-18, 2026-11-29, chưa commit):** mock 4e/M4e; mặc định Sơ đồ (`@xyflow/react`, tải lười),
  chi tiết 3 cột, kéo nền và kéo bước, bước "Chưa chạy" theo quy trình; đã kiểm Playwright MCP ở 1440 và 390.
- **Quản lý luồng (WU-19, 2026-11-29, chưa commit):** mock 8/M8 trên route lượt thử của chat-platform (D-016); đã kiểm
  bằng lượt thử thật Website và CRM ở 1440 và 390, nhãn và bộ lọc lượt thử ở Lịch sử hội thoại, giới hạn 429.
- **Tài liệu & chunk phần đọc (2026-11-26, chưa commit):** mock 5 v4 trên B6 (cờ `WORKSPACE_DOCUMENTS_API_ENABLED`).
- **WU-17 đợt 1–2:** Markdown + huy hiệu trích dẫn, mã lỗi trong lượt; đợt 3 (dòng hoạt động AI) chưa xong.

## Độ chín từng bước

| Bước | Trạng thái | Ghi chú |
|---|---|---|
| GĐ 0 · nền | có | Sidebar: khối tài khoản sát đáy ở mọi chiều cao |
| GĐ 1 · đăng nhập | một phần | Giao diện đủ 14.3 (trừ Hồ sơ); chờ B1 để nối thật và đóng DR-05 |
| GĐ 2 · hội thoại | có (chưa xác thực) | B2/B3/B5 đã nối; Diễn biến có Sơ đồ + Danh sách (WU-18); còn WU-7, WU-14 |
| Quản lý luồng | có (chưa xác thực) | Mock 8/M8; cần `FLOW_TEST_ENABLED` ở backend, `VITE_CRM_TEST_TOKEN` cho CRM. Chi tiết bước Website đọc phiên bản prompt và mức suy luận từ trace |
| GĐ 3 · khóa dịch vụ AI | chưa có | Chờ B7 |
| GĐ 4 · tài khoản | chưa có | Chờ B1 |
| GĐ 5 · tài liệu | một phần | Phần đọc trên B6; duyệt/sửa đoạn chờ B1 |
| GĐ 6 · hoàn thiện | chưa có | |

## Đang làm

Không có việc dở. Kiểm với dữ liệu thật: backend ở `backend/` của checkout chính (`.env` có
`WORKSPACE_CONVERSATION_API_ENABLED=true`, `CHAT_TRACE_PERSIST=true` để có trace), frontend `npm run dev`.
Kiểm duyệt giao diện bằng Playwright (MCP hoặc playwright-cli; 1440×900 và 390×844), đối chiếu mock. Quản lý luồng
cần thêm `FLOW_TEST_ENABLED=true` ở backend và `VITE_CRM_TEST_TOKEN` ở `.env` frontend (chỉ máy kiểm thử).

## Vấn đề mở

| ID | Mức | Vấn đề |
|---|---|---|
| WU-1 | Trung bình | `npm run lint` toàn repo đỏ (1204 lỗi có sẵn, phần lớn `.claude/worktrees`, `.claude/skills`, trang cũ); code Workspace 0 lỗi |
| WU-2 | Trung bình | `axios` ^1.11 (bản cũ và widget) có cảnh báo `npm audit`; Workspace không dùng. Nâng phiên bản cần Toma duyệt |
| WU-3 | Thấp | `OutlineTree` làm khi có API của màn (B6) |
| WU-4 | Trung bình | Contract B1 là giả định của frontend (README mục Contract) |
| WU-5 | Thấp | 14.2 và 14.3 khác nhau về báo khoá/vô hiệu; B1 cần chốt |
| WU-6 | Thấp | Chưa có lối vào đổi mật khẩu tự nguyện (màn Hồ sơ không có trong mock v1) |
| WU-7 | Thấp | Chi tiết hội thoại vẫn tải mọi lượt (`/history` không `limit`) |
| WU-8 | Thấp | Bundle JS chính ~655 kB (Vite cảnh báo); sơ đồ đã tách chunk riêng; tách tiếp theo route ở GĐ 6 |
| WU-9 | Thấp | Điện thoại: màn chi tiết và diễn biến chưa ẩn thanh dưới như mẫu mục 17 |
| WU-17 | Trung bình | Còn đợt 3 (dòng hoạt động AI, cửa sổ PDF, liên kết từ CRM); chưa kiểm sheet điện thoại |
| WU-18 | Thấp | Sơ đồ: lượt lỗi website mới kiểm bằng dữ liệu dựng lại (chưa có lượt lỗi thật có trace); test widget phụ thuộc `VITE_CHATBOT_CHANNEL` của `.env` máy |
| WU-12 | Thấp | Lượt ghi trước B5 không có tên tài liệu/mục trên thẻ đoạn |
| WU-13 | Thấp | Mã HTTP cụ thể của lỗi công cụ chỉ có ở màn Diễn biến khi lượt có trace |
| WU-14 | Thấp | Bộ lọc Model sản phẩm: 7 mục khai báo tạm ở `status.js` (Q16 muốn lấy từ registry, B8) |
| WU-15 | Thấp | Máy tính: ô tìm hẹp lại khi ô Thời gian rộng 200px |
| WU-16 | Thấp | Nút chat thử (widget cũ) chỉ được hạ lớp trong Workspace; đè góc phải sơ đồ Diễn biến (đã ẩn ở Quản lý luồng) |
| WU-19 | Thấp | Quản lý luồng: mẫu số tiến độ đổi khi lượt có bước ngoài `FLOW_STEPS` (`sources.build`); quyền `flows:test` tạm cấp mọi tài khoản, cơ cấu lại khi có B1 |

## Kết quả kiểm gần nhất

| Ngày | Lệnh | Kết quả |
|---|---|---|
| 2026-11-29 | playwright-cli, dev 5173 + backend 8000 (cờ lượt thử bật) | Quản lý luồng: lượt thật Website, CRM ở 1440/390; kéo bước, chi tiết, vừa khung khi xong; `origin` lọc đúng; 429 khi trùng người thử |
| 2026-11-29 | `npm test`; `npx eslint src/workspace`; `npm run build` | 130/130; 0 lỗi; đạt (`FlowStudioPage` 18 kB) |
| 2026-11-29 (WU-18) | `npm test`; `npx eslint src/workspace`; `npm run build` | 123/124 (lỗi widget do `.env` kênh CRM, ép website thì đạt); 0 lỗi; đạt, chunk `TraceGraph` 194 kB |
| 2026-12-11 | `npm test`; `npm run build`; `eslint src` | 131/131 khi ép `VITE_CHATBOT_CHANNEL=website` (130/131 với `.env` máy, WU-18); đạt; 1 lỗi có sẵn ở `i18n.js` |
| 2026-12-07 | Playwright MCP đo tải trang dev; `npm test`; `npm run build` | 126 request, ~4,3 MB; 130/131 (lỗi sẵn có `Chatbot.test.jsx`); đạt; lint 1204 lỗi bằng trước |

## Bước tiếp theo

1. Toma duyệt sơ đồ và Quản lý luồng trên máy thật; commit WU-18, WU-19 cùng giai đoạn B của chat-platform.
2. Giai đoạn 2 của D-016 (ghi nội dung đầu vào/đầu ra của bước) khi Toma quyết.
3. B8 registry model (WU-14), phân trang chi tiết (WU-7); GĐ 3/4/5 khi có B7, B1, B6.
