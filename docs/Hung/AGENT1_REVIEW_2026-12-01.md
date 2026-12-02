# Sửa theo review agent 1 — 01/12/2026

Đã sửa trên `hung/integrate-main-intake`; chưa commit/push/merge. Giữ các thay đổi trước đó. Backup riêng của đợt này tại workspace `lab02-binary-classification/tmp/agent1/backup`.

## Nguyên nhân và trước/sau

| Vấn đề | Nguyên nhân được xác nhận | Sau sửa |
|---|---|---|
| Mất dấu/ký tự | Đầu ra OCR đã mất chữ trước khi mapping/render. Bảng ký tự PP-OCRv6 small có 18.710 mục nhưng thiếu “ộ, ợ, ự, ế, ể, ỉ, ả, ẵ, ắ, ễ, ệ, ụ, ớ, ố” trong phép đo cục bộ; chọn lang=vi không đủ bảo đảm bộ ký tự | Ảnh dùng Tesseract LSTM `vie fast` có checksum cố định, không sửa dấu bằng LLM. PDF được xét theo từng trang, ưu tiên lớp chữ đạt kiểm tra kỹ thuật |
| PDF có chữ nhưng vẫn OCR | Ingest trước chỉ rasterize, bỏ lớp chữ. VN01 có lớp chữ đọc đúng khi so với ảnh gốc | Giữ lớp chữ gốc và kiểm sparse/encoding/mapping/hidden/incomplete/raster-region; trang không đạt chuyển OCR. Đây là bộ lọc kỹ thuật, không chứng minh mọi font mapping đều đúng |
| Bằng chứng chỉ có “>” | Validator cũ chỉ kiểm chuỗi có xuất hiện trong clause, nên dấu đơn vẫn qua; không có bằng chứng placeholder bị serializer xóa | Chặn quote thiếu nội dung chữ, yêu cầu placeholder kèm ngữ cảnh. UI chặn phòng thủ cả quote findings và observations rỗng. Không tạo nguồn thay thế |
| 8/8 chunk dễ hiểu nhầm | Thiếu thông tin acquisition/sent/reviewed/quality riêng | PageReading giữ nguồn/method/hash/số ký tự/tiêu đề/uncertain lines. Report phân biệt trang thu nhận, gửi đi và model tự báo đã xem; không coi là recall pháp lý |
| Một số vấn đề không xuất hiện | OCR lỗi; findings T01–T14 không bao hết drafting concerns; dựa hoàn toàn model bỏ sót | Bộ nhận xét theo nguồn định vị ô trống, vai trò người nhận, điều kiện thu hồi, thời hạn và dẫn chiếu; giữ điều kiện lựa chọn. Biến thể B→A hoặc X→Y được test để không báo nhầm bên nhận |
| Giải thích chung chung | Chỉ có template theo loại observation | Thêm template cụ thể dựa vào đoạn nguồn; số ngày báo trước lấy nguyên văn bằng code, có ảnh hưởng/câu hỏi và nguồn tra cứu đang chờ người duyệt |

Đã đối chiếu trang 4 render với text layer và OCR thô: câu yêu cầu Bên B đồng ý tồn tại đầy đủ trong ảnh/PDF; lỗi mất chữ xuất hiện tại OCR, không phải React/UTF-8 serialization. `page_readings.raw_text` giữ bản đọc chưa sửa và che PII cùng cách với clauses; hash tính lại trên bản che PII. Chunking chỉ thay khoảng trắng layout, kiểm toàn bộ ký tự khác khoảng trắng phải được giữ. Không silently truncate; vượt giới hạn đầu vào trả lỗi.

## File và luồng

