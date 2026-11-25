# ConstractVerify: Kiến trúc module và cấu trúc repo (v2)

- Ngày: 25/11/2026
- Thay thế bản v1 (bản chia theo `core/` + adapter). Bản này chia module **theo luồng xử lý** đã thống nhất.
- Kiến trúc: **modular monolith** (nguyên khối chia module). Backend là 1 ứng dụng FastAPI, frontend là 1 ứng dụng web riêng, chung một repo.

---

## 1. Tổng quan luồng

```
[Frontend: ScanScreen]
        │ ảnh / PDF + loại bên cho vay người dùng chọn
        ▼
 0. ingest ───────────► kiểm tra chất lượng, chuẩn hóa trang
        ▼
 1. extraction (LLM #1) ► ExtractionResult: trường, khoản tiền, điều khoản, mục thiếu
        │                     │
        │                     └──(chạy nền ngay)──► 4b. clause_analysis (LLM #2 + RAG)
        ▼                                                      │
 2. classify ─────────► ngoài phạm vi? ──► Dừng sớm (❓)       │
        ▼                                                      │
 3. confirm  ◄──────── [Frontend: ConfirmScreen] người dùng sửa│
        ▼                                                      │
 4a. rule_engine (code) ──► tính lãi thực, so ngưỡng           │
        │                                                      │
        └──────────────► 5. aggregate ◄────────────────────────┘
                              ▼   gộp, kiểm chứng finding, kết luận tổng
                         6. explain (template + LLM #3 tùy chọn)
                              ▼
                         7. output_guard ──► [Frontend: ReportScreen]
```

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
- **Input:** file upload (JPG/PNG/HEIC/PDF), thứ tự trang người dùng sắp.
- **Output:** `PageSet`
  ```json
  { "pages": [ { "page_no": 1, "image_path": "...", "width": 2000, "height": 2800,
                 "quality": { "sharpness": 182.4, "is_blurry": false, "glare_ratio": 0.03, "warnings": [] } } ],
    "total_pages": 2 }
  ```
- **Xử lý chính:**
  - PDF → ảnh bằng `pymupdf`; ảnh → xoay theo EXIF, nén về cạnh dài ~2000px.
  - Độ nét: phương sai Laplacian (Laplacian variance); dưới ngưỡng thì cảnh báo "chụp lại".
  - Lóa: tỷ lệ điểm ảnh gần trắng tuyệt đối; chỉ cảnh báo, không chặn.
  - Giới hạn: ≤ 5 trang, ≤ 10MB.
- **Không được làm:** đọc hoặc kết luận gì về nội dung.
- **Lỗi/biên:** ảnh quá mờ → trả lỗi kèm trang cần chụp lại, **không** gọi extraction.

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

Ba ý tưởng chính:
1. **Mỗi trường là một `FieldValue`** có trạng thái, không phải giá trị trần. Nhờ vậy phân biệt được "hợp đồng không ghi" với "ảnh không đọc được".
2. **Mọi khoản tiền đi vào một danh sách chung `money_items`**, tách *tên trên giấy* (`label_in_contract`) khỏi *bản chất kinh tế* (`nature`). Khoản nào không khớp schema cũng không bị rơi mất.
3. **`missing`, `inconsistencies`, `unaccounted_amounts`** là ba danh sách tường minh cho các vấn đề dữ liệu.

