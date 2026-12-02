# ConstractVerify: Phân công và quy ước làm việc nhóm

- Ngày: 27/11/2026
- Nhóm: **Lộc** (Software Engineering) · **Hưng** (Computer Vision)
- Tài liệu liên quan: `ConstractVerify_Rule.md` (yêu cầu), `ConstractVerify_Kien_truc_va_cau_truc_repo.md` (kiến trúc, repo), `Design.md` (UI, bản 2.2: web app desktop, tải tệp lên; quyết định đã chốt ở §0, §0.1, §15.2)
- Cách làm: chạy **local** trên máy; làm xong module nào thì làm UI cho phần đó để test thủ công ngay.

---

## 1. Nguyên tắc chia việc

Chia theo **ranh giới dữ liệu**, không theo frontend/backend:

> **Hưng:** từ ảnh → **dữ liệu đã được tin cậy** (quét, trích xuất, phân loại, xác nhận).
> **Lộc:** từ dữ liệu tin cậy → **kết luận** (tính toán, phân tích, RAG, báo cáo) + khung hệ thống.

Mỗi người làm cả backend lẫn UI của phần mình. Hai người chỉ gặp nhau ở **điểm bàn giao** (mục 3) và các **file dùng chung** (mục 4).

---

## 2. Phân công chi tiết

### 2.1 Hưng: quét, trích xuất, bảo đảm dữ liệu

| Hạng mục | Nội dung |
|---|---|
| `modules/ingest/` | Nhận ảnh/PDF; chuyển PDF thành ảnh (`pymupdf`); xoay theo EXIF; đọc HEIC (`pillow-heif`); nén ảnh; kiểm tra độ nét (Laplacian), lóa; giới hạn số trang và dung lượng |
| `modules/extraction/` | Prompt Vision LLM (`prompts/extract.v*.md`); parse output theo schema; hậu xử lý: `vn_money.py` (đọc "10tr", "1.000.000.000đ", "mười triệu đồng", "2.000đ/triệu/ngày"), so số với chữ, `coverage.py` (số tiền chưa được giải thích → `unaccounted_amounts`), danh sách `missing` |
| `modules/classify/` | Bảng quyết định: có phải hợp đồng vay không, bên cho vay thuộc loại nào, `in_scope` / `out_of_scope` / `needs_verification` |
| `modules/confirm/` (backend) | Nhận chỉnh sửa của người dùng; kiểm tra chéo phía server; suy ra `amount_received` khi thiếu; mở rộng `schedule_rule` thành lịch trả; tạo `ConfirmedLoanInfo` có `version` + `hash` |
| `platform/llm/providers/` | Bản cài đặt gọi Vision LLM thật (theo interface `LLMClient` do Lộc dựng) |
| `knowledge/lexicon/` | `money_labels.yaml` (tên khoản tiền thường gặp: "phí hồ sơ", "phí thẩm định", "tiền giữ chỗ"…); `money_units.yaml` (đơn vị tiền cho regex quét số tiền: đ, đồng, VND, tr, triệu, nghìn, k…); `pii_patterns.yaml` (mẫu nhận diện số CCCD/CMND, số điện thoại để che, Data_Contracts §4.5) |
| `knowledge/scope.yaml` | Từ khóa cho từng `SignalCode` (Data_Contracts §1) + bảng phạm vi. **Hưng viết, Lộc duyệt nội dung** vì phần này mang tính pháp lý |
| `knowledge/templates/extraction.vi.yaml` | Câu hiển thị cho các mã do module của Hưng sinh ra: `missing[].impact_code`, `inconsistencies[].detail_code`, `Classification.reason_codes`. Lộc duyệt các câu có nội dung pháp lý |
| `knowledge/glossary/confirm.vi.yaml` | Thuật ngữ hiện trên ScanScreen/ConfirmScreen ("tiền thực nhận", "khấu trừ", "giải ngân"…). Lộc duyệt |
| Frontend | **PR đổi tên trước** (Design D10): `ScanScreen` → `UploadScreen`, `/scan` → `/upload` (giữ chuyển hướng), bỏ `capture="environment"`. **Thêm dependency frontend** trong một PR (Design §15.2 X7). `UploadScreen` (tải tệp lên, sắp thứ tự, chọn loại bên cho vay, cảnh báo ảnh mờ; không nhận `.docx`, D13), `ConfirmScreen` (chia đôi: ảnh trang gốc + số liệu, tô màu trường thiếu / tin cậy thấp / suy ra, xác nhận bản chất khoản tiền), `DocumentViewer` dùng chung (Lộc dùng lại ở màn Kết quả). Tất cả là P0 (Design §0.1) |
| Dữ liệu và đánh giá | Bộ ảnh test: in hợp đồng mẫu rồi chụp lại trong nhiều điều kiện (nghiêng, thiếu sáng, lóa, viết tay); `expected.json` phần trích xuất; đo **độ đúng từng trường** |

