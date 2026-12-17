# P1.5.1–2 · Tối ưu model và prompt trong vùng thử nghiệm, 17/12/2026

**Giữ nguyên DEV.** B3 giảm trung bình 0,41 giây khi gọi model phân tích và 0,72 giây cho toàn bộ 30 câu phức tạp. Tuy nhiên, một câu nối tiếp mất bản duyệt. C khôi phục bản đó nhưng chỉ 24/30 câu trả lời đạt đủ tiêu chí. C2 đạt 27/30, đổi lại sinh chậm hơn C. Chưa có phương án vừa giữ chất lượng, vừa đạt mục tiêu trung bình 3 giây phân tích và 6,5 giây hoàn tất.

## Khách hàng phải chờ bao lâu?

[Trace CRM DEV ngày 16–17/12](../2026-12-17-pipeline-audit/trace.csv) ghi nhận **trung vị** tới chữ đầu và hoàn tất lần lượt là 3,48 và 4,31 giây ở 25 lượt thông thường có phân tích và truy vấn. Với 9 lượt Fast Path, hai mốc là 1,25 và 1,41 giây. Trace tổng hợp có cả lượt thử, không lưu trung bình theo độ phức tạp. Các số dưới đây là ước tính trong lab qua tài khoản Codex, đo lại cả A và B trong đợt này. Không lấy thời gian DEV trừ cho thời gian lab.

| [30 câu phức tạp](pairs.csv) | Sinh TB | Chữ đầu TB | Xong TB | Xong p50 | Xong p90 | Đạt / một phần / sai |
|---|---:|---:|---:|---:|---:|---:|
| A · P1.4.9, v2 | 4,34 s | 6,80 s | 7,89 s | 8,56 s | 11,12 s | 25 / 4 / 1 |
| B3 · phân tích ngắn | 4,01 s | 6,04 s | 7,16 s | 8,02 s | 9,49 s | 25 / 5 / 0 |
| C · chọn v2 hoặc B3 | 4,13 s | 6,17 s | 7,38 s | 8,04 s | 10,44 s | 24 / 6 / 0 |
| C2 · C và prompt trả lời ngắn | 4,51 s | 6,40 s | 7,76 s | 8,18 s | 10,63 s | 27 / 3 / 0 |

- **20 câu phức tạp vẫn cần model phân tích** mất trung bình 9,72 / 8,79 / 8,98 / 9,35 giây theo thứ tự bảng. 10 câu phức tạp đã có luật phân tích mất 4,21 / 3,91 / 4,18 / 4,56 giây. Nhóm sau có cùng luật, chênh lệch chủ yếu phản ánh dao động khi sinh. Ở 15 câu cơ bản, 9 lượt không gọi model phân tích. 6 lượt còn lại giảm từ 4,53 xuống 4,07 giây riêng khâu này với B3. Không sinh lại cả 15 câu.
- B3 nhanh hơn A ở 22/30 cặp tới chữ đầu và 19/30 cặp tới khi xong, giảm trung bình 9,2% thời gian hoàn tất. C tương ứng 21 và 19 cặp, giảm 6,4%. Hai đợt A/B3 và C/C2 chạy khác thời điểm. Tính cả 10 câu dùng luật, thời gian model phân tích bình quân A/B3/C là 3,48 / 3,09 / 3,19 giây.
- [C và C2](generation.csv) có cùng dấu nguồn ở từng cặp. Chỉ thay hệ chỉ thị khi đúng một tác vụ tra cứu đã xong với một nhóm nguồn đầy đủ. Giữ prompt cũ khi thiếu nguồn, cần làm rõ, có nhiều ý hoặc chỉ có ngữ cảnh tổng quan. Độ dài prompt hệ thống giảm từ khoảng 1.670 xuống 309 token nhưng đầu ra tăng từ 66,9 lên 73,9 token. Sinh chậm hơn trung bình 376 ms. C2 chỉ nhanh hơn ở 11/30 cặp tới chữ đầu và 14/30 cặp tới khi xong.
- [Điểm và lý do từng câu](scores.csv) do trợ lý chấm 120 đầu ra dựa trên nguồn, chưa có chuyên gia QS kiểm độc lập. Đạt khi trả lời đúng câu, đúng điều kiện và có căn cứ hoặc chỉ rõ thông tin thiếu. Trừ điểm khi mở đầu khẳng định rồi mới nói thiếu bằng chứng, kể cả khi phần sau đúng. C2 tránh khẳng định sai điều kiện tuổi thọ dao ở N06_21 và N06_31, hỏi rõ lỗi ở S02 và phân biệt bán kính với đường kính ở S03. Còn K08 thiếu thông tin, M03_21 đưa bước không liên quan và N04_21 quá dè dặt dù có căn cứ phủ định RTCP. Điểm dùng tiêu chí chặt hơn lần trước, so trực tiếp trong cùng đợt.

