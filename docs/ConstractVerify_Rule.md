# ConstractVerify: Trợ lý AI quét và phân tích hợp đồng vay

> **Mô tả bài toán và yêu cầu (requirement)**. Bản dùng cho cuộc thi AI trong Fintech, chủ đề *"Imagine the Future Workspace (Human Centered. AI Powered)"*
> Chủ đề dự thi: **Chống lừa đảo** (chính), **Trợ lý AI** (phụ)
> Phiên bản: **v2.3**, 27/11/2026 (cập nhật theo kiến trúc module, xem "Lịch sử thay đổi" cuối file), thời gian thực hiện MVP (sản phẩm tối thiểu): **1 tuần**
> Tài liệu chi tiết kiến trúc và cấu trúc repo: `ConstractVerify_Kien_truc_va_cau_truc_repo.md`
> Schema dữ liệu và enum: `ConstractVerify_Data_Contracts.md`

---

## 1. Tổng quan

**ConstractVerify** là trợ lý AI cho người chuẩn bị ký hợp đồng vay. Người dùng **tải lên ảnh hoặc tệp PDF của hợp đồng** trên web app (trình duyệt máy tính). Hệ thống làm 4 việc:

1. Đọc hợp đồng và trích xuất dòng tiền thật của khoản vay.
2. **Tính ra lãi suất thực**, kể cả phần lãi bị ngụy trang dưới dạng phí hoặc khấu trừ.
3. Đối chiếu với quy định pháp luật và chỉ ra các điều khoản bất lợi.
4. Giải thích bằng ngôn ngữ dễ hiểu, có trích dẫn căn cứ, để người dùng quyết định **trước khi đặt bút ký**.

> **Thông điệp chính:** Kẻ cho vay có thể đổi *tên gọi* khoản tiền ("phí hồ sơ", "tiền cọc", "phí thẩm định"), nhưng không giấu được *dòng tiền thật*. ConstractVerify nhìn vào bản chất kinh tế, không đọc máy móc theo câu chữ.

**Giới hạn trách nhiệm:** ConstractVerify là **công cụ cảnh báo sớm**, không thay thế luật sư hay cơ quan có thẩm quyền, và không tự đưa ra phán quyết pháp lý cuối cùng.

---

## 2. Bối cảnh và pain point

### 2.1 Vấn đề

- Tín dụng đen và cho vay nặng lãi hiếm khi ghi thẳng mức lãi cao. Chúng dùng các thủ đoạn:
  - **Khấu trừ trước**: giấy ghi vay 10 triệu, người vay thực nhận 8 triệu.
  - **Phí trá hình**: "phí hồ sơ", "phí tư vấn", "phí bảo hiểm", "tiền giữ chỗ".
  - **Gộp lãi vào gốc**: số tiền ghi trên giấy đã bao gồm sẵn tiền lãi.
  - **Không ghi lãi suất**, hoặc ghi lãi theo ngày ("2.000đ/triệu/ngày"), hoặc **góp ngày**.
  - **Lãi phạt chậm trả** rất cao, phí trả trước hạn vô lý.
  - **Điều khoản đòi nợ** xâm phạm quyền riêng tư (liên hệ người thân, giữ giấy tờ tùy thân).
- Ngay cả cơ quan tố tụng cũng phải cộng dồn các khoản phí để xác định lãi suất thực. Người vay bình thường, lại đang cần tiền gấp, gần như không thể tự tính.
- Người vay chỉ phát hiện ra mình bị bẫy khi đã ký và đã mất tiền.

### 2.2 Đối tượng người dùng

| Vai trò | Mô tả | Nhu cầu |
|---|---|---|
| **Người dùng chính** | Cá nhân sắp ký hợp đồng vay dân sự, vay cầm đồ, vay qua app hoặc giấy vay tay | Biết nhanh (khoảng 30 giây) có nên ký hay không, và vì sao |
| **Người dùng hỗ trợ** | Tư vấn viên của tổ chức trợ giúp pháp lý hoặc bảo vệ người tiêu dùng; chuyên viên **compliance** (bộ phận tuân thủ) của fintech khi rà soát *mẫu hợp đồng* trước khi phát hành | Giảm thời gian đọc và tra cứu, chỉ tập trung vào các ca cần phán đoán |

> Góc "Future Workspace": AI làm phần đọc, trích xuất, tính toán và tra cứu lặp đi lặp lại. Con người xác nhận và quyết định ở các ca mơ hồ (**human-in-the-loop**, tức con người nằm trong vòng kiểm soát).

---

## 3. Phạm vi

### 3.1 Trong phạm vi MVP

