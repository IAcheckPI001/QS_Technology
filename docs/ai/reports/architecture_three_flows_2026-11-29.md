# Kiến trúc ba luồng xử lý của QS Technology

Đối chiếu mã nguồn ngày 29/11/2026 trên nhánh `feature/deploy_ai_service`, tại HEAD `07f7cdc` cùng các thay đổi đang có trong workspace. Các ví dụ dưới đây minh họa đường đi theo code. Kết quả thực tế của LLM còn phụ thuộc vào câu hỏi, cấu hình và dữ liệu đủ điều kiện tại thời điểm chạy.

## 1. Bản đồ hệ thống

Website và CRM dùng chung FastAPI để xác thực yêu cầu, quản lý phiên và phát SSE. Website phân tích câu hỏi thành kế hoạch tra cứu. CRM ở chế độ agent để LLM chọn công cụ qua nhiều bước. Cả hai đọc cùng kho tài liệu `doc_chunks_v2` khi cần tra tài liệu. Chunking chạy theo từng lần xử lý tài liệu bằng CLI và cấp dữ liệu cho kho đó.

```mermaid
flowchart LR
    Web["Khách website"] --> BFF["Widget và BFF"]
    BFF --> Platform["FastAPI và chat-platform"]
    Staff["Nhân viên qua CRM backend"] --> Platform
    Platform -->|Website hoặc CRM pipeline| QA["Luồng hỏi đáp"]
    Platform -->|CRM agent| Agent["AgentRunner"]
    QA --> Retrieval["RetrievalPipeline"]
    Agent -->|product_docs_ask| Retrieval
    Agent -->|crm_schema và crm_query khi bật| CRM["CRM Reporting API"]
    Retrieval -->|Đọc| Chunks[("doc_chunks_v2")]
    Platform --> History[("Phiên, lịch sử và trace")]
    PDF["PDF và catalog biên soạn"] --> Ingest["doc-ingest CLI"]
    Ingest -->|Xuất JSONL| Loader["chunking_loader"]
    Loader -->|Nạp| Chunks
```

`RetrievalPipeline` xử lý từ làm rõ đến thực thi kế hoạch. Khâu viết câu trả lời nằm ở `AnswerComposer` của pipeline chat hoặc trong vòng lặp của `AgentRunner`. CRM Reporting API cung cấp dữ liệu nghiệp vụ như số lượng phiếu, còn kho chunk cung cấp nội dung tài liệu như hướng dẫn kỹ thuật. [Kiến trúc dự án](../architecture.md) · [Khởi tạo dịch vụ](../../../backend/app/main.py) · [RetrievalPipeline](../../../backend/app/modules/chatbot/stages/retrieval_pipeline.py)

## 2. Vòng đời dùng chung của một lượt chat

```mermaid
sequenceDiagram
    participant Caller as Widget BFF hoặc CRM backend
    participant API as FastAPI
    participant DB as Phiên và lịch sử
    participant Chat as ChatbotService
    Caller->>API: POST chat kèm service key đúng kênh
    API->>API: Xác thực key, kiểm schema và cấu hình provider
    API->>DB: Tạo phiên hoặc kiểm quyền dùng lại phiên
    opt Phiên đã có
        API->>DB: Chiếm lease cho lượt hiện tại
    end
    alt Lỗi trước khi mở stream
        API-->>Caller: HTTP JSON 4xx hoặc 503
    else Đủ điều kiện mở stream
        API-->>Caller: SSE và header X-Session-ID
        API->>Chat: InboundRequest đã chuẩn hóa theo kênh
        Chat->>Chat: SecurityStage
        alt Nội dung bị chặn
            Chat->>DB: Ghi blocked
            API-->>Caller: SSE error request_blocked
        else Nội dung hợp lệ
            Chat->>DB: Đọc history completed và ConversationState
            Chat->>Chat: Prune rồi chạy pipeline hoặc agent
            alt Lượt hoàn tất
                Chat-->>API: Các phần câu trả lời
                API-->>Caller: SSE delta
                Chat->>DB: Ghi completed và trạng thái mới
                API-->>Caller: SSE done
            else Xử lý thất bại sau khi nạp ngữ cảnh
                Chat->>DB: Ghi error và phần đã stream nếu có
                API-->>Caller: SSE error
            else Client ngắt giữa lượt
                Chat->>DB: Cố gắng ghi cancelled bằng phiên DB riêng
            end
        end
        API->>DB: Giải phóng lease nếu đã chiếm
    end
```

