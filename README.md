# ConstractVerify

MVP thử nghiệm luồng Scan → đọc và xác nhận → tính chi phí → rà soát sơ bộ → báo cáo. Quy trình chi tiết ở [kế hoạch triển khai](Ke_hoach_trien_khai_Scan_1_2_3_4.md).

## Chạy backend

Trong `backend`, tạo môi trường Python, cài `requirements.txt`, rồi chạy `uvicorn app.main:app --reload`. Đặt biến `DEMO_MODE=1` để dùng duy nhất [ảnh mẫu](demo/sample_contract.png). API docs ở `http://localhost:8000/docs`.

Để đọc hợp đồng thật, tắt `DEMO_MODE`, đặt `OPENAI_API_KEY` ở môi trường backend và chọn `VISION_MODEL` nếu cần. Ảnh được gửi tới dịch vụ AI bên ngoài. Không đưa khóa vào frontend hay Git.

## Chạy frontend

Trong `frontend`, chạy `npm install` và `npm run dev`, rồi mở địa chỉ Vite in ra. Frontend mặc định gọi backend tại `http://localhost:8000`.

## Trạng thái triển khai

- Scan: ảnh/PDF tối đa 5 trang và 10 MB, xem trước, xóa và đổi thứ tự trang.
- Việc 1: Vision LLM đọc JSON và Pydantic kiểm tra kiểu dữ liệu; người dùng xác nhận các trường chính. Chưa có kiểm tra số bằng chữ và lời gốc đầy đủ, chưa có lượt LLM phân loại điều khoản nền.
- Việc 2: tính IRR theo ngày bằng Decimal. Chưa có công thức `legal_rate` được xác minh; không dùng chỉ số kinh tế để kết luận pháp lý.
- Việc 3: nhận diện sơ bộ ba nhóm điều khoản bằng từ khóa, gắn mã tạm P01–P03 để không nhầm với taxonomy T01–T14 chưa được cung cấp. Chưa có kho luật và ánh xạ căn cứ.
- Việc 4: template báo cáo và trạng thái chưa đủ căn cứ. Chưa có validator căn cứ pháp lý vì kho luật chưa được xác minh.

Đây là lát dọc đầu tiên để kiểm tra tích hợp. Chưa đạt các tiêu chí chất lượng và tốc độ cuối cùng trong file rule. Dữ liệu demo chỉ dùng để thử luồng, không tính vào đánh giá model.
