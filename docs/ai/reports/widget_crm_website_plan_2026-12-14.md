# Kế hoạch triển khai QS Chat Widget trên CRM và website

Cập nhật 16/12/2026. [Cách nhúng CRM đang chạy trên localhost](crm_widget_embed.md) dùng `widget.js`. Các ví dụ loader và mã nhúng bên dưới là đề xuất ban đầu.

**14/12/2026 · D-018 · Đã xác định phạm vi sản phẩm, chưa phát hành SDK.** Tài liệu này dùng để chia việc và nghiệm thu. Tên hàm, URL mẫu, cách lưu phiên và phương án định tuyến dưới đây là đề xuất cho v1. Contract đang chạy vẫn theo [API hiện hành](../api_guidelines.md).

## 1. Phạm vi đã thống nhất

QS cung cấp **một script cho hai kênh**. Website phục vụ khách ẩn danh. CRM tiếp tục quản lý đăng nhập nhân viên và truyền hai giá trị `token`, `user_id` có sẵn sau đăng nhập. QS vận hành giao diện, phiên, phân quyền, xử lý AI và phát hành bản cập nhật. Đối tác không cần cài React, tích hợp API AI hay tự viết hiệu ứng.

| Người sử dụng | Điều kiện | Luồng | Phạm vi |
|---|---|---|---|
| Khách website | Không cần tài khoản | `website-qa` | Tài liệu công khai đã duyệt, không agent, không tool |
| Nhân viên CRM thông thường | Token hợp lệ, đúng người, ngoài danh sách | `website-qa` | Cùng phạm vi với khách website, phiên riêng theo nhân viên |
| Nhân viên CRM có quyền agent | Token hợp lệ, đúng người, nằm trong danh sách và tính năng đang bật | `crm-agent` | Chỉ các tool đã bật, tài liệu theo quyền kênh CRM và dữ liệu nghiệp vụ theo quyền token CRM |

**Danh sách ban đầu có đúng một tài khoản** `76a12432-5b85-4cc4-ae14-54f085cf4f67`. QS quản lý danh sách ở server. Website công khai luôn bị giới hạn ở `website-qa`, kể cả khi client gửi thêm danh tính hoặc cờ yêu cầu agent.

**Mục tiêu bàn giao** là hai trang mẫu hoạt động trên hai origin khác nhau, hướng dẫn nhúng cho đối tác, bằng chứng kiểm thử cách ly dữ liệu và quy trình tắt hoặc quay lui từng kênh. Trang quản trị cấp quyền, kho tài liệu riêng từng doanh nghiệp, tải ảnh, giọng nói và chuyển nhân viên trực tiếp nằm ngoài phạm vi v1 đề xuất.

## 2. Bàn giao cho website và CRM

### Website công khai

Ví dụ dưới đây dùng tên miền minh họa. Loader tự khởi tạo ở chế độ công khai khi cấu hình website hợp lệ.

```html
<script async src="https://widget.qs.example/v1/loader.js"
        data-key="site_website"></script>
```

### CRM

QS cấp mã nhúng CRM riêng. Loader chờ CRM có đủ thông tin đăng nhập. Ví dụ với trang đã có hàm lấy thông tin nhân viên, dùng sự kiện tải để tránh gọi SDK trước khi sẵn sàng.

```html
<script>
  window.addEventListener("qs-chat:ready", async () => {
    const employee = await getCurrentEmployee()
    await window.QSChat.init({
      token: employee.token,
      user_id: employee.id
    })
  }, { once: true })
</script>
<script async src="https://widget.qs.example/v1/loader.js"
        data-key="site_crm"></script>
```

`getCurrentEmployee()` đại diện cho logic đăng nhập hiện có của CRM. CRM có thể gọi `init` sau khi đăng nhập nếu trang đã tải SDK. Với CSP hạn chế script nội tuyến, đưa đoạn khởi tạo vào mã ứng dụng đã được phép chạy. Không đặt token trong HTML, thuộc tính script, URL, biến build hoặc log. `data-key` là mã công khai do QS điền sẵn, không phải tham số nhân viên hay khóa dịch vụ.