```json
{
  "schema_version": "1.0",
  "document": {
    "is_loan_contract": { "value": true, "confidence": 0.95, "reason": "Có cụm 'Hợp đồng vay tiền', có bên cho vay/bên vay" },
    "title_text": "HỢP ĐỒNG VAY TIỀN"
  },

  "parties": {
    "lender": {
      "name":      { "value": "Nguyễn Văn A", "status": "found", "confidence": 0.93, "evidence": { "page": 1, "clause_id": "c1" } },
      "kind_hint": { "value": "individual", "status": "found", "confidence": 0.7 },
      "business_signals": []
    },
    "borrower": {
      "name": { "value": "Trần Thị B", "status": "found", "confidence": 0.95, "evidence": { "page": 1, "clause_id": "c1" } }
    }
  },

  "fields": {
    "principal_stated":   { "value": 10000000, "raw_text": "10.000.000đ", "status": "found", "confidence": 0.98, "evidence": { "page": 1, "clause_id": "c2" } },
    "principal_in_words": { "value": "Mười triệu đồng", "status": "found", "confidence": 0.9, "evidence": { "page": 1, "clause_id": "c2" } },
    "amount_received":    { "value": null, "status": "not_stated", "confidence": null, "evidence": null },
    "disbursement_date":  { "value": null, "status": "not_stated" },
    "term":               { "value": { "count": 3, "unit": "month" }, "status": "found", "confidence": 0.92, "evidence": { "page": 1, "clause_id": "c4" } },
    "interest": {
      "value": { "rate": 0.01, "period": "month", "method": "simple", "base": "principal_stated" },
      "raw_text": "lãi 1%/tháng", "status": "found", "confidence": 0.9, "evidence": { "page": 1, "clause_id": "c3" }
    },
    "repayment": {
      "value": {
        "schedule": null,
        "schedule_rule": { "amount": null, "frequency": "month", "count": 3, "start": null, "principal_at": "end" }
      },
      "status": "ambiguous", "confidence": 0.6, "evidence": { "page": 1, "clause_id": "c4" }
    },
    "late_penalty": {
      "value": { "rate": 0.05, "period": "day", "base": "outstanding" },
      "raw_text": "phạt 5%/ngày trên số tiền chậm trả", "status": "found", "confidence": 0.88, "evidence": { "page": 2, "clause_id": "c6" }
    },
    "prepayment":  { "value": null, "status": "not_stated" },
    "signatures":  { "value": { "lender": true, "borrower": false }, "status": "found", "confidence": 0.7 }
  },

  "money_items": [
    {
      "id": "m1",
      "label_in_contract": "phí hồ sơ",
      "amount": 2000000,
      "raw_text": "Bên B thanh toán phí hồ sơ 2.000.000đ khi nhận tiền",
      "payer": "borrower",
      "payee": "lender",
      "timing": "at_disbursement",
      "deducted_from_disbursement": true,
      "refundable": false,
      "nature": "disguised_interest",
      "nature_reason": "Bên vay trả cho bên cho vay, không hoàn lại, gắn với việc nhận tiền vay",
      "confidence": 0.85,
      "evidence": { "page": 1, "clause_id": "c3" }
    },
    {
      "id": "m2",
      "label_in_contract": "tiền giữ chỗ",
      "amount": 300000,
      "raw_text": "...",
      "payer": "borrower", "payee": "lender",
      "timing": "periodic",
      "deducted_from_disbursement": false,
      "refundable": "unclear",
      "nature": "unknown",
      "nature_reason": "Không rõ có hoàn lại hay không",
      "confidence": 0.6,
      "evidence": { "page": 2, "clause_id": "c5" }
    }
  ],

  "clauses": [
    { "id": "c3", "page": 1, "heading": "Điều 3. Lãi suất và phí", "text": "..." }
  ],

  "missing": [
    { "field": "amount_received",   "reason": "not_stated", "impact": "Không xác định được tiền thực nhận; sẽ hỏi người dùng" },
    { "field": "disbursement_date", "reason": "not_stated", "impact": "Cần để dựng lịch trả; mặc định hỏi người dùng" },
    { "field": "prepayment",        "reason": "not_stated", "impact": "Hợp đồng không quy định trả trước hạn" }
  ],

  "inconsistencies": [
    { "type": "stated_vs_received", "fields": ["principal_stated", "money_items.m1"],
      "detail": "Ghi vay 10.000.000đ nhưng khấu trừ 2.000.000đ khi nhận" }
  ],

  "unaccounted_amounts": [
    { "raw_text": "500.000đ", "page": 2, "clause_id": "c7", "context": "...chi phí phát sinh 500.000đ..." }
  ],

  "contract_type_signals": {
    "lender_has_tax_code": false,
    "license_mentioned": false,
    "keywords": ["vay tiền", "cầm cố"]
  }
}
```

Các enum (tập giá trị cố định) cần chốt:

