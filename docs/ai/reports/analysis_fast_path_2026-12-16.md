# Fast Path số trục trên DEV, ngày 16/12/2026

## Cách đo

A dùng image P0 `4ddbfbe-p0` (mã nguồn đã lưu ở commit `1a4ffec`). B dùng `1a4ffec-p11` giữ nguyên câu hỏi làm truy vấn độc lập. Cả hai dùng widget P0, Luna low qua Responses, cùng chỉ mục tài liệu, nguồn và trạng thái SSE. Không thay đổi prompt sinh, độ suy luận hay cách đếm token.

- Chạy qua BFF của nhân viên CRM DEV trên loopback, hai cặp container riêng. Hai bên chạy song song, đảo thứ tự các ca qua ba vòng. Mỗi container chỉ xử lý một lượt tại một thời điểm. Tải, cache dịch vụ và thời gian sinh có thể dao động.
- Mỗi bên có 20 câu số trục và 10 ca đối chứng trong phiên mới, hai phiên 5 lượt giữ cookie, lặp ba vòng. So sánh theo số ca và vòng. Mốc đầu là delta có chữ từ lúc POST. Mốc xong là SSE done. Không tính thời gian ghi trace sau done. Loại lượt làm nóng.
- Trên container thử, dùng giao dịch rollback. Thử nghiệm đầu đã lấy nhầm cookie visitor, nên bỏ toàn bộ 60 lượt hội thoại nối tiếp đó và đo lại cả hai bên với cookie staff. Trong cùng giao dịch, now() không đổi. Bộ đo riêng cho hội thoại dùng clock_timestamp() khi thêm history để tái tạo thứ tự các commit độc lập. Kiểm đủ 0, 2, 4, 6 và 8 tin lịch sử. Không đổi cấu hình thời gian của dịch vụ đang phục vụ.
- Trên máy DEV, thư mục `/srv/qs-technology/p11` chứa số đo. Ghép `measured.jsonl` và `trace.jsonl` cho ca 1–30, `chain.jsonl` và `chaintrace.jsonl` cho ca 31–40. Đối chiếu bổ sung bằng `verify.jsonl` và `verifytrace.jsonl`. Chỉ ghi mã lượt, mốc thời gian, số liệu kiểm tra và metadata. Không lưu văn bản câu trả lời trong log đo.

## Kết quả 120 cặp

| Chỉ số, ms | P0 trung vị | P1.1 trung vị | P0 P90 | P1.1 P90 |
|---|---:|---:|---:|---:|
| Analysis, câu số trục | 1667,8 | 0,28 | 2236,75 | 0,33 |
| Chữ đầu, câu số trục | 2600,5 | 1188,5 | 3199 | 1456,8 |
| Done, câu số trục | 2885 | 1398,5 | 3410,6 | 1627,4 |
| Chữ đầu, 30 ca đối chứng | 2670,5 | 2705 | 3126,1 | 3121 |
| Chữ đầu, 30 lượt trong hai chuỗi | 3450,5 | 2969 | 4698,1 | 4226,5 |
| Chữ đầu, toàn bộ mẫu | 2701 | 1484 | 4069,4 | 3354,6 |
| Done, toàn bộ mẫu | 3007,5 | 1628 | 4441,8 | 4291,1 |

B nhanh hơn ở 59/60 cặp câu đơn. Trung vị thời gian chờ giảm 54,3%, trung vị done giảm 51,5%. Thời gian tra cứu trung vị tăng từ 385,5 lên 650,5 ms. Bộ câu thử tập trung vào số trục, không ngoại suy tỷ lệ này cho mọi khách. Kết quả 51 lượt không dùng Fast Path có trung vị chữ đầu 2856 và 2884 ms. Trong 120 lượt mỗi bên, số lần gọi LLM phân tích giảm từ 120 còn 51. Cả hai bên nhận trạng thái, nội dung và done ở 120/120 lượt.

## Chấm chất lượng

