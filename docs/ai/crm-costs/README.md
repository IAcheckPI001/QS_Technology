# QS ERP · API báo cáo chi phí AI

**Bàn giao cho đội CRM · v1.1 · 19/12/2026**

Màn hình **Hệ thống → Chi phí AI** cho biết số tiền QS đã ghi nhận, ngân sách còn lại và chi phí của từng lượt chat. Đọc cùng [hướng dẫn thiết kế và nghiệm thu](Giao-dien.md).

## 1. Kết nối lần đầu

Cấu hình trên **server CRM**, sau đó khởi động lại tiến trình đọc cấu hình. Dùng URL nguyên văn, không thêm dấu gạch chéo ngược, không dùng khóa rút gọn có dấu ba chấm.

```dotenv
AI_COST_API_URL=https://dev-ai.qstechnology.me
AI_COST_READ_KEY=<khóa đọc đầy đủ>
AI_COST_MANAGE_KEY=<khóa quản lý đầy đủ>
```

### Số dư OpenAI ước tính · v1.1

Gọi `GET /chatbot/costs/balance` khi mở trang, độc lập với tháng và bộ lọc. Chỉ dùng live. Lần đầu HTTP 200 với `status="unset"`, `opening`, `reconciled_at`, `threshold` và `estimated_balance` đều null. Không hiển thị 0 USD thay cho null.

Gửi `PUT /chatbot/costs/balance` với Bearer của AI_COST_MANAGE_KEY và Content-Type application/json. Ví dụ minh họa, thay số tiền, thời điểm và UUID trước khi dùng. Nhập lần đầu hoặc đối soát với số dư đang thấy trên trang Billing OpenAI:

```json
{"event_id":"4adc19f5-39c7-44cb-84ff-81de5b323087","kind":"reconcile","amount_usd":20,"effective_at":"2026-12-19T09:00:00+07:00","threshold_usd":5}
```

Khi đã nạp tiền trên OpenAI, ghi nhận riêng số tiền tăng thêm. Không gửi threshold_usd. Nếu số tiền đã nằm trong mốc đối soát thì không ghi thêm.

```json
{"event_id":"7bb26b27-9994-4068-b737-384be9a9ca3c","kind":"topup","amount_usd":10,"effective_at":"2026-12-19T10:00:00+07:00"}
```

GET và PUT thành công trả cùng cấu trúc. Ví dụ sau khi đã chi 2 USD:

```json
{"as_of":"2026-12-19T11:00:00+07:00","usd_to_vnd_rate":26000,"status":"ok","reconciled_at":"2026-12-19T09:00:00+07:00","opening":{"usd":20,"vnd":520000},"topups":{"usd":10,"vnd":260000},"spent":{"usd":2,"vnd":52000},"estimated_balance":{"usd":28,"vnd":728000},"threshold":{"usd":5,"vnd":130000},"incomplete_turns":0,"estimated_turns":0}
```

- Mỗi lần xác nhận tạo một UUID. Nếu mất phản hồi, gửi lại đúng ID và dữ liệu để tránh cộng hai lần. HTTP 409 `balance_conflict` khi dùng lại ID khác dữ liệu, chưa có mốc mà nạp, hoặc thời điểm mới không sau mốc gần nhất. Tải lại số dư trước khi sửa.
- Thời điểm ISO 8601 có múi giờ, không trong tương lai. USD tối đa 8 chữ số nguyên và 6 số lẻ. Nạp phải dương. Đối soát có thể âm, ngưỡng không âm và mặc định 5 USD mỗi lần đối soát. Sai dữ liệu trả 422. Thiếu hoặc sai khóa trả 401. Dùng reader ghi trả 403 `budget_forbidden` cả với số dư. Nếu 403 `cost_scope_forbidden`, bỏ origin=test.
- Mỗi lần đọc, backend tính lại từ mốc gần nhất, cộng tiền nạp rồi trừ chi phí theo thời điểm tạo lượt sau mốc đến as_of. Tính cả CRM và website live cùng tenant, loại khoản Claude nhận diện được trong by_model. Lượt thiếu giá có thể làm số dư cao hơn thực tế. Chi phí ngoài QS, tín dụng hết hạn, điều chỉnh và chênh lệch giá cần đối soát thủ công. Không gọi OpenAI để nạp tiền hoặc khóa chat.
- `depleted` khi số dư ≤ 0, `low` khi còn dương và ≤ ngưỡng, còn lại `ok`. Đây là cảnh báo trên giao diện.