| Enum | Giá trị |
|---|---|
| `status` | `found` · `not_stated` (hợp đồng không ghi) · `unreadable` (ảnh không đọc được) · `ambiguous` (ghi nhưng mơ hồ) · `derived` (code suy ra, chỉ có sau bước confirm) |
| `nature` | `principal` · `interest` · `disguised_interest` · `penalty` · `collateral_deposit` (tiền cọc có hoàn lại) · `third_party_fee` (trả cho bên thứ ba) · `unknown` |
| `timing` | `at_disbursement` · `periodic` · `at_maturity` · `on_event` (khi vi phạm, trả trước hạn) |
| `missing.reason` | `not_stated` · `unreadable` · `ambiguous` |

> **Ranh giới trách nhiệm:** `nature` do LLM **gợi ý** để giải thích và để người dùng xác nhận. Việc khoản nào được **tính vào lãi thực** do `rule_engine` quyết định bằng quy tắc cố định: *mọi khoản bên vay trả cho bên cho vay, không hoàn lại, ngoài tiền gốc* đều là chi phí vay. Như vậy LLM có gắn nhãn sai thì kết quả tính vẫn không đổi.

### 2. `classify`: Xác định loại hợp đồng và phạm vi

- **Mục đích:** trả lời 2 câu: *Có phải hợp đồng vay không?* và *Bên cho vay thuộc loại nào?* Câu thứ hai quyết định có áp trần 20%/năm hay không.
- **Input:** `ExtractionResult.document`, `parties.lender`, `contract_type_signals`; loại bên cho vay **người dùng chọn** ở ScanScreen.
- **Output:** `Classification`
  ```json
  { "contract_type": "civil_loan | pawn | app_lender | credit_institution | not_a_loan | unknown",
    "scope": "in_scope | out_of_scope | needs_verification",
    "rule_set": "civil_loan",
    "reasons": ["Người dùng chọn: cá nhân", "Không thấy mã số thuế hay giấy phép"],
    "conflict": false }
  ```
- **Xử lý chính:** bảng quyết định (decision table) bằng code:

  | Người dùng chọn | Tín hiệu từ hợp đồng | Kết quả |
  |---|---|---|
  | bất kỳ | `is_loan_contract = false` | `not_a_loan`, `out_of_scope` |
  | Tổ chức tín dụng / công ty tài chính | bất kỳ | `credit_institution`, `out_of_scope` |
  | Cá nhân / cầm đồ / app | có giấy phép, tên "ngân hàng", "công ty tài chính" | `needs_verification`, `conflict = true` |
  | Cá nhân / cầm đồ / app | khớp | loại tương ứng, `in_scope` |
  | Không biết | không rõ | `unknown`, `needs_verification` |

- **Không được làm:** dùng LLM ra quyết định cuối cùng.
- **Hệ quả cho luồng:** `out_of_scope` → dừng, trả báo cáo ❓ kèm lý do. `needs_verification` → vẫn chạy tiếp nhưng **chặn mọi kết luận ⚖️ dựa trên trần 20%**, chỉ cho phép ⚠️.

### 3. `confirm`: Người dùng xác nhận số liệu

- **Mục đích:** human-in-the-loop (con người nằm trong vòng kiểm soát) cho đúng các con số quyết định kết luận.
- **Input:** `ExtractionResult` + chỉnh sửa người dùng gửi lên.
- **Output:** `ConfirmedLoanInfo` (bất biến, có `version` và `hash`)
  ```json
  { "version": 2, "hash": "sha256:...",
    "contract_type": "civil_loan",
    "principal_stated":  { "value": 10000000, "source": "extracted" },
    "amount_received":   { "value": 8000000,  "source": "user_edited" },
    "disbursement_date": { "value": "2026-11-25", "source": "user_edited" },
    "repayment_schedule": [ { "due": "2026-12-25", "amount": 100000 }, "..." ],
    "money_items": [ { "id": "m1", "amount": 2000000, "counts_as_cost": true, "source": "extracted" } ],
    "late_penalty": { "rate": 0.05, "period": "day", "base": "outstanding", "source": "extracted" },
    "unresolved_missing": ["prepayment"] }
  ```