- **Loại hợp đồng:** hợp đồng vay tiền **dân sự** bằng tiếng Việt: vay giữa cá nhân, vay cầm đồ, giấy vay tay, hợp đồng của các app vay không phải tổ chức tín dụng.
- **Đầu vào:** tệp tải lên: ảnh (JPG, PNG, HEIC; 1 đến nhiều trang) hoặc PDF; có thể chứa chữ viết tay. Người dùng có thể tự chụp bằng điện thoại rồi tải ảnh lên, nhưng app không dùng camera. Tệp Word (`.docx`) chưa hỗ trợ trong MVP: người dùng lưu thành PDF rồi tải lên.
- **3 nhóm điều khoản rà soát:**
  1. Lãi suất, phí, khấu trừ (tính lãi suất thực).
  2. Trả chậm (lãi phạt, phạt vi phạm).
  3. Trả trước hạn, quyền đơn phương thay đổi điều kiện, biện pháp đòi nợ.

### 3.2 Ngoài phạm vi MVP (đưa vào phần tầm nhìn)

- Hợp đồng của **tổ chức tín dụng / công ty tài chính**. Lý do: nhóm này chịu điều chỉnh của luật chuyên ngành, trần 20%/năm của Bộ luật Dân sự không áp dụng.
- Quản lý hiệu lực, sửa đổi và quy định chuyển tiếp của văn bản pháp luật.
- Dashboard đầy đủ cho chuyên viên, audit log (nhật ký kiểm toán).
- Phát hiện tẩy xóa, sửa số trên ảnh hợp đồng.
- Thay mặt người dùng ký, hủy hợp đồng hoặc gửi khiếu nại.

### 3.3 Vì sao phải xác định loại hợp đồng trước

Áp sai bộ luật dẫn tới **báo oan**, ví dụ áp trần 20% lên một hợp đồng hợp pháp của công ty tài chính. Vì vậy hệ thống **phải phân loại hợp đồng trước khi áp luật**:

- Hỏi người dùng loại bên cho vay ngay ở bước nhập liệu.
- Đồng thời LLM suy luận loại hợp đồng từ nội dung (tên bên cho vay, mã số doanh nghiệp, giấy phép).
- Nếu hai nguồn mâu thuẫn, trả kết quả "cần xác minh" và **chặn mọi kết luận ⚖️ dựa trên trần 20%** (chỉ còn ⚠️).
- Nếu không phải hợp đồng vay, hoặc bên cho vay là tổ chức tín dụng / công ty tài chính: **dừng sớm**, trả ❓ kèm lý do "ngoài phạm vi", không chạy các bước phân tích.

Phân loại được làm **bằng code** (bảng quyết định), dựa trên lựa chọn của người dùng và các tín hiệu LLM trích ra từ hợp đồng. LLM không ra quyết định cuối cùng.

---

## 4. Ba loại kết quả (phải tách biệt)

| Loại | Ý nghĩa | Cách trình bày |
|---|---|---|
| ⚖️ **Rủi ro pháp lý** | Có dấu hiệu không phù hợp với quy định đang áp dụng | Điều khoản + căn cứ + mức độ chắc chắn |
| ⚠️ **Điều khoản bất lợi** | Làm tăng chi phí hoặc giảm quyền lợi, nhưng chưa chắc trái luật | Giải thích tác động + câu hỏi cần làm rõ với bên cho vay |
| 🚨 **Dấu hiệu tín dụng đen / lừa đảo** | Lãi thực vượt ngưỡng nghiêm trọng, thủ đoạn ngụy trang, điều khoản đòi nợ bất thường | Cảnh báo mạnh + khuyến nghị hành động; **không kết luận** có hành vi phạm tội |

**Kết luận tổng** cho cả hợp đồng: ✅ An toàn · ⚠️ Cần cân nhắc · ❌ Rủi ro cao · ❓ Chưa đủ căn cứ.

---

## 5. Kiến trúc giải pháp

### 5.1 Luồng xử lý và các module

Kiến trúc **modular monolith** (nguyên khối chia module): backend là 1 ứng dụng FastAPI gồm 9 module theo luồng; frontend là 1 ứng dụng web riêng. Các module không gọi nhau; thứ tự chạy do `pipeline` điều phối.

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

Ghi chú khác về luồng:
- **Người dùng sửa số liệu** → tạo `ConfirmedLoanInfo` version mới, chạy lại từ 4a (toàn bộ là code, rất nhanh). 4b chỉ chạy lại khi loại hợp đồng thay đổi.
- **Kiểm tra hai lần:** bước 5 kiểm từng phát hiện (mã bẫy, đoạn trích, căn cứ); bước 7 kiểm lời giải thích (vì bước 6 có thể dùng LLM).

