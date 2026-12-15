# Rà soát widget CRM trước phát hành

Ngày 16/12/2026 · Nhánh `feature/deploy_ai_service` · HEAD `4031681` cùng các thay đổi trong thư mục làm việc.

**Chưa sẵn sàng bật cho tài khoản CRM thật.** SDK đã nhận đủ `token` và `user_id`. Phần còn thiếu nằm ở xác minh người dùng, cấu hình dịch vụ, phiên trình duyệt và đóng gói bản phát hành. Không cần API ticket, giao diện duyệt hoặc tham số phân quyền do CRM cung cấp.

## Phần CRM tích hợp

Sau khi tải [SDK](../../../src/embed/public/widget.js) từ URL HTTPS do QS phát hành, ứng dụng CRM gọi các hàm dưới đây tại các thời điểm tương ứng. Tên biến đại diện cho dữ liệu sẵn có của CRM.

```js
// Sau đăng nhập và khi SDK sẵn sàng
await window.QSChat.init({ token: accessToken, user_id: currentUser.id })

// Khi CRM thay token
await window.QSChat.updateAuth({ token: nextToken, user_id: currentUser.id })

// Khi đăng xuất, trước khi chuyển trang
await window.QSChat.logout()
```

ID là chuỗi 1–128 ký tự. Token là chuỗi 1–4096 ký tự. Nếu dùng script bất đồng bộ, đợi `qs-chat:ready`. Nếu CRM có CSP, thêm origin widget vào `script-src` và `frame-src`. Kết quả `init` chỉ báo khung đã tải. [CrmChat](../../../src/chatbot/CrmChat.jsx) hỏi quyền khi người dùng mở chat. SDK chưa phát sự kiện riêng cho CRM khi token hết hạn trong lúc chat.

## Phần QS cần hoàn thiện