### Báo cáo tháng

**DEV đã bật ngày 19/12/2026.** Base URL là `https://dev-ai.qstechnology.me`. Giữ nguyên tiền tố `/chatbot/costs`, không thêm `/api` hoặc `/workspace`. Truy cập trang gốc không kiểm tra được quyền API. Nguồn `test` đang tắt. Ví dụ kiểm tra từ backend CRM với biến môi trường chứa khóa đọc:

```bash
curl -fsS -H "Authorization: Bearer ${AI_COST_READ_KEY}" "https://dev-ai.qstechnology.me/chatbot/costs/summary?month=2026-12&origin=live"
```

1. Nhận khóa dịch vụ từ người vận hành qua kênh bảo mật. Không dùng khóa OpenAI, token của nhân viên hoặc khóa gửi chat.
2. Trình duyệt gọi backend CRM bằng phiên đăng nhập hiện tại. CRM kiểm tra quyền của nhân viên và tổ chức rồi gọi backend AI. Chỉ backend CRM giữ khóa. Không nhận URL, khóa hoặc tenant tùy ý từ trình duyệt.
3. Lần đầu mở trang, gọi song song `summary` và `history` cho cùng tháng, cùng nguồn. Tổng quan đã chứa ngân sách. Chỉ gọi trace khi người dùng mở một dòng có `has_trace=true`.
4. Khi đổi tháng hoặc nguồn, đặt lại bộ lọc ngày và con trỏ, bỏ kết quả cũ đang tải. Đổi ngày hay kênh chỉ tải lại lịch sử. Đổi VND/USD chỉ đổi trường hiển thị.

| Tác vụ | Phương thức và đường dẫn dưới `/chatbot/costs` | Quyền phía AI |
|---|---|---|
| Tổng quan toàn tháng | `GET /summary` | Đọc |
| Tra cứu từng lượt | `GET /history` | Đọc |
| Xem các bước gọi AI | `GET /history/{history_id}/trace` | Đọc |
| Xem ngân sách tháng | `GET /budget` | Đọc |
| Số dư OpenAI ước tính | `GET /balance` | Đọc |
| Nhập số dư, đối soát, nạp thêm | `PUT /balance` | Quản lý |
| Đặt, thay đổi hoặc bỏ ngân sách | `PUT /budget` | Quản lý |

**Xác thực.** Mỗi request gửi `Authorization: Bearer <service_key>` và `Accept: application/json`. PUT dùng thêm `Content-Type: application/json`. Khóa kênh CRM của integration `qs_costs_reader` được đọc. Khóa `qs_costs_manager` được đọc và ghi. Dùng khóa đọc cho GET, khóa quản lý riêng cho PUT. CRM phải kiểm tra quyền phía máy chủ trước khi chọn khóa, kể cả khi đã ẩn nút trên giao diện. Hai khóa phải cùng tenant. Cả hai đều bị chặn ở API chat CRM.

**Phạm vi.** Báo cáo tính lượt có sử dụng AI trong hệ thống chat QS. Mỗi lượt có thể gồm nhiều lời gọi hoặc nhiều model. Số tiền là chi phí QS tính theo đơn giá tại lúc ghi nhận, gồm cả embedding nếu có. Có thể gồm nhà cung cấp khác nếu hệ thống cấu hình thêm. Báo cáo không đọc hóa đơn, số dư tài khoản OpenAI, phí nạp tài liệu hay lệnh kiểm thử chạy ngoài luồng chat.

**Cách ly.** Dữ liệu thực tế lấy từ lịch sử có phiên thuộc tenant của khóa, cùng kênh, trong schema chính. Riêng QS trên DEV, báo cáo live và số dư tính cả lượt CRM từ widget CRM DEV được cấp quyền. Các lượt này dùng channel=crm, có lịch sử và trace như lượt CRM chính. Không cộng thêm ở frontend. Loại phiên thiếu chủ sở hữu và demo. Nguồn kiểm thử chỉ gồm lượt của Quản lý luồng trong Workspace khi tenant được cấp quyền riêng. Không gộp hai nguồn. Không gọi API Workspace nội bộ để lấy thêm dữ liệu.

