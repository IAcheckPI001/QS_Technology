# Đề xuất: agent CRM trả link mở thẳng trang CRM, không tải lại trang

Ngày: 2026-12-18. Luồng: crm-agent (backend), widget nhúng CRM (`src/embed/`, `src/components/Markdown.jsx`).
Nguồn vào: danh sách route do CRM cung cấp (`chatbot-deep-links.md`, lập 18/12/2026 từ `qs-crm-fe/src/routeTree.gen.ts`),
trace DEV (`qs_crm_dev.chat_history` và `chat_traces`), code hiện tại. Trạng thái: **đề xuất, chưa triển khai**.

## 1. Hiện trạng: hai lượt lỗi trên DEV

| Thời điểm (UTC) | Câu hỏi | `crm_query` đã chạy | Link agent trả | Link đúng theo danh sách CRM |
|---|---|---|---|---|
| 2026-12-18 07:12 | "trỏ link tới khách hàng có sđt: 0355676868" | `customers`, select `code, full_name, phone, main_phone`, lọc `phone eq` | `https://crm.qstechnology.vn/customers/C000404` | `/crm/customers/<uuid>` |
| 2026-12-18 07:19 | "trỏ link mở cuộc trò chuyện đó" | `chat_conversations`, select `id, kind, last_message_at` | `https://crm.qstechnology.vn/chat/conversations/59cdbe15-…` | `/erp/internal-chat?c=59cdbe15-…` |

Cả hai lượt đều tra đúng dữ liệu, nhưng link sai ở **cả ba phần**:

1. **Host do LLM bịa.** Agent không biết CRM đang chạy ở origin nào (DEV hay prod).
2. **Đường dẫn do LLM đoán.** Agent không có bản đồ route. Lượt khách hàng còn dùng `code` (`C000404`)
   thay vì UUID, vì `crm_query` không lấy cột `id`.
3. **Widget không điều hướng được trang cha.** Widget là iframe chạy trên origin của BFF
   (`widget.js` tạo `<iframe src=…/qs-chat/frame.html?parent=…>`). `Markdown.jsx` chỉ nhận link `http(s)`/`mailto`
   và mở tab mới. Đường dẫn tương đối (`/crm/...`) bị hiện thành chữ thường. Giao thức `postMessage` giữa
   frame và SDK hiện chỉ có `frame-ready`, `state`, `auth`, `logout`, `cleared`: không có lệnh điều hướng.
   Đội CRM quan sát trên DEV: bấm link thì cả trang ERP tải lại như F5, iframe bị tạo lại, chat mất trạng thái.
   Code trong repo này mở tab mới. Cần kiểm lại bản widget đang chạy trên DEV khi triển khai bước 2.

Kết luận: chỉ sửa prompt là không đủ. Kể cả khi LLM viết đúng `/crm/customers/<uuid>`, widget vẫn không mở được
trang mà không tải lại.

## 2. Nguyên tắc

- **LLM không bao giờ tự viết URL.** LLM chỉ chỉ ra *bản ghi nào* (bảng + id). Code dựng đường dẫn từ một
  bảng route cố định, lấy từ danh sách CRM cung cấp.
- **Id phải có bằng chứng.** Id dùng làm link phải xuất hiện trong output `crm_query` của lượt này hoặc trong
  `facts` của phiên, đúng loại bảng. Dùng lại cơ chế P4 (`reporting/raw/provenance.py`), như kiểm UUID trong filter.
- **Chỉ trả đường dẫn tương đối, không có host.** CRM tự điều hướng bằng router của mình, nên giữ phiên đăng nhập
  và không reload. Đây đúng là quy ước trong file của CRM.
- **Quyền do CRM quyết định.** `crm_query` chạy bằng token của nhân viên, nên id đọc được thường mở được trang.
  Nút thao tác trên trang do CRM ẩn/hiện theo mã quyền. Dịch vụ AI không sao chép bảng quyền của CRM.