| Module | Bản chất | Input → Output |
|---|---|---|
| 0. ingest | Code | File upload → `PageSet` |
| 1. extraction | LLM #1 + hậu xử lý bằng code | `PageSet` → `ExtractionResult` |
| 2. classify | Code | `ExtractionResult` + lựa chọn người dùng → `Classification` |
| 3. confirm | Code + người dùng | `ExtractionResult` + chỉnh sửa → `ConfirmedLoanInfo` |
| 4a. rule_engine | Code | `ConfirmedLoanInfo` → `CalculationResult` + `Finding[]` |
| 4b. clause_analysis | LLM #2 + truy xuất bằng code | điều khoản + `Classification` → `Finding[]` |
| 5. aggregate | Code | `Finding[]` hai nhánh → `AggregatedResult` |
| 6. explain | Template + LLM #3 (tùy chọn) | `AggregatedResult` → `ReportDraft` |
| 7. output_guard | Code | `ReportDraft` → `Report` |

### 5.2 Phân vai công nghệ

| Công nghệ | Việc phù hợp | **Không** giao cho nó |
|---|---|---|
| Computer Vision (OpenCV) | Đánh giá chất lượng ảnh (mờ, lóa), chuẩn hóa ảnh. Nắn phối cảnh để sau MVP | Kết luận gì về nội dung |
| Vision LLM / OCR | Đọc chữ (kể cả viết tay), bảng, bố cục | Tính toán, kết luận pháp lý |
| LLM | Trích xuất trường thông tin, **gợi ý** bản chất khoản tiền, phân loại điều khoản, làm mượt lời giải thích | **Tự tính tiền**, **tự nhớ luật**, tự viết số hiệu điều luật, quyết định khoản nào tính vào lãi |
| RAG | Cung cấp đoạn luật liên quan (đã lọc theo loại hợp đồng) làm căn cứ; LLM chỉ được chọn `chunk_id` trong danh sách được cấp | Bảo đảm kết luận đúng chỉ vì tìm được văn bản có nghĩa gần |
| Rule engine (code) | Tính dòng tiền, lãi suất thực, so ngưỡng, kiểm tra dữ liệu cần cho sản phẩm, **quyết định khoản nào là chi phí vay** | Diễn giải các tình huống mơ hồ |
| Code tính toán (`Decimal`) | Lãi suất, lịch trả, phí, mô phỏng kịch bản | Đoán dữ liệu bị thiếu |
| Code kiểm chứng (aggregate, output_guard) | Kiểm mã bẫy, đoạn trích, từ phủ định, con số, trích dẫn | Tạo phát hiện mới hoặc đổi con số |

> **Nguyên tắc:** cái gì đo đếm được thì làm bằng code (deterministic, tức chạy lại luôn ra cùng kết quả). Cái gì cần hiểu ngữ cảnh mới giao cho LLM.

### 5.3 Công nghệ gợi ý

| Thành phần | Lựa chọn |
|---|---|
| Frontend | Web app desktop-first (ưu tiên trình duyệt máy tính, vẫn dùng được trên màn hẹp); đưa hợp đồng vào bằng **tải tệp lên** (kéo thả, chọn tệp, dán ảnh), không dùng camera. Chi tiết: `Design.md` |
| Backend | FastAPI (Python), Pydantic (kiểm tra cấu trúc dữ liệu) |
| CV / OCR | OpenCV, Vision LLM API (dự phòng: PaddleOCR) |
| Tính toán | Python `Decimal`; giải nghiệm IRR bằng chia đôi khoảng (bisection) trên `Decimal`; `scipy.optimize.brentq` chỉ dùng làm đáp án đối chứng trong test |
| Kho tri thức | MVP: file `rules.yaml`, `traps.json`, `legal_chunks.jsonl` nạp lúc khởi động; lọc metadata rồi đưa toàn bộ đoạn luật còn lại vào context. Tầm nhìn: PostgreSQL + pgvector khi kho mở rộng |
| LLM | LLM API, structured output (đầu ra theo schema JSON); 3 chế độ: thật / giả lập (test) / phát lại (demo dự phòng) |
| Phiên | Lưu trong bộ nhớ + thư mục tạm, TTL (thời gian sống) 30 phút, có nút "Xóa ngay" |

---

## 6. Bộ tri thức

### 6.1 Quy tắc cứng: `rules.yaml` (dùng trong code)

