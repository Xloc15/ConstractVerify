# Tích hợp main + Hưng — 30/11/2026

Branch: `hung/integrate-main-intake`. Nền: main a0aeb93 + checkpoint Hưng b94fd45.
Giữ hai branch gốc. Không tự merge/push vào main. Các file dùng chung, pipeline và
giao diện báo cáo cần Lộc review theo phân công trước khi đưa vào main.

## Luồng và phạm vi

Upload → ingest → extraction → classify → confirm → rule_engine → aggregate →
explain → output_guard → ReportScreen. clause_analysis khởi chạy nền sau classify;
không gọi luật dân sự cho hợp đồng ngoài phạm vi. Dữ liệu thiếu trả cảnh báo hoặc
chưa đủ căn cứ; ảnh mờ/không hợp lệ cần người dùng thay ảnh. Không điền số liệu đoán.

- Giữ 10 trang/10 MiB, nén ảnh, thứ tự trang, xác nhận từng trường, bảo vệ bản sửa,
  thử lại cùng phiên và kiểm soát request trích xuất trùng của Hưng.
- Giữ factory/chain nhiều provider của main; bổ sung preset `gemini_native` dùng
  GEMINI_API_KEY (hoặc VISION_GEMINI_API_KEY/TEXT_GEMINI_API_KEY). `gemini` giữ adapter
  tương thích OpenAI; hai đường kết nối được phân biệt rõ.
- Factory chọn compact/legacy cho toàn vai trò Vision. Compact adapter dựng đầy đủ
  ExtractionResult, kiểm bằng chứng; không cho legacy status repair loại bỏ giá trị v2.
  Normalizer legacy của main được giữ cho chế độ legacy.
- Recording truyền cờ transport, ghi marker phiên bản cho replay; cache legacy không
  có marker vẫn dùng v1. Không trộn recording v1/v2 trong cùng thư mục cache.
- Metadata model dùng ContextVar để tránh trộn giữa request đồng thời. Cooldown
  ưu tiên các provider còn sẵn sàng; chỉ thử nhóm đang nghỉ nếu tất cả đều đang nghỉ.
- Không trả/log raw thông điệp upstream chứa nội dung hoặc key. Trích xuất lỗi có trace ID.
- ReportScreen đọc duy nhất Report đã qua output_guard, so hash với snapshot mới nhất,
  hiện số liệu/finding/quote/citation/dòng tiền/thuật ngữ, tình trạng chưa hoàn tất,
  thử lại có chủ ý và xóa đúng phiên. Không tính lãi hoặc phán đoán luật ở frontend.
  Đây là giao diện tích hợp chức năng; chưa hoàn thiện mọi chi tiết Design (RateBar,
  highlight ảnh, dashboard, sample/privacy/P1). Lộc tiếp tục sở hữu màn báo cáo.

## Cấu hình và giới hạn gọi AI

Mặc định trong .env.example là một Gemini native; fallback khác hãng chỉ khi cấu hình
rõ trong VISION_LLM/TEXT_LLM. Chuỗi tối đa 3 mục. Với nhiều mục: tắt retry nội bộ;
với một mục: LLM_MAX_RETRIES=0..2 (Gemini native tối đa 1 retry 502/503/504).
Gemini native có tối đa một fallback JSON mode khi provider báo schema quá phức tạp.
Extraction tối đa 2 lượt (1 lần đầu + 1 sửa). Đây là giới hạn lượt, không phải SLA
deadline tổng: mỗi HTTP operation có timeout; nhiều provider và nhánh phân tích
có thể cộng thời gian/request. Không hứa loại bỏ 503, quota hoặc chi phí API.

Khi VISION_LLM/TEXT_LLM trống, cấu hình legacy LLM_BACKEND=gemini có key vẫn được
chuyển thành chuỗi Gemini native. Chuỗi rõ ràng luôn ưu tiên. CLI evaluation vẫn
nhận --backend để chọn một provider, mặc định sử dụng cùng factory như app.

