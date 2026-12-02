# Thử ảnh tài liệu trong Quản lý luồng

> **Lịch sử (2026-12-02):** lớp ảnh thử ở chat (bộ chọn `rules`/`reviewed`/`hybrid`/`hybrid_natural`,
> endpoint ảnh thử, cờ `FLOW_TEST_DOCUMENT_IMAGES`/`FLOW_TEST_VISUAL_*`) đã gỡ khỏi code. Lý do: bộ
> chọn regex không tổng quát (5/15 trên câu mới, [figure_chunk_pilot_f54.md](figure_chunk_pilot_f54.md)).
> Phần doc-ingest (`visual-build`, cắt ảnh phím) và dữ liệu duyệt 767 mục giữ nguyên. Các lệnh cấu
> hình chat bên dưới không còn chạy được.

## Tạo gói tài liệu

Từ thư mục backend, chạy với venv ingest. Lặp lại cho mỗi cặp run và PDF nguồn.

```powershell
..\.venv-ingest\Scripts\python.exe -m app.modules.doc_ingest.cli visual-build `
  --run-dir ..\data\ingest_runs\f54-operation-en\crm-1.6-a `
  --pdf '<PDF nguồn của run>' --out ..\data\crm_sync\flow-visual
```

Lệnh dùng SHA-256 từ run để đối chiếu PDF, yêu cầu manifest public, đọc chunk đã build và dùng lại trình render crop. Gói mỗi tài liệu gồm `visual.json`, ảnh theo SHA-256 và `visual-review.json` ghi nhóm ảnh, lý do và mục mơ hồ. Case icon bảng phím dùng dòng đã chuẩn hóa hoặc khôi phục lưới từ vector khi các đường phân hàng và chữ mô tả cùng khớp. Scan thiếu biên lưới hoặc chữ để lại trong báo cáo. Gói thử được lưu ngoài Git.

## Chạy Quản lý luồng

Từ thư mục backend, cấu hình tiến trình thử với thông tin kết nối của môi trường dev. Trên Windows, psycopg async cần SelectorEventLoop.

```powershell
$env:FLOW_TEST_ENABLED = 'true'
$env:FLOW_TEST_DOCUMENT_IMAGES = 'vision'
$env:FLOW_TEST_VISUAL_CORPUS = (Resolve-Path ..\data\crm_sync\flow-visual).Path
.\venv\Scripts\python.exe -c "import asyncio, selectors, uvicorn; s=uvicorn.Server(uvicorn.Config('app.main:app', host='127.0.0.1', port=8017)); asyncio.run(s.serve(), loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))"
```

Từ gốc repo, chạy Vite cho bản thử cục bộ. Fixture chỉ dành cho đăng nhập Workspace khi môi trường dev chưa có B1.

```powershell
$env:VITE_WORKSPACE_API_URL = 'http://127.0.0.1:8017'
$env:VITE_WORKSPACE_FIXTURES = 'auth'
npm run dev -- --host 127.0.0.1 --port 5177 --strictPort
```

Vào `/flows`. Nếu backend giới hạn CORS, thêm origin `http://127.0.0.1:5177` vào cấu hình của tiến trình thử.

`display` dùng nhãn đã kiểm cùng caption và hiện ảnh nguồn. `vision` cho Website gửi tối đa hai crop cần đọc trong cùng lời gọi sinh. CRM dùng caption và nhãn nhận diện qua `product_docs_ask` và có thể hiện ảnh. `off` là mặc định. Dữ liệu gói thử bổ sung hẹp theo chủ đề và đúng model, chỉ cho principal của Quản lý luồng. Kho tra cứu thông thường vẫn góp nguồn chữ. Ảnh được cung cấp qua endpoint dev theo SHA-256. Nhật ký lượt chỉ lưu tham chiếu ảnh, hai kênh chính tiếp tục đi qua cấu hình tra cứu hiện hành.

| Câu thử | Kết quả mong đợi |
|---|---|
| Cho xem mặt trước, sau của F54 | Có hai ảnh đúng góc nhìn, trích nguồn manual. Không gửi pixel cho model. |
| F54 cần khoét lỗ lắp bao nhiêu? | Dùng ảnh bản vẽ kích thước. Chỉ khẳng định kích thước khoét nếu hình chỉ rõ. |
| Cho xem hình đấu nguồn CN1 của F86 | Hiện sơ đồ đúng cổng. |
| F86 đấu nguồn vào CN1 như thế nào? | Website ở chế độ vision có một crop. Nhãn trên ảnh chỉ giúp định vị, giữ đúng nguồn và điều kiện. |
| Phím COORD của Astro 10iV dùng để làm gì? | Trả lời từ dòng COORD, chỉ hiện icon cùng dòng. |
| Các phím chọn chiều trục của Astro 10iV trông thế nào? | Hiện crop của nhóm phím, gồm 12 icon nằm trong một ô. |
| Đấu nguồn vào CN10 của F86 như thế nào? | Sơ đồ CN1 không thuộc nguồn ảnh của câu này. |

