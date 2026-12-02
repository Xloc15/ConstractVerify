# Sửa sau review PR #11 — 02/12/2026

## Phạm vi và luồng

Theo yêu cầu người dùng và review agent: dùng Vision, giữ PDF text và XAI, giảm gọi lặp và giới hạn chi phí/thời gian; giữ UI mới và các rule pháp lý. Không gọi API thật trong đợt sửa.

Luồng tùy chọn vision_pages: ingest → dùng PDF text đạt kiểm tra / đọc trang ảnh bằng Vision đồng thời tối đa 1–3 → giữ thứ tự trang và loại block → che PII trong văn bản → facts qua TEXT_LLM → validator/recovery → classify/confirm → tính toán/pháp lý/báo cáo như cũ.

Mặc định vận hành: compact (Vision trực tiếp), theo cổng benchmark của review 3.10. OCR local đã gỡ khỏi runtime. Không tự bật vision_pages trước khi so sánh API thật.

## Nội dung, nguyên nhân và cách sửa

| Phát hiện | Sửa và file chính | Kiểm chứng |
|---|---|---|
| Gửi trang tuần tự, metadata có nguy cơ lẫn khi song song | vision_reader: ThreadPoolExecutor giới hạn, copy_context riêng, attempt_log riêng, ghép đúng thứ tự | Barrier test chứng minh có đồng thời, thứ tự và metrics vẫn đúng |
| Facts dùng chuỗi ảnh | service nhận facts_llm; factory truyền TEXT_LLM; thiếu text chain khi vision_pages thì báo cấu hình | Test facts không nhận ảnh, dùng client riêng |
| Facts nhận CCCD/SĐT/tài khoản chưa che | Che trước đánh số dòng/prompt facts và JSON feedback; thêm pattern tài khoản theo ngữ cảnh | Prompt mock không chứa số cá nhân, tiền gốc vẫn đúng |
| Cuối luồng ném lỗi bỏ kết quả hợp lệ | Budget.finish chỉ ghi cảnh báo; kiểm tra trước lượt mới | Test hết hạn vẫn giữ kết quả hoàn tất, chặn lượt mới |
| Budget không an toàn song song | RLock cho check/consume và journal | Test 30 tác vụ chỉ 2 lượt được cấp |
| Schema fallback Gemini vượt max_calls | Mỗi HTTP bổ sung consume ngân sách; SDK không retry ngầm trong extraction budget | Test ngân sách 1 chặn HTTP thứ 2; ngân sách 2 chấp nhận và có usage |
| Timeout riêng 240 giây vượt thời gian còn lại | Timeout provider bị giới hạn theo deadline; ngoài extraction giữ hành vi SDK cũ | Test remaining deadline |
| Retry đọc lại trang tốt | ReadingCache thuộc Session, khóa ảnh + chuỗi model + prompt + PDF text; ghi từng trang ngay khi hợp lệ | Retry chỉ gọi trang lỗi, cache phiên mới không dùng kết quả phiên khác |
| Cache có thể bị ghi sau khi xóa phiên | close đóng và xóa cache; upload mới tạo cache mới; task cũ không ghi cache đóng | Test xóa Session đóng cache; test chống enqueue sau xóa vẫn qua |
| Mất loại block | VisionBlock.kind và map ReadClause.kind; giữ bảng dưới dạng văn bản | Test mixed PDF/image giữ kind note |
| Chưa có telemetry thống nhất | reader_metrics: model/outcome/ms/prompt_tokens/completion_tokens; reader_attempts cũ giữ tương thích; cache_hit phân biệt nguồn cũ | Test metadata độc lập từng trang và usage Gemini |
| Recording có thể ghi raw response ngoài TTL | Mặc định RecordingLLM không ghi. Chỉ ghi khi thêm REPLAY_SYNTHETIC_ONLY=true, dành riêng dữ liệu giả lập | Test mặc định không tạo thư mục; synthetic replay roundtrip vẫn qua |
| OCR là mặc định và kéo dependency local | Gỡ local_ocr/tesseract_vi, scripts chuẩn bị, verify_ocr_flow, prompt v3, dependency tesserocr và uv.lock; PDF text chuyển vào reader mới | Mixed PDF test không gọi Vision cho trang chữ đạt kiểm tra |
| Tên OCR gây hiểu sai XAI | Runtime reason SOURCE_READING_NEEDS_REVIEW và nhãn nguồn chung | XAI/frontend test giữ giới hạn khớp vị trí không chứng minh ảnh đúng |
| Groq gpt-oss text-only nằm trong chuỗi ảnh | Factory bỏ đúng model text-only đã biết khỏi role vision; vẫn có trong TEXT_LLM | Test cấu hình capability và factory |