### 2.2 Lộc: xử lý, phân tích, RAG, khung hệ thống

| Hạng mục | Nội dung |
|---|---|
| Khung (ngày 1–2) | Khởi tạo repo; `pipeline/` (máy trạng thái phiên, điều phối, chạy nền); `api/`; `platform/storage/` (phiên trong RAM, TTL); `platform/llm/` (interface `LLMClient` + `fake` + `replay`); `platform/knowledge/` (loader + kiểm tra chéo); khung frontend (Vite, router, API client, sinh type từ OpenAPI) |
| `modules/rule_engine/` | Dòng tiền; `legal_rate`, `economic_rate` (bisection trên `Decimal`); các check: trần lãi, vùng xám, lãi phạt, nội dung bắt buộc, chênh lệch gốc, khoản tiền chưa rõ |
| `modules/clause_analysis/` | Retriever (lọc metadata); prompt LLM #2; cache; chạy nền sau `classify` |
| `modules/aggregate/` | Gộp trùng, xử lý xung đột, kiểm chứng finding, kết luận tổng |
| `modules/explain/` | Template theo mã bẫy, dựng trích dẫn từ `chunk_id`, LLM #3 tùy chọn |
| `modules/output_guard/` | Kiểm số, trích dẫn, từ phủ định, cụm từ cấm, disclaimer; thay đoạn lỗi bằng template |
| `knowledge/` (phần pháp lý và kết luận) | `rules.yaml`, `traps.json` (gồm `max_type`, `rate_related`, `applies_to`), `legal_chunks.jsonl`, `SOURCES.md`; `templates/findings.vi.yaml`, `verdicts.vi.yaml`, `assumptions.vi.yaml` (câu cho `trap_code`, `rule_id`, `verdict_reason_code`, `AssumptionCode`); `glossary/legal.vi.yaml` (thuật ngữ pháp lý trên ReportScreen); `docs/TrapCheck.md`. Duyệt `scope.yaml`, `templates/extraction.vi.yaml`, `glossary/confirm.vi.yaml` |
| Xác minh pháp lý | Tra nguồn chính thức cho mọi quy tắc trong `rules.yaml` và đoạn luật trong `legal_chunks.jsonl` (gồm NQ 01/2021, NQ 01/2019, Đ.418, Đ.466 BLDS); ghi `verified_by`, `verified_date`, `SOURCES.md` |
| Frontend | Khung app (`AppShell`, header, `Stepper`) · `ReportScreen` (kết luận tổng, thẻ finding, bảng tính, trích dẫn, glossary, nút "Xóa dữ liệu") · `HomeScreen` bản gọn: **P0** · `DashboardScreen` (lịch sử cục bộ, D12), Báo cáo mẫu (`make sample-report` từ `case02_deduction`), trang Quyền riêng tư / Phiên hết hạn / 404: **P1** (Design §0.1, §9.4–§9.7) |
| Đánh giá | `expected.json` phần phân tích; đo recall theo mã bẫy, tỷ lệ báo oan, grounding; `evaluation/run.py` |

### 2.3 Về khối lượng

Phần của Lộc **nhiều module hơn**, nhưng phần lớn là code tất định và dễ test bằng fixture. Phần của Hưng **ít module hơn**, nhưng tốn thời gian chỉnh prompt, xử lý ảnh khó và làm bộ dữ liệu. Nếu một bên trễ, xem phương án cắt ở mục 8.

---

## 3. Điểm bàn giao

### 3.1 Object bàn giao

