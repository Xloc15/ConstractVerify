# Các vấn đề thấy được từ sản phẩm hiện tại
**Cuộc thi nhấn mạnh tầm quan trọng của Explainable AI (XAI) nên cần phát triển thêm dựa trên yếu tố này**

> **Cập nhật 02/12/2026 (lần 2)** — branch `fix/real-run-failures`, sau PR #12 `fix/known-issues`.
> Ký hiệu: ✅ đã khắc phục · 🟡 khắc phục một phần · ⏳ chưa làm.
> Chi tiết: `Problem_Analysis.md`, ADR 0004 (tài khoản, lịch sử, chatbot), ADR 0005 (hợp đồng thuê nhà).

## Vì sao trước đây mọi lần chạy thật đều lỗi (đã sửa)
Tái hiện trên hợp đồng test thật, nguyên nhân chồng lên nhau:
1. `.env` có 4–5 model mỗi chuỗi, vượt giới hạn 3 → backend không khởi động (`LLM_CHAIN_TOO_LONG`).
2. Một trường lệch (vd. lãi ghi 1%/tháng và 12%/năm, AI ghi nhầm số điều khoản) làm hỏng **cả** hợp
   đồng sau 2 lượt (`EXTRACTION_SCHEMA_INVALID`).
3. Fosta mất 100–140 giây/lượt; bị cắt ở timeout → `LLM_ALL_PROVIDERS_FAILED`.
4. Lỗi code ở `vision_pages` (`timeout.read`) làm luồng này hỏng ngay lượt đầu.
5. Groq miễn phí từ chối mọi prompt (413, giới hạn 8k token/phút) nhưng đứng đầu `TEXT_LLM`.

## Vấn đề Hệ thống
- 🟡 Tìm hiểu các phương án để hệ thống có thêm nhiều Explainable AI (XAI) (trọng tâm)
  - **Đã làm:**
    - Backend: vết đánh giá từng phát hiện (`Finding.trace`), khoản không tính vào chi phí kèm lý do, nguồn dữ liệu báo cáo (`Report.provenance`), XAI đầu vào và lịch sử xác nhận (Hưng), script đo grounding/recall/báo oan.
    - Giao diện: chatbot trả lời kèm nguồn mở được (câu gốc, đoạn luật có link, thuật ngữ), câu trả lời không kiểm chứng được bị thay và gắn nhãn; khung tiến độ có nhật ký xử lý (model nào, chuyển dự phòng khi nào); màn kiểm tra hợp đồng thuê hiện câu trích nguyên văn và trang nguồn của từng giá trị.
    - Câu trích trong báo cáo/kiểm tra luôn do code cắt từ văn bản (AI chỉ chỉ ra dòng), căn cứ luật thuê nhà là nguyên văn văn bản chính thức.
  - **Còn lại:** hiển thị `trace` ("Xem cách đánh giá") trên báo cáo; câu "nếu… thì…" (phản thực tế).
- 🟡 Cần phân tích lại vấn đề hiệu năng, tốc độ của hệ thống: Hiện tại tôi thấy tốc độ đọc và phân tích hợp đồng khá lâu, cũng không có số liệu thời gian cụ thể để kiểm tra. Cần kiểm tra lại toàn bộ hệ thống và cho một bộ số liệu đo tốc độ xử lý ở từng bộ phận con, từng module chẳng hạn.
  - **Đã làm:** đo thời gian từng bước (`/timings`), tiến độ thời gian thực (`/progress`), số đo từng lượt gọi AI (thời gian, token, phase).
  - **Số đo thật** (hợp đồng 3 trang, Gemini flash-lite): PDF có chữ đọc xong ~5 giây; ảnh chụp ~10 giây; phân tích điều khoản ~2 giây. Khi Gemini quá tải và phải dùng Fosta: 100–140 giây/lượt.
  - **Còn lại:** chuyển bước đọc hợp đồng sang chạy nền (hiện vẫn giữ kết nối, đã có khung tiến độ bù lại); chạy `evaluation/run_latency.py` trên bộ hồ sơ lớn hơn để có p50/p95.
