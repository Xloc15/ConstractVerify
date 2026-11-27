# ConstractVerify: Review quy chuẩn dữ liệu (data contracts) v2

- Ngày review: 26/11/2026
- Phạm vi: các object chuyển giữa module (`ExtractionResult`, `Classification`, `ConfirmedLoanInfo`, `Finding`, `CalculationResult`, `AggregatedResult`) và các enum
- Tài liệu được review:
  - `ConstractVerify_Rule.md` (v2, 25/11/2026)
  - `ConstractVerify_Kien_truc_va_cau_truc_repo.md` (v2, 25/11/2026)
- Chưa review được: `TrapCheck.md` (được tham chiếu ở `ConstractVerify_Rule.md:267` nhưng chưa có trong repo), nên chưa kiểm tra mã bẫy T01–T14.

**Ký hiệu mức độ**

| Ký hiệu | Ý nghĩa |
|---|---|
| 🔴 | Có thể làm **sai kết quả tính hoặc sai kết luận** |
| 🟡 | Hợp đồng dữ liệu không nhất quán, gây khó khi code/test |
| 🟢 | Chi tiết nhỏ |

Cột **Trạng thái** để nhóm theo dõi: `Mở` · `Đang bàn` · `Đã chốt` · `Bỏ qua (có lý do)`.

> Cập nhật 27/11/2026: mọi mục đã được chốt trong `ConstractVerify_Data_Contracts.md` (bản 1.0). Các việc còn lại (xác minh căn cứ pháp lý, ADR, fixture) ghi ở §11 của file đó.

---

## Tóm tắt ưu tiên

| Ưu tiên | Việc cần chốt | Mục | Trạng thái |
|---|---|---|---|
| 1 | Quy ước nguồn sự thật duy nhất (single source of truth) cho lãi, phí, phạt và lịch trả, để chống tính hai lần | 1.2, 4.1 | Đã chốt |
| 2 | Mở rộng schema `interest`/`money_items` cho lãi theo số tiền, góp ngày, phí theo % | 2.1 | Đã chốt |
| 3 | Ai quyết `counts_as_cost`; màn Confirm xác nhận `payer`/`payee`/`refundable` | 1.1, 4.2 | Đã chốt |
| 4 | Sửa bảng quyết định `classify` (tín hiệu giấy phép, lọc theo `rule_set`) | 3.1, 3.2 | Đã chốt |
| 5 | Thứ tự ưu tiên kết luận tổng và ngữ nghĩa vùng xám | 5.1, 5.2 | Đã chốt |
| 6 | Hoàn thiện bảng enum; chốt kiểu `Decimal` khi serialize | 1.3, 1.4 | Đã chốt |

Theo kế hoạch, ngày 1 phải chốt xong toàn bộ `contracts/`. Vì vậy ưu tiên 1–3 nên được xử lý **trước khi viết Pydantic model**.

---

## 1. Vấn đề xuyên suốt

### 🔴 1.1. Tuyên bố "LLM gắn nhãn sai thì kết quả tính vẫn không đổi" chỉ đúng một nửa
- **Vị trí:** `ConstractVerify_Kien_truc_va_cau_truc_repo.md:208`, `ConstractVerify_Rule.md:324`
- **Vấn đề:** quy tắc tính chi phí vay ("bên vay trả cho bên cho vay, không hoàn lại, ngoài gốc") dựa trên `payer`, `payee`, `refundable`. Cả ba trường này cũng do LLM #1 trích ra, giống hệt `nature`. LLM đọc sai `refundable` thì lãi thực vẫn sai.
- **Hệ quả:** người dùng cần xác nhận **ba trường này** ở màn Confirm, không phải xác nhận `nature`.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §4.4, §6, §8.2

