# ConstractVerify: Kiến trúc module và cấu trúc repo (v2.1)

- Ngày: 27/11/2026 (v2.1: `clause_analysis` khởi động sau `classify`; ghi object dữ liệu trên từng mũi tên của luồng. v2.2: schema và enum chuyển sang `ConstractVerify_Data_Contracts.md`; cập nhật classify, confirm, rule_engine, clause_analysis, aggregate theo bản review)
- Thay thế bản v1 (bản chia theo `core/` + adapter). Bản này chia module **theo luồng xử lý** đã thống nhất.
- Kiến trúc: **modular monolith** (nguyên khối chia module). Backend là 1 ứng dụng FastAPI, frontend là 1 ứng dụng web riêng, chung một repo.

---

## 1. Tổng quan luồng

```
[Frontend: UploadScreen]
        │  ảnh/PDF + lender_type (loại bên cho vay người dùng chọn)
        ▼
 0. ingest (code)
        │  PageSet
        ▼
 1. extraction (LLM #1)
        │  ExtractionResult
        ▼
 2. classify (code)
        ├── Classification (out_of_scope) ──► Dừng sớm: báo cáo ❓ ──► [Frontend: ReportScreen]
        │
        ├── clauses + Classification (in_scope / needs_verification) ──┐
        │                                                               ▼
        │  ExtractionResult + Classification          4b. clause_analysis (LLM #2 + RAG)
        ▼                                                 chạy nền, song song với bước 3
 3. confirm ◄── edits ── [Frontend: ConfirmScreen]                      │
        │  ConfirmedLoanInfo + Classification                           │
        ▼                                                               │
 4a. rule_engine (code)                                                 │ Finding[]
        │  CalculationResult + Finding[]                                │
        ▼                                                               │
 5. aggregate (code) ◄──────────────────────────────────────────────────┘
        │  AggregatedResult (+ CalculationResult)
        ▼
 6. explain (template + LLM #3 tùy chọn)
        │  ReportDraft
        ▼
 7. output_guard (code)
        │  Report
        ▼
[Frontend: ReportScreen]
```

Nhãn trên mỗi mũi tên là object trong `contracts/` được `pipeline` truyền từ module trước sang module sau (gọi hàm trực tiếp, không qua API). Ngoài các object trên mũi tên, `pipeline` còn truyền `KnowledgeBase` cho các module cần tri thức, và truyền lại `CalculationResult` + `ConfirmedLoanInfo` cho `output_guard` để kiểm số.

**Thời điểm chạy nền `clause_analysis`:** khởi động **ngay sau `classify`**, và chỉ khi hợp đồng `in_scope` hoặc `needs_verification`. Lý do:
- `classify` là code thuần, chạy mất vài mili giây, nên chờ nó không làm người dùng chờ thêm.
- `clause_analysis` cần `Classification` (`rule_set`, `lender_kind`) để lọc danh mục bẫy và đoạn luật trước khi gọi LLM.
- Hợp đồng `out_of_scope` không bao giờ tốn một lần gọi LLM #2.
- Chỉ phải hủy và chạy lại khi người dùng **đổi loại bên cho vay** ở màn Xác nhận.

### Phân loại module theo bản chất

| Module | Tất định (code) | Dùng LLM | Ghi chú |
|---|---|---|---|
| 0. ingest | ✔ | | OpenCV, pymupdf |
| 1. extraction | một phần (hậu xử lý) | ✔ LLM #1 (Vision) | |
| 2. classify | ✔ | | dùng tín hiệu do LLM #1 trích ra |
| 3. confirm | ✔ | | |
| 4a. rule_engine | ✔ | | `Decimal`, không bao giờ gọi LLM |
| 4b. clause_analysis | một phần (truy xuất) | ✔ LLM #2 | |
| 5. aggregate | ✔ | | |
| 6. explain | một phần (template, trích dẫn) | ✔ LLM #3 (tùy chọn) | |
| 7. output_guard | ✔ | | |

> **Nguyên tắc xuyên suốt:** cái gì đo đếm được thì code làm. LLM chỉ đọc, phân loại và diễn đạt. **Mọi con số và mọi trích dẫn pháp luật hiển thị cho người dùng đều phải truy ngược được về code hoặc kho luật.**

---

## 2. Chi tiết từng module

Mỗi module mô tả theo: **Mục đích · Input · Output · Xử lý chính · Không được làm · Lỗi/biên**.

### 0. `ingest`: Tiếp nhận và kiểm tra ảnh

- **Mục đích:** chặn đầu vào xấu trước khi tốn tiền và thời gian gọi LLM. Ảnh mờ vẫn cho ra JSON "trông hợp lý" nhưng sai số.
- **Input:** file upload (JPG/PNG/HEIC/PDF; **không** nhận `.docx` trong MVP, Design D13), thứ tự trang người dùng sắp.
- **Output:** `PageSet`
  ```json
  { "pages": [ { "page_no": 1, "image_path": "...", "width": 2000, "height": 2800,
                 "quality": { "sharpness": 182.4, "is_blurry": false, "glare_ratio": 0.03, "warnings": [] } } ],
    "total_pages": 2 }
  ```
