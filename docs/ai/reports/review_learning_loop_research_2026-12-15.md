# Nghiên cứu: luồng duyệt và học từ câu trả lời của chatbot (Hỏi · Sửa · Xác nhận)

**15/12/2026 · Báo cáo thảo luận, chưa có code.** Đề xuất ý tưởng của Toma: dưới mỗi câu trả lời
trên widget kênh CRM có ba nút nhỏ **Hỏi**, **Sửa**, **Xác nhận**. Câu trả lời chưa chắc chắn
được gửi tới API duyệt do CRM cung cấp. Câu trả lời đã xác nhận được lưu lại và dùng lại. Báo
cáo gồm bốn phần: hiện trạng luồng trong repo, trả lời ba câu hỏi, đánh giá ý tưởng và thiết kế
đề xuất. Các mốc, tên bảng và tên route chỉ là đề xuất. Chưa có quyết định nào được chốt.

## 1. Luồng hiện tại xử lý doc-knowledge như thế nào

```text
câu hỏi → SecurityStage → ContextLoader → Prune
 → AnalysisStage (LLM #1: intent, model, standalone_query tiếng Việt)
 → ExecutionStage → Retriever (vector + FTS, RRF, lọc audience, chỉ chunk approved)
     → mở rộng chunk cha → gán S1..Sn
 → AnswerComposer (LLM #2, prompt prompts/answer.py) → stream, trích [S#]
 → ghi chat_history (retrieval_snapshot)
```

Những gì luồng **đã có** để kiểm chất lượng câu trả lời, theo code và số đo:

| Cơ chế | Ở đâu | Giới hạn đã biết |
|---|---|---|
| Trạng thái tra cứu theo từng ý: `no_docs`, `no_hits`, `failed`, `answer_mode` `overview`/`general`, `clarify` | `orchestration/`, `prompts/answer.py` `<task_rules>` | Là tín hiệu tất định, miễn phí. Hiện chỉ dùng để chọn lời nói, **không lưu thành cờ "chưa chắc chắn"** |
| Ràng buộc grounding: chỉ dùng `<sources>`, mỗi câu kỹ thuật kết thúc bằng `[Sx]`, câu không nguồn thì bỏ | `prompts/answer.py` `<grounding>`, `<answer_style>` | Model vẫn vi phạm: câu ngoài tài liệu RC02 **bịa quy trình** khi ngữ cảnh có 7 chunk không liên quan; 14/27 câu thêm lời mời chào dù bị cấm (STATE website-qa, đo 2026-11-25) |
| Xử lý xung đột catalog ↔ manual: nêu từng giá trị kèm `[S#]` và điều chưa xác nhận | `ANSWER_PROMPTS["v1"]` `<evidence_rules>` | Chỉ có ở prompt `v1`, chưa là mặc định, chưa đo trên bộ vàng |
| Ngưỡng `RETRIEVAL_MIN_SIMILARITY` | `retrieval/retriever.py` | **Không tách được chunk đúng/sai**: chunk đúng trung vị 0,545, chunk sai cao nhất trung vị 0,579. Điểm truy xuất không dùng làm độ tin được |
| Kiểm tự động bước sinh | `evals/gen_checks.py`, `evals/run_generation_eval.py` | Chỉ chạy offline trong eval |
| Metadata tài liệu: `doc_id`, `doc_version`, `review_status`, `audience` | `backend/sql/doc_chunks_v2.sql` | Có sẵn để phát hiện xung đột giữa phiên bản tài liệu, chưa dùng trong lúc trả lời |
| Vòng đời duyệt tri thức: `DRAFT → PENDING_REVIEW → APPROVED → SUPERSEDED`, revision đã duyệt bất biến; `conflict_detector`; chunk + index | `learning_ai/review/`, `learning_ai/chunking/`, `learning_ai/indexing/` | Logic thuần, chưa có bảng, API, UI; Embedder/SearchIndex mới là Protocol |
| Handoff tới người | `providers/handoff.py` | Scaffold `DisabledHandoffProvider` |
| Nút chọn trong widget | event `choice` (D-017) | Dành cho trả lời câu hỏi lại của bot, không phải phản hồi trên một tin nhắn |

Kết luận phần này: luồng **có** vài tín hiệu rẻ nhưng chưa gom thành "độ chắc chắn" của lượt;
**không có** nơi lưu phản hồi của người dùng cho một câu trả lời; `learning_ai` đã có sẵn vòng
đời duyệt và lớp index có thể dùng lại cho kho câu trả lời đã xác nhận.

## 2. Trả lời ba câu hỏi

### 2.1 Làm sao biết chunk truy xuất đủ thông tin?

