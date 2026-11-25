# Đánh giá và tối ưu kế hoạch triển khai ConstractVerify (Scan → 1 → 2 → 3 → 4)

- Ngày: 25/11/2026
- Đầu vào: `Ke_hoach_trien_khai_Scan_1_2_3_4.md`, `ConstractVerify_Rule.md`
- Định dạng theo mục 11 của kế hoạch: **vấn đề → ảnh hưởng → giai đoạn/file → đề xuất → cách kiểm chứng**
- Mức độ: 🔴 **Bắt buộc sửa** trước khi code · 🟡 **Nên sửa** cho MVP · 🟢 **Để sau MVP**

---

## 0. Kết luận nhanh

Kế hoạch đúng về nguyên tắc: code tính toán, LLM diễn giải, phân loại hợp đồng trước, phân biệt "thiếu dữ liệu" với "không phát hiện". Nhưng có **3 vấn đề lớn**:

1. **Chưa chốt đại lượng pháp lý.** Cùng một hợp đồng ví dụ, các quy ước tính khác nhau cho kết quả từ **91% đến 114%/năm**. Khoảng này nằm ngang qua ngưỡng 100%, nên kết luận có thể đổi từ ⚠️ sang ❌ chỉ vì đổi công thức (mục 1).
2. **Khối lượng quá lớn cho 1 tuần.** Có khoảng 45 file, FAISS + embedding, nắn phối cảnh, quản lý phiên bản và vô hiệu hóa phụ thuộc, 4 màn hình và Playwright. Kế hoạch lại xây theo **chiều ngang** (làm xong từng tầng mới sang tầng sau), nên đến ngày 5–6 mới có một luồng chạy được.
3. **Có tới 3 lần gọi LLM tuần tự**, trong đó có Vision với nhiều trang. Như vậy rất khó đạt ≤30 giây, và còn sinh thêm khối lượng cho validator (bộ kiểm chứng).

Hướng tối ưu: **xây theo lát dọc (vertical slice)**, tức một hợp đồng chạy trọn luồng với LLM giả lập ngay từ ngày 2. Thay RAG vector bằng **ánh xạ tất định mã bẫy → điều luật**. Rút xuống **2 lần gọi LLM**, trong đó lần thứ hai chạy nền trong lúc người dùng xác nhận số liệu.

---

## 1. Vấn đề bắt buộc sửa (🔴)

### 1.1. Đại lượng pháp lý chưa được định nghĩa, và nó quyết định kết luận

**Vấn đề.** Mục 6.3 của kế hoạch nhận ra điểm này nhưng để mở. Thực tế đây là **blocker** (điểm chặn) của Việc 2 và 3a. Chạy thử với ví dụ ở mục 7.3 của rule (nhận 8 triệu, trả 100k + 100k + 10,1 triệu theo tháng, giải ngân 25/11/2026):

| Quy ước | Kết quả/năm | Kết luận theo bảng 6.1 |
|---|---|---|
| Lãi đơn trên gốc **ghi trên giấy** (10 triệu) | 91,3% | ⚠️ |
| IRR theo **ngày** × 365 (đúng như công thức mục 6.3 của kế hoạch) | 101,5% | ❌ (sát ngưỡng) |
| IRR theo **tháng** × 12 (cách rule dùng ở ví dụ 7.3) | 106,6% | ❌ |
| Lãi đơn trên tiền **thực nhận** | 114,1% | ❌ |
| Hiệu dụng năm (XIRR Excel) | 175–178% | (không dùng để so ngưỡng) |

Như vậy kế hoạch (×365 theo ngày) và rule (×12 theo tháng) **đang lệch nhau ngay trên ví dụ mẫu**. Trường hợp sát ngưỡng là đúng loại ca mà ban giám khảo hay hỏi.

**Ảnh hưởng.** Báo oan, hoặc bỏ sót ca ❌ (vi phạm NFR-6). Không có đáp án chuẩn cho bộ test, nên mục tiêu "sai số 0" không có nghĩa.

