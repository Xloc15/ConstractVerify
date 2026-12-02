# Đề xuất format đo từng lượt gọi LLM — 02/12/2026 (Lộc → Hưng)

Mục đích: thống nhất một format duy nhất cho mục 3.6 trong review PR #11 và mục A1/A2 trong
`Problem_Analysis.md`. Một bản ghi dùng chung cho ba việc: đo chi phí/token, đo thời gian, và
hiển thị tiến độ/chẩn đoán. Hiện `budget.events` là chuỗi `"model:outcome"`, chưa đo được token
hay thời gian.

## 1. Bản ghi `LLMCallRecord`

Đặt ở `backend/app/contracts/llm_metrics.py` (contract dùng chung, chỉ thêm trường có default).

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `call_id` | `str` | ✅ | `uuid4().hex[:12]`, duy nhất trong phiên |
| `step` | `str` | ✅ | `read_page` \| `extract_facts` \| `extract` (luồng 1 lượt) \| `clause_analysis` \| `explain` |
| `page` | `int \| None` | | Trang đang đọc (chỉ `read_page`) |
| `provider` | `str` | ✅ | `fosta`, `gemini`, `groq`… |
| `model` | `str` | ✅ | Tên model thật đã gọi |
| `attempt` | `int` | ✅ | 1, 2… trong cùng `step` (gồm cả lượt sửa schema) |
| `fallback_index` | `int` | ✅ | Vị trí của provider trong chuỗi (0 = bên đầu) |
| `outcome` | `str` | ✅ | `accepted` \| `invalid_schema` \| mã `AppError` (`LLM_TIMEOUT`, `LLM_RATE_LIMITED`…) |
| `phase` | `str` | ✅ | `request` (lỗi khi gửi/chờ) \| `parse` (JSON hỏng) \| `validate` (sai schema/kiểm chứng) \| `ok` |
| `started_at` | `datetime` | ✅ | UTC |
| `latency_ms` | `float` | ✅ | Từ lúc gửi tới lúc có response hoặc lỗi |
| `prompt_tokens` | `int \| None` | | Từ `usage` của response; provider không trả thì `null`, **không ước lượng** |
| `completion_tokens` | `int \| None` | | Như trên |
| `reasoning_tokens` | `int \| None` | | `usage.completion_tokens_details.reasoning_tokens` nếu có |
| `images` | `int` | ✅ | Số ảnh gửi kèm |
| `request_bytes` | `int \| None` | | Kích thước body đã gửi (nếu đo được) |
| `finish_reason` | `str \| None` | | `stop`, `length`… |

**Không bao giờ ghi:** prompt, ảnh, nội dung response, API key, thông điệp lỗi gốc của provider
(có thể chứa một phần key hoặc nội dung hợp đồng).

## 2. Ai ghi, ghi ở đâu

- **Ghi:** `FallbackLLM.complete` cho mỗi lượt thử một client (thay cho `budget.event`). Client
  (`ChatCompletionsClient`, `gemini.py`) trả thêm `usage` và `finish_reason` cho `FallbackLLM`
  qua một giá trị trả về phụ hoặc thuộc tính `last_call`, không đổi interface `complete()`.
- **Gom theo request:** dùng lại `ContextVar` của `platform/llm/budget.py`; `Budget` giữ
  `list[LLMCallRecord]` thay cho `list[str]`. Cần lock khi đọc trang song song (mục 3.1 review).
- **Lưu theo phiên:** pipeline chép danh sách vào `Session` sau mỗi bước, cùng chỗ với
  `Session.timings` (đã có trên nhánh `fix/known-issues`, xem `GET /api/sessions/{id}/timings`).
  Đề xuất mở rộng response `SessionTimings` thêm `llm_calls: list[LLMCallRecord]`.
- **Vòng đời:** xóa cùng phiên; giới hạn 200 bản ghi mỗi phiên như `timings`.
- **`PageReading.reader_attempts`:** đổi sang `list[str]` gồm `call_id` (tham chiếu tới bản ghi),
  không lặp lại dữ liệu.

## 3. Dùng để làm gì

| Việc | Lấy từ |
|---|---|
| Tỉ lệ lỗi theo phase (trả lời câu "lỗi ở request hay response") | đếm `outcome`/`phase` |
| Token và chi phí trung bình mỗi hợp đồng | tổng `prompt_tokens`/`completion_tokens` theo phiên |
| p50/p95 thời gian theo provider/bước | `latency_ms` (script `evaluation/run_latency.py` sẽ đọc thêm trường này) |
| So `compact` với `vision_pages` (mục 3.10 review) | cùng script, cùng bộ ảnh |
| Màn hình tiến độ: "đang chuyển sang dịch vụ dự phòng" | bản ghi `outcome != accepted` mới nhất |

## 4. Cần Hưng xác nhận

1. Tên và ý nghĩa các trường ở mục 1 (đặc biệt `step`, `phase`).
2. Cách client trả `usage` lên `FallbackLLM` (giá trị trả về phụ hay `last_call`).
3. Ai tạo `contracts/llm_metrics.py`: đề xuất Hưng tạo trong PR #11 vì đang sửa `fallback.py` và
   `budget.py`; Lộc nối vào `Session` và script đo sau khi PR merge.

## 5. Trạng thái sau khi gộp PR #11 vào `fix/known-issues` (02/12/2026)

Đã triển khai theo hướng đơn giản hơn mục 1–2, dùng lại hạ tầng `platform/llm/budget.py` của Hưng
thay vì tạo `contracts/llm_metrics.py`:

| Trường đề xuất | Đã có | Ghi chú |
|---|---|---|
| `step` | ✅ | `read_page`, `extract`, `extract_facts` (đặt qua `budget.llm_step`) |
| `model`, `outcome`, `ms` | ✅ | `ms` = thời gian một lượt thử một provider (gồm HTTP nội bộ của lượt đó) |
| `fallback_index` | ✅ | Vị trí của provider trong chuỗi |
| `phase` | ✅ | `ok` \| `request` \| `response` \| `validate` (`budget.phase_for`) |
| `prompt_tokens`, `completion_tokens` | ✅ | Từ `usage`; provider không trả thì `null` |
| `reasoning_tokens` | ✅ | OpenAI `completion_tokens_details`, Gemini `thoughtsTokenCount` |
| `call_id`, `attempt`, `started_at`, `images`, `request_bytes`, `finish_reason` | ❌ | Chưa cần cho benchmark; thêm khi làm màn chẩn đoán |

Nơi lưu: `ExtractionResult.meta.llm_metrics` (bước dữ kiện / luồng compact) và
`PageReading.reader_metrics` (từng trang, `vision_pages`). `evaluation/run_latency.py` tổng hợp
token trung bình mỗi hợp đồng và số lượt theo `phase`. Chưa đo cho `clause_analysis` và `chat`.