## 2. Tham số và đơn vị

| Tham số query | Dùng cho | Quy ước |
|---|---|---|
| `month` | Tổng quan, lịch sử, ngân sách | Bắt buộc, `YYYY-MM` từ năm 2000 đến 2099. Tổng quan và lịch sử đến tháng hiện tại. Có thể lập ngân sách cho tháng sau. |
| `origin` | Báo cáo và ngân sách | `live` mặc định hoặc `test`. Gửi lại đúng nguồn khi mở trace và sửa ngân sách. |
| `day` | Lịch sử | Số nguyên 1–31, phải tồn tại trong tháng và không sau hôm nay. Bỏ qua để xem toàn tháng. |
| `channel` | Lịch sử | `crm` hoặc `website`. Bỏ tham số để xem cả hai. Không gửi `all` hoặc chuỗi rỗng. |
| `limit` | Lịch sử | Từ 1 đến 100, mặc định 20. |
| `cursor` | Lịch sử | Chuỗi tối đa 512 ký tự. Bỏ ở trang đầu. URL-encode nguyên giá trị `next_cursor` khi tải trang sau. |

Ngày tính theo **giờ Việt Nam (UTC+7)** tại lúc ghi lượt. Lấy từ 00:00 đầu ngày đến trước 00:00 ngày tiếp theo. Trường thời gian dùng ISO 8601 có múi giờ. Dùng `Asia/Ho_Chi_Minh` để định dạng.

Mọi khoản tiền dạng `Money` có hai số JSON `{"usd": 0.0025, "vnd": 65}`. Máy chủ cộng USD trước rồi quy đổi VND theo `usd_to_vnd_rate` hiện hành, kể cả tháng cũ. Phản hồi giữ tối đa 8 chữ số thập phân USD, 2 cho VND. Dùng số tổng của máy chủ, tránh cộng các dòng đã làm tròn. Tỷ lệ phần trăm đã nhân 100. `null` diễn tả thiếu hoặc không áp dụng, khác giá trị 0.

## 3. Tổng quan

```http
GET /chatbot/costs/summary?month=2024-02&origin=live
Authorization: Bearer <read_key>
```

Mỗi khối tổng `CostTotals` chứa `turns` (số lượt), `cost` (Money), `estimated_turns` và `incomplete_turns`. Hai nhóm sau không chồng nhau. Số lượt có đủ dữ liệu bằng tổng lượt trừ hai nhóm này.

| Trường | Cách dùng |
|---|---|
| `month`, `origin`, `as_of`, `through_date`, `days_in_month` | Kỳ, nguồn, thời điểm lập báo cáo, ngày cuối có trong kỳ và số ngày lịch của tháng. |
| `total` | CostTotals toàn kỳ. Kể cả lượt lỗi hoặc bị ngắt có sử dụng AI. Loại lượt không có dấu hiệu dùng AI, như bị chặn trước khi gọi. |
| `daily[]` | Mỗi dòng gồm `date` và CostTotals, tăng dần, từ ngày bắt đầu báo cáo trong tháng đến `through_date`, kể cả ngày 0 đồng. |
| `channels[]` | Mỗi dòng gồm `channel`, `share_pct` và CostTotals. Có cả CRM và Website. Khi tổng tiền bằng 0, tỷ trọng là `null`. |
| `average_per_turn`, `average_per_day` | Money trung bình theo lượt, theo số ngày đã hiển thị kể cả hôm nay. Chưa có lượt thì trung bình mỗi lượt là `null`. |
| `budget` | Cùng cấu trúc với GET ngân sách. |
| `remaining`, `used_pct` | Ngân sách trừ tiền ghi nhận và phần trăm đã dùng. Âm là vượt. Tỷ lệ có thể trên 100%. Chưa đặt ngân sách thì cả hai là `null`. |
| `forecast`, `forecast_remaining` | Tổng dự kiến cuối tháng và phần ngân sách dự kiến còn lại. Các khoản này đều là Money hoặc `null`. |