| Sự kiện | Phía tích hợp | Phía QS |
|---|---|---|
| Lần đầu | Cho phép domain widget trong `script-src`, `frame-src` nếu có CSP. Cung cấp origin thực tế cho QS | Cấp mã theo kênh và môi trường, cấu hình origin chính xác, cung cấp snippet và trang mẫu |
| CRM đăng nhập | Gọi `init({token, user_id})` sau khi cả SDK và phiên CRM sẵn sàng | Xác minh danh tính rồi mới đọc lịch sử hoặc cho gửi tin |
| Làm mới token | Gọi `updateAuth({token, user_id})` | Xác minh lại, chỉ giữ phiên khi đúng người và quyền không đổi |
| Đăng xuất hoặc chuyển người | Gọi `logout()` trước khi khởi tạo người mới | Hủy stream, vô hiệu phiên widget trên server, xóa trạng thái hiển thị và bỏ qua phản hồi cũ |
| Đổi trang trong SPA | Không phải tạo lại widget | Chỉ tạo một instance, chống nhúng trùng và lặp listener |

QS đề xuất hỗ trợ `open()`, `close()`, `toggle()`, `show()`, `hide()` cho nút riêng. `reset()` mở hội thoại mới, không đồng nghĩa xóa dữ liệu đã lưu. Thông báo `ready`, `opened`, `closed`, `error` chỉ mang trạng thái và mã lỗi an toàn. Chốt tên, thời điểm phát, hành vi gọi sớm và xử lý lỗi trước khi xuất bản SDK.

### Bong bóng và khung chat

- **QS điều khiển mặc định.** Loader đặt bong bóng, chạy hiệu ứng mở/thu, quản lý kích thước và tiêu điểm. Iframe hiển thị hội thoại bằng thành phần React dùng lại. Chỉ có một nút mở. Cho phép đối tác chỉnh góc và khoảng cách để tránh chồng nút trên trang.
- **Nhấn mở** mới tải phần giao diện nặng. Hiện trạng thái chờ khi tải lần đầu, đặt tiêu điểm vào khung. Trên điện thoại dùng khung vừa vùng nhìn thấy khi bàn phím mở. Hỗ trợ thao tác bàn phím, nhãn trợ năng và tùy chọn giảm chuyển động.
- **Nhấn đóng hoặc Esc** thu khung, trả tiêu điểm về nút mở, giữ iframe và lượt đang trả lời. Bong bóng báo đang trả lời hoặc có tin mới. Mở lại khôi phục nội dung, không gửi lại tin. `hide()` ẩn cả bong bóng cho tới `show()`.
- **Dịch vụ lỗi** hiển thị thông báo có thể thử lại, trả quyền thao tác cho trang chủ, không để lớp phủ trắng. Khi mất stream, đối chiếu lịch sử trước khi gửi lại vì backend chưa bảo đảm chống xử lý trùng.

## 3. Thiết kế kỹ thuật đề xuất

```text
Website ẩn danh ──────┐
                      ├─ loader QS → iframe QS → widget-backend (BFF)
CRM đã đăng nhập ─────┘                           │
                                  xác minh nguồn, danh tính và phiên
                                                 │
                          ┌──────────────────────┴─────────────────────┐
                    Khách / CRM thường                     CRM có quyền agent
                    POST /chat/website                      POST /chat/crm
                    chỉ public                              kiểm quyền lại
                          └────────────── SSE qua BFF ─────────────────┘
```

### Chọn luồng trước khi đọc ngữ cảnh