- Thử nghiệm sau cờ, mặc định tắt (TR-16). Đổi định dạng câu trả lời và giao thức nhúng thì cập nhật tài liệu
  và test cùng lúc (TR-06).

## 3. Thiết kế đề xuất

```
Người dùng ─▶ agent ─crm_query (select có id)─▶ CRM
                 │
                 └─ trả lời có  [Mở khách C000404](crm:customers/<uuid>)
                                      │
   backend (sau bước LLM cuối) ───────┤ kiểm: bảng có trong bảng route? uuid có bằng chứng P4 đúng loại?
                                      │   đạt  → thay bằng  /crm/customers/<uuid>
                                      │   không → bỏ link, giữ chữ; trace invalid_links += 1
                                      ▼
   widget (iframe) ── Markdown: link bắt đầu bằng /crm/, /erp/, /notifications → nút điều hướng
                 └─ postMessage {type:'qs-chat:navigate', path} ─▶ widget.js (trang CRM)
                                      └─ onNavigate(path) do CRM truyền khi init → router.navigate, không reload
```

### 3.1 Bảng route (backend, code thuần)

File mới, ví dụ `app/modules/chatbot/reporting/raw/routes.py`: `bảng crm_query → mẫu đường dẫn + cột khóa`.
Đây là bản đồ đầu tiên, đối chiếu tên bảng trong `schema_index.py` với file của CRM:

| Bảng `crm_query` | Đường dẫn | Cột khóa | Ghi chú |
|---|---|---|---|
| `customers` | `/crm/customers/{id}` | `id` | Khách đã xóa mềm vẫn mở được (trang khóa thao tác) |
| `products` | `/crm/products/{id}` | `id` | |
| `product_items` | `/crm/product-items/{id}` | `id` | |
| `campaigns` | `/crm/campaigns/{id}` | `id` | |
| `support_cases` | `/crm/support-cases/{id}` | `id` | |
| `support_waiting_messages` | `/crm/waiting-messages/{id}` | `id` | CRM xác nhận: id của tin gốc, không phải id câu trả lời hay sự kiện |
| `chat_conversations` | `/erp/internal-chat?c={id}` | `id` | Ca lỗi thứ hai |
| `tasks` | `/erp/tasks?taskId={id}` | `id` | |
| `projects` | `/erp/projects?projectId={id}` | `id` | |
| `manufacturing_work_orders` | `/erp/manufacturing/work-orders/{id}` | `id` | |
| `boms` | `/erp/manufacturing/boms/{id}` | `id` | |
| `purchase_requisitions` | `/erp/procurement/purchase-requisitions/{id}` | `id` | |
| `purchase_orders` | `/erp/procurement/purchase-orders?poId={id}` | `id` | PO không có trang riêng |
| `goods_receipts` | `/erp/inventory/goods-receipts?receiptId={id}` | `id` | |
| `stocktakes` | `/erp/inventory/stocktakes?stocktakeId={id}` | `id` | |
| `suppliers` | `/erp/procurement/suppliers/{id}` | `id` | |
| `warehouses` | `/erp/inventory/warehouses/{code}` | `code` | CRM nhận mã kho hoặc UUID |
| `company_doc_nodes` | `/erp/manualhub/folders?nodeId={id}` | `id` | |
| `manualhub_documents` | `/erp/manualhub/detail/{id}` | `id` | |
| `organizations` | `/erp/agents/{id}` | `id` | CRM xác nhận: đại lý là `organizations` |
| `auth_users` | `/erp/users/{id}/edit` | `id` | Trang sửa, cần `user.update`. Đề xuất **không** link ở bản đầu |

Không link được trong bản đầu:
- `work_orders` (phiếu dịch vụ, `/crm/service-requests/*`): CRM xác nhận tính năng đã bỏ khỏi menu, ca hỗ trợ
  (`support_cases`) thay thế, Portal đã chuyển hướng sang `/portal/support-cases`. **Chatbot không link vào đây.**
  Không nhầm với `manufacturing_work_orders` (lệnh sản xuất), bảng này vẫn link bình thường.
