# Dùng Gemini trong ConstractVerify

> Bản tích hợp mới: xem `INTEGRATION_MAIN_HUNG.md`. Cấu hình ưu tiên là
> `VISION_LLM=gemini_native:<model>` / `TEXT_LLM=gemini_native:<model>`.
> Các biến `LLM_BACKEND`/`GEMINI_VISION_MODEL` bên dưới chỉ còn để tương thích.
> Bộ test lịch sử bên dưới không thay cho kết quả kiểm chứng bản tích hợp.

Provider native REST nằm trong `backend/app/platform/llm/providers/gemini.py`, thực hiện
interface `complete()` như OpenAI: ảnh + prompt + Pydantic schema → model Pydantic.
Pipeline vẫn dùng `LLM_PROVIDER=real`; `LLM_BACKEND` chọn hãng API, giữ nguyên fake/replay.
Các module nghiệp vụ và schema bàn giao không đổi. Cấu hình/factory dùng chung cần Lộc review.

## Cấu hình trên máy

Trong `.env` ở gốc repo:

```dotenv
LLM_PROVIDER=real
LLM_BACKEND=gemini
EXTRACTION_MODE=real
GEMINI_API_KEY=
GEMINI_VISION_MODEL=gemini-3.5-flash-lite
GEMINI_TEXT_MODEL=
DEMO_MODE=false
EXPLAIN_USE_LLM=false
RECORD_REPLAY=false
```

Dán khóa Gemini sau `GEMINI_API_KEY=`, không dùng khóa OpenAI. Dòng text model để trống
sẽ dùng cùng model Vision. Giữ OpenAI key riêng trong `LLM_API_KEY`/`OPENAI_API_KEY`
nếu cần đổi hãng; Gemini không đọc hai biến đó. Không commit `.env` và không gửi khóa qua chat.

`gemini-3.5-flash-lite` hỗ trợ ảnh/structured output và có Free Tier trong bảng giá tại ngày
30/11/2026. Free Tier phụ thuộc project và hạn mức thực tế, không được xác nhận bằng
API key hoặc cấu hình phần mềm. Kiểm tra AI Studio → Projects/Usage/Rate limits trước
khi chạy; không bật billing trả phí nếu chỉ muốn dùng Free Tier. App không tự bật
billing, nạp tiền hoặc chuyển sang OpenAI khi Gemini lỗi. Free Tier có thể dùng dữ liệu
để cải thiện sản phẩm: dùng mẫu giả lập để test.

## Chạy trên Windows

Terminal PowerShell tại gốc repo:

```powershell
cd backend
uv sync
cd ..
.\scripts\run_backend.ps1
```

Launcher nạp `.env` bằng uvicorn `--env-file`. Biến môi trường của process đã có sẵn
có thể ưu tiên hơn `.env`; tránh để biến cũ trùng tên khi đổi hãng. Khởi động lại backend
sau khi đổi key/model. Khi cần chạy trực tiếp trong `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000 --env-file ..\.env
```

Terminal thứ hai:

```powershell
cd frontend
npm.cmd run dev
```

Mở http://localhost:5173/upload, chọn một ảnh/PDF giả lập rõ, chọn loại bên cho vay,
đồng ý xử lý rồi bắt đầu. Sau trích xuất, sửa/xác nhận trên ConfirmScreen. Pipeline
cũng có thể gọi model văn bản để phân tích điều khoản sau phân loại; vì vậy một lượt
UI không tương đương một request. Phần giải thích LLM tùy chọn đang tắt.

## Đánh giá phần Hưng không cần UI

Từ gốc repo, ví dụ chạy bộ dev riêng (dùng đường dẫn bộ dữ liệu thực tế):

```powershell
.\backend\.venv\Scripts\python.exe evaluation/run_extraction.py --backend gemini --mode real --dataset PATH_TO_DEV --case case01_clean --output tmp/gemini-extraction.json
```

Script nạp `.env` mặc định; có `--env-file` để chỉ định file khác. Mỗi ca có `images/`
và `extraction.json`. Chạy một ca trước bằng --case case01_clean; bỏ --case để chạy toàn bộ dataset. Request
thử lại tối đa một lần khi HTTP 502/503/504, chờ 1–1,25 giây (tôn trọng Retry-After ngắn). Không tự thử lại quota/auth/timeout. Extraction có tối đa một lần sửa output sai schema; tổng tối đa 6 HTTP request khi cộng cả một fallback JSON mode cho mỗi lượt do schema quá phức tạp; thông thường chỉ 1 request hoặc 2 khi phải fallback cho một lượt extraction trong trường hợp kết hợp cả hai loại lỗi. Replay là kiểm tra tất định, không phải đo độ chính xác Vision.

