# Nhật ký sửa đổi và kiểm thử — phần Hưng

Mục đích: lưu bằng chứng kỹ thuật để Hưng tổng hợp báo cáo. Bổ sung mục mới sau mỗi đợt sửa; không ghi đè lịch sử. Không lưu API key, dữ liệu cá nhân hoặc toàn văn hợp đồng thật vào nhật ký.

Nhật ký bắt đầu ngày 01/12/2026 (Asia/Saigon). Các mục hồi cứu dưới đây dựa trên tài liệu và kết quả kiểm thử đã lưu; không phải kết quả chạy lại ngày lập nhật ký. Không khẳng định bao phủ toàn bộ lịch sử trước đó.

## Căn cứ và nguyên tắc ghi nhận

- Đối chiếu [README](../../README.md), [Rule](../ConstractVerify_Rule.md), tài liệu kiến trúc, data contracts và phân công hiện hành trước mỗi lần sửa.
- Tách rõ hiện tượng, nguyên nhân đã xác minh và giả thuyết chưa kiểm chứng.
- Ghi file thêm/sửa/xóa, tác động tới bốn chức năng, kết quả test và giới hạn còn lại.
- Nhận xét từ agent review là đầu vào cần xác minh, không tự động thay thế yêu cầu của project hoặc duyệt pháp lý của con người.
- Không gọi một thay đổi là hoàn thành kiểm thử thực tế nếu chỉ mới test giả lập hoặc kiểm tra cấu hình.
- Trước sửa, kiểm tra Git và giữ thay đổi đang có của người khác. Khi có commit/PR, bổ sung mã hoặc link thực tế; không tự ghi mã chưa tồn tại.

## FIX-001 — OCR cục bộ kết hợp Vision để xử lý VN01

- **Ngày ghi nhận:** 01/12/2026; hồi cứu đợt sửa đã thực hiện.
- **Nội dung/hiện tượng:** tải sáu trang VN01 gặp thông báo Gemini không trả JSON hoàn chỉnh.
- **Lý do cần sửa:** không trích xuất được nên người dùng không đi tiếp tới xác nhận và báo cáo; thông báo chung gây nhầm với lỗi ảnh hoặc giới hạn token.
- **Nguyên nhân đã xác minh:** lượt chẩn đoán nhận HTTP 200 nhưng `finishReason=RECITATION`, không có nội dung. Prompt v2 yêu cầu sao chép toàn văn. Đây không phải bằng chứng rằng mọi lỗi JSON đều có cùng nguyên nhân.
- **Cách khắc phục:** OCR từng trang bằng RapidOCR cục bộ; code giữ điều khoản, ID và số trang; Vision trả dữ kiện theo CompactFacts, adapter ghép về hợp đồng dữ liệu hiện có. Tách mã lỗi refusal, đầu ra bị cắt và đầu ra rỗng. Không chuyển provider để vượt từ chối nội dung.
- **File thêm chính:** `backend/app/modules/extraction/local_ocr.py`, `backend/app/modules/extraction/prompts/extract.v3.md`, `backend/tests/modules/extraction/test_local_ocr.py`, `scripts/prepare_ocr.py`, `evaluation/verify_ocr_flow.py`.
- **File sửa chính:** `backend/app/modules/extraction/{compact_schema.py,service.py}`, `backend/app/config.py`, `backend/app/pipeline/factory.py`, `backend/app/platform/llm/{fallback.py,replay.py,providers/gemini.py}`, `frontend/src/screens/ReportScreen.tsx`, dependency/config và script khởi động liên quan. Không xóa chức năng cũ trong đợt này.
- **Liên kết luồng:** ingest → OCR/Vision → classify → confirm → rule_engine và clause_analysis → aggregate → explain → output_guard → report. Giữ schema công khai, bước xác nhận, công thức tính và quy tắc pháp lý; hỗ trợ đọc cache cũ.
- **Kiểm thử đã lưu:** 278 backend tests, 29 frontend tests; build frontend, Ruff, kiểm tra dependency và import-linter đạt ở đợt sửa. Real HTTP: VN01 đủ 6 trang tới báo cáo; mẫu clean và deduction đi hết luồng.
- **Kết quả:** VN01 trống giữ tiền/ngày thiếu và kết luận chưa đủ căn cứ; không chứng nhận mẫu hợp đồng hợp pháp. Lượt này không có phát hiện pháp lý kèm trích dẫn cho VN01.
- **Giới hạn:** OCR có thể sai; vẫn cần người dùng xác nhận. Sáu trang mất khoảng 45–65 giây trên máy kiểm thử. Lỗi dịch vụ/quota vẫn có thể xảy ra. Chưa kiểm thử trình duyệt tự động trong đợt này.
- **Bằng chứng:** [chi tiết sửa VN01](../VN01_OCR_FIX.md), [kết quả HTTP](../../evaluation/results/vn01_ocr_http_2026-12-01.json), [chẩn đoán trước sửa](../../evaluation/results/vn01_before_fix_2026-12-01.json).
- **Phân công/review:** thay đổi điểm nối dùng chung và ReportScreen cần Lộc review theo tài liệu đợt sửa.
- **Trạng thái:** đã triển khai và có kết quả kiểm thử nêu trên; không thay thế đánh giá độc lập trên dữ liệu mới. Chưa gắn commit/PR riêng trong nhật ký.

