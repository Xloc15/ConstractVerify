# Rà soát luồng ảnh → dữ liệu xác nhận, ngày 30/11/2026

> **Kết quả mới nhất trên backend đang chạy ở cổng 8000:** đã khởi động lại để nạp
> model `gemini-3.5-flash-lite`, gửi ảnh case01 qua HTTP thực, nhận upload=200,
> extraction=200, review=200; meta xác nhận model mới, 5 mục chờ người dùng xác nhận.
> Gốc/thực nhận 10 triệu, trả 10,3 triệu ngày 03/04/2026, lãi 300 nghìn đúng mẫu.
> Lần này không thay Vision bằng fake/replay. Nhánh clause dùng cấu hình thật nhưng
> chưa đánh giá chất lượng hoặc báo cáo cuối. Đây là lần thành công thứ hai qua HTTP
> sau sửa vòng repair; không phải chứng minh mọi tài liệu đều đạt.
> Backend: 211 tests passed; Ruff/format đạt; 5 import contracts kept.
> Bằng chứng: `evaluation/results/gemini_running_smoke_2026-11-30.json`.



> **Cập nhật sau xử lý lỗi lặp lại:** cấu hình hiện tại đã chuyển sang
> `gemini-3.5-flash-lite`. Đối chứng tối giản: 3.8 Flash trả 503/quá tải; 3.5 Flash-Lite
> trả 200 cùng key. Phát hiện thêm schema vượt state budget và vòng sửa JSON thiếu
> đầu ra lỗi làm ngữ cảnh. Đã bổ sung fallback JSON mode có giới hạn, mẫu JSON rỗng
> dùng chung, và ngữ cảnh JSON lỗi chỉ trong RAM để sửa đúng trường.
> HTTP smoke thật qua upload/extract/review đã đạt 200/200/200, số liệu case01 đúng.
> Nhánh clause trong phép thử này dùng mock; chưa chứng minh cả 4 tính năng live.
> Bằng chứng: `evaluation/results/gemini_http_smoke_2026-11-30.json`.
> Các kết quả blocked bên dưới là lịch sử trước bản sửa này, không phải kết quả mới nhất.
> Số request tối đa mỗi extraction hiện là 6 khi kết hợp 503, fallback schema và sửa JSON;
> không ghi JSON dùng sửa lỗi vào log/file, không chấp nhận dữ liệu không qua validator.

## Kết luận trước lần test tiếp theo

Các kiểm thử nội bộ đạt; **chưa đạt điều kiện xác nhận luồng Gemini thật hoạt động**. Một ảnh `case01_clean` giả lập đã qua ingest nhưng chưa nhận được dữ liệu trích xuất từ Gemini:

- Với timeout 25 giây: `VISION_TIMEOUT`, chưa nhận HTTP response.
- Với timeout 60 giây và bản provider đã sửa: nhận HTTP 503, thử lại một lần rồi timeout; tổng khoảng 66 giây.
- Không thay API key, model, nhà cung cấp hoặc cấu hình thanh toán. Không gọi nhánh phân tích pháp luật trong smoke test thật này.
- Không dùng kết quả fake/replay để báo thành công cho luồng thật. Không thể bảo đảm lần gọi dịch vụ tiếp theo sẽ không lỗi.

## Luồng và trách nhiệm trong source

