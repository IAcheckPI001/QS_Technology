# So sánh bước Analysis trên kênh Website ngày 14/12/2026

**Giữ Luna low cho hội thoại nối tiếp.** Luna none phân tích nhanh hơn 539 ms trung bình nhưng đánh mất chủ đề ở cả 3 lần đổi sản phẩm tại W03. GPT-4.1-mini cũng chọn sai ý định ở W03, có chi phí cao hơn và không nhanh hơn Luna low ở riêng bước Analysis.

## Phương pháp

- 45 lượt thành công trong 9 phiên mới, mỗi cấu hình 3 phiên. Trong từng phiên, gửi cùng chuỗi 5 câu với đúng session, không cung cấp lại tên sản phẩm hay diễn giải câu ngắn. Lịch sử nạp 0, 2, 4, 6, 8 message. Dùng lịch sử do chính cấu hình đó sinh, vì vậy ngữ cảnh văn bản sau lượt đầu có thể khác nhau.
- Dùng ASGI `/workspace/flow-tests/website`, Supabase `origin=test` và OpenAI thật. Chỉ thay `website_test_analysis` trong tiến trình đo. Cả ba dùng Responses API, cùng Analysis v2, cùng luật và pipeline retrieval. Compose được xác nhận qua trace 45/45 là `gpt-6-luna` low, prompt baseline. Cấu hình retrieval giữ nguyên, kết quả tìm kiếm thay đổi theo câu viết lại và ý định.
- A là Luna low, B là Luna none, C là GPT-4.1-mini không đặt effort. Xoay thứ tự A/B theo AB, BA, AB. Ban đầu thử GPT-4.1-nano nhưng ba lần mở phiên gặp lỗi Analysis ở W01. Một phép kiểm riêng nhận HTTP 404 `model_not_found`. Loại ba lượt lỗi và phép kiểm khỏi bảng. Chạy bù ba phiên mini ở tiến trình riêng, một phần trùng thời gian với A/B. Không kiểm soát cache nhà cung cấp hoặc tải mạng. Mẫu nhỏ, có 5 câu khác nhau.
- Đếm thời gian từ POST tới delta đầu, tới SSE done và tới khi ASGI hoàn tất. Không gồm Chrome và BFF. Sau từng lượt, kiểm tra history đúng phiên, câu hỏi, trạng thái completed và nội dung trùng SSE. Tính tiền Analysis từ usage span theo bảng giá dự án, tổng lượt từ history có cả Compose và embedding. Không có đối soát hóa đơn. Không dùng lại kết quả cũ.

## Chuẩn chấm đặt theo mạch hội thoại

| Ca | Câu người dùng | Đối tượng cần truy xuất | Ý định và chủ đề |
|---|---|---|---|
| W01 | f10t có bao nhiêu trục | F10T | lookup.product_info, số trục |
| W02 | cách cấu hình nó | F10T | guide.configuration, cấu hình chung |
| W03 | vậy còn astro 10i thì sao | 10iV | guide.configuration, tiếp tục cấu hình của W02 |
| W04 | nó khác gì nhau | F10T và 10iV | compare.product_models, so sánh hai bộ điều khiển |
| W05 | về bản ethercat thì 2 cái đó hỗ trợ khác gì nhau | F10T và 10iV | compare.product_models, giữ điều kiện EtherCAT |

Đạt khi chọn đúng tập sản phẩm, giữ chủ đề, định tuyến retrieve và đúng intent. Đánh giá qua câu viết lại, trace, mục tiêu retrieval và tên tài liệu. Không dùng câu trả lời của một model làm đáp án chuẩn cho model khác. W02 có thể được hiểu hẹp hơn là cấu hình trục, ở đây dùng cách hiểu chung theo phiên thử gốc. Không chấm tính đúng kỹ thuật của mọi thông số trong câu trả lời.

