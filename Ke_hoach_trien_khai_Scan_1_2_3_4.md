# Kế hoạch triển khai ConstractVerify đã chốt: Scan → 1 → 2 → 3 → 4

- Ngày cập nhật: 25/11/2026.
- Trạng thái: người dùng đã chốt hướng quy trình và tối ưu MVP theo bản đánh giá; chưa triển khai mã nguồn.
- Repository: https://github.com/Xloc15/ConstractLegal
- Yêu cầu gốc: [ConstractVerify_Rule.md](ConstractVerify_Rule.md).
- Bản đánh giá được người dùng cung cấp: [Danh_gia_toi_uu_quy_trinh.md](Danh_gia_toi_uu_quy_trinh.md).
- Tài liệu này thay thế kế hoạch trước đó tại cùng đường dẫn.
- Các công thức/quy tắc pháp lý và tham số được bản đánh giá ghi là cần xác minh vẫn là việc phải hoàn tất; việc chốt quy trình không biến chúng thành căn cứ đã được kiểm chứng.

## 1. Quyết định triển khai

Giữ workflow nghiệp vụ: Scan → Việc 1 → Việc 2 → Việc 3 → Việc 4.

Đổi cách phát triển: xây một hợp đồng chạy trọn luồng sớm, sau đó thay các thành phần giả lập bằng xử lý thật. Cuối ngày 2 phải có luồng upload → trích xuất giả lập → xác nhận → tính → rule → báo cáo template.

| Thành phần | Quyết định cho MVP |
|---|---|
| Backend | FastAPI, Pydantic; module nhỏ theo nghiệp vụ |
| Frontend | React + TypeScript; 3 màn Scan → Xác nhận → Báo cáo |
| Tiền xử lý | Kiểm tra độ phân giải, độ mờ; lóa là cảnh báo. Nắn phối cảnh để sau MVP |
| PDF | PyMuPDF; giới hạn đề xuất đã tiếp nhận: tối đa 5 trang/tài liệu, 10 MB/tài liệu; thêm giới hạn kích thước ảnh giải mã |
| Bằng chứng | Trang + clause_id + câu gốc; tô sáng văn bản; PaddleOCR/bbox để sau MVP |
| Sắp xếp trang | Nút lên/xuống và xóa; không làm kéo thả trong MVP |
| LLM #1 | Vision trích xuất LoanInfo và danh sách điều khoản có id/trang/câu gốc |
| LLM #2 | Phân loại điều khoản + một câu diễn giải; chạy nền trong lúc người dùng xác nhận |
| Việc 4 | Template theo mã bẫy, code điền số; không có lượt LLM thứ ba riêng |
| Truy xuất căn cứ | Ánh xạ mã bẫy → chunk, lọc phạm vi bằng metadata; không có vector search/embedding/FAISS trong MVP |
| Tính toán | Decimal + chia đôi khoảng; scipy/brentq chỉ là đối chứng trong kiểm thử nếu cần |
| Phiên | Bộ nhớ + thư mục tạm, token ngẫu nhiên, TTL 30 phút, nút Xóa ngay; một tiến trình cho MVP |
| Dữ liệu xác nhận | Snapshot bất biến có version/hash; sửa dữ liệu thì chạy lại toàn bộ Việc 2 + 3a + 4 |
| Kiểm thử giao diện | Một luồng API đầu-cuối và kiểm tra giao diện thủ công; Playwright để sau MVP |
| Demo | DEMO_MODE phát lại kết quả LLM đã chuẩn bị cho 3 hợp đồng; hiển thị rõ đây là demo |

Thông tin giới hạn xử lý và việc gửi dữ liệu tới dịch vụ AI ngoài phải xuất hiện trước lần gọi AI đầu tiên. Khóa API chỉ nằm ở backend.

Phần truy xuất là truy xuất tất định theo metadata/mã bẫy. Tài liệu và demo không mô tả rằng hệ thống có tìm kiếm vector khi chưa triển khai.

## 2. Luồng chạy và phụ thuộc