## CFG-002 — Gemini ưu tiên, Groq dự phòng cho văn bản

- **Ngày ghi nhận:** 01/12/2026.
- **Nội dung:** cấu hình chuỗi `TEXT_LLM=gemini_native:gemini-3.5-flash-lite,groq:openai/gpt-oss-120b`.
- **Lý do:** bổ sung lựa chọn dự phòng cho phân tích văn bản khi provider đầu gặp lỗi được phép chuyển; đáp ứng yêu cầu Gemini trước, Groq sau.
- **Cách khắc phục:** dùng cơ chế provider/fallback sẵn có; Groq dùng endpoint tương thích OpenAI và JSON mode, vẫn qua xác thực schema. Giữ Gemini ở VISION_LLM. Thiếu key Groq thì bỏ qua Groq; không giả định chỉ thêm key là mọi bước đều có dự phòng.
- **File sửa:** `.env` cục bộ, `.env.example`.
- **File thêm:** `scripts/check_groq.py`, `docs/GROQ_SETUP.md`. Không xóa file.
- **Kiểm thử:** kiểm tra offline thứ tự provider, trường hợp thiếu key, dựng client bằng key giả mà không gửi request; Ruff đạt. Script kiểm tra trả hướng dẫn khi thiếu key.
- **Kết quả/giới hạn:** cấu hình đã chuẩn bị. Tại thời điểm kiểm tra chưa có key Groq nên chưa xác minh API Groq thật hoặc chuyển provider trong một hợp đồng thật. Người dùng cần điền key, chạy checker và khởi động lại backend. Groq không dự phòng bước đọc ảnh; không bảo đảm hết lỗi Gemini ở extraction.
- **Bằng chứng:** [hướng dẫn Groq](../GROQ_SETUP.md), [script kiểm tra](../../scripts/check_groq.py).
- **Trạng thái:** cấu hình hoàn tất; kiểm thử API thực chờ kết quả từ người dùng. Chưa gắn commit/PR riêng trong nhật ký.

## SEC-003 — Loại giá trị key thật khỏi file cấu hình mẫu

- **Ngày ghi nhận:** 01/12/2026.
- **Nội dung/lý do:** `.env.example` được Git theo dõi; người dùng từng điền key thật vào file này, có nguy cơ đưa key vào commit/chia sẻ source.
- **Cách khắc phục:** xóa giá trị các biến `*API_KEY` trong `.env.example`, giữ tên biến để hướng dẫn cấu hình. Không chép secret vào tài liệu hoặc log; giữ cấu hình riêng trong `.env`.
- **File sửa:** `.env.example`. Không xóa file hay thay key đang dùng trong `.env`.
- **Kiểm chứng:** kiểm tra các biến API key trong file mẫu đều rỗng, không in giá trị secret.
- **Giới hạn:** xóa khỏi file hiện tại không thu hồi key hoặc xóa lịch sử Git/chat. Chưa kiểm toán lịch sử hay xác minh key cũ đã được thu hồi; nếu key đã chia sẻ, chủ tài khoản cần thu hồi và tạo key mới.
- **Trạng thái:** làm sạch file mẫu đã hoàn tất; không tuyên bố đã xử lý mọi nơi có thể chứa key.

## Mẫu ghi cho các đợt tiếp theo

### FIX-XXX — Tên thay đổi

- **Ngày / branch / commit hoặc PR:**
- **Nguồn yêu cầu hoặc review:**
- **Hiện tượng và bước tái hiện:**
- **Nội dung cần sửa và lý do:**
- **Nguyên nhân đã xác minh / giả thuyết còn lại:**
- **Căn cứ README, rule, kiến trúc, phân công:**
- **File thêm / sửa / xóa:**
- **Cách khắc phục và tác động tới luồng/bốn chức năng:**
- **Cách bảo toàn tính năng cũ và thay đổi đang có:**
- **Lệnh test, dữ liệu test, kết quả trước/sau và bằng chứng:**
- **Giới hạn, lỗi còn tồn tại, phần chưa kiểm thử:**
- **Trạng thái / người cần review / cách quay lại nếu cần:**

Khi phát hiện kết luận cũ sai, thêm mục đính chính tham chiếu mã cũ và bằng chứng mới; không xóa dấu vết đánh giá trước đó. Không ghi dữ liệu nhạy cảm vào bằng chứng test.


## FIX-004 — Review mẫu trống, trạng thái dữ liệu và dẫn chứng

