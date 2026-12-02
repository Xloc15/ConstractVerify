# Bàn giao phần Hưng — Scan → dữ liệu đã xác nhận

Ngày: 27/11/2026. Nhánh: `hung/scan-extract-confirm`.

## Phạm vi thực hiện

Đã cài đặt 4 module của Hưng: `ingest`, `extraction`, `classify`, `confirm`; provider
OpenAI Vision; ScanScreen/ConfirmScreen; các route thuộc Hưng; schema, knowledge,
fixture và công cụ đánh giá trích xuất. Các file shared contracts cần Lộc review.

Theo lựa chọn của Hưng, **không cài đặt pipeline/storage/knowledge loader/LLMClient
của Lộc; không cài đặt rule_engine, clause_analysis, aggregate, explain, output_guard
hoặc ReportScreen**. Vì thế chưa có luồng ứng dụng hoàn chỉnh từ ảnh đến báo cáo.
Không coi lỗi 503 do chưa nối pipeline là kết quả phân tích thành công.

## Kiểm thử local

Từ `backend/` (Python 3.12 trở lên):

```powershell
uv sync --locked
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
$env:PYTHONUTF8 = '1'
uv run lint-imports
```

Từ `frontend/`:

```powershell
npm ci
npm run build
npm test
npm run dev
```

Từ repo root, với môi trường backend đã tạo:

```powershell
backend/.venv/Scripts/python evaluation/run_extraction.py --mode replay
backend/.venv/Scripts/python scripts/export_intake_openapi.py
```

Sau export schema, từ `frontend/` chạy:

```powershell
npx openapi-typescript openapi.hung.json -o src/api/types.gen.ts
```

`types.gen.ts` là file sinh từ OpenAPI, không sửa tay. File OpenAPI này phản ánh các
route hiện có, chưa phải API đầy đủ của phần Lộc.