```yaml
civil_loan:                      # Vay dân sự (BLDS 2015)
  metric: legal_rate             # đại lượng DUY NHẤT dùng để so ngưỡng (xem "Hai đại lượng lãi suất" bên dưới)
  legal_rate_formula: simple_on_avg_outstanding_v1   # lãi đơn trên dư nợ bình quân theo ngày (Data_Contracts §8.4)
  grey_zone_relative: 0.10       # vùng xám ±10% của ngưỡng: 18–22% quanh 20%, 90–110% quanh 100%
  rules:
    - id: R-RATE-CAP
      max_annual_rate: 0.20      # Đ.468 k1: tối đa 20%/năm; phần vượt không có hiệu lực
      source_chunk_id: blds2015-d468-k1
      verified: false            # chỉ người có chuyên môn pháp lý được duyệt true
      verified_by: null
      verified_date: null
    - id: R-CRIMINAL-MULT
      criminal_threshold_multiplier: 5   # Đ.201 BLHS: gấp ≥5 lần mức tối đa (≈100%/năm), kèm điều kiện thu lợi bất chính
      source_chunk_id: blhs2015-d201
      verified: false
    - id: R-LATE-INTEREST
      overdue_principal_max_multiple: 1.5  # CẦN XÁC MINH: Đ.466 k5 — lãi trên nợ gốc quá hạn ≤ 150% lãi trong hạn; chỉ phát ⚠️
      source_chunk_id: blds2015-d466-k5
      verified: false
    - id: R-BREACH-PENALTY
      flag_if: [penalty_and_late_interest_on_same_amount, penalty_charged_per_day]   # CẦN XÁC MINH: Đ.418 BLDS, NQ 01/2019/NQ-HĐTP; BLDS không đặt trần mức phạt → chỉ phát ⚠️
      source_chunk_id: blds2015-d418
      verified: false
    - id: R-DEFAULT-RATE
      default_rate_if_unspecified: 0.10    # 50% mức trần; CHỈ áp dụng khi có tranh chấp và có thỏa thuận trả lãi nhưng không ghi rõ mức. KHÔNG dùng làm lãi mặc định để tính
      source_chunk_id: blds2015-d468-k2
      verified: false

credit_institution:              # Ngoài phạm vi MVP → dừng sớm ở bước classify
  apply_civil_cap: false
  note: "Áp dụng luật chuyên ngành (Luật các TCTD và văn bản hướng dẫn)"
```

**Quy tắc dùng cờ `verified`:** rule engine **chỉ được phát ⚖️ (rủi ro pháp lý) từ quy tắc `verified: true`**. Quy tắc chưa xác minh chỉ được phát ⚠️ kèm câu hỏi cần làm rõ.

**Cập nhật sau review của Hưng:** `R-REQUIRED-FIELDS` là quy tắc sản phẩm,
cấu hình tại `knowledge/product_rules.yaml`; thiếu trường không tự chứng minh
hợp đồng trái luật. AI chỉ được `approve_pending_human`; `verified_by` phải là
người có chuyên môn pháp lý, kèm ngày và bằng chứng duyệt. Rule phải khai báo
trigger, output enum và mức tối đa khi chưa verified. R09 và kết luận pháp lý
về đòi nợ/quyền riêng tư defer. Quyết định mới này ưu tiên hơn các ví dụ/ngưỡng
cũ bên dưới; xem `decisions/0002-legal-review-gates.md`.

**Hai đại lượng lãi suất** (tính trong module `rule_engine`):

| Đại lượng | Dùng để | Cách tính |
|---|---|---|
| `legal_rate` | **So ngưỡng** 20% và 100% | Đã chọn thử nghiệm kỹ thuật, chưa xác minh pháp lý: lãi đơn/năm tính trên **dư nợ bình quân theo ngày**, bắt đầu từ tiền thực nhận. Mỗi khoản trả được phân bổ vào chi phí trước rồi mới vào gốc. Chi phí vay được tính theo mô hình kinh tế; khoản nào là lãi theo pháp luật cần duyệt riêng. Chi tiết và ví dụ: `ConstractVerify_Data_Contracts.md` §8.4. **Vẫn phải đối chiếu với Nghị quyết 01/2021/NQ-HĐTP trước khi đặt `verified: true`** |
| `economic_rate` | **Giải thích** chi phí thực cho người dùng | IRR theo ngày thực (XIRR), báo cả danh nghĩa/năm và hiệu dụng/năm |

Lý do tách: cùng một hợp đồng ví dụ, các quy ước tính khác nhau cho kết quả từ ~91% đến ~114%/năm, nằm ngang qua ngưỡng 100%. Kết luận không được phụ thuộc vào việc chọn công thức nào lúc code.

Ngưỡng phân loại (so trên `legal_rate`):

| `legal_rate` (danh nghĩa/năm) | `rate_zone` | Đóng góp vào kết luận |
|---|---|---|
| ≤ 18% | `within_cap` | ✅ Trong giới hạn |
| 18% < r ≤ 20% | `near_cap_below` | ✅ kèm ghi chú "sát ngưỡng" |
| 20% < r ≤ 22% | `near_cap_above` | ⚠️ kèm ghi chú cần tư vấn viên (**không bao giờ ✅** khi đã vượt trần) |
| 22% < r < 90% | `above_cap` | ⚠️ Cảnh báo vượt ngưỡng; hậu quả pháp lý chỉ nêu khi đủ căn cứ đã duyệt |
| 90% ≤ r < 110% | `near_criminal` | ⚠️ kèm ghi chú "sát ngưỡng 100%, cần tư vấn viên"; không ra ❌ chỉ vì lãi |
| ≥ 110% | `criminal_level` | ❌ Dấu hiệu cho vay lãi nặng (cần thêm điều kiện về số tiền thu lợi bất chính để cấu thành tội) |
| Không tính được | `unknown` | ❓ |