**Đề xuất.** Tách hai đại lượng trong `CalculationResult`:
- `economic_rate`: chi phí kinh tế. Dùng XIRR (IRR có ngày), báo cả danh nghĩa và hiệu dụng. Chỉ dùng để **giải thích** cho người dùng.
- `legal_rate`: đại lượng **duy nhất** dùng so ngưỡng 20% và 100%. Đề xuất mặc định là **lãi đơn/năm tính trên tiền thực nhận**, coi mọi khoản khấu trừ và phí là lãi. Cách này sát nhất với thông điệp "nhìn dòng tiền thật" và dễ giải thích cho giám khảo. Tuy nhiên đây là quyết định pháp lý: **phải đối chiếu với cách tính lãi trong Nghị quyết 01/2021/NQ-HĐTP** trước khi khóa.
- Thêm **vùng xám (margin band)**. Nếu `legal_rate` nằm trong khoảng ±5 điểm % quanh ngưỡng 20% hoặc 100%, hoặc nếu các quy ước cho kết luận khác nhau, thì trả kết luận ở mức nhẹ hơn và ghi rõ "sát ngưỡng, cần tư vấn viên". Không tuyên bố ❌ chắc chắn trong vùng này.

**File:** `interest.py`, `schemas.py` (CalculationResult), `rules.yaml` (trường `metric: legal_rate`).
**Kiểm chứng:** fixture có ca sát ngưỡng (98%, 101%, 19%, 21%). Kiểm tra `legal_rate` khớp đáp án tính tay, và ca nằm trong vùng xám không bao giờ ra ❌ chắc chắn.

### 1.2. `rules.yaml` có ngưỡng cần xác minh trước khi mã hóa

**Vấn đề.** Theo hiểu biết của mình (chưa tra lại):
- `late_interest_max_annual_rate: 0.20`: cơ chế lãi chậm trả trong BLDS (Điều 466 kết hợp Điều 357/468) dường như **không phải một trần 20% đơn giản**. Lãi trên nợ gốc quá hạn được tính theo tỷ lệ so với lãi trong hạn (150%), lãi trên tiền lãi chưa trả có mức riêng. Mã hóa sai chỗ này sẽ gây báo oan ở nhóm điều khoản trả chậm.
- Điều 201 BLHS ngoài điều kiện "gấp 5 lần" còn có ngưỡng **thu lợi bất chính** (số tiền). Code nên tính ước lượng con số này để hiển thị, nhưng **không kết luận** (rule đã yêu cầu như vậy).
- `default_rate_if_unspecified: 0.10` chỉ áp dụng **khi có tranh chấp** và có thỏa thuận trả lãi nhưng không ghi rõ mức. Nó không phải lãi mặc định để tính IRR khi hợp đồng thiếu lãi suất.

**Đề xuất.** Mỗi quy tắc trong `rules.yaml` có thêm `verified: false/true`, `source_chunk_id` và `verified_by/date`. Rule engine **chỉ được phát ⚖️ từ quy tắc `verified: true`**. Quy tắc chưa xác minh thì hạ xuống ⚠️ kèm câu hỏi cần làm rõ.
**Kiểm chứng:** test khẳng định mọi Finding loại `legal_risk` đều trỏ tới một quy tắc đã xác minh.

### 1.3. Bộ test 8 hợp đồng sạch không đo được mục tiêu ≤10%

**Vấn đề.** Chỉ cần 1/8 báo oan đã là 12,5%, vượt mục tiêu. Nghĩa là mục tiêu thực tế đang là 0/8, và mẫu quá nhỏ để kết luận gì.
**Đề xuất.** Tăng lên **10 hợp đồng sạch** (khi đó 1/10 vẫn đạt), hoặc đo báo oan ở **cấp Finding** (số Finding sai / tổng số điều khoản được kiểm tra trên hợp đồng sạch). Trên slide ghi rõ con số tuyệt đối.
**Kiểm chứng:** `evaluation/run.py` in cả hai cách đo.

### 1.4. Không có mốc "chạy trọn luồng" sớm