- **Ai gọi API.** Widget gọi `/api/chat` cùng origin. BFF giữ service key, quản lý khách và phiên bằng cookie HttpOnly, gọi `POST /chat/website` rồi chuyển tiếp SSE và bỏ `session_id` khỏi `done` gửi trình duyệt. CRM backend gọi `POST /chat/crm` với `user_id` của nhân viên đã xác thực, có thể kèm `crm_access_token`. Phiên CRM gắn với integration và nhân viên. [Widget BFF](../../../widget-backend/src/routes.js) · [Router chat](../../../backend/app/modules/chatbot/routers/chat.py)
- **Lỗi trước stream.** Key thiếu hoặc sai trả `401`, key đúng nhưng sai kênh trả `403`, phiên không dùng được trả `404`, phiên đã có lượt đang chạy trả `409 session_busy`, schema sai trả `422`, provider chưa cấu hình hoặc lỗi tầng dữ liệu có thể trả `503`. Lease ngăn hai lượt chạy đồng thời trên cùng phiên đã có. Gửi lại sau khi lượt cũ kết thúc vẫn có thể tạo lượt mới vì `Idempotency-Key` hiện chỉ được lưu. [API contract](../api_guidelines.md) · [Quyền truy cập phiên](../../../backend/app/modules/chatbot/services/session_access.py)
- **Khi stream đã mở.** Lỗi chuẩn bị ngữ cảnh là `context_error`. Lỗi phân tích hoặc dựng câu trả lời là `analysis_error`, lỗi kết thúc vòng agent có thể là `agent_error`, lỗi provider có thể thành `provider_error`. Lượt kết thúc thành công khi client nhận `done`, kể cả khi kết quả là hỏi lại hoặc báo thiếu dữ liệu. `status` cần bật `CHAT_STATUS_EVENTS_ENABLED`. `sources` đến sau các `delta` và trước `done` khi bật `CHAT_SOURCES_ENABLED`, có cấu hình ký URL và có nguồn được trích. [Ánh xạ SSE](../../../backend/app/modules/chatbot/routers/sse.py) · [ChatbotService](../../../backend/app/modules/chatbot/services/chat_service.py)

## 3. CRM agent

### Một lượt agent chạy thế nào

1. Với `CRM_CHAT_FLOW=agent` và runner đã khởi tạo, `ChatbotService` chuyển lượt CRM cho `AgentRunner` sau khi kiểm nội dung và chuẩn bị ngữ cảnh. `CRM_CHAT_FLOW=pipeline` chuyển CRM sang luồng phân tích và tra cứu ở mục 4, vẫn dùng quyền tài liệu của kênh CRM. [Khởi tạo ứng dụng](../../../backend/app/main.py) · [ChatbotService](../../../backend/app/modules/chatbot/services/chat_service.py)
2. Runner chờ slot xử lý rồi lập prompt từ tin nhắn, các lượt gần nhất, `facts` của phiên và hướng dẫn của công cụ khả dụng. LLM có thể trả lời hoặc đề nghị gọi tool. Registry kiểm tham số và điều kiện chạy. Tool tương thích có thể chạy song song. Kết quả hoặc mã lỗi của mỗi lệnh gọi được đưa về cho LLM cùng ngân sách còn lại. [AgentRunner](../../../backend/app/modules/chatbot/agent/runner.py) · [ToolRegistry](../../../backend/app/modules/chatbot/tools/registry.py)
3. Theo mặc định trong code, vòng lặp có tối đa 6 bước, giới hạn chung 8 lần gọi tool, ngưỡng 40.000 token đầu vào cộng dồn và deadline 60 giây sau khi có slot. Runner có thể dừng sớm khi mơ hồ, lặp lại lỗi hoặc kết quả rỗng, hay chạm ngân sách. Khi còn bước và đủ điều kiện, runner có thể ép gọi tool để lấy căn cứ cho câu nghiệp vụ hoặc ép sửa một lần với lỗi tham số có thể sửa. Khi cần bước chốt, LLM được gọi với `tool_choice=none` trong thời gian còn lại. [Cấu hình](../../../backend/app/core/config.py) · [AgentRunner](../../../backend/app/modules/chatbot/agent/runner.py)
4. Khi hoàn tất, runner lọc trích dẫn `[S#]` ngoài lượt và gửi câu trả lời cuối trong **một** `delta`. Lượt thành công cập nhật ngữ cảnh model và `facts` có cấu trúc, ví dụ định danh hoặc thứ tự từ danh sách gần nhất. Lượt hỏi lại của agent dựa vào history và `facts.pending_reason`, qua cơ chế riêng với `PendingClarification` của website. [AgentRunner](../../../backend/app/modules/chatbot/agent/runner.py) · [Cập nhật trạng thái phiên](../../../backend/app/modules/chatbot/clarification/state_update.py)