| Ưu tiên | Phát hiện trong mã nguồn | Điều kiện nghiệm thu |
|---|---|---|
| Chặn phát hành | [BFF](../../../widget-backend/src/config.js) cần `CRM_WIDGET_IDENTITY_URL` HTTPS khi bật key widget. [Adapter](../../../widget-backend/src/ai_client.js) gọi GET Bearer, đọc `user_id` ở cấp gốc. [Router](../../../widget-backend/src/routes.js) so ID cho từng lần chat và duyệt. [Lab](../../../widget-backend/lab.js) dùng danh sách hai ID thử. | Dùng API tài khoản hiện tại nếu CRM đã có, điều chỉnh adapter theo JSON thực tế. Nếu token là JWT có thể xác minh, QS có thể bổ sung xác minh chữ ký, issuer, audience, hạn dùng và định danh phù hợp. Nếu token chỉ được phép dùng cho tool, cần một cơ chế tin cậy khác như phiên CRM được backend xác nhận. ID do trình duyệt gửi không đủ để cấp quyền duyệt. |
| Chặn phát hành | Truy vấn chỉ đọc trên Supabase đang kết nối cho thấy tenant `qs_technology` có 0 key hoạt động cho integration `qs_crm_widget` kênh CRM và 1 key website hoạt động. BFF bắt buộc có cả key website. [FastAPI](../../../backend/app/modules/chatbot/dependencies.py) chặn widget khi cờ review tắt. | Cấp key riêng, chỉ giữ ở BFF. Đặt `CRM_WIDGET_API_KEY`, `CHATBOT_API_KEY`, `AI_SERVICE_URL`, bỏ `CHATBOT_CRM_API_KEY`. Bật `CRM_REVIEW_ENABLED=true`, kiểm tra `CRM_REVIEW_EXPERTS` đúng tenant trên API và worker. Không dùng key lab. |
| Chặn duyệt | [Backend chính](../../../backend/app/main.py) vẫn khởi tạo Ollama. Thiếu cấu hình hoặc lỗi dịch vụ khiến [thao tác cần kiểm tra](../../../backend/app/modules/learning_ai/review/feedback.py) trả 503. Bỏ Ollama mới áp dụng cho [lab](../../../backend/scripts/widget_lab.py). | Nếu giữ yêu cầu không dùng Ollama, tách chính sách kiểm tra cho review CRM khỏi ingestion, cấu hình rõ chế độ lọc theo quy tắc và kiểm thử phạm vi dữ liệu. Lọc theo mẫu có thể bỏ sót tên, địa chỉ và chính sách riêng. Không tự chuyển sang chế độ yếu hơn khi provider lỗi. |
| Chặn nếu khác site | Cookie [qs_staff_session](../../../widget-backend/src/cookies.js) có `SameSite=Lax`. Iframe khác site có thể mất cookie khi gọi API. Gửi Hỏi, Sửa hoặc Xác nhận thiếu cookie bị 404, trong khi mở chat và xem quyền vẫn có thể thành công. [MDN về SameSite](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#samesitesamesite-value) | Ưu tiên hai tên miền con HTTPS cùng site. Nếu khác site, cần giải pháp phiên hoạt động khi trình duyệt chặn cookie bên thứ ba. Cấu hình `CRM_WIDGET_PARENT_ORIGINS` cho trang CRM và `ALLOWED_ORIGINS` cho origin iframe, `COOKIE_SECURE=true`. Kiểm tra trên tên miền thực. |
| Chặn phát hành từ Git | Các file quan trọng còn untracked, gồm `src/embed/`, `src/chatbot/CrmChat.jsx`, `vite.widget.config.js`, `widget-backend/src/embed.js`, module review và SQL. [Compose](../../../docker-compose.yml) thiếu BFF. Dockerfile gốc chạy Vite dev. [CI](../../../.github/workflows/ci-cd.yml) dùng Node 18, Vite đã cài cần ^20.19 hoặc >=22.12. [Playwright CI](../../../.github/workflows/playwright.yml) chưa khởi động máy chủ mẫu. | Chọn đúng file đưa vào Git, kiểm từ checkout sạch. Dùng Node 22.12+ tương thích, chạy build riêng cho widget, đóng gói `dist/qs-chat` cạnh `widget-backend`, chạy Node và FastAPI riêng. Kiểm thử tự động cần khởi động lab giả tách khỏi Supabase. |
| Chặn mở mạng công cộng | Compose hiện ánh xạ cổng FastAPI ra ngoài. [Router](../../../backend/app/modules/chatbot/routers/__init__.py) mount cả các route Workspace. | Giữ FastAPI trong mạng nội bộ. Chỉ công khai qua HTTPS các tệp `/qs-chat/` và các POST cần thiết `/api/chat/staff`, `/reviews`, `/logout` dưới cùng tiền tố staff. Giữ cookie và SSE, tắt buffering. Giới hạn tần suất, thời gian chờ, chi phí và ghi log không chứa bí mật. |

## Phân quyền và dữ liệu cần xác nhận

- [Quyền Agent](../../../backend/app/modules/chatbot/services/crm_widget.py) chỉ có cho `76a12432-5b85-4cc4-ae14-54f085cf4f67` khi có token và runner. Chuyên gia bổ sung được cấu hình theo môi trường. Nhân viên khác hỏi tài liệu public. Nếu nghiệp vụ yêu cầu tool báo cáo, kiểm `CRM_CHAT_FLOW=agent`, `CRM_REPORT_ENABLED`, `CRM_API_BASE_URL` và quyền CRM. Không tự mở rộng danh sách.
- Supabase có `public.crm_reviews`, `public.verified_answers` và `public.review_sources_valid`. Lab ghi sang schema riêng. Không chuyển nội dung thử vào kho chính. Trong 983 chunk public đang hoạt động và đã approved, 808 còn cờ `review_blockers`. Cần rà soát chất lượng theo mức rủi ro trước khi cho nhân viên sử dụng rộng rãi.
- Theo D-020, nhân viên có thể xác nhận hoặc xuất bản bản sửa trực tiếp khi đủ điều kiện. Hỏi và các trường hợp tranh chấp mới vào hàng chờ. Để `CRM_REVIEW_WEBSITE_ENABLED` tắt nếu chưa muốn chia sẻ tri thức đã duyệt lên website.

## Bằng chứng và kiểm thử còn thiếu

- BFF `npm test` đạt 28/28. Chạy máy chủ BFF chuẩn trên loopback, mô phỏng dịch vụ danh tính và AI. Ba tệp build và iframe hợp lệ trả 200, trang cha ngoài danh sách 403, ID sai 401, chat và kiểm quyền hợp lệ 200, Hỏi thiếu cookie 404. Khởi động có key widget nhưng không có URL xác minh thất bại. Chưa thử tài khoản CRM thật.
- Trước khi phát hành, thử bằng hai tài khoản CRM thật trên staging. Kiểm tra đổi tài khoản trong cùng trình duyệt, token hết hạn và làm mới, đăng xuất, hủy stream, không lẫn lịch sử, nhân viên không đọc được hàng chờ. Gửi yêu cầu, chuyên gia sửa và duyệt, hỏi lại ở phiên mới và kiểm nguồn đã duyệt. Kiểm thêm từ chối, xung đột phiên bản và mất kết nối.
- Khi cần tạm dừng, gỡ script ở CRM hoặc tắt đường nhúng tại proxy. Tắt cả API staff và thu hồi key nếu cần dừng phiên đang mở. Giữ nguyên dữ liệu. Xem [hướng dẫn tích hợp](crm_widget_embed.md).