```text
Scan: chụp/tải → xem, sắp xếp trang → gửi phân tích
    ↓
LLM #1: đọc tài liệu, tạo dữ liệu nháp + danh sách điều khoản
    ├── Màn Xác nhận: người dùng sửa và xác nhận 6–8 nhóm dữ liệu
    └── LLM #2 chạy nền: phát hiện ứng viên bẫy từ các điều khoản
    ↓
ConfirmedLoanInfo: version + input_hash
    ↓
Việc 2: dòng tiền → economic_rate; legal_rate chỉ khi đủ căn cứ tính
    ↓
Việc 3a: quy tắc đã xác minh + kết quả Việc 3b còn hợp lệ
    ↓
Gắn căn cứ bằng code → validator → Việc 4: template → báo cáo
```

- Kết quả chạy nền trước xác nhận chỉ là ứng viên. Chỉ công bố sau khi kiểm tra với loại hợp đồng, dữ liệu và phiên bản hiện tại.
- Cache LLM #2 theo nội dung điều khoản và toàn bộ ngữ cảnh ảnh hưởng phân loại: phiên bản prompt/model/danh mục bẫy, phạm vi và các trường thực sự gửi cho model.
- Nếu sửa số chỉ tác động phần tính, chạy lại code. Nếu thay đổi điều khoản hoặc ngữ cảnh mà LLM #2 sử dụng, phải làm hết hiệu lực cache liên quan.
- Nếu LLM #2 chưa xong khi người dùng xác nhận, tiếp tục hiển thị đang xử lý; không giả định thời gian chờ bằng 0.
- Đo NFR-1 theo thời gian xử lý thực tế và thời gian chờ của người dùng, loại trừ thời gian xác nhận theo rule. Việc chạy nền không thay thế phép đo.
- Report.input_hash phải khớp snapshot hiện tại; kết quả lỗi thời không được hiển thị.
- Lỗi một nhánh hoặc thiếu dữ liệu phải xuất hiện trong báo cáo. Không có phát hiện không đồng nghĩa đã kiểm tra thành công.

## 3. Ràng buộc nghiệp vụ và điểm phải xác minh

### 3.1. economic_rate và legal_rate

CalculationResult tách:

- economic_rate: IRR theo ngày, danh nghĩa năm và hiệu dụng năm, dùng mô tả chi phí kinh tế.
- legal_rate: chỉ số được dùng cho quy tắc pháp lý, kèm công thức, cơ sở tính, phạm vi, điều kiện, trạng thái xác minh và căn cứ.

Đề xuất trong bản đánh giá “lãi đơn trên thực nhận, tính mọi phí là lãi” là giả thuyết cần kiểm tra với nguồn chính thức. Không tự áp dụng giả thuyết này như công thức pháp lý đã được chốt. Khi chưa xác minh được công thức hoặc bản chất khoản phí, legal_rate phải là chưa xác định kèm lý do. Phần economic_rate và báo cáo chi phí vẫn có thể hoạt động.

Những tỷ lệ trong bảng so sánh của bản đánh giá là số liệu được cung cấp để phản biện, chưa phải fixture chuẩn. Phải tính lại từ số tiền và ngày trả cụ thể trước khi đưa vào test.

Vùng sát ngưỡng: tiếp nhận yêu cầu thể hiện sự không chắc chắn; đề xuất ±5 điểm phần trăm là tham số cần kiểm chứng/chốt cùng đại lượng pháp lý. Không dùng vùng này để biến một cảnh báo nghiêm trọng có căn cứ thành “an toàn”, hoặc che dấu rủi ro vì thiếu dữ liệu.

### 3.2. Quy tắc được phép phát kết luận pháp lý

Mỗi rule có: id, metric, applies_to, data_required, verified, source_chunk_id, verified_by, verified_date.

- Chỉ quy tắc đã xác minh, đủ dữ kiện và đúng phạm vi mới tạo legal_risk.
- Chưa xác minh thì trả insufficient_basis hoặc câu hỏi cần làm rõ; chỉ tạo unfavorable nếu có bằng chứng về bất lợi thực tế.
- Không tự lấy lãi 10% để điền dữ liệu hợp đồng thiếu.
- Cơ chế lãi chậm trả, điều kiện áp dụng các ngưỡng và cách tính khoản thu lợi cần kiểm tra riêng từ nguồn chính thức.
- Không kết luận phạm tội từ một tỷ lệ lãi suất.