- ✅ Tôi đang muốn bổ sung thêm tính năng xem lịch sử các hợp đồng đã phân tích và thêm 1 chatbot để trao đổi với người dùng về chính hợp đồng đang phân tích -> Cần thêm phân quyền, xác minh tài khoản -> Cần phân tích và sửa đổi lại kiến trúc hệ thống.
  - **Chatbot:** giao diện "Hỏi về hợp đồng này" trên màn Báo cáo và trên bản ghi lịch sử; câu gợi ý sinh bằng code; kiểm nguồn và con số trước khi hiển thị.
  - **Tài khoản:** đăng nhập Google (lần đầu = đăng ký), phiên đăng nhập phía server, không lưu email gốc; phiên của người đã đăng nhập chỉ chính họ mở được. Khách vẫn dùng đủ tính năng.
  - **Lịch sử:** lưu chủ động có đồng ý riêng, mã hóa, không lưu ảnh, tự xóa sau 90 ngày; xem lại, xóa bản ghi, xóa tài khoản.
  - **CSDL:** không cần dựng gì khi dev (SQLite tự tạo); chạy thật đặt `DATABASE_URL` sang Postgres. Hướng dẫn nhóm: README mục 5.
  - **Không làm:** lưu ảnh gốc (đã chốt ở ADR 0004 §6).
- ✅ Tôi quan sát được các thấy hệ thống đang tiêu tốn khá nhiều token (Usage của Fosta: Hôm nay: 31 request · 1,38M token. 7 ngày: 41 request · 1,71M token). Cũng như tần suất lỗi của các dịch vụ AI khi chạy rất lớn (hầu như lần test nào cũng lỗi). Cần kiểm tra và tìm hiểu nguyên nhân. Có thể đổi qua 1 model thấp hơn.
  - **Lỗi:** đã sửa đủ 5 nguyên nhân ở mục đầu trang; Gemini quá tải (503, không tính token) được chờ và thử lại trước khi chuyển dự phòng; Fosta chỉ còn là dự phòng cuối.
  - **Token** (cả đọc + phân tích, hợp đồng 3 trang): PDF ~36,7k → 17,2k (−53%); ảnh chụp ~36k → 22,5k (−38%); hợp đồng thuê nhà PDF ~4,7k. Nhờ: `vision_pages` dùng chữ có sẵn trong PDF, bỏ lượt "nhờ AI sửa" khi chỉ lệch ≤2 trường, nén JSON/schema trong prompt (−18–25%), không cắt ngang lượt đang chạy.
  - **Còn lại (tùy chọn):** giảm kích thước ảnh gửi đi; kiểm tra "mỗi trang phải có điều khoản" vẫn chặt.
- ✅ Schema trả về có phải Json không? Lỗi các dịch vụ AI ở bước gửi request hay bước nhận response.
  - Đã trả lời trong `Problem_Analysis.md` (A1). Mỗi lượt gọi ghi `phase` = `request` / `response` / `validate`. Số liệu thật cho thấy lỗi chủ yếu nằm ở bước kiểm tra của chính hệ thống (validate), không phải JSON hỏng.
- 🟡 Tôi đang xem xét mở rộng thêm hợp đồng thuê, hợp đồng bất động sản. Bổ sung thêm API của deepseek cho phần Web search để bổ sung cho việc phân tích kiểm tra hợp đồng, liệu quyết định này có thay đổi kiến trúc RAG ban đầu không?
  - **Đã làm:** kiến trúc plugin theo `contract_type` (ADR 0005); **hợp đồng thuê nhà ở** chạy trọn luồng (đọc → kiểm tra số liệu → quy tắc + rà soát bẫy → báo cáo → chatbot → lịch sử), căn cứ là nguyên văn Luật Nhà ở 2023 và BLDS 2015, chờ người có chuyên môn luật duyệt.
  - **Còn lại:** hợp đồng đặt cọc mua nhà đất (cùng khuôn); web search hoãn — không đưa vào đường ra kết luận (A5).
