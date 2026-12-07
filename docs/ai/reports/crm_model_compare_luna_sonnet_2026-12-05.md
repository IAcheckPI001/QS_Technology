# So sánh Luna và Sonnet trên vòng lặp agent CRM (LC-21, 2026-12-05)

So sánh `gpt-6-luna` (OpenAI Responses API) với `claude-sonnet-5-5` (Anthropic) trên 43 câu hỏi
thật của Quản lý luồng, mỗi model 3 vòng. Đáp án chuẩn lấy từ CRM gọi thẳng. Luồng:
[crm-agent](../flows/crm-agent/README.md). Mục LOG: 2026-12-05 "So sánh Luna và Sonnet".

Dữ liệu thô (có tên khách, số điện thoại, nội dung tin nhắn) nằm trong
`backend/data/model_compare/` (gitignore), không đưa vào báo cáo này.

## Thiết lập

| | Luna | Sonnet |
|---|---|---|
| Nhà cung cấp, API | OpenAI, Responses | Anthropic Messages |
| Model | `gpt-6-luna` | `claude-sonnet-5-5` |
| Mức suy luận | `AGENT_REASONING_EFFORT=medium` | `medium` (`output_config.effort`, `thinking: adaptive`) |
| Giá / 1 triệu token (vào, đọc cache, ra) | 0,10 / 0,01 / 0,50 USD | 2,00 / 0,10 / 10,00 USD |

Dùng chung: `AGENT_TURN_INPUT_BUDGET=40000`, timeout LLM 45 s, timeout lượt 90 s,
`AGENT_MAX_COMPLETION_TOKENS=4000`, stage phân tích và embedding của `product_docs_ask` luôn
dùng OpenAI. Chạy trong một tiến trình, dùng lại `compare_agent_models.py` và
`run_crm_agent_eval.py`, CRM thật (`CRM_API_BASE_URL` trong `.env`), token CRM của một tài
khoản nhân viên.

**Bộ câu** (`backend/evals/crm_model_compare_cases.json`): 43 câu chấm, 45 lượt chạy. Rút từ 53
lượt thử `origin=test`, kênh crm, 2026-11-30 đến 2026-12-05 có gọi tool dữ liệu CRM, sau khi
loại câu lặp nguyên văn (5 lần "khách mới tháng này", 6 lần "khách theo sales", 2 lần "báo giá
đang chờ duyệt"). 18 câu đứng riêng, 25 câu trong 10 chuỗi hỏi tiếp (chạy theo thứ tự, cùng
lịch sử và facts).

**Chạy:** vòng 1 (45 lượt mỗi model), vòng 2 và 3 (cả hai model). Phiên xen kẽ hai model, thứ tự
xoay theo (vòng + unit). 270 lượt, không lượt nào lỗi hạ tầng (timeout, API).

**Chấm:** 258 câu trả lời (6 mỗi câu hỏi), mù (mã ngẫu nhiên, không lộ model), do Claude chấm theo
đáp án chuẩn từ `evals/crm_ground_truth.py` (21 nhóm truy vấn tay, không qua agent). Mức:
`dung`, `dung_so_co_van_de` (số đúng nhưng có lỗi như ghi nhầm năm), `lech` (không trả lời hoặc
hỏi lại khi lẽ ra trả lời được), `sai`, `chua_xac_dinh`. Câu mơ hồ chấp nhận nhiều cách hiểu hợp
lý nếu câu trả lời nêu rõ cách hiểu.

## Kết quả

| | Luna | Sonnet |
|---|---|---|
| `dung` | 100 (78%) | 99 (77%) |
| `dung` + `dung_so_co_van_de` | 85% | 88% |
| `lech` | 14 | 12 |
| `sai` | 2 | 4 |
| `chua_xac_dinh` | 3 (t18) | 0 |
| Câu `dung` cả 3 vòng (trên 43) | 28 | 28 |
| Câu `dung` ít nhất 1 vòng | 38 | 38 |
| USD mỗi câu đúng | 0,0015 | 0,052 |
| Tổng chi phí 135 lượt | 0,15 USD | 5,14 USD |

Hai model ngang nhau về độ đúng trong sai số của 43 câu. Chi phí mỗi lượt: Luna 0,0011 USD,
Sonnet 0,038 USD (gấp khoảng 34 lần). Luna có 3 `chua_xac_dinh` vì trả lời t18 theo bảng `stock`
(vật tư) mà đáp án chuẩn chưa kiểm bảng đó.

### Vận hành (135 lượt mỗi model)

| | Luna | Sonnet |
|---|---|---|
| Dừng `answered` | 135 | 123 (7 `budget`, 5 `plateau`) |
| Token vào mỗi lượt (trung bình / p50 / max) | 23,7k / 21,4k / 46,8k | 41,0k / 38,7k / 69,3k |
| Token ra mỗi lượt | 611 | 743 |
| Bước LLM / gọi tool mỗi lượt | 3,3 / 2,5 | 3,1 / 2,3 |
| Lượt không gọi `crm_query` | 12 | 6 |
| Độ trễ p50 / p95 / max | 6,4 / 13,1 / 28,0 s | 7,5 / 12,4 / 24,0 s |
| Lỗi tool (`tool_invalid_args`) | 6 | 10 |

Sonnet bị dừng lặp lại ở những câu cố định: t04 và t22 cả 3 vòng, t09 và t29 hai vòng, t13 và t43 một
vòng. Sonnet đếm nhiều token vào hơn Luna khoảng 1,6 lần cho cùng việc, nên trần 40000 chạm sớm
hơn (một phần do cách đếm token, một phần do Sonnet dò thêm bước). Luna không lượt nào bị dừng.