Không có cách nào biết chắc mà không có người hoặc một lần đánh giá riêng. Nghiên cứu "Sufficient
Context" của Google (ICLR 2025) coi ngữ cảnh **thiếu, mơ hồ hoặc mâu thuẫn** đều là không đủ.
Một LLM chấm riêng đạt khoảng 93% so với nhãn người. Điểm đáng chú ý là các model lớn thường
**trả lời sai thay vì từ chối** khi ngữ cảnh không đủ. Điều này khớp với ca RC02 của repo.

Điểm similarity thô không dùng được làm thước đo. Repo đã đo điều này (mục 1). Nghiên cứu cũng cho
kết quả tương tự: ngưỡng trên điểm top-1 chỉ đạt AUROC khoảng 0,58. **Khoảng cách điểm giữa top-1
và các chunk sau** cho tín hiệu tốt hơn, khoảng 0,72.

Có ba mức tín hiệu, xếp từ rẻ tới đắt:

1. **Tín hiệu tất định, không tốn thêm gì.** Gồm `no_docs`, `no_hits`, `failed`, `overview`,
   `general`, câu hỏi bị giữ chờ làm rõ, số tài liệu khác nhau trong `<sources>` và khoảng cách
   điểm top-1/top-k. Luồng đã tính các giá trị này, chỉ cần lưu lại.
2. **Model tự khai trong chính lần gọi sinh.** Yêu cầu model trả thêm trường có cấu trúc
   `coverage: full|partial|none`, `conflict: bool` và danh sách `[S#]` đã dùng. Cách này chỉ tốn
   thêm vài token đầu ra. Theo nghiên cứu, model tự đánh giá kém nên chỉ dùng trường này để
   **định tuyến**, không coi là sự thật.
3. **LLM chấm riêng, chạy offline** trên mẫu ngẫu nhiên và trên các câu bị bấm Hỏi hoặc Sửa.
   Dùng để hiệu chỉnh mức 1 và 2, không chạy trên mọi lượt.

### 2.2 Model trả lời đúng chưa, có bịa không?

Các bộ phân loại groundedness rẻ trên thị trường đều có giới hạn với tiếng Việt:

- HHEM-2.1-Open và Azure groundedness chỉ hỗ trợ tiếng Anh.
- Bedrock Classic chỉ hỗ trợ EN/FR/ES.
- MiniCheck và Lynx chưa được kiểm với tiếng Việt.

Vì vậy, kiểm trực tuyến rẻ nhất là **độ phủ trích dẫn** tính bằng code. Mỗi câu có số, mã chân,
mã tham số hoặc mã lỗi phải có `[S#]`. Mỗi `[S#]` phải trỏ tới chunk thật của lượt. Các số và mã
trong câu phải xuất hiện nguyên văn trong chunk đó. Repo đã có phần lõi của logic này trong
`evals/gen_checks.py`; chỉ cần đưa nó vào chạy cùng lượt chat. Cách này phát hiện được loại bịa
nguy hiểm nhất với tài liệu kỹ thuật là bịa số và bịa mã. Nó không phát hiện được câu sai nghĩa
nhưng vẫn trích đúng nguồn. Lỗi loại đó cần người phát hiện, qua ba nút.

### 2.3 Tài liệu xung đột: model có nhận ra và xử lý đúng không?

Nghiên cứu chia xung đột thành nhiều loại, và mỗi loại cần cách xử lý khác nhau:

- **Xung đột theo thời gian:** bản mới thắng.
- **Xung đột do khác điều kiện, ví dụ khác model hoặc biến thể:** nêu cả hai, kèm điều kiện áp
  dụng.
- **Xung đột thật:** phải hỏi người.

Nhắc model **suy luận rõ về khả năng xung đột** giúp cải thiện câu trả lời (Google,
"DRAGged into Conflicts"). Prompt `v1` của repo đã đi theo hướng này. Tuy vậy, chỉ dựa vào model
là không đủ, vì embedding của hai phiên bản tài liệu gần như trùng nhau. Đề xuất xử lý ở hai tầng:

- **Tầng cấu trúc.** `doc_chunks_v2` đã có `doc_id` và `doc_version`. Cần thêm quy tắc chỉ cho
  phiên bản hiện hành của mỗi tài liệu tham gia retrieval. Khi `<sources>` có giá trị khác nhau
  cho cùng model và cùng tham số, code gắn cờ `conflict`. Hướng này dùng lại được
  `learning_ai/review/conflict_detector.py`, vốn đã có luật cho parameter/spec/wiring.