### 🔴 1.2. Chưa có quy ước nguồn sự thật duy nhất cho từng loại khoản tiền
- **Vấn đề:** cùng một khoản tiền có thể xuất hiện ở nhiều chỗ, nên dễ bị tính hai lần:
  - Lãi định kỳ có thể nằm ở `fields.interest`, ở `repayment.schedule`, và cả ở `money_items` (vì `nature` có giá trị `interest` và `principal`).
  - Tiền phạt có thể nằm ở `fields.late_penalty` và ở `money_items` (`nature=penalty`, `timing=on_event`).
  - Phí định kỳ (ví dụ m2: 300.000đ, `periodic`) có thể đã được cộng vào số tiền của `repayment_schedule`, hoặc chưa.
- Quy tắc "khấu trừ không thành dòng tiền riêng" (`Kien_truc...md:274`) mới giải quyết được một trường hợp.
- **Cần chốt:** `money_items` chứa gì, `repayment_schedule` chứa gì, và khoản `on_event` (phát sinh khi có sự kiện) có bao giờ vào dòng tiền kịch bản chuẩn hay không.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §0.4

### 🔴 1.3. Lãi suất đang là float trong JSON
- **Vị trí:** `rate: 0.01`, `0.05`, `legal_rate_annual: 1.141`, `cap_multiple: 5.7`
- **Vấn đề:** nếu Pydantic parse thành `float` rồi mới chuyển sang `Decimal` thì sai số đã xảy ra từ trước, trái với NFR-3 (sai số 0).
- **Cần chốt:**
  - Tỷ lệ được serialize dạng chuỗi (`"0.01"`) hoặc kiểu `Decimal` trong Pydantic.
  - Quy tắc làm tròn: làm tròn ở bước nào, mấy chữ số, kiểu `ROUND_HALF_UP` hay `ROUND_HALF_EVEN`.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §0.1

### 🟡 1.4. Nhiều enum được dùng nhưng chưa định nghĩa
Bảng enum ở `Kien_truc...md:199-206` mới có 4 enum (`status`, `nature`, `timing`, `missing.reason`). Các enum còn thiếu:

| Trường | Giá trị đang thấy | Còn thiếu / cần làm rõ |
|---|---|---|
| `term.unit`, `interest.period`, `late_penalty.period` | `month`, `day` | `week`, `year`? |
| `interest.method` | `simple` | `compound`, `flat`, `reducing_balance`? |
| `interest.base`, `late_penalty.base` | `principal_stated`, `outstanding` | `amount_received`, `overdue_amount`? |
| `schedule_rule.principal_at` | `end` | trả dần (amortized), góp ngày? |
| `payer` / `payee` | `borrower`, `lender` | `third_party`, `unknown`? |
| `refundable` | `false` **và** `"unclear"` | đang lẫn bool với string, nên là enum `yes`/`no`/`unclear` |
| `parties.lender.kind_hint` | `individual` | `pawn_shop`, `company`, `credit_institution`, `unknown`… |
| Loại bên cho vay người dùng chọn ở ScanScreen | không có | chưa có enum |
| `inconsistencies.type` | `stated_vs_received` | danh sách đầy đủ |
| `AggregatedResult.verdict` | `high_risk` | Rule.md dùng ✅⚠️❌❓, chưa có mã tương ứng |
| `Finding.action` | văn bản tự do | nên là enum: `ask_lender`, `do_not_sign`, `consult_advisor` |

- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §1

### 🟡 1.5. Thiếu `schema_version` và thông tin truy vết (traceability)
- Hiện chỉ `ExtractionResult` có `schema_version`.
- Nên thêm `schema_version` cho mọi object, kèm các mã liên kết như `extraction_id` và `confirmed_hash`.
- `ExtractionResult` nên ghi `model` và `prompt_version`, vì chế độ replay (phát lại) và bộ đánh giá ở §9 của Rule.md cần biết kết quả sinh ra từ prompt nào.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §0.2, §4.1

---

## 2. `ExtractionResult`