- **Xử lý chính:**
  - Màn xác nhận chỉ hỏi **6–8 trường then chốt**: loại bên cho vay, gốc ghi giấy, tiền thực nhận, ngày nhận tiền, lịch/quy tắc trả, lãi ghi trên giấy, lãi phạt, và các khoản tiền trong `money_items`/`unaccounted_amounts`.
  - Nếu `amount_received` không được ghi nhưng có khoản khấu trừ thì gợi ý `received = stated − Σ khấu trừ`, gắn `source: derived`, **bắt buộc** người dùng bấm xác nhận.
  - Mở rộng `schedule_rule` thành lịch trả cụ thể để người dùng xem.
  - Kiểm tra chéo phía server: thực nhận ≤ gốc ghi giấy; ngày hợp lệ; tổng lịch trả > 0.
- **Không được làm:** tin dữ liệu chỉ vì frontend đã kiểm tra.
- **Hệ quả:** mỗi lần sửa tạo version mới. `rule_engine` → `aggregate` → `explain` → `output_guard` chạy lại. `clause_analysis` **chỉ** chạy lại khi `contract_type` đổi.

### 4a. `rule_engine`: Tính toán và so ngưỡng (code thuần)

- **Mục đích:** mọi con số và mọi kết luận dựa trên ngưỡng pháp luật.
- **Input:** `ConfirmedLoanInfo`, `Classification`, `rules.yaml`.
- **Output:** `CalculationResult` + `Finding[]` (nguồn: `rule_engine`)
  ```json
  { "cashflows": [ { "date": "2026-11-25", "amount": -8000000 }, { "date": "2026-12-25", "amount": 100000 }, "..." ],
    "total_cost": 2300000,
    "legal_rate_annual": 1.141,
    "economic_rate": { "nominal_annual": 1.066, "effective_annual": 1.76 },
    "cap_multiple": 5.7,
    "in_grey_zone": false,
    "assumptions": ["Ngày nhận tiền do người dùng nhập"] }
  ```
- **Xử lý chính:**
  - `cashflow.py`: dựng dòng tiền; `amount_received` là **nguồn sự thật duy nhất** của dòng tiền vào, các khoản khấu trừ **không** thành dòng tiền riêng (chống tính hai lần).
  - `rates.py`: `legal_rate` (đại lượng duy nhất để so ngưỡng; công thức chốt ở ADR) và `economic_rate` (XIRR, chỉ để giải thích). Giải nghiệm bằng chia đôi khoảng (bisection) trên `Decimal`; kiểm tra số lần đổi dấu của dòng tiền.
  - `checks/`, mỗi check một file, mỗi check gắn `rule_id` trong `rules.yaml`:
    - `rate_cap.py`: ≤20% ✅, 20–100% ⚠️/⚖️, ≥100% 🚨; có **vùng xám** ±N điểm % quanh ngưỡng.
    - `late_penalty.py`: lãi phạt so với quy định.
    - `required_fields.py`: thiếu nội dung bắt buộc.
    - `principal_mismatch.py`: số ≠ chữ, ghi giấy ≠ thực nhận.
    - `unaccounted_money.py`: còn khoản tiền chưa được người dùng xác nhận bản chất.
- **Không được làm:** gọi LLM; phát ⚖️ từ quy tắc `verified: false` (chỉ được phát ⚠️ kèm câu hỏi cần làm rõ).

### 4b. `clause_analysis`: Phân tích điều khoản (LLM #2 + RAG)

- **Mục đích:** phát hiện điều khoản bất lợi hoặc bẫy **cần hiểu ngữ nghĩa** (đòi nợ xâm phạm riêng tư, đơn phương đổi điều kiện, phí trả trước vô lý…), đối chiếu với luật.
- **Input:** `clauses[]`, `Classification`, danh mục bẫy `traps.json`, kho luật `legal_chunks.jsonl`.
- **Output:** `Finding[]` (nguồn: `clause_analysis`)
  ```json
  { "clause_id": "c8", "trap_code": "T11", "type": "fraud_signal",
    "quote": "Bên A được quyền liên hệ người thân, đồng nghiệp của Bên B khi chậm trả",
    "legal_chunk_ids": ["bvqlntd2023-d25-k3"],
    "short_reason": "Cho phép tiết lộ thông tin khoản vay cho bên thứ ba",
    "confidence": 0.82 }
  ```