```mermaid
sequenceDiagram
    participant A as AgentRunner
    participant L as LLM
    participant T as ToolRegistry
    participant D as Pipeline tài liệu
    participant C as CRM Reporting API
    loop Khi còn ngân sách và cần thêm bằng chứng
        A->>L: Tin nhắn, lịch sử, facts và tool được bật
        L-->>A: Câu trả lời hoặc tool calls
        opt Có tool calls
            A->>T: Kiểm tham số và gọi tool
            alt product_docs_ask
                T->>D: Làm rõ, phân tích, catalog và tra chunk
                D-->>T: Kết quả có cấu trúc và nguồn S#
            else crm_schema hoặc crm_query khi bật
                T->>C: Đọc schema hoặc gửi truy vấn đã kiểm
                C-->>T: Dữ liệu hoặc lỗi từ CRM
            end
            T-->>A: ToolOutcome hoặc lỗi có mã
        end
    end
    opt Cần bước chốt
        A->>L: Tổng hợp kết quả với tool_choice=none
        L-->>A: Câu trả lời cuối
    end
```

### Các tình huống cần minh họa

| Ví dụ | Nhánh xử lý | Điều người dùng thấy |
|---|---|---|
| “F54 lắp đặt thế nào?” hoặc “So sánh F54 và F86” | `product_docs_ask` chạy pipeline tra cứu trên trạng thái con, có thêm `CatalogLookupStage` để tìm model theo bảng khả năng. Nếu cần tra tài liệu, pipeline lấy chunk, nhóm nguồn theo câu hỏi và model. | Agent tổng hợp và trích nguồn đủ căn cứ, nêu phần thiếu hoặc hỏi lại khi tool báo mơ hồ. |
| “Tháng trước có bao nhiêu phiếu hỗ trợ?” | Khi `CRM_REPORT_ENABLED=true`, agent có thể gọi `crm_schema` để xem bảng/cột, rồi `crm_query` ở mode `aggregate`. Với yêu cầu liệt kê, dùng mode `list` và gửi thêm truy vấn đếm để lấy tổng. Backend kiểm `RawQuery`, đường dẫn, kiểu, bộ lọc và khoảng ngày trước khi gửi sang CRM. | Số liệu hoặc danh sách trong quyền của token nhân viên. Công cụ truy vấn CRM mặc định tắt. |
| “Cho chi tiết khách thứ 2” sau khi vừa liệt kê | History và `facts` giúp nối số thứ tự với định danh đã ghi từ danh sách gần nhất. Agent có thể dùng định danh để tra tiếp. | Có thể tiếp tục cùng đối tượng. Báo cáo CRM dev vẫn ghi nhận lỗi câu nối tiếp khi cần tái dựng điều kiện truy vấn trước. |
| Nhiều nhân viên trùng tên, truy vấn rỗng hoặc sai tham số | Trùng tên có thể sinh `ambiguous` và dừng để hỏi lại. CRM trả 0 dòng được ghi là `empty`. Sai tham số có mã lỗi cho LLM sửa. `403` của Reporting API là lỗi quyền ở tầng tool, khác `403` của endpoint chat. | Hỏi lựa chọn, nêu kết quả rỗng theo điều kiện đã tra, hoặc nói phần nào chưa lấy được. Tool lỗi vẫn có thể kết thúc bằng `done` nếu agent viết được câu trả lời. |
| Vòng lặp dừng vì giới hạn hoặc hết deadline | Khi còn thời gian, runner yêu cầu LLM chốt theo dữ liệu đã xác minh và điều kiện thực sự đã áp. Hết thời gian hoặc câu chốt rỗng có thể sinh SSE `agent_error`. | Câu trả lời có phạm vi hẹp hơn hoặc lỗi kết thúc lượt. |