| Object | Người tạo | Người dùng | Ghi chú |
|---|---|---|---|
| `Classification` | Hưng (`classify`) | Lộc (`rule_engine`, `clause_analysis`) | Quyết định bộ luật áp dụng |
| `ExtractionResult.clauses` | Hưng (`extraction`) | Lộc (`clause_analysis`, `aggregate`) | Văn bản điều khoản có `clause_id`, `page` |
| `ConfirmedLoanInfo` | Hưng (`confirm`) | Lộc (`rule_engine` trở đi) | Dữ liệu đã xác nhận, dùng để tính |

### 3.2 Chữ ký hàm (chốt ngày 1)

`pipeline` gọi các hàm này trực tiếp, không qua API:

```python
# Hưng
ingest.run(files: list[UploadedFile], order: list[int]) -> PageSet
extraction.run(pages: PageSet, llm: LLMClient, kb: KnowledgeBase, *,
               config: ExtractionConfig | None = None,  # transport, ngân sách, số trang song song
               facts_llm: LLMClient | None = None,      # vision_pages: chuỗi TEXT_LLM cho bước dữ kiện
               cache: ReadingCache | None = None) -> ExtractionResult  # cache đọc trang của phiên
classify.run(extraction: ExtractionResult, user_lender_kind: LenderKind, kb: KnowledgeBase) -> Classification
confirm.run(extraction: ExtractionResult, classification: Classification,
            edits: ConfirmEdits, previous: ConfirmedLoanInfo | None, *,
            preview: bool = False) -> ConfirmedLoanInfo   # preview=True: trả ConfirmView, không lưu

# Lộc
rule_engine.run(confirmed: ConfirmedLoanInfo, classification: Classification,
                kb: KnowledgeBase) -> tuple[CalculationResult, list[Finding]]
clause_analysis.run_detailed(clauses: list[Clause], classification: Classification,
                             llm: LLMClient, kb: KnowledgeBase, *,
                             use_cache: bool = False) -> ClauseReviewResult
clause_analysis.run(...) -> list[Finding]   # bản tương thích, gọi run_detailed
aggregate.run(rule_findings: list[Finding],
              clause_findings: ClauseReviewResult | list[Finding] | None,
              calc: CalculationResult | None,    # None khi out_of_scope
              classification: Classification, extraction: ExtractionResult,
              kb: KnowledgeBase, clause_status: BranchStatus | None = None) -> AggregatedResult
explain.run(aggregated: AggregatedResult, calc: CalculationResult | None,
            kb: KnowledgeBase, llm: LLMClient | None) -> ReportDraft
output_guard.run(draft: ReportDraft, aggregated: AggregatedResult,
                 calc: CalculationResult | None, confirmed: ConfirmedLoanInfo | None,
                 kb: KnowledgeBase) -> Report
chat.run(question: str, history: list[ChatTurn], report: Report,
         confirmed: ConfirmedLoanInfo | None, clauses: list[Clause],
         kb: KnowledgeBase, llm: LLMClient) -> tuple[str, list[ChatCitation], ChatOutcome]
```

Cập nhật 02/12/2026: đồng bộ với code sau PR #10, PR #11 và nhánh `fix/known-issues`
(V5 trong `docs/Loc/LOC_REVIEW_2026-11-28.md`).

Muốn đổi chữ ký thì báo người còn lại và sửa trong cùng một PR (pull request, yêu cầu gộp code).

### 3.3 Fixture: hợp đồng giữa hai người

Thư mục `backend/tests/fixtures/cases/<case_id>/`:

```
case01_khau_tru_phi_ho_so/
├── images/                      # ảnh hợp đồng (Hưng chụp)
├── extraction.json              # ExtractionResult ĐÚNG (viết tay, Hưng chịu trách nhiệm)
├── classification.json          # Classification ĐÚNG
├── confirmed.json               # ConfirmedLoanInfo ĐÚNG sau khi xác nhận
└── expected_analysis.json       # legal_rate, trap_codes, verdict ĐÚNG (Lộc chịu trách nhiệm)
```

- **Ngày 1** cùng viết tay 3–5 case. Gợi ý: 1 hợp đồng sạch, 1 khấu trừ phí hồ sơ, 1 lãi theo ngày / góp ngày, 1 thiếu thông tin, 1 ngoài phạm vi (công ty tài chính hoặc mua trả góp).
- **Lộc** phát triển toàn bộ phần sau dựa trên `confirmed.json`, không cần chờ Vision chạy được.
- **Hưng** lấy `extraction.json` làm **đáp án**: output thật từ `images/` phải khớp file này.
- Thêm case mới thì thêm cả thư mục. Đổi schema thì sửa mọi fixture trong cùng PR.