Trong trace, `retrieval.visual_test` ghi số ứng viên và ảnh được chọn. `answer.visual_test` ghi số crop gửi và số không đọc được. Dùng `sources` để kiểm ảnh sau khi câu trả lời trích [S#]. Đo độ đúng, trích dẫn, token và thời gian theo từng nhóm câu trước khi xem xét tải dữ liệu lên Storage hay đưa vào chỉ mục chính.


## Kiểm chứng ngày 2026-12-01

Gói thử ban đầu gồm 79 bản ghi có ảnh từ ba run. Astro 10iV có 43 icon hoặc nhóm phím được gắn với dòng. Website thử mặt trước và sau F54, phím COORD và nhóm chọn chiều trục chỉ hiển thị ảnh. Website gửi một crop cho mỗi câu hỏi về bản vẽ kích thước F54 và sơ đồ CN1 F86. Câu hỏi về CN10 F86 không dùng ảnh CN1. CRM thử hiện hai góc nhìn F54 qua product_docs_ask. Các URL ảnh được kiểm bằng HTTP 200.

Ở lượt đầu về kích thước khoét F54, model đọc 90 thành 96 trong phần diễn giải khoảng lỗ. Sau khi siết chỉ thị, lượt thử lại xác nhận tài liệu chưa ghi kích thước khoét và dẫn hình. Các giá trị kỹ thuật đọc trực tiếp từ crop vẫn cần đối chiếu trước khi mở luồng thật. Kết quả SSE ở thư mục local `data/crm_sync/flow-visual/`.


## Mở rộng kho thử ngày 2026-12-01

Đối chiếu cây CRM công khai với sổ nguồn. Có 10 manual được chọn theo cấu hình một ngôn ngữ cho mỗi cặp model và loại tài liệu. Ba bản dịch song song nằm ngoài tập này gồm F54 lắp đặt tiếng Việt, F86 lắp đặt tiếng Việt và F86 vận hành tiếng Việt. Các PDF đang chọn đều giữ nguyên id CRM.

| Tài liệu bổ sung | Run làm nguồn | Mục có ảnh |
|---|---|---:|
| Astro 6AH vận hành | crm-1.6-b | 60 |
| Astro 6AVE lắp đặt | crm-1.2-a | 15 |
| Astro 6AVE vận hành | crm-1.6-a | 59 |
| F10T lắp đặt | crm-1.2-a | 6 |
| F10T vận hành | crm-1.2-a | 20 |
| F54 lắp đặt | crm-1.4-a | 5 |
| F86 vận hành | crm-1.6-a | 21 |

Tổng kho thử sau khi bổ sung là 265 mục có ảnh, thuộc 10 manual và 6 model hoặc biến thể. Gói mới dùng SHA-256 đối chiếu PDF gốc, kiểm mỗi liên kết trở về chunk trong run và chỉ chép JSON cùng PNG vào kho ảnh thử. Tập chunk đã build và chỉ mục đang phục vụ chat được giữ nguyên.

Bổ sung nhận diện tiêu đề sơ đồ tiếng Việt và các dạng caption OCR bị rụng ký tự đã gặp ở manual F10T. Sơ đồ còn thiếu nhãn xác nhận có thể được hiện khi có heading và một crop xác định. Luật chọn thử kiểm thêm trục, mức tín hiệu và NPN/PNP khi câu hỏi nói rõ. Lượt một ý giữ chỉ dẫn xem ảnh từ câu gốc khi bộ chuẩn hóa lược mất chỉ dẫn đó. Trang 14 F10T lưu CN16, CN17 và CN18 làm nhãn của cùng crop. Ảnh không đủ căn cứ nằm trong báo cáo duyệt từng tài liệu.

Kiểm PNG mẫu từng tài liệu mới trả HTTP 200 qua cổng 5173 và cổng dev 8017. Hội thoại thử vẫn chỉ dùng principal Quản lý luồng.

Lượt Website sau khi nạp lại đã kiểm 7/7 manual mới qua cổng 5173. Sáu lượt hiển thị ảnh gửi 0 crop. Lượt đọc sơ đồ trục X cổng CN10 của Astro 6AVE gửi một crop từ trang PDF 15. Một số câu trả lời vẫn có diễn giải hoặc Markdown thừa dù ảnh nguồn hiển thị đúng. Kết quả chi tiết lưu ở `data/crm_sync/flow-visual/controller-smoke-20261201-170202/`.

Lượt CRM hỏi mặt sau Astro 6AVE cũng hoàn tất qua cổng 5173. Có một ảnh nguồn tải được từ manual vận hành, 0 crop gửi model. Caption gốc của ảnh gọi thiết bị là ASTRO 6AV, trong khi nguồn CRM xếp tài liệu vào 6AVE. Đây là điểm cần đối chiếu khi duyệt khả năng áp dụng cho biến thể.


## Phép thử A/B/C ngày 2026-12-02

Chọn cấu hình qua biến môi trường của tiến trình dev. Chế độ hiển thị và vision dùng cùng bộ chọn.

| Cấu hình | Giá trị của biến `FLOW_TEST_VISUAL_SELECTOR` | Kho ảnh trong `FLOW_TEST_VISUAL_CORPUS` |
|---|---|---|
| A | `rules` (mặc định) | Gói `visual-build` ban đầu, 265 mục |
| B | `reviewed` | Gói riêng sau duyệt, 190 mục |
| C | `hybrid` | Cùng gói với B, thêm `visual-vectors.json` |

Từ thư mục `backend`, dựng gói riêng từ `ket-qua.json` và `evidence.json` của đợt duyệt 265 mục.
Khi có `--vectors`, lệnh gọi OpenAI để tính embedding mô tả ảnh trước khi chạy. Backend xác nhận
model embedding, SHA-256 của manifest, tập khóa ảnh và kích thước vector khi nạp kho C.

~~~powershell
.\venv\Scripts\python.exe -m scripts.build_flow_visual_reviewed --original ..\data\crm_sync\flow-visual --audit ..\data\crm_sync\flow-visual-audit-265 --output ..\data\crm_sync\flow-visual-reviewed-20261202-v2 --vectors
.\venv\Scripts\python.exe -m scripts.eval_flow_visual --original ..\data\crm_sync\flow-visual --reviewed ..\data\crm_sync\flow-visual-reviewed-20261202-v2 --audit ..\data\crm_sync\flow-visual-audit-265 --cache ..\data\crm_sync\flow-visual-reviewed-20261202-v2\eval-embeddings.json --output ..\data\crm_sync\flow-visual-reviewed-20261202-v2\eval-results.json
$env:FLOW_TEST_ENABLED = 'true'
$env:FLOW_TEST_DOCUMENT_IMAGES = 'vision'
$env:FLOW_TEST_VISUAL_SELECTOR = 'hybrid'
$env:FLOW_TEST_VISUAL_CORPUS = (Resolve-Path ..\data\crm_sync\flow-visual-reviewed-20261202-v2).Path
~~~

Dùng thư mục đích mới khi dựng lại. Với C, `ExecutionStage` dùng vector của cùng câu hỏi từ
`Retriever.search` trong lượt đang xử lý. Trường hợp chưa có vector dùng luật và metadata như B.
Khi trả lời, Website vẫn có tối đa hai crop. CRM trả caption và ảnh nguồn. Cờ chỉ có tác dụng với
lượt `origin=test` và principal `workspace_flow_test`.

### Số đo bộ chọn trên 60 câu

Dùng cùng tập câu và model đã xác định cho A/B/C. “Đúng” yêu cầu đúng mục ảnh và cách dùng, hoặc
đúng quyết định bỏ qua. Top 1 và Top 3 đo trong 48 câu có ảnh mong đợi, trước bước chọn cuối.
p95 đo riêng bộ chọn trên máy dev, lấy 12 lần lặp mỗi câu và dùng trung vị từng câu.

| Chỉ số | A | B | C |
|---|---:|---:|---:|
| Đúng ảnh và cách dùng hoặc bỏ qua đúng | 22/60 | 48/60 | 55/60 |
| Thiếu nhãn hoặc hỏi theo chức năng | 1/15 | 3/15 | 10/15 |
| Trùng nhãn hoặc cùng chủ đề | 2/15 | 15/15 | 15/15 |
| Các ca cần kiểm điều kiện kỹ thuật | 5/15 | 15/15 | 15/15 |
| Các ca bảo toàn hành vi | 14/15 | 15/15 | 15/15 |
| Top 1 / Top 3 | 21/28 | 36/36 | 44/44 |
| Có ảnh ngoài đáp án được chọn | 20 | 0 | 0 |
| Có crop ngoài đáp án được đánh dấu vision | 1 | 0 | 0 |
| p95 bước chọn ảnh | 1,489 ms | 0,723 ms | 3,087 ms |

C bỏ qua 5 câu thuộc nhóm thiếu nhãn. Gồm mở trang theo dõi, làm mát, băng tải quay ngược, chèn dấu cách và
xóa đối tượng. Lượt diễn đạt mở trang theo dõi tìm được ảnh đúng ở hạng đầu nhưng điểm quá sát ảnh
khác. Luật chỉ cho phép dùng độ gần nghĩa để tìm thêm ứng viên ảnh phím đã duyệt. Ảnh kỹ thuật cần
chủ đề và điều kiện đã xác minh. Bộ câu gồm 20 cách diễn đạt dành riêng để so kết quả (A 7/20, B 16/20,
C 18/20). Kết quả đã dùng để rà bản thử, cần tập câu độc lập nếu đánh giá tổng quát hóa.

### Kiểm trên endpoint Quản lý luồng

Chạy 6 lượt theo mỗi nhánh (5 Website, 1 CRM), cùng một lượt Website `display` cho C.
Kết quả kiểm HTTP, ảnh, tham chiếu nguồn và số crop là A 3/6, B 5/6, C 6/6, C `display` 1/1.

- Astro 6AH hỏi tạm ngừng chạy dao: C trả đúng Feed Hold, ảnh mục 118 tại `[S1]`, 0 crop. A và B không chọn ảnh.
- F86 CN1: cả ba nhánh chọn mục 244. C ở `vision` gửi 1 crop và nêu FG, 0 V, 24 V đúng theo hình.
  C ở `display` vẫn hiện đúng ảnh và gửi 0 crop.
- F10T đầu ra mức cao: A hiện mục 205, đây là sơ đồ đầu vào. B và C trả thiếu sơ đồ đầu ra mức cao và gửi 0 crop.
- CRM mặt sau F54: cả ba nhánh hiển thị mục 228. C trả ảnh với `[S1]`, 0 crop.
- Trace ở C có `embedding_reused=true` trong cả sáu lượt.
  Thời gian đầu-cuối của các lượt có LLM còn dao động, số đo bộ chọn không dùng làm cam kết độ trễ đầu-cuối.

Dữ liệu từng câu, SSE và nguồn ảnh được lưu ở `data/crm_sync/flow-visual-reviewed-20261202-v2/`.
Đối chiếu SHA-256 của `build/chunks.jsonl` cả 10 run vẫn khớp với đợt duyệt. 75 mục bị loại hoặc tạm
giữ nằm ngoài kho B/C. `FLOW_TEST_VISUAL_SELECTOR` vẫn mặc định `rules`. Chưa mở C cho luồng chat
chính. Chưa đánh giá khả năng xác định tự động độ đầy đủ của nguồn chữ cho mọi câu cần vision.


## Thu hồi và bổ sung ảnh sau rà toàn bộ manual

Ngày 2026-12-02, rà 735 trang của 10 manual theo run và SHA-256. Dùng 24 tờ ảnh có lớp vùng
đã phủ, bảng và vùng gợi ý. Mở riêng 11 trang có vùng cần cắt và kiểm lại 18 crop mới.

Thu hồi 32 PNG theo mục nguồn, 26 tệp khác nhau theo hash. Kho C mở rộng dùng 22 mục thu hồi và
15 crop mới, cộng vào 190 mục của C. Giữ 10 mục thu hồi và 3 crop HOME ngoài gói chạy vì hai
manual CRM gắn 6AVE ghi ASTRO 6AV. Tính vector mới cho 37 mô tả, dữ liệu C cũ được giữ nguyên.

So cùng selector ở mức bộ chọn đạt 63/105 cho C, 100/105 cho C mở rộng. Hai gói đều đạt 55/60 ở
bộ hồi quy. Lượt thật trên backend dev riêng đạt 2/9 và 9/9. Hai lượt C mở rộng ở chế độ display
cùng tải đúng ảnh và gửi 0 crop. CRM hiện sơ đồ lắp đặt F54 với nguồn. F86 Y/CN11, HOME PNP
và F10T CN1 gửi một crop mỗi lượt khi cần đọc. Một lượt HOME NPN còn sinh dấu chỗ giữ ảnh
trong câu trả lời. Năm ca thiếu nhãn của bộ cũ vẫn bỏ ảnh.

Báo cáo, sổ trang, mô tả, crop và trace lưu trong `data/crm_sync/flow-visual-recovery-20261202/`.
Để kiểm tiếp ở môi trường dev có thể trỏ `FLOW_TEST_VISUAL_CORPUS` vào thư mục
`corpus-expanded` của đợt này và chọn `hybrid`. Backend mặc định và chat chính giữ cấu hình cũ.

## Rà lại 13 mục ảnh tạm giữ và ghi nhận ASTRO 6AV

Ngày 2026-12-02, đối chiếu hai bìa PDF gắn mã `6AVE` trên CRM. Sổ rà ghi
`model_pdf=ASTRO 6AV` cho 158 mục (19 lắp đặt, 139 vận hành), cùng mã CRM, run,
trang và hash nguồn. Mục 320 có mâu thuẫn trong PDF, tiếp tục giữ cùng 025,
417, 570 và 682. Hai manual này chưa vào kho thử mới.

- Astro 6AH: cắt sạch 9 phím ở trang PDF 12 và 14. Ảnh phím chỉ hiển thị.
- F54: 627/629 dùng chung ảnh có màn hình, phím mềm và ghi chú ở trang PDF 64.
  Mục 632 đi với màn hình bật/tắt NC CUT ở trang 67. Câu hỏi tiếp tục từ điểm
  dừng dùng trang 66 (mục 631), có phím CONTINUE. Các ảnh F54 chỉ hiển thị.
- F10T: 449 ghi Driver C/CN15 (trang PDF 19), 448 ghi Driver B/CN14 (trang 18).
  Bộ chọn `reviewed` và `hybrid` lấy hai nguồn khi yêu cầu rõ cả hai trục hoặc
  hai cổng. Yêu cầu đơn chỉ lấy nhánh tương ứng. Trục/cổng xung đột chặn cặp này.

Kho `corpus-adjusted` ở `data/crm_sync/flow-visual-holds-20261202/` có 239 mục
(14 ảnh kết xuất, 2 mục thay ảnh). Kiểm lại 60 hash nguồn và 243 hash kho gốc.
Sổ rà, tờ ảnh, kết quả bộ chọn và trace HTTP nằm cùng thư mục. Trong Quản lý
luồng, dùng `FLOW_TEST_VISUAL_CORPUS` trỏ vào kho và `FLOW_TEST_VISUAL_SELECTOR=hybrid`.

Bộ chọn đạt 22/22 câu mới (C mở rộng 6/22). Bộ 105 câu trước đạt 97/105 với
nguyên nhãn cũ. Ba khác biệt là câu xin ảnh Driver B hoặc C từng kỳ vọng rỗng.
Sau khi đối chiếu ba câu theo nguồn ảnh mới, cả hai kho đạt 100/105 theo kỳ
vọng của từng phiên bản. Chín lượt Website thật qua backend dev riêng đạt về
ảnh, tải PNG và số crop. Ca ghép trục C/CN14 gửi 0 crop, phần chữ vẫn trích hai
mục lắp đặt có cách ghi khác nhau và báo thiếu sơ đồ xác nhận.

## Thử kho ảnh ASTRO 6AV đã duyệt

Ngày 2026-12-02, rà lại 158 vùng từ hai PDF ghi ASTRO 6AV, trong đó 19 mục
lắp đặt và 139 mục vận hành. Chọn 109 mục hiển thị, 9 mục đủ căn cứ gửi crop
có điều kiện, giữ lại 40 mục. Cắt sạch 11 ảnh phím và tách mục 252 thành hai
vùng CN5 và CN6. Từ 118 mục được duyệt tạo 119 mục tra cứu. Kho thử mới có
358 mục, cộng trên mốc 239 mục.

| Nhóm giữ lại | Số mục | Căn cứ |
|---|---:|---|
| Driver X/Y/Z/A/B/C | 12 | Lắp đặt ghi CN10–CN15, vận hành ghi CN11–CN16. |
| Biến tần | 7 | Hai manual khác cổng và sơ đồ analog khác chân DAC. |
| Tay quay MPG | 9 | Hai manual gán khác chân chọn trục ở CN2. Ảnh vi sai 6 trục còn lệch caption EMG. |
| Đầu vào bộ điều khiển | 4 | Hai nhóm mức cao/mức thấp có caption sai hoặc khác CX.4/CX.5 ở CN9. |
| I/O Link và đầu vào bo I/O Link | 4 | CN4/CN3 ở phía điều khiển và lặp X320–X327 giữa hai nhóm đầu vào trên bo. |
| ZERO một trục | 1 | Màn hình về 0 trong khi bước 2 ghi chia hai tọa độ. |
| Màn hình kèm bước đăng nhập | 3 | Giữ nguyên ba ảnh trong hồ sơ. Các bước giao diện độc lập dùng ảnh trang khác. |

Các manifest chỉ đăng ký model `6AV`, giữ định danh và hash PDF nguồn.
Khóa chunk của mục ảnh mới để trống vì các chunk cũ mang mã 6AVE. Nguồn
gắn tới trang và tọa độ PDF. Các mục giữ lại nằm trong sổ rà bên ngoài gói.
Kiểm trước và sau khớp 60 hash nguồn cùng 255 hash kho 239 mục.

Bộ chọn đạt 49/49 câu mới (mốc 17/49), giữ 100/105 bộ trước. Backend dev
riêng kiểm 11 lượt Website và 1 lượt CRM đạt về ảnh, tải PNG và số crop.
Website gửi đúng một crop cho sơ đồ cấp nguồn, cảm biến 4 dây PNP và đầu ra
mức thấp CN5 khi câu hỏi yêu cầu đọc nhãn. Chế độ display hiện sơ đồ PNP
và gửi 0 crop. CRM hiển thị mặt trước với [S1] và gửi 0 crop. Câu hỏi
Astro 6A hỏi lại phiên bản. Các ca 6AVE, trục X/CN11 còn vướng và CN5/Y50
giữ ngoài nguồn ảnh. Hai ca kỹ thuật vẫn trả lời chữ rằng thiếu căn cứ.

Sổ 158 mục, danh sách ảnh, vector và trace nằm tại
`data/crm_sync/flow-visual-6av-20261202/`. Kho `corpus-6av` dùng được với
`FLOW_TEST_VISUAL_SELECTOR=hybrid` và `FLOW_TEST_DOCUMENT_IMAGES=vision` hoặc
`display` trên Quản lý luồng. Cấu hình mặc định và chat chính giữ nguyên.

## Thử quy tắc cắt ảnh phím tự động

Quy tắc đọc hai cột của bảng phím theo tọa độ. Với PDF có đối tượng ảnh,
lấy vùng bao phím nằm trọn trong ô và giữ nguyên kích thước khi render.
Với PDF raster có đường kẻ rõ, lấy biên hàng và cột từ ảnh render, dùng OCR
để đối chiếu mô tả cùng hàng. Các phím cùng hàng chỉ tách khi có vùng riêng
và nhãn phân biệt. Nếu nhãn mơ hồ, giữ một ảnh nhóm và mô tả nguồn.

| Mẫu | Ảnh phím riêng | Ảnh nhóm | Bằng chứng |
|---|---:|---:|---|
| Astro 6AV | 46 | 3 | 11/11 mục đã cắt tay khớp đúng nhãn/phím, vùng cắt chặt hơn. |
| Astro 6AH | 45 | 4 | Khôi phục bốn mô tả bị ghép cột bằng OCR vùng bên phải. |
| Astro 10iV | 44 | 3 | Giữ nhóm chọn hướng trục khi ghép theo từng nút chưa đủ căn cứ. |
| PDF bảng scan | 21 | 0 | Hai trang bảng 6AV được chuyển sang PDF chỉ có ảnh, chạy Docling OCR và đường dựng gói sau build. |

Gói ảnh phím xuất ở `data/crm_sync/key-crop-trial/`. Sổ
`geometry-results.json` đối chiếu 11 vùng đã duyệt với vùng tự động và
60 hash tệp nguồn. Cấu hình thử dùng `corpus-native-v2` hoặc `corpus-scan-v2` với
`FLOW_TEST_VISUAL_SELECTOR=hybrid`. Chế độ `vision` vẫn giữ 0 crop cho các
ảnh phím. Kho scan dùng định danh trang của PDF thử. Tên model 6AV được áp
cho kho thử theo nhãn PDF đã xác nhận, còn manifest CRM lưu riêng để truy vết.

Website đạt 10/10 lượt gọi thật gồm 7 ca manual, 2 ca raster và 1 ca chặn
6AVE. CRM đạt 1/1 lượt với Page Down 6AH. Tất cả lượt có ảnh trích [S1],
tải PNG và gửi 0 crop ở chế độ `vision`. Phím Reset bản raster đã giữ cả viền
nền nhạt sau khi tách ngưỡng phát hiện đường kẻ khỏi ngưỡng phát hiện nét phím.
Ảnh bảng scan thiếu lưới hoặc trang xoay chưa được xác nhận qua lượt thật.
Một số nút có ảnh rõ nhưng nhãn OCR thiếu, ví dụ COORD ở 10iV. Gói ghi
mô tả cùng hàng khi không có nhãn.

## Đối chiếu 788 vùng ảnh và bổ sung kho thử

Ngày 2026-12-02, đối chiếu theo tài liệu, run, trang PDF, SHA-256 và tọa độ.
Ảnh phím đã cắt lại và ảnh nhóm có đủ vùng con được đối chiếu về vùng
nguồn để tránh nạp trùng.

| Quyết định trên 788 vùng nguồn | Số vùng |
|---|---:|
| Đã có trong kho 371 mục bằng SHA-256 hoặc phần tử nguồn | 185 |
| Đã có bản cắt thay thế hoặc nhóm ảnh đã tách | 105 |
| Nạp thêm để hiển thị | 379 |
| Nạp thêm cho Website vision có điều kiện | 17 |
| Giữ lại trong sổ đối chiếu để xác minh | 87 |
| Giữ quyết định loại của đợt rà ban đầu | 15 |

Trong 87 mục giữ lại có 44 mục từ các bước rà trước và 43 mục phát hiện
khi mở rộng kho. Trong 43 mục mới có 4 ảnh MPG ghi nhãn dừng khẩn không
khớp, 3 ảnh ZERO có ghi chú mâu thuẫn, 10 sơ đồ I/O lặp mã tín hiệu giữa
các cổng, 15 ảnh còn phần đăng nhập trong vùng cắt, 2 ảnh biến tần chưa đủ
căn cứ xác định biến thể, và 9 ảnh chung SHA-256 với vùng 6AV đang có mâu thuẫn.
Sổ giữ nguyên đường dẫn và SHA-256 nguồn. Các mục giữ và loại nằm ngoài
catalogue thử.

Mục 709 của F86 có caption PNP nhưng vùng đã tách chứa sơ đồ NPN.
Từ trang PDF 16 (trang in 14), cắt lại riêng Figure 2-9. Vùng mới
cho thấy YELLOW/RED nối 24V, GREEN là X56, BLACK là X57. Sổ giữ cả SHA-256
và tọa độ cũ, mới. Các ảnh tách riêng theo trang khi chưa xác nhận được
chunk lá dùng nguồn PDF và section đã rà, không dùng nhãn chunk cha.

Kho `corpus-audit-788-v2` gồm 10 manual với 767 mục, tương ứng 714 PNG
duy nhất theo SHA-256. Có 667 mục chỉ hiển thị và 100 mục có thể được đọc
theo điều kiện của selector. Chế độ CRM dùng ảnh để hiển thị và trả lời
dựa trên caption, nhãn và nguồn văn bản.

| Kiểm tra | Kết quả |
|---|---|
| 15 ca chọn ảnh và chặn nhầm | Kho 371 đạt 5/15, kho 767 đạt 15/15 |
| 174 ca hồi quy của các đợt trước | Giống kho 371 về tập ảnh, cách dùng và số crop |
| Tra theo mã mục của 379 ảnh hiển thị mới | 379/379, không gửi crop |
| Endpoint Quản lý luồng, Website ở `vision` | 11/11 đúng ảnh và số crop, gồm 4 lượt gửi một crop và 4 lượt chặn ảnh |
| Endpoint Quản lý luồng, CRM ở `vision` | 1/1. Màn hình System F54 tải được, trích [S1], gửi 0 crop |
| Endpoint Quản lý luồng, Website ở `display` | 1/1. Sơ đồ PNP F86 vẫn tải được, trích [S1], gửi 0 crop |

Các lượt thật dùng backend thử riêng. Phép thử 379 mục kiểm xác định vị
bằng mã mục, còn khả năng truy vấn bằng câu hỏi tự nhiên được đo qua
nhóm 15 ca. Đợt này xác nhận lại 60 SHA-256 của tệp nguồn và 444 SHA-256
của kho mốc. Không ghi lại chunk đang lưu, không đẩy ảnh lên Storage và
không thay cấu hình chat chính.

Các tệp `review-788.csv`, `replay-results.json`, kết quả SSE và kho nằm
trong `data/crm_sync/flow-visual-reconcile-788/`. Để dùng kho đã nạp cho
một tiến trình Quản lý luồng dev, đặt `FLOW_TEST_ENABLED=true`,
`FLOW_TEST_VISUAL_SELECTOR=hybrid`, `FLOW_TEST_DOCUMENT_IMAGES=vision`
hoặc `display`, và trỏ `FLOW_TEST_VISUAL_CORPUS` đến thư mục
`corpus-audit-788-v2` trong thư mục kết quả.

## Kiểm thử câu hỏi tự nhiên trên kho 767 mục

Ngày 2026-12-02, bộ chính có 75 câu Website và 13 lượt CRM dùng lại
câu trong bộ chính. Thêm 10 lượt Website đối chứng cho lỗi đáng chú ý.
Các lượt dùng endpoint Quản lý luồng trên backend riêng, một phiên mới
mỗi lượt. Kho giữ nguyên 767 mục từ 10 tài liệu. Website dùng Luna
`low` ở phân tích và sinh, prompt sinh `v1`, ảnh `vision`, selector
`hybrid`. CRM dùng tool tài liệu, tắt tool truy vấn dữ liệu nghiệp vụ.

Mỗi câu ghim model, trang PDF và một ảnh hoặc nhóm ảnh đạt được. Ca có
hai yêu cầu cần đủ cả hai ảnh. Chỉ tính ảnh kho thử có URL trong SSE và
tải được PNG đúng SHA-256. “Đạt” gồm đúng tập ảnh và đúng số ảnh gửi LLM.
Bộ gồm mẫu chủ đích và ca chặn. Các tỷ lệ mô tả bộ này.

| Nhóm Website | Lượt | Đạt | Bỏ sót, không hiện ảnh | Hiện nhầm và mất ảnh đúng | Đúng ảnh, gửi LLM dư |
|---|---:|---:|---:|---:|---:|
| Ngoại hình, bản vẽ, vị trí cổng | 14 | 6 | 5 | 1 | 2 |
| Đấu nối | 19 | 6 | 12 | 0 | 1 |
| Phím vật lý | 12 | 4 | 6 | 2 | 0 |
| Màn hình và thao tác | 20 | 6 | 14 | 0 | 0 |
| Ca cần giữ ngoài | 10 | 10 | 0 | 0 | 0 |
| **Tổng** | **75** | **32** | **37** | **3** | **3** |

Website tìm được ảnh đúng trong **25/65 câu có ảnh phù hợp**, gồm 22
ca đạt trọn vẹn và 3 ca gửi crop dù chỉ hỏi xem ảnh. CRM đạt **10/13**.
Ba câu CRM bỏ sót là sơ đồ vị trí cổng trên F86 (H06), ảnh Feed Hold
Astro 6AH (K02) và màn hình ZERO ALL F10T (S10). Mười lượt Website cần
chặn đều giữ ảnh ngoài câu trả lời, gồm sai cổng, sai phiên bản và câu
chưa đủ dữ kiện chọn biến thể. Hai ca chặn CRM đều đạt.

### Ảnh chọn nhầm

| Ca | Ảnh cần dùng | Ảnh thực tế | Dấu hiệu trong lượt thử |
|---|---|---|---|
| K08 / Astro 6AV, nút tạm dừng chạy dao | Feed Hold, PDF tr. 15, `key-p015-r038` | Cycle Start, `key-p015-r037` | Câu trả lời nhận diện đúng ảnh là Cycle Start. Gõ lại nguyên câu trong P01 vẫn ra ảnh này. Hỏi tên Feed Hold trực tiếp ở P02 lại bỏ sót. |
| K03 / Astro 6AH, phím qua trang kế tiếp | Page Down, PDF tr. 12, `key-p012-r012-k2` | Shift ↑, `key-p012-r009` | Câu trả lời nêu Page Down nhưng vẫn trích ảnh Shift. P03 gọi trực tiếp Page Down thì chọn đúng. |
| H09 / F10T, bản vẽ tổng quan trong hướng dẫn lắp đặt | Installation Guide PDF tr. 5, `f10t-installation-vi:p005:e002` | Operation Guide PDF tr. 9, `f10t-operation-vi:p009:e004` | Chọn bản vẽ vận hành dù ứng viên có cả hai. Câu trả lời gán nhầm tài liệu. P09 nêu rõ trang 5 và tài liệu lắp đặt vẫn sai. |

H02, H05 và E15 chọn đúng ảnh nhưng gửi mỗi lượt một crop cho LLM, trong
khi câu chỉ xin bản vẽ hoặc hình. E15 dùng “Gửi hình” vẫn đưa crop vào
LLM. P06 đổi sang “Cho xem hình” vẫn hiện sơ đồ nguồn F54 và gửi 0 crop.
Với H02, hình kích thước lắp của F54 chỉ có giá trị đối chiếu. Câu trả lời
đã nêu nguồn chưa xác nhận kích thước lỗ khoét mặt tủ.

### Ảnh bị bỏ sót và bước phát sinh

- **34/37 lượt Website không hiện ảnh có 0 ứng viên.** Ví dụ ở 6AH,
  “đầu dò chiều dài dao loại PNP bốn dây” bỏ sót mục 171. Ở F86, câu hỏi
  trực tiếp ký hiệu của dây xanh lá và dây đen bỏ sót mục 709. Các câu đối
  chứng P05 và P04 khôi phục đúng hai ảnh. Diagnostic của 10iV cũng bị
  bỏ sót ở S02 và truy ra đúng ảnh khi hỏi theo cách “mở trang Diagnostic”
  ở P07. Nhiều mục ảnh màn hình có cụm truy vấn theo mã mục hoặc trang PDF.
  Với mục có `query_terms`, điều kiện khớp cụm chạy trước điểm embedding.
- **H08 dừng ở định tuyến.** Câu hỏi hình hộp đóng gói F10T đi vào
  `handoff.human` do cách hỏi có ngữ cảnh giao hàng. Selector không chạy.
  Kho có ảnh hộp đóng gói 431.
- **S20 có 8 ứng viên nhưng chọn 0 ảnh.** Cụm “sơ đồ cây menu” kích hoạt
  nhóm đấu nối. Mục cây menu F10T 436 có trong kho, nhưng cụm gán cho ảnh
  yêu cầu sát nhau hơn. Tám ứng viên ở bộ chọn riêng là hình đấu nối,
  không phải sơ đồ phần mềm.
- **S19 có một ảnh được chọn vào retrieval, nhưng câu trả lời dùng
  nguồn chữ và SSE không có ảnh thử.** Ảnh đúng là mục 775, phần tìm đối
  tượng trên Ladder của F86, PDF tr. 79. Trace hiện tại chỉ đếm ảnh đã
  chọn, nên chưa gán được định danh chính xác của hit không xuất hiện.

Tách bước selector và chạy thẳng với model cùng câu gốc cho **32/75**
ca đạt. Độ lệch từng ca giữa thử riêng và endpoint xác nhận rằng cách
chuẩn hóa câu hỏi và chọn nguồn ở bước sinh cũng cần được quan sát.
Mười lượt đối chứng Website có **7 đạt, 2 chọn nhầm và 1 bỏ sót**.
Mọi ảnh thực tế được đưa ra đều tải được, khớp SHA-256 và được trích
dẫn. Bộ này kiểm đầu ra ảnh và số crop, không chấm toàn bộ nội dung chuyên môn.

Các tệp kết quả nằm ở `data/crm_sync/flow-visual-reconcile-788/natural-eval/`.
`ket-qua-tung-cau.csv` ghi kỳ vọng, ảnh hiện, ảnh sai hoặc thiếu, bước
dừng và tên SSE của cả 88 lượt bộ chính. `probes/ket-qua-tung-cau.csv`
ghi 10 lượt đối chứng. Sổ chi tiết loại một phương án chấm nhầm là hình
trình quản lý tệp trong S12 sau khi kiểm PNG. Phương án đó không xuất
hiện trong các lượt đã chạy nên số liệu giữ nguyên.

Đã kiểm lại 60 SHA-256 nguồn và 840 SHA-256 tệp trong kho. Lượt thử đi
qua route có `origin=test`. Kho, chunk đang lưu, code và cấu hình chat
chính giữ nguyên.

## Thử bộ chọn hybrid_natural

`FLOW_TEST_VISUAL_SELECTOR=hybrid_natural` dùng lại kho 767 mục và vector
của `hybrid`. Bộ chọn đối chiếu chức năng phím, loại tài liệu và các
điều kiện sơ đồ từ lời hỏi gốc. Tách Feed Hold, Cycle Start, Page Down
và Shift. Mặc định ảnh thử vẫn tắt.

Lượt chạy lại trên backend Quản lý luồng riêng đạt 70/75 câu Website,
12/13 câu CRM và 10/10 lượt Website đối chứng. Ba lỗi chọn nhầm ban đầu
(K08, K03, H09) đều qua. Website còn H07 hiện ảnh sai, E16/S08/S09 thiếu
ảnh, và H08 lỗi endpoint. CRM còn thiếu ảnh cặp driver B/C ở E10.
Dữ liệu kho và chunk giữ nguyên. Kết quả ở
`data/crm_sync/flow-visual-reconcile-788/natural-fix-eval/`.