- **Xử lý chính:**
  - PDF → ảnh bằng `pymupdf`; ảnh → xoay theo EXIF, nén về cạnh dài ~2000px.
  - Độ nét: phương sai Laplacian (Laplacian variance); dưới ngưỡng thì cảnh báo "nên tải lên ảnh rõ hơn".
  - Lóa: tỷ lệ điểm ảnh gần trắng tuyệt đối; chỉ cảnh báo, không chặn.
  - Giới hạn: ≤ 10 trang, ≤ 10MB (cập nhật theo yêu cầu ngày 30/11/2026).
- **Không được làm:** đọc hoặc kết luận gì về nội dung.
- **Lỗi/biên:** ảnh quá mờ → trả lỗi kèm trang cần thay ảnh khác, **không** gọi extraction.

### 1. `extraction`: Đọc và trích xuất (LLM #1)

- **Mục đích:** biến ảnh thành dữ liệu có cấu trúc, **bắt cả khoản tiền ngụy trang** và **đánh dấu rõ cái gì thiếu**.
- **Input:** `PageSet`.
- **Output:** `ExtractionResult` (thiết kế ở mục 2.1 bên dưới).
- **Xử lý chính:**
  1. Gọi Vision LLM với structured output (đầu ra ép theo JSON schema).
  2. **Hậu xử lý bằng code** (`postprocess.py`):
     - Chuẩn hóa số tiền ("10tr", "10.000.000đ", "mười triệu") về số nguyên đồng.
     - So **số với chữ** (`principal_stated` với `principal_in_words`) → ghi vào `inconsistencies`.
     - **Kiểm tra độ phủ tiền (money coverage):** regex quét toàn bộ văn bản các điều khoản, tìm mọi cụm có dạng số tiền. Cụm nào **không** khớp với một trường hoặc một `money_items` thì đưa vào `unaccounted_amounts`. Đây là lưới an toàn khi LLM bỏ sót một khoản phí lạ.
  3. Mọi trường bắt buộc không có giá trị phải nằm trong `missing`, kèm lý do.
- **Không được làm:** tính lãi, kết luận pháp lý, tự điền giá trị khi hợp đồng không ghi.
- **Lỗi/biên:** JSON sai schema → retry 1 lần với thông báo lỗi; vẫn sai → `FAILED`, gợi ý chụp lại.

#### 2.1. Thiết kế `ExtractionResult`

> Schema đầy đủ, enum và invariant: **`ConstractVerify_Data_Contracts.md` §1, §2, §4**. Mục này chỉ tóm tắt ý tưởng.

Bốn ý tưởng chính:
1. **Mỗi trường là một `FieldValue`** (`value`, `status`, `raw_text`, `confidence`, `evidence`), không phải giá trị trần. Nhờ vậy phân biệt được "hợp đồng không ghi" với "ảnh không đọc được".
2. **Mỗi loại khoản tiền chỉ nằm ở một chỗ** (Data_Contracts §0.4). Gốc, lãi theo hợp đồng, lãi chậm trả, phạt và phí trả trước hạn có trường riêng; mọi khoản khác (phí, khấu trừ, tiền giữ chỗ, tiền cọc) đi vào `money_items`. `money_items` tách *tên trên giấy* (`label_in_contract`) khỏi *bản chất kinh tế* (`nature`, chỉ là gợi ý).
3. **`clauses` phủ toàn bộ văn bản** (kể cả mở đầu `c0`, vùng chữ ký `c_sig`, ghi chú viết tay), để lưới an toàn regex không bỏ sót.
4. **`missing`, `inconsistencies`, `unaccounted_amounts` do code sinh** trong `postprocess`, không để LLM tự viết.

> **Ranh giới trách nhiệm:** `nature` do LLM **gợi ý** để giải thích. Việc khoản nào được **tính vào lãi thực** do `rule_engine` quyết định từ các dữ kiện `payer`, `payee`, `refundable`, `timing` (Data_Contracts §8.2). Các dữ kiện này cũng do LLM đọc ra, nên **màn Xác nhận bắt người dùng xác nhận chúng**. Nhờ vậy, LLM gắn sai `nature` thì kết quả tính vẫn không đổi.

### 2. `classify`: Xác định loại hợp đồng và phạm vi

- **Mục đích:** trả lời 2 câu: *Có phải hợp đồng vay không?* và *Bên cho vay thuộc loại nào?* Câu thứ hai quyết định có áp trần 20%/năm hay không.
- **Input:** `ExtractionResult.document`, `parties.lender`, `contract_type_signals`; loại bên cho vay **người dùng chọn** ở ScanScreen.
- **Output:** `Classification` gồm `document_kind`, `lender_kind`, `scope`, `rule_set`, `conflict`, `reason_codes`, `input_hash`. Schema và **bảng quyết định có thứ tự** ở `ConstractVerify_Data_Contracts.md` §5.
- **Xử lý chính:** bảng quyết định (decision table) bằng code, dựa trên lựa chọn của người dùng và `contract_type_signals` (tín hiệu có mã, kèm bằng chứng). Hai điểm cần nhớ:
  - Chỉ tín hiệu **tổ chức tín dụng** (tên ngân hàng / công ty tài chính, giấy phép hoạt động tín dụng) mới gây xung đột. Tiệm cầm đồ, app vay có đăng ký kinh doanh vẫn `in_scope`.
  - `rule_set` là trường duy nhất để chọn bộ quy tắc và lọc đoạn luật.