### 3.5 Knowledge dùng chung và phụ thuộc chéo

**Nguyên tắc:** phần knowledge nào phục vụ module của ai thì người đó viết và giữ. **Module sinh ra mã nào thì người làm module đó viết câu hiển thị cho mã đó.** Phần có nội dung pháp lý thì Lộc duyệt.

| Dữ liệu | Người giữ | Người dùng | Quy tắc |
|---|---|---|---|
| `product_rules.yaml` → dữ liệu cần để phân tích | Hưng; Lộc tích hợp loader | Hưng (`postprocess` sinh `missing`) | Quy tắc sản phẩm, không phải căn cứ pháp lý |
| `traps.json` → `applies_to` | Lộc | dùng enum `LenderKind` mà `classify` (Hưng) xuất ra | Enum nằm trong `contracts/`, đổi qua PR có người kia duyệt |
| `Classification.reason_codes` | Hưng | Lộc (báo cáo ❓ khi ngoài phạm vi) | Thêm mã mới thì thêm câu vào `extraction.vi.yaml` trong cùng PR |
| `glossary/confirm.vi.yaml`, `glossary/legal.vi.yaml` | Hưng / Lộc | cả hai màn hình | Một thuật ngữ chỉ nằm ở một file; trùng thì app không khởi động |

`platform/knowledge` (Lộc) kiểm tra lúc khởi động: mọi mã có thể sinh ra (`impact_code`, `detail_code`, `reason_codes`, `trap_code`, `rule_id`, `verdict_reason_code`, `AssumptionCode`) đều có câu trong `templates/`. Thiếu thì app không khởi động, nên lỗi lộ ra ngay ở người thêm mã.

### 3.4 Chế độ chạy để làm độc lập

| Biến | Giá trị | Dùng khi |
|---|---|---|
| `EXTRACTION_MODE` | `fixture` | Lộc test luồng phía sau: trả `extraction.json` theo tên ảnh, không gọi Vision |
| | `real` | Chạy Vision LLM thật |
| `LLM_PROVIDER` | `fake` / `real` / `replay` | `fake` cho test tự động; `replay` cho demo dự phòng |

---

## 4. File dùng chung và quyền sửa

| File / thư mục | Chủ | Quy tắc |
|---|---|---|
| `backend/app/contracts/` | **Cả hai** | Chỉ sửa qua PR, người kia phải duyệt (xem mục 5.1) |
| `backend/app/main.py` | Lộc | Hưng chỉ thêm 1 dòng `include_router(...)` cho router của mình |
| `backend/app/pipeline/` | Lộc | Hưng không sửa; cần thay đổi thì báo |
| `backend/app/api/routes/` | Theo route | `pages.py`, `extraction.py`, `confirm.py`: Hưng · `sessions.py`, `report.py`: Lộc |
| `knowledge/scope.yaml`, `knowledge/lexicon/`, `knowledge/templates/extraction.vi.yaml`, `knowledge/glossary/confirm.vi.yaml` | Hưng | Lộc duyệt `scope.yaml`, các câu có nội dung pháp lý trong `extraction.vi.yaml` và `confirm.vi.yaml` |
| `knowledge/` còn lại | Lộc | Thay đổi các mục trong mục 3.5 phải báo Hưng |
| `frontend/src/components/common/` | Cả hai | Ai cần trước thì làm trước, theo `Design.md`, người kia duyệt |
| `frontend/src/i18n/vi.ts` | Cả hai | Chia theo nhóm khóa: `upload.*` (trước đây `scan.*`), `confirm.*` (Hưng) · `report.*`, `common.*`, `home.*`, `dashboard.*`, `privacy.*` (Lộc) |
| `Design.md` | Cả hai | Chốt ngày 1 |
| `pyproject.toml`, file lock, `package.json` | Cả hai | Mỗi lúc chỉ một người thêm thư viện; xung đột file lock thì tạo lại bằng lệnh, không sửa tay |

---

## 5. Quy ước chung

### 5.1 `contracts/` (dữ liệu giữa các module)