- **Tầng nội dung.** Model đặt `conflict=true` và trình bày cả hai giá trị kèm `[S#]`, như prompt
  `v1` đã làm. Lượt có cờ này **tự gửi duyệt** và nút **Hỏi** được làm nổi. Ngoài ra, chạy một lần
  quét mâu thuẫn offline sau mỗi lần nạp tài liệu, giống job hằng tuần của Intercom.

## 3. Đánh giá ý tưởng ba nút

**Điểm mạnh.** Không thêm độ trễ hay chi phí cho lượt chat. Nhãn đến từ người làm thật trên kênh
CRM. Ba nút gom cả ba vấn đề ở mục 2 vào một chỗ: người dùng không cần biết lỗi là thiếu tài
liệu, bịa hay xung đột, chỉ cần biết câu trả lời có dùng được hay không. Các sản phẩm khác cũng
làm theo hướng này. Intercom có chế độ Human in the Loop, Guru có người xác minh cho từng thẻ
tri thức, Glean có "Answers" đã xác minh.

**Năm rủi ro cần thiết kế để tránh:**

| # | Rủi ro | Bằng chứng | Cách tránh |
|---|---|---|---|
| R1 | **Xác nhận dễ thành bấm cho qua.** Người kiểm thử chưa chắc có chuyên môn. Câu sai được bấm Xác nhận rồi lưu thành tri thức, sau đó được dùng lại cho mọi người | Nghiên cứu 2.784 người về automation bias (Beck và cộng sự, 2025). Guru chỉ cho **người xác minh được chỉ định** xác minh thẻ | Xác nhận của nhân viên thường là **tín hiệu yếu** (`staff_confirmed`), không tự xuất bản. Chỉ người duyệt, hoặc nhân viên trong danh sách chuyên gia của chủ đề, mới đưa câu trả lời vào kho đã duyệt |
| R2 | **Ít người bấm.** Câu không được bấm thì không có nhãn, và câu bot bịa nhưng không ai bấm sẽ lọt qua | Copilot Studio thu like/dislike nhưng bản mặc định không giữ câu hỏi và câu trả lời đi kèm | Kết hợp tín hiệu tự động ở mục 2.1 và 2.2 để **tự gửi duyệt** lượt rủi ro, không chờ người bấm. Mọi phản hồi lưu kèm câu hỏi, câu trả lời, chunk và phiên bản tài liệu |
| R3 | **Bắt sửa thì người dùng ngại.** Ép người dùng tự viết lại làm họ giảm tương tác và dễ chấp nhận câu sai hơn | Beck và cộng sự, 2025 | Sửa là tùy chọn. Hỏi chỉ cần một cú bấm, kèm ô ghi chú ngắn và vài lý do chọn nhanh: *thiếu thông tin*, *sai số liệu*, *sai model*, *tài liệu mâu thuẫn* |
| R4 | **Câu đã duyệt bị cũ** khi tài liệu được nạp lại hoặc sửa | Embedding gần như không phân biệt được phiên bản tài liệu. Intercom và Guru đều có hạn xác minh | Mỗi câu đã duyệt ghi `chunk_id` và `doc_version` đã dùng. Khi doc-ingest nạp bản mới, các câu liên quan chuyển sang `stale` và rời khỏi retrieval cho tới khi được duyệt lại |
| R5 | **Đầu độc kho tri thức.** Mỗi câu đã duyệt sẽ được truy xuất lại, nên chỉ vài văn bản độc đã đủ để chiếm câu trả lời | PoisonedRAG (USENIX Security 2025): 5 văn bản cho mỗi câu hỏi đạt khoảng 90% tỷ lệ tấn công thành công | Chỉ vai trò người duyệt mới xuất bản được. Giữ nhật ký đầy đủ. Câu trả lời ghi rõ "đã duyệt bởi X, ngày Y". Website công khai không bao giờ ghi vào kho |

**Nhận xét về ý "không thêm bước đánh giá".** Ba nút thay được bước đánh giá ở **khâu duyệt**,
nhưng không thay được ở **khâu phát hiện**. Luồng vẫn cần biết khi nào tự gửi duyệt mà không chờ
người bấm. Đề xuất giữ đúng tinh thần của Toma: **không thêm lần gọi LLM nào trong lượt chat**.
Chỉ dùng tín hiệu tất định, trường model tự khai trong cùng lần sinh và kiểm trích dẫn bằng code.

## 4. Thiết kế đề xuất

### 4.1 Hành vi trên widget kênh CRM

