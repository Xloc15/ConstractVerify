# ConstractVerify: Trợ lý AI quét và phân tích hợp đồng vay

> **Mô tả bài toán và yêu cầu (requirement)**. Bản dùng cho cuộc thi AI trong Fintech, chủ đề *"Imagine the Future Workspace (Human Centered. AI Powered)"*
> Chủ đề dự thi: **Chống lừa đảo** (chính), **Trợ lý AI** (phụ)
> Phiên bản: **v2**, 25/11/2026 (cập nhật theo kiến trúc module, xem "Lịch sử thay đổi" cuối file), thời gian thực hiện MVP (sản phẩm tối thiểu): **1 tuần**
> Tài liệu chi tiết kiến trúc và cấu trúc repo: `ConstractVerify_Kien_truc_va_cau_truc_repo.md`

---

## 1. Tổng quan

**ConstractVerify** là trợ lý AI cho người chuẩn bị ký hợp đồng vay. Người dùng **chụp ảnh hợp đồng**. Hệ thống làm 4 việc:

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
- **Đầu vào:** ảnh chụp (1 đến nhiều trang) hoặc PDF; có thể chứa chữ viết tay.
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
[Ảnh / PDF hợp đồng] + loại bên cho vay người dùng chọn
      │
      ▼
0. ingest (CODE) ─────────── kiểm tra mờ/lóa, giới hạn trang, PDF → ảnh, sắp xếp trang
      │
      ▼