- **Xử lý chính:**
  1. **Retriever (bộ truy xuất):** lọc metadata trước (`pham_vi` chứa `contract_type`, `chu_de` liên quan) → kho MVP chỉ còn khoảng 30–60 đoạn, **đưa hết vào context**. Vector search để dành cho khi kho mở rộng.
  2. **Prompt:** danh mục bẫy (đã lọc theo `applies_to`) + các đoạn luật, mỗi đoạn có `chunk_id` + toàn bộ điều khoản hợp đồng có `clause_id`.
  3. LLM trả lời theo schema; `legal_chunk_ids` **chỉ được chọn trong danh sách đã đưa vào**.
  4. Cache kết quả theo `hash(clauses + contract_type)`.
- **Thời điểm chạy:** **ngay sau extraction, chạy nền** song song với lúc người dùng xác nhận (chỉ cần văn bản điều khoản). Nếu `classify` ra `out_of_scope` thì hủy.
- **Không được làm:** tính hoặc nêu con số mới; viết số hiệu điều luật ngoài danh sách được cấp.

### 5. `aggregate`: Tổng hợp và kiểm chứng finding

- **Mục đích:** gộp hai nhánh thành một danh sách finding đáng tin, rồi ra kết luận tổng.
- **Input:** `Finding[]` từ 4a và 4b, `CalculationResult`, `Classification`, `ExtractionResult`.
- **Output:** `AggregatedResult`
  ```json
  { "verdict": "high_risk", "verdict_reason": "Lãi thực ≈114%/năm, gấp 5,7 lần mức tối đa",
    "findings": [ "...đã sắp xếp theo mức tác động..." ],
    "coverage": { "checked": 14, "total": 14, "skipped": [] } }
  ```
- **Xử lý chính:**
  - **Gộp trùng (dedupe):** cùng `clause_id` + cùng `trap_code` → một finding, giữ bằng chứng của cả hai nguồn.
  - **Xung đột:** nếu 4b nói "lãi cao" mà 4a tính ≤ 20% thì **số của 4a thắng**; finding của 4b hạ xuống ⚠️ hoặc bỏ phần nói về lãi.
  - **Kiểm chứng từng finding** (tất định):
    1. `trap_code` có trong `traps.json` và áp dụng được cho `contract_type`.
    2. `clause_id` tồn tại; `quote` là chuỗi con của văn bản điều khoản (sau khi chuẩn hóa khoảng trắng).
    3. Từ phủ định trong `quote` giữ nguyên so với bản gốc.
    4. `legal_chunk_ids` đều có trong kho.
    5. Finding `legal_risk` phải trỏ tới quy tắc `verified: true`.

    Không qua → hạ xuống `insufficient_basis`, **không xóa**.
  - **Kết luận tổng** theo thứ tự ưu tiên cố định: có nhánh lỗi hoặc thiếu `legal_rate` → tối đa ❓ (không bao giờ ✅) → có 🚨 hoặc `legal_rate` ≥ 100% ngoài vùng xám → ❌ → có ⚠️/⚖️ → ⚠️ → còn lại ✅.
- **Không được làm:** tạo finding mới; đổi con số.

### 6. `explain`: Giải thích bằng ngôn ngữ tự nhiên

- **Mục đích:** biến kết quả thành lời người không biết luật đọc hiểu trong 30 giây, có trích dẫn.
- **Input:** `AggregatedResult`, `CalculationResult`, `glossary.yaml`, `templates/`, `legal_chunks.jsonl`.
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
| `ScanScreen` | 0 → 1 → 2 | Chụp/chọn ảnh, sắp trang, chọn loại bên cho vay, cảnh báo ảnh mờ, màn chờ |
| `ConfirmScreen` | 3 | Trường then chốt kèm vùng ảnh gốc; tô màu trường **thiếu** / **tin cậy thấp** / **suy ra**; danh sách khoản tiền để xác nhận bản chất |
| `ReportScreen` | 5 → 6 → 7 | Kết luận tổng 1 câu, thẻ finding, bảng tính, trích dẫn, glossary, nút "Xóa dữ liệu" |

Frontend không tính toán hay kết luận gì. Type TypeScript sinh tự động từ OpenAPI của backend.

---

## 3. Hạ tầng dùng chung (platform)