```text
Bot trả lời ─┬─ dải nhỏ: [Hỏi] [Sửa] [Xác nhận]   (chỉ kênh CRM có xác thực)
             └─ nếu luồng tự đánh dấu rủi ro: nhãn "Chưa chắc chắn – đã gửi chuyên gia"
                kèm lý do ngắn (thiếu tài liệu / nguồn mâu thuẫn / thiếu trích dẫn)

Xác nhận → ghi staff_confirmed; nếu người bấm là chuyên gia của chủ đề → approved
Sửa      → ô sửa sẵn câu trả lời gốc + lý do → review request (edited) → người duyệt
Hỏi      → lý do chọn nhanh + ghi chú → review request (question) → người duyệt
Người duyệt (qua API CRM) → approved | approved_with_edit | rejected → callback về QS
```

Ba trường hợp trong ví dụ anh Hiếu ứng với các nhánh trên như sau:

1. Anh Hiếu thấy đúng → Xác nhận.
2. Anh Hiếu sửa được → Sửa, rồi chuyển người duyệt.
3. Anh Hiếu không chắc → Hỏi.

**Phạm vi (Toma chốt 15/12): chỉ kênh CRM.** Website không có ba nút và không tự gửi duyệt. Trên
CRM có hai nhóm dùng chung một cơ chế:

- **Nhân viên thường** đi luồng website-qa, chỉ tra cứu tài liệu.
- **Tài khoản `76a12432-…`** đi luồng crm-agent.

Tài khoản `76a12432-…` cũng chính là người duyệt duy nhất ở v1, nên cần xử lý hai trường hợp riêng:

- Người này bấm **Xác nhận** hoặc **Sửa** thì coi như đã duyệt, không gửi yêu cầu cho chính mình.
- Nút **Hỏi** không có ý nghĩa với người này: ẩn đi, hoặc chỉ ghi lại để xem sau.

### 4.2 Trạng thái của một yêu cầu duyệt

```text
open ─► sent ─► approved | approved_with_edit | rejected
  │       └──► expired (không ai duyệt sau N ngày; Intercom dùng 4 tuần)
  └──► send_failed (outbox thử lại)
Tri thức đã duyệt: approved ─► stale (tài liệu nguồn đổi phiên bản / hết hạn xác minh) ─► retired
```

Phần tri thức đã duyệt dùng lại `learning_ai/review/lifecycle.py`. File này đã có
`DRAFT → PENDING_REVIEW → APPROVED → SUPERSEDED` và quy tắc revision đã duyệt không được sửa.
Cần thêm trạng thái `stale`.

### 4.3 Payload gửi API duyệt của CRM

Đề xuất mở rộng danh sách tham số của Toma để người duyệt có đủ căn cứ và để gửi lại an toàn:

| Trường | Ý nghĩa | Ghi chú |
|---|---|---|
| `request_id` | UUID do QS sinh | Khóa chống trùng khi gửi lại |
| `kind` | `question` (Hỏi), `edited` (Sửa), `auto_flag` (luồng tự gửi) | |
| `model` | Model AI đã sinh câu trả lời, ví dụ `gpt-6-luna` | Toma chốt 15/12. Model sản phẩm (F54…) gửi thêm trong `product_model` để người duyệt biết ngữ cảnh |
| `question` | Câu hỏi gốc và `standalone_query` | |
| `answer` | Câu trả lời của bot | |
| `edited_answer` | Bản nhân viên sửa | Chỉ có khi `kind = edited` |
| `reason_codes`, `note` | Lý do chọn nhanh, ghi chú | |
| `flags` | `coverage`, `conflict`, `uncited_claims`, `retrieval_status` | Tín hiệu ở mục 2 |
| `sources` | `[S#]` → tên tài liệu, `doc_version`, trang, trích đoạn | Người duyệt đọc nguồn ngay cạnh câu trả lời |
| `sender` | `{role: nhân viên / khách hàng, user_id}` | `user_id` lấy từ token CRM đã xác minh, không lấy từ client |
| `user_id` (người nhận) | CRM dùng để gửi tin nhắn tới người duyệt | Toma chốt 15/12: v1 một người duyệt cố định `76a12432-5b85-4cc4-ae14-54f085cf4f67`. Đề xuất đặt trong cấu hình (ví dụ `REVIEW_RECEIVER_USER_ID`), không viết cứng trong code |
| `created_at`, `status` | Thời gian, trạng thái | |

Kết quả duyệt đi chiều ngược lại: khi người duyệt sửa hoặc xác nhận, **CRM gọi API của QS** để cập
nhật tri thức (Toma chốt 15/12). Payload đề xuất: `request_id`, `decision`
(`approved` | `approved_with_edit` | `rejected`), `final_answer`, `knowledge_type` (mục 4.6),
`reviewer_user_id`, `note`, `decided_at`. Route xác thực bằng service key riêng của CRM. Cùng một
`request_id` gửi lại thì không tạo bản ghi trùng.