## Chọn model và rút gọn phân tích

Thăm dò 12 câu phức tạp với [cấu hình lab](../../../../backend/evals/analysis_profiles.py). Giữ GPT-6 Luna low cho sinh câu trả lời. Với model này, tài khoản không cung cấp mức none cho phân tích.

| Nhánh | Thay đổi | Phân tích trung bình | Đúng tổng hợp |
|---|---|---:|---:|
| A | GPT-6 Luna low với v2 | 5.459 ms | 11/12 |
| B1 | v4 ngắn, giữ tên trường | 5.574 ms | 12/12 |
| B2 | v4 thêm tối đa một ví dụ theo đầu vào | 5.453 ms | 11/12 |
| B3 | B2 rút gọn tên trường và cho phép dùng lại câu gốc | 5.493 ms | 12/12 |
| M | B3 với GPT-6 Luna medium | 6.008 ms | 12/12 |
| L | B3 với GPT-5.6 Luna low | 5.722 ms | 11/12 |
| D | Dùng lại M khi có lịch sử, B3 khi độc lập | 5.565 ms | 12/12 |

Chọn B3 để mở rộng vì đúng 12/12 và đầu ra giảm từ 143 xuống 121 token so với A. Mẫu 12 chưa chứng minh nhanh hơn. Không có lợi thế rõ của việc đổi model hoặc nâng mức suy luận. [Prompt thử](../../../../backend/app/modules/chatbot/analysis/prompt/compact.py) giữ danh mục model và ý định. Các phần lớn ở v2 gồm ví dụ khoảng 1.070 token, trích thực thể 653 và quy tắc ý định 502. B3 rút gọn chỉ thị, chọn ví dụ theo ngữ cảnh và ánh xạ 12 trường về schema chuẩn trước khi kiểm tra. Chỉ chấp nhận `q="="` cho một câu tiếng Việt không có lịch sử, trạng thái hay câu đang chờ. Sai phạm vi bị từ chối. Mặc định ứng dụng vẫn là v2.

| [84 lượt qua model](analysis.csv) | TB | p50 | p90 | Trên 8 s | Ý định | Model thiết bị | Ngôn ngữ | Tổng hợp | Prompt / schema / đầu ra TB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 5.002 | 4.746 | 6.060 | 2 | 81 | 84 | 83 | 80 | 3.937 / 422 / 116 |
| B3 | 4.590 | 4.338 | 5.639 | 1 | 82 | 84 | 84 | 82 | 1.354 / 388 / 94 |
| C | 4.701 | 4.460 | 5.735 | 2 | 82 | 84 | 84 | 82 | 2.336 / 401 / 101 |

Thời gian trong bảng tính bằng ms. B3 giảm 65,6% token prompt và 8,2% thời gian trung bình. Đầu vào Codex gồm ngữ cảnh công cụ, token tổng / đã cache của A là 12.925 / 8.532, của B3 là 10.326 / 4.670. Không suy chi phí API từ số token tài khoản.

- [120 câu](questions.csv) gồm 31 câu từ P1.4, 48 câu từ P1.4.9 và 41 câu thử mới. Có 15 cơ bản, 20 kỹ thuật, 20 sự cố, 15 nối tiếp, 15 bản duyệt, 15 đối chứng âm, 15 có điều kiện và 5 thiếu dữ kiện. Điểm tổng hợp kiểm ý định đầu, tập model, ngôn ngữ và từ khóa bắt buộc khi có nhãn. Điểm này chưa đo đầy đủ tính tương đương của câu viết lại. Thêm 36 câu đi theo luật, A/B3/C đạt 116 / 118 / 118 trên 120. Giá trị 0 ms trong CSV chỉ là không gọi model. Riêng 41 câu mới đạt 40 / 41 / 40.
- B3 sửa lỗi tiếng Tây Ban Nha ở S02, ý định ở K08, B03 và X32 nhưng hiểu B08 là so sánh, N08_31 là hướng dẫn thao tác. C được thiết kế sau khi xem lỗi, chỉ chọn B3 với lượt CRM độc lập có một model rõ và tránh mẫu hỏi có làm được một thao tác hay không. C dùng lại 52 kết quả B3 và 32 kết quả A, sửa B08 và N08_31 nhưng vẫn sai K08 và X32. C cần kiểm trên bộ độc lập.
- [Lặp lại 8 câu khó](stability.csv) thấy 4/8 lượt A và 1/8 lượt B3 đổi ý định hoặc ngôn ngữ. Thời gian B3 ở X10 đi từ 13,62 xuống 4,64 giây. Không áp giới hạn phân tích 8 giây trong lab. Chưa đo tỷ lệ hết hạn khi phục vụ thật.