**Mốc báo cáo QS DEV.** Chỉ tính lượt live tạo sau 19/12/2026 14:33:16.843323 giờ Việt Nam trên CRM và website. Mốc cố định, không đổi khi nạp hoặc đối soát số dư. Tháng trước mốc trả daily và items rỗng, tổng 0. Trace trước mốc trả 404. Vẽ theo ngày API trả về, không tự thêm cột trước mốc.

**Cách dự báo.** Chỉ dự báo tháng đang diễn ra. Lấy trung bình các ngày trọn vẹn đã kết thúc trong kỳ, kể cả ngày không chi, nhân với số ngày trọn vẹn của kỳ. Cộng riêng chi phí thực tế ngày đặt mốc. Dùng giá trị lớn hơn giữa kết quả đó và số tiền đã ghi nhận đến nay. Không dự báo nếu chưa có lượt từ ngày trước, ở ngày đầu tháng hoặc có lượt thiếu giá. Nếu chưa đặt ngân sách vẫn có thể có `forecast`, còn `forecast_remaining` là `null`.

**Ví dụ kiểm thử tháng 02/2024.** Với 5 lượt, 2 lượt ước tính, 1 lượt thiếu giá, backend trả tổng đã biết 2,750001 USD. Ngân sách 2 USD cho kết quả `remaining.usd = -0.750001`, `used_pct = 137.5`. Hiển thị “Vượt ngân sách” cùng cảnh báo thiếu giá. Đây là tháng đã kết thúc nên không có dự báo.

## 4. Lịch sử chi phí

```http
GET /chatbot/costs/history?month=2024-02&origin=live&day=29&channel=crm&limit=20
Authorization: Bearer <read_key>
```

Phản hồi gồm `month`, `origin`, `day`, `channel`, `usd_to_vnd_rate`, `total`, `items[]`, `next_cursor`. `total` là CostTotals của **toàn bộ tập đã lọc**, độc lập với trang. Xếp mới nhất trước theo thời gian và ID. Một phần tử minh họa trong `items`:

```json
{
  "history_id": "b96e7fc7-af62-4722-bebd-8ae9977c0091",
  "session_id": "f807fc8c-17de-4a46-ab09-67b09b39dfc1",
  "created_at": "2024-02-29T15:42:10+07:00",
  "channel": "crm",
  "status": "completed",
  "model": "gpt-4.1-mini",
  "input_tokens": 4500,
  "output_tokens": 250,
  "usage": {
    "source": "trace",
    "llm_calls": 2,
    "estimated_calls": 0,
    "cached_input_tokens": 0,
    "embedding_tokens": 0,
    "unpriced_models": []
  },
  "cost": {"usd": 0.0022, "vnd": 57.2},
  "quality": "recorded",
  "has_trace": true
}
```

- `history_id` là UUID của lượt. `session_id` là UUID hội thoại, có thể lặp trên nhiều dòng. `status` thuộc `completed | error | cancelled | blocked`. Trạng thái xử lý khác chất lượng số liệu.
- `input_tokens` đã gồm phần cache. `output_tokens` là token đầu ra. Hai trường loại trừ token embedding. `usage.llm_calls` đếm số lần gọi model ngôn ngữ. `usage.estimated_calls` gồm cả lần gọi embedding ước tính. `model` là model chính. Một lượt có thể dùng nhiều model.
- `quality=recorded` khi có nguồn trace và đủ giá, `estimated` khi có lời gọi ước tính hoặc dữ liệu cũ, `incomplete` khi thiếu giá hay thiếu tiền. Thiếu dữ liệu ưu tiên hơn nhãn ước tính. `cost` có thể là phần đã tính được hoặc `null`. Tổng chỉ cộng phần đã ghi nhận. Hiển thị cảnh báo khi `incomplete_turns > 0`.
- `usage`, một số bộ đếm và `model` có thể là `null`. `usage.source=trace` chỉ nguồn đo token. `has_trace` cho biết bản diễn biến chi tiết có được lưu hay chưa.
- Trang sau gửi lại tất cả bộ lọc cùng `cursor`. Lưu ngăn xếp con trỏ phía CRM để quay lại. Hết trang khi `next_cursor=null`. Đổi bộ lọc hoặc qua nửa đêm khi xem tháng hiện tại thì tải lại từ đầu.