Gửi theo **outbox**. Ghi dòng `review_requests` vào DB trước, sau đó tác vụ nền mới gọi API CRM và
thử lại khi lỗi. Như vậy lượt chat không chờ CRM, và CRM lỗi cũng không mất yêu cầu. Kết quả trả
về qua một route callback mới có xác thực. Route này là thay đổi contract, phải cập nhật
`api_guidelines.md` theo TR-06.

### 4.4 Lưu và dùng lại câu trả lời đã duyệt

Có ba cách dùng lại. Đề xuất làm theo thứ tự:

1. **Đưa vào retrieval như một nguồn riêng (làm trước).** Câu đã duyệt thành chunk
   `source_type = verified_qa`, nhúng cả câu hỏi lẫn câu trả lời. Chunk này có `review_status =
   approved`, gắn `product_model`, `audience`, và link tới chunk và `doc_version` gốc. Retrieval
   cộng điểm cho loại này. LLM vẫn soạn câu trả lời và trích `[S#]` kèm nhãn "Đã duyệt bởi X,
   ngày Y". Cách này xử lý được câu hỏi diễn đạt khác và câu chỉ trùng một phần. Nó không cần hạ
   tầng mới, vì Intercom và Guru cũng làm như vậy.
2. **Trả thẳng câu đã duyệt, không sinh (làm sau, khi đủ dữ liệu).** Chỉ áp dụng khi đủ bốn điều
   kiện:
   - độ giống câu hỏi đạt ngưỡng cao, hiệu chỉnh trên dữ liệu thật của QS;
   - cùng `product_model`;
   - còn hạn;
   - mọi `doc_version` gốc vẫn là bản hiện hành.

   Ngưỡng mặc định 0,85 của các semantic cache phổ biến là quá lỏng với câu hỏi kỹ thuật theo
   model. Embedding gần như không phân biệt được F54 với F86, hay bản 2024 với bản 2025.
3. **Không** chèn câu đã duyệt làm few-shot chung trong prompt. Cách này dễ rò sang câu không
   liên quan và khó vô hiệu khi tài liệu đổi.

Kho câu đã duyệt còn có hai lợi ích phụ:

- **Thành bộ vàng cho eval.** Kho này lấp đúng chỗ trống `gold_v1.yaml` đang chờ QS gắn nhãn.
- **Thành danh sách lỗ hổng tài liệu.** Câu Sửa có thông tin không nằm trong tài liệu nào nghĩa
  là tài liệu thiếu. Danh sách này được chuyển sang doc-ingest để bổ sung tài liệu gốc, thay vì
  chỉ vá trong kho Q&A.

### 4.5 Vị trí trong kiến trúc, theo TR-01 đến TR-03 và TR-16

| Lớp | Việc | Luồng sở hữu |
|---|---|---|
| Widget và BFF | Ba nút, ô sửa, gọi `POST /chat/messages/{history_id}/feedback` qua BFF. Nút chỉ hiện ở kênh CRM có xác thực (D-018) | website-qa, widget-backend |
| Route | Nhận phản hồi và callback CRM; chỉ làm transport | chat-platform |
| Service | Kiểm quyền sở hữu tin nhắn, áp luật Xác nhận theo vai trò, tạo yêu cầu duyệt, xuất bản tri thức | learning (mở rộng `learning_ai`) |
| Provider | `CrmReviewProvider`, cạnh `HandoffProvider` đang là scaffold | chat-platform |
| Repository và SQL | Bảng `answer_feedback`, `review_requests` và outbox; chunk `verified_qa` trong `doc_chunks_v2` hoặc bảng riêng | chat-platform, website-qa |
| Tín hiệu | `AnswerComposer` trả thêm `coverage`/`conflict`; kiểm trích dẫn bằng code sau khi stream; lưu vào `chat_history` | website-qa |

Mọi phần đều nằm sau cờ, mặc định tắt, ví dụ `ANSWER_REVIEW_ENABLED`. Trước khi làm cần sửa nợ cũ
`retrieved_chunk_ids`: cột là `UUID[]` trong khi id chunk là `bigint`, và cột chưa được điền. Nếu
không biết lượt đó dùng chunk nào thì không lưu được nguồn cho người duyệt và không vô hiệu được
câu đã duyệt.

**Lưu ý với crm-agent.** Nhân viên có quyền agent đi luồng `crm-agent`. Câu trả lời ở đó có thể
trộn dữ liệu CRM sống với tài liệu. Chỉ phần trả lời đến từ `product_docs_ask` mới nên vào kho tri
thức. Câu có số liệu nghiệp vụ, ví dụ doanh số hay khách hàng, chỉ nên ghi phản hồi để đánh giá,
không xuất bản thành tri thức.