- **Không được làm:** dùng LLM ra quyết định cuối cùng.
- **Hệ quả cho luồng:** `out_of_scope` → dừng, trả báo cáo ❓ kèm lý do. `needs_verification` → vẫn chạy tiếp nhưng **chặn mọi kết luận ⚖️ dựa trên trần 20%**, chỉ cho phép ⚠️. Người dùng đổi loại bên cho vay ở màn Xác nhận → `pipeline` gọi lại `classify`.

### 3. `confirm`: Người dùng xác nhận số liệu

- **Mục đích:** human-in-the-loop (con người nằm trong vòng kiểm soát) cho đúng các con số quyết định kết luận.
- **Input:** `ExtractionResult`, `Classification`, `ConfirmEdits` (chỉnh sửa người dùng gửi lên, Data_Contracts §6).
- **Output:** `ConfirmedLoanInfo` (bất biến, có `version` và `hash`). Có đủ các trường mà `rule_engine` cần; mỗi trường là một `ConfirmedValue` (`value`, `source`, `original_status`, `confirmed`). Schema và validator ở `ConstractVerify_Data_Contracts.md` §7.
- **Xử lý chính:**
  - Màn xác nhận chỉ hỏi **6–8 trường then chốt**: loại bên cho vay, gốc ghi giấy, tiền thực nhận, ngày nhận tiền, lịch/quy tắc trả, lãi ghi trên giấy, lãi phạt. Với mỗi khoản trong `money_items`/`unaccounted_amounts`, người dùng xác nhận **ai trả, trả cho ai, có hoàn lại không, trả lúc nào**; với khoản trả cho bên thứ ba thì hỏi thêm **có bắt buộc phải trả mới được vay không** và **người nhận có do bên cho vay chỉ định không**. Đây là các dữ kiện quyết định khoản tiền có bị tính vào lãi thực hay không.
  - Nếu `amount_received` không được ghi nhưng có khoản khấu trừ thì gợi ý `received = stated − Σ khấu trừ`, gắn `source: derived`, **bắt buộc** người dùng bấm xác nhận.
  - Mở rộng `schedule_rule` thành lịch trả cụ thể để người dùng xem; quy phí theo % ra số tiền.
  - Kiểm tra chéo phía server theo các invariant I1–I5 (Data_Contracts §7).
- **Không được làm:** tin dữ liệu chỉ vì frontend đã kiểm tra; quyết định khoản nào là chi phí vay (việc của `rule_engine`).
- **Hệ quả:** mỗi lần sửa tạo version mới. `rule_engine` → `aggregate` → `explain` → `output_guard` chạy lại. `clause_analysis` **chỉ** chạy lại khi `Classification` đổi `rule_set` hoặc `lender_kind`.

### 4a. `rule_engine`: Tính toán và so ngưỡng (code thuần)

- **Mục đích:** mọi con số và mọi kết luận dựa trên ngưỡng pháp luật.
- **Input:** `ConfirmedLoanInfo`, `Classification`, `rules.yaml`.
- **Output:** `CalculationResult` + `Finding[]` (nguồn: `rule_engine`). `CalculationResult` gồm `cashflows`, `cost_items`, `legal_rate` (kèm `formula_id`, `day_count`), `economic_rate`, `cap_multiple`, `rate_zone`, `assumptions`; mọi tỷ lệ là `Decimal` serialize dạng chuỗi. Schema ở `ConstractVerify_Data_Contracts.md` §8.
- **Xử lý chính** (tên file bên trong do người làm module quyết):
  - Dựng dòng tiền kịch bản chuẩn theo Data_Contracts §0.4: `amount_received` là **nguồn sự thật duy nhất** của dòng tiền vào; khoản khấu trừ **không** thành dòng tiền riêng; khoản `on_event` không vào kịch bản chuẩn.
  - Quyết định khoản nào là chi phí vay theo quy tắc cố định (Data_Contracts §8.2). Khoản chưa chắc chắn được tính theo kịch bản bảo thủ, đồng thời tính thêm **kịch bản nhạy cảm**. Kết luận về lãi phụ thuộc một giả định thì không vượt quá ⚠️ (Data_Contracts §8.3).
  - `legal_rate` (đại lượng duy nhất để so ngưỡng; lãi đơn trên dư nợ bình quân theo ngày, Data_Contracts §8.4) và `economic_rate` (XIRR, chỉ để giải thích). Giải nghiệm bằng chia đôi khoảng (bisection) trên `Decimal`; kiểm tra số lần đổi dấu của dòng tiền.
  - Các check, mỗi check gắn `rule_id` trong `rules.yaml`:
    - Trần lãi: xếp `legal_rate` vào `rate_zone` rồi phát finding theo bảng ở Data_Contracts §9.2. Vùng xám quanh 20% không bao giờ cho ra ✅ khi lãi đã vượt trần.
    - Lãi chậm trả và phạt vi phạm (`late_interest`, `breach_penalty`) so với quy định.
    - `required_fields.py`: kiểm tra dữ liệu sản phẩm, không suy ra vi phạm pháp luật vì thiếu trường.
    - `principal_mismatch.py`: số ≠ chữ, ghi giấy ≠ thực nhận.
    - `unaccounted_money.py`: còn khoản tiền chưa được người dùng xác nhận bản chất.