- Thêm `contracts/{reading,source_text}.py`; mở rộng `ingest/extraction/review` additive, mặc định cho dữ liệu cũ. ConfirmedLoanInfo/hash tính toán giữ nguyên.
- Sửa `ingest/{pdf,service}.py`: đọc layer và render, quyết định theo chất lượng trang.
- Thêm `extraction/tesseract_vi.py`, sửa `local_ocr.py`, `service.py`: model tiếng Việt local, truy vết từng trang, giữ đường ảnh riêng. `requirements.txt`, `pyproject.toml`, `uv.lock` cập nhật dependency bằng uv.
- Thêm `clause_analysis/source_notes.py`, sửa `review.py`, `service.py`: nhận xét theo nguồn, chặn punctuation-only, tách điều kiện thu hồi, kiểm vai trò, nguồn lựa chọn; giữ `run` cũ và `run_detailed` cho pipeline.
- Sửa `aggregate/service.py`, thêm `output_guard/observations.py`, mở rộng contracts/report template: giữ partial, kiểm nguồn lần cuối và diễn đạt cụ thể. Thêm `knowledge/review_sources.yaml` qua loader/model; trạng thái luôn `approve_pending_human`, không bật verified, không thêm trần luật.
- Sửa ReportScreen/i18n, sinh OpenAPI/types: không render quote rỗng, hiện coverage theo trang, ảnh hưởng, câu hỏi và nguồn tra cứu tách khỏi căn cứ đã duyệt.
- Thêm `test_source_reading.py`, `test_source_notes.py`, test UI quote rỗng. Không xóa file. Các điểm contracts/pipeline/report thuộc giao diện phối hợp với Lộc cần Lộc review trước merge theo phân công.

Luồng vẫn ingest → extraction → classify → confirm → rule_engine + clause_analysis → aggregate → explain/output_guard → Report. Thiếu tiền/ngày không chặn phân tích các điều khoản đọc được; không suy tiền/ngày từ placeholder, không gộp nhánh vay vật/vay tiền.

## Các ứng viên cụ thể

PDF gốc đi qua lớp chữ đủ 6 trang; nhận ra tiêu đề Điều 1–10. Nội dung 3.1, 3.2, 4.1.5, 8.2.3 có trong clauses và đầu vào phân tích, không bị mất vì chunking. Điều 9 có tiêu đề ở trang 5 và nội dung tiếp trang 6; giữ cả hai trang. Không gộp hai điều kiện thu hồi ở 4.1.4/4.1.5.

| Điểm | Kết quả và giới hạn |
|---|---|
| 3.2: người nhận tiền | PDF trả nhận xét theo định nghĩa Bên B là bên vay và tài khoản Bên B, kèm nhánh vay vật. Bản ảnh có thể vẫn không nhận chắc vai trò; không bịa khi chưa chắc |
| 3.1: NĐ 102/2017 | Giữ dẫn chiếu và nguồn tra cứu chính thức Điều 56–57 NĐ 99/2022. Chưa có ngày ký/đăng ký, không kết luận vô hiệu |
| 4.1.5: dùng sai mục đích | Tách khỏi 4.1.4; hỏi mục đích đã chốt chưa, nhắc nhở/khắc phục thế nào; mục 1.2 trống được giữ riêng. Có nguồn Điều 467, đang chờ người có chuyên môn duyệt |
| 8.2.3 | Giữ ô trống thời hạn và nhận xét “bên vi phạm” chưa phân biệt vai trò; không đặt số ngày giả |
| 4.1.4 | Giải thích điều kiện cần sự đồng ý, không biến thành quyền tự ý thu hồi |
| 5.1.3 | Giải thích báo trước bằng văn bản 05 ngày và lãi đến lúc trả theo thông báo; không tự kết luận miễn phí/bất lợi |
| Điều 9 | Giữ chi phí tranh chấp/luật sư có điều kiện, không đưa vào cashflow vay thông thường |