### 4.6 Tri thức nằm ngoài tài liệu: không sửa chunk gốc, dùng lớp đính chính

Câu đã duyệt chia thành ba loại. Mỗi loại được lưu theo một cách khác nhau:

| `knowledge_type` | Ví dụ | Lưu thế nào |
|---|---|---|
| `confirms`: đúng với tài liệu, chỉ khác cách diễn đạt | Bot trả lời đúng; người duyệt chỉ làm câu gọn hơn | Lưu Q&A đã duyệt, link tới chunk gốc. **Không tạo tri thức mới** |
| `supplements`: bổ sung điều tài liệu không có | Mẹo lắp đặt từ kinh nghiệm hiện trường | Lưu một mục tri thức mới, có link tới tài liệu và chủ đề liên quan |
| `corrects`: tài liệu ghi sai hoặc đã lỗi thời | Tài liệu ghi 24 V, chuyên gia xác nhận là 12 V | Lưu **bản đính chính**, link chính xác tới `chunk_id` và `doc_version` bị đính chính |

**Không sửa chunk gốc trong `doc_chunks_v2`**, kể cả kèm phiên bản. Có bốn lý do:

1. Chunk gốc do doc-ingest sinh từ PDF theo contract D-009. Lần nạp lại sau sẽ ghi đè bản sửa,
   hoặc tạo xung đột với nó.
2. `[S#]` trỏ tới trang PDF. Nếu chunk nói khác bản in, trích dẫn sẽ thành sai: nhân viên mở tài
   liệu ra sẽ không thấy nội dung đó.
3. `doc_version` là phiên bản do bên phát hành tài liệu đặt. Trộn bản sửa Q&A vào đó làm mất ý
   nghĩa "bản đã phát hành".
4. Mất dấu vết: không còn biết điều gì do tài liệu nói, điều gì do người duyệt nói.

**Lớp đính chính tránh xung đột nhờ quan hệ tường minh, không trông vào model tự phát hiện.**
Khi retrieval lấy được chunk X và trong kho có bản đính chính link tới X, code đặt bản đính
chính ngay cạnh X và đánh dấu "đính chính đã duyệt cho [S#X]". Prompt có quy tắc ưu tiên bản
đính chính và nói rõ tài liệu gốc ghi khác. Vì quan hệ đã có sẵn, lượt đó không bị gắn cờ
`conflict`.

**Độ trễ không đáng kể.** Kho đính chính và bổ sung sẽ chỉ vài trăm mục, so với khoảng 1.000
chunk tài liệu. Có hai cách tìm, cả hai thêm vài chục ms:

- Thêm một truy vấn vector chạy song song.
- Gộp vào hàm `match_*` bằng `UNION`.

Tra bản đính chính theo `chunk_id` là tra theo khóa, gần như không tốn thời gian.

**Nơi lưu.** Đề xuất dùng bảng riêng do luồng learning sở hữu, ví dụ `verified_knowledge`, thay
vì thêm dòng vào `doc_chunks_v2`. Lý do là `learning_ai` đã thiết kế sẵn `KnowledgeRecord`, vòng
đời duyệt, chunking và indexer cho đúng việc này; bước [9] "nối vào retrieval của chatbot" chỉ
còn thiếu phần cài đặt.

**Vòng khép kín với tài liệu.** Bản đính chính là "errata", không phải nơi lưu vĩnh viễn:

1. Mỗi tài liệu có danh sách đính chính đang mở. Danh sách này gửi cho người phụ trách tài liệu.
2. Khi bản tài liệu mới được nạp lại qua doc-ingest, `doc_version` của mọi đính chính liên quan
   không còn khớp, nên chúng chuyển sang `stale`.
3. Người duyệt xem lại từng đính chính:
   - Tài liệu mới đã sửa đúng → **retire** đính chính, vì tài liệu đã hấp thụ nội dung.
   - Tài liệu mới vẫn sai → duyệt lại đính chính, link sang `doc_version` mới.

Như vậy tài liệu gốc chỉ thay đổi khi bên phát hành ra bản mới. Tính toàn vẹn của tài liệu được
giữ, và tri thức từ người duyệt vẫn được dùng ngay.

**Phân loại `knowledge_type` khi duyệt.**

- Hệ thống gợi ý trước bằng code: so bản sửa với nguồn. Bản sửa có số hoặc mã không xuất hiện
  trong chunk đã trích → gợi ý `supplements` hoặc `corrects`. Chỉ khác câu chữ → gợi ý `confirms`.
