# widget-backend

Backend cho chatbot widget (`src/chatbot`). Đây là "backend website" trong mô hình
tích hợp: trình duyệt chỉ nói chuyện với server này, server này gọi dịch vụ AI
(`backend/`) bằng service key.

```
Trình duyệt ──cookie HttpOnly qs_visitor, qs_chat_session──▶ widget-backend
widget-backend ──Authorization: Bearer qsk_… + {session_id, message}──▶ dịch vụ AI POST /chat/website
```

- `CHATBOT_API_KEY` chỉ nằm ở server này, không bao giờ xuống trình duyệt.
- `qs_visitor` định danh khách ẩn danh (log, rate limit sau này); **không** gửi sang
  dịch vụ AI.
- `qs_chat_session` giữ `session_id` do dịch vụ AI cấp (đọc từ header
  `X-Session-ID`). Cookie HttpOnly và BFF gỡ `session_id` khỏi SSE `done`.
  **Giới hạn hiện tại** — `GET /api/chat/history` chuyển tiếp nguyên từng phần tử
  `messages`, có thể chứa `session_id` và chi phí. Cần lọc phản hồi và kiểm quyền
  sở hữu trước khi mở [widget nhúng cho đối tác](../docs/ai/reports/widget_crm_website_plan_2026-12-14.md).

Node.js ≥ 22, không có dependency.

## Chạy

```powershell
# 1. Cấp key kênh website (trong backend/, sau khi áp backend/sql/service_keys.sql)
.\venv\Scripts\python.exe -m app.modules.chatbot.service_keys_cli create --integration-id website_main --channel website

# 2. Cấu hình và chạy
cd widget-backend
copy .env.example .env    # điền CHATBOT_API_KEY
npm start                 # :8787
npm test
```

Khi phát triển, `npm run dev` ở repo root (Vite) proxy `/api` sang `:8787`, nên
widget và server này cùng origin. Production cần đặt server này sau cùng domain
với trang web (reverse proxy `/api`) và bật `COOKIE_SECURE=true`.

## API cho widget

| Route | Mô tả |
|---|---|
| `POST /api/chat` `{message: {text}, client_context?}` | Trả `text/event-stream` của dịch vụ AI. Session hết hạn → tự mở hội thoại mới một lần |
| `GET /api/chat/history` | `{messages: [...]}` của hội thoại hiện tại; chưa có thì rỗng |
| `POST /api/chat/crm` `{user_id, crm_access_token?, message: {text}}` | **Chỉ để kiểm thử** kênh CRM (xem dưới) |
| `POST /api/chat/reset` | Xoá cookie session website và CRM (cuộc trò chuyện mới), 204 |
| `GET /api/docs/{doc_id}` | Mở tài liệu nguồn (số trích dẫn): gọi `GET /chat/docs/{doc_id}/view` của dịch vụ AI bằng key website, trả `302` tới link PDF đã ký mới (`no-store`); trình duyệt giữ `#page=N`. Không cần Origin hay cookie. Không có tài liệu → trang báo ngắn 404, dịch vụ lỗi → 502. Cần `CHAT_DOC_LINKS_ENABLED=true` ở dịch vụ AI |
| `GET /health` | `{status: "ok"}` |

Lỗi có dạng `{"detail": {"code", "message", "request_id"}}`:

| HTTP | `code` | Khi nào |
|---|---|---|
| 400 | `invalid_json` / `invalid_request` | Body sai |
| 403 | `origin_not_allowed` | POST từ origin ngoài `ALLOWED_ORIGINS` |
| 413 | `payload_too_large` | Body > 16 KB |
| 502 | `chat_unavailable` | Dịch vụ AI từ chối key (401/403) hoặc lỗi 5xx khác 503; chi tiết chỉ ở log server |
| 502 | `ai_service_unreachable` | Không kết nối được dịch vụ AI |
| 422/503 | (từ dịch vụ AI) | Chuyển tiếp nguyên mã |

### Widget nhân viên đã xác minh (D-018, D-019)

Thử nghiệm, tắt khi không đặt `CRM_WIDGET_API_KEY`. Dùng service key riêng của integration
`qs_crm_widget`. Không đặt đồng thời `CHATBOT_CRM_API_KEY`. Chỉ BFF giữ key.
`CRM_WIDGET_IDENTITY_URL` là endpoint HTTPS tin cậy. Adapter thử gọi GET với Bearer token nhân viên
và kiểm trường `user_id` trả về. Cần xác nhận hợp đồng này với CRM trước khi bật.