- **Không được làm:** gọi LLM; phát ⚖️ từ quy tắc `verified: false` (chỉ được phát ⚠️ kèm câu hỏi cần làm rõ).

### 4b. `clause_analysis`: Phân tích điều khoản (LLM #2 + RAG)

- **Mục đích:** phát hiện điều khoản bất lợi hoặc bẫy **cần hiểu ngữ nghĩa** (đòi nợ xâm phạm riêng tư, đơn phương đổi điều kiện, phí trả trước vô lý…), đối chiếu với luật.
- **Input:** `clauses[]`, `Classification`, danh mục bẫy `traps.json`, kho luật `legal_chunks.jsonl`.
- **Output:** `Finding[]` (nguồn: `clause_analysis`). LLM #2 trả về `ClauseFindingRaw` (`clause_id`, `trap_code`, `type`, `quote`, `legal_chunk_ids`, `short_reason`, `confidence`); module chuyển sang `Finding` theo bảng ở `ConstractVerify_Data_Contracts.md` §9.1.
  ```json
  { "clause_id": "c8", "trap_code": "T11", "type": "fraud_signal",
    "quote": "Bên A được quyền liên hệ người thân, đồng nghiệp của Bên B khi chậm trả",
    "legal_chunk_ids": ["bvqlntd2023-d25-k3"],
    "short_reason": "Cho phép tiết lộ thông tin khoản vay cho bên thứ ba",
    "confidence": 0.82 }
  ```
- **Xử lý chính:**
  1. **Retriever (bộ truy xuất):** lọc metadata trước (`pham_vi` chứa `rule_set`, `chu_de` liên quan) → kho MVP chỉ còn khoảng 30–60 đoạn, **đưa hết vào context**. Vector search để dành cho khi kho mở rộng.
  2. **Prompt:** danh mục bẫy (đã lọc `applies_to` theo `lender_kind`) + các đoạn luật, mỗi đoạn có `chunk_id` + toàn bộ điều khoản hợp đồng có `clause_id`.
  3. LLM trả lời theo schema; `legal_chunk_ids` **chỉ được chọn trong danh sách đã đưa vào**; `type` không được vượt `max_type` của mã bẫy.
  4. Cache kết quả theo `hash(clauses + rule_set + lender_kind)`.
- **Thời điểm chạy:** **chạy nền ngay sau `classify`**, chỉ khi `scope` là `in_scope` hoặc `needs_verification`; song song với lúc người dùng xác nhận (chỉ cần văn bản điều khoản + `Classification`). `out_of_scope` thì không khởi động. Người dùng đổi loại bên cho vay ở màn Xác nhận thì hủy task cũ và chạy lại.
- **Không được làm:** tính hoặc nêu con số mới; viết số hiệu điều luật ngoài danh sách được cấp.

### 5. `aggregate`: Tổng hợp và kiểm chứng finding

- **Mục đích:** gộp hai nhánh thành một danh sách finding đáng tin, rồi ra kết luận tổng.
- **Input:** `Finding[]` từ 4a và 4b, `CalculationResult`, `Classification`, `ExtractionResult`.
- **Output:** `AggregatedResult` gồm `verdict` (`safe` / `caution` / `high_risk` / `insufficient`), `verdict_reason_code`, `findings` đã sắp theo `severity`, `coverage`, `branch_status`. Schema ở `ConstractVerify_Data_Contracts.md` §9.4.
- **Xử lý chính:**
  - **Gộp trùng (dedupe):** cùng `trap_code` và có ít nhất một `clause_id` trùng nhau trong `locations` → một finding, giữ bằng chứng của cả hai nguồn. Finding không có `trap_code` thì không gộp.
  - **Xung đột:** mã bẫy có `rate_related: true` mà 4a xếp `rate_zone` là `within_cap` / `near_cap_below` thì **số của 4a thắng**; finding của 4b hạ xuống `insufficient_basis` (`conflict_with_calc`).
  - **Kiểm chứng từng finding** (tất định):
    1. `trap_code` có trong `traps.json` và áp dụng được cho `lender_kind`; `type` không vượt `max_type`.
    2. `clause_id` tồn tại; `quote` là chuỗi con của văn bản điều khoản (sau khi chuẩn hóa khoảng trắng).
    3. Từ phủ định trong `quote` giữ nguyên so với bản gốc.
    4. `legal_chunk_ids` đều có trong kho.
    5. Finding `legal_risk` phải trỏ tới quy tắc `verified: true` và `scope = in_scope`.

    Không qua → hạ xuống `insufficient_basis`, giữ `original_type` và `validation_errors`, **không xóa**.
  - **Kết luận tổng** theo thứ tự cố định (Data_Contracts §9.4): có 🚨 sau kiểm chứng → ❌ → có nhánh lỗi hoặc `rate_zone = unknown` → ❓ → có ⚖️/⚠️ → ⚠️ → còn lại ✅. 🚨 đứng trước nhánh thiếu dữ liệu để không bỏ sót ca ❌ (NFR-6).
