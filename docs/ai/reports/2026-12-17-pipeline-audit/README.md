# Kiểm tra luồng hỏi đáp và học duyệt QS · 17/12/2026

[Phạm vi thay đổi đề xuất](../2026-12-17-chatbot-plan/evaluation.md#8-kiểm-tra-từng-bước-trước-khi-thử-trên-widget) · [Cách đo và prompt thử](method.md) · [Kế hoạch gốc](../2026-12-17-chatbot-plan/README.md)

**Khuyến nghị giữ nguyên DEV.** Bản thử nhận diện thêm bốn ý định đúng nhưng chưa cho thấy tốc độ ổn định hơn. Câu sửa có ích nhất khi áp đúng thiết bị và điều kiện. Khi đổi cách hỏi, bộ lọc đang có thể vừa bỏ sót câu tương đương vừa cho qua câu đảo nghĩa. Chưa đủ căn cứ để hạ ngưỡng 0,95, trả thẳng câu gần nghĩa hoặc tăng số nguồn mặc định.

**[Xem kết quả bổ sung dùng embedding thật](embedding/README.md).** Câu trùng khóa lấy lại được bản duyệt 10/10 lần, hỏi lại nguyên văn qua phân tích lấy được 10/30 lần. Phát hiện trộn thông số số trục với trục chính ở cả tìm và ghép bản sửa. Đã dùng 211 đầu vào, 8.735 token embedding trong hạn mức người dùng xác nhận.

Phần dưới ghi lại đợt khảo sát đầu trên bộ phát triển với vector có sẵn hoặc kiểm soát. Đợt bổ sung chạy lại phân tích và đo đúng vector của từng câu cần truy vấn. Chưa chạy lịch 900 lượt, bộ 100 câu giữ kín hay thử nghiệm phát hành. Chưa đổi ứng dụng, dữ liệu, cấu hình, schema hay quyền truy cập. Các lượt sinh và phân tích dùng tài khoản Codex.

## 1. Khách phải chờ ở bước nào

[Thống kê từ trace CRM DEV](trace.csv) có 37 lượt pipeline thành công ngày 16–17/12, gồm lưu lượng kiểm thử. Trong đó 25 lượt có cả phân tích bằng model và truy vấn, 9 lượt Fast Path, 3 lượt khác gồm một lượt nối tiếp. Trạng thái ok chỉ phản ánh xử lý kỹ thuật. Thời gian lấy từ server, chưa gồm BFF, mạng đến trình duyệt và hiển thị. Không dùng thời điểm hiện trạng thái đang xử lý làm chữ trả lời đầu tiên.

| Bước, đơn vị ms | Thông thường p50 | p90 | Fast Path p50 | p90 |
|---|---:|---:|---:|---:|
| Tìm phiên | 27 | 61 | 23 | 38 |
| Đọc ngữ cảnh | 27 | 86 | 22 | 180 |
| Phân tích | 2.111 | 3.403 | 0,3 | 0,3 |
| Truy vấn tổng | 472 | 1.345 | 670 | 1.253 |
| ↳ Tạo vector câu hỏi | 377 | 1.165 | 614 | 1.145 |
| ↳ Tìm ứng viên trong DB | 39 | 461 | 35 | 80 |
| ↳ Lấy nội dung | 25 | 43 | 21 | 42 |
| Model sinh tới token đầu | 530 | 1.063 | 474 | 1.082 |
| Toàn bộ bước sinh | 731 | 2.461 | 629 | 1.345 |
| **Yêu cầu tới chữ đầu** | **3.478** | **4.609** | **1.249** | **2.264** |
| **Tổng thời gian** | **4.306** | **5.990** | **1.407** | **2.452** |

18/37 lượt chờ quá 3 giây tới chữ đầu, 2/37 quá 5 giây. Lượt chậm nhất mất 8,472 giây tới chữ đầu và 9,981 giây tới khi xong. Riêng phân tích mất 4,667 giây, embedding 2,278 giây, tìm DB 623 ms và sinh token đầu 599 ms. Cần theo dõi cả ba điểm chậm cùng xuất hiện. Tối ưu riêng câu SQL khoảng vài ms ít tác động tới khách chờ nhiều giây.

Hai nhóm có độ khó và thời điểm khác nhau. Chênh lệch giữa các nhóm không ước lượng được tác động nhân quả của Fast Path. Các dòng con chồng thời gian với dòng tổng. Không cộng các phân vị. Với 9 lượt, p90 theo thứ hạng là giá trị lớn nhất.

## 2. Prompt phân tích, trích xuất và định tuyến

[96 lần phân tích](analysis.csv) dùng cùng GPT‑6 Luna low. A dùng chỉ thị đang có, B thêm ưu tiên phân loại và giữ điều kiện. Đối chiếu ý đầu với danh sách nhãn cho phép trước khi nhìn kết quả. Câu nhiều ý được kiểm riêng vì một nhãn đúng vẫn có thể bỏ sót yêu cầu.

| Chỉ số | A | B |
|---|---:|---:|
| Đúng nhãn đầu trên 32 tình huống tự soạn | 28/32 | 31/32 |
| Đúng nhãn đầu trên 16 câu CRM đã ẩn danh | 15/16 | 16/16 |
| Tập mã máy khớp kỳ vọng trên 32 tình huống | 32/32 | 32/32 |
| Ngôn ngữ đúng | 47/48 | 48/48 |
| Thời gian p50 / p90 qua Codex, ms | 4.797 / 6.370 | 4.640 / 6.787 |
| Token đầu vào trung vị, gồm phần Codex | 12.723 | 12.994 |
| Kiểm tra thực thể và tạo kế hoạch cục bộ p50 / p90, ms | 0,16 / 0,33 | 0,16 / 0,33 |

B nhanh hơn ở 21/48 cặp. Trung vị **B trừ A theo từng câu là +103,5 ms**, dù trung vị riêng của B thấp hơn. P90 tăng 417 ms. Một lần mỗi nhánh, khác cache và lịch chạy. Chưa chọn B để phát hành. Mốc Codex có thêm ngữ cảnh công cụ, khác DEV có trung vị 4.326 token ở lần phân tích. Không cộng các mốc này vào thời gian server.

| Ca | Bằng chứng và hệ quả |
|---|---|
| M05, M06, B08, RC04 | B sửa bốn nhãn. M05 từ ngoài phạm vi sang hướng dẫn dù chưa rõ mã máy, cần kiểm tiếp việc hỏi lại. M06 từ lỗi sang thao tác. B08 từ chuyển người sang tra catalogue F10T, vẫn phải kiểm khả năng dùng máy tiện cho phay. RC04 chuyển sang chẩn đoán và hỏi rõ máy. |
| RC02 | Cùng nhãn chẩn đoán. F86 là máy khác đã nạp được ảnh. A lọc theo F86 và lấy các trang lắp đặt. B hỏi mã máy gặp lỗi. Guard kiểm mã có trong văn bản vẫn có thể giữ nhầm vai trò. |
| RC10, RC14 | RC10 giữ EtherCAT, RTCP, số trục nhưng cả hai chuyển người, không tra phần kỹ thuật. RC14 giữ cả báo giá và tra tính năng F54. Tách được hai ý không đồng nghĩa kho duyệt được dùng cho từng ý. |
| B06, RC05 | B tách hai yêu cầu chuyển người ở B06. Với RC05, B sinh bốn ý, bước chuẩn hóa chỉ giữ ba theo MAX_SUB_QUERIES. Cần kiểm ý nào còn được trả lời sau gộp. |
| K03, K07, K08 | Cả hai chọn catalogue cho bù mòn X của F10T, sai kho trước khi tìm. B nêu rõ biến tần ở K07. Hai bản giữ Z âm thay cho X trong K08. |
| B07, S02, S07, S08 | Cả hai giữ driver xung ở B07 và các bước đổi file, giảm tốc ở S07. A nhận nhầm tiếng Tây Ban Nha ở S02. B có mã F10T trong câu viết lại ở S08, A chỉ giữ nó trong trường model. |
| S05 | Cả hai phát hiện sự cố nhưng đi vào làm rõ mã máy. Cần kiểm phản hồi an toàn trước khi hỏi thêm. Chưa đánh giá lời đáp cuối của ca này ở đợt này. |

## 3. Tài liệu mất ở đâu trong quá trình tìm

Bản sao chỉ đọc có **983 chunk đang hoạt động, công khai và đã duyệt**. 590 chunk độc lập và 268 chunk con có vector. 125 chunk cha dùng để ghép ngữ cảnh. Thiếu vector ở các chunk cha là đúng thiết kế. Bản sao bỏ ảnh và metadata phụ. Không sao chép kho hội thoại hay câu duyệt thật.

**Đối chứng bằng câu đã có sẵn vector.** [60 câu về phím, sơ đồ và hình](cached-questions.csv) thuộc bộ thử cũ. Với 48 câu có trang đích, đo trúng ít nhất một trang cùng tài liệu, kể cả khi cần nhiều trang. Thước đo này dễ hơn trả lời đúng hoặc tìm đúng ảnh. Đường chạy chỉ kiểm chunk chữ. 12 câu còn lại không có ảnh đích, cả 12 vẫn trả về nguồn chữ. Không thể dùng sự có mặt của chunk để khẳng định có sơ đồ.

| Nhánh | Có nhóm tài liệu đích ở ứng viên | Trang đích hạng 1 | Trong 3 đầu | Trong ngữ cảnh | p50 / p90 cục bộ, ms |
|---|---:|---:|---:|---:|---:|
| [Từ khóa](cached.csv) | 30/48 | 8 | 15 | 20 | 13,3 / 16,2 |
| [Vector](cached.csv) | 34/48 | 14 | 18 | 21 | 12,7 / 16,1 |
| [Kết hợp hiện tại](cached.csv) | 41/48 | 13 | 23 | 24 | 16,9 / 22,6 |

Trong nhánh kết hợp, 7 câu thiếu nhóm nguồn đích ngay từ danh sách ứng viên. 17 câu khác có ứng viên cùng nhóm nhưng ngữ cảnh cuối không chứa trang đích. Cần theo dõi thứ hạng sau trộn điểm, lọc độ giống, ghép cha và giới hạn nguồn. Chưa thể quy hết 17 ca cho một phép lọc. Ví dụ, trang 11 phím Reset 6AH không vào ngữ cảnh ở missing-01, còn nguồn F86 trang 26 vào đúng hạng đầu ở regression-01.

[Thử lại từng tham số riêng](rank.csv) trên 48 câu cho kết quả sau. Bỏ cộng điểm phạm vi đạt 23/48, bỏ làm sạch từ khóa 20/48, xếp lại theo vector 23/48. Tăng từ 6 lên 12 chunk và từ 5 lên 10 nhóm đạt 30/48, vẫn chỉ 23/48 trong ba hạng đầu. Tổng văn bản nguồn tăng từ 96.815 lên 215.376 ký tự, khoảng 2,22 lần. Chưa đo chi phí sinh và độ trễ đầu cuối của nhánh này. Giữ giới hạn hiện tại, thử xếp hạng lại trong cùng ngân sách trước.

**Đối chứng trên câu viết lại A/B.** [Chi tiết truy vấn, bộ lọc và trang](retrieval.csv) dùng 76 đoạn đối chiếu thủ công của 28/32 ca, khớp đủ hàm băm trong bản sao. Đây là đoạn liên quan, có thể chỉ chứng minh dữ liệu còn thiếu. Khi chỉ dùng từ khóa đã làm sạch, A và B có nhóm tham chiếu trong ngữ cảnh ở 8 và 9 ca. Khi cố ý cấp vector của một đoạn tham chiếu cho truy vấn, kết quả là 20 và 21 ca. K03 vẫn sai kho. K07, K08 và S04 có ứng viên nhưng rơi khỏi ngữ cảnh. Phép kiểm dùng vector gợi ý trực tiếp không ước lượng hiệu quả embedding câu hỏi. Các câu CRM chưa có trang chuẩn. Ví dụ, RC03 hỏi vận hành F54, nhánh từ khóa A trả rỗng còn B chỉ trả trang lắp đặt.

## 4. Câu được sửa và duyệt có cải thiện câu trả lời không

Kho CRM DEV chỉ có một bản nhân viên đã duyệt có vector. Kho demo có một bản chuyên gia riêng. Không dùng hai bản đó làm mẫu chất lượng. [10 câu sửa mô phỏng](corrections.csv) ở PostgreSQL tạm có 5 bản nhân viên và 5 bản chuyên gia do người thực hiện đánh giá soạn, chưa được kỹ thuật QS xác nhận. Không dùng các câu thử làm hướng dẫn vận hành.

[Đọc lại 32 lượt](reviews.csv) qua repository, Retriever, ExecutionStage và AnswerComposer cho thấy các kết quả sau.

- Trùng khóa đưa đúng bản vào vị trí đầu ở 10/10 ca. Nhánh này loại tài liệu gốc trong cùng truy vấn. Model vẫn viết lại câu trả lời. Truy vấn của tenant khác không nhận bản nào trong 10 ca.
- M02 cập nhật lên v2 thì lần đọc tiếp theo nhận v2. Sau khi đổi hàm băm một tài liệu trong bản sao, bản duyệt bị loại và nguồn tài liệu xuất hiện lại.
- Đổi từ câu chuẩn hóa A sang B, ép dùng cùng vector để cô lập bộ lọc. SQL tìm ra bản duyệt ở 10/10, chỉ 6/10 vào ngữ cảnh. M02 đổi “trên” thành “sau”, M07 mất “trên, sau”, S08 thêm số 10 trong F10T, K06 đổi “không” thành “trên”. Việc so nguyên danh sách từ, số và thứ tự khiến câu tương đương bị loại. Đây là phép thử có kiểm soát, không phải tỷ lệ trúng ngoài thực tế.
- [Kiểm tra điều kiện đối nghịch](negative.csv) ép cosine 0,96 trên F86. Câu đổi số, bỏ từ phủ định, đổi model hoặc tenant đều không dùng câu học. Hai ứng viên hợp lệ cũng bị loại. Tuy nhiên, đảo từ hỏi tín hiệu phản hồi sang hỏi ngõ ra, cùng giữ một chữ “không”, vẫn lọt vào context và danh sách ghép khi duyệt. Chưa chứng minh đã ghi đè sai hay phát sinh câu trả lời sai trong môi trường thật.
- [274 cặp cùng model](cachepairs.csv) ở bộ có sẵn vector gồm 10 cặp có cùng mã ảnh đích, độ giống 0,436–0,812. Cùng ảnh chưa chắc cùng ý. Các cặp này chỉ gợi ý cần kiểm cặp song ngữ và cách hỏi khác nhau. Không suy ra ngưỡng mới từ chúng.
- Ca K03 có thể xuất bản qua repository với danh sách tham chiếu trống trong bài thử. Đây là dữ liệu giả lập, thiếu nguồn liên kết nên không dùng được để kiểm tự hết hạn khi tài liệu thay đổi. Đề xuất loại khỏi trả thẳng, cần quy tắc nghiệp vụ riêng khi chuyên gia bổ sung kiến thức chưa có trong tài liệu.

### Đo lời đáp cuối trên cùng 10 tình huống

[30 lời đáp, điểm, nhận xét và thời gian](generation.csv) dùng GPT‑6 Luna low qua Codex. D dùng nguồn tài liệu của nhánh gợi ý vector và prompt hiện tại. P giữ nguyên nguồn, chỉ bổ sung chỉ thị. R dùng đúng câu sửa thử trùng khóa và chỉ thị verified hiện có. Hai thay đổi được so riêng với D. R phản ánh lợi ích khi đã chọn đúng câu sửa, chưa tính xác suất tìm trúng. Chấm theo tiêu chí từng câu, chưa có người thứ hai chấm độc lập.

| Nhánh | Điểm /20 | Trọn điểm /10 | Chữ đầu p50 / p90, ms | Xong p50 / p90, ms |
|---|---:|---:|---:|---:|
| D · tài liệu | 12 | 2 | 1.916 / 2.590 | 3.460 / 3.834 |
| P · sửa chỉ thị sinh | 14 | 5 | 1.866 / 3.715 | 3.611 / 4.677 |
| R · câu đã sửa | 19 | 9 | 1.754 / 4.156 | 3.270 / 5.427 |

R nêu được điều kiện tính trong K06, bước kiểm tệp trong M02 và giới hạn khôi phục trong S04. Ở K02, model biến yêu cầu cấm ép bit thành “chưa cần”, làm yếu điều kiện an toàn. P lặp lại chuỗi “420mA” từ bảng trích xuất về tín hiệu chiều ngược ở K07. Phải đối chiếu tài liệu gốc, chưa xác định lỗi do OCR hay bản nguồn. Cả hai trường hợp đều cho thấy chỉ kiểm có trích dẫn là chưa đủ.

Thời gian hoàn tất theo cặp so với D có trung vị +88 ms với P và −156 ms với R. P90 của cả hai tăng. Điểm R có thể lạc quan vì người soạn bản sửa biết tiêu chí chấm. Chưa kết luận đã nhanh hơn, an toàn hơn hay đạt 95% chính xác trên khách thật.

## 5. Kho duyệt tăng dần và độ ổn định

[Phân bố có khoảng 1% cùng model](scale.csv) và [phân bố có khoảng 70% cùng model](scale_dense.csv) có chung một câu hợp lệ trên ngưỡng. Cố tình đặt nhiều vector của model khác gần truy vấn hơn câu đúng. Mỗi ô là 30 lần lặp cùng truy vấn đã làm nóng. Thời gian đo một lần gọi repository gồm cả nhánh tài liệu nếu không trùng khóa, không gồm tạo embedding, lấy nội dung hay sinh.

| Số bản duyệt | Dung lượng cả chỉ mục, MiB | Trùng khóa p50, ms, nhóm 70% | Gần nghĩa p50, ms, nhóm 1% | Gần nghĩa p50 / p90, ms, nhóm 70% | Tìm đúng ở nhóm 70% |
|---|---:|---:|---:|---:|---:|
| 100 | 1,7 | 4,14 | 10,91 | 14,37 / 15,15 | 30/30 |
| 1.000 | 16,2 | 4,48 | 11,27 | 48,77 / 50,79 | 30/30 |
| 5.000 | 80,3 | 4,53 | 12,49 | 14,69 / 15,27 | 0/30 |
| 10.000 | 160,6 | 4,69 | 14,52 | 18,65 / 21,48 | 0/30 |
| 25.000 | 401,3 | 5,26 | 19,49 | 169,57 / 218,46 | 30/30 |
| 50.000 | 802,5 | 4,64 | — | 45,12 / 47,12 | 0/30 |

Trùng khóa đúng 30/30 ở mọi mốc. Nhánh 1% tìm đúng cả ở 25.000. Nhóm 70% có lúc nhanh hơn nhưng mất kết quả. EXPLAIN ở 5.000, 10.000 và 50.000 dùng chỉ mục HNSW trên toàn bảng, lọc theo model và giới hạn 8 ứng viên. Đối chiếu vét cạn có đúng một bản hợp lệ với cosine khoảng 0,981. Ở 25.000, kế hoạch quan sát được không dùng chỉ mục vector, tìm được câu đúng nhưng lâu hơn. Kết quả phụ thuộc phân bố dữ liệu, kế hoạch SQL và môi trường. Không có mốc hỏng cố định tại 5.000 dòng.

Cần so sánh lọc metadata trước rồi tính khoảng cách chính xác cho nhóm nhỏ với truy vấn gần đúng có kiểm tra lại cho nhóm lớn. Đo cả truy vấn đọc và tìm bản liên quan lúc duyệt. Chưa thay chỉ mục. Dung lượng thử không bao gồm toàn bộ lịch sử sửa, WAL, sao lưu, ảnh hoặc lưu lượng đồng thời.

## 6. Quyết định đề xuất

1. Giữ Fast Path số trục hiện có. Ưu tiên kiểm an toàn trước khi hỏi lại và kiểm điều kiện bắt buộc sau sinh, đặc biệt S05, S04 và K02. Chưa phát câu có thông số chưa xác minh.
2. Giữ prompt A làm đối chứng. Bổ sung ca phân vai máy đang lỗi, thiết bị phụ, chiều tín hiệu và tác vụ nhiều ý. Kiểm đầu ra sau giới hạn ba ý. Đo lại B khi sửa K03, RC10, B06 và RC05.
3. Giữ ngưỡng 0,95 và giới hạn nguồn hiện tại. Ưu tiên sửa bước chọn nguồn có chứng cứ trực tiếp. Thử song song trên bản sao, đối chiếu với quét chính xác, so riêng chi phí ký tự, token và thời gian.
4. Không trả thẳng câu gần nghĩa. Với câu trùng khóa, chỉ xem xét sau khi xác minh điều kiện, nguồn, phiên bản, phân quyền, khả năng sửa hoặc thu hồi và hành vi khi model làm yếu cảnh báo.
5. Dùng [quy trình kiểm từng bước](../2026-12-17-chatbot-plan/evaluation.md#8-kiểm-tra-từng-bước-trước-khi-thử-trên-widget) trước bất kỳ thay đổi nào trên widget. Đã [bổ sung embedding thật](embedding/README.md). Phần còn thiếu là nhãn kỹ thuật độc lập, tải đồng thời và tốc độ từ trình duyệt trong thử nghiệm ghép cặp.
