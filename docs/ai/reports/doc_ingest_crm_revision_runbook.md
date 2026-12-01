# Đồng bộ và chuyển bản tài liệu CRM

Nguồn là `GET https://erp.qstcnc.com/api/v1/public/company-docs/website-tree`. Mỗi upload được nhận diện bằng `id`.
`doc_id` giữ liên kết qua các bản. `version`, `?v=`, mã file cũ và `root_id` không tham gia quyết định có upload mới.
URL đã ký chỉ dùng lúc tải. Nhật ký và snapshot không lưu chữ ký.

1. `crm-plan` ánh xạ "Bộ điều khiển" (`build`) và "Catalogue & Hồ sơ" (`run_only`) theo `crm.yaml`.
   Catalogue chấp nhận cả tên cũ và `QS Product Catalogue`. Nếu nhiều ứng viên cùng `doc_id` và CRM không chỉ rõ duy nhất
   một bản hiện hành, plan báo `anomaly`. Nếu sổ có id nhưng thiếu PDF cục bộ, plan báo `missing_pdf`.
2. `crm-fetch` kiểm id hiện hành lần nữa, xác minh PDF và ghi SHA-256. Sổ giữ bản trước trong `history`.
   Bản `build` có `manifest.yaml` cùng thư mục PDF. Sửa quyết định dành riêng cho bản đó ở snapshot này trước khi xử lý.
3. `crm-process` kiểm SHA-256, profile, manifest, code xử lý, và phiên bản thư viện. Run có `crm-processing.json`
   cùng dấu cấu hình và đủ đầu ra được tái sử dụng. Tài liệu `run_only` chuẩn hóa PDF để xem/đối chiếu.
   Bản `build` dùng `ingest-manifest.yaml` và revision `crm-<id>` cho export và đường dẫn ảnh.
4. PDF khác hash được parse toàn bộ. Báo cáo ghép chunk theo mục, nội dung, loại và vai trò. Phần thiếu ảnh đối chứng
   hoặc ghép mơ hồ đưa vào diện cần duyệt. Báo cáo `presentation_candidate` vẫn cần duyệt.
   Quyết định cũ chỉ chép khi nội dung và bằng chứng khớp. Bản ghi làm giàu có thể giữ theo nội dung và mục.
   Lệnh `crm-status` in vị trí báo cáo. Có thể dùng `compare-runs` để đối chiếu hai run đã tạo trước khi có sổ mới.
   Với sổ cũ chưa gắn run, dùng `crm-process --only <doc_id> --baseline <run-goc>` để chọn run gốc cùng tài liệu.

Chạy từ `backend/` bằng `venv` chính. Dùng lệnh một lượt để kiểm tra hoặc thêm `--watch` để chạy định kỳ.
Chế độ `--watch` và quyền tải/dựng `--prepare` đều cần bật rõ ràng. Tệp khóa cạnh sổ nguồn ngăn hai tiến trình
cùng ghi trên máy làm việc. Mỗi run có một bộ báo cáo duyệt cục bộ.

```powershell
.\venv\Scripts\python.exe -m app.modules.doc_ingest.cli crm-refresh --prepare --only qs-catalogue
.\venv\Scripts\python.exe -m app.modules.doc_ingest.cli crm-refresh --watch --interval-min 60
```

### Duyệt và chuyển bản phục vụ chat

Các cổng 2b/2c hiện hành tiếp tục quyết định `approved`. Bản đã build cần dùng ảnh đã publish theo revision.
Với tài liệu kỹ thuật có export CRM, `crm_revision.py --stage` ghi bản riêng ở `is_active=false` và tái sử dụng vector
nếu đúng `embed_text`, model và số chiều. Khi export đã duyệt được nạp, `crm_revision.py --activate` kiểm id hiện hành
trên CRM, trạng thái duyệt, embedding và revision đang active. Sau đó đổi active trong một giao dịch. Dùng
`--rollback` với revision cũ đã duyệt khi cần chuyển lại. Các lệnh này cần chủ động chạy trên DB đích.
`crm-process` tạo bản nháp từ PDF đã tải qua luồng mới. Những file cũ còn đọc được từ sổ nguồn và tiếp tục
xử lý bằng lệnh `run` hiện có. Sau khi người duyệt bổ sung nhãn ranh giới và verdict, chạy `build` với
`--manifest <thu-muc-PDF>/ingest-manifest.yaml --labels <nhan>` trước khi nạp lại bản đã duyệt.

```powershell
.\venv\Scripts\python.exe -m app.modules.doc_ingest.cli publish-assets --run-dir <run> --apply
.\venv\Scripts\python.exe scripts\crm_revision.py --stage <run>/build/doc_chunks_v2.jsonl
.\venv\Scripts\python.exe scripts\crm_revision.py --activate --doc-id <doc_id> --doc-version <crm-id> --expected-active <ban-cu>
```

Thay `<crm-id>` bằng giá trị đầy đủ `crm-<id>`. Với tài liệu chưa có bản active, bỏ `--expected-active`. Báo cáo duyệt
chỉ xuất trên máy chạy CLI. Đồng bộ catalogue `run_only` tiếp tục dùng quy trình biên soạn `curated-build` để tạo chunk.
