# ConstractVerify: Trợ lý AI quét và phân tích hợp đồng vay

> **Cập nhật quy trình MVP ngày 25/11/2026:** Người dùng đã chốt [kế hoạch tối ưu Scan → 1 → 2 → 3 → 4](Ke_hoach_trien_khai_Scan_1_2_3_4.md) dựa trên [bản đánh giá](Danh_gia_toi_uu_quy_trinh.md). Các lựa chọn triển khai mới gồm xây luồng trọn sớm, ánh xạ mã bẫy sang căn cứ thay vector search, hai lượt LLM, ba màn hình và Decimal bisection. Tham chiếu kế hoạch cho phạm vi MVP chi tiết; các công thức/quy tắc pháp lý chưa xác minh vẫn phải kiểm chứng trước khi sử dụng. Nội dung yêu cầu gốc bên dưới được giữ để đối chiếu.

> **Mô tả bài toán và yêu cầu (requirement)**. Bản dùng cho cuộc thi AI trong Fintech, chủ đề *"Imagine the Future Workspace (Human Centered. AI Powered)"*
> Chủ đề dự thi: **Chống lừa đảo** (chính), **Trợ lý AI** (phụ)
> Phiên bản: 25/11/2026, thời gian thực hiện MVP (sản phẩm tối thiểu): **1 tuần**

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
- Nếu hai nguồn mâu thuẫn, trả kết quả "cần xác minh".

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

### 5.1 Luồng xử lý

```
[Ảnh / PDF hợp đồng]
      │
      ▼
① Tiếp nhận + Computer Vision ── nắn phẳng, kiểm tra mờ/lóa, sắp xếp trang
      │
      ▼
② OCR + Bố cục ──────────────── Vision LLM (đọc được chữ viết tay) → văn bản có số trang + vị trí
      │
      ▼
③ Trích xuất (LLM) ──────────── JSON: các bên, gốc ghi trên giấy, tiền thực nhận, phí, lịch trả, điều khoản
      │
      ▼
④ 👤 Người dùng xác nhận các số liệu quan trọng
      │
      ▼
⑤ Phân loại hợp đồng ─────────── chọn bộ quy tắc và kho luật phù hợp
      │
      ▼
⑥ Chuẩn hóa dòng tiền + tính IRR (CODE) ── lãi suất thực
      │
      ├──► ⑦ Rule engine (CODE) ──── so với ngưỡng, kiểm tra nội dung bắt buộc
      │
      └──► ⑧ RAG + LLM ──────────── phân loại điều khoản theo danh mục bẫy, giải thích, trích dẫn
                │
                ▼
⑨ Validator (bộ kiểm chứng) ──── trích dẫn có thật trong kho? vị trí đúng? số khớp?
      │
      ▼
⑩ Báo cáo cho người dùng (+ chuyển các ca ❓ cho tư vấn viên)
```

### 5.2 Phân vai công nghệ

| Công nghệ | Việc phù hợp | **Không** giao cho nó |
|---|---|---|
| Computer Vision (OpenCV) | Phát hiện trang, nắn phối cảnh, đánh giá chất lượng ảnh | Kết luận gì về nội dung |
| Vision LLM / OCR | Đọc chữ (kể cả viết tay), bảng, bố cục | Tính toán, kết luận pháp lý |
| LLM | Trích xuất trường thông tin, nhận diện bản chất khoản tiền, phân loại điều khoản, viết giải thích | **Tự tính tiền**, **tự nhớ luật** |
| RAG | Cung cấp đoạn luật liên quan làm căn cứ | Bảo đảm kết luận đúng chỉ vì tìm được văn bản có nghĩa gần |
| Rule engine (code) | So ngưỡng, kiểm tra nội dung bắt buộc | Diễn giải các tình huống mơ hồ |
| Code tính toán (`Decimal`) | IRR, lịch trả, phí, mô phỏng kịch bản | Đoán dữ liệu bị thiếu |

> **Nguyên tắc:** cái gì đo đếm được thì làm bằng code (deterministic, tức chạy lại luôn ra cùng kết quả). Cái gì cần hiểu ngữ cảnh mới giao cho LLM.

### 5.3 Công nghệ gợi ý

| Thành phần | Lựa chọn |
|---|---|
| Frontend | Web mobile-first (ưu tiên giao diện điện thoại), dùng camera trình duyệt |
| Backend | FastAPI (Python), Pydantic (kiểm tra cấu trúc dữ liệu) |
| CV / OCR | OpenCV, Vision LLM API (dự phòng: PaddleOCR) |
| Tính toán | Python `Decimal`, `scipy.optimize.brentq` (giải nghiệm IRR) |
| Kho tri thức | PostgreSQL + pgvector (hoặc FAISS cho MVP) |
| LLM | LLM API, structured output (đầu ra theo schema JSON) |

---

## 6. Bộ tri thức

### 6.1 Quy tắc cứng: `rules.yaml` (dùng trong code)

```yaml
civil_loan:                      # Vay dân sự (BLDS 2015)
  max_annual_rate: 0.20          # Đ.468 k1: tối đa 20%/năm; phần vượt không có hiệu lực
  criminal_threshold_multiplier: 5   # Đ.201 BLHS: gấp ≥5 lần mức tối đa (≈100%/năm), kèm điều kiện thu lợi bất chính
  late_interest_max_annual_rate: 0.20  # Lãi chậm trả không vượt mức tại Đ.468 k1
  default_rate_if_unspecified: 0.10    # 50% mức trần khi có tranh chấp mà không thỏa thuận rõ
  required_fields: [lender, borrower, principal, interest_rate, term, repayment_method, signatures]

credit_institution:              # Ngoài phạm vi MVP
  apply_civil_cap: false
  note: "Áp dụng luật chuyên ngành (Luật các TCTD và văn bản hướng dẫn)"
```