- **Không được làm:** tạo finding mới; đổi con số.

### 6. `explain`: Giải thích bằng ngôn ngữ tự nhiên

- **Mục đích:** biến kết quả thành lời người không biết luật đọc hiểu trong 30 giây, có trích dẫn.
- **Input:** `AggregatedResult`, `CalculationResult`, `glossary/`, `templates/`, `legal_chunks.jsonl`.
- **Output:** `ReportDraft`
  ```json
  { "headline": "Không nên ký: lãi thực khoảng 114%/năm, gấp hơn 5 lần mức pháp luật cho phép.",
    "findings": [ { "finding_id": "f1", "title": "...", "explanation": "...", "impact": "...",
                    "questions_for_lender": ["..."], "action": "...",
                    "citations": [ { "chunk_id": "blds2015-d468-k1", "label": "BLDS 2015, Điều 468, khoản 1", "url": "..." } ] } ],
    "glossary": [ { "term": "lãi suất thực", "meaning": "..." } ],
    "disclaimer": "..." }
  ```
- **Xử lý chính:**
  - **Mặc định dùng template** theo `trap_code`/`rule_id`, code điền số từ `CalculationResult`.
  - **LLM #3 (tùy chọn)** chỉ để viết `headline` và làm mượt lời, nhận **danh sách sự kiện được phép dùng** (số, trích dẫn) và không có quyền thêm sự kiện mới.
  - `citations` do **code** dựng từ `chunk_id` (tên văn bản, điều, khoản, URL), LLM không tự viết.
  - Thuật ngữ pháp lý luôn kèm giải thích (NFR-5).
- **Không được làm:** khẳng định có hành vi phạm tội, khuyên kiện tụng; bỏ disclaimer.

### 7. `output_guard`: Kiểm tra lần cuối trước khi hiển thị

- **Mục đích:** chặn lỗi do LLM sinh ra ở bước 6 (bước 5 chỉ kiểm finding, chưa kiểm lời văn).
- **Input:** `ReportDraft`, `CalculationResult`, `ConfirmedLoanInfo`.
- **Output:** `Report` cuối cùng (có `input_hash` = hash của `ConfirmedLoanInfo` đang dùng).
- **Kiểm tra:**
  1. Mọi con số trong lời văn ∈ tập số của `CalculationResult` ∪ `ConfirmedLoanInfo` (cho phép làm tròn đã định).
  2. Mọi trích dẫn ∈ kho luật.
  3. Từ phủ định trong các câu trích không bị đổi.
  4. Không có cụm từ cấm ("chắc chắn phạm tội", "bạn nên kiện"…).
  5. Có disclaimer; ca ❌/❓ có gợi ý liên hệ tư vấn viên.
- **Khi lỗi:** thay đoạn văn bị lỗi bằng **bản template** tương ứng, ghi log. Không chặn cả báo cáo.

### Frontend (ứng dụng riêng)

| Màn hình | Gọi module | Nội dung |
|---|---|---|
| `HomeScreen` (`/`) | — | Trang chủ công khai: giới thiệu, cách hoạt động, phạm vi, quyền riêng tư, báo cáo mẫu (Design §9.4) |
| `DashboardScreen` (`/app`) | — (chỉ `GET /api/sessions/{id}` cho phiên đang dở) | Kiểm tra mới, phiên đang dở, lịch sử tóm tắt lưu trên trình duyệt; trạng thái từng mục suy từ `expires_at` đã lưu, không có API riêng (Design §9.5, D12) |
| `UploadScreen` (trước đây `ScanScreen`, Design D10) | 0 → 1 → 2 | Tải tệp lên (kéo thả / chọn / dán), sắp thứ tự tệp, chọn loại bên cho vay, cảnh báo ảnh mờ, màn chờ |
| `ConfirmScreen` | 3 | Chia đôi: ảnh trang gốc (tô vùng `evidence`) bên trái, trường then chốt bên phải; tô màu trường **thiếu** / **tin cậy thấp** / **suy ra**; danh sách khoản tiền để xác nhận bản chất |
| `ReportScreen` | 5 → 6 → 7 | Kết luận tổng 1 câu, thẻ finding, bảng tính, trích dẫn, glossary, nút "Xóa dữ liệu" |

Frontend không tính toán hay kết luận gì. Type TypeScript sinh tự động từ OpenAPI của backend.

---

## 3. Hạ tầng dùng chung (platform)

