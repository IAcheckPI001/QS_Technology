# P1.4.5–6 · Bản duyệt I/O và xếp hạng mục kỹ thuật

17/12/2026 · Thử nghiệm cục bộ. **Giữ hai cờ tắt trên DEV.** Khi cố định phân tích v3, số câu có nguồn chính tăng từ 14 lên 18/28. Bản duyệt cũ tăng từ 8 lên 9/10. Mốc 10/10 cần thêm một lần duyệt lại mô phỏng, có thay đổi dữ liệu ở riêng DB tạm.

## Thiết kế đối chứng

| Nhánh | Phân tích phát lại từ [P1.4](../2026-12-17-p14-analysis/README.md) | Khóa phụ P0 và P1 | Hai cờ mới |
|---|---|---|---|
| A | v3 | Bật | Tắt |
| B | v3 | Bật | Bật |
| R | v2 | Bật | Tắt |
| T | v2 | Bật | Bật |

A ở đây tương ứng nhánh **B** của báo cáo P1.4 trước. R và T dùng bản phân tích mặc định, vẫn chạy P0 và P1 trong lab nên không đại diện cho cấu hình DEV. Cả bốn dùng chung bản SQL hỗ trợ mảng khóa. Nhánh tắt chỉ truyền tối đa một digest. Không thay transcript phân tích giữa hai nhánh của một cặp. Không đổi API, SSE, schema DB hoặc thêm thư viện.

- **P1.4.5** · `CRM_REVIEW_IO_ALIAS_ENABLED` cần `CRM_REVIEW_SEMANTIC_KEY_ENABLED`. [Khóa phụ](../../../../backend/app/modules/chatbot/retrieval/review_lookup.py) cho phép thử cả nhãn rỗng và io khi cùng câu gốc, lịch sử, model và giao tiếp. Chỉ áp dụng cho guide.operation, kho kỹ thuật và một hướng ngõ vào hoặc ra nhận được ở cả câu gốc và câu viết lại. Giữ nguyên khóa chính, ngưỡng 0,95 và các giới hạn tenant, quyền, phiên bản và hiệu lực nguồn. Đọc và tìm đích sửa dùng chung [SQL](../../../../backend/app/modules/chatbot/repositories/review_keys.py). Nếu hai khóa chỉ đến hai bản khác nhau thì bỏ kết quả duyệt và từ chối sửa mơ hồ. Không sao chép bản duyệt qua kho khác.
- **P1.4.6** · `RETRIEVAL_SECTION_RANK_ENABLED` cần `RETRIEVAL_EVIDENCE_ENABLED`. [Xếp hạng](../../../../backend/app/modules/chatbot/retrieval/evidence.py) chỉ trên ứng viên kỹ thuật đã qua lọc. Nhận diện bù mòn dao, thứ tự về gốc, xung/mm, giám sát I/O. Cộng 0,024 khi tiêu đề đúng loại mục, cộng thêm 0,022 khi nội dung có dấu hiệu hỗ trợ. Không dùng mã ca thử, ID chunk hay tên model trong luật. Không thay điểm RRF gốc trong trace, giới hạn 6 chunk và 5 nhóm, nhánh so sánh hoặc ưu tiên bản duyệt. Không gọi thêm embedding hay LLM.
- Hai cờ mới mặc định tắt. Không đổi Compose, không lưu cấu hình DEV. Muốn quay về đối chứng trong lab, tắt hai cờ, giữ nguyên hai cờ nền ở trên và dùng cùng phiên bản phân tích. Bản duyệt mô phỏng chỉ tồn tại trong container tạm.

## Hiệu quả truy xuất

[860 lượt](retrieval.csv) trên PostgreSQL và pgvector tạm, 983 chunk, vector đã lưu. Xáo thứ tự ca và luân phiên nhánh chạy đầu trong 5 vòng. Mỗi vòng gồm 28 câu tài liệu × 4 nhánh, 10 câu trên kho duyệt cũ × 4 nhánh và 10 câu sau duyệt lại × 2 nhánh. Thứ hạng nguồn chính và nhận bản duyệt ổn định cả 5 vòng. Đếm một lần mỗi câu. [So sánh từng cặp](comparison.csv) dùng 0 ở cột rank khi không có nguồn chính.

