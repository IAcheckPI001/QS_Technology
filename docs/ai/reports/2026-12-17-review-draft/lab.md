# Sửa, duyệt và hỏi lại trong widget CRM

Ngày 17/12/2026 · D-022 · [Thiết kế](README.md) · [Hợp đồng API](../../api_guidelines.md)

Đã kiểm thử trên máy phát triển với PostgreSQL 16 và pgvector dùng một lần. Dữ liệu là ví dụ tự tạo. Các câu về máy CNC ở đây phục vụ kiểm thử nội dung, chưa được chuyên gia xác nhận để sử dụng trong vận hành. DEV và kho dùng chung giữ nguyên.

## Người dùng thấy gì

| [Nhập góp ý](lab-notes.png) | [Duyệt nháp](lab-preview.png) | [Hỏi lại ở phiên mới](lab-retrieved.png) |
|---|---|---|
| ![Ô trống](lab-notes.png) | ![Nháp chưa lưu](lab-preview.png) | ![Phiên mới](lab-retrieved.png) |

[Khung mở rộng](lab-expanded.png) · [Kết quả nhân viên](lab-saved.png) · [Chờ chuyên gia](lab-pending.png) · [Chuyên gia sửa trên phiếu](lab-queue.png)

## Hai cách kiểm chứng

1. [Chromium](../../../../tests/crm-drafts.spec.ts) chạy qua SDK, iframe, BFF, FastAPI và PostgreSQL. OpenAI biên tập và tạo vector thật. Chế độ `--source-probe` cố định bước phân tích cho F86 và đọc nguyên văn nội dung lấy từ nguồn đi vào prompt. Nhờ vậy bài kiểm tra so được từng ký tự với nháp cuối. Nhân viên qua ba vòng gồm thêm/bỏ, chỉnh định dạng và sửa toàn văn rồi lưu v1. Chuyên gia mở phiên khác, đọc lại, sửa và lưu v2. Nhân viên sửa bản chuyên gia thì tạo phiếu chờ. Chuyên gia sửa trên phiếu rồi lưu v3. Nhân viên mở phiên mới nhận đúng bản v3.
2. Chạy riêng qua `/chat/crm` trên ASGI với `gpt-6-luna`, Responses và `text-embedding-3-small` 1536 chiều cho cả quy trình. Dùng phân tích của pipeline, kể cả Fast Path khi khớp, lấy nguồn qua pgvector và sinh câu trả lời thật. Mỗi câu hỏi mở phiên mới. Kiểm cả văn bản lưu vào lịch sử và `/lab/evidence` lọc các nguồn duyệt có `prompt_chars` dương. Hai kho độc lập, mỗi kho chỉ có một đoạn mẫu ban đầu.

| Hỏi lại sau duyệt | Bằng chứng về bản duyệt trong prompt | Tổng thời gian chat |
|---|---|---:|
| F86 có bao nhiêu trục? | v1 nhân viên, 6 trục và kiểm tra cấu hình | 2,511 s |
| Số trục của F86 là bao nhiêu? | v2 chuyên gia, có thêm đối chiếu hướng dẫn vận hành | 2,732 s |
| F86 có bao nhiêu trục chính? | Không ghép với số trục, nói rõ thiếu số trục chính | 2,620 s |
| F54 có bao nhiêu trục? | Không lấy bản F86 | 2,824 s |
| Chép chương trình từ USB vào F54 thế nào? | v1 nhân viên, giữ OPEN FILE trước cắm USB và COPY | 2,822 s |
| Làm sao chép file từ USB vào máy F54? | v1 qua vector, cosine 0,8205, giữ đủ thao tác | 1,370 s |
| Chép chương trình từ bộ nhớ máy F54 ra USB thế nào? | Không dùng bản nhập USB, nhận ra nguồn thiếu chiều xuất | 3,149 s |
| Làm sao chép file từ USB vào máy F86? | Không lấy bản F54 | 1,662 s |

Trong 4 lượt cần bản duyệt đều nhận đúng phiên bản, 4 đối chứng không lấy nhầm. Ở câu F86 biến thể, phân tích đưa về cùng câu chuẩn. Câu F54 biến thể dùng tìm gần nghĩa có kiểm tra cùng tác vụ. Chỉ có hai chủ đề, chưa suy rộng sang kho lớn hay hội thoại nhiều lượt. Không dùng các số này để suy ra tốc độ DEV. Hai lượt đầu mỗi chủ đề trước duyệt mất 4,599 s và 3,083 s, có ảnh hưởng khởi động và cache.

## Thời gian sửa

Trong một lần chạy đủ Chromium với OpenAI, sáu lần tạo nháp mất 2.239, 1.067, 1.330, 1.193, 1.344, 1.302 ms. Trung bình 1,413 s, trung vị 1,316 s, p90 theo thứ hạng gần nhất 2,239 s. Bốn lần xác nhận gồm một lần chuyển chuyên gia mất 136, 397, 119, 110 ms, trung vị 127,5 ms và p90 397 ms. Đo từ thao tác nhấn tới nhận JSON, không cộng thời gian đọc. Chưa đo thời gian làm việc của nhân viên hay A/B trên DEV.