- `/crm/waiting-messages/customer/{userId}` (mọi tin của một khách): khóa là `auth_users.id` của tài khoản khách,
  không phải `customers.id`. Một bảng `auth_users` lúc là nhân viên, lúc là khách, nên bảng route cần thêm ngữ cảnh.
  Để giai đoạn sau.
- `goods_issues`: CRM chưa có `?issueId=` (lỗ hổng 1 trong file CRM). Chỉ link danh sách `/erp/inventory/goods-issues`.
- Báo giá, hợp đồng, đơn bán (`/erp/sales/*`): **không có bảng tương ứng trong `schema_index.py`**, nên agent
  không tra được và không có id để link.
- Không link các route `/admin/*` (bản cũ), các trang chỉ chuyển hướng và các trang dữ liệu giả mà file CRM liệt kê.
- `/portal/*`: chỉ dành cho tài khoản khách. Widget hiện chỉ mở cho nhân viên (D-018), nên để sau.

Bảng này là dữ liệu cấu hình của luồng. Khi CRM đổi route, chỉ sửa file này và test của nó.

### 3.2 LLM chỉ ra bản ghi: cú pháp `crm:` thay cho tool mới

Đề xuất: guide của agent cho phép viết `[nhãn](crm:<bảng>/<id>)`. Sau bước LLM cuối, backend thay mỗi link
`crm:` bằng đường dẫn thật, hoặc bỏ link nếu không đạt kiểm tra. Cách này giống cách đang kiểm trích dẫn
`[S1]` (`invalid_citations` trong `agent/runner.py`).

So sánh hai cách:

| | A. Cú pháp `crm:` + hậu kiểm (đề xuất) | B. Tool mới `crm_link(table, id)` |
|---|---|---|
| Số bước LLM | Không thêm | Thêm một bước tool (~1–1,5 s theo đo 2026-12-11) |
| LLM bịa đường dẫn | Không thể: mọi `crm:` đều qua bảng route | Không thể |
| LLM bịa id | Bị chặn bởi kiểm tra P4 | Bị chặn bởi kiểm tra P4 trong tool |
| Thay đổi code | Hậu kiểm câu trả lời + guide | Tool, schema, đăng ký tool, guide |

Hai việc kèm theo để lượt như ca khách hàng ở trên chạy đúng:
- Guide `crm_query`: khi người dùng muốn link hoặc mở bản ghi, `select` phải có cột khóa (`id`, kho là `code`).
- Link chỉ ra chuỗi `/…`, không có host. Link `http(s)` trỏ vào chính CRM cũng bị bỏ, để không còn host bịa.

### 3.2a Nhiều bản ghi trong một câu trả lời

- Mỗi dòng một link, dùng id của đúng dòng đó. Backend kiểm từng link riêng: link sai chỉ mất link của dòng đó,
  các link khác giữ nguyên.
- Tối đa **20 link** mỗi câu trả lời, bằng một trang `crm_query`. Từ link thứ 21, backend giữ chữ và bỏ link
  (trace ghi lý do `limit`). Guide yêu cầu LLM nói rõ còn bao nhiêu dòng chưa hiện.
- Hỏi tiếp "mở khách thứ 2" dùng id trong `facts` của phiên, P4 đã coi đó là bằng chứng.
- Câu hỏi chỉ đếm hoặc nhóm (không có id) thì không có link từng bản ghi.

Khi một câu trả lời có link:

| # | Điều kiện | Không đạt thì |
|---|---|---|
| 1 | Bảng có trong bảng route (mục 3.1) | Bỏ link, lý do `no_route` |
| 2 | Id có bằng chứng P4 đúng loại: output `crm_query` lượt này, `facts` phiên, hoặc người dùng gõ | `unsourced` / `incompatible` |
| 3 | Kênh CRM và cờ `CRM_DEEP_LINKS_ENABLED` bật | Guide không nhắc `crm:`, mọi link `crm:` bị bỏ (`disabled`) |
| 4 | Chưa quá 20 link | `limit` |