## File và tương thích

- Thêm ExtractionConfig, ReadingCache, test_vision_hardening, test_provider_safety.
- Chỉnh config/factory/orchestrator/storage, budget/fallback/provider/replay, source metadata; sinh lại OpenAPI và TypeScript cùng schema.
- Chuyển test OCR còn ý nghĩa sang PDF/Vision; giữ test từ chối nội dung, finishReason, recovery dữ kiện/phí. Không dùng test skip để che lỗi.
- Giữ method `ocr` trong enum chỉ để đọc metadata/replay lịch sử; runtime không sinh OCR. Giữ reader_attempts chuỗi cũ bên cạnh reader_metrics mới. Prompt đọc mới read_page.v2, không dùng nhầm cache prompt cũ.
- Replay OCR cũ không được thực thi như OCR; không có engine đó nữa. Replay dùng prompt/schema cũ có thể miss, cần dựng lại dữ liệu giả lập. Không dùng replay để giả vờ kết quả thật.
- Requirements-vision là alias requirements.txt; giữ pillow-heif cho ảnh HEIC. uv.lock đã bỏ tesserocr.
- `.env` local: chuyển transport ocr → compact; các giá trị mặc định cũ 300s/26 calls/Fosta 240s được cập nhật 90s/0(auto)/60s. Khóa API và thứ tự chuỗi provider hiện có được giữ; không đưa .env vào Git.
- Các thay đổi UI trước lượt sửa này vẫn giữ trong working tree. Không sửa công thức, rules pháp lý, verified hay kết luận backend.

## Kết quả kiểm tra

- Backend toàn bộ: 441 passed, 2 warning cũ. Số test thay đổi vì gỡ test engine OCR và chuyển các ca liên quan sang Vision/PDF; không so số tổng đơn thuần để suy ra coverage tốt hơn.
- Tập trung trước lượt hoàn thiện cuối: 93 passed.
- Frontend: 49 passed; TypeScript/Vite build đạt; schema mới có cache_hit/reader_metrics.
- Ruff đạt; import-linter 5 kept, 0 broken; diff check không có lỗi whitespace.
- Không gọi API thật, không có token/phí phát sinh từ các test mock này.

## Cách kiểm thử

Restart backend đang chạy để đọc cấu hình mới. Giữ lệnh scripts/run_backend.ps1 và npm.cmd run dev. Test lại cùng PDF gốc và cùng bộ ảnh để đối chiếu XAI/số liệu.

Để thử vision_pages: chọn model hỗ trợ ảnh thực tế trong VISION_LLM, khai đúng các label vào VISION_IMAGE_MODELS; đặt EXTRACTION_TRANSPORT=vision_pages, VISION_CONCURRENCY=2, VISION_REQUEST_BUDGET_S=90, VISION_REQUEST_MAX_CALLS=0; TEXT_LLM phải có key/model dùng được. Khi test cần đối chiếu từng trường với bản gốc.

## Phần chưa nghiệm thu / cần phối hợp Lộc

- Chưa benchmark compact với vision_pages bằng API thật trên bộ ảnh chuẩn: token trung bình, p50/p95, độ đúng tiền/ngày/lãi và tỷ lệ lỗi. Vì vậy chưa tuyên bố đạt NFR 30 giây hoặc giảm token.
- reader_metrics đang đo theo provider attempt; schema fallback HTTP được tính ngân sách nhưng latency của attempt bao gồm các HTTP nội bộ. Cần thống nhất với A1/A2 của Lộc nếu muốn từng HTTP có trace riêng, chi phí theo bảng giá hoặc bổ sung reasoning/cache token. Chưa coi prompt/completion token là tổng chi phí chính xác của mọi vendor.
- Chưa hạ ảnh xuống 1600px; giữ chuẩn hóa hiện có trước khi có benchmark độ chính xác.
- Cache tạm vẫn chứa bản đọc chưa che trong RAM của phiên để retry; đã nằm trong vòng đời Session. Ảnh Vision vẫn gửi nhà cung cấp khi người dùng đồng ý. Không tuyên bố ẩn danh toàn bộ.
- Không chỉnh mô tả PR #11 trên GitHub vì lượt này chưa có yêu cầu push/cập nhật PR; dùng báo cáo này làm phần mô tả và danh sách file chung cho Lộc review.

- Smoke test: app khoi dong voi .env hien co, /api/health HTTP 200 status=ok, khong goi AI. TEXT_LLM local da sap uu tien Groq -> Gemini -> Fosta theo thiet ke; VISION_LLM giu Fosta -> Gemini. Khong doi model/key.