- **Chỉ thêm trường, có giá trị mặc định.** Không đổi tên, không đổi nghĩa trường cũ.
- Bắt buộc đổi thì tăng `schema_version` và sửa fixture trong cùng PR.
- Model Pydantic để `extra="forbid"`, để trường lạ bị báo lỗi ngay thay vì bị bỏ qua.

### 5.2 Đơn vị và kiểu dữ liệu

| Loại | Quy ước | Lý do |
|---|---|---|
| Tiền | `int`, đơn vị **đồng** | Tiền Việt không có đơn vị lẻ; Python `int` không giới hạn độ lớn (vay tỷ đồng vẫn đúng) |
| Phép tính có lãi suất / tỷ lệ | `Decimal`; chỉ làm tròn về đồng ở bước cuối | Tránh sai lẻ của `float` |
| Lãi suất | `Decimal` dạng tỷ lệ: `0.2` = 20% | Không lưu dạng `20` để tránh nhầm |
| Kỳ hạn | enum `day` / `week` / `month` / `year` | Có `week` cho góp tuần |
| Ngày | ISO `YYYY-MM-DD` | |
| Sau này dùng DB hoặc ngôn ngữ khác | Tiền lưu kiểu **64-bit** (`BIGINT`, `long`) | `int` 32-bit chỉ tới khoảng 2,1 tỷ, sẽ tràn với khoản vay vài tỷ |
| **Cấm** | `float` cho tiền | |

Parse số tiền theo quy ước Việt Nam: **dấu chấm phân cách hàng nghìn, dấu phẩy là thập phân**. Số tiền ngoài khoảng hợp lý (ví dụ ≤ 0 hoặc > 100 tỷ) phải đánh dấu để người dùng xác nhận.

### 5.3 Ranh giới code

- Mỗi module chỉ lộ ra hàm `run(...)` trong `service.py`. **Module không import lẫn nhau**; thứ tự chạy chỉ nằm trong `pipeline/`.
- Module cần LLM thì **nhận `LLMClient` qua tham số**, không tự khởi tạo.
- Module không tự đọc file trong `knowledge/`, mà nhận `KnowledgeBase` qua tham số.
- `import-linter` kiểm tra các quy tắc này tự động.

### 5.4 Lỗi và log

- Dùng chung một kiểu lỗi `AppError(code: str, message_vi: str, detail: dict | None)`. `code` dạng `INGEST_BLURRY`, `EXTRACTION_SCHEMA_INVALID`…, để frontend hiển thị theo một cách thống nhất.
- Mã đang có ở `ingest`: `INGEST_INVALID_FILE`, `INGEST_TOO_LARGE`, `INGEST_TOO_MANY_PAGES`, `INGEST_BLURRY`, `INGEST_ORDER_INVALID`; `INGEST_POSSIBLE_GLARE` là **cảnh báo**, không chặn. Cần thêm `SESSION_EXPIRED` (Lộc, route phiên/báo cáo/intake khi phiên không còn). `NETWORK_ERROR` do frontend tự sinh, backend không dùng. Thêm mã mới thì cập nhật cả bảng Design.md §8.12a.
- Log dạng JSON, gắn `session_id`, đo thời gian từng module. **Che CCCD và số điện thoại** trước khi ghi log.

### 5.5 Git

- `main` luôn chạy được. Mỗi người làm trên nhánh riêng: `hung/<việc>`, `loc/<việc>`.
- PR nhỏ, merge **mỗi ngày**. Trước khi tạo PR thì `git pull --rebase origin main`.
- Đặt tên commit theo conventional commits (quy ước đặt tên commit): `feat(extraction): ...`, `fix(rule_engine): ...`, `chore: ...`.
- PR đụng `contracts/` hoặc `pipeline/` thì phải có người kia duyệt; PR khác có thể tự merge nếu test xanh.
- **Không commit** `.env`, ảnh hợp đồng thật, API key.

### 5.6 Công cụ (cài ngày 1)

- Cùng phiên bản Python; quản lý gói bằng `uv` (hoặc `poetry`), commit file lock.
- `ruff` (lint và format) chạy qua `pre-commit`, để diff không bị lẫn thay đổi do khác format.
- `pytest` chạy được không cần API key (dùng `fake` / `fixture`).
- `.env.example` liệt kê đủ biến; mỗi người dùng API key riêng trong `.env`.

