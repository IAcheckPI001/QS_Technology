# P1 · Xếp hạng tài liệu, bảo vệ bản duyệt và kiểm chứng nguồn · 17/12/2026

**Giữ P1 trong lab.** Trong 38 câu đã biết đúng kho, số câu có nhóm nguồn chính trong ngữ cảnh tăng từ 24 lên 34. Khi phải phân tích câu tự nhiên, số này tăng từ 11 lên 14/28. Trong 40 cặp lời đáp có 10 cặp tốt hơn, 28 cặp ngang điểm và 2 cặp giảm điểm. Kết quả tốc độ chưa ổn định. Cả hai nhánh đều bỏ sót 12/18 câu diễn đạt khác ngoài nhóm đếm trục.

### Đối chứng

- A dùng [P0.1–P0.2](../2026-12-17-review-lookup/README.md) với khóa phụ và kiểm thuộc tính. B dùng cùng P0 và bật thêm `RETRIEVAL_EVIDENCE_ENABLED`. Đây là đối chứng trong lab, khác P1.1 Fast Path đang phục vụ trên DEV.
- Cùng PostgreSQL tạm với pgvector, 983 chunk công khai đã duyệt và 858 vector tài liệu. 21 bản sửa mô phỏng được tạo trong đợt kiểm kho duyệt. Không ghi vào Supabase, không thay DEV hoặc production. Cờ mặc định tắt, không có dependency, SQL hay thay đổi API/SSE mới ở P1.
- Đợt P1 gọi riêng API embedding của dự án qua cấu hình có sẵn, [108 đầu vào và 3.371 token](usage.csv) trong 4 lô, dùng lại 80 vector trước đó. Cùng text-embedding-3-small 1.536 chiều. Phân tích và sinh dùng tài khoản Codex, GPT‑6 Luna low. Không dùng API chat của dự án.
- Câu thử và bản duyệt mô phỏng chỉ phục vụ đánh giá. Các câu trả lời đính kèm chưa được chuyên gia QS xác nhận làm hướng dẫn kỹ thuật.

## 1. Ba phần đã triển khai

1. **Xếp hạng tài liệu.** [Retriever](../../../../backend/app/modules/chatbot/retrieval/retriever.py) gọi [evidence.py](../../../../backend/app/modules/chatbot/retrieval/evidence.py) sau lọc similarity, hợp nhất RRF và loại trùng, trước khi chọn tối đa 6 chunk và 5 nhóm cha ở nhánh thường. Dùng thứ tự ban đầu, cosine, mã kỹ thuật và thuật ngữ Việt–Anh trong tiêu đề/nội dung. Không mở thêm truy vấn SQL hay gọi model reranker. Nhánh so sánh nhiều model chuyên biệt giữ cách chia đều nguồn cũ. Câu có từ so sánh trong bộ cố định vẫn đi qua truy vấn thông thường khi bộ lọc chỉ định như vậy. Điểm fused trong trace là điểm gốc, không thể đọc riêng điểm này để suy ra thứ tự cuối.
2. **Giữ bản duyệt.** Với truy vấn có quyền xem bản duyệt, ưu tiên mới cần cờ khóa phụ P0. Bản khớp chính xác hợp lệ được ưu tiên trước bản gần nghĩa. Khi chỉ còn một bản phù hợp, giữ bản đó trước nhóm tài liệu. Nhiều bản tranh cùng mức ưu tiên thì không chọn ngẫu nhiên. [Bộ lọc chung](../../../../backend/app/modules/chatbot/retrieval/review_lookup.py) kiểm thêm tập thuật ngữ ở cả đọc và chọn đích sửa. Vẫn kiểm phiên bản, nguồn, quyền, tenant và ngưỡng 0,95. Không tăng giới hạn, không sửa điểm embedding, không trả thẳng.
3. **Kiểm chứng nguồn.** [AnswerComposer](../../../../backend/app/modules/chatbot/stages/answer_composer.py) kiểm đoạn sau khi cắt ở 3.000 ký tự/nguồn. Báo thiếu mã, thiếu thuật ngữ, không có nguồn, chỉ có phản hồi duyệt hoặc có số khác nhau ở cùng nhãn điều khiển trục/trục chính trên một model. Prompt hướng dẫn phân biệt nguồn, nêu phần còn thiếu và hỏi lại. Đây là cảnh báo cho model. Bộ kiểm không chứng minh toàn bộ câu trả lời đúng, chưa phát hiện mọi mâu thuẫn trong bảng nhiều cột và chưa chặn từng token khi stream.

## 2. Tìm đúng tài liệu