| Thành phần | Việc | Ghi chú |
|---|---|---|
| `contracts/` | Pydantic model của dữ liệu **chuyển giữa các module** (`PageSet`, `ExtractionResult`, `Classification`, `ConfirmedLoanInfo`, `CalculationResult`, `Finding`, `AggregatedResult`, `ReportDraft`, `Report`) | Chốt ngày 1, sau đó chỉ thêm trường |
| `platform/llm/` | Interface `LLMClient` + 3 bản: `real`, `fake` (fixture), `replay` (DEMO_MODE) | Module 1, 4b, 6 nhận client qua tham số, không tự tạo |
| `platform/knowledge/` | Nạp `rules.yaml`, `traps.json`, `legal_chunks.jsonl`, `glossary.yaml` lúc khởi động; kiểm tra chéo mọi `chunk_id` được tham chiếu đều tồn tại | Sai thì app không khởi động |
| `platform/storage/` | Phiên trong RAM + thư mục tạm, TTL 30 phút, nút "Xóa ngay" | Chạy 1 worker |
| `platform/observability/` | Log JSON, đo thời gian từng module, che CCCD/SĐT | NFR-4 |
| `pipeline/` | Máy trạng thái phiên; gọi module theo thứ tự; chạy nền 4b; chạy lại khi confirm | Nơi **duy nhất** biết thứ tự các module |
| `api/` | Route HTTP, map lỗi sang thông điệp tiếng Việt | Chỉ gọi `pipeline` và `storage` |

---

## 4. Cấu trúc repo