Ở workspace đang đọc, `CRM_IDENTIFIER_GUARD` có ba chế độ `off/log/enforce`, mặc định `log` ghi dấu hiệu định danh thiếu nguồn hoặc sai loại. Chế độ `enforce` mới chặn query đó. Reporting API áp quyền dữ liệu theo Bearer của nhân viên, với `user_id` là giá trị dự phòng theo contract cũ khi thiếu token. [Khởi tạo bộ tool](../../../backend/app/modules/chatbot/agent/setup.py) · [Tra tài liệu](../../../backend/app/modules/chatbot/tools/product_docs.py) · [Truy vấn CRM](../../../backend/app/modules/chatbot/tools/crm_query.py) · [Trạng thái CRM](../flows/crm-agent/STATE.md)

## 4. Website QA

```mermaid
flowchart TD
    Start["Ngữ cảnh phiên đã được chuẩn bị"] --> Mode{"Phiên ở chế độ bot?"}
    Mode -->|Không| Human["Thông báo trạng thái nhân viên"]
    Mode -->|Có| Pending{"Tin nhắn khớp chắc chắn với câu hỏi làm rõ?"}
    Pending -->|Có| Resume["Dựng lại phân tích từ ý đang chờ"]
    Pending -->|Không| Analyze["LLM phân tích intent, model và từng ý"]
    Resume --> Plan["Lập và chạy kế hoạch theo từng ý"]
    Analyze --> Plan
    Plan -->|Ý có thể tra cứu| Search["Embedding và hybrid search"]
    Plan -->|Ý thiếu thông tin hoặc thiếu tài liệu| Hold["Kết quả làm rõ hoặc no_docs"]
    Plan -->|Chào hỏi, ngoài phạm vi hoặc handoff| Special["Kết quả tác vụ tương ứng"]
    Search --> Fixed
    Hold --> Fixed
    Special --> Fixed{"Cả lượt phù hợp mẫu trả lời cố định?"}
    Fixed -->|Có| FixedReply["Mẫu câu phù hợp"]
    Fixed -->|Không| Compose["AnswerComposer với nguồn S# nếu có"]
    Human --> Out["SSE delta, ghi history, SSE done"]
    FixedReply --> Out
    Compose --> Out
```