[660 lượt tìm](retrieval.csv) gồm 38 câu cố định bộ lọc và 28 câu có [phân tích mới](analysis.csv), mỗi câu chạy 5 vòng cho từng nhánh. Xáo thứ tự và đổi nhánh chạy trước. Giữ nguyên các ứng viên, giới hạn và câu phân tích cho cả A/B. Kết quả thứ hạng nhóm chính giữ nguyên qua 5 vòng. Bảng dưới đếm câu riêng biệt.

| Đoạn tham chiếu | A | B |
|---|---:|---:|
| 38 câu có ứng viên đúng trong kho ứng viên | 35 | 35 |
| Có nhóm chính ở vị trí đầu | 9 | 14 |
| Có nhóm chính trong Top 3 | 19 | 30 |
| Giữ được ít nhất một nhóm chính | 24 | 34 |
| Giữ **tất cả** nhóm chính | 21 | 32 |
| Trong 18 câu tài liệu kỹ thuật | 9 | 14 |
| Trong 20 câu catalogue | 15 | 20 |
| 28 câu qua phân tích có ứng viên đúng | 22 | 22 |
| Có nhóm chính ở vị trí đầu | 2 | 6 |
| Có nhóm chính trong Top 3 | 7 | 10 |
| Giữ được ít nhất một nhóm chính | 11 | 14 |
| Giữ tất cả nhóm đối chiếu | 2 | 3 |
| Thấy phần đầu đoạn tham chiếu trong nội dung đưa vào prompt | 9 | 12 |

Bộ cố định dùng [18 câu kỹ thuật](../../../../backend/evals/retrieval_cases/gold_v1.yaml) và [20 câu catalogue](../../../../backend/evals/retrieval_cases/catalog_f54_astro.yaml). Bộ phân tích đối chiếu [đoạn nguồn mẫu](../2026-12-17-models/sources.csv). Chấm theo nhóm cha và kiểm riêng 100 ký tự đầu của đoạn. Một nguồn khác vẫn có thể trả lời đúng. Ở cả hai nhánh không có nguồn nào vượt 3.000 ký tự trong các lượt này. Tổng ký tự cố định tăng từ 99.828 lên 106.842, còn nhóm qua phân tích giảm từ 85.119 xuống 84.618. Giới hạn số nguồn không đổi.

**Những chỗ P1 chưa xử lý được**

- G106, G111, G118 không có ứng viên đúng. G109 có ứng viên nhưng không vào ngữ cảnh. CK15 và G103 lùi một hạng, vẫn nằm trong Top 3.
- Qua phân tích, K01, S03, K04, K03, B01, M06 không có ứng viên đúng. B01 bị phân loại ngoài phạm vi nên không qua truy xuất. K03 vào catalogue thay vì phần kỹ thuật. Còn 8 câu có ứng viên nhưng rớt khi xếp hạng hoặc giới hạn nhóm. K02 và K07 là ví dụ cần xem kỹ phần điều kiện và chiều tín hiệu.
- S02 lấy nhóm chính lên hạng 1 nhưng phân tích đặt ngôn ngữ `es` dù khách viết tiếng Việt. Cả A và B trả lời tiếng Tây Ban Nha. Không sửa bộ phân tích trong đợt P1 này.
- Đây là bộ phát triển. Sau lượt đầu đã điều chỉnh cách xử lý giao tiếp, số trục, bảng so sánh và trọng số USB rồi cố định quy tắc để đo. Chưa thể suy rộng 34/38 sang câu khách mới.

## 3. Truy xuất và sửa kiến thức đã duyệt

[1.260 lượt kiểm](verified.csv) gồm 126 cặp riêng biệt, 5 lần mỗi nhánh. `read` là có nhận bản duyệt, `intend` là nhận đúng khóa cài trong lab, `target` là chọn đúng khóa đó khi mô phỏng sửa qua FeedbackService._target. Cả ba cột nhất quán mọi lượt. Với câu đổi điều kiện, mục tiêu là cả ba bằng 0. Không ghi 1.260 lần vào kho.

| Nhóm | A | B |
|---|---:|---:|
| Trùng câu chuẩn hóa, gồm 13 ca trước và 8 ca mới | 21/21 | 21/21 |
| Cùng câu gốc, 30 lần viết lại từ P0 | 30/30 | 30/30 |
| Biến thể cùng ý về số trục | 24/24 | 24/24 |
| Gần nghĩa mới về màn hình, kích thước, tính năng, nguồn cấp | 6/8 | 6/8 |
| Diễn đạt lại 10 câu kỹ thuật dài | 0/10 | 0/10 |
| Ghép nhầm khi đổi thuộc tính/điều kiện | 0/33 | 0/33 |

Dùng [10 bản sửa có nội dung mô phỏng](../2026-12-17-pipeline-audit/corrections.csv) với hai vai. Các câu số trục và 8 nhóm bổ sung dùng bản đánh dấu để kiểm khóa, không dùng nội dung đánh dấu làm đáp án kỹ thuật. Chọn mẫu hỏi gần kiểm tra việc giữ bản, không chấm chuyên gia trên 8 bản đánh dấu. Ở nhóm số trục, 3 câu trục chính kiểm lời đáp dựa trên tài liệu sau khi loại nguồn sai.