Các mốc trên tính từ `grey_zone_relative` = 0,10. Vùng xám chỉ được hạ ❌ xuống ⚠️, không hạ ⚠️ xuống ✅.

Hai trường hợp kết luận về lãi bị giới hạn ở ⚠️ dù `legal_rate` cao:
- Hợp đồng `needs_verification`.
- Kết luận phụ thuộc vào một giả định chưa chắc chắn, ví dụ một khoản tiền không rõ có được hoàn lại không. Lúc đó báo cáo nêu câu hỏi cụ thể để người dùng hỏi lại bên cho vay.

Chi tiết: `ConstractVerify_Data_Contracts.md` §8.3, §9.2.

### 6.2 Kho văn bản pháp luật (dùng cho RAG)

| Văn bản | Phần dùng |
|---|---|
| Bộ luật Dân sự 2015 | Điều 463–471 (hợp đồng vay tài sản, lãi suất, nghĩa vụ trả nợ, trả trước hạn) |
| Bộ luật Hình sự 2015 (sửa đổi 2017) | Điều 201 (tội cho vay lãi nặng trong giao dịch dân sự) |
| Nghị quyết 01/2021/NQ-HĐTP | Hướng dẫn áp dụng Điều 201, cách tính thu lợi bất chính |
| Nghị quyết 01/2019/NQ-HĐTP | Hướng dẫn áp dụng quy định về lãi, lãi suất, phạt vi phạm (dùng cho lãi chậm trả và phạt vi phạm) |
| Xử phạt hành chính (R09) | Defer trong MVP; chưa phát cảnh báo chế tài |
| Luật Bảo vệ quyền lợi người tiêu dùng 2023 | Điều 23 (hình thức hợp đồng theo mẫu), Điều 25 (điều khoản không được phép) |

**Chunking** (cách cắt đoạn): mỗi chunk tương ứng một **Điều/khoản**. Metadata (thông tin đi kèm) tối thiểu:

```json
{ "van_ban": "BLDS 2015", "so_hieu": "91/2015/QH13", "dieu": "468", "khoan": "1",
  "pham_vi": ["civil_loan"], "chu_de": ["lai_suat"], "url_nguon": "..." }
```

Mỗi chunk có thêm `chunk_id` duy nhất (ví dụ `blds2015-d468-k1`). Mọi nơi trích dẫn luật (`rules.yaml`, `traps.json`, output của LLM) chỉ được tham chiếu bằng `chunk_id`; lúc khởi động hệ thống kiểm tra mọi `chunk_id` được tham chiếu đều tồn tại.

**Cách truy xuất (RAG) trong MVP:**
1. **Lọc metadata trước** theo `pham_vi` (loại hợp đồng) và `chu_de`. Một đoạn luật có nghĩa gần với điều khoản hợp đồng chưa chắc đã là căn cứ áp dụng được.
2. Kho MVP sau khi lọc chỉ còn khoảng 30–60 đoạn, nên **đưa toàn bộ vào context** của LLM #2. Khả năng hiểu ngữ nghĩa nằm ở LLM khi đọc các đoạn này.
3. **Tìm kiếm vector** (pgvector/FAISS) để dành cho khi kho mở rộng sang luật chuyên ngành và không còn nhét hết vào context được.

> ⚠️ Toàn bộ kho phải được **tra lại hiệu lực tại thời điểm nộp bài**, lấy từ nguồn chính thức (vbpl.vn, Cổng TTĐT Chính phủ), và nếu được thì nhờ giảng viên hoặc người có chuyên môn luật duyệt.

### 6.3 Danh mục điều khoản bẫy (Trap Taxonomy)
- Có file riêng cho mục này (TrapCheck.md)
---

## 7. Cấu trúc dữ liệu

> Schema đầy đủ, enum và invariant của mọi object nằm ở **`ConstractVerify_Data_Contracts.md`** (nguồn sự thật duy nhất). Mục này chỉ tóm tắt.