## 5. Mở trace đúng lượt

```http
GET /chatbot/costs/history/b96e7fc7-af62-4722-bebd-8ae9977c0091/trace?origin=live
Authorization: Bearer <read_key>
```

Thay UUID bằng `items[i].history_id`. Trả `history_id`, `session_id`, `channel`, `duration_ms`, `dropped_spans`, `steps[]` theo thứ tự trace. Mỗi bước có `kind` (`llm` hoặc `embedding`), `model`, `status`, `duration_ms`, `input_tokens`, `output_tokens`, `cached_input_tokens`, `estimated`. Model, thời lượng và các bộ đếm có thể là `null`.

Chỉ trả thông tin tính toán. Không trả câu hỏi, trả lời, prompt, tham số công cụ hoặc dữ liệu khách hàng. Khi có bước bị lược, chưa lưu trace hoặc danh sách bước rỗng, giữ nguyên chi phí ở dòng lịch sử. Không tính lại tiền bằng cách cộng bước. Không tự gọi lại chatbot để tạo trace.

## 6. Ngân sách

```http
GET /chatbot/costs/budget?month=2026-12&origin=live
Authorization: Bearer <read_key>
```

```http
PUT /chatbot/costs/budget?month=2026-12&origin=live
Authorization: Bearer <manager_key>
Content-Type: application/json

{"amount_usd": 20.00}
```

Gửi số USD lớn hơn 0, tối đa 9.999.999.999,99 USD, tối đa 2 chữ số thập phân. Dùng dấu chấm trong JSON. Để bỏ ngân sách, gửi rõ `{"amount_usd": null}` sau khi xác nhận. Thiếu trường hoặc gửi 0 là lỗi. Mỗi tenant, tháng và nguồn có một ngân sách chung cho hai kênh. Lần ghi thành công cuối cùng có hiệu lực. Gửi lặp cùng số tiền giữ nguyên thời điểm cập nhật.

GET và PUT đều trả HTTP 200 với `month`, `origin`, `usd_to_vnd_rate`, `amount` (Money), `updated_at`. Khi chưa đặt hoặc đã bỏ, hai trường cuối là `null`. Đây là mốc theo dõi nội bộ. Chạm mốc không tự dừng chatbot hay nạp tiền. Sau PUT thành công, làm mới tổng quan. Nếu mất phản hồi, đọc lại ngân sách trước khi ghi lần nữa.

## 7. Lỗi và vận hành

Lỗi do API xử lý có dạng `{"detail":{"code":"invalid_date_range","message":"…","request_id":"…"}}`. Dùng mã để dịch thông báo, giữ `X-Request-ID` khi cần hỗ trợ. Không ghi khóa vào log.

| HTTP | `detail.code` | Xử lý bên CRM |
|---|---|---|
| 401 | `invalid_service_key` | Kiểm tra khóa của backend, hạn dùng và thu hồi. |
| 403 | `service_key_channel_mismatch`, `integration_forbidden` | Kiểm tra đúng khóa kênh CRM dành cho báo cáo. |
| 403 | `budget_forbidden`, `cost_scope_forbidden` | Chặn sửa hoặc ẩn nguồn kiểm thử theo quyền. Không tự chuyển sang tenant khác. |
| 404 | `trace_not_found` | Chưa có trace hoặc lượt nằm ngoài phạm vi. Giữ nguyên bảng và cho tải lại. |
| 422 | `invalid_cost_request`, `invalid_date_range`, `invalid_cursor` | Kiểm tra định dạng, ngày và số tiền. Con trỏ sai thì về trang đầu. |
| 503 | `database_unavailable` | Thông báo tạm gián đoạn, cho thử lại. Không thay số liệu bằng 0. |

404 chung trên mọi đường dẫn có thể do API chưa bật hoặc sai URL gốc. Không giả định mọi lỗi từ proxy đều có `detail.code`. Các response thành công đặt `Cache-Control: private, no-store`. Không dùng bộ nhớ đệm chung giữa các tài khoản.
