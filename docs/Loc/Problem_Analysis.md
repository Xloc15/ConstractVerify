# Phân tích vấn đề và hướng giải quyết — 02/12/2026

- Đầu vào: `docs/Loc/Problem.md`.
- Nhánh: `fix/known-issues`. Tài liệu chỉ phân tích, **chưa sửa code**.
- Căn cứ: đọc code backend (`pipeline/`, `platform/llm/`, `modules/extraction`,
  `modules/clause_analysis`, `modules/confirm`) và frontend (`UploadScreen`, `ConfirmScreen`,
  `ReportScreen`, `components/confirm/*`).
- Lưu ý: chẩn đoán lỗi AI ở mục A1 suy ra từ việc đọc code, **chưa có log chạy thật**. Cần làm
  bước đo (A1, bước 1) để khẳng định.

## Trạng thái khắc phục — cập nhật 02/12/2026

Áp dụng cho phần **A. Vấn đề hệ thống** (phần B UI/UX tạm hoãn). Code nằm ở PR #12
(`fix/known-issues`, đã gộp PR #11 của Hưng). Ký hiệu: ✅ đã khắc phục · 🟡 một phần · ⏳ chưa làm
· ❌ không làm (đổi hướng).

| Mục | Trạng thái | Đã làm | Còn lại |
|---|---|---|---|
| A1. Token và lỗi AI | 🟡 | Số đo mỗi lượt gọi (step, phase, token, thời gian); chế độ `vision_pages`; gỡ OCR local | Benchmark API thật; nới kiểm tra trang; đổi thứ tự model; giảm ảnh |
| A2. Số liệu hiệu năng | 🟡 | Timings 11 bước theo phiên + API; `run_latency.py` p50/p95 | Số liệu API thật; extraction chạy nền |
| A3. XAI hệ thống | 🟡 | Vết đánh giá, khoản bị loại kèm lý do, mọi câu trích, provenance, trạng thái duyệt luật, XAI đầu vào (Hưng), `run.py` | bbox, lý do LLM #2, câu phản thực tế, hiển thị trên UI |
| A4. Lịch sử, chatbot, tài khoản | 🟡 | ADR 0004 đã chốt; chatbot theo hợp đồng (backend) | UI chatbot; đăng nhập, DB, lịch sử |
| A5. Mở rộng, web search | ✅ | Đã phân tích, chốt hoãn sau cuộc thi | — |
| A6. Phần "3. Kết quả" | ✅ | `ReportScreen` đã dựng (Hưng) | — |

Lỗi tồn đọng khác đã sửa trong cùng đợt: kết luận "An toàn" khi còn ghi chú cần làm rõ
(→ `NEEDS_CLARIFICATION`), V9–V12 của review 28/11.

---

## Mục lục

- [A. Vấn đề hệ thống](#a-vấn-đề-hệ-thống)
  - [A1. Tốn token và lỗi dịch vụ AI](#a1-tốn-token-và-lỗi-dịch-vụ-ai)
  - [A2. Hiệu năng: chưa có số liệu theo từng module](#a2-hiệu-năng-chưa-có-số-liệu-theo-từng-module)
  - [A3. XAI ở tầng hệ thống (trọng tâm)](#a3-xai-ở-tầng-hệ-thống-trọng-tâm)
  - [A4. Lịch sử hợp đồng, chatbot, tài khoản](#a4-lịch-sử-hợp-đồng-chatbot-tài-khoản)
  - [A5. Mở rộng loại hợp đồng và web search](#a5-mở-rộng-loại-hợp-đồng-và-web-search)
  - [A6. Phần "3. Kết quả" chưa có gì](#a6-phần-3-kết-quả-chưa-có-gì)
- [B. Vấn đề UI/UX](#b-vấn-đề-uiux)
- [C. Thứ tự đề xuất](#c-thứ-tự-đề-xuất)

---

## A. Vấn đề hệ thống

### A1. Tốn token và lỗi dịch vụ AI — 🟡 một phần

> Problem.md: "Usage của Fosta: hôm nay 31 request · 1,38M token; 7 ngày 41 request · 1,71M token.
> Tần suất lỗi rất lớn." / "Schema trả về có phải JSON không? Lỗi ở bước gửi request hay bước nhận
> response?"

Mục này nên làm trước vì nó kéo theo chuyện chậm (A2) và trải nghiệm chờ (B3).

#### Con số

1,71M token / 41 request ≈ **42.000 token mỗi request**. Mức này quá cao cho một hợp đồng tối đa
5 trang.

#### Nguyên nhân tìm thấy trong code

| # | Nguyên nhân | Vị trí | Chiều |
|---|---|---|---|
| 1 | Mỗi lần gọi gửi nguyên JSON Schema của `VisionExtraction` vào prompt: **15.510 ký tự (~5k token)** | `platform/llm/providers/chat_compatible.py::_schema_instruction` | Vào |
| 2 | Ảnh gửi `detail: "high"`, cạnh dài tới 2000px, nên mỗi trang tốn nhiều tile | `chat_compatible.py::_messages`, `modules/ingest/images.py` (`thumbnail((2000, 2000))`) | Vào |
| 3 | Prompt bắt **chép toàn bộ văn bản hợp đồng** vào `clauses`, cộng `quote` nguyên văn cho mọi trường | `modules/extraction/prompts/extract.v1.md` | **Ra, phần nặng nhất** |
| 4 | Model `gpt-6-*` của Fosta có thể là model suy luận, tính cả token suy nghĩ ẩn; code không đặt `reasoning_effort` | `platform/llm/providers/presets.py` | Ra (ẩn) |
| 5 | Output sai schema thì gọi lại **cả request** kèm feedback, nên một lỗi nhân đôi token | `modules/extraction/service.py` (vòng 2 attempt), tương tự `clause_analysis` | ×2 |
| 6 | Client timeout trong khi Fosta vẫn chạy xong và vẫn tính tiền | `LLM_TIMEOUT_S` (mặc định 60s), `FOSTA_TIMEOUT_S` | Mất token, không có kết quả |
| 7 | `clause_analysis` gửi lại toàn bộ text điều khoản (đã có từ bước extraction) | `modules/clause_analysis/service.py::build_prompt` | Vào |

Số đo phụ trợ (chạy trên máy dev):

- `VisionExtraction` schema: 15.510 ký tự.
- `ClauseAnalysisOutput` schema: 841 ký tự.
- Kho luật: 13 đoạn, tổng 3.542 ký tự. 14 bẫy.
- Từ điển nhận diện gửi kèm prompt extraction: 561 ký tự.

→ Chi phí chủ yếu nằm ở **extraction** (ảnh, schema, output chép toàn văn), không phải RAG.

#### Lỗi ở bước request hay bước response?

Chưa trả lời được bằng số liệu, vì log chỉ ghi `code` rải rác, không tổng hợp. Trong code có hai
nhóm lỗi:

**Nhóm 1 — lỗi ở bước gửi request** (ánh xạ trong `providers/openai.py::_error_for`):

- `LLM_TIMEOUT`, `LLM_RATE_LIMITED` (429), `LLM_CONNECTION_ERROR`, `LLM_API_ERROR` (5xx),
  `LLM_AUTH_ERROR`, `LLM_BAD_REQUEST`.
- `FallbackLLM` đưa bên lỗi vào cooldown (`COOLDOWN_S`) rồi chuyển bên sau.

**Nhóm 2 — response về được nhưng không dùng được:**

- `pydantic.ValidationError`: JSON đúng cú pháp nhưng sai schema (schema có `extra="forbid"` và
  nhiều validator chặt). `FallbackLLM` chuyển bên sau, không cooldown.
- `LLM_OUTPUT_TRUNCATED`: `finish_reason == "length"`, output quá dài bị cắt (liên quan nguyên
  nhân #3).
- `LLM_NO_OUTPUT`: nội dung rỗng.
- **Đáng nghi nhất:** điều kiện trong `modules/extraction/service.py`:

  ```python
  represented = {page for clause in raw.clauses for page in clause.pages}
  if represented != allowed_pages:
      raise ValueError("Invalid clause page")
  ```

  Chỉ cần một trang không có clause nào (trang chỉ có chữ ký, trang trắng, hoặc LLM gộp nội dung
  sang trang khác) là cả lần trích xuất bị coi là lỗi, retry, rồi báo
  `EXTRACTION_SCHEMA_INVALID`. Đây có thể là một nguồn lỗi lớn.

#### Schema trả về có phải JSON không?

- Fosta, Gemini, Groq đang dùng `json_mode="json"` (`presets.py`): API gửi
  `response_format={"type": "json_object"}`, chỉ đảm bảo output **là JSON hợp lệ**, **không ép
  đúng schema**. Schema chỉ nằm trong prompt; Pydantic mới kiểm tra sau.
- Vì vậy "JSON đúng cú pháp nhưng sai schema" là chuyện bình thường, nhất là với schema lồng nhiều
  tầng như `VisionExtraction`.
- Chế độ `schema` (strict `json_schema`) chặt hơn, nhưng không phải bên nào cũng hỗ trợ, và schema
  lồng sâu/có `anyOf`/pattern có thể bị từ chối (`LLM_BAD_REQUEST`).
- `_extract_json` đã gỡ được code fence và cắt từ `{` đầu tới `}` cuối, nên lỗi "không phải JSON"
  ít khả năng là nguyên nhân chính.

#### Hướng giải quyết (theo thứ tự)

1. ✅ **Đo trước khi sửa.** *(Đã làm: `budget.event` ghi step/phase/fallback_index/token; lưu ở `meta.llm_metrics` và `reader_metrics`; tổng hợp trong `run_latency.py`. Chưa chạy với API thật.)*
   - Mỗi lần gọi LLM ghi một dòng log có cấu trúc: `provider`, `model`, `schema`,
     `phase` (`request` | `parse` | `validate` | `page_check`), `latency_ms`,
     `usage.prompt_tokens`, `usage.completion_tokens`, `reasoning_tokens` (nếu có),
     `attempt`, `finish_reason`.
   - Viết script (ví dụ `evaluation/run_llm_health.py`) chạy 3–5 hợp đồng mẫu × mỗi provider,
     xuất bảng: tỉ lệ lỗi theo phase, token vào/ra trung bình, p50/p95 latency.
   - Chỉ cần bảng này là trả lời dứt điểm câu hỏi "lỗi ở request hay response".
2. ⏳ **Nới điều kiện kiểm tra trang.** *(Chưa làm: `page_coverage` trong `extraction/service.py` vẫn chặt.)* Trang không có clause → ghi cảnh báo (và đánh dấu trang đó
   trong `coverage`), không đánh lỗi cả lần trích xuất.
3. 🟡 **Giảm token:** *(Schema rút gọn `compact` có từ PR #10; `vision_pages` thêm che PII, cache trang, ngân sách. Chưa giảm ảnh, chưa đặt `reasoning_effort`.)*
   - Rút gọn schema gửi đi: bỏ `description` dài, bỏ trường code tự tính được.
   - Giới hạn `quote` khoảng ≤150 ký tự.
   - Giảm ảnh xuống ~1600px hoặc dùng `detail: "auto"`; đo lại độ chính xác trước khi chốt.
   - Đặt `reasoning_effort` thấp/tắt nếu provider hỗ trợ.
   - Retry gửi kèm feedback ngắn gọn, không cần gửi lại phần không đổi nếu provider hỗ trợ cache
     prompt.
4. ✅ **Tách đôi bước extraction:** *(Chế độ tùy chọn `vision_pages`: Vision chép từng trang song song, bước dữ kiện chạy trên `TEXT_LLM`. Mặc định vẫn `compact` cho tới khi có benchmark.)*
   - Bước 1 — Vision LLM chỉ chép chữ: OCR thành text theo trang. Output là text thuần, không lỗi
     schema.
   - Bước 2 — model chữ nhanh, rẻ (Groq) dựng JSON có cấu trúc từ text.
   - Lợi ích: bước dễ lỗi nhất chạy trên model rẻ; retry rẻ; có kết quả từng phần (text từng
     trang) để hiển thị tiến độ (B3).
5. ⏳ **Đổi thứ tự model.** *(Chưa làm: `.env.example` vẫn để Fosta đứng đầu `VISION_LLM`; chờ benchmark.)*
   - Đưa Fosta khỏi vị trí đầu của `VISION_LLM`: chính `.env.example` ghi Fosta mất 75–90 giây
     mỗi hợp đồng, và đây là cổng trung gian bán lại model.
   - Dùng Gemini Flash(-Lite) trước.
   - Đổi sang model nhỏ hơn là hợp lý, **nhưng phải so độ chính xác trích xuất** bằng
     `evaluation/run_extraction.py` (đã có) trước khi chốt.

---

### A2. Hiệu năng: chưa có số liệu theo từng module — 🟡 một phần

> Problem.md: "Tốc độ đọc và phân tích hợp đồng khá lâu, không có số liệu thời gian cụ thể. Cần một
> bộ số liệu đo tốc độ xử lý ở từng module."

#### Hiện trạng

- Đã có `platform/observability/logging.py::timed()` đo từng module (`ingest`, `extraction`,
  `confirm`, `rule_engine`, `clause_analysis`), ghi `duration_ms` vào log JSON.
- Thiếu: số liệu chỉ nằm trong log, không tổng hợp; không đo ở mức từng lần gọi LLM / từng lần
  retry / từng provider trong chuỗi fallback; `aggregate`, `explain`, `output_guard` chưa bọc
  `timed()`.
- `POST /sessions/{id}/extraction` là request **đồng bộ**, giữ kết nối suốt thời gian LLM chạy
  (~90 giây với Fosta). Proxy hoặc trình duyệt có thể cắt kết nối, và frontend không có cách biết
  tiến độ.

#### Ước lượng từ code

| Module | Loại xử lý | Ước lượng |
|---|---|---|
| `ingest` | Pillow, đo chất lượng | < 1 giây |
| `extraction` | Vision LLM | **60–90+ giây, chiếm gần hết thời gian** |
| `classify` | Code thuần | mili giây |
| `clause_analysis` | Text LLM, chạy nền song song | vài–vài chục giây (ẩn sau bước Confirm) |
| `confirm` | Code thuần | mili giây |
| `rule_engine`, `aggregate`, `explain`, `output_guard` | Code thuần (explain có thể dùng LLM nếu `EXPLAIN_USE_LLM=true`) | mili giây |

→ Tối ưu nên dồn vào extraction (A1). Thiết kế cho `clause_analysis` chạy nền song song với lúc
người dùng kiểm tra số liệu là tốt, nên giữ.

#### Hướng giải quyết

1. ✅ Mỗi phiên lưu `timings: [{step, started_at, ms, provider, attempt, tokens_in, tokens_out, ok}]`.
   Trả về trong snapshot/report (phần `meta`). Màn tiến độ (B3) dùng chính dữ liệu này.
2. ✅ Bọc `timed()` cho cả `aggregate`, `explain`, `output_guard`; đo từng lần gọi LLM trong
   `FallbackLLM`.
3. ✅ Script `evaluation/run_latency.py`: chạy các case mẫu, xuất **p50/p95 theo từng module và từng
   provider** thành bảng Markdown/JSON để đưa vào tài liệu dự thi.
4. ⏳ Đổi extraction sang **job bất đồng bộ**: `POST /extraction` trả `202` ngay, chạy trong executor;
   frontend poll `GET /extraction` (đã có cơ chế poll 1,2 giây trong `ConfirmScreen`) hoặc nhận SSE.

---

### A3. XAI ở tầng hệ thống (trọng tâm) — 🟡 một phần (backend)

> Problem.md: "Cuộc thi nhấn mạnh Explainable AI (XAI). Tìm hiểu các phương án để hệ thống có thêm
> nhiều XAI."

#### Nền XAI đã có (nên là thông điệp chính khi thuyết trình)

- **"LLM chỉ đọc, kết luận do luật kiểm chứng được":** LLM #1 chỉ trích xuất, LLM #2 chỉ phân
  loại điều khoản theo danh mục bẫy; kết luận cuối do `rule_engine` + `aggregate` (code thuần).
- Mỗi trường trích xuất có `evidence` (trang, `clause_id`, `quote` nguyên văn), `status`
  (`found` / `not_stated` / `unreadable` / `ambiguous`), `confidence`.
- Người dùng xác nhận/sửa số liệu trước khi phân tích (human-in-the-loop).
- `Finding` có `rule_id`, `trap_code`, `legal_basis` (chunk luật), `confidence`, `action`.
- `CalculationResult`: dòng tiền, lãi thực (XIRR), vùng lãi, `zone_depends_on`.
- `AggregatedResult.coverage`: số bẫy đã kiểm / bỏ qua kèm lý do; `branch_status`.
- `output_guard` kiểm tra lại mọi con số và trích dẫn trong báo cáo.

Phần lớn những thứ này **chưa được đưa ra giao diện** (xem A6, B2).

#### Những gì nên bổ sung

| Hướng XAI | Cách làm | Ghi chú |
|---|---|---|
| ❌ **Chỉ đúng chỗ trên ảnh** (cách dùng OCR local không còn phù hợp sau khi chốt Vision; cần cách khác) | `bbox` hiện luôn `null` (prompt ghi "bbox luôn null"). Chạy OCR cục bộ (PaddleOCR hoặc Tesseract `vie`) lấy toạ độ từng từ, dò `quote` (fuzzy match) để ra bbox. | Không phụ thuộc LLM, không tốn token. |
| ⏳ **Lý do của LLM #2** (đã có bước `LLM_CLAUSE_MATCH` trong trace, chưa có câu lý do) | Thêm trường `reason` ngắn (≤2 câu) vào `ClauseFindingRaw`. `aggregate` kiểm tra `quote` có thật sự nằm trong text của `clause_id` đó (grounding check). | Đo được tỉ lệ grounding. |
| ✅ **Vết suy luận của luật** (`Finding.trace`) | Mỗi finding của `rule_engine` trả `params`: điều kiện, giá trị đầu vào, ngưỡng, kết quả. Ví dụ: "Lãi thực 87%/năm > trần 20%/năm × 5". | `Finding.params` đã có, cần chuẩn hoá. |
| ⏳ **Phản thực tế / độ nhạy** (số liệu `sensitivity` đã có, chưa dựng câu) | Từ `zone_depends_on`: "Nếu phí m2 được hoàn lại thì lãi thực còn X%, kết luận đổi thành ...". Chạy lại `rule_engine` với giả định thay đổi (code thuần, rẻ). | Kiểu giải thích được giám khảo XAI đánh giá cao. |
| 🟡 **Nguồn gốc từng con số** (có ở màn Xác nhận nhờ XAI đầu vào của Hưng) | Gắn nhãn: *AI đọc* / *Bạn đã sửa* / *Hệ thống tính*. So `extraction` với `confirmed` là biết. | |
| 🟡 **Giải thích phần chưa kiểm** (`coverage` có trong báo cáo, chưa hiển thị) | Từ `coverage`: "Đã kiểm 12/14 dấu hiệu; 2 dấu hiệu chưa kiểm vì thiếu ngày giải ngân". | Giải thích "âm" — tránh người dùng hiểu nhầm là an toàn. |
| ⏳ **Độ tin cậy dễ hiểu** | Hiển thị theo mức (Chắc chắn / Cần xem lại / Không đọc được), không hiện số thô. | |
| ✅ **Trạng thái căn cứ pháp lý** (`provenance.rules_review_status`, câu trace khi quy tắc chưa duyệt) | Hiện rõ rule/chunk `verified: false` là "chưa được chuyên gia xác minh" (đúng ADR 0002). | Minh bạch giới hạn. |
| ✅ **Đo lường để chứng minh** (`evaluation/run.py`) | `evaluation/run.py`: grounding rate, recall bẫy, tỉ lệ báo oan trên 12 case. | Bằng chứng định lượng cho XAI. |

---

### A4. Lịch sử hợp đồng, chatbot, tài khoản — 🟡 một phần

> Problem.md: "Muốn bổ sung xem lịch sử hợp đồng đã phân tích và chatbot trao đổi về hợp đồng đang
> phân tích → cần phân quyền, xác minh tài khoản → cần sửa kiến trúc."

#### Hiện trạng

- `platform/storage/sessions.py`: phiên lưu trên thư mục temp, TTL 30 phút
  (`SESSION_TTL_MIN`), xoá sạch thư mục khi khởi động.
- Không có người dùng; ai có `session_id` là truy cập được (capability URL).
- Sản phẩm đang hứa với người dùng là "không lưu, có thể xóa dữ liệu" (`vi.upload.sessionNotice`,
  consent ở màn Upload).

#### Thay đổi kiến trúc

1. ⏳ **Database:** SQLite khi phát triển, Postgres khi chạy thật (SQLAlchemy + Alembic).
   - `users`
   - `analyses`: `user_id`, `created_at`, `Report`, `confirmed`, `extraction` (đã che PII), ảnh
     lưu **tuỳ chọn** và mã hoá.
   - `chat_messages`: `analysis_id`, `role`, `content`, `citations`.
2. ⏳ **Xác thực:** không tự viết. Dùng thư viện (`fastapi-users`) hoặc dịch vụ ngoài (Google OAuth,
   OTP qua email). Mọi route `/api/sessions/*` kiểm tra quyền sở hữu.
3. ✅ **Giữ chế độ khách làm mặc định** để không phá lời hứa quyền riêng tư. Nút "Lưu vào lịch sử"
   yêu cầu đăng nhập và có checkbox đồng ý riêng. Có nút xoá từng bản ghi.
4. ✅ **Chatbot theo hợp đồng:** *(Backend xong; trả lời một lần, không stream vì phải kiểm nguồn và số trước khi hiện — ADR 0004 §6.)*
   - Ngữ cảnh: `Report`, `confirmed`, `clauses`, các đoạn luật đã dùng.
   - Bắt buộc trích `clause_id` / `chunk_id`; mọi con số phải lấy từ `calc`, dùng lại bộ kiểm số
     của `output_guard` (`modules/output_guard/numbers.py`).
   - Từ chối câu hỏi ngoài hợp đồng hoặc yêu cầu tư vấn pháp lý vượt phạm vi.
   - Trả lời stream qua SSE; giới hạn tần suất theo người dùng; dùng model chữ rẻ.
   - Chatbot cũng là một kênh XAI: người dùng hỏi "vì sao" và nhận câu trả lời có trích dẫn.
5. 🟡 **Tổ chức code:** *(đã có module `chat`; `auth`, `history`, `platform/db` chưa có)* module mới `auth`, `history`, `chat` và `platform/db`. Không trộn vào
   `pipeline/orchestrator.py`. Cập nhật `.importlinter` cho ranh giới mới.
6. **Job nền:** `ThreadPoolExecutor` hiện tại đủ cho MVP; nếu nhiều người dùng đồng thời thì cân
   nhắc hàng đợi (RQ/Celery/arq).

---

### A5. Mở rộng loại hợp đồng và web search — ✅ đã chốt hướng

> Problem.md: "Mở rộng hợp đồng thuê, bất động sản. Bổ sung API DeepSeek cho web search. Có thay đổi
> kiến trúc RAG ban đầu không?"

#### RAG thay đổi ít

- `modules/clause_analysis/retriever.py` hiện chỉ **lọc metadata** (`pham_vi`, `chu_de`) trên 13
  đoạn luật rồi đưa hết vào prompt.
- Khi có nhiều lĩnh vực, số đoạn tăng → cần tìm kiếm thật: BM25 hoặc embedding, kết hợp lọc theo
  `pham_vi`. Thay đổi cục bộ trong retriever và `knowledge/`.

#### Thay đổi lớn nằm ở chỗ khác

Các phần sau đều viết riêng cho hợp đồng vay:

- `contracts/extraction.py::Fields` (gốc, lãi, lịch trả, phạt...).
- `modules/rule_engine` (lãi thực, trần lãi).
- `knowledge/traps.json`, `rules.yaml`, `scope.yaml`.
- `modules/classify`, màn `ConfirmScreen`.

Mỗi loại hợp đồng cần schema trích xuất, bộ luật, bộ bẫy và màn Confirm riêng → phải đưa về dạng
**plugin theo `contract_type`** (đăng ký schema + rule_engine + knowledge + component Confirm).

#### Web search

- **Không thay RAG, và không được đưa vào đường ra kết luận**: nguồn không kiểm chứng, có thể lỗi
  thời, kết quả không lặp lại được, có rủi ro lộ nội dung hợp đồng.
- Chỉ nên dùng cho:
  - (a) Tra pháp nhân / giấy phép của bên cho vay → hiển thị riêng ở mục "Tham khảo từ web" kèm
    URL, không ảnh hưởng `verdict`.
  - (b) Bổ sung kho luật **offline**, có người kiểm duyệt trước khi vào `knowledge/`.
- Query gửi đi không chứa thông tin cá nhân (tên, CCCD, SĐT, số tài khoản).
- **Cần kiểm tra lại:** API DeepSeek có thật sự hỗ trợ web search không. Theo hiểu biết hiện tại,
  tính năng tìm web nằm ở ứng dụng chat của DeepSeek, không có trong API. Nếu đúng vậy thì cần dịch
  vụ search riêng (Tavily, Brave Search API, Google Programmable Search...).

#### Khuyến nghị

Làm xong và làm chắc phạm vi hợp đồng vay cho cuộc thi trước. Chỉ thiết kế sẵn điểm mở rộng
(`contract_type`), chưa mở rộng ngay.

---

### A6. Phần "3. Kết quả" chưa có gì — ✅ đã khắc phục

- `frontend/src/screens/ReportScreen.tsx` mới là stub:

  ```tsx
  export default function ReportScreen() {
    return <main>ReportScreen</main>;
  }
  ```

  → Bấm "Xem báo cáo" ra trang trắng chỉ có chữ "ReportScreen" (đúng như Problem.md mô tả).
- Backend đã sẵn sàng: `GET /api/sessions/{id}/report` trả object `Report` đầy đủ
  (`contracts/report.py`), có `POST /report/retry`; `frontend/src/content/sample-report.json` có
  dữ liệu mẫu để dựng giao diện.
- **Đây là việc ưu tiên số 1 về giao diện**, vì phần thể hiện XAI (B2) nằm ở màn này.
- Cần xử lý các trạng thái: đang chờ `clause_analysis` (tới `CLAUSE_TIMEOUT_S`), nhánh điều khoản
  `timeout`/`error` (vẫn hiện kết quả phần tính toán + nút "Thử lại"), `out_of_scope`.

---

## B. Vấn đề UI/UX

### B1. Màu sắc và khoảng trắng

> Problem.md: "Màu trắng chủ đạo, hơi đơn điệu, nhiều khoảng trống, nhìn lâu thấy chói; vẫn phải
> nghiêm túc."

- **Nền trang** dùng trắng ngà hoặc xám rất nhạt (ví dụ `#F6F7F9`); **thẻ nội dung** dùng trắng.
  Chỉ riêng việc tách hai lớp nền này đã giảm chói đáng kể.
- **Màu chủ đạo** xanh navy (tin cậy, pháp lý). Thêm **một màu nhấn tiết chế** (teal hoặc vàng
  đồng) cho nút chính, bước hiện tại, liên kết.
- **Màu ngữ nghĩa** xanh / vàng / đỏ **chỉ** dùng cho mức rủi ro → màu cũng là một kênh giải thích
  (XAI).
- **Lấp khoảng trống bằng nội dung có ích** thay vì trang trí:
  - Cột bên hiển thị ảnh hợp đồng (màn Confirm, Report).
  - Thanh các bước (stepper) cố định ở đầu.
  - Thẻ "Vì sao cần bước này?" ngắn.
  - Hình minh hoạ nét mảnh (giấy tờ, cán cân) ở trang chủ và trạng thái rỗng.
- Đối chiếu với token màu trong `docs/Design.md` để giữ đồng bộ; khai báo màu dạng biến CSS để đổi
  một chỗ.

### B2. Thể hiện XAI trên giao diện (màn Kết quả)

Bố cục đề xuất, từ trên xuống:

1. **Kết luận** (verdict) với màu ngữ nghĩa, kèm dòng "Vì sao?" lấy từ `verdict_reason_code` +
   `verdict_reason_params`.
2. **Thanh so sánh trực quan:** lãi thực vs trần luật (vạch 20%/năm, các vùng), từ
   `ReportNumbers`.
3. **Danh sách finding**, mỗi finding là một thẻ:
   - Câu trích nguyên văn (`locations[].quote`).
   - Nút "Xem trên ảnh" → mở ảnh trang, tô vùng `bbox` (khi có, xem A3).
   - Phép tính từng bước (`calc_text`).
   - Căn cứ luật (`citations`), mở rộng để xem toàn văn, ghi rõ trạng thái xác minh.
   - Câu hỏi nên hỏi bên cho vay (`questions_for_lender`).
   - Nguồn: "Phát hiện bởi luật R-xx" / "AI đọc điều khoản, đã đối chiếu".
4. **Bảng dòng tiền** (`ReportCashFlow`) và bảng chi phí (`ReportCostItem`), mỗi số có nhãn nguồn
   gốc.
5. **"Hệ thống đã kiểm gì / chưa kiểm gì"** từ `coverage`.
6. **Thuật ngữ** (`glossary`) và **miễn trừ trách nhiệm** (`disclaimer`).

### B3. Màn hình chờ "Đang đọc hợp đồng" (độ trễ cảm nhận)

> Problem.md: "UI chỉ ghi 'Đang đọc hợp đồng', không biết hệ thống đang làm gì, dễ làm người dùng
> reset trang."

Phụ thuộc A2 (job bất đồng bộ + `timings`). Sau đó:

- **Danh sách bước có trạng thái:**
  1. Tải ảnh ✓
  2. Kiểm tra chất lượng ảnh ✓
  3. AI đọc hợp đồng — *đã chạy 0:42 · thường mất khoảng 60–90 giây*
  4. Đối chiếu, kiểm tra dữ liệu
  5. Phân loại bên cho vay
- **Báo trung thực theo thời gian thực**: "Dịch vụ AI chính phản hồi chậm, đang chuyển sang dịch vụ
  dự phòng..." (lấy từ sự kiện fallback trong `FallbackLLM`). Người dùng biết hệ thống vẫn chạy.
- Ảnh thu nhỏ các trang kèm hiệu ứng quét.
- Nếu tách extraction (A1, bước 4): hiện dần chữ đọc được của từng trang.
- Thời gian ước tính lấy từ p50 đo thật (A2), không ghi cứng.
- Khi lỗi: nói lỗi ở bước nào, nút "Thử lại bước này", giữ nguyên ảnh đã tải (không bắt tải lại).
- Cảnh báo `beforeunload` khi đang xử lý để tránh người dùng vô tình tải lại trang.

### B4. Màn "Kiểm tra số liệu": lựa chọn "Đã nằm trong một trường"

> Problem.md: "Người dùng không hiểu các trường để chọn. Đưa mục hệ thống gợi ý lên đầu."

#### Hiện trạng

Trong `ConfirmScreen.tsx`, mỗi số tiền chưa giải thích (`unaccounted_amounts`) có 3 lựa chọn mang
tính kỹ thuật: `ignore` / `part_of_field` / `add_as_money_item`. Chọn `part_of_field` thì phải chọn
tiếp một "trường" (`fields.principal_stated`, `fields.amount_received`, `fields.interest`,
`fields.repayment`).

#### Đề xuất: một câu hỏi bằng lời thường

> **Số tiền "500.000đ" ở trang 2 là gì?** *(câu trích được tô sáng)*
>
> - ⭐ **Gợi ý:** Là một kỳ trả nợ *(vì bằng đúng số tiền mỗi kỳ trong lịch trả)*
> - Là tiền gốc / tiền thực nhận
> - Là tiền lãi
> - Là một khoản phí riêng → mở form khoản phí
> - Không phải khoản phải trả (số tài khoản, ví dụ minh hoạ...) → ghi lý do (tuỳ chọn)

- Mỗi lựa chọn ánh xạ ngầm về `action` + `field` cũ → **không cần đổi API**.
- **Gợi ý tính bằng code thuần:** so số tiền với gốc, tiền nhận, số tiền từng kỳ, tổng lãi; dò từ
  khoá trong `context` ("phí", "lãi", "kỳ", "cọc"...). Gợi ý đặt lên đầu, có lý do đi kèm, nhưng
  người dùng **vẫn phải bấm chọn**.

#### Áp dụng tương tự cho `MoneyItemEditor`

- Giá trị AI đọc được đặt đầu danh sách, kèm nhãn "AI đọc được".
- Thu gọn các khoản AI đã chắc chắn; chỉ mở sẵn ô đang `unknown` / `unclear`.
- Mỗi câu hỏi có dòng giải thích ngắn vì sao cần biết (ví dụ "Phí bắt buộc sẽ được tính vào lãi
  thực").

### B5. Thông báo lỗi bằng ngôn ngữ kỹ thuật

> Problem.md: "Hệ thống báo 'Dữ liệu còn thiếu: fields.repayment, money_items[m3]'... Bấm 'Xem báo
> cáo' nhảy qua trang trắng. Thông báo lỗi dùng code thuần, không cần LLM."

#### Hiện trạng

- `ConfirmScreen.tsx` in thẳng đường dẫn kỹ thuật:
  `{data.confirmed.unresolved.map(u => u.field).join(", ")}`.
- Link "Xem báo cáo" vẫn hiện dù còn mục chưa giải quyết; trang đích là stub (A6).

#### Hướng sửa (toàn bộ code thuần)

1. **Danh mục mã lỗi duy nhất**: `code → tiêu đề, mô tả, cách khắc phục`, tiếng Việt. Dùng chung
   cho backend (`AppError`) và frontend (sinh ra file TS như `types.gen.ts`).
2. **Ánh xạ đường dẫn trường → tên dễ hiểu:** `knowledge/templates/report.vi.yaml` đã có bảng
   "đường dẫn trường → tên hiển thị", tận dụng được ngay. Ví dụ:
   - `fields.repayment` → "Lịch trả nợ"
   - `money_items[m3]` → "Khoản 'Phí thẩm định hồ sơ' (khoản thứ 3)" (lấy `label_in_contract`)
3. **Ô tổng hợp lỗi ở đầu trang** (kiểu GOV.UK error summary): bấm từng mục → cuộn tới ô tương ứng
   và đặt focus; ô đó có viền đỏ và dòng lỗi ngay dưới.
4. **Chặn "Xem báo cáo"** khi còn mục bắt buộc chưa điền; nút ghi rõ "Còn 2 mục cần bổ sung".

---

## C. Thứ tự đề xuất

| Ưu tiên | Việc | Mục | Trạng thái (02/12) |
|---|---|---|---|
| **P0** | Đo LLM theo phase và token; script health check | A1.1, A2 | ✅ công cụ xong, chưa chạy API thật |
| **P0** | Nới điều kiện kiểm tra trang; đổi thứ tự model (Fosta xuống sau) | A1.2, A1.5 | ⏳ |
| **P0** | Danh mục mã lỗi, thông báo lỗi dễ hiểu, chặn "Xem báo cáo" khi thiếu dữ liệu | B5 | (UI/UX, tạm hoãn) |
| **P0** | `ReportScreen` bản cơ bản | A6 | ✅ |
| **P1** | Giảm token; tách extraction thành bước chép chữ (Vision) + dựng JSON | A1.3, A1.4 | 🟡 `vision_pages` (tùy chọn) |
| **P1** | Extraction bất đồng bộ + màn tiến độ | A2.4, B3 | ⏳ |
| **P1** | XAI: bbox, lý do LLM #2, vết suy luận, phản thực tế, coverage, nhãn nguồn gốc | A3, B2 | 🟡 vết suy luận, provenance, khoản bị loại |
| **P1** | UX màn Confirm (câu hỏi bằng lời thường, gợi ý) | B4 | (UI/UX, tạm hoãn) |
| **P1** | Màu sắc, bố cục | B1 | (UI/UX, tạm hoãn) |
| **P2** | Database, tài khoản, lịch sử, chatbot | A4 | 🟡 chatbot backend xong |
| **P3** | Plugin `contract_type`, mở rộng loại hợp đồng, web search | A5 | ✅ chốt hoãn |