- **Ngày/branch:** 01/12/2026, `hung/integrate-main-intake`; chưa commit/PR/merge.
- **Yêu cầu:** sửa trực tiếp các vấn đề agent review VN01 nêu, bảo toàn tính năng, ghi nguyên nhân và bằng chứng.
- **Nguyên nhân:** prompt bỏ trường trống; OCR Latin lỗi tiếng Việt; model sao chép/chọn sai nguồn; nhánh clause chỉ có T01–T14 nên mất nhận xét nội dung; UI đồng nhất branch ok với rà soát hoàn tất; phí chưa rõ bị suy thành none.
- **Khắc phục:** data_state additive; recognizer OCR `vi`; đánh số dòng và quote do code lấy; fallback giữ nguyên văn trả nợ ở partial/null; observations có nguồn/điều kiện tách Finding pháp lý; aggregate kiểm lại; ReviewSummary đi hết pipeline/cache/Report/UI; unknown phí; sửa tóm tắt lịch trả, empty state khoản thu và footer.
- **File/thiết kế:** chi tiết nhóm file thêm/sửa và liên kết 4 tính năng trong [báo cáo review](VN01_REVIEW_2026-12-01.md). Không xóa file, không đổi công thức tính, không bật verified, không reset thay đổi có sẵn. Cập nhật data contracts và kiến trúc cùng đợt.
- **Regression tìm được trong quá trình sửa:** guard ngày quá chặt làm mất ngày có dẫn chứng ngắn; chỉnh chỉ lọc trường null không phù hợp. Giữ tương thích ca cấm trả trước hạn. Sửa type hint còn sót trước nghiệm thu. Không thay đáp án tính toán để làm test xanh.
- **Kiểm thử cuối:** 299 backend, 34 frontend passed; build, lint/format, 5 import contracts đạt. API thật VN01/clean/deduction 3/3 đạt, report đọc lại khớp cache và hash. VN01 lãi null, 6 nhận xét có nguồn, review partial; clean/deduction vẫn tính được. [Bằng chứng JSON](../../evaluation/results/vn01_review_2026-12-01.json).
- **Giới hạn:** OCR vẫn sai dấu/chữ, chưa phát hiện đầy đủ các điểm 3.2/3.1/4.1.5/8.2.3; chưa nghiệm thu đầy đủ pháp lý. Chưa test browser/ảnh điện thoại/fallback Groq thực tế. Một lượt trung gian gặp Gemini 503; kết quả cuối không bảo đảm dịch vụ không lỗi lần sau.
- **Phân công:** contracts/pipeline/Report và các điểm nối của Lộc cần Lộc review trước merge. Agent không tự duyệt luật.
- **Trạng thái:** đã sửa và kiểm chứng luồng cùng các ca nêu trên; còn giới hạn nội dung được ghi rõ, không ghi “mọi trường hợp đều đạt”.


## FIX-005 — Review agent 1: nguồn chữ, bằng chứng rỗng và độ đầy đủ

- **Ngày/branch:** 01/12/2026, `hung/integrate-main-intake`; chưa commit/merge.
- **Nguyên nhân:** OCR PP-OCRv6 small thiếu ký tự tiếng Việt, ingest bỏ text layer PDF; validator chỉ kiểm substring cho phép dấu đơn; thiếu coverage theo trang và giải thích cụ thể.
- **Khắc phục:** kiểm chất lượng text layer theo trang, OCR Tesseract vie fast có checksum; giữ PageReading chưa sửa (che PII), kiểm bảo toàn ký tự khi chunking; chặn quote rỗng/không hỗ trợ placeholder; nhận xét vai trò/điều kiện theo nguồn, giải thích và câu hỏi cụ thể; nguồn chính thức để approve_pending_human.
- **Thử nghiệm không đạt đã xử lý:** bản OCR best nhận sai năm trên ảnh clean/deduction; chọn fast từ phép đo ảnh, không sửa năm đoán. Chặn model gán phí bắt buộc thành chi phí có điều kiện. Một lệnh bị chặn do credits duyệt tự động; đã tiếp tục qua đúng cơ chế duyệt khi hoạt động lại.
- **Kiểm thử:** backend 316 tests (xem kết quả cuối), frontend 35 passed, build đạt, Ruff/format và 5 import contracts đạt; API thật PDF VN01 + ảnh VN01 fast + clean + deduction đi hết luồng. [Kết quả JSON](../../evaluation/results/agent1_review_2026-12-01.json).
- **Giới hạn:** ảnh vẫn có OCR sai; đối chiếu pháp lý toàn diện/hiệu lực theo ngày ký chưa được duyệt. Không coi chunk counts hoặc số nhận xét là độ chính xác pháp lý. Chưa browser automation/ảnh điện thoại/fallback Groq thật.
- **File, trước/sau, cách test:** [báo cáo chi tiết FIX-005](AGENT1_REVIEW_2026-12-01.md). Điểm contracts/report/knowledge của Lộc cần Lộc review trước merge. Các bản ghi FIX-004/VN01 trước đây giữ làm lịch sử, không đại diện OCR hiện tại.


## FIX-006 — Ngày lịch, nhánh lựa chọn, trùng và nhiễu báo cáo