1. `ContextLoader` lấy các lượt `completed` và `ConversationState`, sau đó `Prune` rút lịch sử theo ngân sách ngữ cảnh. Ở chế độ `awaiting_agent` hoặc `with_agent`, service trả thông báo trạng thái tương ứng. [ChatbotService](../../../backend/app/modules/chatbot/services/chat_service.py)
2. `ClarificationResumeStage` thử khớp tin nhắn với phần đang chờ. Nếu khớp chắc chắn, hệ thống vá các ý đang chờ và bỏ lần gọi LLM phân tích. Với các câu còn lại, `AnalysisStage` gọi LLM lấy intent, thực thể, ngôn ngữ và các câu con chuẩn hóa tiếng Việt. Registry quyết định nguồn tra cứu và điều kiện làm rõ. Phiên bản mặc định `r0` dùng định tuyến cơ bản theo intent và registry. [Làm rõ](../../../backend/app/modules/chatbot/stages/clarification_resume_stage.py) · [Registry](../../../backend/app/modules/chatbot/extraction/registry.py)
3. Planner chia thành tác vụ theo từng ý. Retriever tạo embedding của câu con, đưa vào `match_doc_chunks_v2` cùng câu tìm từ khóa. Tìm theo vector và toàn văn được gộp theo thứ hạng RRF. Nếu tập mục tiêu đầu rỗng và intent có cấu hình dự phòng, retriever mới tra tập dự phòng. Chunk lá giúp khớp câu hỏi, chunk cha có thể được lấy thêm để giữ ngữ cảnh. Các đoạn đưa cho LLM được gán `S1`, `S2` theo lượt. [ExecutionStage](../../../backend/app/modules/chatbot/stages/execution_stage.py) · [Retriever](../../../backend/app/modules/chatbot/retrieval/retriever.py) · [SQL tra cứu](../../../backend/sql/doc_chunks_v2.sql)
4. Với cả lượt chỉ thuộc nhóm phù hợp như chào hỏi, ngoài phạm vi hoặc chỉ handoff và có mẫu cho ngôn ngữ đó, service dùng câu cố định. Trường hợp còn lại `AnswerComposer` nhận kết quả tác vụ, nguồn và thông tin làm rõ, rồi stream qua một lần gọi LLM để trả lời. History lưu kết quả và trạng thái tiếp theo. [Chọn câu cố định](../../../backend/app/modules/chatbot/orchestration/direct_response.py) · [AnswerComposer](../../../backend/app/modules/chatbot/stages/answer_composer.py)

| Ví dụ | Điều xảy ra |
|---|---|
| “Cách lắp F54?” | Khi phân tích chọn đúng intent và có tài liệu đủ điều kiện, pipeline tìm chunk theo model và chủ đề. Composer diễn giải theo nguồn, kèm `[S#]`, rồi client nhận các `delta` và `done`. |
| “Tôi đang dùng F54, hướng dẫn lắp. Mẫu còn lại có cổng gì?” | Nếu ý đầu rõ và ý thứ hai chưa xác định model, pipeline vẫn tra ý đầu, giữ ý thứ hai trong `pending` và hỏi lại. Câu “F86” ở lượt tiếp theo có thể khớp với `pending` và tiếp tục đúng ý còn thiếu. |
| “Cài thông số này ở đâu?” khi chưa biết model | Tùy intent và ngữ cảnh, pipeline giữ ý cần model để hỏi lại, hoặc trả lời ở mức chung rồi hỏi tên model. Trạng thái phiên có giới hạn số lần hỏi lại và thời hạn cho câu hỏi đang chờ. |
| “Xin chào”, câu ngoài phạm vi hoặc “Cho gặp kỹ thuật viên” | Có thể dùng mẫu câu ở ngôn ngữ hỗ trợ. Với yêu cầu gặp người, nhánh handoff hiện dùng `DisabledHandoffProvider`, nên có lời phản hồi nhưng phiên vẫn ở chế độ bot khi không có ticket. |
| Model có trong hệ thống nhưng chưa có tài liệu, truy vấn không trúng hoặc tra cứu lỗi | Kế hoạch có thể đánh dấu `no_docs` trước khi tìm, task tìm có thể chạy xong với 0 hit, hoặc task có thể mang `retrieval_error`. Composer dùng trạng thái từng ý để báo thiếu tài liệu hoặc chưa tra được. Snapshot phân biệt `no_hits`, `error` và `partial_error`. |

Website chỉ tra chunk `public`. CRM dùng cùng bộ tra cứu với `public` và `internal`. Bộ lọc trạng thái áp cả khi tìm và khi đọc chunk cha. [Đối tượng xem tài liệu](../../../backend/app/modules/chatbot/retrieval/audience.py) · [Repository v2](../../../backend/app/modules/chatbot/repositories/doc_chunk_v2_repository.py) · [Prompt trả lời](../../../backend/app/modules/chatbot/prompts/answer.py)

## 5. Trích xuất và chunking tài liệu

