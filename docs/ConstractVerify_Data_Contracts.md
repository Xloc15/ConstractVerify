# ConstractVerify: Data contracts

> **Quy chuẩn dữ liệu đi giữa các module.** Phiên bản **1.0**, chốt ngày 27/11/2026.
> Đây là **nguồn sự thật duy nhất** cho `backend/app/contracts/` và toàn bộ enum. Các tài liệu khác chỉ tóm tắt rồi trỏ về đây.
> Căn cứ pháp lý nhắc trong file **chưa được xác minh**: các quy tắc tương ứng trong `rules.yaml` giữ `verified: false`.

**Mục lục:** [Tổng quan](#tổng-quan) · [0. Quy ước](#0-quy-ước-chung) · [1. Enum](#1-enum) · [2. Khối dùng chung](#2-khối-dùng-chung) · [3. PageSet](#3-pageset) · [4. ExtractionResult](#4-extractionresult) · [5. Classification](#5-classification) · [6. ConfirmEdits](#6-confirmedits) · [7. ConfirmedLoanInfo](#7-confirmedloaninfo) · [8. CalculationResult](#8-calculationresult) · [9. Finding, AggregatedResult](#9-finding-và-aggregatedresult) · [10. Report](#10-reportdraft-và-report) · [11. Quyết định](#11-quyết-định-đã-chốt-27112026) · [12. Truy vết](#12-truy-vết-mục-review--nơi-xử-lý)

---

## Tổng quan

### Object đi qua các module

```
PageSet ─► ExtractionResult ─► Classification ─► ConfirmEdits ─► ConfirmedLoanInfo
 ingest      extraction           classify        (ConfirmScreen)     confirm
                 │                    │                                  │
                 │ clauses            └──────────────┐                   ▼
                 ▼                                   ▼             CalculationResult + Finding[]
          Finding[] (clause_analysis) ───────────► AggregatedResult ◄── rule_engine
                                                       │ aggregate
                                                       ▼
                                                 ReportDraft ─► Report
                                                   explain     output_guard
```

| Object | Tạo bởi | Dùng bởi | Người phụ trách | Mục |
|---|---|---|---|---|
| `PageSet` | ingest | extraction | Hưng | §3 |
| `ExtractionResult` | extraction | classify, confirm, clause_analysis, aggregate | Hưng | §4 |
| `Classification` | classify | mọi bước sau | Hưng | §5 |
| `ConfirmEdits` | ConfirmScreen (frontend) | confirm | Hưng | §6 |
| `ConfirmedLoanInfo` | confirm | rule_engine, output_guard | Hưng | §7 |
| `CalculationResult` | rule_engine | aggregate, explain, output_guard | Lộc | §8 |
| `Finding` | rule_engine, clause_analysis | aggregate, explain | Lộc | §9.1 |
| `AggregatedResult` | aggregate | explain | Lộc | §9.4 |
| `ReportDraft`, `Report` | explain, output_guard | ReportScreen | Lộc | §10 |

### Cách đọc bảng trường

| Ký hiệu | Nghĩa |
|---|---|
| `T?` | Được phép `null` |
| `list[T]` | Danh sách, có thể rỗng |
| `FieldValue[T]` | Giá trị do LLM đọc, kèm trạng thái và bằng chứng (§2.2) |
| `ConfirmedValue[T]` | Giá trị đã qua bước xác nhận, kèm nguồn (§2.3) |
| `Path` | Đường dẫn tới một trường, ví dụ `fields.interest`, `money_items[m1]` (§0.3) |
| Cột **Ai điền** | `LLM` = LLM trích ra (code chuẩn hóa) · `code` = code tự sinh |

---

## 0. Quy ước chung

### 0.1 Kiểu dữ liệu

| Kiểu | Trong Python | Trong JSON | Ghi chú |
|---|---|---|---|
| `Money` | `int`, đơn vị **đồng** | số nguyên | Luôn ≥ 0, trừ `CashFlow.amount` (có dấu) |
| `Rate` | `Decimal`, dạng tỷ lệ (`0.2` = 20%) | **chuỗi** `"0.2"` | Không dùng số thực JSON, để không đi qua `float` |
| `Date` | `date` | `"YYYY-MM-DD"` | Không có giờ |
| `Confidence` | `float` 0–1 | số thực | LLM tự báo. **Chỉ để tô màu UI**, không dùng để tính hay kết luận |

**Làm tròn:** chỉ làm tròn khi hiển thị, kiểu `ROUND_HALF_UP`. Tiền làm tròn về đồng, lãi suất về 2 chữ số thập phân của %.

### 0.2 Quy tắc cho mọi object
- Object cấp cao nhất có `schema_version`.
- Pydantic `extra="forbid"`: trường lạ bị báo lỗi ngay.
- `Classification`, `ConfirmedLoanInfo`, `CalculationResult` là bất biến (`frozen=True`).
- Tên trường và giá trị enum viết tiếng Anh `snake_case`. **Câu tiếng Việt cho người dùng chỉ do template sinh**, object chỉ chứa mã.

### 0.3 ID và đường dẫn trường

| Loại | Mẫu |
|---|---|
| Điều khoản | `c0` (mở đầu) · `c1`, `c2`… · `c_sig` (vùng chữ ký) · `c_note1`… (ghi chú, chữ viết tay ngoài điều khoản) |
| Khoản tiền | `m1`, `m2`… |
| Số tiền chưa giải thích | `u1`, `u2`… |
| Finding | `fr1`… (từ rule_engine) · `fc1`… (từ clause_analysis) |
| Đường dẫn (`Path`) | `fields.amount_received` · `money_items[m1]` · `unaccounted_amounts[u1]` |

ID chỉ duy nhất trong một `ExtractionResult`. Trích xuất lại thì ID có thể đổi.

### 0.4 Mỗi khoản tiền chỉ nằm ở một chỗ

Quy tắc này chống tính một khoản tiền hai lần.

| Khoản tiền | Ghi ở | **Không** được ghi ở |
|---|---|---|
| Gốc ghi trên giấy | `fields.principal_stated` | `money_items` |
| Tiền thực nhận | `fields.amount_received` | dòng tiền riêng cho từng khoản khấu trừ |
| Lãi theo hợp đồng | `fields.interest` (cách tính) + `fields.repayment` (số tiền trả) | `money_items` |
| Phí, khấu trừ, tiền giữ chỗ, tiền cọc, phí bên thứ ba | `money_items` | số tiền trong lịch trả |
| Lãi chậm trả | `fields.late_interest` | `money_items` |
| Phạt vi phạm | `fields.breach_penalty` | `money_items` |
| Phí trả trước hạn | `fields.prepayment` | `money_items` |

Hệ quả:
1. **Lịch trả chỉ gồm gốc và lãi theo hợp đồng.** Nếu hợp đồng gộp phí vào số tiền mỗi kỳ và không tách được, cả khoản đó để trong lịch trả, không tạo thêm `money_item`, và ghi một `inconsistency` loại `fee_bundled_in_schedule`.
2. **Dòng tiền kịch bản chuẩn** (để tính lãi) gồm: tiền thực nhận + lịch trả + các `money_items` **không** khấu trừ khi giải ngân và có `timing` ≠ `on_event`.
3. **Khoản `on_event`** (phát sinh khi chậm trả, vi phạm, trả trước hạn) không bao giờ vào kịch bản chuẩn.
4. **Khoản khấu trừ** chỉ thể hiện qua tiền thực nhận. Nó vẫn có trong `cost_items` để giải thích, nhưng không tạo dòng tiền riêng.

---

## 1. Enum

### 1.1 Trạng thái và nguồn dữ liệu

| Enum | Giá trị |
|---|---|
| `FieldStatus` | `found`: có ghi, đọc được<br>`not_stated`: hợp đồng không ghi<br>`unreadable`: ảnh không đọc được<br>`ambiguous`: có ghi nhưng mơ hồ |
| `ValueSource` | `extracted`: LLM đọc, người dùng giữ nguyên<br>`user_edited`: người dùng sửa<br>`derived`: code suy ra, người dùng phải bấm xác nhận |
| `TriState` | `yes` · `no` · `unclear` |
| `MissingReason` | `not_stated` · `unreadable` · `ambiguous` |
| `InconsistencyType` | `words_vs_digits`: số ≠ chữ<br>`stated_vs_received`: ghi giấy ≠ thực nhận<br>`term_vs_schedule`: kỳ hạn ≠ lịch trả<br>`schedule_sum_mismatch`: tổng lịch trả không khớp<br>`fee_bundled_in_schedule`: phí gộp trong lịch trả<br>`other` |
| `UnaccountedAction` | `ignore`: không phải khoản phải trả<br>`add_as_money_item`: thêm thành khoản tiền<br>`part_of_field`: là một phần của trường đã có |

### 1.2 Tiền, lãi, lịch trả

| Enum | Giá trị |
|---|---|
| `PeriodUnit` | `day` · `week` · `month` · `year` |
| `InterestKind` | `rate`: tỷ lệ mỗi kỳ ("1%/tháng")<br>`amount_per_unit`: X đồng trên Y đồng gốc mỗi kỳ ("2.000đ/triệu/ngày")<br>`lump_sum`: chỉ ghi tổng lãi hoặc tổng phải trả<br>`none`: ghi rõ không lãi |
| `InterestMethod` | `on_initial`: luôn tính trên gốc ban đầu<br>`on_outstanding`: tính trên dư nợ giảm dần<br>`compound`: lãi nhập gốc<br>`unknown` |
| `AmountBase` | `principal_stated` · `amount_received` · `outstanding` (dư nợ) · `overdue_amount` (số tiền chậm trả) · `unknown` |
| `PrincipalRepayment` | `at_maturity`: gốc trả cuối kỳ<br>`installments`: gốc trả dần (gồm góp ngày)<br>`unknown` |
| `PenaltyKind` | `rate` · `fixed_amount` |
| `PrepaymentFeeKind` | `none` · `rate` · `fixed_amount` |
| `MoneyTiming` | `at_disbursement`: lúc nhận tiền<br>`periodic`: định kỳ<br>`at_maturity`: cuối kỳ<br>`on_event`: khi có sự kiện (vi phạm, trả trước hạn) |
| `MoneyAmountKind` | `fixed`: số tiền cố định<br>`percent_of_base`: phần trăm của một cơ sở |
| `MoneyNature` | `disguised_interest` · `collateral_deposit` (tiền cọc có hoàn lại) · `third_party_fee` · `service_fee` · `unknown`. **Chỉ là gợi ý của LLM**, không ảnh hưởng tính toán |
| `CashFlowKind` | `disbursement` · `repayment` · `fee` |
| `CalcStatus` | `ok` · `insufficient_data` (thiếu trường bắt buộc để tính) · `error` |
| `AssumptionCode` | `REFUNDABLE_UNCLEAR_COUNTED` · `THIRD_PARTY_FEE_UNCERTAIN` · `DISBURSEMENT_DATE_USER_INPUT` · `SCHEDULE_DERIVED_FROM_RULE` · `PAYMENT_ALLOCATION_COST_FIRST` · … (danh sách mở; mỗi mã có câu trong template) |

### 1.3 Các bên, tài liệu, phân loại

| Enum | Giá trị |
|---|---|
| `Party` | `borrower` · `lender` · `third_party` · `unknown` |
| `LenderKind` | `individual`: cá nhân<br>`pawn_shop`: cầm đồ<br>`app_lender`: app vay, không phải TCTD<br>`credit_institution`: TCTD / công ty tài chính<br>`unknown` |
| `DocumentKind` | `loan_contract` · `not_a_loan` · `unclear` |
| `ClauseKind` | `preamble` (mở đầu) · `article` (điều khoản) · `signature_area` (vùng chữ ký) · `note` (ghi chú) |
| `SignatureBlock` | `present` · `absent` · `unclear`: có **ô ký** hay không, không phải đã ký chưa |
| `SignalCode` | `credit_institution_name`: tên có "ngân hàng", "công ty tài chính"<br>`credit_license`: giấy phép hoạt động tín dụng / NHNN<br>`pawn_business`: kinh doanh dịch vụ cầm đồ<br>`business_registration`: có MST / ĐKKD<br>`app_platform`: tên app, website<br>`foreign_currency_or_gold`: vay ngoại tệ hoặc vàng |
| `Scope` | `in_scope` · `out_of_scope` · `needs_verification` |
| `RuleSet` | `civil_loan` (trùng giá trị `pham_vi` trong `legal_chunks.jsonl`) |

### 1.4 Finding và kết luận

| Enum | Giá trị |
|---|---|
| `FindingType` | `legal_risk` ⚖️ · `unfavorable` ⚠️ · `fraud_signal` 🚨 · `insufficient_basis` |
| `FindingSource` | `rule_engine` · `clause_analysis` |
| `Severity` | `high` · `medium` · `low` |
| `Action` | `do_not_sign` · `ask_lender` · `consult_advisor` · `recapture_photo` · `none` |
| `RateZone` | `within_cap` · `near_cap_below` · `near_cap_above` · `above_cap` · `near_criminal` · `criminal_level` · `unknown` (xem §9.2) |
| `Verdict` | `safe` ✅ · `caution` ⚠️ · `high_risk` ❌ · `insufficient` ❓ |
| `BranchStatus` | `ok` · `error` · `timeout` · `skipped` |
| `ValidationError` | `trap_not_found` · `trap_not_applicable` · `trap_max_type_exceeded` · `clause_not_found` · `quote_not_substring` · `negation_changed` · `chunk_not_found` · `rule_not_verified` · `scope_needs_verification` · `conflict_with_calc` |

---

## 2. Khối dùng chung

### 2.1 `Evidence`: bằng chứng trên hợp đồng

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `page` | `int` | Số trang, bắt đầu từ 1 |
| `clause_id` | `str` | Điều khoản chứa bằng chứng. Luôn có, vì mọi văn bản đều thuộc một `Clause` |
| `quote` | `str?` | Đoạn trích. Phải là chuỗi con của `Clause.text` |
| `bbox` | `{x, y, w, h}?` | Khung trên ảnh, tỷ lệ 0–1. **MVP luôn `null`**, ConfirmScreen hiển thị văn bản thay cho vùng ảnh |

### 2.2 `FieldValue[T]`: một trường do LLM đọc

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `value` | `T?` | Giá trị đã chuẩn hóa |
| `status` | `FieldStatus` | Trạng thái đọc |
| `raw_text` | `str?` | Chữ gốc trên hợp đồng |
| `confidence` | `Confidence?` | Mức tự tin của LLM |
| `evidence` | `Evidence?` | Vị trí trên hợp đồng |

Luôn có đủ 5 key. Ràng buộc giữa `status` và các trường còn lại:

| `status` | `value` | `raw_text` | `evidence` |
|---|---|---|---|
| `found` | có | có | có |
| `not_stated` | null | null | null |
| `unreadable` | null | tùy | có (chỉ chỗ không đọc được) |
| `ambiguous` | tùy | có | có |

### 2.3 `ConfirmedValue[T]`: một trường đã xác nhận

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `value` | `T?` | Giá trị dùng để tính |
| `source` | `ValueSource` | Giá trị đến từ đâu |
| `original_status` | `FieldStatus` | Trạng thái lúc trích xuất. Nhờ trường này, các bước sau vẫn biết hợp đồng **có ghi** trường đó hay không |
| `confirmed` | `bool` | Người dùng đã bấm xác nhận |

**Ràng buộc:** `source = derived` thì bắt buộc `confirmed = true`.

---

## 3. `PageSet`

Do `ingest` tạo, `extraction` dùng. Giữ như mô tả ở `Kien_truc...md` §2 mục 0, thêm `schema_version`. Chi tiết do người làm `ingest` quyết.

---

## 4. `ExtractionResult`

Do `extraction` tạo. Đây là dữ liệu **chưa được tin**: LLM đọc ra, code chuẩn hóa và kiểm tra, người dùng chưa duyệt.

### 4.1 Khung tổng

| Trường | Kiểu | Ai điền | Ý nghĩa |
|---|---|---|---|
| `schema_version` | `str` | code | `"1.0"` |
| `extraction_id` | `str` | code | Mã lần trích xuất |
| `meta` | `{model, prompt_version, created_at}` | code | Model và prompt đã dùng, phục vụ replay và đánh giá |
| `document` | `Document` | LLM | Loại tài liệu, tiền tệ (§4.2) |
| `parties` | `{lender, borrower}` | LLM | Các bên (§4.2) |
| `fields` | `Fields` | LLM | Các điều kiện khoản vay (§4.3) |
| `money_items` | `list[MoneyItem]` | LLM | Phí, khấu trừ, tiền cọc… (§4.4) |
| `clauses` | `list[Clause]` | LLM | Văn bản hợp đồng chia theo điều khoản (§4.5) |
| `missing` | `list[MissingItem]` | code | Trường bắt buộc bị thiếu (§4.6) |
| `inconsistencies` | `list[Inconsistency]` | code | Chỗ mâu thuẫn (§4.6) |
| `unaccounted_amounts` | `list[UnaccountedAmount]` | code | Số tiền chưa được giải thích (§4.6) |
| `contract_type_signals` | `list[Signal]` | LLM | Tín hiệu nhận diện loại bên cho vay (§4.7) |

### 4.2 `Document` và các bên

**`Document`**

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `kind` | `FieldValue[DocumentKind]` | Có phải hợp đồng vay không |
| `title_text` | `str?` | Tiêu đề trên giấy |
| `currency` | `FieldValue[str]` | `"VND"`; khác VND thì `classify` dừng sớm |

**`lender` / `borrower`**

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `name` | `FieldValue[str]` | Tên |
| `kind_hint` | `FieldValue[LenderKind]` | **Chỉ có ở `lender`.** LLM đoán loại bên cho vay |
| `id_number_present` | `bool` | Hợp đồng có ghi số giấy tờ tùy thân của bên này không |

> **Không trích số CCCD / số điện thoại** (Q7). Chỉ giữ cờ `id_number_present`. Các số này cũng bị che trong văn bản điều khoản (§4.5).

### 4.3 `Fields`: các điều kiện khoản vay

Mọi trường đều là `FieldValue[...]`.

| Trường | Kiểu `value` | Ý nghĩa |
|---|---|---|
| `principal_stated` | `Money` | Gốc ghi trên giấy |
| `principal_in_words` | `str` | Gốc ghi bằng chữ, giữ nguyên như trên giấy. Code chuyển sang số để so với `principal_stated` |
| `amount_received` | `Money` | Tiền thực nhận |
| `disbursement_date` | `Date` | Ngày nhận tiền |
| `term` | `Term` | Kỳ hạn |
| `interest` | `InterestTerms` | Lãi theo hợp đồng |
| `repayment` | `Repayment` | Lịch trả hoặc quy tắc trả |
| `late_interest` | `PenaltyTerms` | Lãi chậm trả |
| `breach_penalty` | `PenaltyTerms` | Phạt vi phạm (căn cứ pháp lý khác lãi chậm trả, nên tách riêng) |
| `prepayment` | `PrepaymentTerms` | Trả trước hạn |
| `signature_blocks` | `{lender, borrower: SignatureBlock}` | Có **ô ký** cho từng bên không. Người vay chưa ký là bình thường |

**`Term`**

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `count` | `int` | Số kỳ |
| `unit` | `PeriodUnit` | Đơn vị kỳ |
| `end_date` | `Date?` | Ngày đáo hạn nếu hợp đồng ghi |

**`InterestTerms`**

| Trường | Kiểu | Dùng khi `kind` là |
|---|---|---|
| `kind` | `InterestKind` | luôn có |
| `rate` | `Rate?` | `rate` |
| `amount`, `per_principal` | `Money?` | `amount_per_unit` ("2.000đ/triệu/ngày" → `amount = 2000`, `per_principal = 1000000`) |
| `period` | `PeriodUnit?` | `rate`, `amount_per_unit` |
| `method` | `InterestMethod` | luôn có |
| `base` | `AmountBase` | luôn có |
| `total_amount` | `Money?` | `lump_sum` ("tiền lãi 300.000đ", "trả 10.300.000đ sau 3 tháng") |

Ba trường hợp **phải** phân biệt được (để áp đúng quy tắc lãi mặc định):

| Hợp đồng ghi | `status` | `value` |
|---|---|---|
| Không nhắc tới lãi | `not_stated` | null |
| Ghi rõ không lãi | `found` | `{ kind: "none" }` |
| Ghi "có lãi" nhưng không ghi mức | `ambiguous` | null; câu gốc nằm trong `raw_text` |

**`Repayment`**: có `schedule`, `rule` hoặc cả hai.

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `schedule` | `list[ScheduleItem]?` | Lịch trả ghi cụ thể |
| `rule` | `ScheduleRule?` | Quy tắc trả ("trả 3 tháng, gốc cuối kỳ") |

| `ScheduleItem` | Kiểu | | `ScheduleRule` | Kiểu |
|---|---|---|---|---|
| `due` | `Date?` (null khi chỉ ghi "sau 30 ngày") | | `frequency` | `PeriodUnit` |
| `amount` | `Money` (chỉ gốc + lãi, §0.4) | | `count` | `int` |
| `principal_part` | `Money?` | | `amount_per_installment` | `Money?` |
| `interest_part` | `Money?` | | `first_due` | `Date?` |
| | | | `principal` | `PrincipalRepayment` |

**`PenaltyTerms`** (dùng cho cả lãi chậm trả và phạt vi phạm)

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `kind` | `PenaltyKind` | Theo tỷ lệ hay số tiền cố định |
| `rate` / `amount` | `Rate?` / `Money?` | Theo `kind` |
| `period` | `PeriodUnit?` | `null` = phạt một lần |
| `base` | `AmountBase` | Tính trên khoản nào |

**`PrepaymentTerms`**

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `allowed` | `TriState` | Có cho trả trước hạn không |
| `fee_kind` | `PrepaymentFeeKind` | Loại phí trả trước |
| `fee_rate` / `fee_amount` | `Rate?` / `Money?` | Theo `fee_kind` |
| `base` | `AmountBase?` | Phí tính trên khoản nào |
| `notice_days` | `int?` | Số ngày phải báo trước |

### 4.4 `MoneyItem`: một khoản tiền ngoài gốc và lãi

Cột **Quyết định chi phí** đánh dấu những trường mà `rule_engine` dùng để quyết định khoản này có bị tính vào lãi thực hay không (§8.2). **Màn Confirm phải bắt người dùng xác nhận các trường này.**

| Nhóm | Trường | Kiểu | Quyết định chi phí | Ý nghĩa |
|---|---|---|---|---|
| Nhận diện | `id` | `str` | | `m1`, `m2`… |
| | `label_in_contract` | `str` | | Tên trên giấy ("phí hồ sơ") |
| | `raw_text`, `evidence` | `str`, `Evidence` | | Câu gốc và vị trí |
| Số tiền | `amount_kind` | `MoneyAmountKind` | | Cố định hay theo % |
| | `amount` | `Money?` | | Số tiền **mỗi lần** (khi `fixed`) |
| | `percent`, `percent_base` | `Rate?`, `AmountBase?` | | Khi `percent_of_base`; code quy ra tiền ở bước confirm |
| Ai trả cho ai | `payer` | `Party` | ✔ | Ai trả |
| | `payee` | `Party` | ✔ | Ai nhận |
| | `mandatory` | `TriState` | ✔ | Phải trả khoản này mới được vay không |
| | `payee_designated_by_lender` | `TriState?` | ✔ | Chỉ khi `payee = third_party`: người nhận do bên cho vay chỉ định không |
| Thời điểm | `timing` | `MoneyTiming` | ✔ | Trả lúc nào |
| | `frequency`, `occurrences` | `PeriodUnit?`, `int?` | | Khi `periodic`: tần suất, số lần |
| | `deducted_from_disbursement` | `TriState` | | Bị trừ thẳng vào tiền giải ngân không |
| Hoàn lại | `refundable` | `TriState` | ✔ | Có được trả lại không |
| Gợi ý của LLM | `nature`, `nature_reason` | `MoneyNature`, `str` | | Chỉ để giải thích |
| | `confidence` | `Confidence` | | |

### 4.5 `Clause`: một đoạn văn bản hợp đồng

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `id` | `str` | `c0`, `c1`…, `c_sig`, `c_note1`… |
| `kind` | `ClauseKind` | Loại đoạn |
| `pages` | `list[int]` | Các trang chứa đoạn (một điều có thể vắt qua 2 trang) |
| `heading` | `str?` | "Điều 3. Lãi suất và phí" |
| `text` | `str` | Văn bản đã che dữ liệu cá nhân |

Ràng buộc:
- **`clauses` phủ toàn bộ văn bản đọc được**, kể cả phần mở đầu, vùng chữ ký và ghi chú viết tay, để lưới an toàn regex không bỏ sót.
- **Che dữ liệu cá nhân trong `postprocess`:** số CCCD/CMND → `[CCCD]`, số điện thoại → `[SĐT]`.
- Giới hạn đã biết: `text` là bản chép của LLM, nên kiểm tra "`quote` là chuỗi con" chỉ bắt được việc LLM #2 bịa đoạn trích, không bắt được việc LLM #1 đọc sai.

### 4.6 Ba danh sách vấn đề dữ liệu (do code sinh)

| Object | Trường | Ý nghĩa |
|---|---|---|
| `MissingItem` | `field: Path` · `reason: MissingReason` · `impact_code: str` | Trường bắt buộc bị thiếu. Danh sách trường cần cho sản phẩm lấy từ `product_rules.yaml` (không phải điều kiện pháp lý); `impact_code` dẫn tới câu trong template |
| `Inconsistency` | `type: InconsistencyType` · `fields: list[Path]` · `detail_code: str` | Chỗ mâu thuẫn |
| `UnaccountedAmount` | `id` · `raw_text` · `amount: Money?` · `page` · `clause_id` · `context` | Số tiền có trong văn bản nhưng chưa khớp trường nào |

Regex quét số tiền chỉ bắt cụm **có đơn vị tiền** (đ, đồng, VND, tr, triệu, nghìn, k…), để không nhầm với số CCCD, số điện thoại, ngày tháng.

### 4.7 `Signal`: tín hiệu nhận diện loại bên cho vay

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `code` | `SignalCode` | Loại tín hiệu |
| `evidence` | `Evidence` | Nơi tìm thấy |

<details>
<summary><b>Ví dụ JSON: <code>ExtractionResult</code> (rút gọn)</b></summary>

```json
{
  "schema_version": "1.0",
  "extraction_id": "ex_7f3a",
  "meta": { "model": "...", "prompt_version": "extract.v1", "created_at": "2026-11-27T10:00:00Z" },
  "document": {
    "kind": { "value": "loan_contract", "status": "found", "raw_text": "HỢP ĐỒNG VAY TIỀN", "confidence": 0.95,
              "evidence": { "page": 1, "clause_id": "c0", "quote": null, "bbox": null } },
    "title_text": "HỢP ĐỒNG VAY TIỀN",
    "currency": { "value": "VND", "status": "found", "raw_text": "đồng", "confidence": 0.95,
                  "evidence": { "page": 1, "clause_id": "c2", "quote": null, "bbox": null } }
  },
  "parties": {
    "lender":   { "name": { "...": "FieldValue" }, "kind_hint": { "...": "FieldValue" }, "id_number_present": true },
    "borrower": { "name": { "...": "FieldValue" }, "id_number_present": true }
  },
  "fields": {
    "principal_stated": { "value": 10000000, "status": "found", "raw_text": "10.000.000đ", "confidence": 0.98,
                          "evidence": { "page": 1, "clause_id": "c2", "quote": "10.000.000đ", "bbox": null } },
    "amount_received":  { "value": null, "status": "not_stated", "raw_text": null, "confidence": null, "evidence": null },
    "interest": { "value": { "kind": "rate", "rate": "0.01", "amount": null, "per_principal": null, "period": "month",
                             "method": "on_initial", "base": "principal_stated", "total_amount": null },
                  "status": "found", "raw_text": "lãi 1%/tháng", "confidence": 0.9,
                  "evidence": { "page": 1, "clause_id": "c3", "quote": "lãi 1%/tháng", "bbox": null } }
  },
  "money_items": [
    { "id": "m2", "label_in_contract": "tiền giữ chỗ",
      "amount_kind": "fixed", "amount": 300000, "percent": null, "percent_base": null,
      "raw_text": "Bên B nộp tiền giữ chỗ 300.000đ mỗi tháng",
      "payer": "borrower", "payee": "lender", "mandatory": "yes", "payee_designated_by_lender": null,
      "timing": "periodic", "frequency": "month", "occurrences": 3,
      "deducted_from_disbursement": "no", "refundable": "unclear",
      "nature": "unknown", "nature_reason": "Không rõ có hoàn lại hay không", "confidence": 0.6,
      "evidence": { "page": 2, "clause_id": "c5", "quote": "tiền giữ chỗ 300.000đ mỗi tháng", "bbox": null } }
  ],
  "clauses": [ { "id": "c3", "kind": "article", "pages": [1], "heading": "Điều 3. Lãi suất và phí", "text": "..." } ],
  "missing": [ { "field": "fields.amount_received", "reason": "not_stated", "impact_code": "NEEDS_USER_INPUT" } ],
  "inconsistencies": [ { "type": "stated_vs_received", "fields": ["fields.principal_stated", "money_items[m1]"],
                         "detail_code": "DEDUCTION_AT_DISBURSEMENT" } ],
  "unaccounted_amounts": [ { "id": "u1", "raw_text": "500.000đ", "amount": 500000, "page": 2, "clause_id": "c7",
                             "context": "...chi phí phát sinh 500.000đ..." } ],
  "contract_type_signals": [ { "code": "pawn_business",
                               "evidence": { "page": 1, "clause_id": "c0", "quote": "dịch vụ cầm đồ", "bbox": null } } ]
}
```
</details>

---

## 5. `Classification`

Do `classify` tạo bằng **bảng quyết định trong code**, không dùng LLM để quyết định. Mọi bước sau dùng object này.

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `schema_version` | `str` | |
| `document_kind` | `DocumentKind` | Có phải hợp đồng vay không |
| `lender_kind_user` | `LenderKind` | Người dùng chọn |
| `lender_kind` | `LenderKind` | Kết luận cuối. Dùng để lọc `applies_to` của mã bẫy |
| `scope` | `Scope` | Có trong phạm vi phân tích không |
| `rule_set` | `RuleSet?` | **Trường duy nhất** để chọn bộ quy tắc và lọc đoạn luật. `null` khi `out_of_scope` |
| `conflict` | `bool` | Lựa chọn của người dùng mâu thuẫn với tín hiệu trong hợp đồng |
| `reason_codes` | `list[str]` | Lý do, dạng mã (để test); câu hiển thị lấy từ template |
| `input_hash` | `str` | hash(`extraction_id`, `lender_kind_user`) |

**Bảng quyết định**: xét từ trên xuống, dòng đầu tiên khớp thì dùng.

| # | Điều kiện | `lender_kind` | `scope` | `rule_set` | `conflict` |
|---|---|---|---|---|---|
| 1 | `document.kind` = `not_a_loan` (status `found`) | `unknown` | `out_of_scope` | null | |
| 2 | Có tín hiệu `foreign_currency_or_gold`, hoặc tiền tệ ≠ VND | theo người dùng | `out_of_scope` | null | |
| 3 | Người dùng chọn `credit_institution` | `credit_institution` | `out_of_scope` | null | |
| 4 | Có tín hiệu `credit_institution_name` hoặc `credit_license` | theo người dùng | `needs_verification` | `civil_loan` | **✔** |
| 5 | `document.kind` = `unclear`, hoặc status ≠ `found` | theo người dùng | `needs_verification` | `civil_loan` | |
| 6 | Người dùng chọn `individual` / `pawn_shop` / `app_lender` | theo người dùng | `in_scope` | `civil_loan` | |
| 7 | Người dùng chọn `unknown`, `kind_hint` là cá nhân / cầm đồ / app | theo `kind_hint` | `needs_verification` | `civil_loan` | |
| 8 | Còn lại | `unknown` | `needs_verification` | `civil_loan` | |

Lưu ý:
- Tín hiệu `pawn_business`, `business_registration`, `app_platform` **không** gây xung đột: tiệm cầm đồ, app vay có đăng ký kinh doanh vẫn `in_scope`.
- `needs_verification` thì mọi finding về trần lãi không vượt quá ⚠️ (§9.2).
- Người dùng đổi loại bên cho vay ở màn Confirm thì `pipeline` gọi lại `classify`. Nếu `rule_set` hoặc `lender_kind` đổi thì chạy lại `clause_analysis`.

<details>
<summary><b>Ví dụ JSON</b></summary>

```json
{ "schema_version": "1.0", "document_kind": "loan_contract",
  "lender_kind_user": "pawn_shop", "lender_kind": "pawn_shop",
  "scope": "in_scope", "rule_set": "civil_loan", "conflict": false,
  "reason_codes": ["USER_CHOICE", "PAWN_BUSINESS_SIGNAL_CONSISTENT"], "input_hash": "sha256:..." }
```
</details>

---

## 6. `ConfirmEdits`

Dữ liệu màn Confirm gửi lên module `confirm`. Chỉ cần gửi những gì người dùng sửa hoặc xác nhận.

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `extraction_id` | `str` | Sửa trên lần trích xuất nào |
| `based_on_version` | `int?` | Version `ConfirmedLoanInfo` đang sửa. Dùng để phát hiện hai lần sửa chồng nhau (ví dụ mở hai tab) |
| `lender_kind` | `LenderKind?` | Người dùng đổi loại bên cho vay |
| `field_overrides` | `dict[Path, giá trị]` | Trường người dùng sửa, ví dụ `{"fields.amount_received": 8000000}` |
| `money_item_decisions` | `list[MoneyItemDecision]` | Xác nhận dữ kiện của từng khoản tiền |
| `unaccounted_decisions` | `list[UnaccountedDecision]` | Xử lý từng số tiền chưa giải thích |
| `confirmed_derived` | `list[Path]` | Các giá trị `derived` người dùng đã bấm xác nhận |

| Object con | Trường |
|---|---|
| `MoneyItemDecision` | `id` + các trường cần xác nhận: `payer`, `payee`, `mandatory`, `payee_designated_by_lender`, `refundable`, `deducted_from_disbursement`, `amount`, `occurrences` |
| `UnaccountedDecision` | `id` · `action: UnaccountedAction` · `money_item: MoneyItem?` (khi `add_as_money_item`, không có `id`) · `field: Path?` (khi `part_of_field`) |

---

## 7. `ConfirmedLoanInfo`

Do `confirm` tạo. Đây là dữ liệu **đã được người dùng duyệt**, là đầu vào duy nhất để tính toán. Bất biến; mỗi lần sửa tạo `version` mới.

| Nhóm | Trường | Kiểu | Bắt buộc để tính | Ý nghĩa |
|---|---|---|---|---|
| Định danh | `schema_version` | `str` | | |
| | `version` | `int` | | Tăng mỗi lần sửa |
| | `hash` | `str` | | sha256 của JSON chuẩn hóa (sắp key, `Decimal` dạng chuỗi), **không** tính `version` và `hash` |
| | `extraction_id`, `classification_hash` | `str` | | Liên kết với `ExtractionResult` và `Classification` |
| Các bên | `lender_kind` | `ConfirmedValue[LenderKind]` | | |
| | `parties_present` | `{lender, borrower: bool}` | | Có thông tin bên đó không. **Không lưu tên** |
| | `id_number_present` | `{lender, borrower: bool}` | | |
| Số liệu chính | `principal_stated` | `ConfirmedValue[Money]` | ✔ | Gốc ghi giấy |
| | `amount_received` | `ConfirmedValue[Money]` | ✔ | Tiền thực nhận |
| | `disbursement_date` | `ConfirmedValue[Date]` | ✔ | Ngày nhận tiền |
| | `term` | `ConfirmedValue[Term]` | | |
| | `stated_interest` | `ConfirmedValue[InterestTerms]` | | Lãi ghi trên giấy |
| Lịch trả | `repayment_schedule` | `{source, items: list[ConfirmedScheduleItem]}` | ✔ | Lịch trả cụ thể (đã mở rộng từ quy tắc) |
| Khoản tiền | `money_items` | `list[ConfirmedMoneyItem]` | | |
| Điều khoản khác | `late_interest`, `breach_penalty` | `ConfirmedValue[PenaltyTerms]` | | |
| | `prepayment` | `ConfirmedValue[PrepaymentTerms]` | | |
| | `signature_blocks` | `ConfirmedValue[{lender, borrower}]` | | |
| Còn thiếu | `unresolved` | `list[{field, reason, blocks_calculation}]` | | Trường còn thiếu; `blocks_calculation = true` thì không tính được lãi |

**Object con**

| `ConfirmedScheduleItem` | Kiểu | | `ConfirmedMoneyItem` | Kiểu |
|---|---|---|---|---|
| `due` | `Date` (**bắt buộc**) | | `id`, `label` | `str` |
| `amount` | `Money` | | `amount` | `Money` (mỗi lần, đã quy từ %) |
| `principal_part` | `Money?` | | `dates` | `list[Date]` (code tính sẵn từng ngày phát sinh) |
| `interest_part` | `Money?` | | `payer`, `payee` | `Party` (không được `unknown`) |
| | | | `mandatory`, `payee_designated_by_lender`, `refundable` | `TriState` (được `unclear`) |
| | | | `deducted_from_disbursement` | `bool` |
| | | | `timing` | `MoneyTiming` |
| | | | `source` | `ValueSource` |

> **Không có `counts_as_cost`.** Người dùng chỉ xác nhận **dữ kiện**; khoản nào là chi phí vay do `rule_engine` quyết định (§8.2).

**Kiểm tra phía server**

| Mã | Kiểm tra | Không đạt thì |
|---|---|---|
| I1 | Tiền thực nhận ≤ gốc ghi giấy | Từ chối |
| I2 | Gốc ghi giấy − thực nhận = tổng các khoản khấu trừ | Cảnh báo `RECEIVED_GAP_UNEXPLAINED` và hỏi lại; người dùng giữ nguyên thì cho qua |
| I3 | Không còn giá trị `derived` chưa xác nhận | Từ chối |
| I4 | Lịch trả không rỗng; mọi ngày đến hạn sau ngày nhận tiền; tổng > 0 | Từ chối |
| I5 | `payer`, `payee` của mọi khoản ≠ `unknown` | Từ chối, yêu cầu chọn |

**Quy tắc khác**
- Thiếu trường bắt buộc để tính vẫn tạo được object, nhưng `legal_rate = null` và `rate_zone = unknown`, dẫn tới kết luận ❓.
- Mở rộng quy tắc trả thành lịch trả: ngày đến hạn không có trong tháng (31/1 + 1 tháng) thì lấy **ngày cuối tháng**. MVP không dời lịch theo ngày nghỉ.

<details>
<summary><b>Ví dụ JSON: <code>ConfirmedLoanInfo</code></b></summary>

```json
{
  "schema_version": "1.0", "version": 2, "hash": "sha256:...",
  "extraction_id": "ex_7f3a", "classification_hash": "sha256:...",
  "lender_kind":       { "value": "individual", "source": "extracted", "original_status": "found", "confirmed": true },
  "parties_present":   { "lender": true, "borrower": true },
  "id_number_present": { "lender": true, "borrower": true },
  "principal_stated":  { "value": 10000000,     "source": "extracted",   "original_status": "found",      "confirmed": true },
  "amount_received":   { "value": 8000000,      "source": "derived",     "original_status": "not_stated", "confirmed": true },
  "disbursement_date": { "value": "2026-11-25", "source": "user_edited", "original_status": "not_stated", "confirmed": true },
  "term":              { "value": { "count": 3, "unit": "month", "end_date": null },
                         "source": "extracted", "original_status": "found", "confirmed": true },
  "stated_interest":   { "value": { "kind": "rate", "rate": "0.01", "period": "month", "method": "on_initial", "base": "principal_stated" },
                         "source": "extracted", "original_status": "found", "confirmed": true },
  "repayment_schedule": { "source": "derived", "items": [
    { "due": "2026-12-25", "amount": 100000,   "principal_part": 0,        "interest_part": 100000 },
    { "due": "2027-01-25", "amount": 100000,   "principal_part": 0,        "interest_part": 100000 },
    { "due": "2027-02-25", "amount": 10100000, "principal_part": 10000000, "interest_part": 100000 } ] },
  "money_items": [
    { "id": "m1", "label": "phí hồ sơ", "amount": 2000000, "dates": ["2026-11-25"],
      "payer": "borrower", "payee": "lender", "mandatory": "yes", "payee_designated_by_lender": null,
      "refundable": "no", "deducted_from_disbursement": true, "timing": "at_disbursement", "source": "extracted" } ],
  "late_interest":    { "value": { "kind": "rate", "rate": "0.05", "period": "day", "base": "overdue_amount" },
                        "source": "extracted", "original_status": "found", "confirmed": true },
  "breach_penalty":   { "value": null, "source": "extracted", "original_status": "not_stated", "confirmed": true },
  "prepayment":       { "value": null, "source": "extracted", "original_status": "not_stated", "confirmed": true },
  "signature_blocks": { "value": { "lender": "present", "borrower": "present" },
                        "source": "extracted", "original_status": "found", "confirmed": true },
  "unresolved": [ { "field": "fields.prepayment", "reason": "not_stated", "blocks_calculation": false } ]
}
```
</details>

---

## 8. `CalculationResult`

Do `rule_engine` tạo, **thuần code**. Mọi con số hiển thị cho người dùng đều phải truy được về object này hoặc `ConfirmedLoanInfo`.

### 8.1 Các trường

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `schema_version`, `input_hash` | `str` | `input_hash` = `ConfirmedLoanInfo.hash` |
| `status` | `CalcStatus` | |
| `cashflows` | `list[CashFlow]` | Dòng tiền kịch bản chuẩn |
| `cost_items` | `list[CostItem]` | Các khoản bị tính là chi phí vay, kèm lý do |
| `total_paid`, `total_cost` | `Money` | Tổng bên vay trả; tổng chi phí vay |
| `legal_rate` | `{value: Rate?, formula_id, day_count}` | **Đại lượng duy nhất để so ngưỡng** (§8.4) |
| `economic_rate` | `{periodic: {rate, unit}, nominal_annual, effective_annual}?` | IRR, chỉ để giải thích |
| `cap_multiple` | `Rate?` | `legal_rate` gấp bao nhiêu lần trần 20% |
| `rate_zone` | `RateZone` | Vùng lãi suất (§9.2) |
| `zone_depends_on` | `list[AssumptionCode]` | Giả định mà nếu đảo ngược thì đổi kết luận (§8.3) |
| `sensitivity` | `list[Sensitivity]` | Kết quả tính lại khi đảo ngược từng giả định (§8.3) |
| `assumptions` | `list[{code: AssumptionCode, detail_params}]` | Các giả định đã dùng |

| Object con | Trường |
|---|---|
| `CashFlow` | `date` · `amount: int` (có dấu, **nhìn từ bên cho vay**: giải ngân âm, bên vay trả dương) · `kind: CashFlowKind` · `ref: Path` |
| `CostItem` | `ref: Path` · `amount_total: Money` · `reason_code: str` |
| `Sensitivity` | `assumption_code` · `refs: list[Path]` · `legal_rate: Rate` · `rate_zone: RateZone` |

### 8.2 Khoản nào là chi phí vay

**Điều kiện chung:** bên vay trả (`payer = borrower`) **và** không chắc chắn được hoàn lại (`refundable ≠ yes`) **và** không phải khoản phát sinh khi có sự kiện (`timing ≠ on_event`). Sau đó xét người nhận:

| Người nhận | Điều kiện thêm | Kết quả |
|---|---|---|
| Bên cho vay | | ✔ Tính |
| Bên thứ ba | bắt buộc **và** do bên cho vay chỉ định | ✔ Tính |
| Bên thứ ba | một trong hai chưa rõ, không cái nào là `no` | ✔ Tính, ghi giả định `THIRD_PARTY_FEE_UNCERTAIN` |
| Bên thứ ba | không bắt buộc, hoặc không do bên cho vay chỉ định | ✘ Không tính |

Khoản có `refundable = unclear` vẫn **được tính**, kèm giả định `REFUNDABLE_UNCLEAR_COUNTED`.

### 8.3 Kịch bản nhạy cảm

Dùng khi kết luận có thể phụ thuộc vào một khoản tiền chưa rõ.

1. `legal_rate` chính tính theo **kịch bản bảo thủ**: mọi khoản chưa rõ đều tính vào chi phí.
2. Với **từng** giả định chưa chắc, tính lại `legal_rate` khi bỏ khoản đó ra, rồi lưu vào `sensitivity`.
3. Kết quả tính lại nằm ở phía bên kia ngưỡng 20% hoặc 100% → thêm giả định đó vào `zone_depends_on`.
4. `zone_depends_on` khác rỗng → finding về lãi **không vượt quá ⚠️**, `action = ask_lender`, kèm câu hỏi cụ thể ("Khoản tiền giữ chỗ 300.000đ có được trả lại không?").

MVP chỉ đảo ngược từng giả định một, không xét tổ hợp.

### 8.4 Công thức `legal_rate`

`formula_id = simple_on_avg_outstanding_v1`: lãi đơn/năm trên **dư nợ bình quân theo ngày**.

```
legal_rate = total_cost / Σ (dư_nợ_ngày_i × số_ngày_i) × 365
```

- Dư nợ bắt đầu bằng tiền thực nhận, tính từ ngày nhận tiền.
- **Phân bổ mỗi khoản trả:** trừ vào chi phí chưa trả trước, phần còn lại mới trừ vào gốc (giả định `PAYMENT_ALLOCATION_COST_FIRST`). Đây là thứ tự thanh toán thông thường (cần xác minh căn cứ) và cũng là cách cho kết quả thấp nhất, nên ít báo oan nhất.
- Gốc trả một lần cuối kỳ: công thức trùng với `total_cost / tiền thực nhận × 365 / số ngày`. Ví dụ: 2.300.000 / (8.000.000 × 92) × 365 ≈ **114,06%/năm**.

So sánh các cách tính với ví dụ góp ngày (thực nhận 8 triệu, trả 100.000đ/ngày × 100 ngày):

| Cách tính | `legal_rate` |
|---|---|
| Chia cho tiền thực nhận (cách cũ) | ≈ 91% (bỏ sót ca ❌) |
| **Dư nợ bình quân, trả chi phí trước (đã chọn)** | **≈ 152%** |
| Dư nợ bình quân, chia đều theo tỷ lệ | ≈ 183% |
| Dư nợ bình quân, trả gốc trước | ≈ 228% |

> Cần đối chiếu với NQ 01/2021/NQ-HĐTP trước khi đặt `verified: true`; ghi quyết định vào ADR 0002; bộ fixture phải có một ca góp ngày.

---

## 9. `Finding` và `AggregatedResult`

### 9.1 `Finding`: một phát hiện

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `id` | `str` | `fr1`…, `fc1`… |
| `sources` | `list[FindingSource]` | Có cả hai nguồn khi đã gộp trùng |
| `type` | `FindingType` | Loại phát hiện |
| `original_type` | `FindingType?` | Loại ban đầu, chỉ có khi bị hạ xuống `insufficient_basis` |
| `severity` | `Severity` | Mức tác động, dùng để sắp xếp |
| `trap_code` | `str?` | Mã bẫy T01–T14 |
| `rule_id` | `str?` | Mã quy tắc trong `rules.yaml` |
| `locations` | `list[Evidence]` | Vị trí trên hợp đồng (có thể nhiều điều khoản) |
| `calc_refs` | `list[str]` | Các trường của `CalculationResult` được dùng |
| `legal_basis` | `list[str]` | `chunk_id` trong kho luật |
| `confidence` | `{extraction: Confidence?, finding: Confidence?}` | Tin cậy của trích xuất và của phát hiện |
| `action` | `Action` | Hành động khuyến nghị |
| `validation_errors` | `list[ValidationError]` | Lý do bị hạ loại |

Ràng buộc:
- `trap_code` và `rule_id` phải có **ít nhất một**.
- `Finding` **không chứa câu giải thích**: câu chữ do `explain` sinh vào `ReportDraft`.

**`ClauseFindingRaw`**: đầu ra thô của LLM #2, `clause_analysis` chuyển sang `Finding`:

| `ClauseFindingRaw` | → `Finding` |
|---|---|
| `clause_id` + `quote` | `locations[0]` |
| `trap_code`, `type` | `trap_code`, `type` (không vượt `max_type` của mã bẫy) |
| `legal_chunk_ids` | `legal_basis` |
| `confidence` | `confidence.finding` |
| `short_reason` | Chỉ để debug, không hiển thị |

### 9.2 Vùng lãi suất → finding → kết luận

Trần `cap` = 20%, ngưỡng hình sự `crim` = 5 × `cap` = 100%. Vùng xám **±10% của mỗi ngưỡng** (`grey_zone_relative = 0.10`): 18–22% và 90–110%.

| `rate_zone` | `legal_rate` | Finding phát ra | Kết luận |
|---|---|---|---|
| `within_cap` | ≤ 18% | không | ✅ |
| `near_cap_below` | 18–20% | không; ghi chú "sát ngưỡng" | ✅ |
| `near_cap_above` | 20–22% | `unfavorable` + gợi ý hỏi tư vấn viên | ⚠️ (không bao giờ ✅) |
| `above_cap` | 22–90% | `legal_risk` nếu quy tắc `verified` và `in_scope`; ngược lại `unfavorable` | ⚠️ |
| `near_criminal` | 90–110% | như `above_cap` + ghi chú "sát ngưỡng 100%" | ⚠️ (không ra ❌ chỉ vì lãi) |
| `criminal_level` | ≥ 110% | `fraud_signal` | ❌ |
| `unknown` | không tính được | `insufficient_basis` | ❓ |

**Hạ mức** (áp dụng cho mọi dòng): finding về lãi không vượt quá `unfavorable` khi
- `scope = needs_verification`, hoặc
- `zone_depends_on` khác rỗng (khi đó `action = ask_lender`).

> ⚖️ ⚠️ 🚨 là **loại finding**; ✅ ⚠️ ❌ ❓ là **kết luận tổng**. Hai khái niệm này chỉ gặp nhau qua bảng trên và §9.4.

### 9.3 Quy tắc ở `aggregate`

| Việc | Quy tắc |
|---|---|
| **Kiểm chứng** | 5 bước ở `Kien_truc...md` §2 mục 5, thêm kiểm tra `type` không vượt `max_type`. Không qua thì `original_type` = `type` cũ, `type` = `insufficient_basis`, ghi `validation_errors`. **Không xóa** finding |
| **Gộp trùng** | Cùng `trap_code` **và** có ít nhất một `clause_id` trùng → gộp: hợp `sources`, `locations`, `legal_basis`; lấy `type` cao hơn (không vượt `max_type`). Không có `trap_code` thì không gộp |
| **Xung đột** | Mã bẫy `rate_related` mà `rate_zone` là `within_cap` / `near_cap_below` → hạ xuống `insufficient_basis` (`conflict_with_calc`). **Số của rule_engine thắng** |

Các trường bắt buộc của mỗi mã bẫy trong `traps.json`, được kiểm lúc khởi động:

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `max_type` | `FindingType` | Loại cao nhất mã bẫy được phép sinh ra |
| `rate_related` | `bool` | Mã bẫy có nói về mức lãi không |
| `applies_to` | `list[LenderKind]` | Áp dụng cho loại bên cho vay nào |

### 9.4 `AggregatedResult`: kết luận tổng

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `schema_version`, `input_hash` | `str` | |
| `verdict` | `Verdict` | Kết luận tổng |
| `verdict_reason_code` | `str` | Ví dụ `RATE_CRIMINAL_LEVEL`, `OUT_OF_SCOPE_CREDIT_INSTITUTION` |
| `verdict_reason_params` | `dict` | Số liệu để điền vào câu kết luận |
| `findings` | `list[Finding]` | Đã kiểm chứng, sắp theo `severity` rồi `type` |
| `coverage` | `{traps_checked, traps_total, skipped: [{trap_code, reason}]}` | Đã kiểm bao nhiêu mã bẫy |
| `branch_status` | `{rule_engine, clause_analysis: BranchStatus}` | Trạng thái hai nhánh |

**Thứ tự xét kết luận**: dòng đầu tiên khớp thì dùng.

| # | Điều kiện | Kết luận |
|---|---|---|
| 1 | Có finding `fraud_signal` sau kiểm chứng | ❌ `high_risk` |
| 2 | Một nhánh lỗi hoặc timeout, hoặc `rate_zone = unknown` | ❓ `insufficient` |
| 3 | Có finding `legal_risk` hoặc `unfavorable` | ⚠️ `caution` |
| 4 | Phân tích điều khoản chưa đầy đủ (`partial`: có mục bị loại khi kiểm chứng, trang cần đối chiếu, trường phải khôi phục) | ❓ `insufficient` (`REVIEW_PARTIAL`) |
| 5 | Còn observation đã qua kiểm chứng nguồn (ô trống, lựa chọn chưa chốt, chi phí có điều kiện…) | ⚠️ `caution` (`NEEDS_CLARIFICATION`) |
| 6 | Còn lại | ✅ `safe` |

- Dòng 1 đứng trước dòng 2 để không bỏ sót ca ❌ khi thiếu dữ liệu. Finding chỉ đến từ LLM bị giới hạn bởi `max_type`, nên mã bẫy không được thiết kế để ra 🚨 thì không thể kéo kết luận lên ❌.
- `out_of_scope` không chạy bước này: `pipeline` trả thẳng báo cáo ❓ với `verdict_reason_code = OUT_OF_SCOPE_*`.

---

## 10. `ReportDraft` và `Report`

Giữ như `Kien_truc...md` §2 mục 6 và 7, thêm:
- `schema_version`; `Report.input_hash` = `ConfirmedLoanInfo.hash`.
- `findings[].action` dùng enum `Action`; câu hiển thị lấy từ template.
- `citations` do code dựng từ `chunk_id`.
- `numbers.show_multiple: bool` (Design.md D15): `true` khi `cap_multiple ≥ 2` (so trên `Decimal`, ngưỡng lấy từ cấu hình/knowledge, không viết cứng). `cap_multiple = null` → `false`. Frontend chỉ đọc cờ để chọn cách hiển thị con số lãi.
- `findings[].quote.page` bắt buộc có khi finding có trích dẫn (để tô trang trên `DocumentViewer`); `bbox` vẫn `null` trong MVP (§11).
- 🟡 `meta` (tên tệp, số trang, thời điểm phân tích) cho tiêu đề màn Kết quả (Design.md §15.1 X1).

---

## 11. Quyết định đã chốt (27/11/2026)

| # | Vấn đề | Quyết định | Việc còn lại |
|---|---|---|---|
| Q1 | Công thức `legal_rate`, vùng xám | Lãi đơn trên dư nợ bình quân theo ngày, trả chi phí trước (§8.4). Vùng xám ±10% của ngưỡng (§9.2) | Đối chiếu NQ 01/2021; ADR 0002; fixture góp ngày |
| Q2 | Kỳ hạn theo tuần | Thêm `week` vào `PeriodUnit` | |
| Q3 | Phí trả bên thứ ba | Tính khi bắt buộc **và** do bên cho vay chỉ định; chưa rõ thì tính bảo thủ + kịch bản nhạy cảm (§8.2, §8.3) | Màn Confirm thêm 2 câu hỏi |
| Q4 | Không rõ có hoàn lại | Tính bảo thủ + kịch bản nhạy cảm; kết luận phụ thuộc giả định thì tối đa ⚠️ (§8.3) | |
| Q5 | Ngưỡng `confidence` | Trường then chốt luôn bắt buộc xác nhận; `confidence` chỉ để tô màu, tạm 0,8 | Chỉnh theo tập dev ngày 5 |
| Q6 | Lãi chậm trả, phạt vi phạm | Chỉ phát ⚠️: lãi chậm trả so với 150% lãi trong hạn; phạt báo khi chồng lên lãi chậm trả hoặc tính theo ngày | Xác minh Đ.466, Đ.418 BLDS, NQ 01/2019 |
| Q7 | CCCD, số điện thoại | Không trích; che trong văn bản điều khoản; chỉ giữ cờ `id_number_present` (§4.2, §4.5) | |
| Q8 | Trường mới cho `traps.json` | Thêm `max_type`, `rate_related`, `applies_to`; kiểm lúc khởi động (§9.3) | Cập nhật `TrapCheck.md` |

Quy ước nhỏ đã chốt: làm tròn `ROUND_HALF_UP` chỉ khi hiển thị · `bbox = null` trong MVP · code chuyển số bằng chữ sang số · chỉ lưu cờ có/không cho thông tin các bên · ngày đến hạn không có trong tháng thì lấy ngày cuối tháng.

---

## 12. Truy vết: mục review → nơi xử lý

Mã `R-x.y` là mục trong `ConstractVerify_Review_Data_Contracts.md`.

| Review | Xử lý ở | Review | Xử lý ở |
|---|---|---|---|
| R-1.1 | §4.4, §6, §8.2 | R-3.1 | §1.3 `SignalCode`, §5 |
| R-1.2 | §0.4 | R-3.2 | §5 |
| R-1.3 | §0.1 | R-3.3 | §5 |
| R-1.4 | §1 | R-3.4 | §5, §7 |
| R-1.5 | §0.2, §4.1 | R-3.5 | Ghi nhận, không đổi schema |
| R-2.1 | §4.3, §4.4 | R-4.1 | §7 |
| R-2.2 | §4.3 | R-4.2 | §7, §8.2 |
| R-2.3 | §4.3 `signature_blocks` | R-4.3 | §2.3, §7 |
| R-2.4 | §2.2, §4.2 | R-4.4 | §1.1 `FieldStatus` |
| R-2.5 | §2.1, §4.5 | R-4.5 | §2.3, §7 |
| R-2.6 | §4.6 | R-5.1 | §9.4 |
| R-2.7 | §0.3, §4.2, §4.3 | R-5.2, R-5.3 | §9.2 |
| | | R-5.4, R-5.5 | §9.1, §9.3 |
| | | R-5.6 | §8.1 |

## Bổ sung intake trong nhánh Hưng — chờ review shared contracts

- `MoneyItemDecision` có `timing`, `frequency` để xác nhận đủ dữ kiện;
  `ConfirmEdits.acknowledged_warnings` và `UnaccountedDecision.reason` ghi nhận phản hồi.
- I4 áp dụng khi có lịch/ngày để kiểm tra. Thiếu dữ liệu sinh unresolved và chặn tính;
  lịch đã nhập nhưng sai bị từ chối. Không đoán ngày hoặc số tiền.
- Giá trị suy ra được xem trước qua `CONFIRM_DERIVED_REQUIRED`; không lưu confirmed
  trước khi chấp nhận. Ngày phát sinh phí định kỳ cũng cần xác nhận.
- Missing dùng product_rules.yaml; căn cứ/ngưỡng pháp lý theo ADR 0002, ưu tiên
  hơn Q1/Q6 và bảng finding cũ nếu mâu thuẫn.
- Schema khởi tạo 1.0 cùng fixture nằm trong code; chưa có dữ liệu production.
  Nếu tích hợp consumer đã dùng schema cũ phải đánh giá nâng version.
- API DTO và port: `contracts/intake_api.py`. Cách ghép: `HUNG_HANDOFF.md`.


## Bổ sung intake review — 30/11/2026

ConfirmEdits thêm confirmed_fields, review_required, mặc định []/false cho fixture offline. HTTP confirm luôn ép review_required=true. POST confirm/review trả ConfirmView (fields gồm status/source/confidence/page/quote, pending và pending_count; derived khi cần). Thừa nhận trường thiếu giữ unresolved. Sửa dữ liệu trên UI hủy các xác nhận cũ. Xem HUNG_COMPLETION.md; cần Lộc review trước merge.


## Bổ sung review mẫu trống — 01/12/2026

Đây là mở rộng additive của luồng hiện có; `ConfirmedLoanInfo` và hash xác nhận không đổi.

- `FieldValue.data_state` (optional để đọc dữ liệu cũ): `extracted`, `blank`, `not_found`, `partial`, `unreadable`, `conflicting`, `not_applicable`. Các trạng thái chưa biết/không áp dụng không mang giá trị 0 hoặc false. `blank/partial/conflicting/not_applicable` có bằng chứng. `status` cũ vẫn điều khiển bước xác nhận/tính toán.
- `ExtractionResult.evidence_review_pages`: trang có dòng OCR độ tin cậy thấp, cần đối chiếu ảnh. Không phải xác suất chính xác pháp lý. Bản trích xuất giữ trạng thái chi tiết kể cả sau xác nhận.
- `PrepaymentFeeKind.unknown`: chưa rõ phí trả trước hạn; không đồng nghĩa `none`. Nhánh cấm trả trước hạn cũ vẫn tương thích; rule phí chỉ xử lý `rate/fixed_amount`.
- `ClauseReviewResult`: findings, observations, reviewed_clause_ids, total_clauses, invalid_items, partial. `run_detailed` dùng trong pipeline; `run` cũ vẫn trả danh sách Finding cho caller cũ.
- `ReviewObservation` giữ loại nhận xét + evidence + applicability (dẫn chứng điều kiện/nhánh). Đây là nhận xét nội dung hợp đồng, không phải Finding pháp lý, không tự nâng mức ⚖️/🚨, không đưa chi phí có điều kiện vào dòng tiền.
- Model tham chiếu dòng có số thứ tự. Code lấy quote nguyên văn OCR, kiểm tra page/clause/range; aggregate kiểm tra lại quote. So khớp chuỗi không chứng minh model hiểu đúng nội dung; OCR không chắc làm trạng thái partial.
- `Report.clause_review`: pending, completed_with_findings, completed_no_findings, partial, error, timeout, skipped; kèm số điều khoản được model báo đã đọc, số nhận xét và mục bị loại. `completed_with_findings` bao gồm trường hợp có observation nhưng không có Finding pháp lý; frontend diễn đạt là có nội dung cần xem. Số điều khoản là đoạn OCR, không nhất thiết là số Điều của hợp đồng, và không phải thước đo recall.
- `Report.observations`: explanation từ template trong knowledge, evidence và applicability. Khác `findings[].citations` là căn cứ luật. `scope_needs_verification` luôn hiển thị riêng.
- Báo cáo đọc từ phiên cũ thiếu dữ liệu review giữ `pending`; không suy từ branch `ok` thành đã rà soát toàn bộ. Ngoài phạm vi đặt skipped. Rà soát một phần không nâng thành SAFE trong luồng detailed.

Các điểm nối thuộc phần dùng chung/Lộc cần Lộc review trước merge. Xem [báo cáo kiểm chứng](Hung/VN01_REVIEW_2026-12-01.md).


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

## Bổ sung XAI phía tính toán và báo cáo — 02/12/2026 (Lộc)

Mọi trường dưới đây là trường thêm, có giá trị mặc định; không đổi phép tính, kết luận hay hash.

| Object | Trường mới | Nơi ghi | Ý nghĩa |
|---|---|---|---|
| `Finding` | `trace: list[TraceStep{code, params}]` | rule_engine, clause_analysis, aggregate | Các bước dẫn tới phát hiện, ghi ngay khi quyết định. `params` là chuỗi (mã, số) |
| `CalculationResult` | `excluded_items: tuple[CostItem]` | rule_engine/costs | Khoản **không** tính vào chi phí vay, `reason_code` dạng `EXCLUDED_*` |
| `ReportFinding` | `quotes`, `sources`, `rule_id`, `trap_code`, `original_type`, `validation_errors`, `trace: list[ReportTraceStep{code, text, params}]` | output_guard | `quote` cũ giữ để tương thích (= `quotes[0]`) |
| `ReportBreakdown` | `excluded_items: list[ReportCostItem]` | output_guard | Bảng "khoản không tính" kèm lý do |
| `Report` | `provenance: ReportProvenance` | output_guard | `extraction_id`, `confirmed_version`, `confirmed_hash`, `classification_hash`, `rules_version`, `rules_review_status` |

Mã `TraceStep.code`:

| Mã | Ghi ở | `params` chính |
|---|---|---|
| `RULE_TRIGGERED` | rule_engine | `rule_id`, `rule_verified`, `rule_set` + tham số code tính của finding (ngưỡng, giá trị so sánh) |
| `TYPE_LIMITED` | rule_engine, clause_analysis | `wanted`, `applied`, `reason` = `rule_unverified` \| `scope_needs_verification` \| `trap_max_type` |
| `LLM_CLAUSE_MATCH` | clause_analysis | `trap_code`, `clause_id`, `llm_type`, `prompt_version` |
| `DOWNGRADED` | aggregate | `from`, `to`, `errors` (danh sách `ValidationErrorCode`) |
| `MERGED` | aggregate | `with` (id finding bị gộp), `sources` |

Câu hiển thị lấy từ `knowledge/templates/report.vi.yaml` (`trace_steps`, `validation_errors`,
`cost_reasons`), không chứa số; frontend tự định dạng số trong `params`.

## Bổ sung chatbot theo hợp đồng — 02/12/2026 (Lộc, ADR 0004)

`contracts/chat.py`. Route: `POST /api/sessions/{id}/chat` (`ChatRequest{message}` → `ChatAnswer`),
`GET /api/sessions/{id}/chat` (`ChatHistory`).

| Object | Trường | Ý nghĩa |
|---|---|---|
| `ChatAnswer` | `answer`, `citations: list[ChatCitation]`, `outcome`, `questions_left`, `report_input_hash` | `outcome` = `answered` \| `out_of_scope` (câu từ chối cố định) \| `guarded` (câu của model không qua kiểm tra, đã thay bằng câu an toàn) |
| `ChatCitation` | `kind` (`clause` \| `legal` \| `glossary`), `ref`, `label`, `text`, `page`, `url` | Nguồn để giao diện mở câu gốc/căn cứ. Văn bản điều khoản đã che CCCD/SĐT |
| `ChatTurn` | `role`, `content`, `citations`, `outcome`, `created_at` | Lưu trong RAM của phiên, xóa cùng phiên; đổi báo cáo thì hội thoại cũ bị xóa |

Kiểm tra bằng code trước khi trả lời (tối đa 2 lượt gọi, lượt 2 kèm lý do lỗi):
`clause_id` ∈ điều khoản của phiên, `chunk_id` ∈ căn cứ báo cáo đã trích, khóa glossary có thật, mọi
con số trong câu trả lời có trong ngữ cảnh hoặc trong câu hỏi. Lỗi mã: `REPORT_NOT_READY` (409),
`CHAT_LIMIT_REACHED` (429, `CHAT_MAX_QUESTIONS`, mặc định 20), `LLM_NOT_CONFIGURED` (503).

## Phần mở rộng XAI đầu vào (2026-12-02)

Schema bổ sung ở `contracts/explanation.py`; xem `Hung/XAI_INTAKE_V1.md`.
`ConfirmedLoanInfo.intake_explanation` mặc định null; metadata này không tham gia hash nghiệp vụ (`HASH_EXCLUDE` thêm `intake_explanation`). Bundle gắn extraction_id, confirmed_version/hash, classification_hash. Không thay đổi công thức, luật hoặc chữ ký bàn giao. `ConfirmView` bổ sung explanation cho từng trường, additional_explanations, classification_hash và scope_explanations. Classification bổ sung reason_explanations từ template đã được chọn.
Nguồn đã khớp vị trí vẫn chỉ là ngữ cảnh, không chứng minh từng thành phần hay hiệu lực pháp lý. OpenAPI/types phải được sinh lại khi schema đổi.

## Vision theo trang (2026-12-02)

PageReadSummary.method thêm vision; reader_model/image_sha256/reader_prompt_version và reader_attempts có default. SourceReference thêm reading_method/reader_model/image_sha256 có default. Nguồn vẫn chỉ kiểm vị trí, không xác minh nghĩa/ảnh. Không đổi ConfirmedLoanInfo business hash. Xem Hung/VISION_XAI_PAGES.md.