- **Ngày/branch:** 01/12/2026, `hung/integrate-main-intake`, chưa commit/PR/merge.
- **Nguyên nhân:** matcher “ngày”/“...” quá rộng; ngữ cảnh dùng cả chunk; nhãn đầu bị áp cho nhiều nhóm; dedup quá phụ thuộc detail_code; hiển thị mọi ô hành chính ngang với nhận xét nghĩa vụ.
- **Khắc phục:** phân loại theo nhãn trường/ngữ cảnh; tách dòng nhiều trường; scope theo bên/nhánh/điều, tiếp trang và reset tại nhóm mới; giữ đủ đoạn nguồn cho model note, gộp trùng theo cùng vị trí/chủ thể/nhánh; nhóm dữ liệu thiếu trong details. Không xóa dữ liệu để giảm số mục.
- **Kiểm thử:** 322 backend và 36 frontend passed; build/lint/format/5 import contracts đạt. API thật PDF VN01/clean/deduction tới Report; có nguồn 3.2 và phản ví dụ người nhận sửa đúng không cảnh báo. [JSON](../../evaluation/results/review2_checks_2026-12-01.json).
- **Nguồn pháp luật:** phát hiện URL Công báo cũ trả thiếu phần, thay bằng đính kèm chính thức; tải/hash thực. BLDS còn text-unverified trong kiểm tra mới; NĐ99 đối chiếu Điều56/57 nhưng chưa duyệt áp dụng/hiệu lực toàn diện. Không bật verified.
- **Bàn giao và giới hạn:** [báo cáo FIX-006](REVIEW2_2026-12-01.md), [Report JSON mới](../../evaluation/results/vn01_review2_report_2026-12-01.json). Chưa browser automation, ảnh điện thoại mới/6ảnh VN01 đợt này; OCR vẫn có thể sai. Cần Lộc review điểm contracts/report trước merge.


## FIX-007 — Phục hồi trích xuất theo trường, không vá theo mẫu VN02

- **Ngày/branch:** 01/12/2026, `hung/integrate-main-intake`; chưa commit/push/merge.
- **Nguyên nhân:** tái hiện VN02 thiếu period trong interest qua hai lượt, toàn DTO bị từ chối. Phát hiện thêm hệ số 150% bị hiểu thành mức phạt độc lập, tín hiệu có quote sai, tiền thiếu thuộc tính trong các mẫu khác.
- **Cách khắc phục:** chuẩn hóa đơn vị đúng quote; chặn hệ số tương đối; sau repair cô lập field sai, giữ OCR/trang/field tốt; phí có nguồn nhưng chưa hợp lệ thành khoản chưa giải thích bắt xác nhận, tín hiệu không rõ giữ phạm vi chưa xác minh. Giữ phần có cấu trúc của cùng request khi lượt repair gặp 502/503/504; không che lỗi key/quota/content. UI hiện recovery, aggregate không phát SAFE khi chưa kiểm đủ.
- **Kiểm thử:** 347 backend + 37 frontend; build/Ruff/5 import contracts đạt. VN02 đến Report, clean/deduction số/hash/cache đúng. 12/14 bộ ảnh qua extraction; HC02 trang gần trắng, FE02 15 trang bị chặn. Có lỗi dịch vụ 503 và Groq 413 ở một lượt nhánh điều khoản FE01, ghi rõ chưa nghiệm thu nhánh này.
- **Báo cáo/file/lý do/giới hạn/cách test:** [FIX007_EXTRACTION_RECOVERY_2026-12-01.md](FIX007_EXTRACTION_RECOVERY_2026-12-01.md). [Bằng chứng](../../evaluation/results/FIX007_2026-12-01.json). Không xóa file nguồn, không đổi công thức, không bật verified. Phần shared contracts/aggregate cần Lộc review.


## FIX-008 — Sửa lỗi từ kiểm toán độc lập

- **Ngày/branch:** 01/12/2026, `hung/integrate-main-intake`; chưa commit/push/merge.
- **Nội dung/lý do:** chặn giá trị trái quote; yêu cầu duyệt lại lịch khi đổi ngày; vô hiệu kết quả retry cũ; tombstone và TTL; bỏ xóa root lúc startup; kiểm trang/quote/citation; độ nhạy phí kết hợp; giới hạn kỳ và hàng đợi; bảo vệ log và headline.
- **Kiểm chứng:** 365 backend test đạt trên source cô lập và repo sau áp dụng; Ruff đạt. Nhóm hồi quy mở rộng 19 test đạt, gồm ca cọc hoàn lại. Không gọi API thật.
- **Luật:** toàn bộ knowledge, Rule, phân công, config và .env giữ nguyên hash so với baseline.
- **Chi tiết, nguyên nhân, cách khắc phục và giới hạn còn lại:** [FIX-008](FIX008_AUDIT_REMEDIATION.md). Chưa hoàn thiện xác minh luật, mọi số cực trị, deadline/ngân sách tổng và hiệu chỉnh lóa bằng ảnh thật.


## FIX009 — 01/12/2026: dữ kiện đầu vào VN02/TEST-001