## Lỗi và giới hạn

- `VISION_NOT_CONFIGURED`: thiếu key/model.
- `VISION_AUTH_ERROR`: key hoặc quyền project/model bị từ chối.
- `VISION_RATE_LIMIT`: Gemini trả HTTP 429 (quota hoặc tốc độ); kiểm tra AI Studio.
- `VISION_MODEL_UNAVAILABLE`: tên model không tồn tại/không mở cho endpoint.
- `VISION_NO_OUTPUT`: bị chặn hoặc JSON bị cắt, không coi là trích xuất thành công.
- `VISION_API_ERROR`: lỗi mạng/dịch vụ, có HTTP status khi nhận được phản hồi.
- `VISION_TIMEOUT`: hết thời gian chờ; không tự gửi lại do chưa biết Google đã xử lý chưa.
- `VISION_SCHEMA_REJECTED` / `VISION_INVALID_REQUEST`: yêu cầu bị từ chối HTTP 400.
- `VISION_OUTPUT_LIMIT`: JSON bị cắt do hết token, không chấp nhận một phần.
- `VISION_REQUEST_TOO_LARGE`: JSON chứa ảnh inline vượt 20 MB, bị chặn trước khi gọi API.

Key gửi bằng header `x-goog-api-key`; không gửi trong URL/prompt/log. Ảnh gửi inline
base64, không upload file bền vững qua Files API. App không cam kết chính sách lưu dữ
liệu của Google. Chỉ nhận JSON hoàn chỉnh, validate lại bằng Pydantic; đầu ra vẫn phải
qua hậu xử lý và xác nhận con người. Vision chờ tối đa 60 giây mỗi HTTP operation theo VISION_TIMEOUT_S (1–120); text client 25 giây. Đây không phải SLA hoặc deadline tổng: retry và sửa JSON có thể tăng thời gian chờ.

## Nguồn triển khai

- https://ai.google.dev/api/generate-content
- https://ai.google.dev/gemini-api/docs/structured-output
- https://ai.google.dev/gemini-api/docs/image-understanding
- https://aistudio.google.com/docs/models/gemini-3.5-flash-lite
- https://ai.google.dev/gemini-api/docs/pricing

Kiểm thử thật, hạn mức và chất lượng OCR phải được ghi theo tài khoản/model/dataset
đã dùng; test mock không chứng minh API thật hoạt động.

## Kiểm tra khi triển khai

Xem kết quả rà soát mới nhất tại `INTAKE_REVIEW_2026-11-30.md`. Không suy ra API đang hoạt động từ kết quả mock hoặc từ việc liệt kê model thành công.


## Khắc phục 503 và schema quá phức tạp

Đối chứng 30/11/2026: `gemini-3.8-flash` trả 503 ngay cả với yêu cầu văn bản cực ngắn;
`gemini-3.5-flash-lite` trả 200 cùng key. Đã đổi model Vision trong `.env`; text model
để trống sẽ dùng cùng model Vision. API key và billing không đổi.

Nếu Gemini từ chối schema do "too many states", provider thử đúng một lần JSON mode:
schema vẫn đưa vào prompt, responseMimeType vẫn application/json; backend bắt buộc
validate đầy đủ Pydantic, trang/ID/evidence như trước. JSON mode không bảo đảm đúng
schema tại máy chủ; dữ liệu không hợp lệ vẫn bị chặn hoặc gửi sửa tối đa một lượt.
Không fallback model/vendor tự động. Không fallback cho 400 bất kỳ, chỉ lỗi state budget.

Mẫu case01_clean đã qua ingest/extraction/classify thật, đọc đúng các số/ngày chính.
Đây là một mẫu dev, chưa chứng minh mọi ảnh hay 10 trang đều thành công.

Vòng sửa JSON nhận cả JSON lỗi của đúng lượt trước (chỉ giữ trong exception ở RAM,
không ghi log hoặc file) cùng vị trí lỗi và quy tắc status của validator. JSON cũ
được đánh dấu là dữ liệu, không phải chỉ dẫn. Thử lại vẫn tối đa một lượt; không
nới validator để chấp nhận value/quote thiếu bằng chứng.

Đã xác nhận HTTP upload/extract/review trên server localhost:8000 thật với case01:
200/200/200, model gemini-3.5-flash-lite. Xem báo cáo rà soát để biết giới hạn kiểm thử.