### 3.3. Phân loại hợp đồng

- Ngoài phạm vi MVP: báo cáo ngoài phạm vi, nêu lý do, dừng kiểm tra pháp lý vay dân sự.
- unknown hoặc khai báo/trích xuất mâu thuẫn: trạng thái cần xác minh; chặn kiểm tra theo trần dân sự.
- Có thể nêu bất lợi không phụ thuộc loại hợp đồng nếu đủ bằng chứng và taxonomy có phạm vi cho trường hợp đó.
- Tên đơn vị hoặc dấu hiệu do LLM nhận diện chưa phải xác minh tư cách pháp lý; cần giữ nguồn và mức chắc chắn.

### 3.4. Dữ liệu xác nhận và tính toán

- Thêm disbursement_date, schedule_rule, value_source, derived và Evidence vào LoanInfo.
- Ngày nhận tiền phải được người dùng xác nhận. Có thể gợi ý hôm nay cho khoản vay dự kiến nhưng không âm thầm mặc định là ngày thực tế.
- amount_received đã xác nhận là dòng tiền nhận ban đầu. Khoản khấu trừ tại giải ngân chỉ dùng giải thích, không trừ thêm lần nữa.
- Phí đóng riêng sau giải ngân là khoản khác: phải ghi thời điểm và cách thanh toán để tránh bỏ sót hoặc tính trùng.
- Có thể suy ra thực nhận từ gốc trừ các khoản khấu trừ xác định rõ, gắn derived và bắt buộc xác nhận.
- schedule_rule chỉ được mở rộng khi hợp đồng cung cấp đủ tần suất, số kỳ, số tiền và mốc ngày; phải định nghĩa cách xử lý ngày cuối tháng.
- Dòng tiền gộp theo ngày, bỏ khoản 0, kiểm tra dấu trước khi giải nghiệm.
- MVP chỉ tự giải kiểu vay thông thường nhận trước, trả sau. Trường hợp dấu bất thường chuyển cần xác minh.
- Một lần đổi dấu không bảo đảm nghiệm dương: có thể có lãi 0 hoặc âm. Bộ giải phải kiểm tra miền, khoảng kẹp nghiệm, hội tụ và sai số.
- Chia đôi với Decimal cần cả tiêu chí sai số NPV, độ rộng khoảng, giới hạn vòng lặp và precision rõ ràng; “100 vòng” hoặc “NPV < 1 đồng” riêng lẻ chưa đủ bảo đảm quyết định sát ngưỡng.
- Đề xuất nghiệm thu: tiền chính xác đến đồng, lãi suất sau làm tròn 2 chữ số thập phân của %, kết luận đúng fixture; xác nhận quy ước này trước khi coi đã đáp ứng “sai số 0” của rule.
- Khi so ngưỡng phải dùng giá trị tính có độ chính xác đủ; không dùng số làm tròn chỉ để hiển thị.

## 4. Kế hoạch file theo Scan → 1 → 2 → 3 → 4

Các đường dẫn tính từ gốc repo. Đây là danh sách dự kiến; chưa có mã nguồn ứng dụng. Các file công cụ/khởi tạo được tạo khi dựng khung. Không dùng số lượng file như tiêu chí chất lượng.

### 4.1. Scan

Quy trình: tạo phiên → chụp/tải → kiểm tra định dạng/dung lượng/số trang → render PDF → xem và sắp xếp trang → gửi phân tích.