Đơn vị xử lý là **một lần chạy tài liệu**, thường có PDF, `doc_id`, profile và manifest. Profile quy định ngưỡng và quy tắc theo nhóm tài liệu. Manifest gắn metadata của tài liệu như loại, model, phạm vi và các trang cần loại. Người vận hành có thể đưa PDF trực tiếp hoặc dùng `crm-plan` và `crm-fetch` để chọn, tải và chuẩn bị manifest nháp. [Thiết kế doc-ingest](../flows/doc-ingest/README.md) · [CLI](../../../backend/app/modules/doc_ingest/cli.py)

```mermaid
flowchart TD
    PDF["PDF thủ công hoặc CRM fetch"] --> S0["S0 đo chất lượng theo trang"]
    S0 --> OCR{"Trang cần OCR?"}
    OCR -->|Có| Scan["Docling với RapidOCR"]
    OCR -->|Không| Text["Docling đọc lớp chữ"]
    Raw["Raw đã parse"] --> S1["S1 chuẩn hóa và kiểm V-01 khi có dữ liệu"]
    Scan --> S1
    Text --> S1
    S1 --> Normal["NormalizedElement, bảng logic, ảnh và review queue"]
    Normal -->|Có manifest và chạy build| Build["Chia chunk, kiểm CQ và cổng 2b"]
    Normal -->|Chỉ chuẩn hóa| ReviewReport["Báo cáo HTML của run"]
    Curated["Catalog biên soạn"] --> Manual["curated-build"]
    Build --> Status["Tính review_status từ chất lượng và duyệt"]
    Manual --> Status
    Status --> Rows["doc_chunks_v2.jsonl"]
    Rows --> Check["Loader kiểm các dòng và model"]
    Check -->|Dry run| Summary["Tóm tắt lỗi hoặc thống kê"]
    Check -->|Apply và dữ liệu hợp lệ| Embed["Tạo embedding cho chunk lá"]
    Embed --> DB[("Ghi doc_chunks_v2 trong một transaction")]
```

1. **Đọc từng trang.** S0 đo lớp chữ và tín hiệu hình ảnh để chọn OCR theo trang. Docling trích cấu trúc, còn bản đo PDF cung cấp chữ và vị trí để đối chiếu. Có thể chạy lại từ `--raw-dir` để dùng kết quả parse đã có. Lỗi Docling/OCR làm lần chạy dừng với lỗi, tránh tiếp tục build từ bộ trang thiếu. [S0](../../../backend/app/modules/doc_ingest/s0.py) · [CLI](../../../backend/app/modules/doc_ingest/cli.py)
2. **Chuẩn hóa.** S1 nhận diện phần đầu/cuối trang, mục lục, phân cấp mục, trang in, hình, chú thích, bảng và danh sách. Bước nhận diện hình chạy trước bước ghép bảng để phân biệt ảnh chụp với bảng thật. V-01 kiểm độ phủ chữ khi có dữ liệu đo. Run lưu `normalized/`, `review_queue.jsonl`, nhật ký quy tắc và báo cáo HTML để đối chiếu trang gốc. [Chuẩn hóa](../../../backend/app/modules/doc_ingest/pipeline.py) · [Contract C1](p1_normalization_contract.md)
3. **Chia chunk.** Có manifest thì `run` có thể gọi `build` ở cuối. Cũng có thể chạy `build` riêng trên run cũ. Chunker tạo đoạn độc lập hoặc cụm cha–con dựa vào cấu trúc, như đoạn văn, bảng và quy trình. Chunk mang trang, mục, vùng PDF, model, hash nội dung và các cờ cần duyệt. Chữ OCR từ hình dùng làm từ khóa hoặc nhãn, còn thân chunk giữ nội dung đã trích theo quy tắc. [Chunker](../../../backend/app/modules/doc_ingest/build/chunker.py) · [Contract C2](p2_chunk_contract.md)
4. **Duyệt và xuất.** Chunk có mã chặn hoặc thiếu verdict `ok` đúng hash giữ `draft`. Nhánh PDF còn cần cổng 2b đánh giá ranh giới chunk đạt với nhãn đã xác nhận, và chunk lá cần phần làm giàu tiếng Việt được duyệt ở 2c. Nhánh `curated-build` có điều kiện xác minh nguồn biên soạn riêng thay 2b/2c. Kết quả gồm `doc_chunks_v2.jsonl`, báo cáo chất lượng và hồ sơ review. [Quy tắc xuất v2](../../../backend/app/modules/doc_ingest/export/doc_chunks_v2.py) · [Trạng thái doc-ingest](../flows/doc-ingest/STATE.md)
5. **Nạp kho tra cứu.** `load_ingest_run` kiểm schema, model và quan hệ cha–con. Chế độ `--dry-run` chỉ kiểm và thống kê. Chế độ `--apply` tạo embedding cho các chunk lá trước, rồi trong một transaction thay bộ dòng cùng `doc_id + doc_version`, ghi cha trước để liên kết con. Loader giữ `review_status` từ file xuất. Ảnh được đưa lên Storage ở bước `publish-assets` riêng. [Loader](../../../backend/app/modules/chunking_loader/load_ingest_run.py) · [CLI xuất ảnh](../../../backend/app/modules/doc_ingest/cli.py)