| Thành phần | Việc | Ghi chú |
|---|---|---|
| `contracts/` | Pydantic model của dữ liệu **chuyển giữa các module** (`PageSet`, `ExtractionResult`, `Classification`, `ConfirmEdits`, `ConfirmedLoanInfo`, `CalculationResult`, `Finding`, `AggregatedResult`, `ReportDraft`, `Report`). Đặc tả: `ConstractVerify_Data_Contracts.md` | Chốt ngày 1, sau đó chỉ thêm trường |
| `platform/llm/` | Interface `LLMClient` + 3 bản: `real`, `fake` (fixture), `replay` (DEMO_MODE) | Module 1, 4b, 6 nhận client qua tham số, không tự tạo |
| `platform/knowledge/` | Nạp toàn bộ `knowledge/` lúc khởi động; kiểm tra chéo: mọi `chunk_id` được tham chiếu đều tồn tại, mọi mã có thể sinh ra đều có câu trong `templates/`, không có thuật ngữ trùng giữa các file `glossary/`, mỗi mã bẫy có đủ `applies_to`, `max_type`, `rate_related` | Sai thì app không khởi động |
| `platform/storage/` | Phiên trong RAM + thư mục tạm, TTL 30 phút, nút "Xóa ngay" | Chạy 1 worker |
| `platform/observability/` | Log JSON, đo thời gian từng module, che CCCD/SĐT | NFR-4 |
| `pipeline/` | Máy trạng thái phiên; gọi module theo thứ tự; khởi động 4b chạy nền sau classify; chạy lại khi confirm | Nơi **duy nhất** biết thứ tự các module |
| `api/` | Route HTTP, map lỗi sang thông điệp tiếng Việt | Chỉ gọi `pipeline` và `storage` |

---

## 4. Cấu trúc repo

Mục này chỉ chốt **khung thư mục** và các file dùng chung. **Các file bên trong từng module** (thuật toán, prompt, check, test chi tiết) do người làm module đó thiết kế và quyết định khi bắt đầu module, với một ràng buộc duy nhất: mỗi module có `service.py` là cửa vào duy nhất (mục 5).

```
constractverify/
├── README.md                 # chạy 1 lệnh, sơ đồ luồng, disclaimer
├── Makefile                  # make dev | test | eval | demo | lint
├── .env.example              # LLM_PROVIDER, VISION_LLM, TEXT_LLM, <BÊN>_API_KEY, DEMO_MODE...
├── .gitignore
│
├── docs/
│   ├── ConstractVerify_Rule.md                   # yêu cầu bài toán
│   ├── ConstractVerify_Kien_truc_va_cau_truc_repo.md  # tài liệu này
│   ├── ConstractVerify_Data_Contracts.md         # schema + enum (nguồn sự thật duy nhất)
│   ├── ConstractVerify_Phan_cong.md              # phân công, quy ước nhóm
│   ├── ConstractVerify_Review_Data_Contracts.md  # bản review data contracts
│   ├── TrapCheck.md                              # (Lộc) danh mục bẫy T01–T14
│   └── decisions/                                # ADR (bản ghi quyết định kiến trúc)
│
├── knowledge/                # DỮ LIỆU tri thức (không phải code); người giữ ghi trong ngoặc, xem Phan_cong.md §3.5, §4
│   ├── rules.yaml            # (Lộc) ngưỡng, công thức, cờ verified
│   ├── traps.json            # (Lộc) T01–T14: applies_to, max_type, rate_related, legal_chunk_ids
│   ├── legal_chunks.jsonl    # (Lộc) 1 dòng = 1 Điều/khoản + metadata
│   ├── SOURCES.md            # (Lộc) nguồn chính thức, ngày tra, người duyệt
│   ├── scope.yaml            # (Hưng, Lộc duyệt) từ khóa cho từng SignalCode, bảng phạm vi
│   ├── lexicon/              # (Hưng) tên khoản tiền, đơn vị tiền, mẫu nhận diện CCCD/SĐT
│   ├── templates/            # câu hiển thị cho mọi mã; người sinh ra mã viết câu
│   │   ├── extraction.vi.yaml    # (Hưng) impact_code, detail_code, reason_codes
│   │   ├── findings.vi.yaml      # (Lộc) trap_code, rule_id
│   │   ├── verdicts.vi.yaml      # (Lộc) verdict_reason_code
│   │   └── assumptions.vi.yaml   # (Lộc) AssumptionCode
│   └── glossary/             # thuật ngữ → giải thích dễ hiểu; một thuật ngữ chỉ ở một file
│       ├── confirm.vi.yaml       # (Hưng) thuật ngữ trên ScanScreen/ConfirmScreen
│       └── legal.vi.yaml         # (Lộc) thuật ngữ pháp lý trên ReportScreen
│
├── backend/
│   ├── pyproject.toml
│   ├── .importlinter         # ép quy tắc phụ thuộc (mục 5)
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── contracts/        # Pydantic model đi giữa các module (chốt ngày 1)
│   │   ├── modules/          # 9 module theo luồng, mỗi module: <tên>/service.py + file nội bộ tự quyết
│   │   │   ├── ingest/
│   │   │   ├── extraction/
│   │   │   ├── classify/
│   │   │   ├── confirm/
│   │   │   ├── rule_engine/
│   │   │   ├── clause_analysis/
│   │   │   ├── aggregate/
│   │   │   ├── explain/
│   │   │   └── output_guard/
│   │   ├── platform/         # llm/, knowledge/, storage/, observability/
│   │   ├── pipeline/         # điều phối luồng, chạy nền clause_analysis
│   │   └── api/              # routes HTTP
│   └── tests/
│       ├── modules/          # gương theo app/modules/<module>/
│       ├── fixtures/         # ca test dùng chung + response LLM giả lập
│       └── integration/      # luồng đầy đủ với LLM giả lập
│
├── frontend/
│   ├── package.json
│   └── src/
│       ├── api/              # client + types sinh từ OpenAPI (không sửa tay)
│       ├── screens/          # Scan, Confirm, Report
│       └── components/
│
├── evaluation/               # dataset/{dev,test}, script chạy và tính chỉ số
├── demo/                     # cache response LLM cho hợp đồng demo
└── scripts/                  # sinh types, kiểm tra knowledge, ghi cache demo
```