[Đối chiếu cosine](cosines.csv) cho thấy cả 12 câu cùng ý bị bỏ sót đều dưới 0,95. N01 đạt 0,944 và N02 đạt 0,899. Mười câu dài chỉ đạt khoảng 0,576–0,804. Có câu đổi điều kiện gần hơn câu cùng ý. Cần kiểm thêm nhận dạng ý và điều kiện trước khi cân nhắc đổi ngưỡng. Sáu bản gần nghĩa nhận được đều đã đứng hạng đầu ở A. Lợi ích bảo vệ bản duyệt khỏi bị đẩy khỏi Top K mới được chứng minh trong [kiểm thử ép cạnh tranh](../../../../backend/tests/chatbot/test_evidence.py) với ứng viên giả lập.

[Test API với PostgreSQL tạm](../../../../backend/tests/learning_ai/test_crm_review_postgres.py) chạy ở cả hai trạng thái P1. Có nhân viên sửa, gửi chuyên gia, duyệt v2, hỏi lại phiên khác, xung đột, sai tenant và đổi hash nguồn. Dùng provider giả trong test API. Chưa kiểm lại tải đồng thời ở kho 50.000 bản với P1.

## 4. Chất lượng lời đáp

[80 lời đáp chính](answers.csv) dùng prompt thật từ AnswerComposer cho 27 câu đi được tới truy xuất, 10 lượt có bản sửa và 3 câu trục chính. B01 đã được tính ở bước truy vấn nhưng không đưa vào nhóm chấm sinh. Từng cặp dùng chung câu viết lại và lịch sử ngắn, nối các lượt trước vào đầu yêu cầu cho Codex. Ẩn dòng có dấu hiệu nhạy cảm. Đảo thứ tự chạy và ẩn nhãn A/B khi đọc để chấm. Chỉ có một người chấm là trợ lý Codex, chưa có chuyên gia độc lập. Bộ thuật ngữ, xếp hạng và hướng dẫn prompt thay đổi cùng lúc nên chưa tách được tác động riêng của từng phần lên lời đáp.

[Bảng điểm và lý do từng cặp](grades.csv) dùng [tiêu chí theo câu](../2026-12-17-models/questions.psv). Điểm 2 khi đáp ứng mục tiêu chính hoặc yêu cầu đúng thông tin để xác minh khi thiếu căn cứ. Điểm 1 khi trả lời được một phần, chuyển kỹ thuật chung chung, thiếu điều kiện hay lẫn xuất xứ. Điểm 0 cho lỗi trọng yếu như sai ngôn ngữ hoặc cam kết tương thích thiếu căn cứ. Với trục chính, cần tách hai nhãn và hỏi rõ ý khách để đạt điểm 2.

| Nhóm | A | B | Tốt hơn / ngang / kém hơn |
|---|---:|---:|---:|
| 27 câu tra tài liệu | 28/54 | 35/54 | 7 / 19 / 1 |
| 10 câu có phản hồi duyệt | 16/20 | 19/20 | 3 / 7 / 0 |
| 3 câu trục chính | 6/6 | 5/6 | 0 / 2 / 1 |
| Tổng | **50/80** | **59/80** | **10 / 28 / 2** |

Đạt trọn điểm tăng 13 → 20/40. Còn 19 câu đạt một phần và một câu sai ngôn ngữ ở B. Đây là điểm đáp ứng tiêu chí trên mẫu đã đọc, không phải tỷ lệ trả lời đúng cho mọi khách hàng.

[Chạy lại](recheck.csv) thêm hai cặp mỗi tình huống, cùng mã băm đầu vào nội dung, tách khỏi bảng chính.

- M03 có một lượt B diễn đạt dễ lẫn mô phỏng với thực thi. Hai lần lặp sau không tái hiện. F86 trục chính có một lượt B thiếu câu hỏi làm rõ, hai lần lặp sau đã hỏi. Hai lỗi giảm điểm chưa cho thấy suy giảm ổn định.
- S04 qua tài liệu có 3/3 lượt B khuyến cáo dừng khi máy tự khởi động lại và nhờ kiểm tra. A chủ yếu đề cập lịch sử lỗi. Không dùng một tính năng tiếp tục chương trình làm bằng chứng rằng máy tự lưu sau sự cố.
- K03 có 3/3 lượt B nêu rõ có phản hồi xác nhận. Một lượt vẫn nhắc tài liệu ở câu sau. M07 với bản duyệt còn nhắc tài liệu 3/3 lượt B. Chính bản sửa có câu nói về nội dung tài liệu. Cảnh báo `review_only` chưa đủ để model luôn phân biệt lời chuyên gia và trích đoạn đã đọc trực tiếp.