Nguồn chính thức đã kiểm tra: [BLDS Điều 467, bản Công báo](https://congbao.chinhphu.vn/tai-ve-van-ban-so-91-2015-qh13-18397-12968?format=pdf) quy định điều kiện nhắc nhở khi sử dụng trái mục đích; [NĐ 99/2022, Điều 56–57](https://congbao.chinhphu.vn/tai-ve-van-ban-so-99-2022-nd-cp-38274-42494?format=pdf) nêu hiệu lực chung 15/01/2023 có ngoại lệ, thay thế NĐ 102/2017 và chuyển tiếp. Đây là dữ liệu tra cứu chờ duyệt, chưa xác minh toàn bộ sửa đổi/hiệu lực cho mọi thời điểm hoặc kết luận áp dụng cho VN01.

## Kiểm thử

- Regression backend: 316 tests (kết quả cuối xem nhật ký), gồm đọc layer lỗi/đúng, ảnh riêng, mixed sources, bảo toàn ký tự khi chunking, placeholder/dấu “>”, biến thể vai trò, phủ định đồng ý, hai điều kiện thu hồi riêng, phí bắt buộc không là chi phí có điều kiện, luồng cũ.
- Frontend: 35 tests passed; build TypeScript/Vite đạt. Mock kiểm render/guard, không chứng minh LLM hiểu đúng.
- Ruff và format đạt; import-linter 5/5 contracts kept trong môi trường PYTHONUTF8=1. Hai cảnh báo serializer enum ở test deductions cũ còn tồn tại, không có failure từ chúng.
- API thật qua FastAPI TestClient + phiên tạm riêng: PDF VN01, 6 ảnh VN01 (model fast cuối), clean, deduction đều đi hết các route tới Report. Gemini native thật, không fixture/replay; chưa kiểm chuyển Groq hoặc browser/proxy Vite tự động. [Bằng chứng](../../evaluation/results/agent1_review_2026-12-01.json).
- VN01 lãi vẫn null; tất cả quote nhận xét trong lượt kiểm có chữ, là substring của đúng trang/clause; scope cần xác minh, báo cáo partial. Số lượng nhận xét tăng không phải tiêu chí nghiệm thu. Nhiều ô thông tin cá nhân còn trống có thể làm báo cáo dài; chưa nhóm chúng thành UI khác.
- Hai mẫu số liệu: clean thực nhận 10 triệu/tổng trả 10,3 triệu; deduction thực nhận code suy 8 triệu sau khi xác nhận phí 2 triệu/tổng trả 10,3 triệu. Hash và Report cache kiểm trùng.

Các phép thử trung gian **không đạt** được giữ dấu vết: model `tessdata_best` đọc nhầm 2026 thành 2028 trên mẫu số liệu; đã so sánh trực tiếp và chọn `tessdata_fast` trước nghiệm thu. Có lượt JSON schema lỗi/missing values; không dùng kết quả đó làm minh chứng thành công. Guard conditional-cost cuối bổ sung sau lượt API, kiểm offline để loại phí hồ sơ bị model gán nhãn sai. Không sửa đoán năm hoặc xóa phủ định để làm test xanh.

## Chạy lại web

Dừng backend/frontend cũ bằng Ctrl+C; không ghi đè `.env`.

```powershell
cd C:\Users\hungd\projects\ConstractLegal
.\backend\.venv\Scripts\python.exe -m uv sync --project backend
.\backend\.venv\Scripts\python.exe scripts\prepare_ocr.py
.\scripts\run_backend.ps1
```

Terminal khác:

```powershell
cd C:\Users\hungd\projects\ConstractLegal\frontend
npm.cmd run dev
```

Mở URL Vite, tạo **phiên mới**. Test lần 1 upload PDF gốc VN01, lần 2 upload 6 ảnh theo thứ tự; chọn “Tôi chưa rõ”, đồng ý gửi AI. Màn xác nhận giữ các mục chưa biết, kiểm nguồn rồi xác nhận trạng thái thiếu. Report phải có phần trang nguồn/method, giữ nhận xét đọc được và lãi chưa tính. Mở phần chi tiết để đối chiếu quote với ảnh; không nhập số giả vào mẫu trống.

Máy đã tải model fast; máy khác cần internet lúc chạy prepare. Wheel tesserocr có trên nền tảng phù hợp; nếu môi trường khác không có wheel có thể cần thư viện Tesseract hệ thống. Ảnh VN01 6 trang mất khoảng một phút trong lượt đo. PDF có lớp chữ tốt nhanh hơn. Lỗi quota/mạng/provider vẫn có thể xảy ra; chưa có cam kết mọi ảnh đều đọc đúng. Chưa test ảnh điện thoại mới nghiêng/mờ/lóa ở đợt này.
