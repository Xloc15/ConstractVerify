# Báo cáo đợt triển khai Vision + XAI theo trang

Ngày: 2026-12-02. Branch: `hung/integrate-main-intake`.

## Phân biệt với lần đẩy trước

- Đợt trước: commit `e07b5d1` — XAI đầu vào và lịch sử xác nhận. Tài liệu: [XAI_INTAKE_V1.md](XAI_INTAKE_V1.md).
- Đợt này: bổ sung chế độ `vision_pages`, truy nguồn Vision và kiểm soát xử lý nhiều trang. Commit riêng kế tiếp đợt trước, không amend/squash commit cũ.
- Báo cáo này chỉ mô tả thay đổi của đợt Vision. Các file JSON đánh giá cũ trong evaluation/results không thuộc đợt đẩy này.

## Nội dung và lý do

1. Vision đọc từng trang thành văn bản; LLM trích xuất dữ kiện từ toàn hồ sơ. Giảm đầu ra lớn của cách gửi toàn bộ ảnh để vừa chép văn bản vừa trích dữ kiện.
2. Thêm nguồn Vision, model, prompt, hash ảnh và lần thử theo trang; XAI hiển thị giới hạn đối chiếu với ảnh.
3. Giới hạn số lượt gọi provider và kiểm thời gian, tắt SDK retry cho nhánh mới; schema đọc trang có tối đa hai lượt thử.
4. Replay marker v4, khóa theo ảnh/prompt; thay ảnh không được dùng lại dữ liệu nguồn cũ.
5. Bổ sung script kiểm cấu hình offline và probe ảnh nhỏ opt-in; requirements-vision.txt cho cài pip không có OCR local.
6. Giữ các chế độ cũ và schema bàn giao nghiệp vụ; không sửa quy tắc pháp lý, verified hoặc công thức tính lãi.

## Lỗi tìm thấy và khắc phục

| Vấn đề | Nguyên nhân | Khắc phục |
| --- | --- | --- |
| Hash ảnh sai sau khi che dữ liệu | Redact PII nhận nhầm chuỗi số trong digest là CCCD | Chỉ che raw_text và uncertain_lines; giữ metadata kỹ thuật; thêm test hash nguồn XAI |
| Nhãn nguồn Vision có thể bị ghi là OCR | ReportScreen chỉ phân biệt PDF và nguồn còn lại | Thêm nhãn Vision rõ ràng; không thay kết luận báo cáo |
| Model chỉ đọc chữ nằm trong chuỗi ảnh | Vai trò vision chưa xác nhận khả năng model/endpoint | Yêu cầu VISION_IMAGE_MODELS khớp các entry, có script probe; khai báo không tự chứng minh chất lượng |

## Kiểm chứng

- Backend toàn bộ: 446 passed, 2 cảnh báo serializer enum cũ.
- Frontend toàn bộ: 43 passed; sau thêm ca UI cuối chạy lại suite XAI: 4 passed.
- TypeScript/Vite build và Ruff đạt; Import Linter: 5 quy tắc đạt, 0 vi phạm.
- Kiểm tra cấu hình offline đạt; chưa gọi API thật.
- Kiểm thử gồm nhiều trang 1/3/6/10, schema sai, nguồn không rõ, fallback/budget, replay và truy nguồn XAI.

## Trạng thái bàn giao

- Chế độ mới là tùy chọn; chưa đổi .env hoặc mặc định vận hành. Cần probe model, cấu hình VISION_IMAGE_MODELS, rồi chuyển EXTRACTION_TRANSPORT=vision_pages và restart.
- Chưa nghiệm thu độ chính xác trên ảnh hợp đồng thật hoặc mục tiêu 30 giây. Ngân sách thời gian không hủy được HTTP đã gửi.
- Chưa hỗ trợ resume từng trang lỗi, tự crop/tile hoặc bỏ qua trang trắng; không giả định Vision chép đủ chỉ vì JSON hợp lệ.
- File chung cần Lộc review: contracts/config/factory, fallback/budget/replay và nhãn nguồn ReportScreen. XAI tính toán/pháp luật thuộc phần Lộc.
- Chi tiết file, cấu hình, giới hạn và cách test: [VISION_XAI_PAGES.md](VISION_XAI_PAGES.md).
