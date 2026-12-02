# Báo cáo phát hành — UI/UX và sửa Vision sau review PR #11

- Ngày: 02/12/2026
- Branch: `hung/integrate-main-intake`
- Bản trước: `469e714` — Vision theo trang + XAI provenance.
- Bản phát hành này là commit mới trên cùng branch; không merge vào main.

## Thay đổi người dùng nhìn thấy

- Màn tải hợp đồng hai cột, tông nâu–trắng ngà–đen; danh sách 10 tệp gọn, vẫn thay/bỏ/đổi thứ tự được.
- Tiến trình dựa trên callback thực, có thời gian đã chờ và thông báo khi chờ lâu; không tạo phần trăm hoàn thành giả.
- Màn xác nhận có tên trường tiếng Việt, lý do khóa nút và liên kết tới mục cần xử lý. Thử lại sau lỗi giữ lựa chọn chưa lưu.
- Báo cáo dạng ô: kết luận/phạm vi, số liệu, phát hiện, điều khoản, dòng tiền và câu hỏi. Giữ nguồn trích, giải thích XAI, kiểm tra phiên bản dữ liệu và xác nhận trước khi xóa.

## Sửa luồng Vision

- Gỡ engine và dependency OCR local; giữ đọc lớp chữ PDF hợp lệ. Mặc định `compact` đọc ảnh qua Vision; `vision_pages` là lựa chọn để benchmark.
- Vision theo trang có song song giới hạn và ghép đúng thứ tự; facts dùng TEXT_LLM riêng.
- Che CCCD/SĐT/tài khoản trước prompt facts và feedback sửa; ảnh vẫn được gửi nhà cung cấp khi người dùng đồng ý.
- Cache trang thuộc phiên, đóng/xóa khi upload mới, xóa phiên hoặc TTL; không dùng chung dữ liệu giữa các phiên.
- Budget an toàn khi chạy đồng thời, đếm schema fallback của Gemini, giới hạn timeout theo thời gian còn lại và giữ kết quả hợp lệ đã hoàn tất.
- Thêm `reader_metrics`, `cache_hit`, giữ metadata lịch sử tương thích. Không coi khớp vị trí nguồn là xác minh ảnh đúng.
- Ghi replay chỉ dành dữ liệu giả lập khi bật thêm `REPLAY_SYNTHETIC_ONLY`; mặc định không lưu response ngoài vòng đời phiên.
- Sinh lại OpenAPI/TypeScript và cập nhật `uv.lock`, hướng dẫn cài đặt/vận hành.

## Kiểm chứng đã thực hiện

| Kiểm tra | Kết quả |
|---|---|
| Backend toàn bộ | 441 passed, 2 warning cũ |
| Regression tập trung trước lượt hoàn thiện cuối | 93 passed |
| Kiểm tra factory/capability sau chỉnh cuối | 6 passed |
| Frontend | 49 passed |
| TypeScript/Vite production build | Đạt |
| Ruff | Đạt |
| Import-linter | 5 quy tắc giữ, 0 vi phạm |
| Smoke test với .env local | `/api/health`: HTTP 200, status=ok |
| UI bằng Edge headless | Upload/report: 1440/1024/768/390 px; confirm: 1440/390 px; không pageerror hoặc tràn ngang trong các ca đã chạy |
| Git diff whitespace | Đạt |

Các test dùng mock/fixture, không gọi API AI thật. Số test backend thay đổi do gỡ test engine OCR và chuyển các ca còn ý nghĩa sang Vision/PDF/safety.

## Giới hạn và điều kiện nghiệm thu tiếp

- Chưa có benchmark API thật compact so với vision_pages: token, p50/p95, độ đúng tiền/ngày/lãi, tỷ lệ lỗi từng bước. Chưa khẳng định đạt 30 giây hoặc giảm chi phí.
- Telemetry đang theo provider attempt; HTTP schema fallback có đếm ngân sách nhưng thời gian nằm trong attempt tổng. Cần phối hợp Lộc cho định dạng A1/A2 chi tiết hơn.
- Giữ ảnh chuẩn hóa 2000px; chưa hạ xuống 1600px trước khi đo độ chính xác.
- Cache tạm chứa bản đọc trong RAM theo TTL phiên. Vision vẫn gửi ảnh tới provider, không phải xử lý hoàn toàn cục bộ.
- Các quy tắc pháp lý, công thức tính toán và trạng thái verified không thay đổi.

## Cấu hình và chạy lại

`.env` và API key không thuộc commit. File `.env.example` có giá trị trống cho key. Local đã chuyển OCR cũ sang compact, cập nhật các giới hạn mặc định cũ và sắp TEXT_LLM ưu tiên Groq → Gemini → Fosta; Vision giữ Fosta → Gemini.

Restart backend bằng `scripts/run_backend.ps1`; frontend chạy `npm.cmd run dev` trong `frontend/`. Khi chọn vision_pages phải khai đúng model ảnh trong VISION_IMAGE_MODELS và có TEXT_LLM hoạt động.

## Tài liệu chi tiết

- [Báo cáo UI/UX](BAO_CAO_UI_UX_2026-12-02.md)
- [Báo cáo sửa Vision](BAO_CAO_VISION_HARDENING_2026-12-02.md)
- [Hướng dẫn Vision](VISION_XAI_PAGES.md)
- [Nhật ký nội dung, lý do và cách sửa](NHAT_KY_SUA_DOI.md)

File dùng chung để Lộc review: config/factory/orchestrator, budget/fallback/providers/replay, storage/cache, reading schema/OpenAPI/types, AppShell/tokens/Design và ReportScreen. Các JSON evaluation cũ tại local không được đưa vào bản phát hành này.