- ✅ Phần "3. Kết quả" vẫn chưa có gì
  - `ReportScreen` đã được dựng (Hưng, PR #10/#11), nay dùng chung cho hợp đồng vay, thuê nhà và bản ghi lịch sử.

## Vấn đề UI/UX
- 🟡 Màu chủ đạo là màu trắng, phù hợp với phong cách nghiêm túc khi làm việc với hành chính, pháp luật. Tuy nhiên có hơi đơn điệu, đơn giản (xem xét tăng cường các màu phụ bổ trợ), bố cục còn nhiều khoảng trống (xem xét chèn thêm ảnh hoặc khung gì đó) nên làm xuất hiện quá nhiều khoảng trắng (cả trang web gần như trắng toàn bộ) làm người dùng nhìn lâu sẽ thấy chói. Nhưng chú ý tổng thể vẫn phải phù hợp với phong cách nghiêm túc khi làm việc với hành chính, pháp luật.
  - **Đã làm:** nền ngà ấm và màu ngữ nghĩa theo mức rủi ro (Hưng, workspace refresh); các khối mới (tiến độ, chatbot, lịch sử, hợp đồng thuê) dùng cùng token màu.
  - **Còn lại:** rà lại tổng thể trang chủ và khoảng trắng; chưa thêm ảnh/minh họa.
- 🟡 Tìm hiểu các phương án để UI/UX **thể hiện** được Explainable AI (XAI)
  - **Đã làm:** nguồn mở được trong chatbot; nhật ký xử lý; câu trích + trang nguồn ở màn kiểm tra hợp đồng thuê; mọi phát hiện có câu trích và căn cứ luật.
  - **Còn lại:** hiển thị các bước đánh giá (`trace`) trên từng phát hiện.
- ✅ Khi người dùng bấm "Phân tích hợp đồng", UI chỉ ghi mỗi chữ "Đang đọc hợp đồng", hoàn toàn không biết hệ thống đang làm gì hay có đang hoạt động không hay đang bị lag, bị lỗi, dễ làm người dùng bấm reset lại trang. -> Cần hiện 1 khung hiện các quy trình xử lý của hệ thống, hệ thống đang chạy đến bước nào rồi, tiến độ ra sao,...
Cần giảm khó chịu về thời gian cảm nhận (perceived latency – độ trễ cảm nhận)
  - Khung tiến độ thật (không phần trăm giả): bước con đọc x/N trang, trích số liệu, đối chiếu, phân loại; việc đang làm và thời gian của bước; model đang dùng và lúc chuyển dự phòng; dấu "máy chủ đang hoạt động" và cảnh báo khi mất cập nhật; nhắc không tải lại trang. Câu chữ do code sinh, không dùng LLM.
- ⏳ Ở phần "2. Kiểm tra số liệu" ở những chỗ cần chọn cách xử lý có mục chọn "Đã nằm trong một trường", người dùng nhiều khi sẽ không hiểu các trường để chọn. Cần xem lại cách người dùng kiểm tra và sửa lại thông tin trong phần này sao cho thuận tiện, ví dụ như ở những chỗ chọn nhiều mục thì có thể đưa mục hệ thống gợi ý lên đầu,...
  - Màn kiểm tra hợp đồng vay (Hưng) chưa được làm lại trong branch này. Màn của hợp đồng thuê nhà đã theo hướng đơn giản: mỗi trường một ô, kèm câu trích và trạng thái "Có trong hợp đồng / Cần đối chiếu lại / Hợp đồng không ghi".
- ✅ Lúc tôi test còn thiếu chỗ cần nhập ở phần Kiểm tra số liệu, hệ thống báo "Dữ liệu còn thiếu: fields.repayment, money_items[m3]", đang thông báo ở ngôn ngữ kĩ thuật hệ thống, người dùng không hiểu gì cũng như không biết mình bỏ sót ô nào. Khi bấm "Xem báo cáo" thì nó lại nhảy qua trang trắng chỉ có dòng ReportScreen. Các phần thông báo lỗi, thông báo hệ thống thì ghi các danh mục lỗi lại, không cần LLM (code thuần).
  - Mã trường được dịch sang tên tiếng Việt bằng code (`i18n/errors.ts`, Hưng); `ReportScreen` đã có nội dung. Các thông báo mới của branch này (tiến độ, lỗi đăng nhập, xác nhận hợp đồng thuê) đều là câu cố định trong code, kèm nhãn trường tiếng Việt.