- Người duyệt xác nhận loại trong CRM. Nếu API CRM chưa có trường này, QS tự gán theo gợi ý và
  hiển thị lại trong Workspace để kiểm.

### 4.7 Điều kiện tiên quyết: độ chính xác truy xuất tài liệu kỹ thuật

Chưa có số đo cho thấy truy xuất tài liệu kỹ thuật đạt độ chính xác cao. Số gần nhất đo ngày
2026-11-25, trên 12 câu dev của bộ vàng nháp `gold_v1`, dùng `gpt-4o-mini` và luật `r0`:

| Chỉ số | Tài liệu kỹ thuật | Catalog (so sánh) |
|---|---|---|
| recall@5 | web1 0,42 · web2 0,5 | khoảng 1,0 |
| recall@1 | web1 0,25 | — |
| MRR | web1 0,335 | — |
| Chunk đúng nằm trong ngữ cảnh gửi LLM | 0,5 | — |
| ctx_precision | 0,13: khoảng 5,3 trên 6 chunk mỗi lượt không liên quan | 0,4–0,46 |

Bước sinh trên cùng bộ câu đạt fact recall 0,75 khi đưa đúng chunk chuẩn (oracle) và 0,71 khi chạy
thật.

Số đo này có bốn giới hạn:

- Bộ câu nhỏ và nhãn chưa được QS duyệt.
- Nhãn của các bộ cũ đã lệch DB sau lần nạp lại.
- Chưa đo lại sau các thay đổi `audience`, prompt `v2` và đổi model phân tích.
- doc-ingest chưa có cổng "tìm được" (I-61), nên chunk có thể đạt chuẩn mà vẫn không tìm ra.

Ngoài ra, cả 983 chunk vẫn ở trạng thái `draft` (A-1).

**Mốc nhanh ngày 15/12** (18 câu nháp, cấu hình hiện tại `gpt-6-luna`; chi tiết trong LOG
website-qa cùng ngày):

| Chỉ số | Kết quả |
|---|---|
| recall@5 | web1 0,389, web2 0,463 |
| ctx_precision | dưới 0,1 |
| fact recall khi đưa đúng chunk (oracle) | 0,926 |
| fact recall khi chạy thật (real) | 0,537 |

Bước sinh làm tốt khi có đúng chunk, nên điểm nghẽn nằm ở truy xuất. Chunk đúng thiếu trong ngữ
cảnh ở 8–10 trên 18 câu, vì ba nguyên nhân:

- định tuyến sai sang catalog;
- chunk đúng bị xếp ngoài top 6;
- chunk đúng không có trong danh sách ứng viên.

**Hệ quả cho luồng duyệt.** Nếu truy xuất kém, phần lớn câu bị Hỏi hoặc Sửa sẽ do tìm sai chunk,
không do tài liệu sai. Khi đó kho đính chính thành nơi vá lỗi tìm kiếm. Hàng duyệt bị dồn, và các
mục `corrects` sai bản chất: tài liệu đúng nhưng bị ghi là sai. Vì vậy cần đặt cổng như sau:

- **Trước L3 (học và dùng lại):** đo lại trên bộ vàng tài liệu kỹ thuật đã duyệt (GD1, kế hoạch
  §9) và đạt ngưỡng do Toma chốt. Đề xuất recall@5 ≥ 0,85, chunk đúng trong ngữ cảnh ≥ 0,85 và
  câu không trả lời được thì từ chối đúng.
- **L0 (chỉ ghi nhận) chạy song song được.** Câu hỏi thật của nhân viên CRM bổ sung vào bộ vàng.
  Lý do của Hỏi/Sửa nên tách ba nhóm: *tìm sai nguồn*, *tài liệu thiếu hoặc sai*, *diễn đạt sai*.
  Như vậy mỗi phản hồi chỉ ra đúng tầng cần sửa.

## 5. Lộ trình đề xuất

| Mốc | Nội dung | Điều kiện xong |
|---|---|---|
| **L0 · Ghi nhận** | Ba nút trên widget CRM, bảng phản hồi lưu đủ câu hỏi, câu trả lời, chunk và `doc_version`, xem trong Workspace. Chưa gọi CRM. Sửa `retrieved_chunk_ids` | Đo được tỷ lệ bấm và tỷ lệ Hỏi/Sửa trên nhóm thử |
| **L1 · Tín hiệu tự động** | Trường `coverage`/`conflict` trong lần sinh, kiểm trích dẫn bằng code, nhãn "chưa chắc chắn" | So cờ tự động với nhãn người ở L0; chọn ngưỡng tự gửi duyệt |
| **L2 · Duyệt qua CRM** | `CrmReviewProvider`, outbox, callback, trạng thái, hạn duyệt | Một vòng Hỏi → duyệt → kết quả về đủ trên staging |
| **L3 · Học và dùng lại** | Chunk `verified_qa` trong retrieval, vô hiệu theo `doc_version`, xuất bộ vàng, danh sách lỗ hổng tài liệu | Câu đã duyệt được trích lại; nạp lại tài liệu chuyển câu liên quan sang `stale` |
| **L4 · Tùy chọn** | Trả thẳng câu đã duyệt; LLM chấm offline trên mẫu để hiệu chỉnh | Có ngưỡng hiệu chỉnh trên dữ liệu thật |