1. extraction (LLM #1) ───── Vision LLM đọc ảnh (kể cả chữ viết tay) → ExtractionResult:
      │                       trường thông tin + trạng thái, mọi khoản tiền (kể cả ngụy trang),
      │                       điều khoản có id/trang, danh sách mục thiếu
      │
      ├────(chạy nền ngay)────────────────────────────────┐
      ▼                                                   │
2. classify (CODE) ──────── loại hợp đồng + loại bên cho vay → chọn bộ quy tắc
      │                      ngoài phạm vi ──► dừng sớm, trả ❓
      ▼                                                   │
3. confirm ─────────────── 👤 người dùng xác nhận/sửa số liệu → ConfirmedLoanInfo
      │                                                   │
      ▼                                                   ▼
4a. rule_engine (CODE) ──── dòng tiền,          4b. clause_analysis (LLM #2 + RAG) ──
      lãi suất thực, so ngưỡng,                   phân loại điều khoản theo danh mục bẫy,
      kiểm tra nội dung bắt buộc                  đối chiếu đoạn luật đã lọc
      │                                                   │
      └────────────────────► 5. aggregate (CODE) ◄────────┘
                                gộp trùng, xử lý xung đột (số của 4a thắng),
                                kiểm chứng từng phát hiện, kết luận tổng
                                      │
                                      ▼
                             6. explain ─────── lời giải thích + trích dẫn
                                (template theo mã bẫy; LLM #3 tùy chọn để viết câu tổng)
                                      │
                                      ▼
                             7. output_guard (CODE) ── kiểm tra lời văn lần cuối
                                (số khớp, trích dẫn có trong kho, giữ từ phủ định)
                                      │
                                      ▼
                             Báo cáo cho người dùng (+ chuyển ca ❌/❓ cho tư vấn viên)
```

Ghi chú về luồng:
- **4b chạy nền ngay sau bước 1**, song song với lúc người dùng xác nhận, vì phân tích điều khoản chỉ cần văn bản điều khoản. Đây là cách chính để đạt NFR-1.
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
| Rule engine (code) | Tính dòng tiền, lãi suất thực, so ngưỡng, kiểm tra nội dung bắt buộc, **quyết định khoản nào là chi phí vay** | Diễn giải các tình huống mơ hồ |
| Code tính toán (`Decimal`) | Lãi suất, lịch trả, phí, mô phỏng kịch bản | Đoán dữ liệu bị thiếu |
| Code kiểm chứng (aggregate, output_guard) | Kiểm mã bẫy, đoạn trích, từ phủ định, con số, trích dẫn | Tạo phát hiện mới hoặc đổi con số |

> **Nguyên tắc:** cái gì đo đếm được thì làm bằng code (deterministic, tức chạy lại luôn ra cùng kết quả). Cái gì cần hiểu ngữ cảnh mới giao cho LLM.

### 5.3 Công nghệ gợi ý

| Thành phần | Lựa chọn |
|---|---|
| Frontend | Web mobile-first (ưu tiên giao diện điện thoại), dùng camera trình duyệt |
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
  grey_zone_pp: 5                # vùng xám ±5 điểm % quanh ngưỡng 20% và 100% (nhóm chốt)
  rules:
    - id: R-RATE-CAP
      max_annual_rate: 0.20      # Đ.468 k1: tối đa 20%/năm; phần vượt không có hiệu lực
      source_chunk_id: blds2015-d468-k1
      verified: false            # chuyển true khi đã tra nguồn chính thức
      verified_by: null
      verified_date: null
    - id: R-CRIMINAL-MULT
      criminal_threshold_multiplier: 5   # Đ.201 BLHS: gấp ≥5 lần mức tối đa (≈100%/năm), kèm điều kiện thu lợi bất chính
      source_chunk_id: blhs2015-d201
      verified: false
    - id: R-LATE-INTEREST
      late_interest_max_annual_rate: 0.20  # CẦN XÁC MINH: cơ chế lãi chậm trả (Đ.466 kết hợp Đ.357/468) có thể không phải một trần 20% đơn giản
      source_chunk_id: blds2015-d466
      verified: false
    - id: R-DEFAULT-RATE
      default_rate_if_unspecified: 0.10    # 50% mức trần; CHỈ áp dụng khi có tranh chấp và có thỏa thuận trả lãi nhưng không ghi rõ mức. KHÔNG dùng làm lãi mặc định để tính
      source_chunk_id: blds2015-d468-k2
      verified: false
    - id: R-REQUIRED-FIELDS
      required_fields: [lender, borrower, principal, interest_rate, term, repayment_method, signatures]
      verified: false

credit_institution:              # Ngoài phạm vi MVP → dừng sớm ở bước classify
  apply_civil_cap: false
  note: "Áp dụng luật chuyên ngành (Luật các TCTD và văn bản hướng dẫn)"
```

**Quy tắc dùng cờ `verified`:** rule engine **chỉ được phát ⚖️ (rủi ro pháp lý) từ quy tắc `verified: true`**. Quy tắc chưa xác minh chỉ được phát ⚠️ kèm câu hỏi cần làm rõ.

**Hai đại lượng lãi suất** (tính trong module `rule_engine`):

| Đại lượng | Dùng để | Cách tính |
|---|---|---|
| `legal_rate` | **So ngưỡng** 20% và 100% | Đề xuất: lãi đơn/năm tính trên **tiền thực nhận**, coi mọi khoản bên vay trả cho bên cho vay ngoài gốc (phí, khấu trừ, tiền giữ chỗ không hoàn lại…) là lãi. **Nhóm phải chốt công thức và đối chiếu với Nghị quyết 01/2021/NQ-HĐTP trước khi code** |
| `economic_rate` | **Giải thích** chi phí thực cho người dùng | IRR theo ngày thực (XIRR), báo cả danh nghĩa/năm và hiệu dụng/năm |

Lý do tách: cùng một hợp đồng ví dụ, các quy ước tính khác nhau cho kết quả từ ~91% đến ~114%/năm, nằm ngang qua ngưỡng 100%. Kết luận không được phụ thuộc vào việc chọn công thức nào lúc code.

Ngưỡng phân loại (so trên `legal_rate`):

| `legal_rate` (danh nghĩa/năm) | Kết luận |
|---|---|
| ≤ 20% | ✅ Trong giới hạn |
| > 20% và < 100% | ⚠️ Phần vượt không có hiệu lực, có thể bị xử phạt hành chính |
| ≥ 100% | ❌ Dấu hiệu cho vay lãi nặng (cần thêm điều kiện về số tiền thu lợi bất chính để cấu thành tội) |
| Nằm trong vùng xám (±`grey_zone_pp` quanh 20% hoặc 100%) | Trả kết luận ở mức **nhẹ hơn** kèm ghi chú "sát ngưỡng, cần tư vấn viên"; không bao giờ ra ❌ chắc chắn |

### 6.2 Kho văn bản pháp luật (dùng cho RAG)

| Văn bản | Phần dùng |
|---|---|
| Bộ luật Dân sự 2015 | Điều 463–471 (hợp đồng vay tài sản, lãi suất, nghĩa vụ trả nợ, trả trước hạn) |
| Bộ luật Hình sự 2015 (sửa đổi 2017) | Điều 201 (tội cho vay lãi nặng trong giao dịch dân sự) |
| Nghị quyết 01/2021/NQ-HĐTP | Hướng dẫn áp dụng Điều 201, cách tính thu lợi bất chính |
| Nghị định 144/2021/NĐ-CP | Xử phạt hành chính hành vi cho vay vượt lãi suất |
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

> **Thay đổi so với v1:** `LoanInfo` được tách thành **hai** object theo giai đoạn của dữ liệu: `ExtractionResult` (chưa tin được, do LLM đọc ra) và `ConfirmedLoanInfo` (đã được người dùng xác nhận, dùng để tính). `contract_type` chuyển sang object riêng `Classification` do module `classify` tạo. Schema đầy đủ và enum xem tài liệu kiến trúc, mục 2.1.

| Object | Tạo bởi | Dùng bởi | Đặc điểm |
|---|---|---|---|
| `ExtractionResult` | 1. extraction | classify, màn Xác nhận, clause_analysis | Mỗi trường có `status`, `confidence`, `evidence`; có danh sách `missing`, `inconsistencies`, `unaccounted_amounts` |
| `Classification` | 2. classify | mọi bước sau | `contract_type`, `scope`, `rule_set`, lý do |
| `ConfirmedLoanInfo` | 3. confirm | rule_engine và các bước sau | Bất biến, có `version` + `hash`; giá trị gọn, mỗi trường có `source` |

`rule_engine` **chỉ nhận** `ConfirmedLoanInfo`, nên không thể tính lãi trên dữ liệu người dùng chưa duyệt.

### 7.1 `ExtractionResult` (kết quả trích xuất, rút gọn)

```json
{
  "document": { "is_loan_contract": { "value": true, "confidence": 0.95, "reason": "..." } },
  "parties": {
    "lender":   { "name": { "value": "Nguyễn Văn A", "status": "found", "confidence": 0.93, "evidence": { "page": 1, "clause_id": "c1" } },
                  "kind_hint": { "value": "individual", "status": "found", "confidence": 0.7 } },
    "borrower": { "name": { "value": "Trần Thị B", "status": "found", "confidence": 0.95 } }
  },
  "fields": {
    "principal_stated":   { "value": 10000000, "raw_text": "10.000.000đ", "status": "found", "confidence": 0.98, "evidence": { "page": 1, "clause_id": "c2" } },
    "principal_in_words": { "value": "Mười triệu đồng", "status": "found", "confidence": 0.9 },
    "amount_received":    { "value": null, "status": "not_stated" },
    "disbursement_date":  { "value": null, "status": "not_stated" },
    "term":               { "value": { "count": 3, "unit": "month" }, "status": "found" },
    "interest":           { "value": { "rate": 0.01, "period": "month", "method": "simple", "base": "principal_stated" }, "status": "found" },
    "repayment":          { "value": { "schedule": null, "schedule_rule": { "frequency": "month", "count": 3, "principal_at": "end" } }, "status": "ambiguous" },
    "late_penalty":       { "value": { "rate": 0.05, "period": "day", "base": "outstanding" }, "raw_text": "...", "status": "found" },
    "prepayment":         { "value": null, "status": "not_stated" },
    "signatures":         { "value": { "lender": true, "borrower": false }, "status": "found" }
  },
  "money_items": [
    { "id": "m1", "label_in_contract": "phí hồ sơ", "amount": 2000000,
      "payer": "borrower", "payee": "lender", "timing": "at_disbursement",
      "deducted_from_disbursement": true, "refundable": false,
      "nature": "disguised_interest", "nature_reason": "...", "confidence": 0.85,
      "evidence": { "page": 1, "clause_id": "c3" } }
  ],
  "clauses": [ { "id": "c3", "page": 1, "heading": "Điều 3. Lãi suất và phí", "text": "..." } ],
  "missing": [ { "field": "amount_received", "reason": "not_stated", "impact": "..." } ],
  "inconsistencies": [ { "type": "stated_vs_received", "fields": ["principal_stated", "money_items.m1"], "detail": "..." } ],
  "unaccounted_amounts": [ { "raw_text": "500.000đ", "page": 2, "clause_id": "c7", "context": "..." } ],
  "contract_type_signals": { "lender_has_tax_code": false, "license_mentioned": false, "keywords": ["vay tiền"] }
}
```

Ba nguyên tắc thiết kế:
1. **Mỗi trường có `status`:** `found` · `not_stated` (hợp đồng không ghi) · `unreadable` (ảnh không đọc được) · `ambiguous` (ghi nhưng mơ hồ). Phân biệt "không ghi" với "không đọc được" vì hai trường hợp dẫn tới hành động khác nhau (cảnh báo điều khoản thiếu / yêu cầu chụp lại).
2. **Mọi khoản tiền vào chung `money_items`**, tách *tên trên giấy* (`label_in_contract`) khỏi *bản chất kinh tế* (`nature`), nên khoản tiền mang tên lạ không bị rơi mất. `nature`: `principal` · `interest` · `disguised_interest` · `penalty` · `collateral_deposit` · `third_party_fee` · `unknown`.
3. **Lưới an toàn bằng code:** quét toàn bộ văn bản điều khoản tìm cụm có dạng số tiền; cụm nào không khớp một trường hoặc `money_items` thì đưa vào `unaccounted_amounts` để người dùng xác nhận.

> `nature` do LLM **gợi ý** để giải thích và để người dùng xác nhận. Khoản nào **được tính vào lãi thực** do `rule_engine` quyết định bằng quy tắc cố định: mọi khoản bên vay trả cho bên cho vay, không hoàn lại, ngoài tiền gốc đều là chi phí vay.

### 7.2 `ConfirmedLoanInfo` (dữ liệu đã xác nhận, dùng để tính)

```json
{
  "version": 2, "hash": "sha256:...",
  "contract_type": "civil_loan",
  "principal_stated":  { "value": 10000000, "source": "extracted" },
  "amount_received":   { "value": 8000000,  "source": "user_edited" },
  "disbursement_date": { "value": "2026-11-25", "source": "user_edited" },
  "repayment_schedule": [ { "due": "2026-12-25", "amount": 100000 }, { "due": "2027-01-25", "amount": 100000 }, { "due": "2027-02-25", "amount": 10100000 } ],
  "money_items": [ { "id": "m1", "amount": 2000000, "counts_as_cost": true, "source": "extracted" } ],
  "late_penalty": { "rate": 0.05, "period": "day", "base": "outstanding", "source": "extracted" },
  "unresolved_missing": ["prepayment"]
}
```

- `source`: `extracted` (LLM đọc, người dùng giữ nguyên) · `user_edited` (người dùng sửa) · `derived` (code suy ra, ví dụ `thực nhận = ghi giấy − Σ khấu trừ`; bắt buộc người dùng bấm xác nhận).
- Màn xác nhận chỉ hỏi **6–8 trường then chốt**: loại bên cho vay, gốc ghi giấy, tiền thực nhận, ngày nhận tiền, lịch/quy tắc trả, lãi ghi trên giấy, lãi phạt, các khoản tiền chưa rõ bản chất.
- Mỗi lần sửa tạo version mới; báo cáo chỉ hiển thị khi `Report.input_hash` khớp version hiện tại.

### 7.3 `Finding` (mỗi phát hiện)

| Trường | Nội dung |
|---|---|
| `id` | Mã phát hiện |
| `source` | `rule_engine` / `clause_analysis` (cả hai nếu đã gộp trùng) |
| `location` | Trang, `clause_id`, vùng tô sáng trên ảnh |
| `type` | `legal_risk` / `unfavorable` / `fraud_signal` / `insufficient_basis` |
| `trap_code` | Mã trong danh mục bẫy (T01–T14) |
| `rule_id` | Mã quy tắc trong `rules.yaml` (với phát hiện từ `rule_engine`) |
| `original_text` | Trích đoạn ngắn, giữ nguyên số liệu và các từ phủ định; phải là chuỗi con của văn bản điều khoản |
| `explanation` | Giải thích bằng ngôn ngữ dễ hiểu và tác động tới người vay (do module `explain` điền) |
| `calculation` | Công thức, đầu vào, giả định (nếu có), lấy từ `CalculationResult` |
| `legal_basis` | Danh sách `chunk_id` (**chỉ lấy từ kho**); nhãn hiển thị (văn bản, điều, khoản, URL) do code dựng |
| `confidence` | Mức chắc chắn của OCR, trích xuất và kết luận |
| `action` | Câu hỏi cần làm rõ / không ký / gửi tư vấn viên |

Phát hiện không qua kiểm chứng ở bước `aggregate` bị **hạ xuống** `insufficient_basis`, không bị xóa.

### 7.4 Ví dụ một phát hiện

| Trường | Giá trị |
|---|---|
| Vị trí | Trang 1, Điều 3 |
| Loại | 🚨 Dấu hiệu tín dụng đen · T01 + T03 |
| Nội dung gốc | "Bên B thanh toán phí hồ sơ 2.000.000đ khi nhận tiền… Bên B xác nhận đã nhận đủ 10.000.000đ" |
| Giải thích | Bạn thực nhận 8 triệu nhưng phải trả 10,3 triệu sau 3 tháng. "Phí hồ sơ" thực chất là tiền lãi trả trước. |
| Tính toán | `legal_rate` (dùng so ngưỡng; giả sử nhóm chốt lãi đơn trên tiền thực nhận, tính theo ngày): tổng chi phí 2,3 triệu / 8 triệu thực nhận trong 92 ngày ≈ **114%/năm**, gấp ~5,7 lần mức tối đa 20%/năm. `economic_rate` (để giải thích): IRR ≈ 8,88%/tháng → ≈ 106,6%/năm danh nghĩa |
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

**v2 (25/11/2026)**, cập nhật theo kiến trúc module:
- §3.3: thêm dừng sớm khi ngoài phạm vi; phân loại bằng bảng quyết định trong code.
- §5.1: thay luồng 10 bước bằng 9 module (`ingest` → `extraction` → `classify` → `confirm` → `rule_engine` ∥ `clause_analysis` → `aggregate` → `explain` → `output_guard`); `clause_analysis` chạy nền ngay sau trích xuất; thêm kiểm tra lần cuối cho lời giải thích.
- §5.2, §5.3: bỏ nắn phối cảnh khỏi MVP; giải nghiệm IRR bằng bisection trên `Decimal`; kho tri thức MVP dùng file + lọc metadata thay cho pgvector/FAISS.
- §6.1: `rules.yaml` thêm `id`, `source_chunk_id`, cờ `verified`; tách `legal_rate` / `economic_rate`; thêm vùng xám; ghi chú các quy tắc cần xác minh.
- §6.2: thêm `chunk_id`; mô tả cách truy xuất trong MVP.
- §7: tách `LoanInfo` thành `ExtractionResult` + `ConfirmedLoanInfo` (+ `Classification`); bổ sung `status`, `money_items`, `missing`, `unaccounted_amounts`; `Finding` thêm `id`, `source`, `rule_id`, `legal_basis` theo `chunk_id`.
- §7.4: ví dụ tính toán tách hai đại lượng lãi suất.
- §8, §10: cập nhật NFR-1/2/3 và bổ sung rủi ro tương ứng.

**v1 (25/11/2026)**: bản mô tả bài toán ban đầu.