| Thước đo | R | T | A | B |
|---|---:|---:|---:|---:|
| Trong tập ứng viên tài liệu | 22/28 | 22/28 | 25/28 | 25/28 |
| Ít nhất một nhóm nguồn chính được giữ | 16/28 | 17/28 | 14/28 | 18/28 |
| Khớp đầu đoạn sau giới hạn nội dung | 15/28 | 16/28 | 13/28 | 17/28 |
| Đúng bản duyệt cũ, xuất hiện trong prompt và đúng đích sửa | 10/10 | 10/10 | 8/10 | 9/10 |
| Sau duyệt lại K03 ở technical_docs | — | — | 9/10 | 10/10 |
| Truy xuất tài liệu TB / p90, ms | 25,27 / 35,01 | 26,46 / 36,27 | 28,88 / 38,20 | 29,22 / 39,02 |
| Truy xuất kho duyệt cũ TB / p90, ms | 10,20 / 11,90 | 9,84 / 10,73 | 13,85 / 28,83 | 12,00 / 13,67 |

Đầu đoạn dùng 100 ký tự đầu nguồn tham chiếu trong 3.000 ký tự đầu một hit. Chỉ báo này không xác nhận mọi chi tiết cần thiết đều có mặt. Bốn câu đổi prompt ở nhánh tài liệu v3 là K02, K03, K04 và K06, nguồn chính lần lượt lên vị trí 1, 2, 1, 1. Không mất nhóm chính nào đã có ở A. Ở v2, K06 có thêm nguồn, K02 đổi thứ tự các đoạn nhưng nhóm tham chiếu đầu vẫn ở hạng 2. Bộ này dùng để điều chỉnh luật, chưa phải tập kiểm độc lập.

**Bản duyệt.** Xuất bản 10 câu sửa mô phỏng từ [bộ kiểm trước](../2026-12-17-pipeline-audit/corrections.csv) thông qua dịch vụ và repository trong DB tạm. Dùng đích sửa trả về của FeedbackService để kiểm khóa. K02 giữ nguyên câu gốc nhưng v3 bỏ nhãn io. Khóa phụ bổ sung tìm lại đúng bản đó. K03 chuyển từ catalogue sang technical_docs, cả A và B đều từ chối bản cũ. Lượt thứ ba xuất bản một bản mới mô phỏng chuyên gia xác nhận, gắn với các nguồn kỹ thuật B thực sự truy xuất, rồi hỏi lại trên cả hai nhánh. Thử nghiệm dùng hàm xuất bản nội bộ, không xác nhận thao tác duyệt qua giao diện hay thẩm định chuyên môn.

**Kiểm hồi quy.** [126 biến thể mỗi nhánh](guards.csv) từ P1 dùng 21 bản mô phỏng. Cả hai giữ 75/75 ca đúng khóa, lặp lại hoặc mẫu số trục, không ghép nhầm 33/33 ca đối nghịch và chỉ nhận 6/18 cách diễn đạt gần nghĩa. Đây là tập riêng với đầu ra phân tích đã kiểm soát. Không suy rộng 10/10 sang mọi cách hỏi.

**Quy mô.** [Đo SQL tra khóa](scale.csv) với 100, 1.000, 10.000 và 50.000 bản giả lập, mỗi cấu hình bỏ 5 lần đầu, đo 50 lần. Với 50.000 bản, p90 khi tìm thấy là 1,55 → 1,59 ms khi chuyển từ một sang hai digest. Cả hai bảng dùng chỉ mục. Phép đo chỉ gồm truy vấn khóa qua DB cục bộ, không gồm nhánh vector khi trượt, kiểm nguồn, tải đồng thời hoặc chi phí mạng DEV.

## Trải nghiệm phản hồi

[112 lượt sinh](answers.csv) dùng GPT-6 Luna low qua tài khoản Codex với thông điệp từ AnswerComposer, lọc dữ liệu nhạy cảm. 52 cặp A/B trên 8 câu gốc, lặp có chủ đích ở nhóm bị ảnh hưởng. Mỗi đợt gồm 18 cặp khác đầu vào và 8 cặp giống đầu vào. K03 có cùng prompt khi chưa có bản duyệt và khi chỉ có bản sai kho. Đợt hai đảo thứ tự từng cặp khi các bộ test khác đã dừng. Có thêm 4 cặp R/T thăm dò trên K02 và K06. Không dùng API chat hay API embedding trả phí mới.

Thời gian dưới đây cộng thời gian ExecutionStage và dựng prompt đã đo ở lượt tương ứng với thời gian sinh đo riêng đến phần văn bản đầu hoặc khi trả lời xong. Chạy lại cùng đầu ra phân tích và dùng vector lưu sẵn, loại thời gian khởi tạo phiên Codex. Đây là ước lượng từ sau bước phân tích. Không đo qua BFF, mạng CRM hay widget. P90 lấy hạng làm tròn lên. Các lần lặp của cùng câu không độc lập.

