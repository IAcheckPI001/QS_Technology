# Luồng workspace-ui (`src/workspace/`)

Thiết kế của luồng. Sửa khi thiết kế đổi; trạng thái ghi ở [STATE.md](STATE.md), lịch sử
ghi ở [LOG.md](LOG.md). Giới hạn: 200 dòng.

## Phạm vi

Trong Workspace dev trên localhost, AppShell truyền email của người có quyền `flows:test`
để mở [bộ chọn kênh thử](../website-qa/README.md#thử-ba-nút-trên-máy-phát-triển).
Hai vai mặc định dùng API D-016. Bật [PostgreSQL tạm](../../reports/review_lab_2026-12-15.md)
để hỏi và học qua kho riêng. Đổi tài khoản khởi tạo lại widget.

Giao diện **QS AI Workspace** cho admin, kỹ thuật viên, reviewer:
- lịch sử hội thoại, chi tiết, diễn biến xử lý;
- kho tài liệu và duyệt đoạn;
- khóa dịch vụ AI;
- tài khoản, đăng nhập.

Yêu cầu, quyết định (Q1–Q27) và kế hoạch theo giai đoạn nằm ở
[FRONTEND_REQUIREMENTS.md](../../FRONTEND_REQUIREMENTS.md); giao diện chuẩn là canvas mock
version 47.

Luồng này **không** gồm:
- widget chat cho khách (`src/chatbot/`, `widget-backend/`, luồng website-qa);
- API backend: route mới thuộc chat-platform và luồng tương ứng.

## Điểm vào

| Loại | Vị trí | Ghi chú |
|---|---|---|
| Route `/*` | `src/App.jsx` → `src/workspace/WorkspaceApp.jsx` | Workspace mới |
| Route `/legacy/*` | `src/pages/SupportWorkspace.jsx` | Bản cũ, xoá ở GĐ 6 |
| Dev server | `npm run dev` (5173), preview worktree `.claude/vite.worktree.config.js` (5174, bật dữ liệu giả) | Vite proxy `/workspace`, `/chatbot` → `:8000`, `/api` → `:8787` |

## Cấu trúc

| Vùng | File | Vai trò |
|---|---|---|
| Khởi tạo | `WorkspaceApp.jsx` | Providers (Toast, Auth), định tuyến, chặn route theo quyền |
| Cấu hình, chữ | `config.js`, `strings.vi.js`, `styles/tokens.css` | Biến môi trường; chuỗi tiếng Việt; token màu Q21 và đặt lại CSS chung trong `.ws-root` |
| API | `api/client.js`, `api/errors.js`, `api/<tài nguyên>.js`, `api/fixtures/` | `fetch` + cookie + CSRF; `ApiError` theo `kind`; mỗi tài nguyên một file; dữ liệu giả |
| Đăng nhập | `auth/` | `AuthProvider` (`/me`, 401 → `/login?next=`), `RequireAuth` (kể cả bắt đổi mật khẩu), `RequirePermission`, `can()`, `safeNext()` |
| Màn đăng nhập | `features/auth/` | `/login` (M1), `/change-password`, `/reset-password?token=`; luật mật khẩu và câu báo lỗi ở `authMessages.js` |
| Màn hội thoại | `features/conversations/` | `/conversations` (danh sách), `/conversations/:sessionId` (chi tiết, 2 khung tự cuộn), `…/turns/:historyId/trace` (diễn biến); `traceModel.js` đọc trace (cây span, nhãn tiếng Việt, bước lỗi gốc, chặn/ngắt/lỗi công cụ) |
| Diễn biến dạng sơ đồ | `features/conversations/traceGraphModel.js`, `TraceGraph.jsx`, `StepDetail.jsx`, `stepKinds.js` | Mock 4e/M4e, mặc định Sơ đồ (nút Sơ đồ \| Danh sách). Model thuần dựng node/cạnh/khung từ trace: dòng chính = con trực tiếp của gốc, bước phiên ẩn mặc định, bước chuẩn của quy trình (`FLOW_STEPS`, theo thuộc tính `flow` của span gốc) thiếu → node "Chưa chạy" + đường vòng, vòng trợ lý CRM theo `step`; chia thuộc tính thành đầu vào/đầu ra theo tên khoá. `TraceGraph.jsx` dùng `@xyflow/react`, tải lười (chunk riêng); máy tính kéo nền/kéo bước/thu phóng, điện thoại sơ đồ dọc chỉ bấm (sheet chi tiết). Thêm span mới ở backend: thêm nhãn ở `strings.vi.js` (`trace.spans`, `trace.attr`), thêm bước chuẩn ở `FLOW_STEPS` nếu là bước bắt buộc |
| Quản lý luồng | `features/flows/FlowStudioPage.jsx`, `flowRunModel.js`, `flows.module.css`; `api/flowTests.js` | Mock 8/M8, D-016. Route `/flows` (tải lười, quyền `flows:test`, chỉ có khi `FLOW_TEST_UI`). Chọn Website \| CRM, gửi lượt thử qua `POST /workspace/flow-tests/{website,crm}` (SSE `span`/`delta`/`done`/`error`); `flowRunModel.js` dựng trace tạm từ event `span` rồi vẽ bằng chính `TraceGraph` (node Chờ → đang chạy → xong/lỗi, gói dữ liệu chạy trên cạnh, theo bước đang chạy, xong thì vừa khung). Nhật ký sự kiện, Chi tiết bước, Dừng (huỷ request), Phiên mới. Ở màn này `AppShell` thu gọn thanh bên (không ghi `localStorage`), ẩn nút chat thử; điện thoại ẩn thanh trên và thanh dưới, tab Chat \| Sơ đồ \| Nhật ký. Lịch sử hội thoại có ô "Hiện lượt kiểm thử" (`origin=all`) và nhãn "Kiểm thử" |
| Tiện ích | `utils/format.js` | Ngày giờ theo giờ Việt Nam, thời lượng, số; `askedAt` = `created_at − latency_ms` (19.2 W3) |
| Hook | `hooks/` | `useResource`, `useCursorList` (Q26), `useUrlFilters`, `useLocalStorage` |
| Component | `components/` | `ui.jsx` (Button, IconButton, Badge, Card, TextField, PasswordField, SelectField, EmptyState, Skeleton, ErrorBanner, LoadMore, PageHeader), `Modal`, `ConfirmDialog`, `toast/` |
| Khung | `layout/` | `AppShell` (sidebar Q22, thanh trên + thanh dưới ≤ 720px, widget chat thử), `navItems.js` |
| Trang | `pages/` | 404, Không đủ quyền, màn chưa dựng |
| Màn nghiệp vụ | `features/<màn>/` | Mỗi màn một thư mục (trang, hook, CSS, test) |

## Contract

API backend: [api_guidelines.md](../../api_guidelines.md).
- **Lỗi:** `{"detail": {"code", "message"}}` + header `X-Request-ID`. `api/errors.js` chuyển thành `ApiError.kind`: `network | unauthorized | forbidden | not_found | validation | conflict | server | aborted`.
- **Đăng nhập (B1, chưa có backend; frontend giả định, chốt khi làm B1):**

  | Route | Body → kết quả | Lỗi giao diện xử lý |
  |---|---|---|
  | `GET /workspace/auth/me` | → `{ user }` | 401 = chưa đăng nhập; 404 = máy chủ chưa có B1 |
  | `POST /workspace/auth/login` | `{ email, password }` → `{ user }` | 401 `invalid_credentials`; 423 `account_locked` + `locked_until`; 403 `account_disabled` |
  | `POST /workspace/auth/logout` | → 204 | |
  | `POST /workspace/auth/change-password` | `{ current_password, new_password }` → `{ user }` | 400 `invalid_current_password`; 422 `password_too_short`, `password_equals_email`, `password_reused`; 401 = hết phiên |
  | `POST /workspace/auth/password-reset/verify` | `{ token }` → `{ email }` | `reset_token_invalid` (hoặc `_expired`, `_used`) |
  | `POST /workspace/auth/password-reset` | `{ token, new_password }` → 204 | như trên + lỗi mật khẩu 422 |

  `user` = `{ id, email, display_name, role, permissions[], must_change_password }`. Trường thêm của lỗi
  nằm trong `detail` cạnh `code`, `message`. Cookie phiên HttpOnly; CSRF đọc từ cookie `ws_csrf`, gửi lại
  qua header `X-CSRF-Token`. Token đặt lại đi trong body POST, không đi trong đường dẫn API.
- **Hội thoại (có sẵn):** `GET /chatbot/conversations`, `/chatbot/sessions/{id}/history`, `/retrieval`, `/trace`. Chưa phân trang: `conversationsApi.listPage` tải đủ một lần mỗi bộ lọc rồi cắt 25 dòng ở trình duyệt, trả cùng dạng `{ items, next_cursor, total }` như sau B2.
- **Hội thoại sau B2/B5 (chưa có backend):** đặc tả ở [FRONTEND_REQUIREMENTS.md mục 19](../../FRONTEND_REQUIREMENTS.md): lọc và tìm trên toàn bộ dữ liệu, phân trang con trỏ `limit` + `cursor` → `next_cursor` (Q26), endpoint chỉ số cùng bộ lọc, retrieval theo `history_id`. Không gửi `limit` thì API trả như cũ cho `/legacy`.

## Bất biến của luồng

- Màn hình không gọi `fetch`/`axios` trực tiếp, chỉ qua `api/<tài nguyên>.js`. Không dùng `axios` trong Workspace (gói có cảnh báo bảo mật, 2026-11-18).
- Dependency runtime của Workspace: `react-router-dom`, `lucide-react`, `react-markdown`/`remark-gfm`, `@xyflow/react` (chỉ màn Diễn biến và Quản lý luồng, tải lười; D-016). Thêm gói mới phải hỏi (TR-08).
- Kiểm **quyền** bằng `can(user, permission)`, không kiểm tên vai trò.
- Tìm và lọc chạy ở server trên toàn bộ dữ liệu; danh sách dài phân trang con trỏ (Q26).
- Lớp phủ (cửa sổ, sheet, dropdown) bắt phím trên chính nó, giữ focus bên trong, trả focus khi đóng.
- Không lộ chữ kỹ thuật cho người dùng không chuyên kỹ thuật: thông số kỹ thuật nằm trong phần "Chi tiết kỹ thuật" (Q23, Q27).
- Dữ liệu giả chỉ bật khi chạy dev; màn chạy trên dữ liệu giả không được báo là xong (TR-10).
- Một bộ component đáp ứng mọi cỡ màn, không làm app điện thoại riêng; ≤ 720px là bố cục điện thoại.

## Cấu hình

| Biến hoặc file | Mặc định | Tác dụng |
|---|---|---|
| `VITE_WORKSPACE_API_URL` | rỗng (cùng origin) | Gốc URL dịch vụ AI; để trống để cookie đi cùng domain |
| `VITE_WORKSPACE_FIXTURES` | tắt | Chỉ khi chạy dev. `1`: mọi vùng dùng dữ liệu giả; danh sách vùng như `auth` hoặc `auth,conversations`: chỉ các vùng đó (vd `auth` để đăng nhập giả mà hội thoại đọc backend :8000 thật). Kịch bản đăng nhập ghi ở `api/fixtures/auth.js` và hiện dưới màn đăng nhập. Chọn nguồn phải viết `import.meta.env.DEV && fixturesFor(…)` để bản production bỏ hẳn dữ liệu giả |
| `VITE_FLOW_TEST_ENABLED` | tắt (dev luôn bật) | `true`: bản build có mục và route Quản lý luồng (`FLOW_TEST_UI`). Backend cũng phải bật `FLOW_TEST_ENABLED` |
| `VITE_CRM_TEST_TOKEN`, `VITE_CRM_TEST_USER_ID` | rỗng, `employee_test_001` | Token đăng nhập CRM và mã nhân viên cho lượt thử CRM. Token đổi mỗi lần đăng xuất/đăng nhập CRM, cập nhật tay. Biến `VITE_*` nằm trong bundle trình duyệt: **chỉ đặt ở `.env` máy kiểm thử**, không đặt khi build bản phục vụ |
| `localStorage['ws.sidebarCollapsed']` | `false` | Sidebar thu gọn (Q22) |

## Test và eval

Từ thư mục gốc repo:

```powershell
npm test          # Vitest + Testing Library (jsdom)
npm run lint
npm run build
```

Test đặt cạnh code (`*.test.js(x)`); `src/workspace/test/setup.js` dọn DOM sau mỗi test.

## Ranh giới với luồng khác

- **Widget chat:** dùng lại `src/components/ChatbotWidget.jsx` làm nút chat thử, không sửa.
- **Backend:** mỗi giai đoạn cần một việc backend (B1, B2, B5, B6, B7), làm ở chat-platform và các luồng liên quan.
- **Cây mục ở màn duyệt tài liệu:** phụ thuộc chất lượng `section_path` của doc-ingest (lỗi T-07).

## Tài liệu sâu hơn

- [FRONTEND_REQUIREMENTS.md](../../FRONTEND_REQUIREMENTS.md): mục 13 (quyết định), 14 (đăng nhập), 15 (backend tài liệu), 18 (kế hoạch).

- Quản lý luồng hiển thị nguồn và ảnh khi API thử trả event `sources`.

### DEV /workspace/

Dockerfile.widget build với base /workspace/, VITE_WORKSPACE_API_URL=/workspace/api, VITE_DEV_BASIC_AUTH=true và VITE_FLOW_TEST_ENABLED=true. BrowserRouter dùng BASE_URL. Form /workspace/login dùng tài khoản Workspace DEV riêng hoặc tên đăng nhập và mật khẩu của /demo. Chỉ dịch vụ DEV xử lý [phiên](../../api_guidelines.md#phiên-workspace-dev), chưa có B1. Trang đăng nhập, HTML và assets tải trước khi xác thực, API hội thoại và luồng yêu cầu cookie.

Sau đăng nhập, DevCrmWidget tải /qs-chat/widget.js một lần rồi gọi QSChat.init với ID workspace-dev-staff. SDK yêu cầu chuỗi token nên truyền UUID ngẫu nhiên. BFF DEV bỏ giá trị này trước khi gọi AI cho nhân viên thường. Nút chat nổi ở góc phải, ẩn trên /flows để không che trình chạy độc lập. Đăng xuất dừng phiên Workspace và gọi QSChat.logout. Xem [quy tắc triển khai](../../rules/deploy-rules.md).