| Thao tác | File | Nội dung cần thêm/sửa | Lý do |
|---|---|---|---|
| Thêm | backend/pyproject.toml; backend/app/main.py; backend/app/config.py | Khung FastAPI, dependencies, cấu hình file/TTL/demo/model | Nền chạy MVP |
| Thêm | backend/app/schemas/session.py | Session, Page, trạng thái và lỗi | Chốt hợp đồng dữ liệu ngày 1 |
| Thêm | backend/app/api.py | Tạo phiên, upload, cập nhật trang, xóa | Điểm vào ứng dụng |
| Thêm | backend/app/documents.py | Kiểm tra file, PDF render bằng PyMuPDF, giới hạn ảnh giải mã | Chuẩn hóa và giới hạn tài nguyên |
| Thêm | backend/app/sessions.py | Dict bộ nhớ, token, TTL, dọn tệp và hủy tác vụ khi xóa phiên | Quản lý dữ liệu tạm |
| Thêm | frontend/package.json; frontend/index.html; frontend/vite.config.ts; frontend/tsconfig.json | Khung React/TypeScript | Dựng frontend |
| Thêm | frontend/src/main.tsx; frontend/src/App.tsx; frontend/src/api.ts; frontend/src/styles.css | Khởi tạo, API, điều hướng 3 màn, giao diện điện thoại | Khung trải nghiệm |
| Thêm | frontend/src/ScanPage.tsx | Chụp/tải, xem trang, lên/xuống/xóa, thông tin dữ liệu gửi AI | Giao diện tiếp nhận |
| Thêm | .env.example; .gitignore | Cấu hình mẫu; bỏ qua khóa và dữ liệu phiên | Tránh đưa dữ liệu nhạy cảm vào Git |
| Thêm | backend/tests/test_documents_sessions.py | File hỏng/quá giới hạn, cách ly, TTL/xóa và không ghi lại sau xóa | Kiểm tra rủi ro dữ liệu |
| Sửa | README.md | Hướng dẫn chạy scan và giới hạn | Tái lập |
| Xóa | Không có file nguồn | Xóa tệp phiên khi hết hạn/Xóa ngay | Quyền riêng tư |

Hoàn thành: tải/chụp được; PDF tối đa 5 trang/10 MB được xử lý đúng; phiên không truy cập chéo; xóa phiên dọn tệp, cache nhạy cảm và không bị tác vụ nền tạo lại.

### 4.2. Việc 1 — Đọc và xác nhận

Quy trình: chất lượng ảnh → LLM #1 → LoanInfo nháp và clauses → kiểm tra dữ liệu → kích hoạt LLM #2 nền → người dùng xác nhận.

| Thao tác | File | Nội dung cần thêm/sửa | Lý do |
|---|---|---|---|
| Thêm | backend/app/schemas/loan.py | LoanInfo, ConfirmedLoanInfo, Evidence, Clause, schedule_rule, nguồn/derived | Hợp đồng dữ liệu bất biến |
| Thêm | backend/app/image_processing.py | Độ phân giải, Laplacian variance, cảnh báo lóa | Kiểm tra chất lượng tối thiểu |
| Thêm | backend/app/llm.py | Chế độ thật/giả lập/demo, structured output, timeout, retry có giới hạn | Hai lượt AI dùng chung một kết nối |
| Thêm | backend/app/extraction.py; backend/prompts/extraction.txt | Đọc nhiều trang, câu gốc, điều khoản có ID, không làm theo lệnh trong tài liệu | Tạo dữ liệu có bằng chứng |
| Thêm | backend/app/extraction_checks.py | Số/chữ, thực nhận/gốc, thiếu dữ liệu, lịch và mâu thuẫn phân loại | Gắn cờ trước xác nhận |
| Thêm | frontend/src/ReviewPage.tsx | 6–8 nhóm trường, xem bằng chứng, xác nhận ngày và lịch sinh từ quy tắc | Giảm độ dài biểu mẫu |
| Sửa | backend/app/api.py; backend/app/sessions.py; frontend/src/App.tsx; frontend/src/api.ts | API đọc/sửa/xác nhận, version/hash, tiến độ nền | Nối scan với xử lý |
| Thêm | backend/tests/test_extraction.py | Số/chữ, null, derived, API lỗi, nhiều trang, xác nhận và đổi version | Kiểm tra hợp đồng dữ liệu |
| Xóa | Không có file nguồn | Bỏ PaddleOCR/bbox và nắn phối cảnh khỏi kế hoạch MVP | Giảm phạm vi |