| Đầu vào hoặc kết quả | Điểm rẽ cần thể hiện |
|---|---|
| PDF có lớp chữ ổn định, PDF scan hoặc PDF có trang lai | Quyết định OCR theo từng trang. Với trang lai và bản OCR khó đọc, run có thể sinh mục review. Ghi rõ phiên bản pipeline nếu trình bày số đo của lần chạy cụ thể. |
| Bảng qua hai trang hoặc chữ nằm trong ảnh | S1 ghép bảng theo cấu trúc và lưu trang/vị trí để người duyệt kiểm. Hình có thể chỉ còn caption và từ khóa, khiến chunk trung thực với phần trích xuất nhưng thiếu dữ kiện để trả lời câu hỏi. |
| Chưa có manifest hoặc chạy `--no-build` | Run kết thúc ở dữ liệu chuẩn hóa và báo cáo. Chưa có tệp chunk để loader nạp. |
| Chunk có lỗi OCR hoặc sai nội dung | Hàng review lưu lỗi và căn cứ. Nếu còn blocker hoặc chưa đạt điều kiện duyệt, file xuất mang `draft`, kể cả khi loader đã nạp vào DB. |

## 6. Những điểm ảnh hưởng đến kết quả người dùng

| Quan sát | Cách đọc trong báo cáo |
|---|---|
| Có 983 chunk active, **0 approved** tại lần đo 26/11/2026 | Đây là ảnh chụp Supabase được ghi trong `doc-ingest/STATE.md`. Với mặc định `RETRIEVAL_APPROVED_ONLY=true`, nếu kho vẫn chưa có chunk approved thì cả Website QA và phần tra tài liệu của CRM agent đều không tìm được chunk đủ điều kiện. Dữ liệu Reporting API của CRM có đường xử lý riêng. |
| Chunk đúng PDF nhưng câu hỏi vẫn tìm hụt | Cổng CQ, 2b và 2c kiểm cấu trúc, độ trung thực và phần làm giàu. Khả năng một câu hỏi tìm ra đúng đoạn còn phụ thuộc routing, từ khóa, embedding và độ đủ thông tin. Kho tài liệu chưa có cổng kiểm “tìm được” trước khi duyệt, theo I-61. |
| Agent có kết quả CRM nhưng câu trả lời vẫn sai | Trong lần đo 23 câu trên CRM dev ngày 28/11, 14 đúng, 5 lệch và 4 sai. Các vấn đề quan sát gồm chọn sai bảng hoặc điều kiện, mất ngữ cảnh ở câu hỏi tiếp nối và dừng trước khi tra đủ. Đây là kết quả của lần đo đó. |
| Tài liệu tổng quan và code lệch nhau | `architecture.md` còn vẽ điểm nối nạp chunk là “chưa nối” và README doc-ingest còn nhắc bảng v1 ở phần ranh giới. Luồng đang đọc được xác định theo code khởi tạo `DocChunkV2Repository`, loader v2 và STATE mới hơn. Code SSE cũng đã có `status` và `sources` theo cờ, dù một số dòng tóm tắt cũ ghi chưa có. |

