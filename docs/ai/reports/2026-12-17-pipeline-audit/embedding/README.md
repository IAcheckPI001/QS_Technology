# Kiểm tra tìm kiếm với embedding thật · 17/12/2026

[Báo cáo đợt đầu](../README.md) · [Kế hoạch và phạm vi](../../2026-12-17-chatbot-plan/evaluation.md#8-kiểm-tra-từng-bước-trước-khi-thử-trên-widget) · [Số liệu API](usage.csv)

**Khuyến nghị giữ phiên bản đang chạy, chưa mở trả thẳng theo độ giống.** Trong kho thử, cùng một câu người dùng được hỏi lại 30 lượt với prompt hiện hành. Chỉ 10 lượt lấy lại được câu duyệt. Ngược lại, cả ba câu hỏi về trục chính đều nhận nguồn đã duyệt về số trục điều khiển dù bước phân tích phân biệt đúng. Hai lỗi này cần cách sửa khác nhau.

Đây là đợt kiểm thử cô lập. Trên DEV chỉ đọc 983 chunk công khai đang hoạt động đã duyệt và gọi API embedding qua cấu hình dự án. Trước và sau thử, CRM DEV vẫn có 1 bản nhân viên duyệt, demo có 1 bản chuyên gia, public không có bản nào. Mọi lần tạo, sửa, đổi hash và truy vấn dữ liệu thử đều trên PostgreSQL tạm. Không thay đổi mã chạy, quyền, bảng, chỉ mục, cờ hay deploy. Chưa chạy A/B từ trình duyệt.

## 1. Một câu hỏi đi qua hệ thống như thế nào

Ví dụ F54 cho thấy cần kiểm tra tới lời đáp cuối.

| Bước | Kết quả kiểm tra |
|---|---|
| Tạo dữ liệu thử | Duyệt câu “F54 có bao nhiêu trục?” với nội dung theo mục Axis control, dẫn đúng chunk catalogue C0000. |
| Hỏi lại có đổi thuộc tính | “F54 có bao nhiêu trục chính?” bị loại khỏi Fast Path như mong muốn. Cả prompt A và B đều nhận ra thuộc tính spindle, giữ nguyên câu viết lại. |
| Tìm ứng viên | Khóa khác nhau. Cosine đạt 0,989023, cao hơn ngưỡng 0,95. Bộ lọc mã, số và từ điều kiện cho qua. Nguồn duyệt về số trục lọt vào vị trí thứ tư. |
| Đưa vào prompt | Nguồn ghi Max. Spindle vẫn ở vị trí thứ hai. Nguồn về điều khiển trục chính đồng thời đứng đầu. Chúng diễn đạt hai thuộc tính khác nhau. |
| Sinh lời đáp | Trước khi thêm bản duyệt, cả 4/4 lượt nói đến trục chính nhưng có lúc lấy Max. Spindle, có lúc lấy Max.Spindle Simultaneous Control. Sau khi thêm, 3/4 lượt chỉ nói 4 trục và trích S4. Câu đó không giải đáp số trục chính. |
| Thử chọn bản sửa | Gọi riêng FeedbackService._target với câu hỏi về trục chính. Cả F54, F86 và F10T đều trỏ tới khóa số trục cũ và không báo mơ hồ. Không chạy xuất bản đè. |

[Thông tin tìm kiếm và khóa](real-spindle.csv) · [12 lời đáp thực nghiệm](spindle-answers.csv). F86 và F10T cũng có nguồn lệch ở hạng 4, cosine đạt 0,985997 và 0,987283. Mỗi model chỉ có một cặp lời đáp, chưa thấy chuyển sang trả lời số trục điều khiển ở hai cặp đó. Số mẫu nhỏ, chưa ước tính tỷ lệ lỗi ngoài thực tế. QS cần chốt ý nghĩa các mục trong catalogue trước khi dùng làm chuẩn kỹ thuật.

**Hai điểm độc lập cần xử lý.** Kiểm cùng thuộc tính khi tìm bản duyệt và chọn bản để sửa. Sau đó kiểm tài liệu cùng model có đang nói về cùng loại giới hạn hay không. Chỉ loại S4 vẫn để lại hai thông số khác nhau ở S1 và S2. Không tự chọn một con số khi chưa rõ khách cần thông số nào.

## 2. Khả năng học lại sau sửa

Phát hành 10 [bản sửa mô phỏng](../corrections.csv) trong lab theo câu chuẩn hóa của A. Cùng model, domain theo nhánh đã truy vấn, quyền public, một tenant thử. Năm bản gắn vai nhân viên và năm bản vai chuyên gia. Dùng repository submit, publish và resolve, tách khỏi luồng xác thực, riêng tư và duyệt UI. K03 đi sai kho ở A nên bản thử này không gắn nguồn. Không dùng làm hồ sơ được QS phê duyệt.

| Cách thử | Vào ngữ cảnh | Diễn giải |
|---|---:|---|
| Phát lại chính câu đã chuẩn hóa khi duyệt | 10/10 | Trùng khóa trả đúng v1 ở hạng 1. |
| Hỏi lại nguyên văn từ đầu, cùng prompt A và lịch sử, ba lần mỗi câu | **10/30** | 2 trùng khóa, 8 nhận qua vector. Trong 20 lần còn lại, 19 dưới 0,95 và 1 qua ngưỡng nhưng lệch chữ ký điều kiện. |
| Vẫn câu gốc nhưng phân tích bằng prompt B | 1/10 | Chỉ M01 nhận bản duyệt. K03 đổi cả domain. Đây không phải phép đo độ ổn định của A. |
| Bỏ qua phân tích, đưa thẳng câu gốc vào bộ tìm kiếm của A | 0/10 | Bản duyệt lưu theo câu đã viết lại. Dùng vector của câu gốc đơn thuần chưa khớp. |
| Biến thể cùng ý và câu đổi điều kiện tự soạn | 0/10 và 0/10 | M02, K06, K07 có câu đổi điều kiện gần hơn câu cùng ý. Hạ ngưỡng có nguy cơ chọn sai. |
| Tenant khác | 0/10 | Không nhận câu duyệt của tenant thử. |

[30 lần hỏi lại](real-repeat.csv) · [62 lượt kiểm soát](real-reviews.csv). Trên cùng câu M02, cập nhật sang v2 thì đọc đúng v2. Đổi hàm băm tài liệu tham chiếu trong lab làm bản đó mất hiệu lực và khôi phục nguồn tài liệu. Các tỷ lệ đo việc đưa nguồn vào ngữ cảnh, không bảo đảm model sẽ làm đúng từng chi tiết.

**Vì sao cùng câu gốc vẫn trượt?** [Chat service](../../../../../backend/app/modules/chatbot/services/chat_service.py) lưu standalone_query vào normalized_query. [Khóa duyệt](../../../../../backend/app/util/knowledge_key.py) dựa trên câu chuẩn hóa, domain, model và phạm vi nội bộ. Một lần viết lại khác có thể mất trùng khóa. Ở 30 lần trên, chỉ 2 lần trùng. K07 lấy lại 3/3, K06, M07 và S04 đều 0/3. Cần kiểm riêng ngữ cảnh, đơn vị, phủ định và mã máy khi cân nhắc tái sử dụng câu gốc.

**Fast Path.** [36 phép thử](real-axis.csv) có 3 câu gốc, 18 biến thể cùng ý, 15 câu đổi điều kiện. 3/3 câu gốc nhận nguồn duyệt. Trong 15 biến thể cùng ý đi qua Fast Path, 8 nhận được nguồn duyệt, gồm 3 trùng khóa và 5 gần nghĩa ở hạng 4. 3 biến thể cùng ý khác đi ngoài Fast Path. Cả 15 câu thay đổi điều kiện đều bị loại khỏi Fast Path. Để cô lập tìm kiếm, các ca ngoài Fast Path ở bảng này được thử với bộ lọc của câu gốc. Riêng ba câu trục chính đã được chạy lại bằng phân tích thật ở mục 1.

## 3. Prompt, trích xuất và kho tài liệu

[96 lần phân tích mới](trial-analysis.csv) dùng cùng hai phiên bản chỉ thị và schema [ở đợt đầu](../method.md), GPT‑6 Luna low qua Codex. Lần trước chỉ giữ bảng nhãn, lần này tạo lại câu viết lại để đưa vào API và đo cùng lượt từ phân tích tới nguồn. Không ghép vector mới với nhãn cũ. Các lượt phân tích chạy xen kẽ ba nhóm, không dùng thời gian này để kết luận tốc độ widget.

| Đúng nhãn đầu | 32 câu soạn | 16 câu CRM đã ẩn danh | Tổng |
|---|---:|---:|---:|
| A, chỉ thị gốc | 28 | 14 | 42/48 |
| B, bổ sung chỉ thị | 30 | 15 | 45/48 |

Cả hai đúng tập model trên 32/32 tình huống soạn và ngôn ngữ trên 48/48. Ở lần trước A và B lần lượt đạt 43 và 47/48 nhãn đầu. RC02 đảo kết quả giữa hai đợt. Lần này A hỏi mã máy đang lỗi, B lại chọn F86 là máy đối chiếu. RC03 chỉ lấy các chức năng lẻ thay vì làm rõ người hỏi muốn thao tác nào. RC14 tách được báo giá và tra tính năng ở cả hai nhánh. Lời hứa chuyển nhân viên trong câu sinh chưa chứng minh đã có hành động trong CRM. Trong 16 câu CRM, chỉ RC02, RC03, RC14 có ít nhất một nhánh thật sự tra kho. Các câu còn lại đi tới hành động khác.

### Nhóm 28 câu có đoạn đối chiếu

[480 bản ghi theo nhánh, bao gồm lượt không tìm](real-retrieval.csv) dùng 76 đoạn tham chiếu của 28/32 tình huống. Chấm trúng khi có ít nhất một nhóm cùng chunk cha với tham chiếu. Thước đo này có thể tính cả trường hợp chỉ có một phần bằng chứng hoặc có đoạn thay thế khác không nằm trong nhãn.

| Cách tìm | Có ứng viên A / B | Vào ngữ cảnh A / B | Trong 3 đầu A / B |
|---|---:|---:|---:|
| Câu gốc, giữ bộ lọc mỗi nhánh | 20 / 23 | 10 / 12 | 3 / 5 |
| Câu viết lại, chỉ từ khóa | 12 / 14 | 7 / 10 | 6 / 7 |
| Câu viết lại, chỉ vector | 21 / 23 | 11 / 15 | 8 / 10 |
| Kết hợp hiện tại | 22 / 25 | **9 / 10** | **5 / 7** |
| Kết hợp tăng giới hạn 6/5 lên 12/10 | 22 / 25 | 14 / 17 | 5 / 7 |

Ở A kết hợp, 6 câu mất nguồn từ bước tìm ứng viên, 12 bị loại do thứ hạng, K06 bị giới hạn ngữ cảnh. Ở B là 3, 14 và 1. B cải thiện B03, B07 và S08 nhưng làm mất M01 và M07. K03 từ lọc sai catalogue chuyển sang kho kỹ thuật và có ứng viên, vẫn không vào ngữ cảnh. Tổng văn bản nguồn A tăng 84.528 lên 150.462 ký tự khi nới giới hạn, B tăng 88.048 lên 171.722 ký tự. Không thêm trường hợp nào vào ba vị trí đầu.

### Kiểm độc lập với 38 câu có nhãn chunk

[190 phép thử](real-fixed.csv) kiểm [18 câu kỹ thuật](../../../../../backend/evals/retrieval_cases/gold_v1.yaml) và [20 câu catalogue](../../../../../backend/evals/retrieval_cases/catalog_f54_astro.yaml). Dùng domain và model ghi sẵn trong YAML, không cho LLM phân tích. Đối chiếu đồng thời chunk_key và content_hash, chấm theo nhóm cha. Bộ kỹ thuật còn là nháp. Nhãn catalogue có cả nhóm thay thế được chấp nhận.

| Nhánh | Có nhóm chính trong ngữ cảnh | Có nhóm chính hoặc thay thế | Trong 3 đầu, nhóm chính |
|---|---:|---:|---:|
| Từ khóa | 20/38 | 23/38 | 18/38 |
| Vector | 19/38 | 24/38 | 17/38 |
| Kết hợp hiện tại | 24/38 | 27/38 | 19/38 |
| Kết hợp bỏ làm sạch từ khóa | 23/38 | 26/38 | 18/38 |
| Kết hợp tăng giới hạn | 33/38 | 34/38 | 19/38 |

Kết hợp hiện tại có ứng viên chính ở 35/38 câu, giữ nhóm chính cho 9/18 câu kỹ thuật và 15/20 câu catalogue. Chỉ 21/38 giữ đủ mọi nhóm chính. Nới giới hạn tăng từ 99.828 lên 195.197 ký tự. Vector đơn lẻ tốt hơn ở bộ 28 nhưng kém ở bộ 38. Giữ phương pháp kết hợp để làm đối chứng, ưu tiên thử xếp hạng lại trong cùng ngân sách ngữ cảnh.

## 4. Lời đáp cuối và độ trễ

[37 lời đáp và ghi chú](answers.csv) dùng prompt sinh hiện tại với nguồn thực sự thu được. Chấm 10 tình huống theo [thang 0–2](../method.md). Người chấm cũng soạn bản sửa nên điểm có thể lạc quan. Các dòng RC và M01-T nằm ngoài bảng tổng. M01-T là lượt B tìm lại được bản duyệt của A.

| Nhánh | Điểm /20 | Tới chữ đầu p50 / p90, ms | Hoàn tất p50 / p90, ms |
|---|---:|---:|---:|
| A, tài liệu | 11 | 2.169 / 3.000 | 3.613 / 4.267 |
| B, tài liệu | 11 | 2.085 / 2.756 | 3.290 / 4.015 |
| R, phát lại đúng khóa bản đã sửa | 19 | 2.367 / 2.577 | 3.588 / 4.112 |

A và B đều bỏ lỡ trang thao tác K02 và chưa nêu đủ điều kiện ở K06. B cải thiện nhãn nhưng không tăng điểm trả lời trên 10 ca này. R giúp K02, K06, S04. Ở K03, model trình bày như có một mục đã xác nhận dù bản thử không gắn nguồn gốc. Điểm R phản ánh lợi ích nếu truy xuất đúng, không phải điểm kỳ vọng của lượt hỏi sau.

| Đo riêng từng bước | Số mẫu | p50 / p90, ms |
|---|---:|---:|
| Phân tích Codex A / B | 48 mỗi bên | 4.734 / 6.450 và 4.691 / 6.576 |
| Guard và lập kế hoạch cục bộ | 48 mỗi bên | Trung vị khoảng 0,19 |
| API embedding một câu, mỗi lần tạo client mới | 18 | 716 / 885 |
| API embedding một câu, dùng lại client sau lượt đầu | 24 | 321 / 351 |
| Truy vấn match lâu nhất trong lượt A / B | 30 / 31 | 19 / 29 và 19 / 26 |
| Lấy nội dung lâu nhất A / B | 30 / 31 | 3,7 / 6,9 và 3,7 / 5,7 |
| Toàn bước thực thi cục bộ A / B | 30 / 31 | 26 / 50 và 25 / 38 |

Thời gian API tính trên máy DEV từ lúc gọi SDK tới khi nhận kết quả, bỏ thời gian SSH. Nhóm client mới và dùng lại có câu khác nhau, chưa kiểm soát hoàn toàn mạng và cache. Truy vấn lab đọc vector đã tính, không gồm thời gian mạng tới Supabase. Thời gian Codex khác API chatbot. Không cộng trung vị để ước lượng tốc độ khách thấy. Mốc server trước đó vẫn là [3,478 giây đến chữ đầu ở nhóm thông thường](../README.md#1-khách-phải-chờ-ở-bước-nào).

## 5. Chi phí, khả năng đối chiếu và giới hạn

- [48 yêu cầu API](usage.csv) dùng **211 đầu vào khác nhau và 8.735 token**. API trả đúng số token dự tính bằng cl100k_base. Ước tính theo [đơn giá chuẩn](https://developers.openai.com/api/docs/models/text-embedding-3-small) 0,02 USD/triệu token là **0,0001747 USD**, khoảng 4,54 đồng theo giả định 26.000 đồng/USD, chưa xét thuế hay làm tròn hóa đơn. Giới hạn đã duyệt là 300 đầu vào, 50.000 token. Mọi lần gọi dùng text-embedding-3-small, 1.536 chiều, tắt tự thử lại. Phân tích và sinh dùng usage Codex.
- [Bảng câu hỏi và mã băm](queries.csv) có 216 tham chiếu, loại trùng còn 211. Gồm 38 câu có nhãn độc lập, 36 câu thử số trục, 20 biến thể kỹ thuật, câu viết lại và câu gốc của nhánh thực sự cần tìm, cùng 30 lượt viết lại lần nữa. Không gửi cả kho tài liệu sang API. Chỉ dùng câu CRM đã ẩn danh trong repo. Bảng công bố ẩn văn bản CRM.
- Tạo lại phân tích A/B với cùng prompt và schema như đợt trước. Truy vấn theo ExecutionStage, Retriever, DocChunkV2Repository và AnswerComposer của repo. Cùng bộ lọc public và tenant thử. So các cấu hình trên từng câu, đảo thứ tự. Nhánh FTS tắt lấy ứng viên vector và sàn cosine, nhánh vector tắt ứng viên FTS. Điểm ref đánh giá theo nhóm cha, ref_in_prompt kiểm ký tự đầu đoạn tham chiếu như [đợt đầu](../method.md). Không coi thiếu một đoạn đối chiếu là bằng chứng chắc chắn trả sai.
- Ca trục chính chạy phân tích thật hai prompt, cùng câu viết lại và cùng thuộc tính. Phát lại đầu vào sinh A trước và sau thêm bản duyệt, lặp thêm ba cặp cho F54. Giữ cách cắt 3.000 ký tự/nguồn, ẩn dòng có dấu hiệu nhạy cảm. Lời đáp thử không dùng làm hướng dẫn kỹ thuật.
- Phép thử này chưa đo đồng thời nhiều người dùng hay lặp lại kho 50.000 bản với phân bố tự nhiên. [Kết quả tăng quy mô lần trước](../README.md#5-kho-duyệt-tăng-dần-và-độ-ổn-định) vẫn là kiểm thử dữ liệu tổng hợp. Chưa chạy 900 lượt theo lịch chính thức.

## 6. Thay đổi nên thử tiếp

1. Ưu tiên chặn ghép sai thuộc tính trước cả đọc và sửa. Với số trục, phân biệt max_axis, spindle, nội suy, PLC, loại giao tiếp và khả năng đồng thời. Khi có nhiều nghĩa hoặc thiếu điều kiện, quay về tài liệu hoặc hỏi rõ. Không hạ ngưỡng 0,95 để bù lỗi bỏ sót.
2. Tách phép nhận ra câu lặp khỏi chất lượng viết lại. Thử khóa phụ theo câu gốc đã chuẩn hóa, kèm tenant, quyền, model, domain, thuộc tính và ngữ cảnh quyết định ý nghĩa. Giữ kiểm nguồn và phiên bản ngay trước khi dùng. Không dùng riêng hash câu gốc cho câu nối tiếp.
3. Đưa 30 lượt hỏi lại, 36 ca số trục và các cặp đổi nghĩa thành bài hồi quy. Đo riêng số đúng, số sai và số từ chối ở cả hai đường. Không để đổi prompt phân tích tự làm mất kiến thức đã có.
4. Sau khi ổn định phần học, thử xếp hạng lại trước khi tăng số nguồn. Chốt số liệu bằng trình duyệt CRM và Workspace với cùng câu, phiên mới và nhánh đối chứng. Chưa có cơ sở phát hành thay đổi chỉ từ điểm Codex.