### 🔴 2.1. Schema chưa biểu diễn được các thủ đoạn mà dự án nhắm tới
- **Vị trí:** `fields.interest`, `money_items.amount`; đối chiếu `ConstractVerify_Rule.md:33`
- **Vấn đề:** `interest = {rate, period, method, base}` chỉ diễn tả được lãi theo tỷ lệ. Các dạng sau chưa có chỗ để ghi:
  - "2.000đ/triệu/ngày": số tiền trên một đơn vị gốc, không phải tỷ lệ.
  - Góp ngày: trả đều mỗi ngày, gồm cả gốc lẫn lãi.
  - Lãi gộp sẵn vào gốc, hoặc hợp đồng chỉ ghi tổng số tiền phải trả.
  - Phí tính theo % khoản vay ("phí 5%"): `money_items.amount` chỉ nhận số tuyệt đối.
- **Gợi ý hướng:** thêm trường phân loại kiểu `kind: rate | amount_per_unit | lump_sum | none`.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §4.3, §4.4

### 🔴 2.2. "Không ghi lãi" và "ghi lãi 0%" đang bị gộp làm một
- **Vấn đề:** R-DEFAULT-RATE chỉ áp dụng khi *có thỏa thuận trả lãi nhưng không ghi mức*. Cần phân biệt ba trường hợp:
  - `not_stated`: hợp đồng không nhắc gì tới lãi.
  - `rate = 0`: hợp đồng ghi rõ không lãi.
  - `ambiguous`: hợp đồng ghi "có lãi" nhưng không ghi mức.
- Chưa có invariant (bất biến) nào ràng buộc `status` với `value`, ví dụ `found ⇒ value != null`, `not_stated ⇒ value == null`.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §4.3

### 🔴 2.3. `signatures.borrower: false` sẽ luôn đúng
- **Vị trí:** `Kien_truc...md:137`, `ConstractVerify_Rule.md:212` (R-REQUIRED-FIELDS)
- **Vấn đề:** người dùng là người **sắp ký**, nên chữ ký bên vay gần như luôn chưa có. Kiểm tra `required_fields` có `signatures` sẽ báo thiếu ở **mọi** hợp đồng, kéo tỷ lệ báo oan lên.
- **Gợi ý hướng:** đổi ý nghĩa trường (ví dụ "có ô ký cho cả hai bên"), hoặc bỏ chữ ký bên vay khỏi danh sách bắt buộc.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §4.3

### 🟡 2.4. Hình dạng `FieldValue` chưa đồng nhất
- `amount_received` có `confidence: null, evidence: null`; `disbursement_date` lại thiếu hẳn các key này.
- `document.is_loan_contract` dùng `reason` thay cho `status`/`evidence`.
- **Gợi ý hướng:** một kiểu generic `FieldValue[T]` với đủ key (cho phép null), dùng chung cho tất cả các trường.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §2.2, §4.2

### 🟡 2.5. `evidence = {page, clause_id}` không đủ cho yêu cầu ở module khác
- `Finding.location` cần "vùng tô sáng trên ảnh", ConfirmScreen cần "vùng ảnh gốc", nên phải có bbox (khung tọa độ trên ảnh). Vision LLM trả bbox thường kém chính xác. **Cần chọn một:** thêm bbox tùy chọn, hoặc bỏ tính năng tô sáng khỏi MVP.
- Một điều khoản có thể vắt qua 2 trang, nên `page` cần là khoảng (`page_start`/`page_end`).
- Phần mở đầu, vùng chữ ký, ghi chú viết tay ở lề không thuộc "Điều" nào. Lưới an toàn regex (`Kien_truc...md:84`) chỉ quét văn bản trong `clauses`, nên sẽ **bỏ sót** các vùng này.
- **Gợi ý hướng:** thêm invariant "`clauses` phủ toàn bộ văn bản của tài liệu", dùng id như `c0` cho phần mở đầu và `c_sig` cho vùng chữ ký.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §2.1, §4.5

### 🟡 2.6. Một số danh sách nên do code sinh ra, không để LLM sinh
- `missing` trùng thông tin với `status` của từng trường. Nếu LLM tự viết `missing`, hai nguồn có thể mâu thuẫn. Nên để `postprocess.py` suy ra `missing` từ `status`, còn `impact` lấy từ template.
- `unaccounted_amounts` **không có `id`**, nên `ConfirmedLoanInfo` không tham chiếu được việc người dùng đã xử lý từng khoản ra sao.
- Regex tìm số tiền sẽ bắt nhầm số CCCD, số điện thoại, ngày tháng. Vừa gây nhiễu, vừa dễ lộ dữ liệu cá nhân (PII) vào log (NFR-4).
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §4.6