```
constractverify/
├── README.md                         # chạy 1 lệnh, sơ đồ luồng, disclaimer
├── Makefile                          # make dev | test | eval | demo | lint | types
├── .env.example                      # LLM_PROVIDER, LLM_API_KEY, DEMO_MODE, SESSION_TTL_MIN, GREY_ZONE_PP
├── .gitignore
│
├── docs/
│   ├── architecture.md               # = tài liệu này
│   ├── extraction_schema.md          # giải thích ExtractionResult + enum (mục 2.1)
│   ├── TrapCheck.md                  # danh mục bẫy T01–T14
│   └── decisions/                    # ADR (bản ghi quyết định kiến trúc)
│       ├── 0001-modular-monolith.md
│       ├── 0002-legal-rate-vs-economic-rate.md
│       ├── 0003-rag-metadata-filter-full-context.md
│       ├── 0004-clause-analysis-runs-in-background.md
│       └── 0005-explain-template-first.md
│
├── knowledge/                        # DỮ LIỆU tri thức (không phải code)
│   ├── rules.yaml                    # ngưỡng + verified, source_chunk_id, verified_by/date
│   ├── traps.json                    # T01–T14: applies_to, data_required, exclusions, legal_chunk_ids, template_id
│   ├── legal_chunks.jsonl            # 1 dòng = 1 Điều/khoản + metadata
│   ├── glossary.yaml                 # thuật ngữ pháp lý → giải thích dễ hiểu
│   ├── templates/
│   │   ├── findings.vi.yaml          # câu giải thích theo trap_code / rule_id
│   │   └── verdicts.vi.yaml          # câu kết luận tổng
│   └── SOURCES.md                    # nguồn chính thức, ngày tra, người duyệt
│
├── backend/
│   ├── pyproject.toml
│   ├── .importlinter                 # ép quy tắc phụ thuộc (mục 5)
│   ├── app/
│   │   ├── main.py                   # tạo app, nạp knowledge, mount routes + static frontend
│   │   ├── config.py
│   │   │
│   │   ├── contracts/                # dữ liệu đi giữa các module
│   │   │   ├── ingest.py             # PageSet, PageQuality
│   │   │   ├── extraction.py         # ExtractionResult, FieldValue, MoneyItem, MissingItem, Clause, Evidence
│   │   │   ├── classification.py     # Classification, ContractType, Scope
│   │   │   ├── loan.py               # ConfirmedLoanInfo, ConfirmedValue, ScheduleItem
│   │   │   ├── calc.py               # CashFlow, CalculationResult
│   │   │   ├── finding.py            # Finding, FindingType, FindingSource
│   │   │   └── report.py             # AggregatedResult, Verdict, ReportDraft, Report, Citation
│   │   │
│   │   ├── modules/                  # 9 module theo luồng; mỗi module có service.py là cửa vào duy nhất
│   │   │   ├── ingest/
│   │   │   │   ├── service.py        # run(files) -> PageSet
│   │   │   │   ├── pdf.py
│   │   │   │   ├── image_ops.py      # xoay EXIF, nén
│   │   │   │   └── quality.py        # Laplacian, lóa
│   │   │   ├── extraction/
│   │   │   │   ├── service.py        # run(pages, llm) -> ExtractionResult
│   │   │   │   ├── prompts/extract.v1.md
│   │   │   │   ├── postprocess.py    # chuẩn hóa tiền, so số với chữ
│   │   │   │   ├── vn_money.py       # parse "10tr", "2.000đ/triệu/ngày", "mười triệu đồng"
│   │   │   │   └── coverage.py       # quét số tiền chưa được giải thích → unaccounted_amounts
│   │   │   ├── classify/
│   │   │   │   ├── service.py        # run(extraction, user_choice) -> Classification
│   │   │   │   └── decision_table.py
│   │   │   ├── confirm/
│   │   │   │   ├── service.py        # run(extraction, edits, prev_version) -> ConfirmedLoanInfo
│   │   │   │   ├── validators.py     # kiểm tra chéo phía server
│   │   │   │   ├── derive.py         # suy ra amount_received, mở rộng schedule_rule
│   │   │   │   └── versioning.py     # version + hash
│   │   │   ├── rule_engine/
│   │   │   │   ├── service.py        # run(confirmed, classification, rules) -> (CalculationResult, Finding[])
│   │   │   │   ├── cashflow.py
│   │   │   │   ├── rates.py          # legal_rate, economic_rate, bisection Decimal
│   │   │   │   └── checks/
│   │   │   │       ├── rate_cap.py
│   │   │   │       ├── late_penalty.py
│   │   │   │       ├── required_fields.py
│   │   │   │       ├── principal_mismatch.py
│   │   │   │       └── unaccounted_money.py
│   │   │   ├── clause_analysis/
│   │   │   │   ├── service.py        # run(clauses, classification, llm, kb) -> Finding[]
│   │   │   │   ├── retriever.py      # lọc metadata → danh sách chunk đưa vào context
│   │   │   │   ├── prompts/classify_clauses.v1.md
│   │   │   │   └── cache.py
│   │   │   ├── aggregate/
│   │   │   │   ├── service.py        # run(findings_a, findings_b, calc, ...) -> AggregatedResult
│   │   │   │   ├── dedupe.py
│   │   │   │   ├── conflict.py       # số của rule_engine thắng
│   │   │   │   ├── finding_validator.py
│   │   │   │   └── verdict.py
│   │   │   ├── explain/
│   │   │   │   ├── service.py        # run(aggregated, calc, kb, llm|None) -> ReportDraft
│   │   │   │   ├── templating.py
│   │   │   │   ├── citations.py      # chunk_id → nhãn + URL
│   │   │   │   └── prompts/headline.v1.md
│   │   │   └── output_guard/
│   │   │       ├── service.py        # run(draft, calc, confirmed) -> Report
│   │   │       ├── checks.py
│   │   │       └── fallback.py       # thay đoạn lỗi bằng template
│   │   │
│   │   ├── platform/
│   │   │   ├── llm/
│   │   │   │   ├── client.py         # Protocol LLMClient
│   │   │   │   ├── providers/<provider>.py
│   │   │   │   ├── fake.py
│   │   │   │   ├── replay.py
│   │   │   │   └── json_output.py    # parse + validate + retry 1 lần
│   │   │   ├── knowledge/
│   │   │   │   ├── models.py         # Rule, Trap, LegalChunk, GlossaryTerm
│   │   │   │   └── loader.py         # nạp + kiểm tra chéo
│   │   │   ├── storage/
│   │   │   │   ├── session_store.py
│   │   │   │   └── temp_files.py
│   │   │   └── observability/
│   │   │       ├── logging.py
│   │   │       ├── redaction.py
│   │   │       └── timing.py
│   │   │
│   │   ├── pipeline/
│   │   │   ├── state.py              # enum trạng thái phiên + chuyển trạng thái hợp lệ
│   │   │   ├── orchestrator.py       # start_extraction(), confirm_and_analyze()
│   │   │   └── background.py         # chạy nền clause_analysis, hủy khi out_of_scope
│   │   │
│   │   └── api/
│   │       ├── deps.py
│   │       ├── errors.py
│   │       └── routes/
│   │           ├── sessions.py       # POST /sessions, GET /sessions/{id}, DELETE
│   │           ├── pages.py          # POST/PATCH /sessions/{id}/pages
│   │           ├── extraction.py     # POST /sessions/{id}/extract
│   │           ├── confirm.py        # POST /sessions/{id}/confirm
│   │           └── report.py         # GET /sessions/{id}/report
│   │
│   └── tests/
│       ├── modules/                  # gương theo app/modules/<module>/
│       │   ├── extraction/test_vn_money.py, test_coverage.py, test_postprocess.py
│       │   ├── classify/test_decision_table.py
│       │   ├── confirm/test_validators.py, test_derive.py
│       │   ├── rule_engine/test_rates.py (brentq làm oracle), test_rate_cap.py (ca 19/21/98/101%)
│       │   ├── clause_analysis/test_retriever.py
│       │   ├── aggregate/test_conflict.py, test_finding_validator.py, test_verdict.py
│       │   └── output_guard/test_checks.py
│       ├── platform/test_knowledge_integrity.py
│       ├── fixtures/
│       │   ├── extraction/*.json     # ExtractionResult viết tay, có đáp án
│       │   └── llm/*.json            # response LLM giả lập
│       ├── integration/test_pipeline_fake_llm.py
│       └── e2e/test_api_flow.py
│
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── main.tsx, App.tsx
│       ├── api/
│       │   ├── client.ts
│       │   └── types.gen.ts          # sinh từ OpenAPI, không sửa tay
│       ├── screens/
│       │   ├── ScanScreen.tsx
│       │   ├── ConfirmScreen.tsx
│       │   └── ReportScreen.tsx
│       ├── components/
│       │   ├── scan/      CameraCapture, PageList, QualityBadge, LenderTypePicker
│       │   ├── confirm/   ConfirmField, MoneyItemRow, MissingFieldNotice, SourceImageCrop
│       │   └── report/    VerdictBanner, FindingCard, CalcBreakdown, CitationList, Glossary, Disclaimer
│       ├── hooks/useSession.ts, usePolling.ts
│       └── i18n/vi.ts
│
├── evaluation/
│   ├── README.md                     # tập test chỉ chạy 1 lần
│   ├── dataset/{dev,test}/<case_id>/{images/, expected.json}
│   ├── run.py
│   └── metrics.py                    # đúng từng trường, recall theo mã bẫy, báo oan, grounding
│
├── demo/cache/                       # response LLM đã lưu cho 3 hợp đồng demo
│
└── scripts/
    ├── gen_types.sh                  # OpenAPI → frontend/src/api/types.gen.ts
    ├── check_knowledge.py
    └── record_demo_cache.py
```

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