Ngoài khung CRM (website, Workspace), widget hiện đường dẫn tương đối như chữ.

Có thể mở rộng sau (giai đoạn 4): link danh sách đã lọc khi có hơn 20 dòng hoặc câu hỏi chỉ đếm, ví dụ `/crm/customers?assignedSalesId=<id>&isNew=true`. Bộ lọc
cũng phải lấy từ danh sách tham số CRM công bố, giá trị id phải qua P4. CRM ghi rõ nhiều danh sách
(support-cases, orders...) chưa đưa bộ lọc lên URL (lỗ hổng 2), nên để giai đoạn sau.

### 3.3 Widget và SDK nhúng: điều hướng không reload

1. `Markdown.jsx`: thêm một nhánh cho link nội bộ. Giữ nguyên luật hiện tại cho `http(s)`/`mailto`.
   Link bắt đầu bằng `/` (không phải `//`) và nằm trong danh sách tiền tố `/crm/`, `/erp/`, `/notifications`
   sẽ hiện thành nút. Chỉ bật khi widget chạy trong khung CRM có prop `onNavigate`. Ở nơi khác (website,
   Workspace) link vẫn hiện như chữ.
2. `frame.jsx`: `onNavigate = (path) => notify('qs-chat:navigate', { path })`, gửi về đúng `host` như các tin khác.
3. `widget.js`: nhận `qs-chat:navigate` (đã kiểm `event.origin` và `event.source` như các tin khác), kiểm lại path
   (tiền tố cho phép, không có scheme, không quá 2048 ký tự). Sau đó:
   - gọi `onNavigate(path)` mà CRM truyền vào `QSChat.init({ user_id, token, onNavigate })`;
   - chưa truyền: phát `CustomEvent('qs-chat:navigate', { detail: { path }, cancelable: true })` trên `window`;
     nếu không ai `preventDefault`, dùng `location.assign(path)` (cùng origin CRM, có reload) để link vẫn chạy được.
   - Trên điện thoại widget đang toàn màn hình, nên thu nhỏ khung sau khi điều hướng.
4. Phía CRM (đội CRM đã đồng ý hướng này ngày 2026-12-18): nhận `qs-chat:navigate`, chỉ chấp nhận đường dẫn nội bộ
   (bắt đầu bằng `/`, không phải `//`) và chuyển trang bằng router, không tải lại nên chat giữ nguyên.
   CRM cũng ghi nhận hiện nay bấm link trong chat làm cả trang ERP tải lại như F5, iframe bị tạo lại và chat mất
   trạng thái. Cách gọn nhất, khoảng một dòng: `QSChat.init({ ..., onNavigate: (path) => router.navigate({ href: path }) })`.
   File CRM ghi chatbot "điều hướng bằng router". `routeTree.gen.ts` cho thấy CRM dùng TanStack Router, nên
   `navigate({ href })` nhận được chuỗi có query như `?c=`. Nếu CRM tự nghe `message` trên `window` thay vì dùng
   `onNavigate`, CRM phải kiểm `event.origin` là origin widget và `event.source` là iframe của widget. `widget.js`
   đã làm sẵn hai kiểm tra này, nên `onNavigate` vẫn là cách khuyến nghị.
5. Lỗi phía CRM, ghi nhận 2026-12-18: đổi ngôn ngữ đang gọi `logout()` rồi `init()`, nên mất phiên chat.
   Chỉ cần gọi `QSChat.updateAuth({ user_id, token, lang })`. Cùng `user_id` thì `widget.js` chỉ gửi lại `auth`,
   frame render lại với `key={user_id}` không đổi, nên giữ nguyên hội thoại.

Không cần BFF đổi gì: link là văn bản trong SSE `delta`/history, đi qua BFF như hiện nay.

### 3.4 Contract, cờ, trace