Chuẩn hóa phí 0 qua extraction/confirm; bảo toàn lãi thỏa thuận cạnh chú thích luật; phát hiện nhãn ô ký lặp; giữ quy tắc trả nợ và dữ liệu một phần; bổ sung metadata cấu trúc tài liệu và UI xác nhận; chặn tính giải ngân nhiều đợt chưa biểu diễn được. Backend 392 passed, frontend 38 passed, build và Ruff đạt. Chưa test provider thật. Các phần thuộc Lộc và giới hạn được ghi rõ trong [FIX009_INTAKE_SEMANTICS.md](FIX009_INTAKE_SEMANTICS.md).

## 2026-12-02 — FIX010 OCR timeout

Giảm yêu cầu OCR còn text-only, thêm Groq dự phòng cho luồng đọc, log chẩn đoán timeout an toàn, và sửa cảnh báo nền giấy trắng. Lý do, file và giới hạn: [FIX010_OCR_TIMEOUT.md](FIX010_OCR_TIMEOUT.md).

## 2026-12-02 — FIX011 xác nhận và bằng chứng

Sửa số–chữ do dấu câu, chặn liên kết khoản tiền sai, bao phủ fee_amount 0đ, loại tổng lãi không có bằng chứng trong trường, bổ sung ngữ cảnh loại tài sản và Việt hóa UI. Xem [FIX011_CONFIRMATION_EVIDENCE.md](FIX011_CONFIRMATION_EVIDENCE.md).

## 2026-12-02 — Chuẩn bị cấu hình Fosta

- Nội dung: bổ sung FOSTA_BASE_URL, FOSTA_JSON_MODE; thêm fosta:gpt-6.2-sol cuối chuỗi Gemini → Groq trong .env.example và cấu hình local .env; giữ nguyên key đã có. Model là ví dụ từ preset của repo, chưa xác nhận quyền tài khoản.
- Lý do: provider Fosta đã có adapter tương thích Chat Completions, chỉ thiếu cấu hình sử dụng.
- Công cụ: scripts/check_fosta.py mặc định kiểm tra offline; --list-models gọi danh sách model; --live gọi thử JSON văn bản nhỏ, có thể tiêu thụ hạn mức/phí nhà cung cấp. Không gửi hợp đồng hoặc in key.
- Kiểm chứng: script offline chạy được, báo thiếu FOSTA_API_KEY ở cả hai nhóm đúng với cấu hình hiện tại; git diff --check đạt; .env vẫn được ignore. Chưa gọi API Fosta thật.
- Phạm vi: không đổi luật, pipeline, schema nghiệp vụ hoặc giao diện. OCR transport hiện gửi văn bản; test JSON không chứng minh đọc ảnh hay phân tích hợp đồng chính xác.
- Cách dùng: điền key tại .env, chạy script kiểm tra, kiểm tra model ID trong tài khoản nếu bị từ chối, khởi động lại backend. Không sao chép đè .env đang có bằng .env.example.


## 2026-12-02 - Fosta priority

- Request: prioritize Fosta, then Gemini, then Groq.
- Changed VISION_LLM and TEXT_LLM ordering in .env.example and local .env; kept model IDs and credentials unchanged.
- Validation: both chains have the requested order. No API calls made. Restart backend to load the new order.


## 2026-12-02 - Merge main into Hung branch

- Main: 41450c3; merge commit: 32e977e; target: hung/integrate-main-intake.
- Backup: backup/hung-before-main-20261202; local Fosta changes also retained in stash.
- Resolved .env.example conflict: retained existing OCR transport/provider model choices and imported FOSTA_TIMEOUT_S=240 in the template. Restored local Fosta -> Gemini -> Groq order after merge. Local .env and credentials were not modified.
- Imported provider timeout/max_tokens options, non-third-party payee field normalization, dotenv inline comments, tests and Loc problem notes. Removed trailing whitespace only in the imported notes.
- Validation: backend 414 passed (2 pre-existing serializer warnings), frontend 39 passed (React Router future warnings), TypeScript/Vite build passed, Ruff passed. No real API calls.
- Merge completed locally; not pushed to GitHub. Generated evaluation JSON files retained locally.


## 2026-12-02 — XAI đầu vào đợt 1 (Hưng)

- Nội dung: nguồn gốc từng trường, tách giá trị gốc/đã sửa, lịch sử xác nhận có giới hạn, giải thích phạm vi, UI mở câu nguồn và trang.
- Lý do: người dùng cần phân biệt dữ liệu có trong hợp đồng với giá trị tự sửa/suy ra; tránh hiểu nguồn cũ là bằng chứng cho giá trị mới.
- Khắc phục: dùng chung selected() cho preview/confirm, không gửi lại confirmed thành overrides khi mở lại; metadata gắn đúng phiên bản/hash và không tham gia tính toán.
- Giới hạn: context cấp trường, chưa xác minh riêng từng component; trace tính toán/pháp lý và ReportScreen thuộc Lộc. Không gọi API thật. Chi tiết file, cách test và các phần chưa triển khai: XAI_INTAKE_V1.md.