**Đã chốt** (vì nhiều người cùng dùng): khung thư mục trên, danh sách object trong `contracts/` (mục 3), interface `platform/llm/client.py` và `platform/knowledge/models.py` (mục 5), định dạng các file trong `knowledge/` (tên file trong `knowledge/` do người giữ phần đó tự thêm khi cần, theo nguyên tắc ở `Phan_cong.md` §3.5).

**Để lúc làm module mới quyết:** các file bên trong `modules/<x>/`, `platform/<x>/`, `pipeline/`, `api/routes/`, `frontend/src/components/`, và tên file test chi tiết.

---

## 5. Quy tắc phụ thuộc

| Từ | Được import | **Không** được import |
|---|---|---|
| `modules/<x>/` | `contracts`, `platform/llm/client.py` (chỉ interface), `platform/knowledge/models.py` | **module khác**, `pipeline`, `api`, `storage` |
| `pipeline/` | `modules/*/service.py`, `contracts`, `platform/*` | `api` |
| `api/` | `pipeline`, `contracts`, `platform/storage` | `modules/*` |
| `platform/*` | `contracts` | `modules`, `pipeline`, `api` |

Vì sao:
- **Module không gọi nhau** → thứ tự luồng chỉ nằm ở `pipeline/orchestrator.py`. Muốn đổi luồng (ví dụ chạy 4b sớm) chỉ sửa một file.
- **Module chỉ thấy `service.py` của chính nó từ bên ngoài** → bên trong muốn tách file thế nào cũng được, không ảnh hưởng ai.
- Module dùng LLM **nhận client qua tham số** → test bằng `FakeLLM`, không cần API key.

`.importlinter` ép các quy tắc này trong CI (tích hợp liên tục).

---

## 6. Phân công và quy ước nhóm

Xem file riêng **`ConstractVerify_Phan_cong.md`**: phân công module cho Lộc và Hưng, điểm bàn giao và chữ ký hàm, fixture, quyền sửa file dùng chung, quy ước (đơn vị tiền, lỗi, git, công cụ), phát triển local, lịch 7 ngày, phương án khi trễ.

> Các ngưỡng và cách tính pháp lý cần tra lại trên nguồn chính thức theo phụ lục của `ConstractVerify_Rule.md`. Kiến trúc để mọi ngưỡng nằm trong `knowledge/rules.yaml` có cờ `verified`, nên sửa căn cứ không phải sửa code.

## Trạng thái triển khai intake của Hưng

Xem `HUNG_HANDOFF.md`. Kiến trúc và 4 chữ ký module giữ nguyên. Route Hưng chỉ gọi
port pipeline; chưa cài pipeline/storage của Lộc. Xem trước giá trị suy ra qua
phản hồi có cấu trúc trước khi tạo confirmed. Missing dùng product_rules.yaml;
áp dụng quyết định mới tại ADR 0001/0002.


## Intake review — 30/11/2026

Pipeline.review gọi confirm.service.run(..., preview=True) trong khóa phiên, không ghi state; API không import module. HTTP confirm bắt buộc explicit review. DocumentViewer/SplitPane là component dùng chung không phụ thuộc DTO nghiệp vụ. Đây là hook tích hợp của Hưng, Lộc cần review.


## Ghi nhận tích hợp 30/11/2026

Factory giữ chuỗi provider theo vai trò; extraction compact v2 được chuyển về DTO
hiện hành trước classify/confirm. ReportScreen đọc Report sau output_guard và kiểm
input_hash; không tính số hay kết luận luật ở frontend. Xem INTEGRATION_MAIN_HUNG.md
để biết thay đổi dùng chung, kết quả kiểm chứng và phần Lộc/Hưng cần review.


## Bổ sung luồng review mẫu trống — 01/12/2026

Giữ nguyên 9 module và ranh giới import. Pipeline gọi `clause_analysis.run_detailed` thay cho kết quả list đơn thuần; `run` vẫn được giữ để tương thích caller cũ.

`ingest → local OCR + Vision facts → adapter/context/postprocess → classify → confirm → rule_engine + clause_analysis → aggregate → explain/output_guard → Report`.

`extraction/context.py` chỉ định vị đoạn trả khi đến hạn/trả trước hạn nếu model bỏ trường, giữ `partial/null` và nguyên văn, không tự tạo lịch/số tiền. Dữ liệu thiếu không chặn phân tích điều khoản đọc được trong scope được phép. Bên cho vay chưa rõ vẫn là needs_verification; không coi logo đơn vị phát hành mẫu là người cho vay.

Nhánh clause trả thêm nhận xét có nguồn và độ bao phủ tự báo. Aggregate kiểm chứng lại nguồn và giới hạn kết luận; output_guard dùng template code để diễn đạt nhận xét. Kết quả đi qua cùng SessionStore/Report API đang có; cache gồm prompt nội dung, model, clauses, rule_set/lender_kind và hash kho traps/chunks để tránh tái dùng kết quả của phiên bản tri thức khác.

