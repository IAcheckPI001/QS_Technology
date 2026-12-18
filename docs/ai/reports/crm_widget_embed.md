# Nhúng QS Chat vào CRM

## Nhúng CRM DEV trên https://erp.qstcnc.com và http://localhost:3000

Sau khi CRM đăng nhập, chỉ tải SDK một lần. Khi đã có token và ID nhân viên, khởi tạo khung chat như sau.

```html
<script src="https://dev-ai.qstechnology.me/qs-chat/widget.js"></script>
```

```js
await window.QSChat.init({ token: accessToken, user_id: String(currentUser.id) })
```

Khi token thay đổi, gọi `await QSChat.updateAuth({ token: nextToken, user_id: String(currentUser.id) })`. Trước khi CRM đăng xuất, gọi `await QSChat.logout()`. Không truyền vai trò hoặc service key. Nếu có CSP, cho phép https://dev-ai.qstechnology.me trong script-src và frame-src.

Trên DEV, CRM chịu trách nhiệm đăng nhập. QS dùng ID do trang nhúng khai báo và không gọi API xác minh. API duyệt không cần token. BFF chỉ chuyển token sang backend khi chat bằng ID Agent để tool gọi CRM. Quyền duyệt và Agent độc lập. Origin không chứng minh danh tính. Người tự khai ID có thể mạo danh chuyên gia, vì vậy chỉ dùng dữ liệu thử. Không nhập dữ liệu cá nhân hoặc bí mật. Các bảng qs_crm_dev tách khỏi demo và dữ liệu chính thức. Trình duyệt cần cho phép cookie phân vùng của iframe để duy trì phiên.

Các mục bên dưới mô tả riêng localhost và cấu hình có xác minh.


Bản 16/12/2026 chạy trên localhost. CRM chỉ cần tải script và gọi hàm sau khi đăng nhập. QS quản lý giao diện, vai trò, lưu và duyệt câu trả lời. Không có API giao ticket sang CRM.

## Thử trong trình duyệt

