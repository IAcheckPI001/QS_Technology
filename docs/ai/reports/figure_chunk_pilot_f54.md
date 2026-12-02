# Thử chunk `figure` cho ảnh F54 (2026-12-02)

Mục tiêu: kiểm hướng "ảnh là nguồn tìm kiếm được" thay cho bộ chọn regex của Quản lý luồng.
Thử offline, không đổi schema, DB, gói ảnh hay run. Script: `backend/scripts/pilot_figure_chunks.py`.
Dữ liệu: `data/figure_pilot/f54/`.

## Cách làm

1. **Mô tả ảnh:** 121 ảnh đã duyệt của `f54-operation-en` (105) và `f54-installation-en` (16), lấy từ
   kho `corpus-audit-788-v2`. `gpt-6-luna` (Responses, effort `low`) đọc từng ảnh kèm caption, mục và
   trang, trả JSON: mô tả vi/en, loại, mã nhìn thấy, biến thể, 5 câu hỏi mẫu. 121/121 đạt ở lần đầu.
   Chi phí chưa ghi lại.
2. **Chunk `figure`:** văn bản cùng dạng `embed_text` của builder (model · tài liệu · mục, caption, mô
   tả, mã, biến thể, câu hỏi mẫu), embedding `text-embedding-3-small`. Embedding thêm 146 chunk văn
   bản (không phải cha, public) của hai run để xem ảnh có bị chunk văn bản lấn không.
3. **Xếp hạng:** cosine thuần, lọc model F54. Biến thể `--constraints`: câu hỏi nêu NPN/PNP, mức
   cao/thấp, CNx hoặc số dây thì loại ảnh có mô tả ghi giá trị khác (luật chung, không theo thao tác).

Kiểm mắt toàn bộ 121 mô tả: bám ảnh và caption, không thấy thông số bịa. Mã cổng, màu dây, biến thể
NPN/PNP và mức cao/thấp được đọc đúng ở các sơ đồ đã đối chiếu.

## Kết quả

Chỉ đo bước tìm ảnh, chưa qua analysis và bước sinh. "Đúng" = mọi nhóm ảnh yêu cầu nằm trong top-k
với k = số nhóm.

| Bộ câu | Cách chọn | Đúng top-k | Có trong top-3 | Câu chặn |
|---|---|---:|---:|---|
| 13 câu F54 của bộ 75 (đã dùng để chỉnh luật `hybrid_natural`) | `hybrid_natural`, lượt thật | 13/13 | — | 4/4 |
| | figure, cosine | 7/13 | 11/13 | chưa có cơ chế chặn |
| | figure, cosine + ràng buộc | 8/13 | 12/13 | chưa có cơ chế chặn |
| 15 câu mới, viết trước khi sinh mô tả, chưa dùng để chỉnh gì | `hybrid_natural`, offline | 5/15 | 5/15 | 3/3 |
| | figure, cosine (+ ràng buộc: như nhau) | 9/15 | 10/15 | chưa có cơ chế chặn |

- Trên câu chưa thấy, `hybrid_natural` không sinh ứng viên ở 9/15 câu (Q01 "nhìn bên ngoài", Q04
  "cấp nguồn 24V", Q06 biến tần, Q07 MPG, Q09 home…). Đúng lỗi 34/37 của lần đo trước: cách hỏi lệch
  regex là mất ảnh. Chặn 3/3 vì gần như không chọn gì.
- Chunk `figure` tìm được phần lớn các câu này ở hạng 1. Câu ảnh xếp trên chunk văn bản: hạng trộn gần
  bằng hạng chỉ ảnh.
- Ràng buộc chung sửa E13 (NPN 4 dây trước đó ra PNP) và E12 lên top-3.

## Điểm yếu thấy được

| Ca | Hạng | Nguyên nhân |
|---|---:|---|
| Q09 công tắc home | 11 | Mô tả ảnh 597 đúng nhưng điểm thấp (0,49); câu "về gốc" khớp kém |
| Q13 trang tham số | 10 | Màn hình System (648) điểm cao hơn trang PARAMETER |
| Q14 cảm biến đo dao | 12 | Ảnh quy trình đo (671) lấn sơ đồ đấu dây; câu không nêu biến thể nên lẽ ra phải hỏi lại |
| S16 chạy từ một dòng | 10 | Nhiều màn hình AUTO gần giống nhau |
| E11, E15 | 2 | Ảnh tổng quan chứa mọi cổng (568, p007:e002) xếp trên ảnh riêng của cổng |

- **Không tách được câu cần chặn bằng ngưỡng điểm.** Câu chặn có điểm cao nhất 0,51–0,68, trùng
  khoảng với câu đúng (0,49–0,76). Q17 "màn hình cảm ứng" ra ảnh mặt sau 0,66. Việc quyết định có
  hiện ảnh hay không phải đến từ analysis (ý định hình ảnh) và ràng buộc biến thể, không từ điểm.
- Ảnh tổng quan nhiều cổng cần bị giảm hạng khi câu hỏi nêu đúng một cổng.

## Đánh giá

Hướng chunk `figure` tổng quát hơn rõ rệt trên câu chưa thấy (9–10/15 so với 5/15) mà không thêm
regex. Chưa đủ để thay ngay: cần (1) ý định hình ảnh từ analysis để chặn câu không cần ảnh,
(2) ràng buộc biến thể đầy đủ hơn và hỏi lại khi thiếu biến thể, (3) giảm hạng ảnh tổng quan.
Bộ câu mới do agent viết, nhãn do agent gắn: cần QS xác nhận và bổ sung câu độc lập.

## Bước tiếp theo đề xuất

1. QS duyệt nhãn `data/figure_pilot/f54/cases-new.json`, thêm 20–30 câu thật.
2. Thử `visual_intent` (`none`/`show`/`read`) bằng một lần gọi analysis riêng trên hai bộ câu.
3. Thêm hạ hạng ảnh tổng quan và hỏi lại khi nhiều biến thể; đo lại.
4. Đạt ngưỡng do Toma chốt thì mới bàn schema chunk `figure` trong `doc_chunks_v2` (p2 contract).