## 6. Cần Toma chốt trước khi làm

1. **Xác nhận của nhân viên thường có được lưu thẳng thành tri thức không?** Đề xuất của báo cáo:
   không. Chỉ chuyên gia hoặc người duyệt mới xuất bản (R1).
2. ~~"model" trong payload~~: **model AI** (chốt 15/12).
3. ~~Ai là người nhận~~: v1 **một người cố định** `76a12432-5b85-4cc4-ae14-54f085cf4f67`, gửi qua
   `user_id` của API CRM (chốt 15/12).
4. ~~CRM báo kết quả về bằng cách nào~~: **CRM gọi API của QS** khi người duyệt sửa hoặc xác nhận
   (chốt 15/12). Còn chờ đặc tả API gửi duyệt phía CRM: URL, xác thực, schema, mã lỗi.
5. Câu Sửa có thông tin ngoài tài liệu: đề xuất **không sửa chunk gốc**, dùng lớp đính chính và
   bổ sung (mục 4.6). Chờ Toma duyệt hướng này.
6. ~~Kênh website~~: **chỉ kênh CRM**, website không gửi duyệt (chốt 15/12).
7. Người duyệt cũng là người dùng crm-agent: chấp nhận cho người này tự duyệt câu của mình
   (mục 4.1) không?

## 7. Nguồn chính

Kết quả nghiên cứu ngày 15/12/2026, do một agent tìm và đọc. Các link dưới đây chưa được mở lại để
kiểm từng con số.

- Google Research, *Sufficient Context* (ICLR 2025): <https://arxiv.org/abs/2411.06037>, [blog](https://research.google/blog/deeper-insights-into-retrieval-augmented-generation-the-role-of-sufficient-context/)
- CRAG: <https://arxiv.org/abs/2401.15884>
- Xu và cộng sự, *Knowledge Conflicts for LLMs: A Survey* (EMNLP 2024): <https://arxiv.org/abs/2403.08319>
- Astute RAG: <https://arxiv.org/abs/2410.07176>; *DRAGged into Conflicts*: <https://arxiv.org/abs/2506.08500>
- Vectara HHEM: <https://huggingface.co/vectara/hallucination_evaluation_model>; MiniCheck: <https://arxiv.org/abs/2404.10774>
- Azure groundedness: <https://learn.microsoft.com/en-gb/azure/ai-services/content-safety/concepts/groundedness>; AWS Bedrock contextual grounding: <https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-contextual-grounding-check.html>
- Anthropic Citations: <https://platform.claude.com/docs/en/build-with-claude/citations>
- Guru, xác minh thẻ: <https://help.getguru.com/docs/verifying-and-unverifying-cards>
- Intercom Fin, gợi ý cải thiện: <https://www.intercom.com/help/en/articles/11394959-use-ai-powered-suggestions-to-improve-fin>; Human in the Loop: <https://www.intercom.com/help/en/articles/16198358-ask-a-teammate-for-help-with-fin-s-replies-human-in-the-loop>
- Glean Answers: <https://docs.glean.com/user-guide/knowledge/answers/what-are-answers-and-how-do-they-work>
- Moveworks Knowledge Insights: <https://docs.moveworks.com/ai-assistant/assistant-insights/knowledge-insights>
- Salesforce Einstein audit và feedback: <https://developer.salesforce.com/blogs/2024/07/the-einstein-audit-and-feedback-data-model-in-data-cloud.html>
- LangSmith annotation queues: <https://docs.langchain.com/langsmith/annotation-queues>; Langfuse: <https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues>
- Beck và cộng sự, automation bias: <https://arxiv.org/abs/2509.08514>
- PoisonedRAG (USENIX Security 2025): <https://www.usenix.org/conference/usenixsecurity25/presentation/zou-poisonedrag>
- Redis LangCache, ngưỡng semantic cache: <https://redis.io/docs/latest/develop/ai/langcache/concepts/>; vCache: <https://arxiv.org/abs/2502.03771>
