# Các vấn đề thấy được từ sản phẩm hiện tại
**Cuộc thi nhấn mạnh tầm quan trọng của Explainable AI (XAI) nên cần phát triển thêm dựa trên yếu tố này**

> **Cập nhật 02/12/2026** (PR #12 `fix/known-issues`, gồm cả PR #11 của Hưng). Ký hiệu:
> ✅ đã khắc phục · 🟡 khắc phục một phần · ⏳ chưa làm. Chi tiết từng mục: `Problem_Analysis.md`.

## Vấn đề Hệ thống
- 🟡 Tìm hiểu các phương án để hệ thống có thêm nhiều Explainable AI (XAI) (trọng tâm)
  - **Đã làm (backend):** vết đánh giá của từng phát hiện (`Finding.trace`: quy tắc, ngưỡng, lý do giới hạn/hạ mức, gộp), khoản không tính vào chi phí kèm lý do, báo cáo có mọi câu trích, nguồn dữ liệu của báo cáo (`Report.provenance`), XAI đầu vào và lịch sử xác nhận (Hưng), script đo grounding/recall/báo oan (`evaluation/run.py`).
  - **Còn lại:** hiển thị các thông tin này trên giao diện; câu "nếu… thì…" (phản thực tế); lý do ngắn của AI khi phân tích điều khoản.
- 🟡 Cần phân tích lại vấn đề hiệu năng, tốc độ của hệ thống: Hiện tại tôi thấy tốc độ đọc và phân tích hợp đồng khá lâu, cũng không có số liệu thời gian cụ thể để kiểm tra. Cần kiểm tra lại toàn bộ hệ thống và cho một bộ số liệu đo tốc độ xử lý ở từng bộ phận con, từng module chẳng hạn.
  - **Đã làm:** đo thời gian 11 bước theo phiên (`GET /api/sessions/{id}/timings`), số đo từng lượt gọi AI (thời gian, token, phase), script `evaluation/run_latency.py` xuất p50/p95; đọc trang song song ở chế độ `vision_pages`.
  - **Còn lại:** chạy script với API thật để có số liệu thật; chuyển bước đọc hợp đồng sang chạy nền (không giữ kết nối ~90 giây).
- 🟡 Tôi đang muốn bổ sung thêm tính năng xem lịch sử các hợp đồng đã phân tích và thêm 1 chatbot để trao đổi với người dùng về chính hợp đồng đang phân tích -> Cần thêm phân quyền, xác minh tài khoản -> Cần phân tích và sửa đổi lại kiến trúc hệ thống.
  - **Đã làm:** kiến trúc đã chốt (ADR 0004); chatbot theo từng hợp đồng cho phiên khách (backend, `POST/GET /api/sessions/{id}/chat`, kiểm nguồn và con số bằng code).
  - **Còn lại:** giao diện chatbot; đăng nhập Google, Postgres, lịch sử 90 ngày (ADR 0004 bước 2–6).
- 🟡 Tôi quan sát được các thấy hệ thống đang tiêu tốn khá nhiều token (Usage của Fosta: Hôm nay: 31 request · 1,38M token. 7 ngày: 41 request · 1,71M token). Cũng như tần suất lỗi của các dịch vụ AI khi chạy rất lớn (hầu như lần test nào cũng lỗi). Cần kiểm tra và tìm hiểu nguyên nhân. Có thể đổi qua 1 model thấp hơn.
  - **Đã làm:** đã phân tích nguyên nhân từ code; có công cụ đo token/lỗi theo từng lượt gọi; chế độ `vision_pages` (đọc từng trang + bước dữ kiện trên `TEXT_LLM`, có ngân sách lượt gọi, cache trang, che dữ liệu cá nhân trước khi gửi); gỡ OCR local theo quyết định giữ Vision.
  - **Còn lại:** chưa benchmark API thật để xác nhận nguyên nhân và chọn luồng/model; kiểm tra "mỗi trang phải có điều khoản" vẫn chặt; `VISION_LLM` vẫn để Fosta đứng đầu; chưa giảm kích thước ảnh.
- ✅ Schema trả về có phải Json không? Lỗi các dịch vụ AI ở bước gửi request hay bước nhận response.
  - Đã trả lời trong `Problem_Analysis.md` (A1). Mỗi lượt gọi giờ ghi `phase` = `request` / `response` / `validate`, nên số liệu thật sẽ cho biết lỗi nằm ở bước nào.
- ✅ Tôi đang xem xét mở rộng thêm hợp đồng thuê, hợp đồng bất động sản. Bổ sung thêm API của deepseek cho phần Web search để bổ sung cho việc phân tích kiểm tra hợp đồng, liệu quyết định này có thay đổi kiến trúc RAG ban đầu không?
  - Đã phân tích (A5): RAG thay đổi ít, thay đổi lớn là schema/luật theo loại hợp đồng; web search không đưa vào đường ra kết luận. Đề xuất hoãn sau cuộc thi.
- ✅ Phần "3. Kết quả" vẫn chưa có gì
  - `ReportScreen` đã được dựng (Hưng, PR #10/#11).

## Vấn đề UI/UX
- Màu chủ đạo là màu trắng, phù hợp với phong cách nghiêm túc khi làm việc với hành chính, pháp luật. Tuy nhiên có hơi đơn điệu, đơn giản (xem xét tăng cường các màu phụ bổ trợ), bố cục còn nhiều khoảng trống (xem xét chèn thêm ảnh hoặc khung gì đó) nên làm xuất hiện quá nhiều khoảng trắng (cả trang web gần như trắng toàn bộ) làm người dùng nhìn lâu sẽ thấy chói. Nhưng chú ý tổng thể vẫn phải phù hợp với phong cách nghiêm túc khi làm việc với hành chính, pháp luật.
- Tìm hiểu các phương án để UI/UX **thể hiện** được Explainable AI (XAI)
- Khi người dùng bấm "Phân tích hợp đồng", UI chỉ ghi mỗi chữ "Đang đọc hợp đồng", hoàn toàn không biết hệ thống đang làm gì hay có đang hoạt động không hay đang bị lag, bị lỗi, dễ làm người dùng bấm reset lại trang. -> Cần hiện 1 khung hiện các quy trình xử lý của hệ thống, hệ thống đang chạy đến bước nào rồi, tiến độ ra sao,...
Cần giảm khó chịu về thời gian cảm nhận (perceived latency – độ trễ cảm nhận)
- Ở phần "2. Kiểm tra số liệu" ở những chỗ cần chọn cách xử lý có mục chọn "Đã nằm trong một trường", người dùng nhiều khi sẽ không hiểu các trường để chọn. Cần xem lại cách người dùng kiểm tra và sửa lại thông tin trong phần này sao cho thuận tiện, ví dụ như ở những chỗ chọn nhiều mục thì có thể đưa mục hệ thống gợi ý lên đầu,...
- Lúc tôi test còn thiếu chỗ cần nhập ở phần Kiểm tra số liệu, hệ thống báo "Dữ liệu còn thiếu: fields.repayment, money_items[m3]", đang thông báo ở ngôn ngữ kĩ thuật hệ thống, người dùng không hiểu gì cũng như không biết mình bỏ sót ô nào. Khi bấm "Xem báo cáo" thì nó lại nhảy qua trang trắng chỉ có dòng ReportScreen. Các phần thông báo lỗi, thông báo hệ thống thì ghi các danh mục lỗi lại, không cần LLM (code thuần).