**Vấn đề.** Mốc ở mục 10 xếp nối tiếp. Nếu Việc 1 (Vision LLM) trễ thì Việc 2, 3, 4 không có đầu vào thật để tích hợp.
**Đề xuất.** **Ngày 1 chốt schema** (`LoanInfo`, `CashFlow`, `CalculationResult`, `Finding`, `Report`) và viết 5 file `LoanInfo` JSON viết tay làm fixture. Mọi nhóm làm song song trên fixture đó. **Cuối ngày 2** phải có luồng: upload → (extraction giả lập trả fixture) → tính → rule → báo cáo dạng template.
**Kiểm chứng:** test e2e (đầu-cuối) với LLM giả lập chạy xanh ở cuối ngày 2.

---

## 2. Tối ưu kiến trúc (🟡)

### 2.1. Thay vector RAG bằng ánh xạ tất định (bỏ FAISS và embedding khỏi MVP)

**Lý do.** Kho luật trong MVP chỉ khoảng 5 văn bản, cỡ **30–60 chunk** sau khi lọc theo phạm vi, đủ nhét toàn bộ vào context (ngữ cảnh) của LLM. Tìm kiếm vector ở quy mô này không thêm độ chính xác, mà lại thêm: lựa chọn model embedding, `build_index.py`, `retrieval.py`, test truy xuất, và rủi ro "nghĩa gần nhưng sai căn cứ" mà rule đã cảnh báo.

**Thiết kế thay thế.**
- `traps.json`: mỗi mã T01–T14 khai báo sẵn `legal_basis: [chunk_id...]`, `applies_to: [contract_type...]` và `rule_ids`.
- LLM **chỉ chọn mã bẫy + clause_id + đoạn trích**. **Căn cứ pháp lý do code gắn** từ bảng ánh xạ, LLM không tự viết điều luật.
- Kết quả là NFR-2 (100% trích dẫn có trong kho) **đúng theo cấu trúc** chứ không cần validator "bắt lỗi sau".
- Vẫn gọi đúng tên là RAG: truy xuất theo metadata (dữ liệu mô tả) và mã bẫy, sau đó sinh nội dung. Phần vector search đưa vào slide "Tầm nhìn", khi kho mở rộng sang luật chuyên ngành.

**Tiết kiệm:** bỏ `build_index.py`, `retrieval.py`, `test_retrieval.py` và phần chọn model embedding, khoảng 1–1,5 ngày công.

### 2.2. Rút xuống 2 lần gọi LLM, giấu độ trễ vào lúc người dùng xác nhận

| | Kế hoạch gốc | Đề xuất |
|---|---|---|
| LLM #1 | Vision: trích xuất | Vision: trích xuất **+ danh sách điều khoản có id/trang/câu gốc** |
| LLM #2 | Phân loại điều khoản (sau khi xác nhận) | Phân loại điều khoản **chạy nền ngay sau LLM #1**, song song với lúc người dùng xác nhận |
| LLM #3 | Viết giải thích | **Bỏ.** Giải thích lấy từ **template theo mã bẫy**, code điền số. LLM #2 trả thêm 1 câu diễn giải ngắn cho điều khoản cụ thể |

Phân loại điều khoản dựa trên **văn bản** điều khoản, không phụ thuộc số liệu đã xác nhận. Chỉ những quy tắc cần `legal_rate` mới phải chờ. Nếu người dùng sửa **văn bản điều khoản** (hiếm) thì chạy lại LLM #2. Nếu chỉ sửa số thì chỉ chạy lại phần code, mất chưa tới 100ms.

Thời gian người dùng chờ sau khi bấm "Xác nhận" gần như chỉ còn thời gian chạy code. NFR-1 (≤30 giây) khi đó chủ yếu phụ thuộc LLM #1. Validator cũng nhỏ lại vì phần lời tự do của LLM chỉ còn 1 câu mỗi Finding.

### 2.3. Đơn giản hóa phiên bản dữ liệu và vô hiệu hóa kết quả

**Vấn đề.** Theo dõi phụ thuộc giữa từng trường và từng kết quả là phức tạp không cần thiết.
**Đề xuất.** `ConfirmedLoanInfo` bất biến (immutable), có `version` và `hash`. Mỗi lần sửa tạo version mới, và **chạy lại toàn bộ Việc 2 + 3a + 4** (đều là code, rất rẻ). `Report.input_hash` phải trùng với version hiện tại thì mới hiển thị, nếu không thì giao diện hiện "đang tính lại". Kết quả LLM #2 được cache theo hash của danh sách điều khoản.
**Kiểm chứng:** test sửa `amount_received` thì báo cáo mới có `input_hash` mới, và báo cáo cũ không còn trả về được.