- Kiểm chứng XAI: backend 429 passed; frontend toàn bộ 42 passed trước test cuối, hai suite liên quan 19 passed sau thay đổi cuối; TypeScript/Vite build và Ruff passed; 5 quy tắc import kiến trúc đạt, 0 vi phạm; git diff --check đạt.
- Sửa bổ sung: khi đổi loại bên cho vay, ẩn lý do phân loại cũ trong lúc chờ preview mới; test mở lại phiên xác nhận giữ giá trị đã lưu và không gửi overrides giả. Không gọi API thật; chưa commit/push XAI.

## 2026-12-02 — Vision + XAI theo trang

- Nội dung: thêm vision_pages hai bước, schema trang, prompt đọc + facts, nguồn Vision trong XAI, budget/fallback/replay và script kiểm tra cấu hình/probe opt-in.
- Lý do: giảm phản hồi khổng lồ khi đọc nhiều ảnh, giữ thứ tự nguồn và biết provider thực đọc mỗi trang.
- Lỗi tìm thấy trong kiểm thử: redact PII làm hỏng hash ảnh; chỉ che văn bản nguồn, giữ metadata kỹ thuật và kiểm lại hash 64 ký tự.
- Giữ nhánh OCR và key/.env hiện có; không sửa rule pháp lý hoặc công thức. Tài liệu chi tiết: VISION_XAI_PAGES.md.

- Kiểm chứng cuối: 446 test backend đạt (2 warning cũ); frontend toàn bộ 43 đạt, suite XAI cuối 4 đạt; build, Ruff, 5 quy tắc import và diff check đạt. Chưa gọi API thật, chưa đổi .env hoặc push.

- Đóng gói đợt Vision thành commit riêng sau e07b5d1; báo cáo độc lập: BAO_CAO_VISION_XAI_2026-12-02.md. Giữ nguyên báo cáo XAI đợt trước và các JSON đánh giá cũ tại local.


## 2026-12-02 — UI/UX tải hợp đồng và báo cáo

- Nội dung: bố cục upload hai cột; báo cáo dạng ô chủ đề; theme nâu/trắng ngà/đen; danh sách tệp gọn; tiến trình có giai đoạn thật và thời gian đã chờ.
- Lỗi sửa: lỗi hệ thống màu đỏ; nhãn trường kỹ thuật; lựa chọn khoản tiền khó hiểu; nút khóa không nêu lý do/không dẫn tới mục thiếu; khối ghi chú rỗng; thử lại xác nhận có thể reset edits. Trong lúc triển khai, test bắt được cảnh báo bản sửa lặp, đã gộp lại.
- Cách khắc phục: error helper tiếng Việt, pending links có focus, giữ edits khi kiểm tra lại, AnalysisProgress nhận callback thực, không tạo %/kết luận/phí mới; Report vẫn là DTO duy nhất.
- Kiểm chứng: 49/49 frontend tests; TypeScript/Vite build đạt; Edge headless 1440/1024/768/390 px không tràn ngang hoặc pageerror trong các ca fixture. Màn confirm thêm kiểm tra 1440/390 px và focus. Không gọi API AI thật.
- Giữ backend, luật, schema, provider và .env; báo cáo/khung Lộc được sửa theo yêu cầu trực tiếp để Lộc review. Chưa đo token/latency thực của provider.
- Báo cáo riêng: BAO_CAO_UI_UX_2026-12-02.md; harness tái chạy: frontend/tests/browser/workspace-check.cjs. Chưa commit/push đợt UI.


## 2026-12-02 — Sửa sau review PR #11

- Nội dung: gỡ engine OCR local, giữ PDF text; Vision theo trang có song song giới hạn, cache thuộc Session, TEXT_LLM riêng cho facts, che PII trước facts/feedback; budget khóa đồng thời, đếm schema fallback, timeout theo deadline, giữ kết quả đã hoàn tất; metadata reader_metrics/cache_hit.
- Lý do: tránh đọc lặp, bỏ kết quả đã trả tiền, gửi PII thừa và vượt giới hạn request; giữ bằng chứng/XAI, schema và thứ tự trang.
- Lỗi hồi quy trong triển khai: test giả lập còn dựa cấu hình LLM động và ghi replay không điều kiện; chuyển sang ExtractionConfig và synthetic recording opt-in; test cũ engine OCR được chuyển sang Vision/PDF/safety.
- Kiểm chứng: backend toàn bộ 441 đạt; frontend 49 đạt; build/lint/schema đạt; 5 quy tắc import kiến trúc giữ, 0 vi phạm. Không gọi API thật. API benchmark và thống nhất telemetry A1/A2 với Lộc còn riêng.
- Báo cáo: BAO_CAO_VISION_HARDENING_2026-12-02.md. Chưa commit/push.


## 02/12/2026 — Sửa trạng thái và UX bước xác nhận

Đã sửa reset xác nhận, giữ lựa chọn theo nhánh, gom sửa/xác nhận, bổ sung lịch trả và phí, review theo trường, lưu bản nháp phiên với revision. Xem [báo cáo riêng](BAO_CAO_CONFIRM_UX_2026-12-02.md) cho nguyên nhân, cách sửa, kiểm thử và giới hạn.