### 🟢 2.7. Chi tiết nhỏ
- Thêm `currency`, hoặc cờ phát hiện vay bằng vàng/ngoại tệ để dừng sớm.
- `principal_in_words` chỉ là chuỗi. Cần chốt ai chuyển "mười triệu" thành số: code hay LLM.
- Đường dẫn trong `inconsistencies.fields` (ví dụ `"money_items.m1"`) cần một quy ước cú pháp.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §0.3, §4.2, §4.3

---

## 3. `Classification` và bảng quyết định

### 🔴 3.1. Tín hiệu "có giấy phép" sẽ báo oan tiệm cầm đồ và app vay
- **Vị trí:** `Kien_truc...md:228`
- **Vấn đề:** tiệm cầm đồ hợp pháp **có** giấy phép kinh doanh và mã số thuế, nhưng không phải tổ chức tín dụng. Với bảng hiện tại, trường hợp này ra `needs_verification` và bị chặn ⚖️, đúng vào nhóm người dùng chính.
- **Gợi ý hướng:** đổi tín hiệu cho cụ thể, ví dụ "giấy phép hoạt động tín dụng do NHNN cấp" hoặc "tên chứa ngân hàng/công ty tài chính". Tín hiệu "có giấy phép bất kỳ" quá rộng.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §1, §5

### 🔴 3.2. `contract_type` đang chứa hai trục thông tin trong một trường
- **Vấn đề:** một trường đang chứa cả (a) có phải hợp đồng vay không và (b) bên cho vay thuộc loại nào. Thêm nữa, `civil_loan` vừa là loại hợp đồng vừa là tên bộ quy tắc trong `rules.yaml`.
- **Hệ quả cụ thể:** retriever lọc theo điều kiện "`pham_vi` chứa `contract_type`" (`Kien_truc...md:297`). Với `contract_type = pawn`, trong khi các chunk luật có `pham_vi: ["civil_loan"]`, bộ lọc sẽ trả về **0 đoạn luật**.
- **Gợi ý hướng:** lọc theo `rule_set`; cân nhắc tách thành `document_kind` và `lender_kind`.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §5

### 🟡 3.3. Bảng quyết định chưa phủ hết các trường hợp
- Người dùng chọn "Không biết" nhưng tín hiệu trong hợp đồng rõ ràng thì ra kết quả gì?
- `is_loan_contract` có confidence thấp (ví dụ 0.5) thì xử lý thế nào?
- Khi `scope = needs_verification` thì `rule_set` mang giá trị gì?
- **Gợi ý hướng:** bảng có thứ tự ưu tiên giữa các dòng và một dòng mặc định ở cuối. Thêm mã lý do `reason_codes` để viết test; `reasons` dạng câu tiếng Việt dành cho giao diện.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §5

### 🟡 3.4. Loại hợp đồng đang nằm ở hai nơi
- **Vấn đề:** `ConfirmedLoanInfo.contract_type` và `Classification.contract_type` cùng tồn tại. Màn Confirm cho sửa loại bên cho vay, nhưng tài liệu không nói lúc đó có chạy lại `classify` hay không.
- **Gợi ý hướng:** `ConfirmedLoanInfo` lưu `lender_kind` đã được xác nhận; `Classification` luôn suy ra từ đó và có hash riêng. Điều kiện "4b chỉ chạy lại khi loại hợp đồng đổi" khi đó so theo hash này.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §5, §7

### 🟢 3.5. Chặn ⚖️ hiện chưa có tác dụng
- Mọi quy tắc trong `rules.yaml` đều `verified: false`, nên trong MVP không bao giờ phát ra ⚖️. Logic "chặn ⚖️ khi `needs_verification`" vì vậy chưa có tác dụng. Không phải lỗi, nhưng cần lưu ý khi lên kịch bản demo.
- **Trạng thái:** Đã ghi nhận, không cần đổi schema