### Verdict từng câu (3 vòng, D=dung, V=dung_so_co_van_de, L=lech, S=sai, ?=chua_xac_dinh)

| Câu | Luna | Sonnet | Câu | Luna | Sonnet | Câu | Luna | Sonnet |
|---|---|---|---|---|---|---|---|---|
| t01 | DDD | DDD | t16 | DDD | VDV | t31 | DDD | DDD |
| t02 | DDD | SSS | t17 | DDD | DDD | t32 | VVV | DDD |
| t03 | DLD | DDD | t18 | ??? | DDD | t33 | DDD | DDD |
| t04 | DLD | VVD | t19 | VDD | VVV | t34 | DDD | DVD |
| t05 | DVD | DSD | t20 | DDD | DDD | t35 | DDV | DDD |
| t06 | DDD | DDD | t21 | DDD | DVV | t36 | DDD | DDD |
| t07 | DDD | DDD | t22 | DDD | LLL | t37 | LDD | DDD |
| t08 | DDD | VDD | t23 | DDS | DVD | t38 | DDD | DDD |
| t09 | VLV | LLL | t24 | DDD | DDD | t39 | DDD | DDD |
| t10 | DDD | DDD | t25 | DDD | DDD | t40 | DDD | DDD |
| t11 | DDD | DDD | t26 | DDD | DDD | t41 | DDD | DVD |
| t12 | DLV | LVD | t27 | LLL | DDD | t42 | LLL | LLL |
| t13 | DDD | DDD | t28 | LVS | DDD | t43 | DDD | DDD |
| t14 | DDD | DDD | t29 | DLL | LDL | | | |
| t15 | DDD | DDD | t30 | DDD | DDD | | | |

## Nhận xét

**Khác biệt có lặp lại giữa các vòng:**
- **Sonnet tốt hơn ở** t27, t28 (Luna hỏi lại thay vì dùng ngữ cảnh của lượt trước), t18 (kiểm
  đúng bảng `product_items`), t32 (nêu rõ tin nhắn đã bị nhân viên ẩn), t37 (một vòng Luna hỏi lại
  username).
- **Luna tốt hơn ở** t02 và t22 (Sonnet đoán "9 khách" qua nguồn `Website/Account` thay vì đếm
  `auth_users.ref_id` = 40, cả 3 vòng), t09 (Sonnet bị dừng vì khoảng ngày bị đổi), t12 (Sonnet
  nói không tra được, bỏ qua `customer_logs`), t29, t04, t16.
- **Lỗi chung:** t42 (cả hai nói "chưa có số điện thoại" vì chỉ xem `main_phone`/`main_email`, cột
  `phone` có số). t09: cả hai bị `compile_raw` đổi khoảng ngày (khoảng `last_contact_at` bị thay
  bằng `01/01/2026 → năm 2052`), nên chưa trả lời đúng "quá 30 ngày" (lỗi phía hệ thống, không
  riêng model; xem LC-19).
- **Ghi nhầm năm 2025** thay vì 2026 ở khoảng 10 câu (cả hai model), số liệu vẫn đúng.

**Không kết luận được từ đợt này:**
- Chỉ có một người chấm (Claude), chưa có người thứ hai; câu mơ hồ (t08, t18, t22, t29) có thể
  chấm khác.
- 43 câu, mỗi câu 3 vòng: khác biệt 1–2 điểm phần trăm nằm trong sai số.
- Dữ liệu CRM đổi theo ngày; đáp án chuẩn lấy ngày 2026-12-05 (sau lượt chạy cùng ngày), một số
  câu có thể lệch vài đơn vị.
- Chưa chỉnh `crm_query` guide cho Claude: Sonnet dò nhiều bước hơn có thể do guide viết cho
  gpt-4.1-mini. Chưa đo `AGENT_REASONING_EFFORT=low` hay `high`, chưa thử model Claude khác.
- Chưa có người duyệt việc gửi dữ liệu CRM sang Anthropic (đợt này chạy với token của một tài
  khoản nhân viên trên CRM thật; xem mục "Dữ liệu CRM" ở LOG).

**Phát hiện thêm về dữ liệu:** `support_waiting_messages` có 3 tin `status=waiting` nhưng cả 3 đã bị nhân
viên ẩn (`staff_deleted_at` có giá trị), nên cách đếm "đang chờ" cho 3 hay 0 tuỳ định nghĩa; cả hai
model trả 3 (xem LC-6).

## Tái lập

Từ `backend/` (cần `CRM_EVAL_ACCESS_TOKEN` trong terminal, token không ghi ra file):

```powershell
.\venv\Scripts\python.exe -X utf8 evals\run_crm_model_compare.py run --config luna=openai:gpt-6-luna:responses:medium --config sonnet=anthropic:claude-sonnet-5-5::medium --out data\model_compare\smoke.jsonl
.\venv\Scripts\python.exe -X utf8 evals\run_crm_model_compare.py run --config luna=openai:gpt-6-luna:responses:medium --config sonnet=anthropic:claude-sonnet-5-5::medium --rep-start 2 --reps 2 --out data\model_compare\smoke.jsonl
.\venv\Scripts\python.exe -X utf8 evals\crm_ground_truth.py --out data\model_compare\truth.json --today 2026-12-05
.\venv\Scripts\python.exe -X utf8 evals\run_crm_model_compare.py sheet --in data\model_compare\smoke.jsonl --out-csv data\model_compare\sheet.csv --out-key data\model_compare\sheet.key.json
.\venv\Scripts\python.exe -X utf8 evals\run_crm_model_compare.py report --in data\model_compare\smoke.jsonl --grades <bảng chấm>.csv --key <khoá>.json
```

Test của script: `tests/chatbot/test_crm_model_compare.py`, `test_crm_ground_truth.py` (14 ca, dữ liệu giả).