### 5.7 Định nghĩa "xong" cho một module

1. Có test, chạy xanh với `fake` / `fixture`.
2. Chạy đúng trên ít nhất 1 case trong `fixtures/cases/`.
3. Có UI hoặc endpoint `/dev/*` để test thủ công.
4. Có 1–2 dòng cập nhật trong `docs/ConstractVerify_Kien_truc_va_cau_truc_repo.md` (hoặc `docs/ConstractVerify_Data_Contracts.md` nếu đổi dữ liệu) nếu hành vi khác thiết kế.

---

## 6. Phát triển local và test thủ công

### 6.1 Test từng phần ("làm đến đâu UI đến đó")

| Endpoint chỉ dùng khi phát triển | Việc | Người dùng chính |
|---|---|---|
| `POST /dev/extract` | Ảnh → `ExtractionResult` (+ `Classification`) | Hưng |
| `POST /dev/analyze` | `case_id` hoặc `confirmed.json` → `Report` | Lộc |
| `GET /dev/cases` | Liệt kê fixture | Cả hai |

Trên frontend thêm trang `/dev`: hiện JSON thô bên cạnh UI và **so với fixture** (đánh dấu trường lệch). Các endpoint `/dev/*` chỉ bật khi `APP_ENV=dev`.

### 6.2 `Design.md` (chốt ngày 1)

- **Token:** màu cho 4 mức kết luận (✅ ⚠️ ❌ ❓) và 3 loại finding (⚖️ ⚠️ 🚨); cỡ chữ; khoảng cách; bo góc.
- **Component dùng chung:** `Button`, `Card`, `Badge`, `ConfidenceTag`, `LoadingState`, `ErrorState`, `EmptyState`, `Disclaimer`.
- **Bố cục desktop-first:** thiết kế cho 1280–1440px, dùng đầy đủ từ 1024px, không tràn ngang ở màn hẹp (Design.md D8, §5).
- **Trạng thái của mỗi màn:** đang tải, lỗi, rỗng, thành công.
- **Câu chữ:** tiếng Việt, đặt hết trong `i18n/vi.ts`; thuật ngữ pháp lý có giải thích.

### 6.3 Tải tệp lên khi chạy local

Từ Design.md 2.0, app **không dùng camera** (không `capture="environment"`, không `getUserMedia`). Người dùng tải tệp lên trên trình duyệt máy tính:

```html
<input type="file" multiple accept="image/jpeg,image/png,image/heic,image/heif,application/pdf,.heic,.heif">
```

- Ba cách đưa tệp vào, cùng đi qua một hàm `onAddFiles(files)`: kéo thả vào `Dropzone`, bấm "Chọn tệp từ máy", dán ảnh bằng Ctrl+V (Design.md §9.1).
- Frontend kiểm tra trước loại tệp, dung lượng, số tệp theo cấu hình (hiện tại 5 tệp / 5 trang / 10 MiB, HUNG_HANDOFF §3); backend vẫn kiểm lại.
- Frontend gọi backend qua **proxy của Vite** (`/api` → `http://localhost:8000`) để tránh lỗi CORS. Chạy và demo trên `http://localhost:5173`, không cần HTTPS hay mạng LAN.
- Ảnh test chụp bằng điện thoại thì chép sang máy tính rồi tải lên như tệp bình thường.

**Lưu ý cho `ingest`:** ảnh từ iPhone có thể là HEIC (trình duyệt thường không xem trước được, Design.md hiện icon thay ảnh thu nhỏ). Ảnh điện thoại thường 3–5MB, nên frontend nén về cạnh dài khoảng 2000px trước khi upload.

---

## 7. Lịch 7 ngày