Chạy Vision thật: đặt `VISION_LLM` (vd. `gemini:<model>, groq:<model>`) và key tương ứng như `GEMINI_API_KEY` — xem `.env.example`
trong môi trường rồi chạy `evaluation/run_extraction.py --mode real`. Không đưa key
vào frontend, git hoặc log. Model phải hỗ trợ ảnh và structured output. Provider dùng
[Responses API structured output](https://developers.openai.com/api/docs/guides/structured-outputs)
và [image input](https://developers.openai.com/api/docs/guides/images-vision), `store=False`.
Không có key thì không tự chuyển sang trả kết quả giả dưới nhãn kết quả thật.

## Điểm Lộc cần nối

### 1. Vision client

`platform/llm/client.py` được giữ nguyên. Giao diện đề xuất riêng nằm ở
`contracts/intake.py::VisionClient`:

```python
client.model: str
client.complete(prompt=..., images=[absolute_local_jpeg_path],
                response_model=VisionExtraction, feedback=None) -> VisionExtraction
```

`OpenAIVisionClient(api_key=..., model=...)` đã cài đặt phương thức đó. Composition
root của Lộc khởi tạo rồi truyền vào `extraction.run`; module không tự tạo client.
Fake/replay của Lộc cần hỗ trợ cùng phương thức; test dùng client riêng của test.
Provider tắt retry SDK; extraction chỉ retry một lần khi dữ liệu không hợp lệ.
Timeout, refusal hoặc API lỗi trả `AppError`, không log response thô.

### 2. Knowledge loader

`platform/knowledge/models.py` giữ nguyên. Loader của Lộc cần gắn
`KnowledgeBase.intake: IntakeKnowledge` từ:

| Thuộc tính | Nguồn |
|---|---|
| `required_for_calculation`, `review_fields` | `knowledge/product_rules.yaml` |
| `signal_keywords` | `knowledge/scope.yaml` |
| `money_units` | `knowledge/lexicon/money_units.yaml` |
| `money_labels` | `knowledge/lexicon/money_labels.yaml` |
| `pii_patterns` | `knowledge/lexicon/pii_patterns.yaml` |
| `templates` | `knowledge/templates/extraction.vi.yaml` |

Module không đọc trực tiếp knowledge. Prompt nội bộ module được version hóa riêng.
Loader cần kiểm tra mọi mã có template và không trùng thuật ngữ giữa hai glossary.
`scope.yaml` và câu chữ liên quan pháp luật vẫn chờ Lộc và người có chuyên môn duyệt.

### 3. API → pipeline

Route đã đăng ký trong `main.py`; composition root gắn
`app.state.intake_pipeline` theo `contracts/intake_api.py::IntakePipeline`.
Không gắn thì route trả `503 INTAKE_PIPELINE_UNAVAILABLE`.

| API | Phương thức pipeline | Kết quả |
|---|---|---|
| POST `/api/sessions/{id}/pages` | `upload(id, files, order)` | `IntakeSnapshot` |
| POST `/api/sessions/{id}/extraction` | `extract(id, lender_kind)` | `IntakeSnapshot` |
| GET `/api/sessions/{id}/extraction` | `snapshot(id)` | `IntakeSnapshot` |
| POST `/api/sessions/{id}/confirm` | `confirm(id, edits)` | `IntakeSnapshot` |

Các phương thức port này đồng bộ; FastAPI chạy công việc đồng bộ ngoài event loop.
Pipeline có thể trả `extracting`, UI sẽ poll GET. `upload` nhận bytes đã giới hạn
dung lượng, không nhận đường dẫn tùy ý từ HTTP. Pipeline/storage đặt file trong thư
mục riêng của phiên, tạo `UploadedFile` nội bộ rồi gọi `ingest.run`.

API tạo phiên POST `/api/sessions` (phần Lộc) cần trả `{ "session_id": "..." }`.
Nó chưa được cài đặt trong đợt này. Storage phải xác thực phiên, TTL 30 phút, xóa
mọi upload và `normalized-*.jpg` khi hết hạn/xóa phiên. Ingest chỉ xóa những file
nó vừa tạo nếu lượt ingest thất bại; không tự xóa ảnh gốc hoặc quản lý phiên.

Giới hạn: 10 MiB tổng upload, 5 file và tối đa 5 trang sau render. `order` là hoán vị
0-based của danh sách file; các trang bên trong một PDF giữ thứ tự gốc. MVP không
chỉnh thứ tự riêng từng trang PDF. Ngưỡng mờ/lóa hiện là cấu hình thử nghiệm trên
ảnh giả; cần hiệu chỉnh bằng ảnh chụp dev trước khi nghiệm thu camera.

### 4. Confirm và dữ liệu suy ra

Chữ ký 4 hàm `run` giữ nguyên theo phân công. `confirm.run` không ghi storage.

- Pipeline kiểm tra version và cập nhật phiên bằng thao tác nguyên tử; kiểm tra
  trong module không thay thế compare-and-swap của storage khi có hai request.
- Khi `edits.lender_kind` đổi, pipeline gọi lại classify trước confirm; không bỏ qua
  `CONFIRM_RECLASSIFY_REQUIRED`. Chạy lại clause_analysis khi rule_set/lender_kind đổi.
- Khi thiếu xác nhận suy ra, confirm trả `CONFIRM_DERIVED_REQUIRED` với danh sách
  đường dẫn và giá trị xem trước trong `detail`; không tạo hoặc lưu bản đã xác nhận.
  UI cho xem trước rồi gửi lại `confirmed_derived`. Lần sửa bất kỳ xóa xác nhận cũ.
- I2 trả `CONFIRM_ACK_REQUIRED`; chỉ cho qua khi người dùng xác nhận cảnh báo cụ thể.
- Thiếu dữ liệu → `unresolved.blocks_calculation`; giá trị đã cung cấp nhưng sai
  (ngày trả trước giải ngân, thực nhận vượt gốc…) → từ chối. Không dùng 0 thay null.
- Mọi `money_item` phải có quyết định. `timing`, `frequency` được bổ sung vào
  `MoneyItemDecision`. Tiền theo % được quy ra đồng bằng Decimal/ROUND_HALF_UP.
- Phí định kỳ được đề xuất theo ngày giải ngân + n kỳ, giữ mốc cuối tháng. Ngày phí
  phải được xác nhận riêng. Hợp đồng có lịch phí khác cần mở rộng schema, không tự
  giả định rằng lịch đề xuất đúng với mọi hợp đồng.
- Nếu không đủ dữ liệu dựng lịch, người dùng nhập lịch cụ thể; module không tự tính
  tiền trả góp từ một lãi suất hoặc suy đoán phương pháp phân bổ.
- `ConfirmEdits` có `acknowledged_warnings`, `UnaccountedDecision.reason`; lưu edits
  cùng phiên để giữ quyết định giải thích khoản tiền khi người dùng mở lại.
- Phần thiếu/mâu thuẫn và các original_status được giữ để nhánh sau không nhầm dữ
  liệu người dùng bổ sung với nội dung thực sự ghi trên hợp đồng.

Hash theo JSON sort key, Decimal dạng chuỗi, không chứa version/hash. Report chỉ
hiển thị khi `input_hash` khớp bản confirmed hiện tại. Thiếu dữ liệu phải dẫn đến
trạng thái không tính được ở rule_engine, không được bỏ qua `unresolved`.

## Fixture và đánh giá

`backend/tests/fixtures/cases/` có 5 hợp đồng giả cùng ảnh sinh bằng code, response
Vision authored và extraction. Case ngoài phạm vi dùng lựa chọn credit_institution.
`classification.json`, `confirmed.json` là snapshot bàn giao của các ca được test;
case ngoài phạm vi không có confirmed. Không có `expected_analysis.json` giả: phần
này thuộc Lộc. Chỉ regenerate snapshot sau khi đối chiếu đáp án số liệu trong test.

`evaluation/run_extraction.py --mode replay` kiểm tra ingest + hậu xử lý với response
soạn sẵn. **100% replay không phải độ chính xác OCR/Vision**. Chưa có số liệu thực
nghiệm ≥90%, chưa đo thời gian API thực, chưa có ảnh chụp nghiêng/lóa/viết tay từ máy
người dùng. Tập test cuối chưa được chạy; giữ riêng để tránh dùng chỉnh prompt.

## Những việc không được coi là đã xong

- Pipeline/storage/loader và các module Việc 2–4 của Lộc.
- Chạy trọn luồng thật qua điện thoại/LAN; xóa phiên, cache và chống kết quả cũ cần
  test tích hợp sau khi có hạ tầng.
- Kiểm thử Vision API thật và đánh giá bằng ảnh chụp thực tế.
- Người duyệt pháp lý bật verified; mapping T01–T14 và các luật ưu tiên.

Các phụ thuộc này không được thay bằng response thành công giả trong app chính.


## XAI intake-v1 (2026-12-02)

Phần Hưng bổ sung `ConfirmView.fields[].explanation`, `additional_explanations`, `scope_explanations` và `ConfirmedLoanInfo.intake_explanation`. Không đổi chữ ký module hoặc quy tắc. Lộc cần đọc metadata theo cả confirmed_version và confirmed_hash, không diễn giải context_only thành xác minh pháp lý. Snapshot giải thích hết vòng đời cùng phiên. Chi tiết, giới hạn, ca test và phần việc tiếp theo: [XAI_INTAKE_V1.md](XAI_INTAKE_V1.md).

## Vision + XAI theo trang

Đã thêm chế độ vision_pages tùy chọn. Lộc review config/factory, fallback/budget/replay, contracts và nhãn nguồn ReportScreen; không đổi luật/tính toán. Chưa nghiệm thu API thật/latency. Danh sách file, cách bật, rủi ro: VISION_XAI_PAGES.md.


## Cập nhật Vision sau review PR #11 — 02/12/2026

Không còn engine OCR local/Tesseract. `compact` là Vision trực tiếp mặc định trong giai đoạn benchmark; `vision_pages` đọc ảnh song song giới hạn 1–3, ưu tiên lớp chữ PDF hợp lệ, rồi dùng TEXT_LLM trích facts. ExtractionConfig được truyền từ composition root, cache đọc trang do SessionStore sở hữu và xóa khi thay tài liệu/xóa phiên/TTL. Budget dùng chung mọi provider, bao gồm schema fallback; timeout mỗi request bị chặn theo thời gian còn lại. Không hủy kết quả hợp lệ đã hoàn tất vì quá hạn ở bước cuối.

Metadata thêm `reader_metrics` và `cache_hit`; giữ `reader_attempts` và enum `ocr` chỉ để đọc dữ liệu/replay lịch sử. Runtime mới không sinh method OCR. Không đổi luật, công thức hoặc ngưỡng verified. Xem `docs/Hung/BAO_CAO_VISION_HARDENING_2026-12-02.md`.