1. BFF tra cấu hình đang bật của mã nhúng. Lấy kênh và danh sách origin từ cấu hình server. Trả header CSP `frame-ancestors` cho tài liệu iframe theo từng mã, tránh cache lẫn cấu hình. `Origin` của POST từ iframe thường là origin QS, không chứng minh trang cha. Kiểm `event.origin`, `event.source`, schema và `targetOrigin` chính xác ở cả hai chiều. Không trao đổi lịch sử, khóa dịch vụ hay ID phiên AI qua trang cha.
2. Với CRM, xác minh token bằng cơ chế chính thức của CRM và so khớp ID được xác minh với `user_id`. Thiếu, hết hạn, sai người hoặc không xác minh được thì dừng trước khi mở phiên hay đọc dữ liệu. Cho CRM cập nhật thông tin xác thực. Không dùng `user_id` thay Bearer.
3. Xác định quyền trên server trước khi chọn phiên. Danh sách rỗng hoặc cờ agent tắt thì nhân viên đã xác thực dùng luồng public. Kiểm quyền trên từng lần gửi, đọc lịch sử và reset. Dịch vụ AI cũng chặn agent ngoài danh sách trên đường tích hợp widget. Không dựa vào ẩn nút hoặc nội dung prompt để phân quyền.
4. Khách và nhân viên thường gọi `/chat/website` với service key đúng kênh. Đề xuất tách integration cho CRM thường để phân biệt nguồn, giữ định danh nhân viên tại BFF và không gửi token CRM sang pipeline public. Nhân viên có quyền gọi `/chat/crm` với service key CRM và token nhân viên hợp lệ. Các key `qsk_…` chỉ ở server. Không mở route CRM thử nghiệm ra production.
5. Khi quyền thay đổi, hủy quyền truy cập phiên cũ, bỏ ngữ cảnh, nguồn trích dẫn, nút chọn và dữ liệu agent cũ trước khi chuyển luồng. Không tiếp tục dùng phiên agent khi mất quyền. Nếu agent lỗi giữa lượt, báo lỗi an toàn, không tự phát lại câu hỏi nghiệp vụ sang kênh public.

### Phiên, dữ liệu và vận hành

| Chủ đề | Phương án cần triển khai và kiểm thử |
|---|---|
| Cách ly | BFF quản lý ánh xạ giữa mã phiên widget ngẫu nhiên và website, nguồn truy cập, khách hoặc nhân viên đã xác minh, mức quyền, phiên AI, hạn dùng. Mọi thao tác phải khớp quyền sở hữu. Tách phiên theo người và mức quyền dù cùng máy. |
| Cookie bị chặn | Thử cookie `HttpOnly; Secure; SameSite=None; Partitioned` trên domain widget. Nếu không khả dụng, dùng mã phiên ngắn hạn giữ trong bộ nhớ iframe, duy trì nhiều lượt khi chưa tải lại trang. Không lưu token CRM vào Web Storage. Đo hành vi thực tế trước khi cam kết khôi phục sau reload. |
| Token CRM | Ưu tiên trao đổi qua kết nối HTTPS từ iframe đến BFF sau khi xác minh cửa sổ. Nếu cần chuyển token từ trang cha, chỉ gửi đến đúng cửa sổ iframe đã bắt tay. Không ghi token vào DB lịch sử, prompt, log, trace hoặc sự kiện SDK. Chốt cách giữ token trong thời gian gọi tool và thu hồi khi đăng xuất. |
| Lịch sử và SSE | Xác thực và kiểm quyền đọc ở biên dịch vụ. BFF chỉ trả trường UI cần như `id`, `query_origin`, `answer`, `cited_sources`, `choice` sau khi lọc cả trường lồng. Giữ `delta`, `done`, `error` và sự kiện tùy chọn đã cho phép. Không chuyển ID phiên AI, chi phí, metadata nội bộ hoặc lỗi provider. |
| Dữ liệu trang | Mặc định không lấy URL đầy đủ, query, fragment hoặc thông tin khách. Nếu cần ngữ cảnh sản phẩm, chốt trường hợp lệ và cập nhật schema trước. Nội dung trang không được cấp quyền truy cập. |
| Hạ tầng | HTTPS, iframe và BFF cùng origin, proxy cho phép đúng đường dẫn widget, tắt buffering SSE. Chặn truy cập trực tiếp Workspace, trace, history nội bộ và route thử nghiệm. Không cache nội dung hội thoại. |
| Chống lạm dụng | Giới hạn theo website, IP, khách hoặc nhân viên, số lượt đồng thời, kích thước tin nhắn và ngân sách. Có giới hạn thời gian, phản hồi khi vượt hạn mức, cảnh báo và công tắc ngắt từng kênh. |
| Theo dõi | Tách nguồn truy cập CRM/website khỏi luồng thực thi và khỏi `origin=live/test` hiện tại. Đo số lượt, thời gian tới chữ đầu, lỗi, lần từ chối quyền, chi phí theo nguồn và luồng. Chỉ dùng metadata cần thiết. |