### 2.4. Tách `schemas.py` theo miền

`schemas.py` bị sửa ở cả 5 giai đoạn, nên khi nhiều người làm song song sẽ xung đột merge liên tục. Đề xuất tách thành `schemas/{session,loan,calc,finding,report}.py`, chốt ngày 1, sau đó chỉ **thêm trường**, không đổi nghĩa trường cũ.

### 2.5. Tính toán: đóng các lỗ của mục 6.3

- **Giải nghiệm bằng bisection trên `Decimal`** (chia đôi khoảng, khoảng 100 vòng) thay cho `brentq` vốn chạy trên float. Cách này tất định, không cần scipy, và sai số kiểm soát được (ví dụ dừng khi |NPV| < 1 đồng). Dùng `brentq` làm oracle (đáp án đối chứng) trong test.
- **Kiểm tra số lần đổi dấu** của dòng tiền. Nếu khác 1 thì trả `insufficient_basis` ("dòng tiền bất thường, cần tư vấn viên"). Với khoản vay thông thường (nhận trước, trả sau), quy tắc dấu Descartes bảo đảm nghiệm dương duy nhất, nên không cần lo đa nghiệm trong MVP.
- **Chống tính phí hai lần**: `amount_received` là **nguồn sự thật duy nhất** của dòng tiền vào. `deductions` chỉ dùng để **giải thích**, không bao giờ trở thành dòng tiền riêng. Nếu `amount_received` là null mà có `deductions`, thì tạm suy ra `received = stated − Σ deductions`, gắn cờ `derived` và **bắt buộc người dùng xác nhận**.
- **Lịch trả theo quy tắc** (góp ngày, trả tháng). Mở rộng một quy tắc mà hợp đồng có ghi (ví dụ "góp 400.000đ/ngày trong 30 ngày") **không phải tự bịa** dữ liệu. Thêm `schedule_rule {amount, frequency, count, start}` vào `LoanInfo`, code sinh lịch, người dùng xác nhận. Chỉ cấm tự thêm khoản trả khi không có căn cứ.
- **Ngày giải ngân**: hợp đồng thường chỉ ghi "3 tháng". Hỏi ngày nhận tiền ở màn xác nhận (mặc định hôm nay), từ đó suy ra lịch.
- **"Sai số 0"** nên đề xuất cho nhóm chốt (không tự sửa rule): tiền khớp chính xác đến đồng; lãi suất khớp sau khi làm tròn 2 chữ số thập phân của %; kết luận ✅/⚠️/❌ khớp 100%.

### 2.6. Phân loại hợp đồng: dừng sớm khi ngoài phạm vi

Nếu người dùng khai báo là tổ chức tín dụng/công ty tài chính, hoặc LLM #1 thấy dấu hiệu giấy phép/tên công ty tài chính, thì trả **báo cáo "ngoài phạm vi"** (❓ kèm lý do), và **không chạy** 3a. Trường hợp `unknown` hoặc hai nguồn mâu thuẫn: vẫn chạy phân loại điều khoản (⚠️ bất lợi), **chặn mọi ⚖️ dựa trên trần 20%**.

### 2.7. Việc 4 và validator, sau khi đã gọn

Validator còn đúng 5 kiểm tra, đều tất định:
1. `trap_code` có trong `traps.json` và `applies_to` chứa `contract_type`.
2. `clause_id` tồn tại, và `original_text` là chuỗi con của văn bản trích xuất (sau khi chuẩn hóa khoảng trắng/dấu).
3. **Từ phủ định** ("không", "chưa", "miễn") trong đoạn trích phải giữ nguyên so với bản gốc.
4. Mọi con số xuất hiện trong câu diễn giải của LLM phải thuộc tập số trong `CalculationResult` hoặc `LoanInfo`.
5. Finding `legal_risk` phải trỏ tới quy tắc `verified: true` (mục 1.2).

Không qua được kiểm tra nào thì hạ Finding đó xuống `insufficient_basis`, không xóa.