## Kiểm chứng

Kết quả trên source tích hợp:

- Backend: **262 passed**, 2 cảnh báo serializer enum trong fixture test cũ.
- Frontend: **29 passed**, TypeScript/Vite production build thành công.
- Ruff check/format đạt; import-linter: **5 kept / 0 broken**.
- `integration_live_2026-11-30.json`: vòng đầu 10/11; ca phí bị model đưa trường
  code-owned vào data_json. Giữ kết quả thất bại để truy nguyên.
- Đã sửa hướng dẫn schema chỉ gồm các định nghĩa giá trị thực sự cần dùng, không
  đưa lại FieldValue/MoneyItem wrapper vào prompt; giữ nguyên validator nghiêm ngặt.
- `integration_live_final_2026-11-30.json`: **11/11** qua upload/extract/review thật,
  gồm 5 lần case01 liên tiếp, phí khấu trừ, thiếu dữ liệu, 2/5/10 trang, t1.jpg.
  Không có khoản tiền chưa đối soát trong 11 ca cuối.
- `integration_reports_2026-11-30.json`: **4/4** xác nhận/báo cáo HTTP 200, hash
  khớp dữ liệu đã xác nhận. Ca cơ bản và khấu trừ đọc đúng số tiền; thiếu ngày và
  mẫu trống trả insufficient. Input xác nhận của ca phí là dữ liệu giả lập người
  kiểm thử đã biết, không phải tự xác nhận hợp đồng thực tế.
- Test collection dùng thư mục session tạm riêng để không xóa ảnh của server local.
- API thật kiểm chứng với **Gemini native**; các provider khác mới qua mock/config,
  cần key và kiểm thử thật riêng trước khi bật fallback.

Chạy lại kiểm thử tự động:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\lint-imports.exe
cd ..\frontend
npm.cmd test
npm.cmd run build
```

Kiểm thử API thật dùng `evaluation/live_intake_check.py` (xem --help; tiêu thụ quota).
Lưu output tại `evaluation/results/integration_live_final_2026-11-30.json` rồi chạy
`evaluation/verify_live_reports.py` để kiểm tra bước cuối trên các phiên giả lập đó.
Không chạy script xác nhận này với dữ liệu giao dịch thật. Mẫu ảnh test
chỉ là dev/synthetic và mẫu trống t1.jpg; chưa phải benchmark độc lập về độ chính xác.
Các ca 2/5/10 trang gồm phụ lục ít chữ, chưa chứng minh xử lý 10 trang hợp đồng dày.
Browser automation hiện không kết nối được host; UI được kiểm bằng Vitest và build,
cần thao tác trình duyệt thực tế bổ sung trước khi phát hành.

## Việc pháp lý và mở rộng còn lại

Không sửa knowledge/rules.yaml hay tự bật verified=true. Giảng viên/người có chuyên
môn luật cần xác minh kho luật theo quy định đã chốt. Bổ sung corpus thật được phép
sử dụng, đáp án người kiểm tra, ca nghiêng/lóa/viết tay và tài liệu dài. Với dữ liệu
quyết định dòng tiền chưa rõ, hệ thống yêu cầu người dùng làm rõ, không hứa tính được.
Giữ session một worker theo kiến trúc RAM; đa worker cần storage dùng chung ở giai đoạn sau.


## Handoff tiếp theo

Giữ report view hiện tại làm điểm tích hợp; Lộc review và hoàn thiện Design P0/P1.
Hưng mở rộng bộ ảnh/ground truth và đánh giá chất lượng. Không tự tăng phạm vi luật
hoặc thêm giả định dòng tiền để làm test xanh. Các trường bắt buộc chưa rõ vẫn cần
người dùng xác nhận; API lỗi phải hiện lý do/thử lại, không thay bằng kết quả giả.