| Tiêu chí | A | B | C |
|---|---:|---:|---:|
| Có gọi retrieve | 15/15 | 15/15 | 15/15 |
| Đúng tập sản phẩm | 15/15 | 15/15 | 14/15 |
| Đúng intent và định tuyến đầy đủ | 15/15 | 12/15 | 12/15 |
| Đúng trên các lượt nối tiếp W02–W05 | 12/12 | 9/12 | 9/12 |
| Phiên đúng trọn 5 lượt | 3/3 | 0/3 | 0/3 |

A lấy `10iv-operation-en` ở W03 cả 3 vòng. B viết lại thành câu hỏi tính năng chung và lấy `qs_product_catalogue` cả 3 lần. C còn nhắc cấu hình ở hai câu viết lại nhưng gán `lookup.product_info`. Vòng 3 của C còn tạo hai truy vấn và đưa cả F10T cũ vào. Tên tài liệu lưu cho truy vấn đầu của C đều là catalogue. W04 và W05 cả ba cấu hình đều phục hồi đúng hai sản phẩm và W05 giữ EtherCAT.

## Độ trễ và phí

| Chỉ số | A | B | C |
|---|---:|---:|---:|
| Analysis TB / trung vị / tối đa (ms) | 2111 / 2020 / 3449 | 1572 / 1452 / 2232 | 2228 / 2172 / 3474 |
| Analysis TB từng vòng (ms) | 2258 / 1836 / 2238 | 1569 / 1679 / 1466 | 2205 / 2028 / 2450 |
| Retrieval TB, gồm embedding (ms) | 857 | 830 | 793 |
| Compose TB (ms) | 1500 | 1442 | 1415 |
| Delta đầu TB / trung vị (ms) | 4010 / 3516 | 3417 / 3395 | 3875 / 3795 |
| Done TB / trung vị (ms) | 5235 / 5057 | 4427 / 4330 | 4984 / 5114 |
| Kết thúc stream TB (ms) | 5548 | 4706 | 5244 |
| Token Analysis vào / cache / ra | 69362 / 64820 / 2755 | 69026 / 56078 / 1580 | 68713 / 24832 / 1595 |
| Token reasoning Analysis | 1159 | 0 | 0 |
| Tỷ lệ cache Analysis | 93,5% | 81,2% | 36,1% |
| USD Analysis / 15 lượt | 0,00247990 | 0,00264558 | 0,02258760 |
| USD toàn luồng / 15 lượt | 0,005427 | 0,005709 | 0,026179 |
| USD Analysis giả định cùng cache 80% | 0,0033196 | 0,0027227 | 0,0135461 |

Tổng 45 lượt là 0,037315 USD, trong đó Analysis 0,02771308 USD. Mô phỏng 80% giữ nguyên token vào/ra thực đo và áp giá 80% token vào có cache. Đây là phép tính độ nhạy, không phải lần chạy bổ sung. B nhanh hơn A khoảng 25,5% ở Analysis, nhưng chênh lệch thời gian tới done còn chịu ảnh hưởng của cache, nội dung, số ảnh và tài liệu lấy về. Không dùng mức chênh toàn lượt để dự đoán riêng tác động của đổi effort.

## Chi tiết lần chạy

Mã ghép vòng, cấu hình và vị trí câu. Thời gian tính bằng ms. Cột token và phí Analysis chỉ tính riêng bước phân tích. Phí lượt đã gồm Analysis.