**Kết luận tổng** do code quyết định theo thứ tự ưu tiên: có lỗi nhánh hoặc thiếu `legal_rate` thì **không bao giờ ra ✅** (tối đa là ❓). Có ít nhất một 🚨 hoặc `legal_rate` ≥100% ngoài vùng xám thì ra ❌. Rồi đến ⚠️, cuối cùng mới là ✅.

---

## 3. Giản lược để vừa 1 tuần

| Hạng mục | Kế hoạch gốc | MVP đề xuất | Lý do |
|---|---|---|---|
| Nắn phối cảnh OpenCV | Có | 🟢 Bỏ. Chỉ kiểm tra **mờ** (Laplacian variance) + độ phân giải; lóa chỉ cảnh báo | Vision LLM đọc ảnh nghiêng tốt; nắn sai còn làm hỏng ảnh |
| PaddleOCR, bbox | Tùy chọn | 🟢 Bỏ. Bằng chứng = trang + câu gốc tô sáng trên **văn bản** | Kế hoạch đã ngả về hướng này |
| Sắp xếp trang | Kéo thả, xoay | Lên/xuống + xóa trang; xoay để LLM tự xử lý | Đủ cho demo |
| PDF | Chuyển trang | `pymupdf` render ảnh, giới hạn ≤5 trang, ≤10MB | Một thư viện, không cần poppler |
| Vector RAG + FAISS | Có | Ánh xạ mã bẫy → chunk (mục 2.1) | Kho nhỏ, grounding chắc chắn hơn |
| LLM giải thích | Riêng | Template + 1 câu từ LLM #2 | Nhanh hơn, ít phải kiểm chứng |
| Màn hình | Scan, Review, Calculation, Report | **3 màn**: Scan → Xác nhận → Báo cáo (bảng tính nằm trong Báo cáo) | Bớt điều hướng |
| Form xác nhận | Toàn bộ LoanInfo | **6–8 trường then chốt**: loại bên cho vay, gốc ghi giấy, thực nhận, ngày nhận, lịch/quy tắc trả, lãi ghi trên giấy, lãi phạt | Người dùng không đọc hết form dài |
| Phiên | sessions + phân quyền | Dict trong bộ nhớ + thư mục tạm, token phiên ngẫu nhiên, TTL 30 phút, nút "Xóa ngay" | Không cần DB |
| Playwright | Có | 🟢 1 kịch bản e2e ở backend (gọi API) + demo thủ công | Tiết kiệm thời gian |
| Fallback demo | Không có | **Thêm**: chế độ `DEMO_MODE` phát lại kết quả LLM đã cache cho 3 hợp đồng demo | Phòng mạng/API lỗi khi thuyết trình |

Sau giản lược còn khoảng **28–30 file** thay vì khoảng 45.

---

## 4. Lịch 7 ngày đề xuất (3 nhánh song song)

Giả định nhóm 3–4 người. **A** = tính toán + rule (backend), **B** = scan + trích xuất + frontend, **C** = tri thức + dữ liệu test.

| Ngày | A | B | C | Mốc kiểm tra |
|---|---|---|---|---|
| 1 | Chốt schema; khung FastAPI | Khung React, màn Scan | **Chốt quy ước `legal_rate`** (mục 1.1); 5 LoanInfo fixture tay | Schema đóng băng; fixture có đáp án |
| 2 | `cashflows`, `interest` (Decimal bisection) + test | Upload/PDF/phiên; LLM giả lập | TrapCheck T01–T14 + `traps.json` | **E2E với LLM giả lập chạy xanh** |
| 3 | `rules_engine` + `reporting` (template) | LLM #1 thật + prompt trích xuất | `legal_chunks.jsonl` + `rules.yaml` có `verified` | Ảnh thật → LoanInfo |
| 4 | Validator + kết luận tổng | Màn Xác nhận; LLM #2 chạy nền | 20–30 hợp đồng test, in + chụp | 1 hợp đồng thật chạy trọn luồng |
| 5 | Sửa lỗi theo eval; đo thời gian | Màn Báo cáo, FindingCard | Chạy `evaluation/run.py` lần 1 | Có số liệu recall/báo oan |
| 6 | Tối ưu prompt **trên tập dev** | DEMO_MODE, xử lý lỗi/timeout | Eval trên tập **test** (chỉ chạy 1 lần) | Số liệu cuối cho slide |
| 7 | Đóng băng code | Rà soát giao diện | Slide + kịch bản demo | Demo tổng duyệt |