| Object | Tạo bởi | Dùng bởi | Đặc điểm |
|---|---|---|---|
| `ExtractionResult` | 1. extraction | classify, màn Xác nhận, clause_analysis | Mỗi trường là `FieldValue` (`value`, `status`, `raw_text`, `confidence`, `evidence`); `money_items`, `clauses` phủ toàn văn bản; `missing`, `inconsistencies`, `unaccounted_amounts` do code sinh |
| `Classification` | 2. classify | mọi bước sau | `document_kind`, `lender_kind`, `scope`, `rule_set`, `reason_codes` |
| `ConfirmEdits` | màn Xác nhận | 3. confirm | Chỉnh sửa và quyết định của người dùng |
| `ConfirmedLoanInfo` | 3. confirm | rule_engine và các bước sau | Bất biến, có `version` + `hash`; mỗi trường là `ConfirmedValue` có `source` và `original_status` |
| `CalculationResult` | 4a. rule_engine | aggregate, explain, output_guard | Dòng tiền, `cost_items`, `legal_rate`, `economic_rate`, `rate_zone` |
| `Finding` | 4a, 4b | aggregate, explain | Loại, mã bẫy / mã quy tắc, vị trí, căn cứ (`chunk_id`), hành động |
| `AggregatedResult` | 5. aggregate | explain | Kết luận tổng, finding đã kiểm chứng và sắp xếp |

`rule_engine` **chỉ nhận** `ConfirmedLoanInfo`, nên không thể tính lãi trên dữ liệu người dùng chưa duyệt.

Bốn nguyên tắc thiết kế:
1. **Mỗi trường có `status`:** `found` · `not_stated` (hợp đồng không ghi) · `unreadable` (ảnh không đọc được) · `ambiguous` (ghi nhưng mơ hồ). Phân biệt "không ghi" với "không đọc được" vì hai trường hợp dẫn tới hành động khác nhau (cảnh báo điều khoản thiếu / yêu cầu chụp lại).
2. **Mỗi loại khoản tiền chỉ nằm ở một chỗ:** gốc, lãi theo hợp đồng, lãi chậm trả, phạt vi phạm, phí trả trước hạn có trường riêng; mọi khoản khác (phí, khấu trừ, tiền giữ chỗ, tiền cọc) vào `money_items`, tách *tên trên giấy* khỏi *bản chất kinh tế*. Nhờ vậy không tính hai lần và khoản tiền tên lạ không bị rơi mất.
3. **Lưới an toàn bằng code:** quét toàn bộ văn bản điều khoản tìm cụm có dạng số tiền; cụm nào không khớp một trường hoặc `money_items` thì đưa vào `unaccounted_amounts` để người dùng xác nhận.
4. **Khoản nào được tính vào lãi thực do `rule_engine` quyết định** bằng quy tắc cố định: bên vay trả cho bên cho vay, không hoàn lại, không phải khoản phát sinh khi vi phạm. Các dữ kiện của quy tắc này (`payer`, `payee`, `refundable`, `timing`) được **người dùng xác nhận**; `nature` do LLM gợi ý chỉ dùng để giải thích.

Mỗi lần người dùng sửa số liệu tạo version mới; báo cáo chỉ hiển thị khi `Report.input_hash` khớp version hiện tại. Phát hiện không qua kiểm chứng ở bước `aggregate` bị **hạ xuống** `insufficient_basis`, không bị xóa.

### 7.4 Ví dụ một phát hiện

| Trường | Giá trị |
|---|---|
| Vị trí | Trang 1, Điều 3 |
| Loại | 🚨 Dấu hiệu tín dụng đen · T01 + T03 |
| Nội dung gốc | "Bên B thanh toán phí hồ sơ 2.000.000đ khi nhận tiền… Bên B xác nhận đã nhận đủ 10.000.000đ" |
| Giải thích | Bạn thực nhận 8 triệu nhưng phải trả 10,3 triệu sau 3 tháng. "Phí hồ sơ" thực chất là tiền lãi trả trước. |
| Tính toán | `legal_rate` (dùng so ngưỡng; lãi đơn trên dư nợ bình quân theo ngày, ở đây gốc trả cuối kỳ nên dư nợ luôn là 8 triệu): tổng chi phí 2,3 triệu / 8 triệu thực nhận trong 92 ngày ≈ **114%/năm**, gấp ~5,7 lần mức tối đa 20%/năm. `economic_rate` (để giải thích): IRR ≈ 8,88%/tháng → ≈ 106,6%/năm danh nghĩa |
| Căn cứ | BLDS 2015 Điều 468 khoản 1; BLHS Điều 201; Nghị quyết 01/2021/NQ-HĐTP (hiển thị từ `chunk_id`) |
| Hành động | Không nên ký. Nếu buộc phải vay, yêu cầu ghi đúng số tiền thực nhận vào hợp đồng; liên hệ tư vấn viên. |

---