1. `frontend/src/screens/UploadScreen.tsx` nhận tệp, loại bên cho vay và sự đồng ý; `upload/prepare.ts` nén ảnh trong chế độ real, giữ thứ tự.
2. `frontend/src/api/intake.ts` tạo phiên, gửi ảnh rồi gọi extraction. HTTP route gọi port pipeline, không import module nghiệp vụ.
3. `backend/app/modules/ingest/` kiểm dung lượng, số trang, định dạng, độ nét; xuất `PageSet`. Nhiều vùng trắng chỉ là cảnh báo, không chặn.
4. `pipeline/orchestrator.py` điều phối `modules/extraction/service.py`. Adapter `platform/llm/providers/gemini.py` gửi ảnh và JSON schema. Pydantic, kiểm trang/ID/quote, che dữ liệu nhạy cảm, phát hiện số/chữ và khoản tiền chưa đối ứng chạy bằng code.
5. `classify` chọn phạm vi bằng code. Hợp đồng ngoài phạm vi dừng; trường hợp chưa rõ phải xác minh. `clause_analysis` của Lộc chạy nền sau phân loại khi thích hợp.
6. `ConfirmScreen` gọi `/confirm/review`, cho sửa và xác nhận. `confirm` kiểm bản nháp, xác nhận số suy ra, phiên bản và dữ liệu thiếu; xuất `ConfirmedLoanInfo`.
7. Phần Lộc: `rule_engine` tính toán → kết hợp `clause_analysis` → `aggregate` → `explain` → `output_guard` → Report. API có kiểm thử tích hợp; **ReportScreen hiện chỉ có placeholder**, chưa phải UI hoàn chỉnh cho 4 tính năng.

Không đổi schema bàn giao hoặc chuyển phép tính sang LLM. Có sửa hẹp ở factory, orchestrator và HTTP error mapping dùng chung; Lộc cần review phần tích hợp này.

## Lỗi/rủi ro và xử lý

| Điểm | Tình huống | Xử lý / trạng thái |
|---|---|---|
| Tham số Gemini | `candidateCount` không được hỗ trợ trên Gemini 3 theo tài liệu hiện tại | Đã bỏ. Đây là sửa tương thích; chưa chứng minh tham số này gây ra lỗi 503 đã thấy. |
| Dịch vụ tạm lỗi | HTTP 502/503/504 | Thử lại tối đa một lần, chờ 1–1,25 giây; tôn trọng `Retry-After` ngắn, không chờ dài hoặc retry vô hạn. |
| Quota/key/schema | 429, 401/403, 400 | Không tự retry. Phân biệt quota, key, JSON schema, tham số; không hiển thị raw provider response. |
| Timeout | Vision chậm hơn 25 giây | Mặc định Vision 60 giây, chỉnh bằng `VISION_TIMEOUT_S`, giới hạn 1–120 cho Gemini. Text client vẫn 25 giây. Timeout không tự gửi lại vì chưa biết yêu cầu trước đã được xử lý chưa. |
| Payload | Ảnh inline base64 có thể lớn hơn tệp upload | Kiểm JSON payload dưới 20 MB trước khi gửi. Giới hạn upload vẫn 10 tệp / 10 trang / 10 MiB. |
| Phản hồi bất thường | JSON envelope sai, candidates/parts sai kiểu, bị chặn hoặc hết token | Trả lỗi kiểm soát; không nhận kết quả một phần. `MAX_TOKENS` có thông báo riêng. |
| Schema nghiệp vụ | Thiếu field, sai trạng thái, sai trang/quote hoặc ID trùng | Vẫn validate chặt; thêm số trang vào prompt và vị trí/type lỗi vào feedback sửa JSON. Không chèn giá trị input vào thông báo lỗi. Tối đa một lượt sửa JSON. |
| Yêu cầu trùng | Hai request extraction cùng phiên | Khóa phiên và trả HTTP 409 khi đang đọc; không phát thêm lời gọi model. Tăng generation khi bắt đầu lượt mới. |
| Exception bất ngờ | Provider trả cấu trúc chưa xử lý hoặc lỗi xử lý nội bộ | Chuyển trạng thái sang failed, thông báo an toàn; không để phiên kẹt ở extracting. |
| Thử lại trên UI | Tạo phiên và tải lại ảnh dù chỉ lỗi model | Dùng lại phiên/ảnh đã tải. Kiểm trạng thái trước khi gọi; nếu kết quả đã có thì dùng lại. |
| Phiên hết hạn | Retry vào ID cũ | Xóa ID phiên đã hết hạn khỏi trạng thái UI, giữ danh sách tệp để lượt bấm tiếp theo tạo phiên mới. |
| Cảnh báo trắng | Ảnh mẫu nhiều nền trắng | Vẫn là cảnh báo chất lượng, không kết luận ảnh lóa. Không liên quan nguyên nhân HTTP 503. Ngưỡng cần hiệu chỉnh bằng bộ ảnh chụp thật. |