## 02/12/2026 — TEST-001 lỗi đọc hợp đồng

Tái hiện AttributeError do timeout SDK là số; sửa chung Chat Completions/Responses. Kiểm tra dữ liệu số trước Decimal, bổ sung mã chẩn đoán an toàn, ưu tiên lớp chữ PDF đạt kiểm tra. API thật vẫn bị timeout/HTTP 413/lỗi kết nối; chưa ghi nhận end-to-end thành công. Xem [báo cáo riêng](BAO_CAO_TEST001_EXTRACTION_2026-12-02.md).


## 02/12/2026 — Làm rõ hai khoản chặn bước xác nhận

- Nội dung: lỗi có ID/field, bỏ thông báo trùng, gợi ý liên kết được server kiểm tra,
  thao tác chủ động xác nhận phí 0, hiển thị trang nguồn recovery, kiểm tra lại xác nhận suy ra.
- Lý do: checkbox cuối trang không giải quyết u1/u2, nhưng UI chưa chỉ rõ cách hoàn thành.
- Cách khắc phục: giữ kiểm tra server, hướng dẫn ngay tại từng khoản, không tự bỏ khoản thu.
- Kiểm chứng và hướng dẫn: [Báo cáo](BAO_CAO_CONFIRM_AMOUNTS_2026-12-02.md).


## 02/12/2026 — Đưa khoản tiền chưa giải thích lên đầu màn xác nhận

- Nội dung: chuyển toàn bộ nhóm unaccounted_amounts (bao gồm u1/u2 khi có) ngay
  dưới tiêu đề, hướng dẫn và số mục cần xử lý, trước các trường số liệu chính.
- Lý do: người dùng dễ bỏ sót các khoản chặn bước báo cáo khi chúng nằm cuối trang.
- Cách thực hiện: di chuyển nhóm UI hiện hữu, giữ ID, state, kiểm tra server và
  các lựa chọn; không tạo ô u1/u2 cố định cho hợp đồng không có khoản chưa rõ.
- Note theo thứ tự: xử lý khoản chưa rõ → kiểm tra/sửa/xác nhận số liệu và phí →
  kiểm tra phần suy ra/cảnh báo, tích ô cuối và xác nhận. Nếu trường đích sai/thiếu,
  hướng dẫn sửa trường rồi quay lại liên kết, tránh tạo ngõ cụt thao tác.


## 02/12/2026 — Logo CVfy ở đầu trang và tab trình duyệt

- Thêm ảnh gốc do người dùng cung cấp: frontend/public/brand/logocvfy.jpg.
- BrandLogo dùng chung cho SiteHeader và AppShell, giữ liên kết về trang chủ,
  tên truy cập cho trình đọc màn hình và kích thước responsive.
- Favicon SVG dùng viewport phần tay ký, nhúng nguyên ảnh gốc để không phụ thuộc
  tải ảnh ngoài; index.html khai báo biểu tượng tab. Không vẽ lại hoặc sửa pixel logo.
- Điều chỉnh khoảng cách header màn nhỏ để logo và nút chính không chen lấn.
- Thay đổi chỉ ở giao diện, không thay đổi pipeline/API/quy tắc hợp đồng.
- Kiểm chứng: production build đạt; Edge headless tải logo ở trang chủ/upload tại 320, 390, 1440 px, không tràn ngang hoặc lỗi JavaScript; SVG favicon tải và giải mã được. Đã kiểm tra ảnh chụp header desktop/mobile và favicon.


## 02/12/2026 — Ảnh minh họa bên phải phần giới thiệu trang chủ

- Người dùng gọi tên chen.pdf; file thực tế tìm thấy là Downloads/chen.jpg.
  Dùng nguyên ảnh bắt tay bên hợp đồng, lưu public/images/contract-handshake.jpg.
- HomeHero có hai cột nội dung/ảnh trên desktop; một cột ở màn <=900px.
  Ảnh giữ tỷ lệ, có kích thước khai báo và alt, không phải dữ liệu báo cáo mẫu.
- Viền và bóng theo token nâu/trắng hiện có. Hiệu ứng xuất hiện một lần,
  nâng nhẹ ảnh/nút/thẻ khi hover; tắt chuyển động khi prefers-reduced-motion.
- Giữ nguyên CTA, quyền riêng tư, luồng upload/confirm/report và các quy tắc nghiệp vụ.
- Kiểm chứng: production build đạt; Edge headless kiểm tra 1440/1024/768/390/320 px, ảnh tải đúng, desktop hai cột/mobile xếp dọc, không tràn ngang hoặc lỗi JavaScript; reduced-motion tắt animation, CTA chuyển được tới /upload. Đã xem screenshot desktop/mobile.

### 2026-12-02 — Nền trắng xám
- Yêu cầu: đổi tông nền sang trắng xám.
- Cách sửa: đồng bộ token trong Design.md và tokens.css; nền app xám nhạt, thẻ trắng, vùng trích dẫn và viền xám. Khung ảnh và khối kêu gọi hành động trang chủ dùng cùng hệ màu.
- Giữ màu nâu thương hiệu cho logo/nút và các màu trạng thái cảnh báo; không thay đổi luồng xử lý dữ liệu.