Tính lãi, enum kết luận pháp lý và quyền bật verified không thay đổi. Nguồn OCR có thể sai; frontend phải cho đối chiếu ảnh, không coi API HTTP 200 là bằng chứng rà soát hoàn chỉnh. Chi tiết [review VN01](Hung/VN01_REVIEW_2026-12-01.md).


## Cập nhật sau review agent 1 — 01/12/2026

Ingest giữ `Page.pdf_text/pdf_text_issues` nội bộ. Extraction chọn layer đạt kiểm tra hoặc Tesseract vie fast theo trang, giữ `page_readings` gồm method/raw_text (PII masked)/hash/clause_ids/article_labels/quality_issues. Đọc thành công, gửi model và model báo đã xem là ba tín hiệu riêng; `ReviewSummary.pages_read/pages_sent/pages_reviewed/source_pages` không chứng minh độ đầy đủ pháp lý. Các field đều additive có default; dữ liệu cũ thiếu nguồn không được gọi là đã đọc đủ.

Source observations có `subject/detail_code/params` do code lấy từ nguồn. Report thêm impact/questions/legal_context; nguồn nghiên cứu `approve_pending_human` tách khỏi Finding pháp lý, không tự bật verified. `source_notes` chỉ sinh điểm cần làm rõ, không thay rule luật hoặc công thức tính. [Báo cáo và file thay đổi](Hung/AGENT1_REVIEW_2026-12-01.md).


## Bổ sung FIX-006 — ngữ cảnh cấu trúc và nhóm báo cáo

Observations thêm `owner/group/block` optional để phân biệt bên/nhóm/điều, phạm vi lựa chọn được định vị từ nguồn và giữ qua trang đến ranh giới nhóm tiếp theo. Không dùng chunk làm scope của nhánh. Gộp trùng xét cùng vấn đề, vị trí và nhánh, giữ điều kiện thu hồi khác nhau riêng. ReportObservations nhóm ô thiếu, giữ toàn bộ dữ liệu chi tiết. ReviewSource thêm retrieval_status/retrieved_at/source_sha256/articles, tách việc tải/đối chiếu nguồn khỏi duyệt pháp lý. Các trường mới có default, không đổi hash xác nhận hay công thức tính. [Chi tiết FIX-006](Hung/REVIEW2_2026-12-01.md).


### Bổ sung FIX-007 (01/12/2026): recovery ở biên extraction

`ExtractionResult.recovery_issues[]` là trường additive mặc định rỗng, gồm field,
issue_codes, page, evidence tùy chọn đã che PII. Sau một repair, trường sai giữ null
và nguồn hợp lệ; phí có nguồn nhưng thiếu thuộc tính được chuyển thành
unaccounted_amounts để Confirm buộc xử lý. Tín hiệu scope bị loại không cho phép
tự áp luật dân sự; aggregate giữ partial thay SAFE. Không đổi ConfirmedLoanInfo
hay hash/tính toán. Metadata này không chứng minh dữ liệu đã được người duyệt.
Chi tiết: [FIX-007](Hung/FIX007_EXTRACTION_RECOVERY_2026-12-01.md).


## XAI đầu vào — triển khai đợt 1 (2026-12-02)

Giữ nguyên luồng pipeline. Hưng dựng metadata truy nguồn trong module confirm, lưu cùng ConfirmedLoanInfo và trình bày ở ConfirmScreen. Không thêm request LLM, worker, endpoint hoặc storage riêng. Metadata có version/hash và không làm thay đổi hash tính toán. Lộc nối tiếp trace tính toán/luật/báo cáo trong đợt riêng; xem `Hung/XAI_INTAKE_V1.md` để biết giới hạn và hợp đồng bàn giao.

## Vision theo trang — nhánh tùy chọn (2026-12-02)

Giữ 9 module; extraction nội bộ đọc từng ảnh qua client được truyền, sau đó trích xuất facts từ toàn văn. Factory đăng ký vision_pages; platform quản ngân sách context-local và replay v4. OCR/compact/legacy giữ lại. Lộc review file dùng chung và nhãn nguồn ReportScreen. Xem Hung/VISION_XAI_PAGES.md.


## Cập nhật Vision sau review PR #11 — 02/12/2026

Không còn engine OCR local/Tesseract. `compact` là Vision trực tiếp mặc định trong giai đoạn benchmark; `vision_pages` đọc ảnh song song giới hạn 1–3, ưu tiên lớp chữ PDF hợp lệ, rồi dùng TEXT_LLM trích facts. ExtractionConfig được truyền từ composition root, cache đọc trang do SessionStore sở hữu và xóa khi thay tài liệu/xóa phiên/TTL. Budget dùng chung mọi provider, bao gồm schema fallback; timeout mỗi request bị chặn theo thời gian còn lại. Không hủy kết quả hợp lệ đã hoàn tất vì quá hạn ở bước cuối.

Metadata thêm `reader_metrics` và `cache_hit`; giữ `reader_attempts` và enum `ocr` chỉ để đọc dữ liệu/replay lịch sử. Runtime mới không sinh method OCR. Không đổi luật, công thức hoặc ngưỡng verified. Xem `docs/Hung/BAO_CAO_VISION_HARDENING_2026-12-02.md`.