- Cờ `CRM_DEEP_LINKS_ENABLED` (mặc định `false`). Tắt cờ thì guide không nói về `crm:` và hậu kiểm bỏ mọi link `crm:`.
- `api_guidelines.md`: câu trả lời kênh CRM có thể chứa link Markdown tương đối `/crm/…`, `/erp/…`. Client hiển thị
  được thì điều hướng, không thì hiện chữ. **Không thêm SSE event mới.**
- `crm_widget_embed.md`: thêm `onNavigate`, tin `qs-chat:navigate` và sự kiện `qs-chat:navigate` trên `window`.
- Trace `agent.run`: `links` (số link đã dựng) và `invalid_links` (số link bị bỏ, kèm lý do `no_route`,
  `unsourced`, `incompatible`). Chỉ ghi tên bảng, không ghi id.

## 4. Các bước triển khai

| Bước | Việc | Ai | Kiểm |
|---|---|---|---|
| 0 | Đã xong 2026-12-18: CRM xác nhận `work_orders` (không link), `support_waiting_messages.id` (tin gốc), `organizations` (đại lý) và nhận `qs-chat:navigate`. Còn lại: CRM chọn `onNavigate` hay tự nghe `message`, sửa lỗi đổi ngôn ngữ | đội CRM | — |
| 1 | **Đã làm 2026-12-18** (cách A, chưa bật): `reporting/raw/links.py` (bảng route, hậu kiểm `crm:` bằng P4, guide), `crm_query` (`deep_links`, link trong bảng backend dựng khi có `id`), cờ `CRM_DEEP_LINKS_ENABLED`, trace `crm_links`/`crm_links_dropped`. Test `tests/chatbot/test_crm_links.py` | AI | Unit test: link đúng, bảng không có route, uuid không nguồn, sai loại (id `support_cases` gắn vào `customers`), link `http` bịa bị bỏ |
| 2 | **Đã làm 2026-12-18** (chưa deploy): `Markdown.jsx` + `internalPath.js`, `Chatbot.jsx`, `ChatbotWidget.jsx`, `frame.jsx` gửi thẳng `qs-chat:navigate` lên trang cha. CRM chọn tự nghe `message`, nên `widget.js` giữ nguyên. Phía ERP đã xong (9/9 test của CRM) | AI + đội CRM | Test đơn vị đạt. Chưa thử với ERP thật: cần deploy widget lên `dev-ai`, và backend phải trả link tương đối (bước 1) |
| 3 | CRM DEV thêm `onNavigate`; bật cờ trên crm-api DEV | đội CRM + Toma | Chạy lại hai câu ở mục 1 và khoảng 10 câu "mở/trỏ link …" trải các nhóm 1–10 trong file CRM |
| 4 (sau) | Link danh sách có bộ lọc; `goods_issues` khi CRM có `?issueId=`; bán hàng khi `crm_query` có bảng sales | — | — |

## 5. Rủi ro

- **Bảng route lệch với CRM** khi CRM đổi route: link mở trang 404 của CRM. Giảm rủi ro: test so bảng route với
  danh sách CRM. Về lâu dài, CRM nên xuất bảng này dạng JSON để hai bên dùng chung.
- **LLM quên `select id`**: link bị bỏ và câu trả lời chỉ còn chữ. Khi đó agent phải nói được là không tạo được
  link, không im lặng bỏ. Đo bằng `invalid_links` trong trace.
- **Nhân viên thiếu quyền trang**: CRM hiện trang báo không có quyền. Chấp nhận được ở bản đầu, vì dữ liệu đã
  đọc được bằng chính token của người đó.

## 6. Câu hỏi mở

1. Chọn cách A (`crm:` + hậu kiểm) hay B (tool `crm_link`)? Đề xuất A.
2. CRM đã đồng ý điều hướng bằng router. Còn chọn: truyền `onNavigate` vào `QSChat.init` (khuyến nghị) hay tự nghe `message`.
3. Có link trang sửa người dùng (`/erp/users/{id}/edit`) không? Đề xuất không, ở bản đầu.