Ngưỡng phân loại:

| Lãi suất thực (danh nghĩa/năm) | Kết luận |
|---|---|
| ≤ 20% | ✅ Trong giới hạn |
| > 20% và < 100% | ⚠️ Phần vượt không có hiệu lực, có thể bị xử phạt hành chính |
| ≥ 100% | ❌ Dấu hiệu cho vay lãi nặng (cần thêm điều kiện về số tiền thu lợi bất chính để cấu thành tội) |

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

**Lọc metadata theo loại hợp đồng trước, rồi mới tìm kiếm vector.** Một đoạn luật có nghĩa gần với điều khoản hợp đồng chưa chắc đã là căn cứ áp dụng được.

> ⚠️ Toàn bộ kho phải được **tra lại hiệu lực tại thời điểm nộp bài**, lấy từ nguồn chính thức (vbpl.vn, Cổng TTĐT Chính phủ), và nếu được thì nhờ giảng viên hoặc người có chuyên môn luật duyệt.

### 6.3 Danh mục điều khoản bẫy (Trap Taxonomy)
- Có file riêng cho mục này (TrapCheck.md)
---

## 7. Cấu trúc dữ liệu

### 7.1 `LoanInfo` (kết quả trích xuất)

```json
{
  "contract_type": "civil_loan | pawn | app_lender | credit_institution | unknown",
  "parties": { "lender": "...", "borrower": "..." },
  "principal_stated": 10000000,
  "principal_stated_in_words": "Mười triệu đồng",
  "amount_received": 8000000,
  "deductions": [{ "name": "phí hồ sơ", "amount": 2000000, "nature": "disguised_interest" }],
  "interest": { "stated_rate": 0.01, "period": "month", "method": "simple" },
  "schedule": [{ "due": "2026-12-25", "amount": 100000 }],
  "late_penalty": { "text": "...", "rate": 0.05, "period": "day", "base": "outstanding" },
  "prepayment": { "text": "...", "fee": null },
  "clauses": [{ "id": "c6.2", "page": 2, "bbox": [0,0,0,0], "text": "..." }],
  "confidence": { "principal_stated": 0.98, "amount_received": 0.85 }
}
```

### 7.2 `Finding` (mỗi phát hiện)

| Trường | Nội dung |
|---|---|
| `location` | Trang, điều khoản, vùng tô sáng trên ảnh |
| `type` | `legal_risk` / `unfavorable` / `fraud_signal` / `insufficient_basis` |
| `trap_code` | Mã trong danh mục bẫy (T01–T14) |
| `original_text` | Trích đoạn ngắn, giữ nguyên số liệu và các từ phủ định |
| `explanation` | Giải thích bằng ngôn ngữ dễ hiểu và tác động tới người vay |
| `calculation` | Công thức, đầu vào, giả định (nếu có) |
| `legal_basis` | Văn bản, điều, khoản (**chỉ lấy từ kho**) |
| `confidence` | Mức chắc chắn của OCR, trích xuất và kết luận |
| `action` | Câu hỏi cần làm rõ / không ký / gửi tư vấn viên |

### 7.3 Ví dụ một phát hiện

| Trường | Giá trị |
|---|---|
| Vị trí | Trang 1, Điều 3 |
| Loại | 🚨 Dấu hiệu tín dụng đen · T01 + T03 |
| Nội dung gốc | "Bên B thanh toán phí hồ sơ 2.000.000đ khi nhận tiền… Bên B xác nhận đã nhận đủ 10.000.000đ" |
| Giải thích | Bạn thực nhận 8 triệu nhưng phải trả 10,3 triệu sau 3 tháng. "Phí hồ sơ" thực chất là tiền lãi trả trước. |
| Tính toán | IRR ≈ 8,88%/tháng → ≈ 106,6%/năm, gấp ~5,3 lần mức tối đa 20%/năm |
| Căn cứ | BLDS 2015 Điều 468 khoản 1; BLHS Điều 201; Nghị quyết 01/2021/NQ-HĐTP |
| Hành động | Không nên ký. Nếu buộc phải vay, yêu cầu ghi đúng số tiền thực nhận vào hợp đồng; liên hệ tư vấn viên. |

---

## 8. Yêu cầu phi chức năng (Non-functional Requirements)
- Các ràng buộc cho các chức năng
| Mã | Yêu cầu |
|---|---|
| NFR-1 Tốc độ | Có kết quả trong ≤ 30 giây cho hợp đồng 1–3 trang (không tính thời gian người dùng xác nhận) |
| NFR-2 Grounding (có căn cứ) | 100% trích dẫn pháp luật phải tồn tại trong kho; validator chặn mọi trích dẫn ngoài kho |
| NFR-3 Tính toán | Sai số 0 trên bộ test có đáp án xác định; dùng `Decimal` |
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
| Áp sai bộ luật | Báo oan hợp đồng hợp pháp | Phân loại hợp đồng trước; lọc metadata trước khi truy xuất |
| LLM bịa điều luật hoặc suy diễn quá mức | Mất uy tín, gây hại cho người dùng | RAG trên kho đã duyệt; validator; trạng thái "chưa đủ căn cứ" |
| LLM tính sai | Kết luận sai | LLM chỉ trích xuất, mọi phép tính làm bằng code |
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