Quy tắc cắt khi trễ, theo thứ tự hy sinh: PDF → sắp xếp trang → T-code ít gặp → câu diễn giải của LLM (giữ template). **Không bao giờ cắt**: tính toán bằng code, validator, tuyên bố giới hạn trách nhiệm.

---

## 5. Trả lời 13 câu hỏi ở mục 11 của kế hoạch

| # | Câu hỏi | Trả lời ngắn |
|---|---|---|
| 1 | Module có vừa 1 tuần? | Không. Giản lược theo mục 3, xây theo lát dọc (mục 1.4) |
| 2 | Scan và Việc 1 rõ trách nhiệm? | Rõ. Thêm giới hạn trang/dung lượng cụ thể; đưa câu hỏi loại bên cho vay và ngày nhận tiền vào màn Xác nhận |
| 3 | LoanInfo đủ để tính? | Thiếu `disbursement_date`, `schedule_rule`, cờ `derived` cho thực nhận, `value_source` (trích xuất / người sửa / suy ra) |
| 4 | Phiên + vô hiệu hóa đủ chặt? | Đơn giản hóa bằng version bất biến + hash, tính lại toàn bộ (mục 2.3) |
| 5 | Quy ước IRR nhất quán? | **Không**: kế hoạch dùng ×365 theo ngày, rule dùng ×12 theo tháng. Chốt `legal_rate` riêng (mục 1.1) |
| 6 | Decimal + brentq đáp ứng "sai số 0"? | Dùng bisection trên Decimal; định nghĩa lại "sai số 0" (mục 2.5) |
| 7 | Tách đại lượng kinh tế và pháp lý? | `economic_rate` (XIRR) để giải thích; `legal_rate` để so ngưỡng; có vùng xám |
| 8 | Quy tắc nào cần xác minh? | Lãi chậm trả, ngưỡng thu lợi bất chính Đ.201, phạm vi áp dụng mức 10% (mục 1.2). T01–T14 cần thêm `applies_to`, `data_required`, `exclusions`, `legal_basis` |
| 9 | Lọc phạm vi trước top-k với FAISS? | Không cần cho MVP: lọc metadata rồi đưa hết vào context (mục 2.1) |
| 10 | Validator ngoài ID/chuỗi con? | Phủ định, tập số được phép, `applies_to`, quy tắc đã xác minh (mục 2.7) |
| 11 | Báo cáo có gây hiểu nhầm? | Có nguy cơ ra ✅ khi nhánh lỗi; cố định thứ tự kết luận tổng (mục 2.7) và hiện "Đã kiểm tra X/Y hạng mục" |
| 12 | Bộ đánh giá đủ? | 8 sạch là quá ít (mục 1.3); thêm 4–5 ca **sát ngưỡng** và ca ngoài phạm vi |
| 13 | Còn cần chốt gì? | Model/API (đã có quyền và hạn mức chưa?), `legal_rate`, độ rộng vùng xám, giới hạn file (5 trang / 10MB), TTL phiên, dung sai |

---

## 6. Quyết định cần nhóm chốt trong ngày 1

1. Công thức `legal_rate`, kèm xác nhận từ nguồn Nghị quyết 01/2021.
2. Độ rộng vùng xám quanh ngưỡng 20% và 100%.
3. Nhà cung cấp Vision LLM và việc đã có API key/hạn mức hay chưa (đo thử 1 ảnh 3 trang xem mất bao nhiêu giây).
4. Đồng ý bỏ FAISS khỏi MVP, chuyển sang ánh xạ mã bẫy → căn cứ.
5. Cách đo báo oan (theo hợp đồng hay theo Finding) và số hợp đồng sạch.

> Lưu ý: các nhận định pháp lý trong tài liệu này (mục 1.2) dựa trên hiểu biết chung, **chưa được tra lại trên vbpl.vn**. Cần xác minh như phụ lục của rule yêu cầu.