| Ngày | Hưng | Lộc | Mốc kiểm tra |
|---|---|---|---|
| 1 | **Cùng nhau:** chốt `contracts/` + enum + chữ ký hàm; viết 3–5 fixture case; chốt `Design.md`; cài công cụ. **Riêng:** đo thời gian Vision LLM với 1 hợp đồng 3 trang | **Cùng nhau:** như bên trái. **Riêng:** khởi tạo repo, khung backend + frontend; nháp công thức `legal_rate` | Schema đóng băng; fixture có đáp án; repo chạy "hello" trên cả hai máy |
| 2 | PR đổi tên D10 + PR dependency frontend; `ingest` + `UploadScreen`; prompt extraction v1 | `pipeline`, `api`, `storage`, `LLMClient` (fake/replay), chế độ `EXTRACTION_MODE=fixture`; `rule_engine/rates.py` + test | **Luồng đầy đủ chạy được với fixture** (upload → báo cáo dạng thô) |
| 3 | Hậu xử lý extraction (`vn_money`, `coverage`, `missing`, che dữ liệu cá nhân); `classify` + `scope.yaml`; `lexicon/`; `templates/extraction.vi.yaml` | `rule_engine/checks`; `knowledge/` (`legal_chunks`, `traps`, `rules`) + `TrapCheck.md`; `clause_analysis/retriever`; bắt đầu xác minh pháp lý | Ảnh thật → `ExtractionResult`; fixture → `CalculationResult` khớp đáp án |
| 4 | `confirm` (backend) + `ConfirmScreen` + `glossary/confirm.vi.yaml`; in và chụp bộ ảnh test | `clause_analysis` (LLM #2, chạy nền); `aggregate` | **1 ảnh thật chạy trọn luồng** trên trình duyệt máy tính (tải tệp lên) |
| 5 | Chỉnh prompt trên tập **dev**; đo độ đúng từng trường | `explain` + `output_guard` (thêm `numbers.show_multiple`, `SESSION_EXPIRED`) + `ReportScreen` + `HomeScreen` bản gọn + `templates/` và `glossary/legal.vi.yaml`; xong xác minh pháp lý | Có số liệu đánh giá lần 1 |
| 6 | Sửa lỗi theo đánh giá; ghi cache demo (`replay`) | Sửa lỗi theo đánh giá; chạy tập **test** (chỉ 1 lần); P1 nếu kịp: `DashboardScreen`, báo cáo mẫu, trang phụ | Số liệu cuối cho slide |
| 7 | **Cùng nhau:** đóng băng code, slide, kịch bản demo, tổng duyệt | | Demo tổng duyệt |

**Họp nhanh mỗi ngày 15 phút:** hôm qua xong gì, hôm nay làm gì, có cần đổi `contracts/` không.

---

## 8. Phương án khi trễ

Thứ tự cắt (cắt trước → cắt sau):

| Bên | Cắt trước | Cắt sau |
|---|---|---|
| Hưng | PDF → sắp xếp trang kéo thả → vùng ảnh gốc trên `ConfirmScreen` (chỉ hiện văn bản) | Kiểm tra lóa |
| Lộc | LLM #3 trong `explain` (chỉ dùng template) → các mã bẫy ít gặp → glossary | Một số check phụ trong `rule_engine` |

**Không bao giờ cắt:** tính toán bằng code, kiểm chứng ở `aggregate` / `output_guard`, bước người dùng xác nhận, tuyên bố giới hạn trách nhiệm.

Nếu một bên trễ **hơn 1 ngày** so với mốc: người kia tạm dừng tính năng mới để hỗ trợ, ưu tiên giữ mốc "1 ảnh thật chạy trọn luồng".

---

## 9. Việc cần chốt trong ngày 1

1. `contracts/` + enum theo `ConstractVerify_Data_Contracts.md` (bản 1.0, các quyết định đã chốt ở §11) + chữ ký hàm ở mục 3.2.
2. 3–5 fixture case đầy đủ (mục 3.3).
3. Công thức `legal_rate` và độ rộng vùng xám: **đã chốt** (Data_Contracts §8.4, §9.2); còn phải đối chiếu NQ 01/2021/NQ-HĐTP và viết ADR 0002.
4. Nhà cung cấp Vision LLM, API key và hạn mức; thời gian đo được với hợp đồng 3 trang.
5. `Design.md`.
6. Giờ họp nhanh mỗi ngày.

## Cập nhật bàn giao phần Hưng (27/11/2026)

Xem `HUNG_HANDOFF.md` và ADR 0001. Hưng triển khai intake, UI và port API;
theo quyết định của Hưng, pipeline/storage/loader/LLMClient của Lộc giữ nguyên.
Shared contracts và tài liệu cần Lộc review. Chưa nghiệm thu đủ 4 tính năng
khi thiếu phần Lộc. Xác minh pháp lý theo ADR 0002: AI không tự bật verified.