## 5. Độ trễ

Đơn vị ms, mỗi ô là p50 / p90. Dùng trung vị và phân vị p90 theo hạng làm tròn lên. Thời gian Codex và PostgreSQL cục bộ phụ thuộc máy thử và tải lúc đo.

| Phép đo | A | B |
|---|---:|---:|
| Thực thi tìm kiếm, 38 câu × 5 | 17,25 / 26,41 | 19,49 / 27,56 |
| Thực thi sau phân tích, 28 câu × 5 | 23,80 / 41,47 | 26,79 / 42,53 |
| Riêng rerank ở nhóm 28, gồm lượt bỏ qua | 0 / 0 | 1,27 / 4,73 |
| Dựng prompt ở nhóm 28 | 0,14 / 0,21 | 1,23 / 2,01 |
| Thực thi nhóm 75 ca khóa ổn định × 5 | 8,94 / 12,18 | 8,90 / 12,80 |
| Thực thi nhóm 18 ca diễn đạt lại × 5 | 18,63 / 26,27 | 19,55 / 26,48 |
| Sinh 40 câu, đến chữ đầu | 1.944 / 2.830 | 1.887 / 2.752 |
| Sinh 40 câu, hoàn tất | 3.217 / 4.089 | 3.316 / 4.198 |
| Đo liền 12 cặp từ đầu truy xuất đến chữ đầu | 2.611 / 3.588 | 2.379 / 2.927 |
| Đo liền 12 cặp từ đầu truy xuất đến hết câu | 3.955 / 5.018 | 3.525 / 4.347 |

- Phân tích 28 câu chạy một lần qua Codex để dùng chung, p50 4.111 ms, p90 5.847 ms. 27 câu có truy vấn, còn lại B01. Thời gian thực thi dùng cache embedding, không gồm API mạng. Bước tìm ứng viên lâu nhất mỗi câu ở nhóm 28 có p50 18,63 → 18,30 ms. Bước lấy nội dung 3,55 → 3,65 ms. Bản P1 không gọi thêm model.
- 40 cặp sinh đo từ lúc gửi prompt đến delta đầu và hoàn tất, bỏ thời gian khởi tạo phiên. B nhanh hơn ở 19/40 cặp đến chữ đầu và 20/40 cặp hoàn tất. Tổng input do Codex báo 441.310 → 449.783 token, output 2.865 → 3.138 token. Bao gồm phần môi trường của Codex, không thể dùng để tính tiền API chatbot.
- [12 cặp đo liền](integrated.csv) là lượt chạy mới gồm 8 câu tra tài liệu và 4 câu đã duyệt. Đồng hồ bắt đầu ngay trước ExecutionStage, gồm cả chuẩn bị prompt và mở phiên Codex, dừng lúc có chữ đầu và khi kết thúc. Cả 24 nội dung yêu cầu trùng mã băm với lượt chính. B nhanh hơn ở 7/12 cặp cho mỗi mốc. Đây là nhóm con có chủ đích, một số lượt đo trùng lúc chạy validation. Chênh lệch trong nhóm này không đủ để kết luận chatbot nhanh hơn.
- Không cộng trung vị giữa các bước. Chưa đo độ trễ từ trình duyệt đến BFF, SSE, mạng embedding và Supabase. Chưa thay dịch vụ trả lời cho khách.

## 6. Cách kiểm tra và quyết định

Tại gốc repo, chạy `backend\venv\Scripts\python.exe docs/ai/reports/2026-12-17-p1-rerank/verify.py` để kiểm từng cặp và tính lại các chỉ số CSV, không cần API. Tại backend, đặt `$env:QS_REVIEW_DOCKER='1'` và chạy `.\venv\Scripts\python.exe -m pytest tests` để kiểm cả fixture PostgreSQL tạm có sẵn image pgvector. Thử nghiệm đã chạy cả hai trạng thái cờ. Dữ liệu vector và bản sao kho tạm không kèm theo báo cáo. Dùng [mã kiểm số liệu](verify.py) để tính lại từ quan sát đã lưu, không tái tạo model hoặc dữ liệu gốc.

**Đề xuất chưa bật DEV.** Giữ cách xếp hạng tài liệu làm ứng viên tiếp theo. Ưu tiên sửa nhận dạng ngôn ngữ và định tuyến trước khi tìm, thử bổ sung ứng viên cho 3 câu cố định mất nguồn, sau đó kiểm riêng trường hợp có bản duyệt nhưng thiếu tài liệu đối chiếu. Chấm trên câu độc lập và đo từ widget thật trước khi kết luận. Tắt `RETRIEVAL_EVIDENCE_ENABLED` để về A nếu tiến trình thử đang bật P1.