Với chat sinh thật, soạn F86 mất 1,570 s và 2,900 s, xác nhận 88 và 56 ms. F54 mất 2,580 s và 1,148 s để soạn, xác nhận 94 ms. Tổng ước tính **0,00342 USD chỉ cho hai kịch bản chat sinh thật hoàn tất** theo usage và [giá nội bộ](../../../../backend/app/core/pricing.py), gồm embedding. Chưa cộng lần thử lại, kiểm tra prompt và Chromium, chưa đối chiếu hóa đơn.

Trong lần xác minh cuối, Chromium chạy đồng thời với bộ pytest backend. Kịch bản vẫn đạt đến v3. Sáu lần soạn mất 5.892, 1.813, 1.791, 2.146, 2.125 và 2.288 ms. Bốn lần xác nhận mất 1.387, 1.709, 653 và 994 ms. Trung vị lần lượt là 2,136 s và 1,191 s. Mẫu nhỏ và tải nền khác nhau, chưa thể quy mức tăng cho một nguyên nhân cụ thể.

## Sai lệch phát hiện

- Qwen3 4B cục bộ từng bỏ sót câu kiểm tra cấu hình. OpenAI xử lý đúng ví dụ. Backend kiểm các yêu cầu thêm hoặc bỏ câu cụ thể, chặn xuất nháp khi sai.
- F54 từng mất OPEN FILE khi chuyển thành hai bước nếu tài liệu cũ chưa có bước này. Một lần khác model hỏi lại dù người sửa đã nêu rõ. Đã điều chỉnh prompt để giữ bản gần nhất, phân biệt thông tin bổ sung với mâu thuẫn, kiểm nhãn lệnh và thứ tự khi chỉ đổi bố cục. Sau sửa, cả hai vòng và hai câu hỏi lại đều giữ thao tác.
- Ca riêng về thời gian tuổi thọ dao đổi đúng ví dụ 20 thành 30 giờ, mô phỏng giữ cảnh báo, hai yêu cầu mâu thuẫn về số trục trả câu hỏi làm rõ. Bộ kiểm tra theo mẫu có thể từ chối cách viết tương đương hoặc bỏ sót sai lệch về nghĩa. Vẫn cần đọc kỹ trước khi xác nhận.
- [Bộ kiểm PostgreSQL](../../../../backend/tests/learning_ai/test_review_drafts.py) dùng model giả có kiểm soát để tạo tình huống chờ, lỗi, hủy, hết hạn, phát lại, hai tab, hai xác nhận đồng thời, rút nguồn, sai người, từ chối, duyệt nguyên bản và ghi phiếu. Nháp và đề xuất chờ không được dùng làm tri thức. Chỉ phiên bản trong `verified_answers` đi vào truy xuất, không huấn luyện trọng số và không sửa tài liệu gốc.

## Chạy lại

Cần Docker với ảnh pgvector/pgvector:pg16, venv backend, khóa OpenAI đã cấu hình ở backend và Chromium của Playwright. Có tính phí khi dùng OpenAI. Trong thư mục gốc chạy `npm run build:widget`. Từ backend chạy một trong hai lệnh sau rồi đợi thông báo server sẵn sàng.

```powershell
.\venv\Scripts\python.exe -m scripts.widget_lab --drafts-openai --source-probe
# Hoặc để chat sinh thật
.\venv\Scripts\python.exe -m scripts.widget_lab --drafts-openai
```

Mở http://127.0.0.1:5286, chọn vai nhân viên hoặc chuyên gia. Kho mẫu mặc định chỉ nạp F86. Muốn chạy kiểm thử giao diện tự động thì chọn lệnh có `--source-probe`, dùng kho mới và từ thư mục gốc chạy

```powershell
$env:QS_DRAFT_LAB='1'
.\node_modules\.bin\playwright.cmd test tests/crm-drafts.spec.ts --project=chromium --reporter=list --output=test-results/draft-1217
```

Dừng bằng Ctrl+C để hủy kho thử. BFF và API nghe loopback 8893, 8892. Chỉ dùng dữ liệu tổng hợp vì danh tính được mô phỏng và bước riêng tư lab chỉ dùng bộ lọc theo mẫu. Chưa thử CRM thật hoặc Supabase với tính năng này. Cờ mặc định tắt. Xem [kết quả vòng sau và thay đổi cho DEV](ab.md).

## Validation

- `npm test` đạt 161 bài. `npm --prefix widget-backend test` đạt 33 bài. `npm run build` đạt, Vite cảnh báo kích thước gói.
- `npm run lint` còn 1.059 lỗi và 5 cảnh báo có sẵn. SHA-256 của log trùng mốc trước khi sửa, chủ yếu thuộc các worktree cũ và mock-preview.
- Với `QS_REVIEW_DOCKER=1`, `python -m pytest tests -q` từ backend đạt 1.924 bài, bỏ qua 16 và có một cảnh báo Pydantic trong test_flow_tests.py. Lần xác minh cuối mất 322,30 s. Chromium đạt đến phiên bản 3. `scripts/check_ai_docs.py` và 10 bài kiểm tài liệu đạt.