---

## 4. `ConfirmedLoanInfo`

### 🔴 4.1. Thiếu các trường mà `rule_engine` cần, trong khi `rule_engine` chỉ nhận object này
- **Vị trí:** `ConstractVerify_Rule.md:280`, `:328-339`; `Kien_truc...md:241-249`
- **Các trường còn thiếu:**
  - **Lãi ghi trên giấy**: màn Confirm có hỏi (`Rule.md:343`) nhưng schema không có chỗ lưu.
  - `term`, `prepayment`, thông tin các bên, `signatures`: thiếu thì `required_fields.py` không chạy được.
  - `money_items` chỉ còn `{id, amount, counts_as_cost, source}`. Mất `timing` và ngày phát sinh thì XIRR không biết đặt khoản tiền vào thời điểm nào. Mất `deducted_from_disbursement` thì không biết có phải dòng tiền riêng hay không.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §7

### 🔴 4.2. `counts_as_cost` vừa là đầu vào vừa do code tự quyết
- **Vấn đề:** tài liệu nói việc khoản nào tính vào lãi do `rule_engine` quyết định, nhưng `counts_as_cost` lại nằm trong đầu vào với `source: "extracted"`.
- **Hai hướng nhất quán:**
  - (a) Confirm chỉ lưu `payer`/`payee`/`refundable` đã xác nhận; `rule_engine` tự suy ra `counts_as_cost`.
  - (b) Coi `counts_as_cost` là lựa chọn của người dùng. Khi đó câu "LLM sai vẫn không đổi kết quả" mất ý nghĩa.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §7, §8.2

### 🟡 4.3. Trạng thái `derived` chưa có bằng chứng đã được xác nhận
- Tài liệu yêu cầu "bắt buộc người dùng bấm xác nhận", nhưng schema không có `confirmed: true` hay `confirmed_at`.
- **Gợi ý hướng:** invariant "không cho tạo `ConfirmedLoanInfo` nếu còn trường `derived` chưa được xác nhận".
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §2.3, §7

### 🟡 4.4. Hai enum trạng thái dẫm chân nhau
- `status` có `derived` ("chỉ có sau bước confirm", `Kien_truc...md:203`), `source` cũng có `derived`.
- **Gợi ý hướng:** bỏ `derived` khỏi `status`. `status` thuộc giai đoạn trích xuất, `source` thuộc giai đoạn đã xác nhận.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §1

### 🟡 4.5. Các điểm còn lại
- Hình dạng trường chưa đồng nhất: `late_penalty` đặt `source` lẫn trong value, các trường khác bọc `{value, source}`. `repayment_schedule`, `contract_type`, `unresolved_missing` không có `source`.
- `hash` cần quy định cách tính: JSON chuẩn hóa (canonical JSON, sắp key, `Decimal` dạng chuỗi), không tính `version`/`hash`.
- `unresolved_missing` cần chia hai nhóm: *bắt buộc để tính* (thiếu thì `legal_rate = null`, kết luận ❓) và *chỉ để cảnh báo*.
- Kiểm tra chéo phía server nên thêm `received + Σ khấu trừ == principal_stated` (hoặc ghi nhận chênh lệch), ngoài điều kiện `received ≤ stated`.
- Khi mở rộng `schedule_rule` thành lịch trả cụ thể, cần quy tắc cho cuối tháng (ví dụ 31/1 cộng 1 tháng) và cho ngày nghỉ.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §2.3, §7

---

## 5. `Finding`, `CalculationResult`, `AggregatedResult`

