# Các vấn đề thấy được từ sản phẩm hiện tại
**Cuộc thi nhấn mạnh tầm quan trọng của Explainable AI (XAI) nên cần phát triển thêm dựa trên yếu tố này**
## Vấn đề Hệ thống
- Tìm hiểu các phương án để hệ thống có thêm nhiều Explainable AI (XAI) (trọng tâm)
- Cần phân tích lại vấn đề hiệu năng, tốc độ của hệ thống: Hiện tại tôi thấy tốc độ đọc và phân tích hợp đồng khá lâu, cũng không có số liệu thời gian cụ thể để kiểm tra. Cần kiểm tra lại toàn bộ hệ thống và cho một bộ số liệu đo tốc độ xử lý ở từng bộ phận con, từng module chẳng hạn. 
- Tôi đang muốn bổ sung thêm tính năng xem lịch sử các hợp đồng đã phân tích và thêm 1 chatbot để trao đổi với người dùng về chính hợp đồng đang phân tích -> Cần thêm phân quyền, xác minh tài khoản -> Cần phân tích và sửa đổi lại kiến trúc hệ thống.
- Tôi quan sát được các thấy hệ thống đang tiêu tốn khá nhiều token (Usage của Fosta: Hôm nay: 10 request · 858K token. 7 ngày: 20 request · 1,18M token). Cũng như tần suất lỗi của các dịch vụ AI khi chạy rất lớn (hầu như lần test nào cũng lỗi). Cần kiểm tra và tìm hiểu nguyên nhân. Có thể đổi qua 1 model thấp hơn. 
- Schema trả về có phải Json không? Lỗi các dịch vụ AI ở bước gửi request hay bước nhận response.
- Tôi đang xem xét mở rộng thêm hợp đồng thuê, hợp đồng bất động sản. Bổ sung thêm API của deepseek cho phần Web search để bổ sung cho việc phân tích kiểm tra hợp đồng, liệu quyết định này có thay đổi kiến trúc RAG ban đầu không?
## Vấn đề UI/UX
- Màu chủ đạo là màu trắng, phù hợp với phong cách nghiêm túc khi làm việc với hành chính, pháp luật. Tuy nhiên có hơi đơn điệu, đơn giản (xem xét tăng cường các màu phụ bổ trợ), bố cục còn nhiều khoảng trống (xem xét chèn thêm ảnh hoặc khung gì đó) nên làm xuất hiện quá nhiều khoảng trắng (cả trang web gần như trắng toàn bộ) làm người dùng nhìn lâu sẽ thấy chói. 
- Tìm hiểu các phương án để UI/UX **thể hiện** được Explainable AI (XAI)
- Khi người dùng bấm "Phân tích hợp đồng", UI chỉ ghi mỗi chữ "Đang đọc hợp đồng", hoàn toàn không biết hệ thống đang làm gì hay có đang hoạt động không hay đang bị lag, bị lỗi, dễ làm người dùng bấm reset lại trang. -> Cần hiện 1 khung hiện các quy trình xử lý của hệ thống, hệ thống đang chạy đến bước nào rồi, tiến độ ra sao,...