## 6. Chia việc gợi ý (nhóm 3–4 người)

| Người | Module | Phụ thuộc |
|---|---|---|
| **A**: tính toán | `confirm`, `rule_engine`, `aggregate`, `output_guard` | `contracts`, fixture `extraction/*.json` |
| **B**: AI | `extraction`, `clause_analysis`, `explain`, `platform/llm` | `contracts`, `knowledge/` |
| **C**: tri thức + dữ liệu | `knowledge/**`, `classify`, `evaluation/**` | định dạng `rules.yaml`, `traps.json` |
| **D** (hoặc B kiêm): giao diện + hạ tầng | `frontend/**`, `ingest`, `pipeline`, `api`, `platform/storage` | OpenAPI |

**Ngày 1 bắt buộc chốt:** toàn bộ `contracts/`, enum ở mục 2.1, định dạng `knowledge/`, công thức `legal_rate`, độ rộng vùng xám. Cuối ngày 2 phải chạy được luồng đầy đủ với `LLM_PROVIDER=fake`.

> Các ngưỡng và cách tính pháp lý cần tra lại trên nguồn chính thức theo phụ lục của `ConstractVerify_Rule.md`. Kiến trúc để mọi ngưỡng nằm trong `knowledge/rules.yaml` có cờ `verified`, nên sửa căn cứ không phải sửa code.