- Kiểm tra ý định, tập sản phẩm và route mong đợi theo từng câu. Chấp nhận no_docs ở các ca bộ tài liệu không bao phủ. Đây là kiểm tra định tuyến. Chưa chấm toàn văn hướng dẫn kỹ thuật. A và B đều khớp 120/120. B nhận đủ 69 ca hợp lệ, không dùng Fast Path ở cả 51 ca còn lại.
- Ba model đối chiếu theo qs_product_catalogue đã duyệt. F54 có 4 trục (trang 8), F86 và F10T có 6 trục (trang 9 và 10). Trang 19 cũng có thông số Openloop. Trang 6 ghi riêng Max. PLC Axis control, tùy chọn 8 trục EtherCAT. Quy tắc không chứa số trục làm đáp án.
- Với 60 lượt số trục độc lập, cả hai nhận đúng mã sản phẩm và con số đầu tiên, có mã trích dẫn khớp SSE. Kiểm tra chặt hơn yêu cầu có nguồn đúng trang tổng quan hoặc trang 19 và không nhắc số trục khác mà thiếu nhãn PLC. A đạt 43/60, B đạt 46/60. A có 16 lượt và B có 14 lượt cần xem lại vì nhắc 8 trục thiếu phân biệt PLC. Trong đó F86 từ 10 lên 11, F10T từ 6 xuống 3. Không khẳng định toàn bộ câu trả lời đúng chỉ vì số đầu tiên đúng.
- Biến thể thử khác `1a4ffec-p11b` chuẩn hóa câu tìm kiếm. Trung vị chữ đầu đạt 1202 ms và điểm chặt 50/60, nhưng mất mạch ở câu 33 trong một vòng, chọn thông tin sản phẩm thay vì tiếp tục cấu hình. Dừng biến thể đó. Bản thử chỉ rõ mục Axis control cũng còn hiện tượng nhắc 8 trục ở 5/9 ca thăm dò. Các số đo này tách khỏi bảng chính.
- Lần lặp riêng 30 cặp hội thoại theo cùng giao thức và đúng thứ tự lịch sử xác nhận 30/30 lượt đúng định tuyến ở mỗi bên. Trung vị chữ đầu 3605,5 → 3366,5 ms, P90 4941,3 → 5609,8 ms. P90 trên mẫu nhỏ biến động. Một lần sai ở biến thể chuẩn hóa xảy ra khi gọi LLM nên chưa thể kết luận nguyên nhân do chuẩn hóa.

## Xác nhận trên DEV

Giữ bản B vì giảm thời gian chờ câu đơn trên 30%, P90 Analysis dưới 50 ms, không khớp nhầm câu khó, giữ đúng định tuyến và điểm nguồn tổng thể không giảm. Mẫu nhỏ, chưa đủ cơ sở kết luận số trục PLC luôn được mô tả chính xác.

