# Nghiệm thu ảnh chụp — phần Hưng

Chỉ dùng mẫu điền thông tin giả. Fixture tổng hợp hiện tại không thay thế tập ảnh
chụp. Bộ cuối theo Rule §9 cần 20–30 hợp đồng, gồm hợp đồng sạch, có bẫy, thiếu
dữ kiện và ngoài phạm vi. Không lấy hợp đồng cá nhân từ người quen.

1. Chia danh sách contract_id thành dev/test trước khi chỉnh prompt. Các biến thể
   ảnh của cùng hợp đồng chỉ thuộc một tập; tránh rò rỉ dữ liệu giữa hai tập.
2. In mẫu rồi chụp: thẳng, nghiêng, ánh sáng yếu, có lóa và viết tay. Giữ văn bản
   gốc để viết đáp án tiền, thực nhận, từng khoản phí, lịch trả và câu bằng chứng.
3. Mỗi case có images/, extraction.json theo schema hiện tại và README mô tả điều
   kiện ảnh. Không lấy chính output model làm đáp án; người lập đáp án kiểm lại
   câu gốc, đơn vị đồng và ISO date. Bbox có thể null.
4. Cấu hình OPENAI_API_KEY/LLM_API_KEY và OPENAI_VISION_MODEL trên máy, không ghi
   vào fixture hoặc chat. Đặt LLM_PROVIDER=real, EXTRACTION_MODE=real khi chạy UI.
   Lưu ý Settings đọc biến môi trường; chỉ tạo .env không bảo đảm process đã nạp.
5. Dùng backend/.venv/Scripts/python.exe evaluation/run_extraction.py --help để
   chọn thư mục ca dev và đường dẫn report; dùng --mode real để gọi API.
   Giữ bản report, prompt version, tên model và thời gian chạy.
6. Chỉnh prompt/ngưỡng trên dev. Trước khi test, đóng băng phiên bản và đáp án;
   chỉ chạy test cuối một lần theo Phân công. Nếu dùng lại test để chỉnh code,
   phải công bố rõ và chuẩn bị tập test mới.
7. Ghi số đúng/tổng từng trường, loại lỗi và chi phí API. Trường mơ hồ/thiếu phải
   báo đúng trạng thái, không điền số giả để đạt tỷ lệ. Replay không là accuracy.
8. Nghiệm thu UI: tải ảnh → bấm nguồn mở đúng trang → sửa Lưu/Hủy → xác nhận từng
   mục → duyệt giá trị suy ra → bàn giao ConfirmedLoanInfo. Khi sửa dữ liệu,
   xác nhận cũ phải mất hiệu lực. Lộc tiếp nhận để nghiệm thu báo cáo.

Ngưỡng mờ/lóa và confidence chỉ được coi là hiệu chỉnh sau khi có nhãn dev và
đánh giá lỗi bỏ sót/báo nhầm. Test unit hiện tại không chứng minh SLA 30 giây.