Mở [trang CRM mẫu](http://localhost:5186) trên máy chạy lab. Chọn Nhân viên, hỏi “F86 có bao nhiêu trục?” và bấm **Hỏi**. Chuyển sang Chuyên gia, mở **Chờ duyệt**, chọn câu hỏi, sửa rồi bấm **Duyệt và lưu**. Đăng nhập lại với vai trò Nhân viên và hỏi lại câu đó. Xem [mã trang mẫu](../../../widget-backend/sample.html).

## AI thật và Supabase trên localhost

Trang [localhost:5186](http://localhost:5186) có tiêu đề **AI thật · Supabase** khi dùng chế độ này. Chỉ chạy một chế độ tại một thời điểm. Từ gốc repo chạy `npm run build:widget` rồi từ `backend` chạy lệnh sau.

```powershell
.\venv\Scripts\python.exe -m scripts.widget_lab --supabase
```

- Đã áp [widget_lab.sql](../../../backend/sql/widget_lab.sql) ngày 16/12/2026. Khi cài mới, áp sau SQL chat và review. Bốn bảng `chat_sessions`, `chat_history`, `crm_reviews`, `verified_answers` ở schema riêng `qs_widget_lab`, tenant `qs_widget_localhost`. Bảng giữ dữ liệu sau khi tắt máy chủ. Không chuyển vào kho tri thức public. Khi thay schema bảng gốc cần đối chiếu cấu trúc bảng lab.
- Đọc `public.doc_chunks_v2` đang hoạt động, public, approved. Không nạp dữ liệu mẫu. OpenAI dùng cấu hình backend để phân tích, embedding và sinh câu trả lời có tính phí. Dữ liệu gửi đến OpenAI có thể gồm câu hỏi, ngữ cảnh, đoạn trích tài liệu và câu đã duyệt.
- Widget lab không khởi chạy hoặc gọi Ollama. Khi lưu phản hồi, bộ lọc theo mẫu vẫn chặn email, số điện thoại và giá tiền nhận diện được. Không nhập thông tin nhạy cảm như tên, địa chỉ hoặc điều khoản riêng của khách vì các thông tin này có thể lọt qua bộ lọc. Backend chính giữ nguyên kiểm tra bằng model.
- Chế độ này chỉ cho phép trang cha localhost hoặc 127.0.0.1 cổng 5186, hai tài khoản trên trang mẫu. Đăng nhập CRM vẫn mô phỏng, khóa lab chỉ ở bộ nhớ, không gọi tool dữ liệu CRM. Không đưa cổng lab ra mạng.
- Chuyển lại Nhân viên để mở phiên mới sau khi duyệt. AI truy xuất bản đã duyệt và có thể diễn đạt lại. Không huấn luyện lại mô hình. Ctrl+C tắt lab. Không chạy bài Playwright dành cho dữ liệu mẫu ở chế độ Supabase.

## Tích hợp trong trang CRM

Đặt script thường trước đoạn khởi tạo. Gọi đoạn JS trong mã xử lý đăng nhập của CRM sau khi DOM và SDK đã sẵn sàng. Ví dụ sử dụng hai biến có sẵn của CRM.

```html
<script src="http://localhost:8793/qs-chat/widget.js"></script>
```

```js
const loaded = await window.QSChat.init({ token: accessToken, user_id: currentUser.id })
if (!loaded) console.warn('Không tải được QS Chat')
```

- `user_id` là chuỗi 1–128 ký tự. `token` là chuỗi 1–4096 ký tự. Không đặt token trong HTML, URL, log, localStorage hoặc biến build. Dùng dữ liệu mẫu trên localhost. Không truyền role, tenant hoặc khóa dịch vụ.
- Khi tải script bất đồng bộ, đăng ký `window.addEventListener('qs-chat:ready', ...)` trước khi tải. Sự kiện báo SDK đã sẵn sàng. `init` trả Promise cho biết khung đã tải, quyền được truy vấn khi mở chat. Sự kiện `qs-chat:error` có `detail` là `frame_unavailable` hoặc `logout_failed`.
- Khi đổi token, gọi `await QSChat.updateAuth({ token: nextToken, user_id: currentUser.id })`. Dùng cùng ID giữ nội dung đang mở. Đăng xuất gọi `await QSChat.logout()` trước khi điều hướng. Đổi ID tạo khung mới. Đóng bằng nút X hoặc Escape chỉ thu nhỏ.
- Đổi ngôn ngữ: chỉ gọi `QSChat.updateAuth({ token, user_id, lang })`, không `logout()` rồi `init()` (CRM đã sửa 2026-12-18).
- Link nội bộ (2026-12-18): khi người dùng bấm link Markdown có đường dẫn tương đối (bắt đầu bằng một `/`, không phải `//`), hoặc link tuyệt đối cùng origin với trang cha (vd `https://erp.qstcnc.com/crm/customers/<id>` khi nhúng trong `https://erp.qstcnc.com`; frame cắt origin, gửi phần đường dẫn), frame không mở href mà gửi `window.parent.postMessage({ type: 'qs-chat:navigate', path }, parentOrigin)`. `parentOrigin` là giá trị `?parent=` do `widget.js` truyền. Trang CRM nghe `message`, kiểm `event.origin` là origin widget, kiểm lại path, rồi chuyển trang bằng router, không tải lại. `widget.js` bỏ qua tin này. Trên điện thoại, khung chat thu nhỏ sau khi bấm. Link `http(s)` vẫn mở tab mới. Ngoài khung CRM (website, Workspace), đường dẫn tương đối hiện như chữ.
- Với CSP, cho phép origin widget trong `script-src` và `frame-src`. Dùng cùng hostname localhost ở hai phía vì cookie phiên là SameSite=Lax. Nếu dùng 127.0.0.1 thì đổi cả hai URL.
- Trang nhúng được phép mặc định trong lab ở cổng 5186 và 5173. Với cổng khác, đặt `$env:QS_LAB_PARENTS='http://localhost:5186,http://localhost:3000'` trước khi chạy lab. Danh sách này thay mặc định.

## Khởi chạy bản Docker với dữ liệu mẫu

Cần Node 22+, môi trường Python của repo, Docker và image `pgvector/pgvector:pg16` đã có. Từ thư mục gốc chạy PowerShell.

```powershell
npm run build:widget
Set-Location backend
.\venv\Scripts\python.exe -m scripts.widget_lab
```

- Trang mẫu 5186, widget và BFF 8793, FastAPI 8792 đều chỉ lắng nghe loopback. Ctrl+C dừng và hủy kho tạm. Chạy `npm run test:widget` từ cửa sổ khác tại gốc repo khi lab mẫu đang chạy. Bài kiểm thử tạo và duyệt dữ liệu thử. Dùng lab mới trước khi bàn giao.
- Lab cấp key `qs_crm_widget` tạm trong bộ nhớ. Chỉ adapter trong `widget-backend/lab.js` tin ID trực tiếp. Token chuyển theo yêu cầu chat, không gửi theo yêu cầu duyệt. Lab không chạy tool CRM thật. Không dùng tunnel, không đưa lab ra mạng.
- Mặc định dùng phân tích, vector và sinh câu trả lời mô phỏng cho ví dụ F86. FastAPI thực hiện phân quyền, lọc dữ liệu theo mẫu, truy xuất, ghi và đọc PostgreSQL thật trong Docker. Dữ liệu các trình duyệt trong lab dùng chung tenant tạm, tách khỏi Supabase.
- Tùy chọn `python -m scripts.widget_lab --model` dùng OpenAI có tính phí cho tài liệu mẫu, câu hỏi và nội dung được đưa vào prompt. Cần `OPENAI_API_KEY` trong môi trường tiến trình. Chỉ dùng khi được phép gửi dữ liệu thử. Chưa kiểm thử chế độ này.

## Điều kiện phát hành

QS chạy BFF chuẩn, không chạy lab. Cấu hình theo [hướng dẫn BFF](../../../widget-backend/README.md), dùng HTTPS, widget và CRM cùng site, bật `COOKIE_SECURE=true`. BFF phục vụ cả `/qs-chat/` và `/api/chat/staff` cùng các đường dẫn con, proxy giữ SSE. Cần key riêng của `qs_crm_widget` trên đúng tenant và `CRM_REVIEW_ENABLED=true`. Chỉ thêm origin CRM chính xác vào `CRM_WIDGET_PARENT_ORIGINS`. Xóa danh sách và khởi động lại BFF để tắt tải SDK, bỏ key widget để tắt luôn các API staff.

Bản công khai còn chờ xác minh danh tính với CRM. BFF chuẩn hiện có adapter `CRM_WIDGET_IDENTITY_URL` để kiểm token. Nếu token chỉ phục vụ tool, cần một nguồn tin cậy khác để ràng buộc ID với phiên CRM. Chỉ kiểm origin không chứng minh ID của nhân viên. Chưa phát hành lên máy chủ thật.
