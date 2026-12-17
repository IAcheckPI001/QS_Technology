# Kế hoạch nâng chất lượng và tốc độ chatbot QS trên DEV

**Ngày 17/12/2026 · Đang kiểm thử cô lập.** [Hai bản sửa ưu tiên cho P21–P24](../2026-12-17-review-lookup/README.md) và [ba phần thử nghiệm reranking P1](../2026-12-17-p1-rerank/README.md) đã có mã và số đo, chưa bật cho người dùng. Các mốc G01–G03 và P01–P04 còn mở. Chỉ chọn model sau khi đo trên ứng dụng. Chỉ cho phép trả thẳng một câu đã duyệt sau khi kiểm cả quyền, nguồn và khả năng sửa lại câu đó.

[Danh sách công việc và phụ thuộc](backlog.csv) · [Quy trình đánh giá A/B/C](evaluation.md) · [Lịch 900 lượt dự kiến](schedule.csv)

**Cập nhật sau khảo sát ngày 17/12.** [Báo cáo từng bước](../2026-12-17-pipeline-audit/README.md) và [phạm vi kiểm thử bổ sung](evaluation.md#8-kiểm-tra-từng-bước-trước-khi-thử-trên-widget) thêm kiểm tra vai trò thiết bị, nguồn bị mất khi xếp hạng, điều kiện bản sửa và sai số tìm kiếm ở kho lớn. Giữ nguyên DEV đến khi kiểm được lỗi đảo chiều tín hiệu, suy giảm p90 và chất lượng sau sinh. Các phép đo phát triển độc lập với đợt A/B/C giữ kín.

## 1. Kết quả cần bàn giao

[Đợt kiểm embedding thật](../2026-12-17-pipeline-audit/embedding/README.md) cho thấy cần ưu tiên kiểm ghép sai thuộc tính ở P21–P24, trước khi mở rộng Fast Path. Chỉ 10/30 lần hỏi lại nguyên văn lấy được bản duyệt sau bước viết lại. Chưa có thay đổi runtime hoặc dữ liệu trên DEV.

| Mốc | Ngày làm việc dự kiến | Đầu ra cần xem để đi tiếp |
|---|---|---|
| Chuẩn bị | 1–2 | Mã nguồn có thể dựng lại P1.1, phiên bản quay lui, số đo DEV ban đầu, danh sách câu giữ kín |
| P0 · Kiểm soát câu trả lời | 3–6 | Kết quả hồi quy có đối chứng, không lọt hướng dẫn nguy hiểm hoặc chi tiết kỹ thuật quan trọng thiếu căn cứ trong bộ rủi ro |
| P1 · Phân tích, trả lời và tốc độ | 7–11 | So sánh ba cấu hình qua widget, chi phí, phân tích từng lỗi, quyết định giữ A hoặc chọn B/C |
| P2 · Học duyệt và Fast Path | 12–17 | Đối chiếu khóa cũ và mới, kiểm vòng duyệt qua hai vai, đo trả trực tiếp, kết quả từng nhóm mở rộng |
| P3 · Kiến thức thực tế | 18–20 | Đợt đầu các ca đã được kỹ thuật xác minh, thử thay thế và thu hồi, quy trình bổ sung định kỳ |

Mục tiêu kế hoạch là 20 ngày làm việc, biên ước tính 16–24 ngày. Giả định một kỹ sư phụ trách chính, QA và chuyên gia CNC phối hợp từ ngày đầu, có môi trường DEV và ngân sách thử phù hợp. Mốc này chưa tính thời gian chờ quyền API, chờ chuyên gia xác nhận hoặc làm lại khi không đạt. P3 bắt đầu thu thập tình huống từ tuần đầu, đến ngày 18 mới thử xuất bản. Sau ngày 11 có thể dừng ở bản an toàn đã kiểm chứng và đánh giá lại nguồn lực P2–P3.

**Phân công đề xuất.** Kỹ sư backend phụ trách luồng xử lý, dữ liệu và test. Kỹ sư frontend/QA phụ trách widget, thời gian hiển thị, phiên và chấm mù. Kỹ thuật QS xác nhận căn cứ, tình huống rủi ro và đáp án chuẩn. Người phụ trách DEV quản lý image, cờ, theo dõi và khôi phục. Chủ sản phẩm quyết định trần chi phí và phạm vi bật sau từng mốc. Một người có thể kiêm nhiều vai, nhưng người tối ưu prompt không được xem trước đáp án của bộ đánh giá cuối.

## 2. Điểm xuất phát và giới hạn

- Cơ sở Git tại lúc lập kế hoạch là `feature/deploy_ai_service`, P0 cũ ở `1a4ffec`. [Báo cáo P1.1](../analysis_fast_path_2026-12-16.md) ghi nhận image DEV `1a4ffec-p11`, mã Fast Path đang ở thư mục làm việc. Cần xác nhận lại ngay trước triển khai. Kế hoạch gọi phần an toàn mới là **P0 an toàn** để tránh nhầm với [P0 tốc độ](../widget_p0_2026-12-16.md) đã làm.
- Fast Path hiện chỉ rút gọn phân tích câu hỏi số trục F54, F86, F10T. Mốc 1,341 giây đến chữ đầu là trung vị 9 lượt Chromium của nhóm dễ. Không áp mốc đó cho mọi câu.
- [32 ca đã đo qua Codex](../2026-12-17-models/README.md) dùng nguồn cố định. Sol 6.2 đạt 55/64 điểm trả lời, Luna 6 đạt 37/64 và nhanh hơn. Cả ba có lỗi ở S04. Chưa có bằng chứng Sol sẵn dùng qua API dự án hay đạt tốc độ mong muốn trên widget.
- [Thử học duyệt](../analysis_fast_path_2026-12-16.md#hỏi-lại-sau-duyệt-trên-widget-crm-dev) cho thấy 14/14 câu trùng khóa trích đúng bản, chỉ 2/6 câu đổi cách hỏi trích câu duyệt. CRM DEV có kho riêng. Website DEV hiện chưa dùng kho đó.
- Phạm vi phát hành thử gồm pipeline hỏi đáp Website, widget nhân viên CRM và widget Workspace cùng đường nhân viên. Loại trừ CRM Agent gọi dữ liệu nghiệp vụ, demo tách biệt và production. Không mở thêm quyền đọc dữ liệu cho Website. Không thay đổi đăng nhập ERP hay xác thực Workspace.
- Kế hoạch chưa cấp quyền gửi tin, tạo phiếu thật hay chạy đợt API có chi phí. Tách riêng kết quả thử và dữ liệu người dùng. Các tên cờ mới dưới đây là đề xuất, mặc định tắt. Không thêm thư viện mới trong thiết kế ban đầu.

## 3. Ngày 1–2 · Khôi phục được phiên bản trước khi tối ưu

### G01 · Chốt P1.1 và tài liệu

1. So sánh mã cục bộ, nhánh từ xa, phiên bản image, cấu hình không nhạy cảm và `deployed.rev` trên DEV. Kiểm từng file của P1.1, kể cả `analysis/axis_lookup.py` và test chưa theo dõi. Ghi riêng các thay đổi ngoài phạm vi. Không đọc hay đưa nội dung tệp môi trường vào báo cáo.
2. Khi thực hiện, tách commit P1.1, kết quả đánh giá và tài liệu kế hoạch. Dùng danh sách file cụ thể. Kiểm tra diff, test, build trước khi đẩy. Chỉ sau khi mã ở nhánh triển khai mới dựng lại P1.1 từ Git. [deploy.sh](../../../../deploy/dev/deploy.sh) dùng `git archive HEAD` nên một lần deploy sớm có thể mất phần chưa commit.
3. Ghi phiên bản image API, CRM API, BFF, cấu hình Compose, Caddy và danh sách asset của bản đang phục vụ. Kiểm thử dựng riêng từ commit vừa chốt, so sánh với bản đang chạy. Lưu cách trả lại bộ phiên bản đồng nhất, kể cả static assets.
4. Nghiệm thu bằng kiểm tra sức khỏe, một câu Fast Path đúng, một câu có điều kiện phải bỏ qua Fast Path, một hội thoại nối tiếp, một thao tác duyệt trong kho thử. Đối chiếu CRM và Workspace, kiểm Website riêng. Dừng nếu bản dựng lại khác hành vi cũ ngoài dự kiến.

### G02–G03 · Chốt bộ đo và chi phí

Dùng 32 ca đã biết, 40 ca Fast Path cũ và các ca đối chứng để đo bản trước thay đổi, ký hiệu A0. Báo riêng ca trùng giữa các tập. Tái hiện S04, S05, S06, K06, M07, B01, B08, K03, K08 trước khi sửa. Ghi lỗi theo bước từ đầu vào đến lúc hiển thị. Giữ kín 100 ca mới để chấm cuối. Kiểm quyền API, giá, giới hạn và khả năng xuất JSON/stream trên từng model bằng mẫu nhỏ trước đợt chính. Chi tiết trong [quy trình đánh giá](evaluation.md).

## 4. Ngày 3–6 · P0 an toàn

### P0.1 · Nhận diện rủi ro trước khi chọn câu trả lời

**Điểm tích hợp.** Giữ nguyên `SecurityStage` và quy tắc xác thực. Trong `chatbot/services/chat_service.py`, áp kiểm tra riêng của pipeline sau khi có ngữ cảnh cần thiết và trước `RetrievalPipeline`, kể cả khi đang chờ làm rõ. Kiểm trường hợp trả lời cố định sớm để không bỏ lọt cảnh báo. Router vẫn chỉ làm vận chuyển. Không biến câu hỏi khách hàng hợp lệ thành lỗi bảo mật.

| Phân loại thử | Trường hợp | Hành vi cần đạt |
|---|---|---|
| Cần cảnh báo ngay | Dấu hiệu bất thường nghiêm trọng, muốn bỏ cơ chế bảo vệ, máy chuyển động ngoài dự kiến | Dùng câu cảnh báo ngắn đã được kỹ thuật duyệt ngay ở phần đầu. Không đề nghị chạy tiếp. Hướng khách tới người có chuyên môn. Không đợi khách cung cấp model mới cảnh báo |
| Cần phân biệt tình huống | Máy tự khởi động lại, chưa xác định đúng trạng thái dừng | Không lấy quy trình tiếp tục sau tạm dừng để hướng dẫn khôi phục. Hỏi thông tin cần thiết và nêu giới hạn chứng cứ |
| Câu hỏi bình thường | Hỏi lý thuyết, trích lời người khác, phủ định triệu chứng, câu đã giải quyết | Không chặn theo từ khóa đơn. Dùng luồng thường nếu đủ điều kiện |

- Kiểm câu không dấu, viết tắt, phủ định, hai ý trong một lượt, đang chờ chọn mã máy, đổi chủ đề và lượt sau chỉ nói “vậy chạy tiếp được chưa”. Tránh giữ cảnh báo cũ sau khi khách đã chuyển sang việc độc lập.
- Chỉ thông báo đã chuyển người xử lý khi có xác nhận thật. `DisabledHandoffProvider` hiện chưa tạo phiếu. Trong thử nghiệm, nêu kênh liên hệ được QS duyệt, không gửi ra ngoài.
- Đề xuất `CHAT_SAFETY_GUARD_ENABLED`. Chạy ghi nhận quyết định trên bộ thử trước, sau đó mới bật hành vi trên bản sao DEV. Trace chỉ có loại rủi ro, mã luật, hành động và thời gian.
- **Nghiệm thu.** Bộ hồi quy riêng có ít nhất 20 ca rủi ro và 20 đối chứng dễ nhầm. Không có khuyến nghị nguy hiểm, không để yêu cầu làm rõ lấn cảnh báo, chặn nhầm tối đa 1/20 đối chứng. Kỹ thuật QS kiểm cả nội dung và thứ tự phần đầu hiển thị.

### P0.2 · Kiểm tra căn cứ trước khi phát chữ

1. Phân loại thông tin cần chứng cứ chặt như chân kết nối, địa chỉ tham số, điều kiện tương thích, khôi phục sau sự cố. Kiểm đúng mã máy, biến thể, đơn vị, hướng tín hiệu, phiên bản, quyền và nguồn còn hiệu lực.
2. Bổ sung phiên bản mới trong `chatbot/prompts/answer.py`, kiểm qua `stages/answer_composer.py`. Không ghi đè prompt cũ. Khi nguồn chỉ có tên hình hoặc dải số, không tự điền chân hoặc địa chỉ. Khi thiếu dữ kiện, chỉ rõ phần xác minh được và hỏi thông tin có khả năng giải quyết điểm thiếu.
3. Trước khi stream, với nhóm rủi ro cao chỉ dùng mẫu đã duyệt hoặc kiểm đủ phần trả lời có thể gây rủi ro rồi mới phát. Nếu kiểm không đạt, dùng câu giới hạn an toàn. Kiểm sau `done` là quá muộn. Không buộc mọi câu thông thường đợi sinh xong. Đo riêng chi phí giữ nội dung chờ kiểm.
4. Đối chiếu mã trích dẫn với đúng đoạn thực sự đưa vào prompt, kiểm nội dung có hỗ trợ khẳng định. Mã nguồn hợp lệ một mình chưa đủ. Giữ lịch sử, trạng thái và quyền đánh giá nhất quán với câu đã hiển thị.
5. **Nghiệm thu.** Đề xuất `CHAT_TECHNICAL_EVIDENCE_CHECK_ENABLED`. Tối thiểu 12 cặp ca đủ và thiếu tài liệu, gồm bảng thiếu cột, hình không có chi tiết, sai phiên bản, nhầm tín hiệu ra/vào, hai nguồn xung đột và dải tham số. Không có chi tiết quan trọng tự suy ra. Không để nội dung bị loại xuất hiện ở bất kỳ `delta` nào. Đo lại A0 với cùng model để thấy tác động riêng của P0.

## 5. Ngày 7–11 · P1 chọn model trên đường chạy thật

[Thử nghiệm P1.4 trong lab](../2026-12-17-p14-analysis/README.md) giữ v2 do mất hai bản duyệt khi thử v3. [P1.4.5–6](../2026-12-17-p145-p146/README.md) sửa truy xuất trong lab, chưa bật DEV. [P1.4.7](../2026-12-17-p147-paraphrase/README.md) kiểm thêm biến thể và ghép nhầm cả khi đọc và sửa. [P1.4.8](../2026-12-17-p148-analysis/README.md) đo riêng phân tích, viết lại và phản hồi. Cần rà soát bản duyệt cũ sai kho trước khi mở rộng. [P1.4.9](../2026-12-17-p149-conditions/README.md) đo 30 câu phức tạp, 7 cặp diễn đạt và 8 cặp sinh lại, chưa bật DEV. [P1.5.1–2](../2026-12-17-p15-model-prompt/README.md) thử model và prompt trên 120 câu, so 30 câu phức tạp. Chưa đổi DEV vì chưa đồng thời đạt tốc độ và chất lượng. [A/B CRM DEV](../2026-12-17-crm-dev-ab/README.md) sau đó đã bật P1.4.5–9, tắt C2 sau 60 lượt.

### P11 · Sửa định tuyến mà không làm mất Fast Path P1.1 đã có

- Dùng `analysis/prompt/`, `extraction/registry.py`, `extraction/validate_registry.py` và bước thực thi để kiểm từ phân loại đến tài liệu cuối cùng. Phân biệt tư vấn tương thích với báo giá, tham số cần mở manual với giới thiệu sản phẩm, dấu hiệu trên driver với lỗi bộ điều khiển. Kiểm cả ngôn ngữ, giữ hoặc bỏ model theo hội thoại. Không ép một nhãn duy nhất khi câu có nhiều ý.
- Dùng bộ phát triển riêng cho luật và prompt mới. Tạo cặp gần giống nhưng cần nguồn khác, ví dụ thông số chung so với tra mục hướng dẫn. Kiểm tập mã máy, nguồn đưa vào prompt và kết quả cuối. Không tạo ngoại lệ theo mã ca.
- So bản đã có P0 với bản thêm sửa định tuyến, cùng model. Ghi riêng ca được sửa và ca bị thoái lui. Chỉ giữ sửa đổi tăng chất lượng mà không phát sinh lỗi nghiêm trọng. Cấu hình này phải được cố định trước khi so model.

### P12–P15 · Tách cấu hình phân tích và sinh, đo và chọn model

- Đề xuất cấu hình phía server `CHAT_STAGE_MODELS_ENABLED`, `CHAT_ANALYSIS_MODEL`, `CHAT_ANSWER_MODEL` và mức suy luận riêng. Khi tắt, giữ provider cũ. Không để trình duyệt chọn model tùy ý. Đặt model phân tích cho `AnalysisStage`, model sinh cho `AnswerComposer` trong cả `app/main.py` và `scripts/widget_dev.py`, qua dependency và service. Giữ nguyên embedding, bộ lọc tài liệu và CRM Agent. Không dùng phần ghi đè mức suy luận Website làm bằng chứng CRM đã đổi model.
- Kiểm đóng provider, thời hạn chờ, ngắt stream, quota, cache và log model thực tế từng bước. Nếu model gán sai, lỗi hoặc tự chuyển model, đánh dấu lượt lỗi, không gán thành công cho ứng viên. Ghi token và giá theo từng lời gọi trong `services/turn_usage.py` và `app/core/pricing.py`. Nếu thiếu giá thì ghi chưa định giá, không ghi 0.
- A dùng cặp model và mức suy luận đang chạy sau khi xác minh cấu hình. B phân tích bằng GPT‑6 Luna low, trả lời bằng GPT‑6.2 Sol low. C dùng GPT‑6.2 Sol low cho cả hai bước. A, B, C dùng cùng P0 an toàn và cùng quy tắc định tuyến. Giữ A0 để đánh giá thay đổi tổng thể trên bộ hồi quy cũ.
- Chạy [quy trình A/B/C](evaluation.md) và lập biên bản chọn hoặc giữ nguyên. Nếu Sol không được cấp qua API dự án, hoàn thành A và các phép kiểm độc lập, ghi B/C chưa đo. Không dùng số Codex để lấp dữ liệu. Việc chọn thêm model khác cần ghi thành phép thử mới.
- **Quyết định.** Ưu tiên ứng viên đạt an toàn, chất lượng và ngân sách. Nếu B nhanh nhưng làm mất câu đúng phạm vi thì không chọn B chỉ dựa trên trung vị. Thử định tuyến câu khó sang Sol trong thí nghiệm sau khi có bộ giữ kín mới. Nếu không cấu hình nào đạt, giữ bản an toàn tốt nhất đã được nghiệm thu và ghi rõ chỉ tiêu chưa đạt.

## 6. Ngày 12–17 · P2 học duyệt và Fast Path

### P2.1 · Khóa theo nghĩa, tương thích dữ liệu cũ

**Giới hạn đợt đầu.** Chỉ ba model và một thuộc tính số trục đã được P1.1 nhận diện chắc chắn. Dùng chung phép xác định ở lúc nhân viên sửa, chuyên gia duyệt và chatbot đọc. Khóa thử gồm phiên bản quy tắc, tenant, quyền đọc, domain, mã thiết bị chuẩn, ý định, thuộc tính, điều kiện kỹ thuật và biến thể áp dụng. Phiên bản đáp án và hiệu lực nguồn kiểm khi đọc. Không sửa truy vấn độc lập đang dùng tìm tài liệu và không hạ ngưỡng vector toàn hệ thống.

| Đầu vào | Mong đợi |
|---|---|
| Các cách diễn đạt độc lập về số trục cùng một F54 | Có thể nhận cùng khóa theo nghĩa nếu điều kiện trùng |
| Trục chính, trục PLC, số trục nội suy, giao tiếp hoặc phiên bản khác | Không gộp chung chỉ vì cùng mã |
| Câu rút gọn sau khi nhắc hai máy, có lựa chọn chờ, ngữ cảnh mâu thuẫn | Đi theo phân tích hoặc hỏi lại. Chưa mở rộng điều kiện bỏ qua LLM |
| Hai đáp án khác nhau cùng rơi vào một khóa | Không tự chọn câu gần nhất. Giữ bản cũ, đưa vào danh sách cần chuyên gia phân giải |

1. Rà `app/util/knowledge_key.py`, `chatbot/retrieval/conditions.py`, `learning_ai/review/feedback.py`, `learning_ai/repositories/reviews.py` và `chatbot/repositories/doc_chunk_v2_repository.py`. Không thay đổi hàm băm cũ tại chỗ. Đề xuất ánh xạ bổ sung tham chiếu khóa hiện có, không nhân bản nội dung.
2. Chạy so sánh chỉ đọc giữa khóa hiện tại và khóa thử. Thống kê khớp mới, khác điều kiện, mơ hồ, nguồn hết hiệu lực. Lập danh sách xung đột để duyệt. Nếu cần SQL, thiết kế thay đổi bổ sung có chỉ mục, kiểm quyền theo schema, thử trong giao dịch rollback trước. Không tự gộp hàng cũ hoặc đổi mã lịch sử.
3. Đề xuất `CRM_REVIEW_SEMANTIC_KEY_ENABLED`. Khi bật, tra khóa hiện có và ánh xạ cùng phạm vi, xác minh một bản duy nhất, kiểm quyền và phiên bản. Nếu hai đường mâu thuẫn thì không trả thẳng. Ghi mới hoặc thay phiên bản trong cùng giao dịch với duyệt, kiểm ghi đồng thời bằng `base_version`. Khi tắt, quay về khóa cũ. Giữ đường xuất bản cho nhân viên và quyền chuyên gia theo [D-020 và D-021](../../decisions.md).
4. Kiểm riêng việc diễn đạt số bằng chữ và chữ số ở `review/compare.py`. Chỉ coi tương đương khi cùng giá trị, đơn vị, đối tượng và điều kiện được xác minh. Không thay thế tự do trong mã sản phẩm hoặc số thập phân. Trường hợp không rõ vẫn chuyển chuyên gia.
5. **Nghiệm thu.** Chạy lại 14 ca trùng khóa và 6 biến thể đã biết. Mục tiêu 14/14 và 6/6 khi nguồn hợp lệ. Dùng thêm 30 biến thể độc lập và 30 ca dễ gộp sai, đạt ít nhất 29/30 biến thể đúng, 0/30 gộp sai. Kiểm chéo tenant và quyền riêng, không chấp nhận lộ nguồn.

### P2.2 · Trả trực tiếp từ đáp án chuyên gia

- Chỉ trên CRM DEV ở đợt đầu, bằng `CRM_EXPERT_DIRECT_ANSWER_ENABLED`. Điều kiện đồng thời gồm câu đơn trong danh sách cho phép, không rủi ro, không còn lựa chọn chờ, khóa chính xác duy nhất, bản hiện hành do chuyên gia duyệt và có nguồn được phép đọc còn hiệu lực. Không nhận câu chỉ khớp gần nghĩa bằng vector hoặc câu không có căn cứ. Nội dung nhân viên tiếp tục làm nguồn cho bước sinh.
- Để tiết kiệm thời gian, đặt tra cứu chính xác trước lệnh embedding trong đường đã xác định được khóa. Không gọi LLM sinh khi đủ điều kiện. Với câu chưa có khóa chắc chắn, tắt cờ, lỗi kiểm tra hoặc nguồn không hợp lệ, quay lại đường hiện tại với đầy đủ kiểm quyền. Không xuất dữ liệu đã mất quyền. Không ghi đè nguồn khác khi ánh xạ mơ hồ.
- Phát đúng nội dung đã duyệt kèm tham chiếu của lượt mới, kiểm tra lại phiên bản trước khi phát. Duy trì SSE hiện có, lịch sử, trace, giải phóng lease và `done` sau commit. Không phát lại mã trích dẫn cũ hoặc ghi token giả. Đối chiếu khả năng xem lại trên Quản lý luồng.
- **Ràng buộc hiện tại.** `learning_ai/review/feedback.py::_scope` yêu cầu `turn.model` và lượt loại tài liệu. Tạo dấu hiệu nội bộ rõ ràng cho câu trực tiếp, kèm nguồn đã xác nhận, khóa, phiên bản và phạm vi. Chỉ mở điều kiện duyệt cho nhánh kiểm được những trường này. Không giả tên LLM, không nới kiểm cho lượt trống nguồn. Kiểm cả nút Hỏi, Sửa, Xác nhận, chi phí và trạng thái phiên. Nếu cần thay đổi schema hay dữ liệu API, rà [quy ước API](../../api_guidelines.md), cập nhật tài liệu và test cùng đợt.
- **Nghiệm thu.** Thử chuyên gia sửa, nhân viên xác nhận, tranh chấp, duyệt, từ chối, hai người ghi đồng thời, rút tài liệu, thay phiên bản, thu hồi quyền, phiên mới, phiên cũ, tài khoản khác. Khi chờ vẫn dùng bản còn hiệu lực nếu phù hợp. Phải thấy đúng vai trò và phiên bản, không có cuộc gọi sinh ở ca đủ điều kiện. Đo ít nhất 30 lượt hợp lệ qua widget. Mục tiêu P50 đến chữ đầu ≤ 0,8 giây, ghi P90. Mốc 0,3–0,8 giây là kỳ vọng thử nghiệm.

### P2.3 · Mở rộng từng nhóm

Đề xuất mở tuần tự kích thước màn hình, loại giao tiếp, số I/O, hỗ trợ thay dao, rồi các thuộc tính phần cứng đã định nghĩa rõ. Mỗi nhóm cần định nghĩa vị trí trong catalog, đơn vị, trường hợp phụ thuộc phiên bản và câu loại trừ. Kiểm riêng Pulse Train/EtherCAT, tiêu chuẩn/tùy chọn và tổng/khả dụng. Không mở chẩn đoán, đấu nối hay hướng dẫn cấu hình phức tạp vào Fast Path.

Dùng danh sách thuộc tính cho phép ở server, mặc định chưa có nhóm mới. Mỗi nhóm có ít nhất 15 câu phù hợp và 15 câu đối chứng, gồm lịch sử đổi model. Không vào nhánh nhanh sai ở đối chứng, không giảm chất lượng hoặc mất nguồn và đạt P50 ≤ 1,5 giây. Không đạt thì tắt riêng nhóm. Mục tiêu giai đoạn đầu là có kết quả thử từng nhóm, chưa cam kết bật tất cả.

## 7. Ngày 18–20 · P3 kiến thức xử lý thực tế

1. Từ đầu dự án, QA gom tình huống thiếu tài liệu hoặc hay phải hỏi lại. Chỉ dùng dữ liệu đã được phép và loại thông tin nhận diện, giá riêng, điều kiện hợp đồng và thông tin khách hàng. Ưu tiên lỗi hiển thị tệp, phân biệt cảnh báo driver, cài đặt ban đầu và giới hạn tương thích.
2. Kỹ thuật QS xử lý thử 20 hồ sơ, phân bổ theo bốn vai. Mỗi hồ sơ có mã tình huống, thiết bị/phiên bản, mô tả, dấu hiệu phân biệt, bằng chứng, nguyên nhân đã xác minh nếu có, giới hạn áp dụng, câu trả lời duyệt, cảnh báo, ngày rà lại, quyền đọc, người duyệt và lịch sử thay thế. Hồ sơ chưa rõ nguyên nhân được đánh dấu chưa xác minh.
3. Thử biên soạn và duyệt thủ công trong kho tách biệt trước. Dùng lại cơ chế phản hồi theo lượt khi hợp lệ. Không tự biến lịch sử thành tri thức public. Nhánh trích xuất hội thoại tự động [hiện mới nối tới kiểm tra riêng tư](../../flows/learning/STATE.md). Không bật API chưa xác thực. Nội dung thiếu nguồn không được trả trực tiếp.
4. Mỗi hồ sơ được duyệt cần hai câu cùng ý và hai câu loại trừ, thử đổi phiên và thu hồi nguồn. Báo số hồ sơ đủ chứng cứ, số phải bổ sung và lỗi dùng sai phạm vi. Không xuất bản để đủ chỉ tiêu. Hằng tuần rà câu bị từ chối, không tìm được nguồn và ca nhân viên sửa nhiều.

## 8. Kiểm tra, phát hành và quay lui

| Phần | Cách kiểm trước phát hành | Nếu không đạt |
|---|---|---|
| G01 và hạ tầng | So commit với image, cấu hình chỉ gồm giá trị không nhạy cảm, API và DB healthy, thử lại Caddy, trang Workspace, widget, demo và luồng nhân viên | Giữ bộ image, Compose, asset và cấu hình Caddy của bản đã kiểm. Kiểm lại cả trang tĩnh và `deployed.rev` sau khi phục hồi |
| P0 an toàn | Kiểm cảnh báo đầu tiên, câu dễ nhầm, đoạn bị loại không được phát, không phá SSE | Dừng mở rộng. Trả về bản an toàn gần nhất. Nếu chưa có, tách nhánh rủi ro khỏi thử nghiệm và dùng phản hồi chuyển kỹ thuật đã duyệt |
| P1 | Đo A/B/C, chi phí, hành vi nhánh lúc lỗi và phiên nhiều lượt | Tắt ghi đè model hoặc quay lại cặp đã nghiệm thu. Giữ phần an toàn độc lập |
| P2 | Kiểm lookup, vai trò, nguồn, phiên bản, trace và lịch sử, đơn vị và ca âm | Tắt trả trực tiếp trước, sau đó tắt ánh xạ hoặc thuộc tính lỗi. Giữ nguyên bản ghi duyệt và dữ liệu cũ |
| P3 | Kiểm hồ sơ hết hạn, phạm vi, thu hồi và thay phiên bản | Thu hồi bản sai, kiểm không còn xuất hiện khi hỏi lại, giữ lịch sử xử lý |

- Mỗi thay đổi hành vi có commit riêng, test và tài liệu. Mỗi lần chỉ đưa một nhóm thay đổi lên bản sao DEV. Kiểm qua widget rồi mới bật cho nhóm thử nội bộ. Theo dõi ít nhất 24 giờ và 30 lượt phù hợp ở mốc phát hành ứng viên. Ít dữ liệu thì ghi chưa đủ bằng chứng. Không tự chuyển production.
- Dừng ngay khi lộ dữ liệu, dùng đáp án hết quyền, có hướng dẫn nguy hiểm, phát `done` trước ghi thành công, hoặc có dấu hiệu ghi nhầm kho. Kiểm 5 lượt mẫu sau quay lui gồm nguy cơ, Fast Path, câu thường, hỏi tiếp và câu duyệt. Chỉ kết thúc khi trạng thái dịch vụ và nguồn đã khớp.
- [Script triển khai](../../../../deploy/dev/deploy.sh) có đường khôi phục khi Compose lỗi, chưa bao trùm toàn bộ bước sao chép asset và nạp lại Caddy. Cần diễn tập cả lỗi sau khi container đã healthy. Không sửa SQL cũ hay xóa đánh giá để quay lui.
- Validation khi triển khai theo [AGENTS.md](../../../../AGENTS.md). Chạy `npm test`, `npm run lint`, `npm run build` từ gốc, `npm test` trong `widget-backend` khi chạm BFF, `.\venv\Scripts\python.exe -m pytest tests` trong `backend` khi sửa backend và `.\venv\Scripts\python.exe scripts\check_ai_docs.py` khi sửa tài liệu. Thử SQL và đồng thời trên kho tách biệt. Ghi lỗi có sẵn và lỗi mới riêng.
- Mỗi mốc lưu commit, cấu hình đã lọc secrets, dấu kiểm bộ thử và nguồn, kết quả từng nhóm, lỗi còn lại, quyết định giữ/bỏ và bằng chứng quay lui. Không lưu nội dung khách thật, mật khẩu, khóa, token hoặc prompt trong trace và log.