Một lượt extraction có thể gồm tối đa hai lượt sinh JSON, mỗi lượt tối đa hai HTTP request khi kết hợp lỗi tạm thời: tổng tối đa 4 request. Pipeline còn có thể gọi LLM phân tích điều khoản. Retry không phải lời hứa miễn phí; app không đổi billing hoặc tự chuyển model.

## Kiểm chứng đã chạy

- Backend: **208 tests passed**, gồm ingest ảnh/PDF, giới hạn 10/11 trang, extraction, classify, confirm, tính toán, grounding và integration. Có 2 cảnh báo serializer từ fixture test dùng chuỗi thay enum.
- Frontend: **24 tests passed**; kiểm nén, upload, retry cùng phiên, phiên đang chạy/hết hạn, draft và xác nhận.
- TypeScript + Vite production build: đạt. Có cảnh báo chuyển đổi tương lai của React Router; không làm test/build thất bại.
- Ruff lint và format: đạt; `git diff --check` đạt.
- Import linter: **5 contracts kept, 0 broken**. Trên Windows chạy với `PYTHONUTF8=1` để đọc cấu hình tiếng Việt.
- HTTP integration dùng Gemini MockTransport: 503 liên tiếp → lỗi kiểm soát → retry cùng ảnh → JSON hợp lệ → review → confirm → report API thành công. Kiểm thêm request đồng thời và exception không để phiên treo.
- Gọi Gemini thật: **blocked**, như kết quả ở đầu tài liệu; bằng chứng an toàn tại `evaluation/results/gemini_smoke_2026-11-30.json`.

Vitest/jsdom và TestClient không thay thế kiểm thử bằng trình duyệt thật. Chưa chứng minh Vision thật xử lý 10 trang, chưa đo độ chính xác ảnh chụp hoặc đạt SLA 30 giây.

## Phần còn lại và điều kiện test

**Hưng:** chỉ coi smoke test live đạt khi Gemini trả JSON hợp lệ, qua kiểm tra evidence và tới màn xác nhận. Đối chiếu case01: gốc/thực nhận 10.000.000đ; giải ngân 2026-01-01; trả 10.300.000đ ngày 2026-04-03, gồm 300.000đ lãi. Mẫu không xác định bên cho vay, chọn “Tôi chưa rõ” là hợp lý; không ép phân loại để vượt chặn.

**Dịch vụ Gemini:** đang là điểm chặn. Thử lại sau khi dịch vụ phục hồi; nếu cần đổi model, phải kiểm tra model có Vision/structured output, quota và chi phí của project rồi đo lại cùng mẫu. Chưa tự chọn model khác.

**Lộc:** hoàn thiện ReportScreen; duyệt code tích hợp dùng chung. Rà soát thêm vòng đời storage/cache trước khi dùng hồ sơ thật: SessionStore hiện xóa root tạm khi khởi tạo, cache clause là biến toàn cục chưa có TTL, và xóa/hết hạn phiên trong khi tác vụ đang chạy cần kiểm thử đồng thời. Chưa sửa các phần này trong đợt Hưng.

**Kho luật:** rules/chunks hiện chưa được người có chuyên môn xác minh; kiểm thử phần mềm không thay cho xác minh pháp lý. Không bật `verified: true` bằng kết quả kiểm thử hoặc AI review.

Trước lượt thử UI tiếp theo: khởi động lại backend bằng `scripts/run_backend.ps1`, tải lại trang; chọn một ảnh case01 trước. Nếu vẫn 503/timeout, không bấm liên tục hoặc đổi ảnh để chữa lỗi dịch vụ. Giữ thông báo lỗi để phân biệt với schema/ảnh.

## Tài liệu đối chiếu

- `ConstractVerify_Rule.md`, `ConstractVerify_Kien_truc_va_cau_truc_repo.md`, `ConstractVerify_Data_Contracts.md`, `ConstractVerify_Phan_cong.md`, `Design.md` và các test/contract hiện hữu.
- [Gemini troubleshooting: tham số và retry](https://aistudio.google.com/docs/troubleshooting).
- [Gemini structured output](https://aistudio.google.com/docs/structured-output).
