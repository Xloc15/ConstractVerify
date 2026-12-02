# TEST-001 — Lỗi đọc hợp đồng (02/12/2026)

## Nguyên nhân xác minh trực tiếp

Chạy lại PDF TEST-001 với cấu hình .env thật sau khi được người dùng chấp thuận: lỗi AttributeError xảy ra ở chat_compatible._call trước HTTP, do code đọc client.timeout.read trong khi OpenAI SDK đang giữ timeout dạng float. Cùng giả định tồn tại ở Responses client.

Sửa cả hai client lấy read nếu timeout là đối tượng, hoặc lấy chính giá trị timeout nếu là số; giữ giới hạn thời gian còn lại và max_retries=0 trong budget. Không đổi công thức hay luật.

## Các lỗi liên quan được tái hiện offline

- Rate JSON sai kiểu (list/dict) có thể đi vào Decimal trong nhánh so sánh lãi thỏa thuận/trần, tạo decimal.InvalidOperation ngoài cơ chế sửa schema.
- Chuẩn hóa phí trả trước hạn cũng chuyển Decimal trước khi kiểm tra kiểu.
- Legacy status sai kiểu có thể gây lỗi unhashable trong bước repair trước validation.

Đã thêm kiểm tra số hữu hạn trước chuẩn hóa, từ chối kiểu sai bằng ValueError để đi qua schema repair/recovery hiện có. Không biến dữ liệu sai thành 0 hoặc đoán giá trị thay thế.

## PDF có lớp chữ

TEST-001 được đọc tại máy: đủ 6 trang, số ký tự lần lượt 1215, 1945, 1728, 2507, 2842, 1469. Thêm tuyến dùng lớp chữ đã đạt kiểm tra khi TẤT CẢ trang PDF đều có chữ hợp lệ; dùng pipeline facts/chứng cứ hiện có, không gửi lại ảnh. Ảnh chụp và PDF có trang không đạt vẫn đi tuyến Vision mặc định.

## Chẩn đoán

Lỗi nội bộ có mã err_xxxx_xxxx_xxxx và log exception class + tên file/hàm/dòng; không ghi prompt, response, nội dung hợp đồng, khóa hoặc thông báo exception thô. Tách nhóm mã để tránh bị bộ che số giấy tờ làm mất khả năng đối chiếu mã.

## Kết quả API thật và giới hạn

- Lần đầu: tái hiện đúng lỗi nội bộ AttributeError, trước lệnh HTTP.
- Sau sửa SDK: request ảnh đã qua nhánh đó; Fosta timeout khoảng 61 giây, Gemini trả lỗi dịch vụ/kết nối; không có kết quả trích xuất.
- Tuyến chữ PDF: không gửi ảnh; Groq trả HTTP 413, Gemini lỗi API, Fosta timeout. Chưa xác nhận được thành công end-to-end với key/model hiện tại.
- Không sửa luật, bỏ kiểm chứng hay dùng fixture để giả báo thành công khi provider thất bại. Đợt này không đổi key/model hoặc tăng ngân sách trong .env.

## Kiểm thử

- 15 test riêng về timeout SDK và dữ liệu số sai đã qua; test dùng OpenAI SDK thật với httpx.MockTransport, không chỉ fake object.
- Thêm test xác nhận PDF đạt kiểm tra dùng facts text mà không gọi ảnh.
- Hồi quy extraction/provider/confirm/API: kết quả cuối ghi bổ sung dưới đây.
- Quy tắc kiến trúc: 5/5 đạt; kiểm tra định dạng và lint được chạy.

## Cách kiểm thử tiếp

Khởi động lại backend và Ctrl+F5 frontend. Nếu request còn lỗi, ghi mã lỗi hoặc mã chẩn đoán và log tương ứng. PDF có lớp chữ sẽ dùng TEXT_LLM; ảnh vẫn dùng VISION_LLM. Luồng API cần ít nhất một provider truy cập được, có quota và nhận được kích thước request hiện tại. Không thể cam kết tất cả ảnh/provider luôn thành công.

Final regression: 296 passed; Ruff passed; import-linter 5 kept, 0 broken.