[SDK widget.js và trang thử localhost](../docs/ai/reports/crm_widget_embed.md) dùng `QSChat.init({ user_id, token })`. Để phục vụ SDK, chạy `npm run build:widget` từ gốc repo, cấu hình `CRM_WIDGET_PARENT_ORIGINS` là danh sách origin CRM chính xác, ngăn cách bằng dấu phẩy. Thêm origin chính widget vào `ALLOWED_ORIGINS`. Giữ cả thư mục `dist/qs-chat` ở cấp ngang `widget-backend` trên máy chủ. Trang tích hợp React trực tiếp có thể truyền prop `crmAuth={{user_id, token}}` vào `ChatbotWidget`.
Đổi người remount khung chat. BFF kiểm lại danh tính trên cả hai POST. Cookie HttpOnly
`qs_staff_session` tách khỏi website và route kiểm thử. Dùng HTTPS và `COOKIE_SECURE=true`.

- `/api/chat/staff` chuyển tin tới kênh CRM với danh tính đã xác minh. SSE ẩn session, giữ history_id.
- `/api/chat/staff/reviews` nhận thêm `access`, `pending`, `resolve` cho D-021. BFF xác minh token
  và đối chiếu `user_id` mỗi lần. Chuyên gia có thể mở hàng chờ khi chưa chat. `resolve` có thêm
  `history_id`, `version`, `decision` và `correction` tùy chọn khi duyệt. Vai trò do FastAPI cấp.
  Không cần key callback hay API chuyển ticket ra CRM khi tenant đã dùng D-021.
- Với action ask/edit/confirm hoặc status, BFF tự lấy phiên
  từ cookie. Kiểm tra nhóm yêu cầu chờ mỗi 5–60 giây khi panel mở và trang đang hiện.
  Khi mở lại, lấy tối đa 20 lượt có phản hồi. [API dịch vụ AI](../docs/ai/api_guidelines.md).

Chỉ máy cục bộ, [lab AI thật](../docs/ai/reports/crm_widget_embed.md) dùng lệnh `python -m scripts.widget_lab --supabase` từ backend. BFF 8793 chỉ cho phép trang mẫu 5186 và hai tài khoản thử, không dùng token để duyệt. Dữ liệu thử lưu tại qs_widget_lab.

### Route kiểm thử `POST /api/chat/crm`

Proxy sang `POST /chat/crm` của dịch vụ AI bằng `CHATBOT_CRM_API_KEY` (key kênh
`crm`), giữ `session_id` trong cookie riêng `qs_crm_session`. Route chỉ bật khi đặt
biến này; không đặt thì trả 404. `user_id` (1–128 ký tự) do trình duyệt gửi và
**không** được xác thực, nên ai gọi được route cũng mạo danh được nhân viên: chỉ
dùng ở môi trường kiểm thử, không bật production. Đổi `user_id` giữa các lượt thì
dịch vụ AI trả `session_not_found` và route tự mở hội thoại mới.

Widget dùng route này khi build với `VITE_CHATBOT_CHANNEL=crm`, `user_id` lấy từ
`VITE_CRM_TEST_USER_ID` (mặc định `employee_test_001`). `crm_access_token` (tùy chọn,
1–4096 ký tự) lấy từ `VITE_CRM_TEST_TOKEN` và được chuyển tiếp nguyên văn cho tool báo
cáo gọi API CRM; route không log giá trị này. Các biến `VITE_*` đặt trong `.env` ở
**gốc repo** (Vite không đọc `widget-backend/.env`) và bị đóng gói vào bundle trình
duyệt: token chỉ dùng cho môi trường kiểm thử.

Log mỗi request chỉ có metadata (`request_id`, route, status, outcome, thời gian);
không log key, nội dung tin nhắn, `visitor_id` hay `session_id`.

Chưa có: rate limit theo khách, docker-compose.

DEV còn có [chế độ user_id từ ERP](../docs/ai/reports/crm_widget_embed.md) chỉ trỏ vào backend riêng trên 8794. Không bật chế độ này cho tenant chính thức. CRM_WIDGET_PARTITIONED=true yêu cầu COOKIE_SECURE=true và Origin của iframe cho các POST staff. Không thay cookie website.