[Trạng thái doc-ingest và số liệu DB](../flows/doc-ingest/STATE.md) · [Đánh giá khả năng tìm chunk](chunk_pass_vs_retrieval_2026-11-26.md) · [Kết quả CRM dev](crm_agent_run_2026-11-28.md) · [Khởi tạo ứng dụng](../../../backend/app/main.py) · [SSE](../../../backend/app/modules/chatbot/routers/sse.py)

Khi minh họa một lượt đã chạy, dùng `request_id` để theo log và `history_id` để mở lượt tương ứng. Xem `retrieval_snapshot` để biết tác vụ nào chạy và chunk nào được chọn. Ở CRM agent, xem thêm `agent_steps`, `final_reason` và dấu hiệu lỗi tool trong trace. Ở bước chunking, nối các nguồn đó về `doc_id`, trang PDF và `source_run` để so với báo cáo của lần xử lý tài liệu. [API tra cứu và trace](../api_guidelines.md) · [Dữ liệu lịch sử](../../../backend/app/modules/chatbot/services/chat_service.py) · [Xuất nguồn v2](../../../backend/app/modules/doc_ingest/export/doc_chunks_v2.py)

## 7. Bộ sơ đồ để trình bày

Có thể dùng cùng câu “Cách lắp F54?” xuyên suốt phần trình bày. Lần theo trang PDF tới chunk lá và chunk cha, rồi theo hai đường đi đến cùng kho dữ liệu. Ở website, kế hoạch tra cứu đến trực tiếp từ bước phân tích. Ở CRM agent, kế hoạch chạy bên trong `product_docs_ask`. Đổi điều kiện thành “chunk còn draft” để thấy ảnh hưởng của bộ lọc ở cả hai kênh.

| Sơ đồ | Câu hỏi cần trả lời trên slide | Cách chọn chi tiết |
|---|---|---|
| **Kiến trúc thành phần** | Ba luồng gặp nhau ở đâu? | Mở bằng sơ đồ mục 1. Đặt hai kênh chat online phía trên, luồng nạp offline phía dưới. Làm nổi điểm nối `doc_chunks_v2` và nguồn CRM Reporting API riêng. |
| **Sequence của vòng đời chat** | Một tin nhắn ra vào hệ thống theo thứ tự nào? | Dùng mục 2. Chọn một phiên có sẵn. Đánh dấu lease, ranh giới HTTP/SSE và thời điểm ghi history. |
| **Sequence của CRM agent** | Vì sao một yêu cầu có thể gọi LLM và tool nhiều lần? | Dùng vòng lặp và hai nhánh tool ở mục 3. Chọn một ví dụ yêu cầu số liệu, rồi chỉ ra chỗ sửa query hoặc chốt khi hết ngân sách. |
| **Flowchart quyết định của Website QA** | Vì sao có lúc tra tài liệu, có lúc hỏi lại hoặc dùng câu có sẵn? | Dùng mục 4. Minh họa một câu hai ý có một ý thiếu model và một tin nhắn bổ sung model ở lượt sau. |
| **Sơ đồ luồng dữ liệu của chunking** | Một tài liệu đi từ PDF tới kết quả tìm kiếm như thế nào? | Dùng mục 5. Đặt tên đầu ra ở các chặng Raw → NormalizedElement → JSONL → DB. Đánh dấu trạng thái `draft`/`approved` và điểm áp bộ lọc khi chat. |

Nếu thời gian trình bày ngắn, dùng ba slide chính gồm bản đồ thành phần, so sánh hai đường trả lời chat và đường đi từ PDF đến kho tra cứu. Giữ sequence chi tiết, các mã lỗi và ví dụ nhiều lượt trong phụ lục. Dùng chung quy ước hình thoi cho quyết định, hình trụ cho kho dữ liệu và nhãn trên mũi tên để phân biệt đọc, nạp và gọi API.