## 8. Yêu cầu phi chức năng (Non-functional Requirements)
- Các ràng buộc cho các chức năng
| Mã | Yêu cầu |
|---|---|
| NFR-1 Tốc độ | Có kết quả trong ≤ 30 giây cho hợp đồng 1–3 trang (không tính thời gian người dùng xác nhận). LLM #2 chạy nền trong lúc người dùng xác nhận; sau khi bấm "Xác nhận" phần còn lại chủ yếu là code |
| NFR-2 Grounding (có căn cứ) | 100% trích dẫn pháp luật phải tồn tại trong kho; trích dẫn chỉ đi qua `chunk_id`; `aggregate` và `output_guard` chặn mọi trích dẫn ngoài kho |
| NFR-3 Tính toán | Sai số 0 trên bộ test có đáp án xác định; dùng `Decimal`. "Sai số 0" nghĩa là: tiền khớp chính xác đến đồng; lãi suất khớp sau khi làm tròn 2 chữ số thập phân của %; kết luận ✅/⚠️/❌ khớp 100% (nhóm chốt) |
| NFR-4 Quyền riêng tư | Không lưu ảnh lâu dài khi chưa có đồng ý; xóa dữ liệu theo phiên; che CCCD/số điện thoại trong log; nói rõ cho người dùng biết ảnh được gửi tới dịch vụ LLM bên ngoài |
| NFR-5 Dễ hiểu | Kết luận tổng đọc hiểu trong 1 câu; thuật ngữ pháp lý luôn kèm giải thích |
| NFR-6 An toàn kết luận | Ưu tiên không bỏ sót ca ❌; ca mơ hồ báo ⚠️/❓, không kết luận chắc chắn; luôn có tuyên bố giới hạn trách nhiệm |

---

## 9. Đánh giá

### 9.1 Bộ test (tự xây dựng, biết trước đáp án)

- **20–30 hợp đồng**, từ mẫu công khai, điền thông tin giả:
  - ~8 hợp đồng "sạch" (để đo tỷ lệ báo oan).
  - ~15 hợp đồng cài 1–3 bẫy từ danh mục T01–T14.
  - ~5 hợp đồng mơ hồ hoặc thiếu thông tin (đáp án đúng là ❓).
- **In ra rồi chụp lại** trong nhiều điều kiện: nghiêng, thiếu sáng, lóa; vài bản viết tay.
- **Tách riêng** tập dùng để viết prompt và tập dùng để đánh giá.
- **Không** dùng hợp đồng thật của người quen, vì lý do quyền riêng tư.

### 9.2 Chỉ số

| Thành phần | Chỉ số | Mục tiêu MVP |
|---|---|---|
| Trích xuất | Tỷ lệ đúng từng trường (gốc, thực nhận, phí, lịch trả) | ≥ 90% |
| Tính toán | Sai số so với đáp án | 0 |
| Phát hiện bẫy | Recall (tỷ lệ bẫy bắt được) theo từng mã | ≥ 85% |
| Báo oan | Tỷ lệ cảnh báo sai trên hợp đồng sạch | ≤ 10% |
| Grounding | Tỷ lệ trích dẫn đúng điều luật liên quan | ≥ 90% |

> Con số trên slide: *"Phát hiện đúng X/Y bẫy, báo oan Z/8 hợp đồng sạch"*.

---

## 10. Rủi ro và biện pháp

| Rủi ro | Hậu quả | Biện pháp |
|---|---|---|
| OCR đọc sai số hoặc từ phủ định | Sai toàn bộ phân tích | Kiểm tra chéo số với chữ; người dùng xác nhận; hiển thị vùng ảnh gốc |
| LLM bỏ sót khoản tiền mang tên lạ | Lãi thực bị tính thấp | Mọi khoản tiền vào `money_items`; code quét số tiền chưa được giải thích → `unaccounted_amounts` để người dùng xác nhận |
| Kết luận phụ thuộc công thức tính lãi | Báo oan hoặc bỏ sót ca sát ngưỡng | Tách `legal_rate` / `economic_rate`; chốt công thức; vùng xám quanh ngưỡng |
| Áp sai bộ luật | Báo oan hợp đồng hợp pháp | Phân loại hợp đồng trước; lọc metadata trước khi truy xuất |
| LLM bịa điều luật hoặc suy diễn quá mức | Mất uy tín, gây hại cho người dùng | RAG trên kho đã duyệt; LLM chỉ chọn `chunk_id` được cấp; kiểm chứng ở `aggregate` và `output_guard`; trạng thái "chưa đủ căn cứ" |
| LLM tính sai | Kết luận sai | LLM chỉ trích xuất, mọi phép tính làm bằng code; `output_guard` kiểm mọi con số trong lời giải thích |
| Mạng / API LLM lỗi khi thuyết trình | Demo thất bại | Chế độ phát lại (replay) kết quả đã lưu cho các hợp đồng demo |
| Quá nhiều cảnh báo | Người dùng bỏ qua hết | Sắp theo tác động; gộp cảnh báo trùng; kết luận tổng ngắn gọn |
| Lộ dữ liệu cá nhân | Mất niềm tin, vi phạm quy định | Xóa theo phiên; che thông tin nhạy cảm; minh bạch với người dùng |
| Người dùng coi kết quả là tư vấn pháp lý | Quyết định sai | Tuyên bố giới hạn; chuyển tư vấn viên với ca ❌/❓ |