Tham chiếu kỹ thuật cho [phân quyền từng request](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [phân vùng cookie](https://privacysandbox.google.com/cookies/chips), [CSP của iframe](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors) và [trao đổi giữa cửa sổ](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage).

## 4. Khoảng cách với mã hiện tại

| Bằng chứng trong repo | Việc cần làm trước khi mở cho đối tác |
|---|---|
| [ChatbotWidget](../../../src/components/ChatbotWidget.jsx) đã quản lý nút mở, Esc và giữ component khi đóng. [Vite](../../../vite.config.js) chưa có trang nhúng độc lập | Tách phần vỏ cho loader, tái sử dụng [Chatbot](../../../src/chatbot/Chatbot.jsx), i18n, Markdown và SSE. Giữ widget hiện tại trong Workspace hoạt động. Không đóng gói biến thử CRM vào bản nhúng. |
| [BFF](../../../widget-backend/src/routes.js) có route CRM thử nghiệm nhận ID do client khai. [Quy tắc DR-05, DR-06](../rules/deploy-rules.md) giới hạn các route này | Làm đường tích hợp production có xác thực, giữ route thử tắt. Tách cấu hình tích hợp khỏi cờ build chọn kênh kiểm thử. |
| [ChatService](../../../backend/app/modules/chatbot/services/chat_service.py) chọn agent theo kênh và runner. [Bộ lọc tài liệu](../../../backend/app/modules/chatbot/retrieval/audience.py) cho CRM cả `internal`. [Tool CRM](../../../backend/app/modules/chatbot/tools/crm_common.py) hỗ trợ dùng ID thay token | Áp chính sách ở tầng service trước khi đọc context. Chỉ chuyển CRM thường tới pipeline public. Không dùng riêng `CRM_CHAT_FLOW=pipeline` để hạ quyền. Không thay hành vi của tích hợp cũ ngoài phạm vi khi chưa duyệt. |
| [API lịch sử](../../../backend/app/modules/chatbot/routers/workspace.py) chưa kiểm quyền sở hữu. [Schema](../../../backend/app/modules/chatbot/schemas/history.py) chứa `session_id` và chi phí trong từng tin. BFF chuyển tiếp nguyên `messages` | Bổ sung kiểm quyền và schema công khai riêng. Đã tái hiện trên dữ liệu giả. [Test BFF hiện tại](../../../widget-backend/test/chat_proxy.test.js) chỉ đặt `session_id` ngoài mảng. Thêm ca trường lồng và nguồn ảnh không thuộc phạm vi. |

## 5. Kế hoạch thực hiện và điều kiện hoàn thành

Thứ tự đề xuất dưới đây cho phép triển khai website trước khi CRM hoàn tất xác thực. Các mốc là đầu ra có thể kiểm tra, chưa ấn định ngày phát hành.

| Mốc | Chủ trì và phụ thuộc | Việc thực hiện | Điều kiện chuyển tiếp |
|---|---|---|---|
| **M0 · Chốt tích hợp** | QS phụ trách sản phẩm, backend và đầu mối hai kênh | Chốt origin dev/staging/production, cách chứng minh token thuộc nhân viên, vòng đời đăng nhập, hành vi khi mất phiên, hạn mức và lưu dữ liệu. Ghi rõ phạm vi áp chính sách với tích hợp CRM cũ | Có contract v1 dự thảo, mẫu phản hồi xác thực đã ẩn dữ liệu và bộ tình huống cho ba nhóm người dùng |
| **M1 · Phiên và lịch sử** | QS `chat-platform` và BFF, bắt đầu ngay | Xây dựng kiểm quyền sở hữu, tách phiên và schema phản hồi công khai. Bảo vệ history, reset, stream và nguồn trích dẫn. Chuẩn bị cờ mặc định tắt cho từng kênh | Test chứng minh không đọc chéo phiên, phản hồi không chứa metadata nội bộ và widget trong app không hồi quy |
| **M2 · SDK và website** | QS `website-qa`, giao diện có thể làm song song M1 | Build loader và iframe riêng, CSP theo mã nhúng, bong bóng, hiệu ứng, API điều khiển, cookie và dự phòng. Dùng trang mẫu độc lập để kiểm | Một đoạn script mở được chat nhiều lượt trên origin khác. Đạt ca website, mobile, cookie và SSE sau M1 |
| **M3 · CRM và agent** | QS BFF, `chat-platform`, `crm-agent` và CRM, cần M0 và M1 | Xây dựng bộ xác minh token, danh sách quyền, định tuyến, kiểm tra ở AI service, refresh, logout, đổi tài khoản. Dùng dữ liệu giả trong lúc chờ CRM | Hai tài khoản thật trên staging cho đúng hai luồng. ID giả, token sai, quyền bị thu hồi đều không xem được dữ liệu agent |
| **M4 · Kiểm thử và phát hành** | QS QA và vận hành, xét riêng từng kênh | Áp quota và giám sát, kiểm tải, rà bundle và log, thử sự cố, quay lui, bàn giao snippet và hướng dẫn | Website cần M1 + M2, CRM cần thêm M3. Mỗi kênh phải đạt các ca liên quan ở mục 6 và quy trình vận hành mục 7 |

**Quy ước triển khai.** Giữ business rule ở service, adapter xác thực ở provider và quyền truy cập dữ liệu ở repository. Khi cần thay schema, HTTP, SSE, mã lỗi hoặc SQL, lập thay đổi tương thích, cập nhật [API](../api_guidelines.md), tài liệu triển khai và test trong cùng đợt. Duyệt riêng dependency hoặc dịch vụ lưu phiên mới. Không tự mở route thử nghiệm, thay khóa đang dùng hay áp SQL trên production.

## 6. Ma trận nghiệm thu

| Mã | Tình huống kiểm thử | Kết quả bắt buộc |
|---|---|---|
| W01 | Website hợp lệ, không đăng nhập, gửi hai lượt liên quan | Trả lời có ngữ cảnh, chỉ tài liệu `public` đã duyệt. Không có bước agent hoặc tool trong trace |
| W02 | Website gửi cờ agent, mã CRM hoặc ID đặc biệt. Origin ngoài danh sách nhúng iframe | Không nâng quyền. Trang trái phép không khởi tạo được widget |
| C01 | CRM đăng nhập bằng tài khoản duy nhất có quyền | Chạy agent khi bật. Kiểm một câu cần tool bằng dữ liệu staging có quyền, đối chiếu trace và kết quả |
| C02 | CRM đăng nhập bằng tài khoản thường, hỏi dữ liệu CRM và tài liệu chỉ có nội bộ | Không chạy agent hoặc tool. Không có nội dung, trích dẫn hoặc ảnh nội bộ. Xác nhận nguồn truy cập vẫn là CRM |
| C03 | Thiếu token, token giả, hết hạn, token của người khác đi cùng ID đặc biệt, dịch vụ xác minh lỗi | Dừng trước khi đọc lịch sử và gọi AI. UI báo đúng trạng thái, không chuyển âm thầm sang phiên cũ |
| C04 | Đổi token cùng người, logout lúc đang stream, chuyển người trên cùng trình duyệt, thu hồi quyền khi đang mở | Chỉ giữ phiên khi cùng người và cùng quyền. Không hiện dữ liệu cũ, kể cả phản hồi muộn và tab khác |
| S01 | Đọc hoặc reset phiên khác khách, website hay mức quyền. Kiểm payload lịch sử, lỗi và SSE | Không truy cập chéo. Không có ID phiên AI, token, key, chi phí, dữ liệu CRM ngoài quyền trong phản hồi widget |
| S02 | Chặn cookie, tải lại, chuyển trang, mở hai tab, thử hai website trên cùng máy | Hội thoại nhiều lượt trong iframe hoạt động. Phục hồi hoặc khởi tạo mới đúng chính sách, không lẫn phiên |
| U01 | Nhấn mở, Esc, thu nhỏ khi đang trả lời, mở lại, gọi SDK sớm, nhúng lặp, điều hướng SPA | Một widget duy nhất, không gửi trùng, trả lại focus, giữ nội dung, không che trang khi đóng |
| U02 | Chrome, Edge, Firefox, Safari, iOS Safari và Android Chrome | Kiểm giao diện desktop/mobile, bàn phím ảo, giảm chuyển động, không xung đột CSS và CSP thực tế |
| O01 | Mất mạng, iframe tải lỗi, 429, timeout, AI lỗi, hủy request | Trang chính vẫn dùng được. Stream qua proxy hiển thị từng phần. Không tự gửi lại lượt chưa rõ kết quả |
| O02 | Khóa một site, tắt agent, phát hành bản mới rồi quay lui | Site khác vẫn hoạt động. Không dùng lại phiên có quyền cao hơn. Snippet cũ vẫn tương thích |

**Bằng chứng cần lưu** gồm phiên bản build, môi trường, trình duyệt, kết quả từng ca và mã request/trace đã lọc. Chạy `npm test`, `npm run lint`, `npm run build` tại gốc, `npm test` trong `widget-backend`, `.\venv\Scripts\python.exe -m pytest tests` trong `backend` khi đổi backend và `check_ai_docs.py` cho tài liệu. Kiểm tra trên trình duyệt và staging riêng sau các test tự động.

## 7. Phát hành và quay lui

1. Đóng gói loader và iframe cùng một bản phát hành. Loader `/v1/loader.js` cache ngắn, HTML iframe kiểm tra lại phiên bản, tài nguyên có hash cache dài. Duy trì tương thích với loader cũ trong thời gian cache. Thay đổi phá tương thích chuyển sang `/v2/`. Nếu cho ghim phiên bản, ghim cả loader và iframe.
2. Chạy trên staging, sau đó một website thử và nhóm CRM thử gồm cả hai mức quyền. Đối chiếu số lượt, lỗi, độ trễ, quota, chi phí và quyền truy cập. Xác minh kho public có dữ liệu đã duyệt trước khi mở website.
3. Bật riêng từng site sau nghiệm thu. Nếu có truy cập sai quyền, dừng kênh bị ảnh hưởng và thu hồi phiên liên quan ngay. Nếu lỗi giao diện, chuyển loader và iframe về cùng bản ổn định, kiểm lại mở/đóng và gửi tin. Không khôi phục route thử hoặc nới quyền để duy trì dịch vụ.
4. Bàn giao cho mỗi đối tác snippet đúng môi trường, CSP cần thiết, cách kiểm tra tải thành công, cách xử lý lỗi, đầu mối hỗ trợ và chính sách cập nhật. CRM nhận thêm hướng dẫn xử lý đăng nhập, làm mới token và đăng xuất.

### Những việc cần xác nhận trước khi mở thật

| Bên quyết định | Thông tin còn thiếu | Ảnh hưởng |
|---|---|---|
| CRM | API hiện có trả định danh theo token, hoặc đặc tả kiểm chứng token có chữ ký, cách hết hạn/thu hồi, origin và hai tài khoản thử | Chặn nghiệm thu CRM thật. Không yêu cầu gửi token thật qua tài liệu hoặc chat |
| QS và chủ website | Domain phát hành, vị trí bong bóng, phạm vi khôi phục lịch sử khi mất cookie, thông báo dữ liệu, thời gian lưu và cách yêu cầu xóa | Chốt trước pilot với dữ liệu người dùng |
| QS kỹ thuật và vận hành | Nơi lưu phiên, thời hạn, ngưỡng quota, độ trễ và lỗi, ngân sách, đầu mối sự cố, khả năng tắt từng kênh và tương thích với tích hợp CRM hiện hữu | Chốt trước khi phát hành. Chưa có cam kết SLA hoặc lịch phát hành |