| 52 cặp, giây | A | B |
|---|---:|---:|
| Chữ đầu TB / trung vị / p90 | 2,282 / 2,145 / 2,979 | 2,440 / 2,170 / 3,234 |
| Hoàn tất TB / trung vị / p90 | 3,703 / 3,670 / 4,446 | 3,904 / 3,759 / 4,740 |
| Hoàn tất TB đợt đầu | 3,775 | 3,998 |
| Hoàn tất TB đợt đảo | 3,630 | 3,809 |
| Hoàn tất TB của 36 cặp đổi prompt | 3,804 | 3,897 |
| Hoàn tất TB của 16 cặp prompt giống nhau | 3,474 | 3,919 |
| Token đầu ra TB | 80,42 | 83,77 |

B hoàn tất chậm hơn trung bình 201 ms. Nhóm đổi prompt tăng 93 ms, nhóm đối chứng giống prompt tăng 445 ms. Độ dao động của dịch vụ sinh lớn so với phần truy xuất. Chưa thể quy 201 ms cho hai luật mới hoặc kết luận tốc độ trên widget. Số liệu có cả thời điểm chạy validation ở đợt đầu.

## Đọc đối chiếu câu trả lời

Đối chiếu [tiêu chí câu hỏi](../2026-12-17-models/questions.psv) và nguồn thực tế. Đếm sự xuất hiện của các chi tiết cần tìm trong từng nhóm, không dùng tần suất từ khóa làm điểm đúng chung.

- **K02, F86.** Với tài liệu, A không nêu Diagnostic trong 6 lượt. B nêu Diagnostic 6/6 và có thêm NC bit 4/6. Một lượt B vẫn đưa PLC trước. Tài liệu chỉ xác nhận cách xem bit hệ thống, không chỉ rõ địa chỉ công tắc cửa. Khi có bản duyệt, cả 6/6 lượt B đều nêu Diagnostic → NC bit và yêu cầu đối chiếu sơ đồ hoặc bảng gán, A đạt 0/6 cho đường dẫn này.
- **K06, F54.** B nêu đúng dải tham số trong đoạn nguồn 6/6, A 0/6. Phần phân biệt xung lệnh với độ phân giải encoder chưa ổn định khi chỉ có tài liệu. Cả hai nhánh đã dùng được điều kiện này khi có bản duyệt. Không coi việc nhắc đúng tham số là đã xác nhận giá trị cần cài.
- **K03, F10T.** B đưa được màn hình OFFSET vào ngữ cảnh nhưng tài liệu chưa xác nhận cách tính bù mòn theo X. Sau khi duyệt lại ở đúng kho, cả hai nhánh yêu cầu ảnh OFFSET 4/4. Đây là hiệu quả của dữ liệu duyệt.
- **K04, Astro 10i.** B đưa bảng tham số lên đầu. Đoạn OCR thiếu chữ và số, không chứng minh có thể đổi thứ tự về gốc. Cả hai bên đều chưa trả lời được điểm chính. Không suy ra chức năng từ tên bảng.
- **Đối chứng.** B08 vẫn có nguy cơ suy ra khả năng dùng chung máy từ số trục. S02 chưa xác định được nguyên nhân. Những prompt này giữ nguyên giữa A và B. Còn 10/28 câu chưa giữ được nhóm nguồn chính ở B, trong đó K01, S03 và M06 thiếu ứng viên từ đầu.

## Kiểm lại và giới hạn

Từ thư mục gốc chạy `backend\venv\Scripts\python.exe docs\ai\reports\2026-12-17-p145-p146\summarize.py` để kiểm các cặp đã lưu, thứ tự đảo và thống kê. Trong backend dùng `$env:QS_REVIEW_DOCKER="1"` rồi `.\venv\Scripts\python.exe -m pytest tests/chatbot/test_review_sections.py` để kiểm hai cờ, thứ hạng, xung đột khóa và cô lập tenant trong DB tạm. Không lưu vector, thông tin kết nối hay bản sao DB trong repo. Script tổng hợp không chạy lại model.

Các câu trả lời là dữ liệu kiểm thử chưa được QS xác nhận. Trước khi bật trên DEV cần đối chứng trên bộ độc lập, chuyên gia soát riêng K03 và tài liệu OCR của K04, kiểm phiên duyệt thật cùng độ trễ chữ đầu trên widget. Chưa có cơ chế tự di chuyển bản duyệt khi đổi kho.