## Bản duyệt có được tìm thấy và sửa đúng không?

[372 lần chạy](retrieval.csv) gồm 62 câu × 2 nhánh A/B3 × 3 vòng trên PostgreSQL tạm có pgvector, 983 chunk tài liệu và 21 bản duyệt mô phỏng. Chạy ExecutionStage, AnswerComposer và kiểm riêng đích sửa. Giữ cố định phân tích qua ba vòng. Số bên dưới tính theo câu. Đích đọc, hiện trong nguồn và đích sửa trùng nhau.

| Nhánh | Nhận đúng bản duyệt | Đọc nhầm | Chọn nhầm đích sửa |
|---|---:|---:|---:|
| A | 30/33 | 0/29 | 0/29 |
| B3 | 29/33 | 0/29 | 0/29 |
| C và C2 dùng lại kết quả của nhánh được chọn | 30/33 | 0/29 | 0/29 |

S08 nối tiếp về driver AL.07. B3 xác định đúng F10T và ý định nhưng đưa triệu chứng vào `unmapped_conditions`, khiến `lookup_hash` không dùng khóa ngữ nghĩa chính xác. Hai độ tương đồng với câu mẫu 0,817 và 0,802 đều dưới 0,95. C giữ v2 cho lượt nối tiếp nên khôi phục bản duyệt. Ba lượt K03 cùng trượt do bản cũ sai kho. Giữ ranh giới kho và ngưỡng hiện tại. 29 đối chứng gồm 24 ca có chủ ý gây nhầm. Chưa thể suy tỷ lệ ghép sai khi mở rộng kho.

## Đo và kiểm lại

1. [216 lượt phân tích](responses.csv), [16 lượt lặp](repeat.csv), [60 câu trả lời A/B3](answers.csv) và 60 câu C/C2 dùng tài khoản Codex. Chỉ dùng API dự án để tạo thêm vector cho 36 chuỗi đã lọc, 1.739 token, lũy kế 265/300 chuỗi được phép. Không ghi vào kho đang dùng.
2. Từng câu lấy thời gian model phân tích cộng trung vị tổng xử lý nội bộ ba vòng và thời gian sinh tới nội dung đầu hoặc hoàn tất. Dùng vector đã lưu. Không tính mạng embedding, khởi tạo phiên, hàng đợi, BFF, đường truyền và hiển thị widget. p90 lấy hạng làm tròn lên. Đo sinh xen kẽ hai nhánh với ba tiến trình, máy cũng chạy kiểm thử. Mỗi câu chỉ có một lượt sinh mỗi nhánh. Không coi chênh lệch nhỏ là cam kết tốc độ.
3. Từ thư mục gốc chạy hai lệnh sau để phát lại phân tích, kiểm dấu prompt và nguồn, tính lại bảng cặp và điểm từ CSV. Không gọi model, tạo lại vector hay truy cập DB.

```powershell
backend\venv\Scripts\python.exe docs\ai\reports\2026-12-17-p15-model-prompt\replay.py
backend\venv\Scripts\python.exe docs\ai\reports\2026-12-17-p15-model-prompt\summarize.py
```

**Bước tiếp theo** kiểm riêng phân loại triệu chứng và điều kiện ở S08, tách chỉ thị về bằng chứng của C2 để thử trên prompt gốc, rồi chạy nhiều lượt trên bộ câu mới có chuyên gia chấm. Chỉ xem xét DEV khi giữ được bản duyệt, không tăng ghép nhầm và đạt cả chất lượng lẫn độ trễ.