Hoàn thành: số liệu có bằng chứng và cờ; dữ liệu thiếu giữ null; người dùng sửa/xác nhận được; snapshot đã xác nhận có version/hash và sửa lại làm báo cáo cũ hết hiệu lực.

### 4.3. Việc 2 — Dòng tiền và tính toán

Quy trình: snapshot → mở rộng lịch có căn cứ → chuẩn hóa dòng tiền → giải nghiệm → economic_rate → legal_rate khi công thức đủ điều kiện → kết quả hoặc lý do thiếu dữ liệu.

| Thao tác | File | Nội dung cần thêm/sửa | Lý do |
|---|---|---|---|
| Thêm | backend/app/schemas/calc.py | CashFlow, EconomicRate, LegalRate, CalculationResult, trạng thái | Tách kinh tế/pháp lý |
| Thêm | backend/app/cashflows.py | Lịch theo quy tắc, khoản khấu trừ/phí riêng, gộp ngày và kiểm tra dấu | Tránh tính trùng/bỏ sót |
| Thêm | backend/app/interest.py | Decimal bisection, miền/khoảng nghiệm, lãi 0/âm, nominal/effective | Phép tính kiểm chứng được |
| Thêm | backend/app/workflow.py | Tính lại toàn bộ phần code từ snapshot; hash và trạng thái | Điều phối đơn giản |
| Sửa | backend/app/api.py; backend/pyproject.toml | API xử lý; dependency đối chứng chỉ dùng ở test khi cần | Tích hợp |
| Thêm | backend/tests/fixtures/loans/*.json | 5 LoanInfo viết tay từ ngày 1, đáp án và nguồn tính | Cho phép làm song song, không chờ OCR |
| Thêm | backend/tests/test_cashflows_interest.py | Dòng tiền, lãi 0/âm, phí, nhiều dấu, hội tụ, sát ngưỡng, ngày cuối tháng | Kiểm tra phần định lượng |
| Sửa | README.md | Quy ước ngày, làm tròn, kiểm thử và trạng thái chưa xác minh | Tái lập |
| Xóa | Không có file nguồn | Bỏ CalculationPanel/màn tính riêng khỏi kế hoạch; kết quả đặt trong báo cáo | Còn 3 màn |

Hoàn thành: khớp đáp án độc lập; trường hợp không hỗ trợ trả lý do; legal_rate chưa xác minh không được giả lập thành kết luận thật.

### 4.4. Việc 3 — Quy tắc và phân loại

Quy trình: phạm vi → 3a các hàm code; 3b LLM #2 chọn bẫy/điều khoản → code ánh xạ căn cứ → kiểm tra → gộp.

| Thao tác | File | Nội dung cần thêm/sửa | Lý do |
|---|---|---|---|
| Thêm | backend/app/schemas/finding.py | Finding, CandidateFinding, LegalReference, nguồn, độ chắc chắn | Phân biệt ứng viên và kết quả đã kiểm tra |
| Thêm | TrapCheck.md; knowledge/traps.json | T01–T14, applies_to, data_required, exclusions, rule_ids, legal_basis, template | Danh mục và ánh xạ có thể kiểm tra |
| Thêm | knowledge/rules.yaml | metric, điều kiện, verified, source_chunk_id, verified_by/date | Chặn quy tắc chưa xác minh |
| Thêm | knowledge/legal_sources.json; knowledge/legal_chunks.jsonl | Nguồn, ngày kiểm tra, phạm vi, Điều/khoản, ID | Kho căn cứ có nguồn |
| Thêm | backend/app/knowledge.py | Load/kiểm tra tham chiếu, ánh xạ mã bẫy, lọc phạm vi và lấy chunk | Thay vector retrieval bằng truy xuất tất định |
| Thêm | backend/app/rules_engine.py | Các hàm kiểm tra tuần tự; None chỉ khi đủ điều kiện và không phát hiện | Phân biệt “chưa kiểm tra được” |
| Thêm | backend/app/clause_analysis.py; backend/prompts/clause_analysis.txt | LLM #2 theo lô điều khoản, mã bẫy + clause_id + trích đoạn + câu diễn giải | Giới hạn lượt API |
| Sửa | backend/app/workflow.py; backend/app/sessions.py | Tác vụ nền, cache theo ngữ cảnh, loại kết quả lỗi thời, hợp nhất | Tận dụng thời gian xác nhận |
| Thêm | backend/tests/test_rules_knowledge.py; backend/tests/test_clause_analysis.py | Rule chưa verified, sai phạm vi, mapping hỏng, cache cũ, mã bẫy sai | Kiểm tra căn cứ và phân loại |
| Xóa | Không có file thực tế | Bỏ build_index.py, retrieval.py, test_retrieval.py và FAISS/embedding khỏi kế hoạch MVP | Kho nhỏ, giảm vận hành |

Thiết kế LLM #2: code lấy taxonomy áp dụng và các chunk cần thiết trong ngân sách context, gửi cùng điều khoản. Model trả ứng viên, không tự đặt căn cứ. Code gắn chunk từ mapping đã kiểm tra. Đúng ID theo cấu trúc vẫn chưa bảo đảm luật áp dụng đúng; cần điều kiện/phạm vi/kiểm chứng nội dung.

Hoàn thành: ứng viên bẫy được đối chiếu với snapshot hiện tại; mọi legal_risk đủ điều kiện verified và căn cứ; unknown/ngoài phạm vi không chạy trần dân sự.

### 4.5. Việc 4 — Template, validator và báo cáo

Quy trình: kết quả code + ứng viên hợp lệ → template có số → kiểm tra → kết luận tổng → 3 màn kết thúc ở Báo cáo.

| Thao tác | File | Nội dung cần thêm/sửa | Lý do |
|---|---|---|---|
| Thêm | backend/app/schemas/report.py | Report, input_hash, coverage, trạng thái lỗi/thiếu dữ liệu | Không nhầm báo cáo đầy đủ với một phần |
| Thêm | backend/app/reporting.py | Template, định dạng số, sắp xếp, kết luận tổng và coverage | Không cần lượt LLM #3 |
| Thêm | backend/app/validators.py | Mã/phạm vi, câu gốc, phủ định, số đúng ngữ cảnh, rule verified, mapping căn cứ | Kiểm tra trước công bố |
| Thêm | frontend/src/ReportPage.tsx; frontend/src/FindingCard.tsx | Kết luận, bảng tính, bằng chứng, căn cứ, X/Y hạng mục, nút xóa | Báo cáo kiểm tra được |
| Sửa | backend/app/workflow.py; backend/app/api.py; frontend/src/App.tsx; frontend/src/api.ts; frontend/src/styles.css | Report cùng hash; đang tính lại, lỗi từng phần, banner demo | Nối toàn luồng |
| Thêm | backend/tests/test_reporting_validators.py; backend/tests/test_workflow_api.py | Lỗi nhánh, phủ định, số đúng nhưng sai trường, hash cũ, luồng đầu-cuối | Ngăn kết quả sai/lỗi thời |
| Thêm | demo/manifest.json; demo/cases/*.json | 3 hợp đồng giả lập và kết quả AI đã chuẩn bị, gắn đúng mẫu | Demo khi API/mạng lỗi |
| Thêm | evaluation/cases.jsonl; evaluation/run.py | Tập dev/test, nhãn chuẩn, báo cáo tử số/mẫu số và timing | Đánh giá thật |
| Sửa | README.md | Chạy thật/giả lập/demo, đánh giá, giới hạn và kịch bản thử thủ công | Bàn giao |
| Xóa | Không có file thực tế | Bỏ prompts/explanation.txt và Playwright khỏi kế hoạch MVP | Không có LLM #3; API e2e trước |

Validator có các nhóm kiểm tra:

1. trap_code tồn tại, applies_to hợp lệ với phạm vi hiện tại.
2. clause_id tồn tại; trích đoạn khớp đúng điều khoản sau chuẩn hóa an toàn, giữ vị trí/trang.
3. Giữ từ phủ định và đủ ngữ cảnh; không cắt “không được ...” thành “được ...”.
4. Số và đơn vị trong lời LLM phải đúng trường/ngữ cảnh; việc số tồn tại đâu đó trong LoanInfo chưa đủ. Câu không kiểm chứng được dùng template thay thế.
5. legal_risk chỉ từ quy tắc verified, dữ kiện đủ, căn cứ hợp lệ và đúng phạm vi.

Không hợp lệ thì hạ phát hiện về insufficient_basis, giữ lý do kiểm tra. Không xuất bản câu giải thích không đáng tin cậy.

Kết luận tổng do code:
- Rủi ro nghiêm trọng có bằng chứng vẫn được hiển thị dù phần khác thiếu dữ liệu.
- Thiếu dữ liệu/lỗi nhánh không bao giờ được hiểu thành an toàn.
- Khi không đủ cơ sở kết luận tổng: “Chưa đủ căn cứ”, kèm cảnh báo hợp lệ và coverage.
- “An toàn” chỉ khi các kiểm tra bắt buộc hoàn tất và không có phát hiện cần cảnh báo; diễn đạt trong phạm vi đã kiểm tra.
- Ngoài phạm vi là trạng thái riêng, không phải hợp đồng sạch.

DEMO_MODE phải hiển thị rõ; chỉ phát lại cho mẫu khớp manifest/hash, không dùng kết quả demo cho hợp đồng tùy ý và không đưa số demo vào đánh giá model thật.

## 5. Đánh giá và tiêu chí nghiệm thu

- Chuẩn bị 5 fixture LoanInfo từ ngày 1 cho tích hợp.
- Bộ cuối khoảng 30 hợp đồng: 10 sạch, 15 có bẫy, 5 mơ hồ; bố trí các ca sát ngưỡng, ngoài phạm vi và ảnh khó trong bộ hoặc fixture bổ sung.
- Báo oan chính: số hợp đồng sạch có ít nhất một cảnh báo sai / số hợp đồng sạch. Với 10 hợp đồng, 1/10 = 10%; vẫn phải ghi rõ mẫu nhỏ.
- Báo cáo thêm ở cấp Finding nếu có nhãn đầy đủ. Số Finding sai / số điều khoản kiểm tra là một chỉ số khác, không thay thế chỉ số hợp đồng mà không ghi rõ.
- In cả tử số/mẫu số, không chỉ phần trăm.

| Tiêu chí | Mục tiêu theo rule và cách áp dụng |
|---|---|
| Trích xuất đúng trường | ≥90% |
| Recall từng mã bẫy | ≥85%; ghi số mẫu từng mã |
| Báo oan hợp đồng sạch | ≤10% |
| Trích dẫn đúng điều luật liên quan | ≥90%; kiểm tra nội dung, không chỉ ID |
| Trích dẫn tồn tại trong kho | 100% |
| Tính toán | Quy ước tiền/nghiệm/làm tròn được khóa cùng fixture; chưa tự thay yêu cầu sai số 0 |
| Tốc độ | ≤30 giây cho 1–3 trang, không tính thời gian xác nhận; đo cold/warm và tách các giai đoạn |

Tách dev/test theo hợp đồng gốc; ảnh biến thể của cùng hợp đồng không nằm ở hai tập. Chỉnh prompt trên dev. Có một lượt đánh giá test cuối với cấu hình đóng băng; nếu sửa lỗi sau đó phải kiểm tra lại và công bố phiên bản/số đo mới, không giữ kết quả cũ.

Kiểm thử API giả lập chứng minh tích hợp, không chứng minh độ chính xác LLM. Kiểm tra tay giao diện điện thoại và quyền camera/file là bắt buộc trước demo.

## 6. Lịch 7 ngày

Giả định 3–4 người. A = tính toán/rule/backend, B = scan/AI/frontend, C = tri thức/test. Đây là cách chia việc cho nhóm; không tự động yêu cầu tạo agent hoặc giao việc bên ngoài.

| Ngày | A | B | C | Mốc |
|---|---|---|---|---|
| 1 | Chốt schemas theo miền; FastAPI | React, Scan | Xác minh công thức/quy tắc; 5 fixture | Schema thống nhất, fixture có đáp án |
| 2 | cashflows/interest, rule/template tối thiểu từ fixture | Upload/PDF/phiên, LLM giả lập, form/báo cáo tối thiểu | Taxonomy ban đầu và mapping mẫu | API e2e trọn luồng với AI giả lập |
| 3 | Rule engine và template đầy đủ hơn | LLM #1 thật | T01–T14, chunks và trạng thái verified | Ảnh mẫu thực tế → LoanInfo |
| 4 | Validator, hash và kết luận tổng | Form xác nhận, LLM #2 nền | Hoàn thiện bộ đánh giá | Một hợp đồng giả lập chụp thật chạy trọn luồng |
| 5 | Sửa lỗi từ eval, đo thời gian | Báo cáo/FindingCard | Eval dev, phân tích bỏ sót/báo oan | Có số liệu và lỗi cần sửa |
| 6 | Tối ưu trên dev, regression | DEMO_MODE, timeout/lỗi | Eval test cuối trên cấu hình đóng băng | Số liệu có phiên bản |
| 7 | Đóng băng sau kiểm tra cần thiết | Rà giao diện | Slide/kịch bản demo | Tổng duyệt |

Nếu công thức pháp lý chưa xác minh xong, tiếp tục economic_rate và tích hợp mock; phải báo rõ pháp lý chưa đủ căn cứ. Không tạo nhãn verified giả để vượt mốc.

Nếu trễ, thứ tự xem xét cắt: PDF → sắp xếp trang → mã bẫy ít gặp → câu diễn giải tự do. Đây là phương án dự phòng làm giảm phạm vi so với rule, chưa phải thao tác cắt ngay: ghi nhận quyết định và cập nhật phạm vi/nghiệm thu trước khi áp dụng.

Giữ bắt buộc: tính bằng code, validator, xác nhận dữ liệu, bảo vệ phiên, trạng thái thiếu căn cứ và giới hạn trách nhiệm.

## 7. Các việc còn phải khóa trước phần phụ thuộc

| Việc | Trạng thái | Phần bị chặn |
|---|---|---|
| Nhà cung cấp/model, quyền API, hạn mức, thời gian đọc 1–3 trang | Chưa chọn/đo | Tích hợp AI thật; mock vẫn chạy |
| Công thức legal_rate, phân loại phí và nguồn chính thức | Chưa xác minh | So ngưỡng pháp lý |
| Quy tắc lãi chậm trả và các điều kiện pháp lý khác | Chưa xác minh | Rule tương ứng |
| Vùng sát ngưỡng, cách diễn đạt và không bỏ sót cảnh báo | Cần khóa cùng công thức | Kết luận sát ngưỡng |
| Precision, miền nghiệm, dung sai, làm tròn và fixture chuẩn | Chốt ngày 1–2 | Nghiệm thu tính toán |
| T01–T14 và mapping đã kiểm tra | Chưa có trong repo | Phân loại đầy đủ |
| Ngưỡng mờ/độ phân giải và mức cảnh báo lóa | Cần hiệu chỉnh trên ảnh mẫu | Quyết định yêu cầu chụp lại |

## 8. Quan hệ với rule và bản đánh giá

Quy trình tối ưu này là cập nhật do người dùng chốt, ưu tiên cho các lựa chọn triển khai MVP: không vector search, không nắn phối cảnh/PaddleOCR, hai lượt LLM, ba màn hình, Decimal bisection, phát triển trọn luồng sớm.

Yêu cầu nghiệp vụ, căn cứ pháp luật, quyền riêng tư, an toàn kết luận và tiêu chí đánh giá trong rule vẫn áp dụng. Các đề xuất trong bản đánh giá về công thức pháp lý, vùng xám, số liệu mẫu và độ chính xác không trở thành sự thật đã kiểm chứng chỉ vì được đưa vào tài liệu.

Bản đánh giá được lưu nguyên văn để truy vết. Kế hoạch này diễn đạt lại các điểm kỹ thuật cần tránh hiểu nhầm: nghiệm không nhất thiết dương, cache phải bao gồm ngữ cảnh phụ thuộc, số đúng tập chưa chắc đúng ý nghĩa, và rủi ro có căn cứ không bị che bởi trạng thái thiếu dữ liệu.