- Kiểm tra: production build thành công; trình duyệt desktop 1440px/mobile 390px nhận nền RGB(245,246,248), không tràn ngang và không có lỗi JavaScript.


### 2026-12-02 — Thu gọn trang chủ và hướng dẫn xác nhận
- Theo yêu cầu mới: thay ba liên kết điều hướng bằng About this ▾; logo trang chủ và nút About this mở cùng hộp thông tin, đóng bằng nút Đóng, Escape hoặc nền ngoài. Hai khối giới thiệu không hiện ở nội dung chính; giữ Cách hoạt động và nút bắt đầu.
- Bỏ ba ví dụ trong thẻ tính năng. Luồng trình duyệt → máy chủ → AI trong About this có ảnh brw.jpg, logocvfy.jpg, rb.jpg do người dùng cung cấp (giữ nguyên ảnh).
- Đổi khẩu hiệu cố định ở màn thao tác thành lời nhắc khi bắt đầu điền/chọn, không chiếm focus, có nút đóng và tự ẩn sau 7 giây. Bỏ dòng chú thích phiên phía dưới nút tải lên theo yêu cầu.
- Màn xác nhận hiển thị Khoản 1, Khoản 2… theo thứ tự tài liệu ở tiêu đề và nút chuyển mục. Giữ nguyên ID nội bộ, quyết định xác nhận và payload API; không đổi quy tắc nghiệp vụ.
- Kiểm chứng: 55/55 frontend tests đạt; sau khi bổ sung kiểm thử nhãn và chuyển mục đã chạy lại 21/21 upload-confirm tests đạt (bao gồm giữ ID trong payload). Production build cuối cùng đạt. Browser Edge headless ở 1440/390/320px: About this đóng/mở và trả focus đúng, đủ 3 ảnh, không tràn ngang; lời nhắc một lần tự ẩn, không thay đổi lựa chọn; không lỗi JavaScript. git diff --check không phát hiện lỗi whitespace. Không gọi API AI trong đợt kiểm tra UI này.


### 2026-12-02 — Animation Cách hoạt động
- Thêm khung ảnh minh họa chuyển mờ/trượt nhẹ theo ba bước mỗi 4,5 giây, đồng bộ bước được đánh dấu. Có thể chọn bước trực tiếp và tạm dừng/tiếp tục; chọn thủ công sẽ dừng tự chuyển để đọc.
- Tạm ngưng khi rê chuột/đặt focus vào nội dung, ngoài vùng nhìn hoặc tab bị ẩn; không tự chạy hay chuyển động khi bật giảm chuyển động. Khung ảnh cố định để tránh xô lệch bố cục.
- Gỡ khối CTA cuối trang theo ảnh người dùng đánh dấu; giữ nút bắt đầu ở hero/header. Thu khoảng trống trước footer. Không thay đổi dữ liệu hay luồng phân tích.
- Kiểm chứng: production build đạt; Edge headless xác nhận tự chuyển ảnh, tạm dừng/tiếp tục, chọn bước, ngừng khi hover và chế độ giảm chuyển động. Desktop 1440px/mobile 390px và 320px không tràn ngang, không lỗi JavaScript; khối CTA cuối đã không còn render. Kiểm tra này không gọi API AI.


### 03/12/2026 — Sửa tràn popover, ngữ cảnh khoản tiền và trình bày giải thích
- Khung đăng nhập/tài khoản kế thừa nowrap từ toolbar: cho xuống dòng, co nội dung flex/grid, bọc chuỗi dài và cuộn khi màn thấp.
- Ngữ cảnh khoản tiền bị cắt giữa từ vì lấy cố định 45 ký tự hai phía. Thay bằng ranh giới câu/dòng, giữ dấu chấm trong số và mệnh đề sau dấu chấm phẩy, không xóa ký tự nguồn hay thay đổi số liệu. Các phiên trích xuất mới dùng cách lấy ngữ cảnh này.
- Giải thích từng trường được gom vào các ô vàng theo từng ý, kèm logo CVfy phía trên bên trái; giữ nguyên giá trị gốc/hiện tại và bằng chứng.
- Riêng mục Dịch vụ AI đọc ảnh dùng logo CVfy; hai ảnh luồng dữ liệu còn lại giữ nguyên.
- Kiểm chứng: build thành công; 11/11 test backend (ngữ cảnh và extraction), 31/31 test frontend (XAI, xác nhận, lịch sử) đạt. Edge headless kiểm tra khung đăng nhập tại 1440/390/320px không tràn, thẻ giải thích tại 900/320px, logo AI đúng; không lỗi JavaScript. Kiểm thử dùng dữ liệu mô phỏng, không gọi API AI. Phiên cũ giữ ngữ cảnh đã lưu; cần tạo lượt phân tích mới để nhận cách lấy câu đã sửa.