- Trước và sau chuyển bản, chạy Chromium với SDK thật từ trang thử localhost:3000 qua HTTPS DEV, 3 vòng F54, F86, F10T trong các phiên mới, 9 lượt mỗi bên. Từ lúc gửi đến khung hình có chữ, trung vị 3219 → 1341 ms, P90 4310 → 1979 ms. Đến khi thấy nội dung và nút Hỏi, trung vị 3329 → 1466 ms. Trạng thái chờ cục bộ 11 ms ở cả hai. Đây là hai nhóm đo tuần tự, không đại diện mạng hay thiết bị khách. Dùng khóa chứng chỉ DEV đã đối chiếu trong phiên Chromium thử do lệch giờ máy thử, không sửa TLS dịch vụ.
- Cả hai nhóm có 9/9 lượt đúng con số đầu tiên trong câu trả lời, 1 lượt A nhắc thêm 8 trục, B không có. 9/9 trace B ghi fast_path. Theo chat_history, tổng token đầu vào và đầu ra 65.317 → 25.265, chi phí ước tính theo giá dự án 0,001286 → 0,000342 USD cho mỗi nhóm 9 lượt. Không có số phí cho toàn bộ 240 lượt của bản chọn. Không đối soát hóa đơn.
- Kiểm tra Website trong cùng một phiên qua Quản lý luồng. [F54](https://dev-ai.qstechnology.me/workspace/conversations/43ca278a-7a55-4610-84b3-b9082f82d4f9/turns/1687751a-5f2e-4149-8387-6806a24025be/trace) và [F86](https://dev-ai.qstechnology.me/workspace/conversations/43ca278a-7a55-4610-84b3-b9082f82d4f9/turns/a2fce16c-a521-491a-8972-ae785740424e/trace) dùng Fast Path 0,3 ms ở Analysis. [So sánh hai mẫu](https://dev-ai.qstechnology.me/workspace/conversations/43ca278a-7a55-4610-84b3-b9082f82d4f9/turns/2b923c94-72fc-44c4-a46b-205ebde0634c/trace) qua LLM với compare.product_models, trả cả 4 và 6 trục.
- Image 1a4ffec-p11 chỉ bật ở api và crm-api. Mã P1.1 đang ở thư mục làm việc, chưa đẩy Git. Script deploy từ Git hiện sẽ quay về P0. Cờ ứng dụng mặc định tắt. Muốn tắt riêng Fast Path trên bản P1.1 đang phục vụ, tại /srv/qs-technology dùng `sudo env REV=1a4ffec-p11 CHAT_ANALYSIS_FAST_PATH_ENABLED=false docker compose up -d --no-deps --wait api crm-api`. Cần giữ biến này cho lần tạo lại dịch vụ tiếp theo nếu muốn tiếp tục tắt. Bản P0 lưu ở p11/p0.yaml với image 4ddbfbe-p0.
- Phạm vi áp dụng gồm câu tiếng Việt khớp toàn văn, một model rõ ràng, không có lựa chọn chờ, không kèm điều kiện và mọi câu người dùng trong lịch sử đã nạp cũng thuộc nhóm này. Tôn trọng kiểm tra bảo mật và bước nối tiếp làm rõ. Agent, demo và thử nghiệm Website ghi đè mức suy luận phân tích riêng giữ đường cũ.

## Hỏi lại sau duyệt trên widget CRM DEV

Kiểm riêng sau A/B, qua các API `/api/chat/staff` và `/api/chat/staff/reviews`. Chạy bản sao BFF và CRM API của DEV trên loopback, image API `1a4ffec-p11`, hai nhân viên và một chuyên gia thử. Dùng OpenAI, Supabase, schema `qs_crm_dev` và giao dịch ngoài với `QS_CRM_ROLLBACK=1`. Giữ nguyên logic hỏi đáp và duyệt, gán vai chuyên gia thử trong tiến trình riêng. Đối chiếu trace, nguồn trong prompt, `sources.items[].verified` của SSE và trạng thái phiếu. Chưa thử thao tác trên trình duyệt hoặc tài khoản ERP thật.

24/24 lượt ghi nhận Fast Path. 14/14 lượt hỏi lại trùng khóa sau xuất bản trích đúng người duyệt theo vai trò và phiên bản đang hiệu lực, gồm phiên mới, nhân viên khác và phiên ban đầu. Mỗi lượt này chỉ có một nguồn trong prompt. Bốn lượt đối chứng gồm hai lượt đầu, một lượt khi chưa có bản duyệt và một lượt F86 chỉ đọc. Sáu lượt còn lại đổi cách hỏi.

| Thử trên dữ liệu tổng hợp | Điều quan sát được |
|---|---|
| F54, nhân viên xác nhận hai lần trên hai lượt | Xuất bản bản 1, lần sau giữ bản 1 |
| F54, nhân viên sửa và xác nhận | Xuất bản bản 2. Cả phiên cũ và mới trích bản 2. AI có thể rút gọn câu chữ |
| F54, đổi cách ghi số 4 thành chữ bốn | Luật so sánh đánh dấu `contradiction` dù cùng giá trị. Chờ duyệt vẫn dùng bản 2. Chuyên gia duyệt nguyên đề xuất, sau đó cả hai nhân viên nhận bản 3 của chuyên gia |
| F10T, Hỏi rồi chuyên gia sửa khi duyệt | Lúc chờ dùng tài liệu, sau duyệt dùng bản 1 của chuyên gia |
| F10T, nhân viên đề xuất thay bản chuyên gia | `pending` với lý do `expert_owned`. Khi chờ và sau từ chối vẫn trích bản 1 |
| F10T, chuyên gia sửa trên lượt riêng | Xuất bản bản 2, hỏi lại trích bản 2 |

Đo lại cosine bằng cùng dịch vụ embedding. Sáu biến thể đều qua kiểm tra điều kiện kỹ thuật. Ngưỡng `CRM_REVIEW_SIMILARITY` trên DEV là 0,95. Hai câu vượt ngưỡng được đưa vào prompt cùng tài liệu và được trích. Bốn câu còn lại chỉ dùng tài liệu, dù vẫn trả đúng số trục. Không suy rộng tỷ lệ từ sáu ca này.

| Câu gốc | Câu hỏi lại | Cosine | Nguồn trích |
|---|---|---:|---|
| F54 có bao nhiêu trục? | F54 có mấy trục? | 0,92412 | Tài liệu |
| F54 có bao nhiêu trục? | F54 có bao nhiêu trục ạ? | 0,99396 | Nhân viên, bản 2 |
| F54 có bao nhiêu trục? | F54 điều khiển được bao nhiêu trục? | 0,93410 | Tài liệu |
| F10T có mấy trục? | F10T có bao nhiêu trục? | 0,92414 | Tài liệu |
| F10T có mấy trục? | F10T hỗ trợ mấy trục? | 0,92956 | Tài liệu |
| F10T có mấy trục? | F10T có mấy trục ạ? | 0,98852 | Chuyên gia, bản 2 |

Hai container thử đã dừng. Trước và sau rollback đều có 1 câu đã duyệt, 1 phiếu, 45 lượt và 29 trace, 0 phiếu của tài khoản thử. Sáu dịch vụ DEV đều healthy. Website API đang tắt cả hai cờ đọc kho duyệt. Không kiểm việc lưu qua lần khởi động lại. Không đổi ngưỡng, mã phục vụ hay cấu hình DEV.

## Chi tiết 40 ca tổng hợp

Mỗi ca 3 vòng. Cột nhanh là số lần B dùng Fast Path. Thời gian đến chữ đầu là trung vị ms. Hai cột cuối đếm lượt đạt A / B. Chỉ chấm nguồn chặt ở câu số trục thuộc phạm vi. Ca 31–35 và 36–40 là hai chuỗi độc lập.

| Ca | Câu thử | Ý định chuẩn | Nhanh | Chữ đầu A | Chữ đầu B | Định tuyến | Số và nguồn chặt |
|---|---|---|---:|---:|---:|---:|---:|
| 1 | F54 có bao nhiêu trục? | lookup.product_info | 3 | 2526 | 1163 | 3 / 3 | 3 / 3 |
| 2 | F86 hỗ trợ mấy trục? | lookup.product_info | 3 | 2576 | 1268 | 3 / 3 | 0 / 0 |
| 3 | F10T có mấy trục? | lookup.product_info | 3 | 3141 | 1178 | 3 / 3 | 3 / 3 |
| 4 | f54 mấy trục | lookup.product_info | 3 | 2443 | 1178 | 3 / 3 | 3 / 3 |
| 5 | F86 có bao nhiêu trục? | lookup.product_info | 3 | 4245 | 1151 | 3 / 3 | 3 / 3 |
| 6 | F10T hỗ trợ bao nhiêu trục? | lookup.product_info | 3 | 2532 | 1158 | 3 / 3 | 0 / 3 |
| 7 | Bộ điều khiển F54 có mấy trục? | lookup.product_info | 3 | 2606 | 1120 | 3 / 3 | 3 / 3 |
| 8 | Bộ điều khiển F86 có mấy trục? | lookup.product_info | 3 | 2630 | 1168 | 3 / 3 | 3 / 2 |
| 9 | Bộ điều khiển F10T có bao nhiêu trục? | lookup.product_info | 3 | 2727 | 1270 | 3 / 3 | 3 / 3 |
| 10 | F54 điều khiển được bao nhiêu trục? | lookup.product_info | 3 | 2580 | 1256 | 3 / 3 | 3 / 3 |
| 11 | F86 điều khiển được mấy trục? | lookup.product_info | 3 | 2690 | 1255 | 3 / 3 | 0 / 0 |
| 12 | F10T điều khiển được mấy trục? | lookup.product_info | 3 | 2506 | 1172 | 3 / 3 | 0 / 1 |
| 13 | Model F54 hỗ trợ mấy trục? | lookup.product_info | 3 | 2580 | 1147 | 3 / 3 | 3 / 3 |
| 14 | Model F86 hỗ trợ bao nhiêu trục? | lookup.product_info | 3 | 2995 | 1281 | 3 / 3 | 1 / 2 |
| 15 | Model F10T có bao nhiêu trục? | lookup.product_info | 3 | 2595 | 1231 | 3 / 3 | 3 / 3 |
| 16 | F54 hỗ trợ được mấy trục ạ? | lookup.product_info | 3 | 2700 | 1183 | 3 / 3 | 3 / 3 |
| 17 | F86 có bao nhiêu trục ạ? | lookup.product_info | 3 | 2783 | 1328 | 3 / 3 | 3 / 3 |
| 18 | f10t mấy trục? | lookup.product_info | 3 | 2896 | 1186 | 3 / 3 | 3 / 2 |
| 19 | F54 có mấy trục ạ? | lookup.product_info | 3 | 2612 | 1263 | 3 / 3 | 3 / 3 |
| 20 | F86 hỗ trợ được bao nhiêu trục? | lookup.product_info | 3 | 2528 | 1585 | 3 / 3 | 0 / 0 |
| 21 | F54 có bao nhiêu trục chính? | lookup.product_info | 0 | 2715 | 2485 | 3 / 3 | — |
| 22 | F86 hỗ trợ bao nhiêu trục PLC? | lookup.product_info | 0 | 2792 | 3062 | 3 / 3 | — |
| 23 | So sánh số trục của F54 và F86 | compare.product_models | 0 | 2704 | 2846 | 3 / 3 | — |
| 24 | F58 có mấy trục? | lookup.product_info | 0 | 2712 | 2330 | 3 / 3 | — |
| 25 | Nó có bao nhiêu trục? | lookup.product_info | 0 | 2881 | 3026 | 3 / 3 | — |
| 26 | F54 báo alarm servo trục X, xử lý thế nào? | troubleshoot.error | 0 | 2257 | 2190 | 3 / 3 | — |
| 27 | F86 có mấy trục và hỗ trợ EtherCAT không? | lookup.product_info | 0 | 3001 | 2984 | 3 / 3 | — |
| 28 | Cách cấu hình tham số trục thứ 4 của F86? | guide.configuration | 0 | 2599 | 2717 | 3 / 3 | — |
| 29 | Báo giá bộ điều khiển F54 giúp tôi | handoff.human | 0 | 1770 | 1672 | 3 / 3 | — |
| 30 | F86 và F10T khác nhau thế nào? | compare.product_models | 0 | 2676 | 2717 | 3 / 3 | — |
| 31 | F10T có bao nhiêu trục? | lookup.product_info | 3 | 4145 | 1179 | 3 / 3 | 3 / 3 |
| 32 | Cách cấu hình nó? | guide.configuration | 0 | 2856 | 2795 | 3 / 3 | — |
| 33 | Vậy còn Astro 10i thì sao? | guide.configuration | 0 | 4735 | 3627 | 3 / 3 | — |
| 34 | Nó khác gì nhau? | compare.product_models | 0 | 4038 | 3281 | 3 / 3 | — |
| 35 | Về bản EtherCAT thì 2 cái đó hỗ trợ khác gì nhau? | compare.product_models | 0 | 4309 | 3571 | 3 / 3 | — |
| 36 | F54 có mấy trục? | lookup.product_info | 3 | 2606 | 1535 | 3 / 3 | 3 / 3 |
| 37 | F86 có mấy trục? | lookup.product_info | 3 | 2996 | 1164 | 3 / 3 | 3 / 3 |
| 38 | So sánh số trục của hai mẫu trên | compare.product_models | 0 | 3475 | 4393 | 3 / 3 | — |
| 39 | F86 hỗ trợ những giao tiếp điều khiển nào? | lookup.product_info | 0 | 3265 | 3322 | 3 / 3 | — |
| 40 | Còn F54 thì sao? | lookup.product_info | 0 | 3047 | 3021 | 3 / 3 | — |