| Ca | Analysis | Retrieval | Compose | Delta đầu | Done | Đóng | Vào / cache / ra | USD Analysis | USD lượt | Chấm |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|
| 1A1 | 3449 | 1242 | 1456 | 6820 | 7089 | 7352 | 4327 / 4324 / 133 | 0.00011004 | 0.000283 | Đạt |
| 1A2 | 1468 | 922 | 1596 | 3327 | 5510 | 5766 | 4403 / 4305 / 123 | 0.00011435 | 0.000345 | Đạt |
| 1A3 | 1940 | 740 | 1420 | 3438 | 4764 | 5188 | 4616 / 4305 / 203 | 0.00017565 | 0.000391 | Đạt |
| 1A4 | 1897 | 1428 | 1910 | 4817 | 6337 | 7293 | 4839 / 4305 / 185 | 0.00018895 | 0.000390 | Đạt |
| 1A5 | 2537 | 905 | 2149 | 5292 | 7181 | 7446 | 5015 / 4305 / 256 | 0.00024205 | 0.000526 | Đạt |
| 2A1 | 1508 | 665 | 635 | 2905 | 3146 | 3409 | 4327 / 4324 / 124 | 0.00010554 | 0.000144 | Đạt |
| 2A2 | 1573 | 709 | 1329 | 3262 | 4375 | 4639 | 4402 / 4399 / 133 | 0.00011079 | 0.000315 | Đạt |
| 2A3 | 2020 | 766 | 1636 | 3665 | 5202 | 5454 | 4549 / 4305 / 193 | 0.00016395 | 0.000381 | Đạt |
| 2A4 | 1807 | 813 | 1239 | 3516 | 4368 | 4623 | 4786 / 4305 / 176 | 0.00017915 | 0.000371 | Đạt |
| 2A5 | 2274 | 783 | 2308 | 3828 | 5879 | 6123 | 4900 / 4305 / 251 | 0.00022805 | 0.000566 | Đạt |
| 3A1 | 2183 | 682 | 522 | 3478 | 3730 | 3975 | 4327 / 4324 / 129 | 0.00010804 | 0.000146 | Đạt |
| 3A2 | 1629 | 844 | 1685 | 3346 | 4898 | 5146 | 4402 / 4399 / 132 | 0.00011029 | 0.000228 | Đạt |
| 3A3 | 2096 | 661 | 1362 | 3505 | 4747 | 5001 | 4619 / 4305 / 170 | 0.00015945 | 0.000385 | Đạt |
| 3A4 | 2119 | 794 | 1616 | 3863 | 5057 | 5311 | 4836 / 4305 / 185 | 0.00018865 | 0.000410 | Đạt |
| 3A5 | 3163 | 901 | 1643 | 5085 | 6235 | 6490 | 5014 / 4305 / 362 | 0.00029495 | 0.000546 | Đạt |
| 1B1 | 1452 | 683 | 588 | 2844 | 3082 | 3332 | 4327 / 0 / 101 | 0.00048320 | 0.000654 | Đạt |
| 1B2 | 1288 | 719 | 1577 | 2855 | 4319 | 4570 | 4402 / 4305 / 94 | 0.00009975 | 0.000332 | Đạt |
| 1B3 | 1438 | 1009 | 1188 | 3395 | 4254 | 4655 | 4618 / 4305 / 99 | 0.00012385 | 0.000324 | Sai ý |
| 1B4 | 1664 | 1339 | 1551 | 4315 | 5530 | 5995 | 4754 / 4305 / 113 | 0.00014445 | 0.000343 | Đạt |
| 1B5 | 2003 | 1093 | 2434 | 4168 | 6295 | 6544 | 4936 / 4305 / 116 | 0.00016415 | 0.000479 | Đạt |
| 2B1 | 1576 | 657 | 460 | 2787 | 3054 | 3310 | 4327 / 0 / 101 | 0.00048320 | 0.000521 | Đạt |
| 2B2 | 2232 | 654 | 1501 | 3707 | 5105 | 5352 | 4402 / 4305 / 94 | 0.00009975 | 0.000220 | Đạt |
| 2B3 | 1808 | 853 | 1192 | 3607 | 4371 | 4625 | 4624 / 4305 / 99 | 0.00012445 | 0.000323 | Sai ý |
| 2B4 | 1444 | 810 | 2233 | 3019 | 5019 | 5290 | 4731 / 4305 / 107 | 0.00013915 | 0.000468 | Đạt |
| 2B5 | 1337 | 801 | 1309 | 3102 | 3962 | 4213 | 5057 / 4305 / 124 | 0.00018025 | 0.000454 | Đạt |
| 3B1 | 1552 | 745 | 486 | 2891 | 3134 | 3383 | 4327 / 4324 / 107 | 0.00009704 | 0.000135 | Đạt |
| 3B2 | 1221 | 698 | 1623 | 2797 | 4330 | 4580 | 4402 / 4399 / 94 | 0.00009129 | 0.000204 | Đạt |
| 3B3 | 1331 | 705 | 1531 | 3411 | 4051 | 4328 | 4608 / 4305 / 102 | 0.00012435 | 0.000379 | Sai ý |
| 3B4 | 1303 | 835 | 2427 | 4843 | 5097 | 5343 | 4730 / 4305 / 107 | 0.00013905 | 0.000455 | Đạt |
| 3B5 | 1925 | 845 | 1528 | 3519 | 4805 | 5065 | 4781 / 4305 / 122 | 0.00015165 | 0.000418 | Đạt |
| 1C1 | 3030 | 765 | 446 | 4669 | 4877 | 5131 | 4329 / 0 / 99 | 0.00189000 | 0.002063 | Đạt |
| 1C2 | 1538 | 678 | 1250 | 3158 | 4156 | 4416 | 4405 / 4096 / 91 | 0.00067880 | 0.000880 | Đạt |
| 1C3 | 2228 | 646 | 1052 | 3722 | 4418 | 4665 | 4546 / 0 / 101 | 0.00198000 | 0.002157 | Sai ý |
| 1C4 | 1988 | 787 | 2624 | 3733 | 5903 | 6161 | 4646 / 0 / 108 | 0.00203120 | 0.002375 | Đạt |
| 1C5 | 2240 | 835 | 2253 | 3826 | 5933 | 6210 | 4988 / 0 / 108 | 0.00216800 | 0.002515 | Đạt |
| 2C1 | 1912 | 674 | 559 | 3247 | 3485 | 3729 | 4329 / 3968 / 93 | 0.00069000 | 0.000861 | Đạt |
| 2C2 | 2172 | 730 | 1183 | 3795 | 4883 | 5150 | 4404 / 0 / 91 | 0.00190720 | 0.001990 | Đạt |
| 2C3 | 1642 | 721 | 1144 | 3091 | 3987 | 4238 | 4545 / 4224 / 97 | 0.00070600 | 0.000902 | Sai ý |
| 2C4 | 1906 | 895 | 2190 | 3542 | 5533 | 5839 | 4673 / 0 / 107 | 0.00204040 | 0.002337 | Đạt |
| 2C5 | 2508 | 813 | 1383 | 4032 | 5215 | 5469 | 5005 / 3968 / 111 | 0.00098920 | 0.001248 | Đạt |
| 3C1 | 1718 | 989 | 631 | 3435 | 3678 | 3927 | 4329 / 4096 / 98 | 0.00065960 | 0.000832 | Đạt |
| 3C2 | 2575 | 725 | 1047 | 4030 | 5114 | 5374 | 4404 / 0 / 91 | 0.00190720 | 0.002109 | Đạt |
| 3C3 | 3474 | 999 | 1074 | 5380 | 6051 | 6307 | 4548 / 0 / 182 | 0.00211040 | 0.002483 | Sai ý và thừa F10T |
| 3C4 | 2313 | 754 | 2563 | 4618 | 6145 | 6397 | 4645 / 0 / 104 | 0.00202440 | 0.002316 | Đạt |
| 3C5 | 2169 | 885 | 1821 | 3846 | 5389 | 5649 | 4917 / 4480 / 114 | 0.00080520 | 0.001111 | Đạt |

## Khuyến nghị

Giữ low cho câu rút gọn, câu đổi sản phẩm và câu cần kế thừa chủ đề. Nếu thử dùng none cho câu tự đủ nghĩa, ưu tiên kiểm thêm W01 và các biến thể có cả mã sản phẩm và yêu cầu cụ thể. Không áp dụng quy tắc chỉ dựa trên việc câu có mã sản phẩm vì W03 cũng nêu tên sản phẩm. Chưa thử định tuyến kết hợp hoặc thay đổi cấu hình phục vụ thật.