### 🔴 5.1. Thứ tự ưu tiên của kết luận tổng mâu thuẫn với NFR-6
- **Vị trí:** `Kien_truc...md:325`
- **Vấn đề 1:** quy tắc "thiếu `legal_rate` → tối đa ❓" đứng *trước* nhánh 🚨 → ❌. Một hợp đồng có điều khoản đòi nợ xâm phạm riêng tư (🚨 từ 4b) nhưng thiếu ngày nhận tiền sẽ ra ❓ thay vì ❌. Điều này trái với "ưu tiên không bỏ sót ca ❌".
- **Vấn đề 2:** ở chiều ngược lại, một finding 🚨 **chỉ đến từ LLM** có thể một mình kéo kết luận lên ❌, dễ gây báo oan.
- **Cần chốt** cả hai chiều.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §9.4

### 🔴 5.2. Vùng xám quanh ngưỡng 20% có thể cho ra ✅ sai
- **Vị trí:** `ConstractVerify_Rule.md:191`, `:238`
- **Vấn đề:** với ±5 điểm % và quy tắc "lấy mức nhẹ hơn", hợp đồng 24%/năm (cao hơn trần) sẽ ra ✅.
- **Gợi ý hướng:** vùng xám chỉ được hạ ❌ xuống ⚠️, không bao giờ hạ ⚠️ xuống ✅. Thay `in_grey_zone: bool` bằng `zone` (enum) cho biết đang sát ngưỡng nào.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §9.2

### 🟡 5.3. Loại finding đang bị trộn với kết luận tổng
- `rate_cap.py` ghi "≥100% 🚨" (`Kien_truc...md:277`), còn bảng ngưỡng ở `Rule.md:237` ghi "≥100% ❌". 🚨 là `Finding.type`, ❌ là `verdict`.
- **Gợi ý hướng:** một bảng ánh xạ riêng giữa ngưỡng, `Finding.type` và `verdict`.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §9.2

### 🟡 5.4. Đầu ra thô của 4b khác schema `Finding`
- 4b trả về `quote`, `legal_chunk_ids`, `short_reason`, `clause_id` (`Kien_truc...md:289-295`); `Finding` dùng `original_text`, `legal_basis`, `location` (`Rule.md:348-361`).
- **Gợi ý hướng:** đặt tên riêng cho đầu ra thô (ví dụ `ClauseFindingRaw`) và định nghĩa phép chuyển sang `Finding`.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §9.1

### 🟡 5.5. Các điểm khác của `Finding`
- Gộp trùng theo `clause_id + trap_code` (`Kien_truc...md:315`) không chạy được với finding của `rule_engine`: lãi suất thực tính từ nhiều điều khoản và có thể không có `trap_code`. `location` nên là danh sách; `trap_code`/`rule_id` cho phép null nhưng bắt buộc có ít nhất một.
- Khi hạ xuống `insufficient_basis`, loại ban đầu bị mất. Nên giữ `original_type` và `validation_errors` để debug và đánh giá.
- `confidence` gộp ba khái niệm (OCR, trích xuất, kết luận) vào một số. Nên tách ra, hoặc định nghĩa cách tổng hợp.
- Chưa có `severity` (mức độ), trong khi yêu cầu là "sắp theo tác động".
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §9.1, §9.3

### 🟢 5.6. Quy ước đếm ngày
- Quy ước đếm ngày (365 ngày thực / 360 / 365-366) nên là một trường riêng trong `CalculationResult`, không chỉ nằm trong `assumptions` dạng văn bản.
- Đã tính lại ví dụ ở `Rule.md:373`: 2,3tr / 8tr × 365/92 ≈ 114,06%/năm; (1,0888)¹² − 1 ≈ 177%/năm hiệu dụng. Hai con số khớp với tài liệu.
- **Trạng thái:** Đã chốt (27/11/2026), xem `ConstractVerify_Data_Contracts.md` §8.1

---

## 6. Ghi chú ngoài phạm vi review

- `CLAUDE.md` ở thư mục cha (`D:\.Project\CLAUDE.md`) viết cho dự án WalletVerity (Java/Spring Boot), không phải ConstractVerify. Nên cân nhắc tạo `CLAUDE.md` riêng cho repo này.
- Cần bổ sung `TrapCheck.md` vào repo để review tiếp phần danh mục bẫy và việc kiểm chứng `trap_code` ở bước `aggregate`.