---


## 11. Tầm nhìn mở rộng (chỉ trình bày trên slide)

- Hỗ trợ hợp đồng của tổ chức tín dụng (áp luật chuyên ngành, tập trung vào điều khoản bất lợi).
- Kho luật có quản lý phiên bản, hiệu lực và quy định chuyển tiếp.
- Phát hiện tẩy xóa, sửa số trên ảnh hợp đồng.
- Mạng lưới cảnh báo chung: các mẫu hợp đồng bẫy và bên cho vay bị báo cáo được chia sẻ ẩn danh giữa người dùng.
- Dashboard cho đội compliance của fintech: rà soát hàng loạt mẫu hợp đồng trước khi phát hành.

---

## Phụ lục: Lưu ý pháp lý

Các quy định nêu trong tài liệu (trần 20%/năm tại Điều 468 BLDS 2015; ngưỡng gấp 5 lần tại Điều 201 BLHS; Nghị quyết 01/2021/NQ-HĐTP; Luật BVQLNTD 2023) đã được tra cứu sơ bộ vào ngày 25/11/2026. Trước khi nộp bài, nhóm cần **kiểm tra lại hiệu lực và nội dung trên nguồn chính thức**, và nếu có thể thì nhờ người có chuyên môn pháp lý xác nhận.

---

## Lịch sử thay đổi

**v2.3 (27/11/2026)**, chốt các quyết định Q1–Q8 của `ConstractVerify_Data_Contracts.md` §11:
- §6.1: `legal_rate` = lãi đơn trên dư nợ bình quân theo ngày, phân bổ vào chi phí trước; vùng xám đổi từ ±5 điểm % sang ±10% của ngưỡng (18–22%, 90–110%); `R-LATE-INTEREST` đổi sang mức 150% lãi trong hạn; thêm `R-BREACH-PENALTY` (chỉ phát ⚠️); kết luận về lãi bị giới hạn ở ⚠️ khi phụ thuộc giả định chưa chắc chắn.
- §6.2: thêm Nghị quyết 01/2019/NQ-HĐTP vào kho luật.

**v2.2 (27/11/2026)**, sửa theo `ConstractVerify_Review_Data_Contracts.md`:
- §6.1: `R-REQUIRED-FIELDS` dùng `signature_blocks` (có ô ký) thay cho `signatures`; bảng ngưỡng chuyển sang `rate_zone`, vùng xám quanh 20% không bao giờ cho ra ✅ khi đã vượt trần.
- §7: bỏ schema chi tiết trùng lặp, chuyển toàn bộ sang `ConstractVerify_Data_Contracts.md`; thêm nguyên tắc "mỗi loại khoản tiền chỉ nằm ở một chỗ".

**v2.1 (27/11/2026)**:
- §5.1: `clause_analysis` khởi động **sau `classify`** (chỉ khi trong phạm vi), không còn khởi động ngay sau `extraction`. Tránh gọi LLM #2 vô ích cho hợp đồng ngoài phạm vi, và vì `clause_analysis` cần `contract_type` để lọc bẫy và đoạn luật.
- §5.1: sơ đồ luồng ghi object dữ liệu được truyền trên từng mũi tên.

**v2 (25/11/2026)**, cập nhật theo kiến trúc module:
- §3.3: thêm dừng sớm khi ngoài phạm vi; phân loại bằng bảng quyết định trong code.
- §5.1: thay luồng 10 bước bằng 9 module (`ingest` → `extraction` → `classify` → `confirm` → `rule_engine` ∥ `clause_analysis` → `aggregate` → `explain` → `output_guard`); `clause_analysis` chạy nền song song với bước xác nhận; thêm kiểm tra lần cuối cho lời giải thích.
- §5.2, §5.3: bỏ nắn phối cảnh khỏi MVP; giải nghiệm IRR bằng bisection trên `Decimal`; kho tri thức MVP dùng file + lọc metadata thay cho pgvector/FAISS.
- §6.1: `rules.yaml` thêm `id`, `source_chunk_id`, cờ `verified`; tách `legal_rate` / `economic_rate`; thêm vùng xám; ghi chú các quy tắc cần xác minh.
- §6.2: thêm `chunk_id`; mô tả cách truy xuất trong MVP.
- §7: tách `LoanInfo` thành `ExtractionResult` + `ConfirmedLoanInfo` (+ `Classification`); bổ sung `status`, `money_items`, `missing`, `unaccounted_amounts`; `Finding` thêm `id`, `source`, `rule_id`, `legal_basis` theo `chunk_id`.
- §7.4: ví dụ tính toán tách hai đại lượng lãi suất.
- §8, §10: cập nhật NFR-1/2/3 và bổ sung rủi ro tương ứng.

**v1 (25/11/2026)**: bản mô tả bài toán ban đầu.
