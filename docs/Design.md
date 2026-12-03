# ConstractVerify: Design.md (quy chuẩn UI)

> **Phiên bản 2.2**, ngày 28/11/2026. Áp dụng cho mọi màn hình của `frontend/` và mọi trang `/dev` dùng để test module.
> **Thay đổi lớn so với 1.x:** bỏ hướng *web mobile-first dùng camera để quét*. Từ bản này ConstractVerify là **web app cho trình duyệt máy tính**, người dùng **tải lên** ảnh hoặc tệp tài liệu (PDF) của hợp đồng. Bỏ kiểu "blueprint" (bo góc 0, dấu "+" góc, Barlow Condensed). Phần **nghiệp vụ** của bản 1.x (map enum, quy tắc màu đỏ/cam, D2, D6, ba lớp View · Adapter · Screen, fixture UI, định dạng số) **giữ nguyên ý**, chỉ đổi hình.
> **Bản 2.2 chốt các quyết định ngày 28/11/2026** (D10–D15, ưu tiên phạm vi ở §0.1, danh sách đã chốt ở §15.2). Hưng duyệt lại các mục thuộc phần mình trong PR của branch `Change_Design`.
> **Mockup:** _(TODO: dựng mockup theo tài liệu này, gắn link hoặc ảnh export vào `docs/`)_. Mã màn `U1`, `C1`, `R1`… trong tài liệu là mã đề xuất cho mockup mới (§10).
> **Liên quan:** `ConstractVerify_Data_Contracts.md` (enum, nguồn sự thật cho dữ liệu) · `ConstractVerify_Phan_cong.md` §6.2 · `ConstractVerify_Kien_truc_va_cau_truc_repo.md` (cấu trúc `frontend/`) · **ADR 0003** (`Report` là view model duy nhất cho màn Kết quả).
> **Ký hiệu:** 🟡 **Chờ chốt** = đề xuất đã áp dụng vào tài liệu nhưng chưa được cả nhóm duyệt; xem §15. **Mục 🟡 không chặn việc dựng UI** (§13.2).
>
> **Bắt đầu dựng UI:** đọc §1 (nguyên tắc) → §3 (token) → §5 (bố cục) → §13.2 (ba lớp) → §13.6 (thứ tự). Khi dựng từng component, mở spec ở §8–§9 và đối chiếu trên `/dev/ui` (§13.5). Trước khi mở PR, tick §14.

**Mục lục:** [0. Quyết định đã chốt](#0-quyết-định-đã-chốt) · [1. Nguyên tắc](#1-nguyên-tắc) · [2. Kỹ thuật](#2-kỹ-thuật) · [3. Token](#3-token) · [4. Chữ](#4-chữ) · [5. Bố cục](#5-bố-cục) · [6. Icon](#6-icon) · [7. Enum → giao diện](#7-enum--giao-diện) · [8. Component dùng chung](#8-component-dùng-chung) · [9. Component theo màn](#9-component-theo-màn) · [10. Màn hình và trạng thái](#10-màn-hình-và-trạng-thái) · [11. Câu chữ và định dạng số](#11-câu-chữ-và-định-dạng-số) · [12. Trợ năng](#12-trợ-năng) · [13. UI test module (`/dev`)](#13-ui-test-module-dev) · [14. Checklist review PR](#14-checklist-review-pr) · [15. Câu hỏi còn mở và quyết định đã chốt](#15-câu-hỏi-còn-mở-và-quyết-định-đã-chốt) · [Phụ lục A. Tham khảo](#phụ-lục-a-tham-khảo)

---


## Cập nhật UI theo yêu cầu ngày 02/12/2026

- Người dùng chốt tông nâu, trắng ngà, đen cho workspace. Thay sapphire ở D9 và token thương hiệu; giữ nguyên màu ngữ nghĩa D3/D4/D6, enum và các quy tắc nghiệp vụ.
- Tải lên: hai cột, vùng chọn tài liệu + thiết lập ở trái, quyền lợi/tiến trình ở phải. Danh sách tệp có chiều cao giới hạn; thao tác thay, bỏ, đổi thứ tự vẫn đầy đủ.
- Kết quả: các ô số liệu và nhóm chủ đề, kết luận và phạm vi rà soát luôn rõ. Không thêm điểm rủi ro, đồ thị hoặc phần trăm hoàn thành tự tạo. Report vẫn là nguồn dữ liệu duy nhất (ADR 0003).
- Tiến trình dựa trên callback thật: chuẩn bị tệp → tải tệp → chờ kết quả trích xuất. Thời gian đã chờ là đồng hồ phía trình duyệt, không phải thời gian từng module hay ETA. Phân tích pháp lý diễn ra sau xác nhận.
- Lỗi hệ thống dùng màu cam; tên trường kỹ thuật được đổi sang tiếng Việt. Màn xác nhận có chỉ dẫn tới mục chưa xử lý và lý do khóa nút.
- Phạm vi đợt này: UI tải lên/xác nhận/kết quả; không triển khai tài khoản, chatbot, lịch sử lâu dài hoặc thay đổi quy tắc pháp luật. Khung và báo cáo được cập nhật theo yêu cầu trực tiếp của người dùng để bàn giao Lộc review.

## 0. Quyết định đã chốt

| # | Vấn đề | Chốt | Không dùng |
|---|---|---|---|
| D1 | Cách đưa hợp đồng vào | **Tải tệp lên**: kéo thả, nút "Chọn tệp" (P0), dán ảnh bằng Ctrl+V (P2). Nhận ảnh (JPG, PNG, HEIC) và PDF; không nhận `.docx` (D13) | Camera trình duyệt, `capture="environment"`, `getUserMedia` |
| D2 | Con số lãi ở màn Kết quả | **"Gấp X lần mức cho phép"** (`RateMultiple`) khi `cap_multiple ≥ 2`; các trường hợp còn lại, và luôn luôn trong tab "Bảng tính", dùng **thanh so sánh** (`RateBar`) | |
| D3 | Màu lỗi | Lỗi hệ thống và ảnh mờ dùng **cam** (`caution`) | Đỏ cho lỗi |
| D4 | Màu đỏ | **Chỉ** dùng cho kết luận `high_risk`, finding `fraud_signal` và `rate_zone = criminal_level` | Đỏ ở bất kỳ chỗ nào khác, kể cả nút xóa |
| D5 | Hình khối | Bo góc vừa phải theo thang `--radius-*` (§3); thẻ có nền trắng trên nền canvas xám nhạt; bóng rất nhẹ | Bo góc 0, dấu "+" góc, bo tròn lớn kiểu "pill" cho nút |
| D6 | Màu con số lãi (`RateBar`, `RateMultiple`) | Theo **`numbers.rate_zone`**, không theo `verdict` (§7.5) | Màu theo `verdict` |
| D7 | Nền có chữ trắng | `--color-primary` (8,0:1 với chữ trắng) hoặc `--color-ink` | Chữ trắng trên màu nhạt hơn `--color-primary` |
| D8 | Thiết bị đích | **Desktop-first**: thiết kế cho 1280–1440px; dùng đầy đủ từ 1024px; 768–1023px gộp cột; dưới 768px vẫn dùng được (một cột, không tràn ngang) nhưng không tối ưu | Mobile-first, khung 390×844 |
| D9 | Phong cách | **"Hồ sơ pháp lý hiện đại"**: một màu thương hiệu (xanh sapphire) trên nền trung tính, tiêu đề màn dùng serif để có cảm giác văn bản pháp lý, thân và số dùng sans-serif dễ đọc. Màu ngữ nghĩa (xanh lá, cam, đỏ, xám xanh) **chỉ** dùng cho trạng thái | Gradient nhiều màu, minh họa hoạt hình, emoji trên giao diện |
| D10 | Tên màn và thư mục | Đổi `ScanScreen` → `UploadScreen`, `components/scan/` → `components/upload/`, route `/scan` → `/upload`, khóa `scan.*` → `upload.*` trong `vi.ts`. **Hưng làm trong một PR nhỏ, trước khi dựng UI mới**; giữ `/scan` chuyển hướng sang `/upload` | Giữ chữ "Quét" trên giao diện; đổi tên sau khi đã dựng UI |
| D11 | Màn ngoài luồng kiểm tra | Thêm **Trang chủ** (`/`, công khai: giới thiệu, bắt đầu, báo cáo mẫu) và **Bảng điều khiển** (`/app`, nơi làm việc: kiểm tra mới, phiên đang dở, lịch sử). Kèm trang **Báo cáo mẫu** (`/sample`), **Quyền riêng tư** (`/privacy`), **404** (§5.5) | Đưa thẳng người dùng vào màn Tải lên, không có chỗ quay về |
| D12 | Lịch sử ở Bảng điều khiển | **Không có tài khoản** trong MVP. Lịch sử chỉ lưu **tóm tắt** (các trường ở §9.5) trên **trình duyệt này** (`localStorage`), **mặc định bật**, có thông báo rõ, công tắc tắt và nút xóa. Nội dung báo cáo vẫn tự xóa trên máy chủ theo TTL phiên (NFR-4) | Tài khoản và lưu báo cáo lâu dài trên máy chủ (cần đăng nhập, CSDL, đồng ý riêng; không kịp 7 ngày và làm mất điểm "tệp tự xóa") |
| D13 | Tệp Word (`.docx`) | **Không nhận trong MVP.** Thả/chọn `.docx` → không thêm, báo "Tệp Word chưa được hỗ trợ. Hãy lưu thành PDF rồi tải lên." (§9.1) | Chuyển `.docx` sang ảnh ở `ingest` (cần LibreOffice, nặng, khó cài trên Windows) |
| D14 | Phạm vi theo ưu tiên | Dựng theo **P0 → P1 → P2** ở §0.1; mục P2 chỉ làm khi P0, P1 đã xong và ổn định | Dựng hết mọi thứ cùng lúc |
| D15 | Chọn `RateMultiple` hay `RateBar` (D2) | **Backend trả cờ `numbers.show_multiple: bool`** (áp ngưỡng `cap_multiple ≥ 2` trên `Decimal`, ngưỡng nằm ở cấu hình/knowledge). Frontend chỉ đọc cờ | Frontend tự so `cap_multiple` (phải parse decimal, quy tắc nằm hai nơi) |

### 0.1 Ưu tiên phạm vi (D14)

Dự án có 7 ngày, 2 người. Ưu tiên theo **giá trị cho buổi demo**:

| Mức | Nội dung | Người |
|---|---|---|
| **P0 – bắt buộc** | Khung app (`AppShell`, `AppHeader`, `Stepper`), token, font · **Tải lên** (kéo thả, chọn tệp, `FileList`, chọn bên cho vay, đồng ý, `AnalysisProgress`) · **Xác nhận** chia đôi với `DocumentViewer` **tô theo trang** · **Kết quả** (`VerdictHero`, `KeyNumbers`, `RateBar`/`RateMultiple`, tab Điểm cần chú ý / Bảng tính / Thuật ngữ, sidebar) · **Trang chủ bản gọn** (`HomeHero`, `FeatureGrid`, `HowItWorks`, `PrivacyBand`, `SiteFooter`) · `ErrorState` cho các mã §8.12a | Hưng: Tải lên, Xác nhận, `DocumentViewer` · Lộc: khung, Kết quả, Trang chủ |
| **P1 – nên có** | **Bảng điều khiển** (`QuickStart`, `ActiveSessionCard`, `VerdictStats`, `HistoryTable`) · **Báo cáo mẫu** `/sample` + `HeroPreview` · bản in (`print.css`) · `ExpiredScreen`, `NotFoundScreen`, `PrivacyScreen` · `TrustPoints` | Lộc |
| **P2 – nếu còn thời gian** | Tab "Xem trên hợp đồng" tô **chính xác vùng** (`bbox`) · dán ảnh Ctrl+V · kéo đổi tỷ lệ `SplitPane` · `LearnCards` (X14) · `ScopeList`, `Faq` ở Trang chủ · `Toast` cho thao tác nhỏ (thay bằng dòng chữ tại chỗ nếu chưa có) | Theo màn |

Khi một mục P1/P2 chưa làm: **ẩn hẳn** khối đó (không để nút chết, không để "Sắp ra mắt").

---

## 1. Nguyên tắc

1. **Desktop-first, làm việc như một công cụ** (D8). Một màn = một việc rõ ràng; thông tin dày nhưng có thứ bậc. Tận dụng chiều ngang: tài liệu gốc và dữ liệu đặt **cạnh nhau** để đối chiếu.
2. **Tin cậy trước, hấp dẫn sau.** Điểm "bắt mắt" đến từ: tiêu đề serif lớn, khoảng trắng rộng, một màu nhấn duy nhất, con số lớn rõ ràng, chuyển động nhỏ khi kéo thả và khi tải. Không dùng nhiều màu để gây chú ý.
3. **Không dùng màu làm tín hiệu duy nhất.** Mức kết luận và loại phát hiện luôn có **icon + nhãn chữ + màu**.
4. **Mọi kết luận có thể truy về nguồn.** Mỗi con số và mỗi phát hiện có đường dẫn tới câu gốc trên hợp đồng ("trang N") và tới căn cứ pháp luật. Bấm vào là mở đúng chỗ trên `DocumentViewer`.
5. **Mỗi màn có tối đa 1 hành động chính (nút `primary`).** Trang dài (Trang chủ) được lặp lại **đúng hành động đó** ở nhiều chỗ (hero, header dính, cuối trang), nhưng trong một khung nhìn chỉ thấy một nút `primary`. Nút bị tắt luôn kèm lý do ngay bên dưới ("Chọn bên cho vay để tiếp tục").
6. **Frontend không tính, không kết luận, không ghép dữ liệu.** Màn Kết quả chỉ đọc **một object `Report`** (ADR 0003). Frontend chỉ định dạng (format) và hiển thị, không join `Report` với `CalculationResult` hay `Finding`. Đếm số phần tử của một danh sách để hiện nhãn ("3 điểm cần chú ý") là **hiển thị**, được phép, và viết trong `view/rules.ts`.
7. **Thuật ngữ luôn bấm được để xem giải thích** (gạch chân chấm → `Popover`, §8.7).
8. **Mỗi màn có đủ 4 trạng thái:** đang tải, lỗi, rỗng, thành công (§10).
9. **Không viết mã hex trong component.** Mọi màu, cỡ chữ, khoảng cách, bo góc lấy từ `tokens.css` (§3).
10. **Dùng được hoàn toàn bằng bàn phím** (người dùng máy tính): mọi thao tác kéo thả có cách làm thay bằng nút (§12).

---

## 2. Kỹ thuật

| Hạng mục | Chọn | Ghi chú |
|---|---|---|
| Framework | React + Vite + TypeScript | Theo cấu trúc repo |
| CSS | CSS variables trong `src/styles/tokens.css` + CSS Modules (`*.module.css`) cho từng component | Không dùng thư viện UI có sẵn (MUI, Ant…) để giữ một ngôn ngữ hình thống nhất |
| Font | `@fontsource/be-vietnam-pro` (400, 500, 600) cho thân và số; `@fontsource/source-serif-4` (600) cho tiêu đề màn. **Cả hai gồm subset `vietnamese`** | Cài qua npm, chạy offline khi demo local |
| Icon | `lucide-react`, `strokeWidth={1.75}` | Tên icon ở §6 |
| Hiển thị PDF ở `DocumentViewer` | Hiện **ảnh trang đã chuẩn hóa** do backend trả, không render PDF ở trình duyệt | Dùng `IntakeSnapshot.page_urls` (đã có), route `GET /api/sessions/{id}/pages/{page_no}/image` |
| Hiển thị `Rate` | Xử lý chuỗi trong `format.ts`, hoặc thư viện decimal nhỏ (`decimal.js-light`) | §11.2 |
| Câu chữ giao diện | `src/i18n/vi.ts` | §11 |
| Định dạng số | `src/utils/format.ts` | §11.2 |
| In / lưu PDF báo cáo | `window.print()` + `@media print` (`src/styles/print.css`) | Không cần backend |

> **Dependency mới** (`@fontsource/*`, `lucide-react`, thư viện decimal nếu dùng) chưa có trong `package.json`. **Hưng** thêm tất cả trong một PR, Lộc duyệt (đã chốt, §15.2 X7).

**Thư mục component**

```
frontend/src/
├── styles/        tokens.css, base.css (reset + font + body), print.css
├── components/
│   ├── common/    AppShell, SiteHeader, AppHeader, SiteFooter, Stepper, PageHeader, Button,
│   │              IconButton, Card, Badge, ConfidenceTag, Checkbox, RadioCard/RadioCardGroup,
│   │              Segmented, TextField, SearchField, MoneyInput, Tabs, Accordion, TermText,
│   │              Popover, Modal, Drawer, Tooltip, Toast, Spinner, Skeleton, ProgressBar,
│   │              StatTile, DataTable, Pagination, LoadingState, ErrorState, EmptyState,
│   │              Disclaimer, PrivacyNote, DocumentViewer, SplitPane, Dropzone
│   ├── home/      HomeHero, HeroPreview, FeatureGrid, HowItWorks, TrustPoints, PrivacyBand,
│   │              ScopeList, Faq, FinalCta
│   ├── dashboard/ QuickStart, ActiveSessionCard, VerdictStats, HistoryTable, HistoryToolbar,
│   │              HistoryNotice, LearnCards
│   ├── upload/    FileList, FileRow, CapacityMeter, QualityBadge, LenderTypePicker,
│   │              ConsentCheck, AnalysisProgress
│   ├── confirm/   ConfirmField, FieldGroup, MoneyItemRow, MissingFieldNotice, SourceQuote,
│   │              LenderKindField, UnaccountedRow, InconsistencyNotice, ConfirmSummary
│   └── report/    VerdictHero, KeyNumbers, RateBar, RateMultiple, FindingCard, FindingList,
│                  RiskSummary, ContractHighlights, CalcBreakdown, CitationList, Glossary,
│                  ReportActions, QuestionsModal
├── state/         history.ts (lịch sử cục bộ, D12), activeSession.ts
├── content/       sample-report.json (báo cáo mẫu, §9.6)
├── i18n/vi.ts
└── utils/format.ts
```

> `Dropzone` chuyển vào `common/` vì cả màn Tải lên và Bảng điều khiển đều dùng. `state/*.ts` chỉ được gọi từ lớp `*Screen` (§13.2), `*View` không đọc `localStorage`.

> Component trong `common/` **không biết gì về nghiệp vụ** (không import type từ `api/types.gen.ts`). Component trong `upload/`, `confirm/`, `report/` mới nhận dữ liệu từ API (qua View props, §13.3). `DocumentViewer` ở `common/` chỉ nhận danh sách ảnh trang và danh sách vùng tô (`highlights`), không biết đó là trường gì.

---

## 3. Token

Dán nguyên file này vào `frontend/src/styles/tokens.css`. Đây là **nguồn duy nhất** cho màu, chữ, khoảng cách, bo góc. Tỷ lệ tương phản đã đo ghi ở cột chú thích.

```css
:root {
  /* ── Trung tính (ink) ── */
  --color-canvas: #f5f6f8;          /* nền app */
  --color-surface: #ffffff;         /* nền thẻ, header, panel */
  --color-surface-sunken: #eef0f3;  /* hộp trích dẫn, vùng xem tài liệu, hàng bảng xen kẽ */
  --color-ink: #27231f;             /* chữ chính; nền dải đậm (16,7:1 trên canvas) */
  --color-ink-2: #575048;           /* chữ phụ (7,2:1 trên canvas) */
  --color-ink-3: #70675d;           /* chú thích, placeholder có nghĩa (4,6:1 trên canvas) */
  --color-ink-4: #a1988c;           /* icon trang trí, viền mạnh. KHÔNG dùng cho chữ */
  --color-border: #e2e5e9;          /* viền thẻ, đường kẻ */
  --color-border-strong: #c5cad1;   /* viền ô nhập, viền dropzone */
  --color-mark: #fde9a8;            /* tô đoạn trích, thuật ngữ đang mở (14,9:1 với ink) */

  /* ── Thương hiệu: sapphire ── */
  --color-brand-50: #f5eee5;        /* nền hover nhẹ, nền tag "suy ra", dropzone khi kéo vào */
  --color-brand-100: #ecdfcf;
  --color-brand-200: #d6bfa4;       /* viền trường "suy ra" */
  --color-brand-400: #a9774a;       /* viền focus (3,7:1 trên trắng) — không có chữ */
  --color-primary: #754b2e;         /* nút chính, link, ô đã chọn (trắng 8,0:1) */
  --color-primary-hover: #593821;   /* hover, chữ trên brand-50 (9,4:1) */
  --color-on-primary: #ffffff;

  /* ── Kết luận tổng: Verdict (nền · viền/icon · nhãn · câu kết luận) ── */
  --verdict-safe-bg: #ecfdf3;          --verdict-safe-line: #079455;
  --verdict-safe-label: #05603a;       --verdict-safe-ink: #053321;
  --verdict-caution-bg: #fff6e5;       --verdict-caution-line: #b54708;
  --verdict-caution-label: #93370d;    --verdict-caution-ink: #4e1d09;
  --verdict-caution-hatch: #f7c98b;    /* D6: sọc vượt mức, tông caution */
  --verdict-high-bg: #fef3f2;          --verdict-high-line: #d92d20;
  --verdict-high-label: #912018;       --verdict-high-ink: #55160c;
  --verdict-high-hatch: #f4b4ae;       /* D6: sọc vượt mức, tông high */
  --verdict-insufficient-bg: #eef2f6;  --verdict-insufficient-line: #4b5d73;
  --verdict-insufficient-label: #364152; --verdict-insufficient-ink: #1f2a37;

  /* ── Loại phát hiện: FindingType ── */
  --finding-legal-bg: var(--color-brand-50);  --finding-legal-fg: var(--color-primary-hover);
  /* unfavorable dùng --verdict-caution-*, fraud_signal dùng --verdict-high-*,
     insufficient_basis dùng --verdict-insufficient-* */

  /* ── Trạng thái trường ở màn Xác nhận ── */
  --field-missing-bg: #fffaeb;   --field-missing-line: #f5d08a;
  --field-lowconf-bg: #f9fafb;   --field-lowconf-line: var(--color-ink-4); /* viền ĐỨT */
  --field-inferred-bg: var(--color-brand-50); --field-inferred-line: var(--color-brand-200);

  /* ── Vùng tô trên DocumentViewer ── */
  --highlight-fill: rgba(117, 75, 46, 0.12);   /* vùng của trường/finding đang chọn */
  --highlight-line: var(--color-primary);
  --highlight-fill-muted: rgba(14, 23, 38, 0.06); /* các vùng khác trên cùng trang */

  /* ── Chữ ── */
  --font-display: "Source Serif 4", Georgia, "Times New Roman", serif;
  --font-body: "Be Vietnam Pro", system-ui, -apple-system, "Segoe UI", sans-serif;
  --font-mono: ui-monospace, "Cascadia Code", Menlo, monospace; /* chỉ dùng ở /dev */

  --text-hero: 44px;      /* tiêu đề trang Tải lên (lh 52) */
  --text-h1: 32px;        /* tiêu đề màn (lh 40) */
  --text-h2: 22px;        /* tiêu đề khối, câu kết luận (lh 30) */
  --text-h3: 18px;        /* tiêu đề thẻ, tiêu đề nhóm (lh 26) */
  --text-number: 30px;    /* con số chính (lh 36) */
  --text-body: 16px;      /* lh 24 */
  --text-sm: 14px;        /* chữ phụ, nhãn trường, nút md (lh 20) */
  --text-xs: 12px;        /* tag, badge, nhãn bảng uppercase (lh 16) */

  /* ── Khoảng cách (bước 4px) ── */
  --space-1: 4px;   --space-2: 8px;   --space-3: 12px;  --space-4: 16px;
  --space-5: 20px;  --space-6: 24px;  --space-8: 32px;  --space-10: 40px;
  --space-12: 48px; --space-16: 64px; --space-20: 80px;

  /* ── Bo góc (D5) ── */
  --radius-sm: 6px;    /* tag, badge, checkbox */
  --radius-md: 8px;    /* nút, ô nhập, segmented */
  --radius-lg: 12px;   /* thẻ, panel, modal */
  --radius-xl: 16px;   /* dropzone, VerdictHero */
  --radius-full: 999px;/* chấm RateBar, spinner, avatar bước */

  /* ── Kích thước ── */
  --header-h: 64px;
  --container-max: 1200px;      /* trang Tải lên, Kết quả */
  --workspace-max: 1440px;      /* màn Xác nhận (chia đôi) */
  --control-lg: 48px;           /* nút chính, ô nhập lớn */
  --control-md: 40px;           /* nút phụ, ô nhập, chip */
  --control-sm: 32px;           /* nút trong bảng, IconButton nhỏ (vùng chạm vẫn ≥ 32, §12) */

  /* ── Bóng ── */
  --shadow-xs: 0 1px 2px rgba(16, 24, 40, 0.05);
  --shadow-sm: 0 1px 3px rgba(16, 24, 40, 0.08), 0 1px 2px rgba(16, 24, 40, 0.04);
  --shadow-md: 0 6px 16px -4px rgba(16, 24, 40, 0.10), 0 2px 4px -2px rgba(16, 24, 40, 0.05);
  --shadow-lg: 0 20px 40px -8px rgba(16, 24, 40, 0.18);  /* modal, popover, drawer */
  --shadow-focus: 0 0 0 3px rgba(169, 119, 74, 0.35);

  /* ── Chuyển động ── */
  --ease-out: cubic-bezier(0.2, 0.8, 0.2, 1);
  --motion-fast: 120ms;   /* hover, focus */
  --motion-base: 200ms;   /* mở popover, đổi tab, kéo vào dropzone */
  --motion-slow: 320ms;   /* mở drawer/modal, thanh tiến trình */
  --motion-spin: 0.9s linear infinite;
  --motion-pulse: 1.4s ease-in-out infinite;
}
```

**Quy tắc dùng màu**
- **Ba lớp nền:** canvas (`--color-canvas`) → thẻ/panel (`--color-surface`, viền `--color-border`, `--shadow-xs`) → vùng lõm (`--color-surface-sunken`) cho trích dẫn và vùng xem tài liệu. Thẻ mang trạng thái (verdict, trường thiếu/suy ra/tin cậy thấp) đổi nền theo token tương ứng.
- **Một màu nhấn duy nhất** là `--color-primary`: nút chính, link, tab đang chọn, ô đã chọn, bước hiện tại của `Stepper`, vùng tô trên tài liệu. Không dùng màu thương hiệu thứ hai.
- **Dải đậm** (`--color-ink` làm nền, chữ trắng) chỉ dùng cho: chân trang, nhãn "DEV". Không dùng cho thẻ nội dung.
- Chữ phụ là `--color-ink-2`; chú thích là `--color-ink-3`. Không dùng `opacity` cho chữ.
- Màu ngữ nghĩa xanh lá / cam / đỏ / xám xanh **chỉ** mang nghĩa trạng thái (§7). Không dùng để trang trí (ví dụ không dùng xanh lá cho nút "Tiếp tục").

---

## 4. Chữ

| Vai trò | Font · weight | Cỡ / line-height | Màu | Dùng ở |
|---|---|---|---|---|
| Hero | Serif 600, `letter-spacing: -0.01em` | 44 / 52 | ink | Tiêu đề trang Tải lên |
| Tiêu đề màn (`h1`) | Serif 600 | 32 / 40 | ink | "Kiểm tra lại số liệu", "Kết quả kiểm tra", tiêu đề lỗi |
| Tiêu đề khối (`h2`) / câu kết luận | Sans 600 | 22 / 30 | ink hoặc `--verdict-*-ink` | `VerdictHero.headline`, "Điểm cần chú ý" |
| Tiêu đề thẻ / nhóm (`h3`) | Sans 600 | 18 / 26 | ink | "Phạt chậm trả 5%/ngày", "Số tiền và ngày" |
| Con số chính | Sans 600, `tabular-nums` | 30 / 36 | ink | "10.000.000đ", "114,06%" |
| Giá trị trường | Sans 600, `tabular-nums` | 18 / 26 | ink | Giá trị trong `ConfirmField` |
| Thân | Sans 400 (500 khi nhấn) | 16 / 24 | ink hoặc ink-2 | Mô tả, giải thích |
| Nút `lg` | Sans 600 | 16 / 24 | | "Phân tích hợp đồng" |
| Nút `md`, nhãn trường, chữ phụ | Sans 500 / 400 | 14 / 20 | ink-2 | "Số tiền thực nhận", "Bước 2/3" |
| Trích dẫn | Serif 400 **italic** | 15 / 24 | ink | Hộp nguyên văn hợp đồng (serif để phân biệt "chữ của hợp đồng" với "chữ của hệ thống") |
| Trích dẫn ngắn | Sans 400 italic | 14 / 20 | ink-2 | `“…cho vay số tiền 10.000.000đ…” · trang 1` |
| Tag, badge | Sans 500 | 12 / 16 | theo loại | "Mờ", "Rủi ro pháp lý" |
| Nhãn mức kết luận / eyebrow | Sans 600, `uppercase`, `letter-spacing: .06em` | 12 / 16 | `--verdict-*-label` hoặc ink-3 | "RỦI RO CAO", "BƯỚC 1 · TẢI LÊN" |
| Tiêu đề cột bảng | Sans 600, `uppercase`, `letter-spacing: .04em` | 12 / 16 | ink-3 | Bảng dòng tiền |

- Serif **chỉ** dùng cho Hero, `h1` và hộp trích dẫn nguyên văn. Mọi thứ còn lại là sans.
- Con số dùng `font-variant-numeric: tabular-nums`. Số tiền trong bảng căn phải.
- Tiêu đề dùng `text-wrap: balance`, đoạn văn dùng `text-wrap: pretty`. Độ dài dòng văn bản ≤ 72 ký tự (`max-width: 68ch`).
- Không dùng weight 700.

---

## 5. Bố cục

### 5.1 Khung app (`AppShell`)

`AppShell` có hai biến thể header:

| Biến thể | Dùng ở | Nội dung |
|---|---|---|
| `SiteHeader` (công khai) | Trang chủ, Báo cáo mẫu, Quyền riêng tư, 404 | Trái: logo (→ `/`). Giữa: link neo 14/500 ink-2 "Cách hoạt động · Kiểm tra gì · Quyền riêng tư · Câu hỏi thường gặp". Phải: `ghost md` "Mở bảng điều khiển" (→ `/app`) + `primary md` "Bắt đầu kiểm tra" (→ `/upload`). Ở Trang chủ, nút `primary` này **chỉ hiện khi nút ở hero đã cuộn khỏi màn** (IntersectionObserver), để luôn chỉ thấy một nút chính (§1.5). Nền trong suốt khi ở đầu trang, chuyển sang surface + viền dưới khi cuộn |
| `AppHeader` (nơi làm việc) | Bảng điều khiển và luồng kiểm tra | Trái: logo (→ `/app`) + nav 14/500 "Tổng quan" (`LayoutDashboard`) · "Kiểm tra mới" (`Plus`); mục đang ở có vạch dưới 2px primary. Giữa: `Stepper` (chỉ trong luồng phiên, khi đó ẩn nav và chỉ giữ logo). Phải: đồng hồ phiên (từ `expires_at`) + `ghost` "Xóa dữ liệu" (chỉ trong luồng phiên) |

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ AppHeader 64px  [◆ ConstractVerify]      ①Tải lên ─ ②Kiểm tra ─ ③Kết quả      │
│                                                   [⏱ Phiên tự xóa 18:40] [Xóa dữ liệu] │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   Nội dung (container 1200 hoặc workspace 1440, canh giữa)                   │
│                                                                              │
├──────────────────────────────────────────────────────────────────────────────┤
│ Footer (nền ink, chữ trắng 14): Disclaimer · Quyền riêng tư · phiên bản       │
└──────────────────────────────────────────────────────────────────────────────┘
```

| Thành phần | Quy định |
|---|---|
| `AppHeader` | Cao 64, nền surface, viền dưới border, `position: sticky; top: 0`. Trái: logo (icon `Scale` trong ô 32 nền primary, bo md, + wordmark 18/600). Giữa: `Stepper` (chỉ ở luồng phiên). Phải: đồng hồ phiên (`Timer` + "Phiên tự xóa sau mm:ss", từ `SessionCreated.expires_at` / `SessionInfo.expires_at`, đã có) + nút `ghost` "Xóa dữ liệu" (icon `Trash2`) |
| Container | `max-width: var(--container-max)`, padding ngang 32 (≥ 1024), 24 (768–1023), 16 (< 768) |
| Lưới | 12 cột, gutter 24. Trang Kết quả: 8 + 4. Trang Tải lên: 7 + 5 |
| Khoảng cách dọc giữa các khối | 32 (lớn), 24 (trong panel), 16 (giữa thẻ cùng loại) |
| Trong thẻ | padding 20 (md) hoặc 24 (lg); gap 12 |
| Footer | Nền `--color-ink`, padding 32/24, chữ trắng 14 và `--color-brand-200` cho link |

### 5.2 Breakpoint

| Tên | Từ | Hành vi |
|---|---|---|
| `xl` | 1280 | Thiết kế chuẩn (khung mockup **1440×900**) |
| `lg` | 1024 | Đầy đủ bố cục nhiều cột |
| `md` | 768 | Trang Tải lên và Kết quả về 1 cột (sidebar xuống dưới); màn Xác nhận: `DocumentViewer` thành `Drawer` bên phải mở bằng nút "Xem bản gốc" |
| `sm` | < 768 | 1 cột, `Stepper` chỉ hiện "Bước 2/3"; nút chính full width. Không tràn ngang ở 375px |

Viết CSS theo `min-width` từ `sm` lên, nhưng **mockup và nghiệm thu làm ở 1440 và 1280 trước** (D8).

### 5.3 Màn hình đầu tiên (above the fold)

- **Trang chủ** (1280×800): thấy đủ hero (tiêu đề, câu phụ, 2 nút, dòng tin cậy) và `HeroPreview`; mép trên của khối "Hệ thống kiểm tra gì" ló ra để gợi cuộn.
- **Bảng điều khiển** (1280×800): thấy `QuickStart`, `ActiveSessionCard` (nếu có), `VerdictStats` và ít nhất 3 hàng đầu của `HistoryTable`.
- **Tải lên** (1280×800): thấy đủ tiêu đề, `Dropzone`, panel thiết lập và nút "Phân tích hợp đồng".
- **Kết quả** (1280×800): thấy đủ **mức kết luận + câu kết luận + con số chính + thẻ finding đầu tiên**. Không chèn gì lên trên `VerdictHero` ngoài `PageHeader` một dòng.

### 5.4 Bo góc, viền, bóng

- Bo góc theo §3 (D5): tag `sm` · nút, ô nhập `md` · thẻ, modal `lg` · dropzone, `VerdictHero` `xl`.
- Thẻ: viền 1px `--color-border` + `--shadow-xs`. Hover thẻ bấm được: `--shadow-sm` và viền `--color-border-strong`.
- `--shadow-lg` chỉ cho lớp nổi (modal, popover, drawer, toast) và `HeroPreview` ở Trang chủ.
- Vạch nhấn trái 3px (màu theo loại) dùng cho: `FindingCard`, thẻ có mâu thuẫn, `FileRow` có ảnh mờ. Đây là dấu hiệu phân loại chính khi quét mắt một danh sách.

### 5.5 Bản đồ route

| Route | Màn | Header | Ghi chú |
|---|---|---|---|
| `/` | `HomeScreen` (§9.4) | `SiteHeader` | Công khai. Người đã có lịch sử vẫn thấy Trang chủ; **không** tự chuyển hướng |
| `/sample` | `SampleReportScreen` (§9.6) | `SiteHeader` | `ReportView` với dữ liệu mẫu |
| `/privacy` | `PrivacyScreen` (§9.7) | `SiteHeader` | Trang văn bản |
| `/app` | `DashboardScreen` (§9.5) | `AppHeader` (nav) | |
| `/upload` | `UploadScreen` (§9.1) | `AppHeader` + `Stepper` bước 1 | Nhận tệp ban đầu qua `location.state.files` khi đi từ `QuickStart` |
| `/sessions/:id/confirm` | `ConfirmScreen` (§9.2) | `AppHeader` + `Stepper` bước 2 | |
| `/sessions/:id/report` | `ReportScreen` (§9.3) | `AppHeader` + `Stepper` bước 3 | |
| `/sessions/:id/*` khi phiên đã hết hạn | `ExpiredScreen` (§9.7) | `AppHeader` (nav) | Theo `SESSION_EXPIRED` |
| `*` | `NotFoundScreen` (§9.7) | `SiteHeader` | |
| `/dev`, `/dev/ui` | §13 | | Chỉ khi `DEV` |

Thoát luồng kiểm tra (bấm logo hoặc "Tổng quan" khi đang ở bước 1–2 và đã có dữ liệu): hỏi lại bằng `Modal` "Rời khỏi lần kiểm tra này?" · "Các tệp vẫn được giữ đến HH:MM, bạn có thể tiếp tục từ Bảng điều khiển." · `secondary` "Ở lại" · `primary` "Rời đi".

---

## 6. Icon

Dùng `lucide-react`, `strokeWidth={1.75}`. Icon luôn đi kèm chữ, trừ `IconButton` (bắt buộc `aria-label` + `Tooltip`).

| Ý nghĩa | Icon Lucide | Cỡ |
|---|---|---|
| Logo | `Scale` | 18 trong ô 32 |
| Dropzone | `CloudUpload` | 28 trong vòng tròn 64 nền brand-50 |
| Tệp ảnh / tệp PDF | `FileImage` / `FileText` | 20 |
| Kéo để sắp xếp | `GripVertical` | 16 |
| Đưa lên / Đưa xuống | `ArrowUp` / `ArrowDown` | 16 |
| Thay tệp khác | `RefreshCw` | 16 |
| Bỏ tệp | `X` | 16 |
| Ghi chú riêng tư | `Lock` | 14 |
| Đồng hồ phiên | `Timer` | 16 |
| Xóa dữ liệu | `Trash2` | 16 |
| Rõ, đã xong, đã chọn | `Check` / `CircleCheck` | 14–16 |
| Lỗi, ảnh mờ, điều khoản bất lợi, Cần cân nhắc | `TriangleAlert` | 16 (tag), 28 (ô lỗi) |
| Mất kết nối | `WifiOff` | 28 |
| Quay lại | `ArrowLeft` | 16 |
| Sửa trường | `Pencil` | 16 |
| Hệ thống suy ra | `Info` | 14 |
| Rủi ro cao | `OctagonAlert` | 20 |
| An toàn | `ShieldCheck` | 20 |
| Chưa đủ căn cứ | `CircleHelp` | 20 |
| Dấu hiệu tín dụng đen | `Siren` | 14 |
| Rủi ro pháp lý, căn cứ pháp luật | `Scale` | 14 |
| Bạn nhận → phải trả | `ArrowRight` | 20 |
| Lãi vượt thang 125% | `ChevronsRight` | 16 |
| Lãi gấp X lần | `TrendingUp` | 24 trong ô 48 |
| Xem trong hợp đồng | `ScanSearch` | 16 |
| Phóng to / thu nhỏ / vừa khung | `ZoomIn` / `ZoomOut` / `Maximize2` | 16 |
| Mở rộng / thu gọn | `ChevronDown` / `ChevronUp` | 16 |
| Hỏi tư vấn viên | `MessageCircle` | 16 |
| Câu hỏi cho bên cho vay | `ListChecks` | 16 |
| Sao chép | `Copy` | 16 |
| In / lưu PDF | `Printer` | 16 |
| Không thấy điều khoản đáng lo | `FileCheck` | 28 |
| Đọc tài liệu · Tìm khoản tiền · Kiểm tra điều khoản (bước phân tích) | `FileSearch` · `Coins` · `Gavel` | 20 |
| Tổng quan (nav) · Kiểm tra mới | `LayoutDashboard` · `Plus` | 16 |
| Tính năng Trang chủ: lãi thực · điều khoản · dấu hiệu tín dụng đen | `Percent` · `ListChecks` · `ShieldAlert` | 20 trong ô 40 nền brand-50 (màu thương hiệu, **không** dùng màu ngữ nghĩa) |
| Điểm tin cậy: tính bằng code · trích dẫn · bạn xác nhận · không thay luật sư | `Calculator` · `Quote` · `UserCheck` · `Info` | 20 |
| Lịch sử · phiên đang dở | `History` · `FileClock` | 16–20 |
| Tìm kiếm · sắp xếp | `Search` · `ArrowUpDown` | 16 |
| Trang trước / sau | `ChevronLeft` / `ChevronRight` | 16 |
| Kiến thức nhanh | `BookOpen` | 20 |

---

## 7. Enum → giao diện

Bảng này là cầu nối giữa `Data_Contracts.md` và UI. Component **phải** map theo đúng bảng, không tự đặt nhãn. Phần nghiệp vụ giữ nguyên bản 1.2; chỉ đổi tên component và token.

### 7.1 `Verdict` → `VerdictHero`

| `verdict` | Nhãn (uppercase) | Icon | Token | Trong hero có thêm |
|---|---|---|---|---|
| `safe` | AN TOÀN | `ShieldCheck` | `--verdict-safe-*` | |
| `caution` | CẦN CÂN NHẮC | `TriangleAlert` | `--verdict-caution-*` | |
| `high_risk` | RỦI RO CAO | `OctagonAlert` | `--verdict-high-*` | |
| `insufficient` | CHƯA ĐỦ CĂN CỨ | `CircleHelp` | `--verdict-insufficient-*` | Nút theo bảng §7.1a |

#### 7.1a Nút trong hero `insufficient`

Theo Data_Contracts §9.4, `insufficient` có 3 nguyên nhân. Xét từ trên xuống, dòng đầu tiên khớp thì dùng:

| # | Điều kiện (trong `Report`) | Nút trong hero | Lý do |
|---|---|---|---|
| 1 | `verdict_reason_code` bắt đầu bằng `OUT_OF_SCOPE_` | **Không có nút** | Bổ sung số liệu không đổi được phạm vi |
| 2 | `branch_status.rule_engine` hoặc `branch_status.clause_analysis` là `error` / `timeout` | "Thử lại" → gọi lại bước phân tích, giữ số liệu đã xác nhận | Lỗi hệ thống |
| 3 | Còn lại (thường là `numbers.rate_zone = unknown`) | "Bổ sung thông tin" → quay lại màn Xác nhận | Thiếu số liệu để tính |

Mọi biến thể `insufficient` đều có **"Hỏi tư vấn viên"** trong `ReportActions` (Kien_truc §7). Ca `OUT_OF_SCOPE_*` không có nút trong hero nên "Hỏi tư vấn viên" là `primary`.

### 7.2 `FindingType` → `Badge` loại phát hiện và vạch trái `FindingCard`

| `type` | Nhãn | Icon | Nền / chữ badge | Vạch trái thẻ |
|---|---|---|---|---|
| `legal_risk` | Rủi ro pháp lý | `Scale` | `--finding-legal-bg` / `-fg` | `--color-primary` |
| `unfavorable` | Điều khoản bất lợi | `TriangleAlert` | `--verdict-caution-bg` / `-label` | `--verdict-caution-line` |
| `fraud_signal` | Dấu hiệu tín dụng đen | `Siren` | `--verdict-high-bg` / `-label` | `--verdict-high-line` |
| `insufficient_basis` | Chưa đủ căn cứ | `CircleHelp` | `--verdict-insufficient-bg` / `-label` | `--verdict-insufficient-line` |

Badge: 12/500, padding 2px 8px, gap 4px, bo `sm`, `align-self: flex-start`.

### 7.3 Trạng thái trường ở màn Xác nhận → `ConfirmField`

> 🟡 **Nguồn dữ liệu chưa chốt** (giữ từ 1.2): cần object `ConfirmView` chứa cả `status`/`confidence` (từ `ExtractionResult`) lẫn `source = derived` (từ `ConfirmedValue`). Xem §15 X3.

Xét từ trên xuống, **dòng đầu tiên khớp thì dùng**:

| # | Điều kiện | Kiểu thẻ | Nền / viền | Tag | Giá trị hiển thị | Hành động |
|---|---|---|---|---|---|---|
| 1 | `status` = `not_stated` | Thiếu | `--field-missing-*` | "Hợp đồng không ghi" (caution) | "— Chưa có" (ink-3) | Nút `secondary md` "+ Thêm <tên trường>" → mở ô nhập tại chỗ |
| 2 | `status` = `unreadable` | Thiếu | `--field-missing-*` | "Ảnh không đọc được" | "— Chưa có" | "+ Thêm…" và link "Thay ảnh trang N" (về màn Tải lên, giữ các tệp khác) |
| 3 🟡 | `status` = `ambiguous` **và** `value` = null | Thiếu | `--field-missing-*` | "Hợp đồng ghi không rõ" | "— Chưa có" | "+ Thêm…"; `SourceQuote` hiện `raw_text` |
| 4 | `source` = `derived` | Suy ra | `--field-inferred-*` | "Hệ thống suy ra – cần bạn xác nhận" (icon `Info`, nền brand-100, chữ primary-hover) | giá trị | Nút `secondary md` "Đúng, <câu xác nhận>" + `ghost` "Sửa" |
| 5 | `status` = `ambiguous` (có `value`) **hoặc** `confidence` < ngưỡng | Tin cậy thấp | `--field-lowconf-bg` + viền **đứt** `--field-lowconf-line` | "Độ tin cậy thấp – <lý do>" (nền surface-sunken, chữ ink-2) | giá trị | `ghost` "Đúng" + "Sửa" |
| 6 | Còn lại | Bình thường | surface, viền border | | giá trị | `ghost` "Đúng" (chỉ trường then chốt chưa xác nhận) + "Sửa" |

- Ngưỡng `confidence` (tạm 0,8) lấy từ cấu hình (Data_Contracts Q5), không viết cứng. `confidence` **chỉ để tô màu**.
- **"Còn N mục cần xác nhận"** đếm: (a) trường then chốt chưa xác nhận, (b) giá trị `derived` chưa bấm "Đúng", (c) câu hỏi bắt buộc của `MoneyItemRow`, `UnaccountedRow` chưa trả lời. **N do backend trả** trong `ConfirmView`.
- Đã xác nhận: thẻ hiện dấu `CircleCheck` 16 màu `--verdict-safe-line` cạnh nhãn + chữ "Đã xác nhận" 12 ink-3; thẻ giữ màu nền theo kiểu nhưng nút "Đúng" ẩn.
- Dưới giá trị luôn có `SourceQuote` (trích dẫn + "· trang N", bấm được → `DocumentViewer` nhảy tới vùng đó). Trường suy ra thì dòng này là cách suy ra.

### 7.4 Chất lượng trang → `QualityBadge`, `FileRow` (`Design.md §7.4` được trích ở `backend/app/contracts/ingest.py`)

| Điều kiện (`PageSet.quality`) | Badge | `FileRow` |
|---|---|---|
| `is_blurry = false` | "Rõ" (icon `Check`, nền `--verdict-safe-bg`, chữ `-label`) | bình thường |
| `is_blurry = true` | "Mờ" (icon `TriangleAlert`, nền `--verdict-caution-bg`, chữ `-label`) | vạch trái 3px `--verdict-caution-line` + câu gợi ý + nút "Thay ảnh khác" |
| `warnings` có lóa (`glare`) | "Có vùng lóa" (caution) | như trên, câu gợi ý khác |

Trang mờ **không chặn** phân tích (chỉ cảnh báo). Chỉ lỗi `INGEST_BLURRY` từ backend mới chuyển sang `ErrorState` (`U5`).

> **Nguồn dữ liệu:** `IntakeSnapshot.page_quality` trả về ngay sau `POST /api/sessions/{id}/pages`, trước khi bấm Phân tích (đã có). Trước khi có phản hồi, `QualityBadge` hiện "Đang kiểm tra…" (Spinner 12). `INGEST_POSSIBLE_GLARE` là **cảnh báo** → badge "Có vùng lóa", không phải lỗi. 🟡 Hai ngưỡng mờ (cảnh báo / chặn) còn là cấu hình thử nghiệm, cần hiệu chỉnh trên ảnh thật (HUNG_HANDOFF §3).

### 7.5 `RateZone` → `RateBar` / `RateMultiple`

Dữ liệu lấy từ `Report.numbers` (ADR 0003): `legal_rate`, `rate_zone`, `cap_multiple`.

**Tông màu theo `rate_zone` (D6)**, dùng cho chấm, sọc, chữ giá trị của `RateBar` và cho `RateMultiple`:

| `rate_zone` | Tông |
|---|---|
| `within_cap`, `near_cap_below` | `safe` |
| `near_cap_above`, `above_cap`, `near_criminal` | `caution` |
| `criminal_level` | `high` (luôn kèm `fraud_signal`, nên D4 vẫn đúng) |
| `unknown` | không màu |

`RateBar` (thanh so sánh):
- **Thang tuyến tính 0–125%.** Vị trí = `min(rate, 1.25) / 1.25`. Mốc 20% ở 16%, mốc 100% ở 80% chiều rộng. Chỉ chuyển sang số thực để vẽ, **sau khi** đã định dạng giá trị hiển thị (§11.2).
- Track cao 10px, bo `full`, nền `--color-surface-sunken` + viền trong 1px `--color-border`.
- Đoạn 0 → `min(rate, 20%)`: `--verdict-safe-line`.
- Đoạn 20% → `rate`: sọc chéo `repeating-linear-gradient(45deg, var(--verdict-<tông>-hatch) 0 4px, var(--verdict-<tông>-bg) 4px 8px)`.
- Vạch mốc 1×20px: mốc 20% màu ink + nhãn "20% · mức tối đa" (12/500); mốc 100% màu ink-4 + nhãn "100%".
- Chấm 16px, bo `full`, viền `0 0 0 3px var(--color-surface)`, màu `--verdict-<tông>-line`, có `Tooltip` hiện giá trị.
- **Vượt thang** (> 125%): chấm ở cuối thang thay bằng `ChevronsRight` 16 cùng màu + nhãn "> 125%".
- Dòng trên thanh: "Lãi thực mỗi năm" (14 ink-2, trái) · giá trị (18/600 `tabular-nums`, màu `--verdict-<tông>-label`, phải).
- `unknown`: track đứt, không chấm, giá trị "Chưa tính được", chỉ vẽ mốc 20%.

`RateMultiple`: ô 48×48 bo `md` nền `--verdict-<tông>-bg` + `TrendingUp` màu `-line` · "Lãi thực **gấp 5,7 lần** mức cho phép" 18px (cụm in đậm 600 màu `-label`) · dòng phụ 14 ink-2 "114,06%/năm so với tối đa 20%/năm".

**Chọn (D2, D15):** `numbers.show_multiple = true` → `RateMultiple`; còn lại → `RateBar`. Backend tính cờ này (ngưỡng `cap_multiple ≥ 2`, so trên `Decimal`); frontend **không** so `cap_multiple`. Tab "Bảng tính" luôn có `RateBar`.

### 7.6 `LenderKind` → `RadioCardGroup` ở `LenderTypePicker`

| Giá trị | Nhãn | Mô tả ngắn (14 ink-2) |
|---|---|---|
| `individual` | Cá nhân | Người quen, chủ nợ cá nhân |
| `pawn_shop` | Tiệm cầm đồ | Có giữ tài sản cầm cố |
| `app_lender` | App vay | Ứng dụng hoặc website cho vay |
| `credit_institution` | Ngân hàng / Công ty tài chính | Tổ chức được cấp phép |
| `unknown` | Tôi chưa rõ | Hệ thống sẽ tự nhận diện từ hợp đồng |

> Nhãn hiện tại trong `vi.ts` (`scan.lenders`) dài hơn bảng này; khi đổi sang `upload.*` (D10) thì thống nhất theo bảng, phần giải thích chuyển sang cột "Mô tả ngắn".

### 7.7 `TriState` → `Segmented`

`yes` → "Có" · `no` → "Không" · `unclear` → "Không rõ". Thứ tự luôn là Có · Không · Không rõ.

### 7.8 `Action` → nhãn hành động gợi ý

| `Action` | Nhãn |
|---|---|
| `do_not_sign` | Chưa nên ký |
| `ask_lender` | Hỏi lại bên cho vay |
| `consult_advisor` | Hỏi tư vấn viên |
| `recapture_photo` | Tải lên ảnh rõ hơn *(giá trị enum giữ nguyên, chỉ đổi nhãn)* |
| `none` | *(không hiện)* |

---

## 8. Component dùng chung

Mỗi component ghi: **mục đích · props chính · quy định hình · trạng thái**. Props chỉ là gợi ý, người làm được đổi tên nhưng giữ đủ ý.

### 8.1 `Button`, `IconButton`

Props: `variant: 'primary' | 'secondary' | 'ghost'`, `size: 'lg' | 'md' | 'sm'`, `icon?`, `iconRight?`, `block?`, `loading?`, `disabled?`, `disabledReason?`.

| Variant | Hình | Dùng cho |
|---|---|---|
| `primary` | Nền `--color-primary`, chữ trắng, `--shadow-xs`. Hover `--color-primary-hover`. Active: dịch xuống 1px | 1 hành động chính mỗi màn |
| `secondary` | Nền surface, viền `--color-border-strong`, chữ ink. Hover nền `--color-surface-sunken` | Hành động phụ: "Chọn tệp", "Câu hỏi nên hỏi bên cho vay" |
| `ghost` | Không viền, chữ `--color-primary`. Hover nền `--color-brand-50` | "Sửa", "Xem trong hợp đồng", "Xóa dữ liệu" |

- Cao: `lg` 48 (16/600, padding ngang 20) · `md` 40 (14/600, padding 16) · `sm` 32 (14/500, padding 12). Bo `md`.
- Icon 16, cách chữ 8.
- `loading`: thay icon trái bằng `Spinner` 16, giữ nguyên độ rộng, `aria-busy="true"`.
- `disabled`: nền `--color-surface-sunken`, chữ ink-3, viền border (không dùng opacity cho `primary` để chữ còn đọc được). Có `disabledReason` thì hiện dòng 14 ink-2 ngay dưới nút, nối bằng `aria-describedby`.
- `IconButton`: vuông 32 hoặc 40, kiểu `ghost` hoặc `secondary`, bắt buộc `aria-label`, kèm `Tooltip` cùng nội dung.

### 8.2 `Card`

Props: `tone?: 'default' | 'missing' | 'lowconf' | 'inferred' | 'clarify' | 'selected' | Verdict`, `padding?: 'md' | 'lg'`, `accent?: FindingType | 'caution'` (vạch trái 3px), `interactive?`.

- Nền surface, viền 1px border, `--shadow-xs`, bo `lg`.
- `tone` đổi nền và viền theo §3. `clarify`: nền surface, viền `--field-missing-line`. `selected`: viền 1.5px `--color-primary` + `--shadow-focus` (thẻ đang được tô trên `DocumentViewer`).
- `padding`: md = 20, lg = 24.

### 8.3 `Badge`

Props: `kind: FindingType | 'clear' | 'blurry' | 'glare' | 'neutral'`. Map theo §7.2 và §7.4. Luôn có chữ; icon tùy loại.

### 8.4 `ConfidenceTag`

Props: `kind: 'inferred' | 'lowconf' | 'not_stated' | 'unreadable' | 'ambiguous'`, `reason?`. Map theo §7.3. 12/500, padding 2px 8px, bo `sm`.

### 8.5 `RadioCard` / `RadioCardGroup` (chọn một, có mô tả)

- Thẻ cao ≥ 64, padding 12 16, viền border, bo `md`, bố cục: vòng radio 16 · nhãn 15/500 · mô tả 14 ink-2.
- Hover: viền border-strong. Đã chọn: viền 1.5px `--color-primary`, nền `--color-brand-50`, vòng radio đặc primary.
- `RadioCardGroup`: lưới 2 cột (≥ 1024 trong panel 5 cột), 1 cột ở < 768; `role="radiogroup"`, phím mũi tên đổi lựa chọn.
- Biến thể `compact` (chip): cao 32, bo `md`, chỉ nhãn — dùng trong thẻ ở màn Xác nhận (ví dụ "Ai nhận khoản này?").

### 8.6 `Segmented`

- Nhóm nút liền nhau, nền surface-sunken, padding 2, bo `md`; mỗi ô cao 32, 14/500.
- Ô đã chọn: nền surface, chữ ink, `--shadow-xs` (kiểu "tab nổi"). Focus: `--shadow-focus`.
- `role="radiogroup"`. Dùng cho `TriState` (§7.7).

### 8.7 `TermText` + `Popover` (thuật ngữ)

- `TermText`: `<button>` không viền, `text-decoration: underline dotted; text-underline-offset: 4px`, màu kế thừa.
- Bấm (hoặc Enter/Space) → mở `Popover` neo vào thuật ngữ; khi mở, thuật ngữ được tô nền `--color-mark`. **Không** mở chỉ bằng hover (người dùng cần đọc lâu, và để chạy được trên màn cảm ứng).
- `Popover`: rộng 320–360, nền surface, viền border, `--shadow-lg`, bo `lg`, padding 16. Nội dung: tiêu đề "<Thuật ngữ> là gì?" 16/600 · giải nghĩa 14 lh 22 · hộp ví dụ (surface-sunken, padding 12, bo `md`) · link "Xem tất cả thuật ngữ" (mở tab Thuật ngữ ở màn Kết quả). Esc hoặc bấm ra ngoài để đóng; focus quay lại thuật ngữ.
- < 768: `Popover` hiển thị thành `Drawer` từ đáy.

### 8.8 `Modal` và `Drawer`

- **`Modal`**: lớp phủ `rgba(14,23,38,.45)`, hộp rộng 560 (hoặc 720 cho nội dung dài), bo `lg`, `--shadow-lg`, padding 24. Đầu: tiêu đề 22/600 + `IconButton` đóng (`X`). Chân: nút, căn phải, `primary` nằm phải cùng. `role="dialog"`, `aria-modal`, khóa focus trong hộp, Esc để đóng, focus quay lại nút đã mở.
- **`Drawer`**: trượt từ phải, rộng 480 (≥ 1024) hoặc 100% (< 768), dùng cho `DocumentViewer` ở `md` và danh sách dài. Cùng quy tắc focus với `Modal`.
- Mở/đóng: `--motion-slow` `--ease-out`; tắt khi `prefers-reduced-motion`.

### 8.9 `Tabs`

- Hàng tab nằm trên viền dưới border; tab 14/600 ink-2, padding 12 4, khoảng cách 24. Tab đang chọn: chữ ink, vạch dưới 2px `--color-primary`. Số đếm kèm theo dạng badge `neutral` ("Điểm cần chú ý 3").
- `role="tablist"`, phím ← → đổi tab, tab đang chọn ghi vào URL (`?tab=findings`) để chia sẻ và để nút Back hoạt động.

### 8.10 `Spinner`, `Skeleton`, `ProgressBar`

- `Spinner`: tròn, viền 2px `--color-brand-100`, `border-top-color: --color-primary`, `--motion-spin`. Cỡ 12, 16 hoặc 20.
- `Skeleton`: khối nền `--color-surface-sunken`, bo `sm`, nhấp nháy opacity 0,55 ↔ 1 (`--motion-pulse`).
- `SkeletonCard`: thẻ default, ba thanh 40% / 65% / 85% × 12 / 20 / 12px.
- `ProgressBar`: cao 6, bo `full`, track surface-sunken, phần chạy `--color-primary`, chuyển `width` bằng `--motion-slow`. Có `role="progressbar"` + `aria-valuenow`.

### 8.11 `LoadingState`

| Dạng | Màn | Cấu trúc |
|---|---|---|
| `steps` | Đang phân tích (`U4`) | Thẻ lg rộng 640, căn giữa, padding 32: eyebrow "ĐANG PHÂN TÍCH" · `h1` "Đang đọc hợp đồng của bạn" · câu phụ "Thường mất khoảng 20 giây. Bạn có thể để tab này chạy nền." · `ProgressBar` + "Bước 2/3" · `AnalysisProgress` (§9.1) · danh sách tên tệp (14 ink-2) · `PrivacyNote` · nút `secondary md` "Hủy" |
| `skeleton-fields` | Xác nhận đang tải (`C2`) | Cột trái: khung xám tỷ lệ A4 của `DocumentViewer`; cột phải: tiêu đề màn giữ nguyên, câu phụ đổi thành `Spinner` 16 + "Đang đọc số liệu từ N trang…", 5 `SkeletonCard`, nút chính tắt |
| `skeleton-report` | Kết quả đang tải (`R6`) | `Spinner` 16 + "Đang tính lãi thực…" · khung hero (thanh 20% / 70% / 50%, 3 ô số) · 3 `SkeletonCard` ở cột chính, 2 ở sidebar |

Vùng chữ trạng thái có `aria-live="polite"`.

### 8.12 `ErrorState`

- Thẻ lg rộng 560, căn giữa, padding 40, gap 16. Ô icon 56×56 bo `lg` nền `--verdict-caution-bg`, icon 28 `--verdict-caution-line`. **Không bao giờ dùng đỏ** (D3).
- `h1` (cỡ 26 trong thẻ này) + mô tả 16 ink-2. Mô tả phải nói **dữ liệu nào vẫn được giữ** ("Các tệp bạn đã tải lên vẫn được giữ trong phiên này"). Không viết cứng số phút: hiện "đến HH:MM" từ `expires_at` của phiên.
- Hàng nút: `primary` (thử lại / thay ảnh) + `ghost` (đường lui).
- Nội dung theo `AppError.code`; câu hiển thị lấy `message_vi`, không có thì lấy từ `vi.ts`.
- Lỗi nhỏ, không làm hỏng cả màn (ví dụ một tệp sai định dạng khi kéo vào) dùng **`Toast`** hoặc dòng lỗi ngay dưới `Dropzone`, không dùng `ErrorState`.

#### 8.12a `AppError.code` → `ErrorState`

Dùng **đúng các mã đã có trong code** (`backend/app/modules/ingest`, …); mã mới phải thêm vào bảng này và Phan_cong §5.4.

| Nhóm | Ví dụ mã | Icon | Nút chính | Nút `ghost` | Màn |
|---|---|---|---|---|---|
| Cảnh báo lóa (**không** phải lỗi) | `INGEST_POSSIBLE_GLARE` | | *(không dùng `ErrorState`)* | | `QualityBadge` "Có vùng lóa" (§7.4) |
| Mất kết nối (frontend tự sinh) | `NETWORK_ERROR` | `WifiOff` | "Thử lại" | đường lui của màn | mọi màn |
| Ảnh mờ | `INGEST_BLURRY` | `TriangleAlert` | "Thay ảnh trang N" | "Quay lại danh sách tệp" | Tải lên (`U5`) |
| Sai định dạng (kể cả `.docx`, D13) / quá dung lượng / quá số trang | `INGEST_INVALID_FILE`, `INGEST_TOO_LARGE`, `INGEST_TOO_MANY_PAGES` | `TriangleAlert` | *(không dùng `ErrorState`)* | | Dòng lỗi dưới `Dropzone` + `Toast` |
| Lỗi đầu vào khác | `INGEST_ORDER_INVALID`, `INGEST_*` còn lại | `TriangleAlert` | "Tải lên lại" | "Quay lại danh sách tệp" | Tải lên |
| Không đọc được hợp đồng | `EXTRACTION_*` | `TriangleAlert` | "Tải lên tệp khác" | "Tự nhập số liệu" | Xác nhận (`C3`) |
| Phiên hết hạn (mã **mới**, cần thêm ở backend) | `SESSION_EXPIRED` | `Timer` | "Bắt đầu lại" | | mọi màn |
| Còn lại | | `TriangleAlert` | "Thử lại" | đường lui của màn | mọi màn |

### 8.13 `EmptyState`

Khung viền **đứt** 1px border-strong, bo `lg`, padding 32, căn giữa, gap 8: icon 28 ink-3 · tiêu đề 18/600 · mô tả 14 ink-2. Ví dụ ở `R3`: "Không thấy điều khoản đáng lo" / "Vẫn nên đọc kỹ và giữ một bản hợp đồng có chữ ký hai bên."

### 8.14 `Disclaimer`, `PrivacyNote`, `Toast`

- `Disclaimer`: thẻ nền surface-sunken, icon `Info` + 14 ink-2. **Bắt buộc** trên mọi biến thể màn Kết quả (cuối sidebar và trong bản in). Câu lấy từ `Report.disclaimer`. Bản rút gọn chung nằm ở Footer.
- `PrivacyNote`: icon `Lock` 14 + 13/400 ink-2: "Tệp được gửi tới dịch vụ AI để đọc và tự xóa sau N phút". N từ `SESSION_TTL_MIN`. Có ở panel thiết lập (Tải lên) và ở `LoadingState steps`.
- `Toast`: góc dưới phải, rộng 360, nền ink, chữ trắng 14, bo `md`, `--shadow-lg`, tự ẩn sau 5 giây, có nút đóng; `role="status"`. Dùng cho thông báo nhẹ: "Đã sao chép danh sách câu hỏi", "Tệp abc.docx không được hỗ trợ".

### 8.15 `AppShell`, `AppHeader`, `Stepper`, `PageHeader`

- `AppShell`/`AppHeader`: theo §5.1.
- `Stepper`: 3 bước "Tải lên" · "Kiểm tra số liệu" · "Kết quả". Mỗi bước: vòng 24 + nhãn 14/500, nối bằng đường 1px border dài 32. **Xong** = vòng nền primary + `Check` trắng; **hiện tại** = vòng viền 2px primary + số, nhãn ink 600; **chưa tới** = vòng viền border-strong + số ink-3, nhãn ink-3. Bước đã xong bấm được để quay lại (giữ dữ liệu). `<ol>` + `aria-current="step"`.
- `PageHeader`: link quay lại (`ghost sm`, `ArrowLeft`) · `h1` · câu phụ 16 ink-2 · vùng nút phải (tối đa 2 nút phụ). Cách nội dung bên dưới 24.

### 8.16 `DocumentViewer` (xem tài liệu gốc)

Props: `pages: { id; index; image_url; width; height }[]`, `highlights: { id; page; bbox?: [x0,y0,x1,y1] (tỷ lệ 0–1); tone: 'active' | 'muted' }[]`, `activeId?`, `onSelectHighlight?(id)`.

- Khung nền `--color-surface-sunken`, bo `lg`, viền border. Thanh công cụ trên (cao 44, nền surface, viền dưới): "Trang 1/3" + nút ‹ › · `ZoomOut` · "100%" · `ZoomIn` · `Maximize2` (vừa khung).
- Cột trái 72px: ảnh thu nhỏ các trang (56×80, bo `sm`, viền border; trang đang xem viền 2px primary; trang có vùng đang chọn có chấm primary 6px).
- Vùng chính: trang hiện trên nền trắng có `--shadow-sm`, cuộn dọc liên tục; phóng 50–200%.
- Vùng tô: `active` = nền `--highlight-fill` + viền 2px `--highlight-line` + bo 2px; `muted` = nền `--highlight-fill-muted`. Khi `activeId` đổi: cuộn mượt tới vùng đó và nháy viền 1 lần (tắt khi reduced-motion).
- Không có `bbox` (chỉ biết trang): nhảy tới trang đó và hiện viền primary quanh **cả trang** + nhãn nhỏ "Câu gốc ở trang này".
- Chỉ hiển thị, không cho chỉnh vùng.

### 8.17 `SplitPane`

Hai cột: trái `DocumentViewer` (`position: sticky; top: header-h + 16; height: calc(100dvh - header-h - 32)`), phải nội dung cuộn. Tỷ lệ mặc định 55 / 45 ở ≥ 1280, 50 / 50 ở 1024–1279. Có tay kéo đổi tỷ lệ (40–65%), nhớ lựa chọn trong `localStorage`. < 1024: chỉ còn cột phải, `DocumentViewer` mở trong `Drawer`.

### 8.18 `TextField`, `MoneyInput`, `Checkbox`

- `TextField`: cao 40, bo `md`, viền border-strong, nền surface, chữ 15. Focus: viền primary + `--shadow-focus`. Lỗi: viền `--verdict-caution-line` + dòng 13 `-label` bên dưới (không dùng đỏ, D3). Nhãn 14/500 ink-2 ở trên, gợi ý 13 ink-3 ở dưới.
- `MoneyInput`: `TextField` + hậu tố "đ" ở bên phải, `inputMode="numeric"`, tự chèn dấu chấm khi gõ, gửi int.
- `Checkbox`: ô 18, bo `sm`, viền border-strong; đã chọn nền primary + `Check` trắng. Nhãn 14 bên phải, cả hàng bấm được.
- `SearchField`: `TextField` có icon `Search` 16 ink-3 ở trái, nút xóa `X` ở phải khi có chữ; lọc khi gõ (debounce 150ms), không cần Enter.

### 8.19 `Accordion`

Mỗi hàng: nút toàn chiều rộng cao ≥ 56, chữ 16/600, `ChevronDown` 16 bên phải (xoay 180° khi mở, `--motion-base`), viền dưới border. Nội dung: 15 ink-2 lh 24, padding dưới 16, `max-width: 68ch`. Nhóm có viền trên border. Nút có `aria-expanded` + `aria-controls`. Cho phép mở nhiều hàng cùng lúc.

### 8.20 `StatTile`

Ô số liệu: nhãn 13/500 ink-2 (kèm icon 16 bên trái nếu có) · con số 30/600 `tabular-nums` ink · dòng phụ 13 ink-3 (tùy chọn). Nhóm ô đặt trong **một** `Card`, ngăn nhau bằng viền trái 1px border (không dùng nhiều thẻ rời). Ô bấm được (lọc): hover nền surface-sunken, đang chọn có vạch dưới 2px primary và `aria-pressed="true"`. Con số luôn màu ink; màu ngữ nghĩa chỉ ở icon.

### 8.21 `DataTable`

- Trong `Card` padding 0. Tiêu đề cột: cao 40, nền surface-sunken, 12/600 uppercase ink-3; cột sắp xếp được có `ArrowUpDown` 14 và `aria-sort`.
- Hàng cao 56, viền dưới border, chữ 14; hover nền `--color-canvas`; cả hàng bấm được khi có hành động mở (Enter khi focus hàng), nút trong hàng dừng lan sự kiện.
- Số căn phải `tabular-nums`; ngày `dd/mm/yyyy · HH:mm`.
- Hàng "đã hết hạn": chữ ink-3, nút mở bị tắt kèm `Tooltip` lý do.
- < 1024: mỗi hàng thành một thẻ xếp dọc (nhãn cột 12 ink-3 trên giá trị).
- Rỗng sau khi lọc: một hàng `EmptyState` gọn "Không có lần kiểm tra nào khớp" + `ghost sm` "Bỏ lọc".

### 8.22 `Pagination`

Dưới bảng, căn phải: "1–10 trong 24" 13 ink-3 · `IconButton` `ChevronLeft` / `ChevronRight`. Ẩn khi ≤ 1 trang. Trang hiện tại ghi vào URL (`?page=2`).

---

## 9. Component theo màn

### 9.1 Màn Tải lên (`components/upload/`, Hưng)

**Bố cục (`U1` rỗng, `U2` có tệp)**. Phần giới thiệu sản phẩm đã chuyển sang Trang chủ (§9.4); màn này là **công cụ**, vào thẳng việc.

```
┌ PageHeader ──────────────────────────────────────────────────────────────────┐
│ ← Tổng quan                                                                   │
│ BƯỚC 1 · TẢI LÊN                                                             │
│ Kiểm tra hợp đồng mới                                           (h1 serif 32) │
│ Tải lên ảnh hoặc PDF hợp đồng. Hệ thống đọc số liệu, tính lãi thực và đối     │
│ chiếu quy định pháp luật.                                                    │
├──────────────────────────────────────────────┬───────────────────────────────┤
│ Dropzone (7 cột)                             │ Panel "Thiết lập phân tích"   │
│  ┌ - - - - - - - - - - - - - - - - - - - ┐   │ (5 cột, sticky)               │
│  ╎        (◯ CloudUpload)                ╎   │  Bên cho vay là ai? *         │
│  ╎  Kéo thả ảnh hoặc PDF hợp đồng vào đây ╎   │  [RadioCard ×5]               │
│  ╎  hoặc [Chọn tệp từ máy] · Ctrl+V để dán ╎   │  ☐ Tôi đồng ý gửi tệp tới AI  │
│  ╎  JPG, PNG, HEIC, PDF · ≤ 10 trang · 30 MB╎   │  🔒 PrivacyNote               │
│  └ - - - - - - - - - - - - - - - - - - - ┘   │  [ Phân tích hợp đồng ]       │
│ CapacityMeter  3/10 trang · 4,2/30 MB         │  lý do khi tắt                │
│ FileList (FileRow …)                         │                               │
└──────────────────────────────────────────────┴───────────────────────────────┘
```

**`Dropzone`** (`common/`, props `size: 'lg' | 'compact'`; `lg` ở màn này, `compact` ở `QuickStart` §9.5)
- Là vùng `<div role="button" tabindex="0">` bọc `<input type="file" multiple accept="…">` ẩn; Enter/Space mở hộp chọn tệp. **Không dùng `capture`** (D1). `accept` lấy từ cấu hình; giới hạn số trang, dung lượng lấy từ `GET /api/config` (`AppConfig.max_pages`, `max_upload_mb`, đã có). Hiện tại `accept` là: `image/jpeg,image/png,image/heic,image/heif,application/pdf,.heic,.heif`.
- Rỗng: cao 300, viền đứt 1.5px border-strong, bo `xl`, nền surface; nội dung căn giữa: vòng 64 nền brand-50 + `CloudUpload` 28 primary · "Kéo thả ảnh hoặc PDF hợp đồng vào đây" 18/600 · "hoặc" + nút `secondary md` "Chọn tệp từ máy" · dòng 13 ink-3 "JPG, PNG, HEIC, PDF · tối đa 10 trang · 30 MB" (số lấy từ cấu hình) · dòng 13 ink-3 "Mẹo: chụp thẳng, đủ sáng, không lóa" (thêm "; có thể dán ảnh bằng Ctrl+V" khi đã làm P2).
- Kéo tệp vào (`dragover`): viền liền 2px primary, nền brand-50, icon nhảy lên 4px, chữ đổi thành "Thả tệp để tải lên". Chuyển bằng `--motion-base`.
- Đã có tệp: thu gọn thành dải cao 88 nằm ngang (icon 20 + "Thêm trang · kéo thả hoặc [chọn tệp]"). Đủ giới hạn: dải bị tắt, chữ "Đã đủ 10 trang".
- **Dán (Ctrl+V)** (P2): lắng nghe `paste` trên trang khi đang ở màn Tải lên; ảnh trong clipboard thêm như một tệp "Ảnh dán lúc HH:MM".
- Tệp `.docx`/`.doc` (D13): **không thêm**, dòng báo "Tệp Word chưa được hỗ trợ. Hãy lưu thành PDF rồi tải lên."
- Tệp không hợp lệ (sai loại, vượt dung lượng, vượt số trang): **không thêm**, hiện dòng lỗi 14 `--verdict-caution-label` + icon dưới dropzone, liệt kê tên tệp và lý do; đồng thời `Toast`.
- Frontend nén ảnh về cạnh dài ~2000px trước khi gửi (Phan_cong §6.3). HEIC không xem trước được trên trình duyệt thì hiện icon `FileImage` thay ảnh thu nhỏ.

**`CapacityMeter`**: hàng 14 ink-2 "3/10 trang · 4,2 MB/30 MB" + `ProgressBar` mảnh 4px theo **trang**; khi ≥ 80% dung lượng thì chữ dung lượng đổi màu `--verdict-caution-label`. Số trang của PDF chỉ biết sau khi backend render → trước đó hiện "PDF · đang đếm trang".

**`FileList`** + **`FileRow`**
- Tiêu đề "Tệp đã thêm" 16/600 + số đếm; bên phải link `ghost sm` "Bỏ tất cả".
- `FileRow` (cao ≥ 72, viền dưới border, padding 12 0): `GripVertical` (kéo để sắp xếp) · ô số thứ tự 24 (nền ink, chữ trắng 12/600, bo `sm`) · ảnh thu nhỏ 44×62 (bo `sm`, viền border; PDF hiện trang đầu hoặc `FileText`) · tên tệp 14/500 (cắt giữa nếu dài) + dòng 13 ink-3 "PDF · 3 trang · 2,1 MB" · `QualityBadge` · `IconButton` `ArrowUp` / `ArrowDown` · `IconButton` `RefreshCw` "Thay tệp" · `IconButton` `X` "Bỏ tệp".
- Sắp xếp: kéo thả **hoặc** nút ↑ ↓ (bàn phím); thứ tự gửi lên là `order` (HUNG_HANDOFF: hoán vị 0-based của danh sách tệp, trang trong một PDF giữ thứ tự gốc). Kéo: hàng nổi `--shadow-md`, chỗ thả có vạch 2px primary.
- Hàng có ảnh mờ/lóa: vạch trái 3px `--verdict-caution-line`, dưới tên có câu 13 `-label` "Ảnh hơi mờ, số liệu có thể bị đọc sai" + nút `secondary sm` "Thay ảnh khác".
- Bấm ảnh thu nhỏ → `Modal` xem ảnh lớn.

**`LenderTypePicker`**: nhãn "Bên cho vay là ai?" 16/600 + " · bắt buộc" 14 ink-3; dưới là `RadioCardGroup` theo §7.6. Mặc định **chưa chọn** (không chọn sẵn `unknown`), để người dùng phải nghĩ một lần.

**`ConsentCheck`**: `Checkbox` "Tôi đồng ý gửi tệp hợp đồng tới dịch vụ AI để đọc nội dung." + link "Dữ liệu được xử lý thế nào?" (mở `Popover`).

**Panel "Thiết lập phân tích"**: `Card lg`, sticky `top: header-h + 24`. Thứ tự: `LenderTypePicker` · `ConsentCheck` · `PrivacyNote` · nút `primary lg block` "Phân tích hợp đồng" (icon phải `ArrowRight`). Lý do tắt, xét từ trên xuống: "Thêm ít nhất 1 trang hợp đồng" → "Chọn bên cho vay để tiếp tục" → "Đồng ý gửi tệp để tiếp tục".

**`AnalysisProgress`** (`U4`)
- `<ol>` 3 bước: "Đọc tài liệu" (`FileSearch`) · "Tìm các khoản tiền" (`Coins`) · "Kiểm tra điều khoản" (`Gavel`). Hàng cao 56, viền dưới border, gap 12, chữ 15.
- Ô trạng thái 28: **xong** = nền primary + `Check` trắng, chữ ink-2 + thời gian "2,1 giây" 13 ink-3 (nếu backend trả) · **đang chạy** = `Spinner` 20, chữ ink 600 · **chưa tới** = viền border-strong + số 13 ink-3, chữ ink-3.

### 9.2 Màn Xác nhận (`components/confirm/`, Hưng)

**Bố cục (`C1`)**: `SplitPane` trong workspace 1440.

```
┌ PageHeader: ← Tải lên · "Kiểm tra lại số liệu" · "AI có thể đọc nhầm. Đối chiếu với bản gốc bên trái, sửa nếu sai." ┐
├──────────────────────────────────────┬──────────────────────────────────────────┤
│ DocumentViewer (sticky)              │ ConfirmSummary: 3 cần xác nhận · 1 thiếu · │
│  ┌──┐ ┌─────────────────────────┐    │                1 suy ra   [Chỉ hiện mục cần xử lý ☐] │
│  │p1│ │  trang 1, vùng tô trường │    │ InconsistencyNotice (nếu có)              │
│  │p2│ │  đang chọn               │    │ FieldGroup "Bên cho vay"                  │
│  └──┘ └─────────────────────────┘    │ FieldGroup "Số tiền và ngày"              │
│                                      │ FieldGroup "Lãi và lịch trả"              │
│                                      │ FieldGroup "Khoản tiền cần làm rõ"        │
│                                      │ FieldGroup "Số tiền chưa rõ là gì"        │
│                                      ├──────────────────────────────────────────┤
│                                      │ ActionBar (sticky đáy cột phải)           │
└──────────────────────────────────────┴──────────────────────────────────────────┘
```

**Liên kết hai cột**: focus hoặc hover một `ConfirmField` → `DocumentViewer.activeId` = vùng `evidence` của trường đó; bấm một vùng tô trên tài liệu → cuộn cột phải tới thẻ tương ứng và đặt tone `selected`. Bấm "· trang N" trong `SourceQuote` cũng nhảy tới vùng.

**`ConfirmSummary`**: hàng các `Badge` đếm (số do backend trả hoặc đếm phần tử trong `view/rules.ts`) + `Checkbox` "Chỉ hiện mục cần xử lý" (lọc ẩn các thẻ Bình thường đã xác nhận).

**`FieldGroup`**: tiêu đề `h3` 18/600 + mô tả 14 ink-2 (tùy chọn) + các thẻ, gap 12. Thứ tự cố định:
1. `InconsistencyNotice` (nếu có), trên cùng.
2. "Bên cho vay": `LenderKindField`.
3. "Số tiền và ngày": Số tiền ghi trên giấy → Số tiền bạn thực nhận → Ngày nhận tiền.
4. "Lãi và lịch trả": Lãi ghi trên giấy → Lịch trả → Lãi phạt.
5. "Khoản tiền cần làm rõ": `MoneyItemRow`.
6. "Số tiền chưa rõ là gì": `UnaccountedRow`.

**`ConfirmField`**: theo §7.3. Bố cục trong thẻ (padding 16, gap 8):
1. Hàng đầu: nhãn trường 14/500 ink-2 (bọc `TermText` nếu là thuật ngữ) + `ConfidenceTag` (nếu có) ở trái · nút `ghost sm` "Sửa" ở phải.
2. Giá trị: 18/600 `tabular-nums` (hoặc `display_vi` với trường phức hợp).
3. `SourceQuote`.
4. Hành động xác nhận (nếu có).
- **Sửa tại chỗ**: bấm "Sửa" → giá trị thành `TextField`/`MoneyInput`/date + nút `primary sm` "Lưu" và `ghost sm` "Hủy". Enter = Lưu, Esc = Hủy. Không mở modal.

**`MoneyItemRow`** (tone `clarify`, gap 16)
- Eyebrow "KHOẢN TIỀN CẦN LÀM RÕ" 12/600 `--verdict-caution-label`; tên + số tiền 18/600 ("Phí hồ sơ · 2.000.000đ"); `SourceQuote`.
- Các câu hỏi xếp thành **lưới 2 cột** (≥ 1280; 1 cột khi hẹp), mỗi câu: câu hỏi 14/500 + bộ chọn bên dưới, gap 8:
  - "Ai nhận khoản này?" → `RadioCard compact`: Bên cho vay (`lender`) · Người khác (`third_party`). **Không có "Không rõ"** (Data_Contracts §7). Bắt buộc.
  - "Có được trả lại không?" → `Segmented` (`refundable`).
  - Chỉ khi chọn "Người khác": "Có bắt buộc phải trả mới được vay không?" (`mandatory`) và "Người nhận có do bên cho vay chỉ định không?" (`payee_designated_by_lender`), `Segmented`. Chọn "Bên cho vay" thì **không hỏi** `mandatory` (Data_Contracts §8.2).
  - `payer`, `deducted_from_disbursement`, `amount`, `occurrences`: hiện sẵn theo giá trị trích xuất, có "Sửa". `payer = unknown` → câu hỏi bắt buộc "Ai trả khoản này?" (Bạn · Bên cho vay · Người khác).
- Câu hỏi bắt buộc chưa trả lời: câu hỏi có chấm 6px `--verdict-caution-line` bên trái.

**🟡 `LenderKindField`**: thẻ thường: nhãn "Bên cho vay" + giá trị (nhãn §7.6) + "Sửa" → mở `RadioCardGroup compact` trong thẻ. Đổi giá trị thì hiện dòng 14 ink-2 "Đổi loại bên cho vay sẽ phân tích lại các điều khoản". Nếu `Classification.lender_kind` khác lựa chọn ở màn Tải lên: tone `inferred`, tag "Hệ thống nhận ra khác lựa chọn của bạn", kèm `SourceQuote` từ `signals[].evidence`.

**🟡 `UnaccountedRow`** (tone `clarify`): eyebrow "SỐ TIỀN CHƯA RÕ LÀ GÌ" · số tiền 18/600 (hoặc "— Không rõ số tiền") · `SourceQuote` từ `raw_text`. Câu hỏi "Khoản này là gì?" → `RadioCard compact` theo `UnaccountedAction`: "Không phải tiền phải trả" (`ignore`) · "Là một khoản phí riêng" (`add_as_money_item`) · "Thuộc một số liệu ở trên" (`part_of_field`). `add_as_money_item` → mở câu hỏi giống `MoneyItemRow` ngay bên dưới; `part_of_field` → `RadioCard compact` liệt kê các trường tiền. Bắt buộc.

**🟡 `InconsistencyNotice`**: thẻ nền `--verdict-caution-bg`, viền `--verdict-caution-line` 1px, bo `md`, icon `TriangleAlert` 16, câu 14 `-label` theo `detail_code` (template, không tự ghép); mỗi mâu thuẫn có link "Xem" cuộn tới thẻ đầu tiên trong `fields`. Thẻ liên quan có vạch trái 3px caution. Chỉ cảnh báo, không chặn.

**ActionBar màn Xác nhận**: dính đáy cột phải, nền surface, viền trên border, padding 16 24, `--shadow-md` hướng lên. Trái: "Còn N mục cần bạn xác nhận" 14/500 (bấm → cuộn tới mục đầu tiên) hoặc "Đã xác nhận đủ" + `CircleCheck` xanh khi N = 0. Phải: `primary lg` "Xác nhận và xem kết quả". N > 0 thì nút **tắt**, dòng trái là lý do (`aria-describedby`).

### 9.3 Màn Kết quả (`components/report/`, Lộc)

> **Nguồn dữ liệu** (ADR 0003): mọi component dưới đây chỉ đọc từ `Report` (qua `ReportViewProps`, §13.3). `Design.md §9.3` được trích ở `backend/app/contracts/report.py` (glossary ví dụ, `questions_for_lender`).

**Bố cục (`R1`)**

```
┌ PageHeader: "Kết quả kiểm tra" · "hopdong_vay.pdf · 3 trang · phân tích lúc 14:32"   [In / lưu PDF] [Kiểm tra hợp đồng khác] ┐
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ VerdictHero (12 cột)                                                                             │
│  [▣ RỦI RO CAO]                                         │ Bạn nhận        →   Phải trả sau 6 tháng │
│  Lãi thực khoảng 114%/năm, gấp 5,7 lần mức tối đa…       │ 8.000.000đ           13.400.000đ         │
│  (h2 22/600, màu -ink)                                  │ RateMultiple / RateBar                   │
├───────────────────────────────────────────────────────────┬──────────────────────────────────────┤
│ Tabs: Điểm cần chú ý 3 · Xem trên hợp đồng · Bảng tính ·   │ RiskSummary (sticky)                 │
│       Căn cứ pháp luật · Thuật ngữ                         │ ReportActions "Việc nên làm"          │
│ FindingList / ContractHighlights / CalcBreakdown / …       │ Disclaimer · Xóa dữ liệu của tôi     │
└───────────────────────────────────────────────────────────┴──────────────────────────────────────┘
```

**`VerdictHero`**: `Card` tone theo `Report.verdict`, bo `xl`, padding 32, viền 1px `--verdict-*-line` 40% + vạch trên 4px `--verdict-*-line`. Lưới 7 + 5 (1 cột ở < 1024):
- Trái: dòng nhãn (ô 40 bo `md` nền surface chứa icon 20 màu `-line` + nhãn uppercase §7.1 màu `-label`) · `headline` 22/600 lh 30 màu `-ink` (thuật ngữ bọc `TermText`) · ca `insufficient`: nút theo §7.1a (`primary md`).
- Phải: `KeyNumbers` + `RateBar`/`RateMultiple` (§7.5), ngăn với cột trái bằng viền trái 1px border (≥ 1024).

**`KeyNumbers`**: lưới `1fr auto 1fr`, căn đáy: "Bạn nhận" + `numbers.amount_received` · `ArrowRight` 20 ink-3 · "Phải trả sau <kỳ hạn>" + `numbers.total_paid` (căn phải). Nhãn 14 ink-2, số 30/600. `numbers.term` null → nhãn "Phải trả". `Report.numbers` null (`OUT_OF_SCOPE_*`) → **không** hiện, cột phải của hero hiện thay câu lý do phạm vi.

**`RiskSummary`** (đầu sidebar): `Card md`, tiêu đề "Tóm tắt" 16/600; mỗi `FindingType` có trong danh sách là một hàng: `Badge` · số lượng (18/600, phải). Bấm một hàng → lọc tab "Điểm cần chú ý" theo loại. Không có finding → ẩn thẻ.

**`FindingList`** + **`FindingCard`**
- Tiêu đề nhóm trong tab: "N điểm cần chú ý" (biến thể thiếu căn cứ: "Đã thấy N điểm cần chú ý"); bộ lọc loại hiện thành chip có nút bỏ lọc.
- **Thu gọn**: `Card md` có vạch trái theo loại (§7.2) · hàng trên: `Badge` loại + (bên phải) "Trang N, Điều M" 13 ink-3 · tiêu đề 18/600 · tác động 15 ink-2 · hàng nút `ghost sm`: "Xem chi tiết" (`ChevronDown`) · "Xem trong hợp đồng" (`ScanSearch`). Cả thẻ bấm được để mở.
- **Mở rộng** (tại chỗ, `--motion-base`): thêm 3 khối, mỗi khối có eyebrow 12/600 ink-3 + nội dung, gap 8:
  1. "NGUYÊN VĂN HỢP ĐỒNG · TRANG N, ĐIỀU M" → hộp trích dẫn: nền surface-sunken, vạch trái 3px border-strong, bo `md`, padding 16, **serif italic 15** lh 24. Phần quan trọng bọc `<mark>` nền `--color-mark`.
  2. "CÁCH TÍNH" → 15 `tabular-nums`, kết quả cuối 600.
  3. "CĂN CỨ PHÁP LUẬT" → `CitationList`: mỗi citation là nút `secondary sm` (icon `Scale` 14, chữ 13/500 primary-hover) "BLDS 2015, Điều 468" mở `url` ở tab mới (`rel="noopener"`).
  4. `ghost sm` "Thu gọn" (`ChevronUp`).
- Thứ tự thẻ giữ đúng thứ tự `findings` từ API; frontend không sắp lại (lọc theo loại thì giữ thứ tự tương đối).
- Deep link: `?tab=findings&finding=<id>` mở sẵn thẻ đó.

**`ContractHighlights`** (tab "Xem trên hợp đồng", `R2`): `SplitPane` thu nhỏ trong cột chính: trái `DocumentViewer` với một vùng tô cho mỗi finding có `quote` (tone theo vạch trái của loại); phải danh sách finding rút gọn (badge + tiêu đề). Bấm qua lại giữa hai bên như màn Xác nhận. **P0:** tô theo trang (`quote.page`, bắt buộc có). **P2:** tô chính xác vùng khi `quote.bbox` có giá trị (Data_Contracts §11: `bbox = null` trong MVP). Tab chỉ hiện khi `pages` không rỗng.

**`CalcBreakdown`** (tab "Bảng tính"): `RateBar` (luôn có) · bảng `breakdown.cashflows` (cột Ngày · Khoản · Số tiền; tiêu đề cột 12/600 uppercase ink-3; hàng cao 44, viền dưới border, số căn phải `tabular-nums`, số âm dùng dấu "−") · bảng `breakdown.cost_items` (Khoản · Tổng · Lý do tính vào chi phí vay). `Report.breakdown` null → ẩn tab.

**Tab "Căn cứ pháp luật"**: danh sách các citation duy nhất từ `findings[].citations` 🟡 (backend nên trả sẵn danh sách gộp, §15) — mỗi hàng: nhãn 15/500 + link mở tab mới.

**`Glossary`** (tab "Thuật ngữ"): danh sách định nghĩa dạng `<dl>`, 2 cột ở ≥ 1280: thuật ngữ 16/600 · giải nghĩa 15 · ví dụ trong hộp surface-sunken. Nội dung `Report.glossary`.

**`ReportActions`** (sidebar): `Card md` tiêu đề "Việc nên làm" 16/600 + nút `lg block`, gap 8. Vai trò nút theo biến thể (mỗi màn tối đa 1 `primary`):

| Biến thể | "Hỏi tư vấn viên" | "Câu hỏi nên hỏi bên cho vay" |
|---|---|---|
| `high_risk`, `caution` | `primary lg` | `secondary lg` |
| `safe` | không có | `secondary lg` |
| `insufficient` (có nút trong hero) | `secondary lg` | `secondary lg` |
| `insufficient` + `OUT_OF_SCOPE_*` | `primary lg` | không có |

- Ca `insufficient` có nút trong hero: nút đó là `primary` của màn, nên ở sidebar không có `primary`.

**`QuestionsModal`**: `Modal` 560 "Câu hỏi nên hỏi bên cho vay" · danh sách đánh số 15 lh 24 (`Report.questions_for_lender`, backend gộp, lọc trùng) · chân: `secondary` "Sao chép danh sách" (`Copy`, clipboard + `Toast`) · `primary` "Đóng". Ngoại lệ §1.5: trong modal, nút đóng là hành động chính.

**Bản in** (`print.css`): ẩn header, sidebar actions, tabs; in liên tiếp hero → toàn bộ finding ở dạng mở rộng → bảng tính → căn cứ → thuật ngữ → disclaimer; nền trắng, giữ màu badge (`print-color-adjust: exact`), chân trang có "ConstractVerify · <ngày giờ> · không thay thế tư vấn pháp lý".

---

### 9.4 Trang chủ (`components/home/`, `/`)

Mục đích: trong 5 giây người mới hiểu **app làm gì, vì sao tin được, bắt đầu ở đâu**. Trang công khai, không cần dữ liệu từ API (trừ `HeroPreview` dùng báo cáo mẫu tĩnh).

**Bố cục (`H1`)**: từ trên xuống, mỗi khối cách nhau `--space-20` (80), container 1200.

```
┌ SiteHeader ──────────────────────────────────────────────────────────────────────────┐
├──────────────────────────────────────────────┬───────────────────────────────────────┤
│ TRỢ LÝ KIỂM TRA HỢP ĐỒNG VAY                  │  HeroPreview                          │
│ Biết rõ lãi thực và rủi ro                    │  ┌ Báo cáo mẫu · hợp đồng giả ───────┐ │
│ trước khi ký hợp đồng vay       (serif 44)    │  │ [▣ RỦI RO CAO]  Lãi thực ~114%/năm │ │
│ Tải lên ảnh hoặc PDF. Hệ thống tính lãi thực, │  │ 8.000.000đ → 13.400.000đ           │ │
│ kể cả phần ẩn trong phí và khấu trừ, rồi đối  │  │ ▸ Phí hồ sơ 2.000.000đ bị trừ trước│ │
│ chiếu quy định pháp luật.                     │  │ ▸ Phạt chậm trả 5%/ngày            │ │
│ [ Bắt đầu kiểm tra → ]  [ Xem báo cáo mẫu ]   │  └────────────────────────────────────┘ │
│ 🔒 Không cần tài khoản · Tệp tự xóa sau N phút │                                       │
├──────────────────────────────────────────────┴───────────────────────────────────────┤
│ FeatureGrid "Hệ thống kiểm tra gì" (3 thẻ)                                            │
│ HowItWorks "Cách hoạt động" (3 bước)                                                  │
│ TrustPoints "Vì sao kết quả đáng tin" (4 điểm, nền surface-sunken toàn chiều ngang)    │
│ ScopeList "Hỗ trợ / chưa hỗ trợ"                                                      │
│ PrivacyBand "Dữ liệu của bạn"                                                         │
│ Faq                                                                                   │
│ FinalCta                                                                              │
├ SiteFooter ───────────────────────────────────────────────────────────────────────────┤
```

**`HomeHero`**: lưới 6 + 6 (≥ 1024; 1 cột ở dưới, preview xuống dưới), padding trên 64, dưới 48.
- Eyebrow 12/600 uppercase primary · Hero serif 44 (`--text-hero`) · câu phụ 18 lh 28 ink-2 (`max-width: 52ch`).
- Hàng nút (gap 12): `primary lg` "Bắt đầu kiểm tra" (`ArrowRight` phải, → `/upload`) · `secondary lg` "Xem báo cáo mẫu" (→ `/sample`).
- Dòng tin cậy 13 ink-3, các ý cách nhau bằng " · ": `Lock` "Không cần tài khoản" · "Tệp tự xóa sau N phút" (N từ `SESSION_TTL_MIN`) · "Che số CCCD, số điện thoại".
- Người đã có lịch sử (D12): thêm link `ghost sm` "Tiếp tục ở Bảng điều khiển →" dưới hàng nút. Đây là thông tin cục bộ của trình duyệt, chỉ ảnh hưởng một link.

**`HeroPreview`**: render **component thật** (`VerdictHero` thu gọn + 2 `FindingCard` thu gọn) với dữ liệu `content/sample-report.json`, đặt trong `Card` bo `xl`, `--shadow-lg`, padding 20, nền canvas; nhãn trên cùng `Badge neutral` "Báo cáo mẫu · hợp đồng giả". Không xoay, không phối cảnh 3D. Khối có thuộc tính `inert` (không focus vào bên trong) và cả khối là link tới `/sample` với `aria-label="Xem báo cáo mẫu"`. Không tải được dữ liệu mẫu → ẩn khối, hero giữ 1 cột.

**`FeatureGrid`** ("Hệ thống kiểm tra gì"): `h2` 22/600 + câu phụ 16 ink-2, lưới 3 thẻ `Card lg`. Mỗi thẻ: icon trong ô 40 nền brand-50 (§6) · tiêu đề 18/600 · mô tả 15 ink-2 · một ví dụ 14 italic ink-2 trong hộp surface-sunken. Ba thẻ:
1. **Lãi suất thực**: "Cộng mọi khoản phí, tiền bị trừ trước, lịch trả để ra lãi thực mỗi năm." Ví dụ: "Ghi 2%/tháng nhưng trừ phí 20% → lãi thực có thể trên 100%/năm."
2. **Điều khoản bất lợi**: "Phạt chậm trả, trả trước hạn, quyền đơn phương đổi điều kiện."
3. **Dấu hiệu tín dụng đen**: "Mức lãi, cách đòi nợ, giữ giấy tờ có dấu hiệu bất thường."

**`HowItWorks`** ("Cách hoạt động"): 3 bước ngang, nối bằng đường đứt 1px border-strong; mỗi bước: vòng 40 viền primary + số 16/600 primary · tiêu đề 16/600 · mô tả 14 ink-2 · thời lượng 13 ink-3. (1) "Tải lên" – "Ảnh hoặc PDF, tối đa 10 trang." – "dưới 1 phút" · (2) "Kiểm tra số liệu" – "Bạn đối chiếu số liệu AI đọc được với bản gốc." – "1–2 phút" · (3) "Nhận kết quả" – "Kết luận, lãi thực, điều khoản cần chú ý, căn cứ pháp luật." – "khoảng 20 giây". Số liệu thời lượng lấy từ `vi.ts` và phải khớp số đo thực (Phan_cong §7 ngày 5).

**`TrustPoints`** ("Vì sao kết quả đáng tin"): dải nền surface-sunken toàn chiều ngang, padding dọc 64; lưới 4 cột (2 ở `md`, 1 ở `sm`), mỗi điểm: icon 20 primary · tiêu đề 16/600 · 2 dòng 14 ink-2.
1. `Calculator` **Tính bằng code, không đoán**: con số tính bằng công thức cố định, chạy lại luôn ra cùng kết quả.
2. `Quote` **Có trích dẫn**: mỗi điểm cần chú ý chỉ ra trang, điều khoản và điều luật.
3. `UserCheck` **Bạn xác nhận trước khi tính**: AI chỉ đọc số liệu; bạn sửa nếu sai.
4. `Info` **Không thay luật sư**: hỗ trợ cảnh báo sớm, ca phức tạp nên hỏi tư vấn viên.

**`ScopeList`**: 2 cột cạnh nhau trong một `Card lg`: "Đang hỗ trợ" (icon `Check` 16 safe-line) và "Chưa hỗ trợ" (icon `X` 16 ink-3), mỗi cột 3–4 dòng 15. Nội dung theo **Rule.md §3.1–§3.2** (hợp đồng vay dân sự tiếng Việt, vay cá nhân, cầm đồ, app vay / ngoài phạm vi: hợp đồng ngân hàng phức tạp, thế chấp nhà đất…). Đây là chữ cố định nhưng mang nghĩa nghiệp vụ, nên khi Rule.md đổi phạm vi thì **phải** sửa `vi.ts` theo (§14).

**`PrivacyBand`**: `Card lg` 2 cột 7 + 5: trái `h2` "Dữ liệu của bạn" + 4 gạch đầu dòng 15 (gửi tới dịch vụ AI để đọc · tự xóa sau N phút hoặc khi bấm "Xóa dữ liệu" · che CCCD/số điện thoại trong log · lịch sử tóm tắt chỉ lưu trên trình duyệt của bạn) + link "Đọc chính sách quyền riêng tư" (→ `/privacy`). Phải: minh họa bằng **sơ đồ** đơn giản (3 ô nối mũi tên: "Trình duyệt của bạn" → "Máy chủ ConstractVerify (tự xóa sau N phút)" → "Dịch vụ AI đọc ảnh"), vẽ bằng SVG theo token, không dùng ảnh minh họa.

**`Faq`**: `h2` "Câu hỏi thường gặp" + `Accordion` 5–6 câu, rộng tối đa 760, căn giữa: Có mất phí không? · Hợp đồng nào được hỗ trợ? · Kết quả có giá trị pháp lý không? · Dữ liệu được lưu ở đâu, bao lâu? · Ảnh chụp bằng điện thoại có dùng được không? · Nếu AI đọc sai số liệu thì sao?

**`FinalCta`**: `Card` nền brand-50, viền brand-100, bo `xl`, padding 48, căn giữa: `h2` serif 32 "Kiểm tra hợp đồng trước khi đặt bút ký" · câu phụ 16 ink-2 · `primary lg` "Bắt đầu kiểm tra".

**`SiteFooter`**: nền ink, 3 cột: logo + câu disclaimer ngắn (14, chữ `--color-brand-200`, không dùng opacity) · link "Quyền riêng tư", "Báo cáo mẫu", "Câu hỏi thường gặp" · "Dự án cho MoMo Challenge · phiên bản x.y". Dùng chung cho mọi trang.

### 9.5 Bảng điều khiển (`components/dashboard/`, `/app`)

Mục đích: **nơi làm việc** của người dùng quay lại: bắt đầu kiểm tra mới nhanh nhất, tiếp tục lần đang dở, xem lại các lần đã kiểm tra. Dữ liệu đến từ `state/history.ts` và `state/activeSession.ts` (D12). **Không cần API mới**: hàng lịch sử suy trạng thái từ `expires_at` đã lưu; riêng phiên đang dở được hỏi lại bằng `GET /api/sessions/{id}` (`SessionInfo`, đã có).

**Bố cục (`D1`)**: container 1200, `AppHeader` có nav "Tổng quan" đang chọn.

```
┌ PageHeader: "Tổng quan" · "Các lần kiểm tra trên trình duyệt này"           [+ Kiểm tra hợp đồng mới] ┐
├──────────────────────────────────────────────────────────┬────────────────────────────────────────────┤
│ QuickStart (8 cột)                                       │ ActiveSessionCard (4 cột)                  │
│  ┌ - - - - - - - - - - - - - - - - - - - - - - - - - ┐   │  ĐANG DỞ · Bước 2/3 Kiểm tra số liệu        │
│  ╎ (CloudUpload) Kéo thả hợp đồng vào đây để bắt đầu ╎   │  hopdong_vay.pdf · 3 trang                  │
│  ╎ hoặc [Chọn tệp]                                    ╎   │  ⏱ Tự xóa lúc 15:02                         │
│  └ - - - - - - - - - - - - - - - - - - - - - - - - - ┘   │  [ Tiếp tục ]            Bỏ lần này          │
├──────────────────────────────────────────────────────────┴────────────────────────────────────────────┤
│ VerdictStats: Tổng 12 │ ⬣ Rủi ro cao 3 │ ⚠ Cần cân nhắc 4 │ ✓ An toàn 4 │ ? Chưa đủ căn cứ 1          │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ HistoryToolbar: [🔍 Tìm theo tên tệp]  [Tất cả|Rủi ro cao|Cần cân nhắc|An toàn|Chưa đủ căn cứ]  Xóa lịch sử │
│ HistoryTable                                                                                          │
│  Hợp đồng            Ngày kiểm tra      Kết luận        Lãi thực/năm   Bên cho vay   Báo cáo           │
│  📄 hopdong_vay.pdf  28/11/2026 14:32   [RỦI RO CAO]    114,06%        App vay       Xem được đến 15:02 › │
│  🖼 giay_vay.jpg     20/11/2026 09:10   [AN TOÀN]       18%            Cá nhân       Đã tự xóa          │
│ Pagination                                                                                            │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ LearnCards (P2, 3 thẻ)                                                                                   │
│ HistoryNotice: 🔒 Lịch sử chỉ lưu trên trình duyệt này, không gửi lên máy chủ. [Tắt lưu lịch sử]          │
└───────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

**`PageHeader`**: `h1` serif 32 "Tổng quan" · câu phụ "Các lần kiểm tra trên trình duyệt này" · nút phải `primary lg` "Kiểm tra hợp đồng mới" (`Plus`, → `/upload`). Đây là `primary` duy nhất của màn.

**`QuickStart`**: `Dropzone size="compact"` (cao 160, viền đứt, bo `xl`): `CloudUpload` 24 trong vòng 48 · "Kéo thả hợp đồng vào đây để bắt đầu" 16/600 · `secondary md` "Chọn tệp" · dòng giới hạn 13 ink-3. Thả/chọn tệp → chuyển sang `/upload` với `location.state.files`, tệp đã nằm sẵn trong `FileList`. Tệp không hợp lệ được báo ngay ở màn Tải lên (`U6`), không báo ở đây.

**`ActiveSessionCard`** (chỉ khi có phiên chưa xong và còn hạn):
- `Card md`, vạch trên 3px primary. Eyebrow "ĐANG DỞ" 12/600 primary · "Bước 2/3 · Kiểm tra số liệu" 16/600 · tên tệp 14 ink-2 (tối đa 2 tên + "và N tệp khác") · `Timer` 14 + "Tự xóa lúc HH:MM" 13 ink-3 (từ `expires_at`).
- Nút `secondary md` "Tiếp tục" (→ đúng bước) + `ghost sm` "Bỏ lần này" (gọi xóa phiên, hỏi lại bằng `Modal`).
- Không có phiên đang dở → thay bằng thẻ **"Mẹo để kết quả chính xác"**: 3 dòng 14 (`Check` 14 primary): "Chụp thẳng, đủ sáng, không lóa" · "Tải đủ mọi trang, kể cả phụ lục" · "Có bản PDF gốc thì dùng PDF".
- Phiên đang ở bước "Đang phân tích" → dòng trạng thái có `Spinner` 12 "Đang phân tích…", nút "Xem tiến trình".

**`VerdictStats`**: một `Card` chứa 5 `StatTile` (§8.20): "Tổng số lần kiểm tra" + 4 mức `Verdict` với icon và nhãn §7.1. Đếm từ danh sách lịch sử bằng `countByVerdict` trong `view/rules.ts` (hiển thị, §1.6). Bấm ô mức → đặt bộ lọc của bảng; bấm lại để bỏ. Ẩn khi lịch sử rỗng.

**`HistoryToolbar`**: `SearchField` rộng 320 (tìm theo tên tệp, không phân biệt dấu) · `Segmented` lọc theo mức (đồng bộ với `VerdictStats`) · bên phải `ghost sm` "Xóa lịch sử" (`Trash2`, hỏi lại bằng `Modal`: "Xóa toàn bộ lịch sử trên trình duyệt này? Thao tác không hoàn tác được." · nút xác nhận là `secondary` chữ "Xóa lịch sử", **không** dùng đỏ, D4).

**`HistoryTable`** (`DataTable`, §8.21), mặc định sắp theo ngày mới nhất, 10 hàng/trang:

| Cột | Nội dung | Ghi chú |
|---|---|---|
| Hợp đồng | Icon `FileText`/`FileImage` 16 · tên tệp đầu tiên 14/500 (cắt giữa) · dòng 12 ink-3 "3 trang" hoặc "+2 tệp · 10 trang" | |
| Ngày kiểm tra | `dd/mm/yyyy · HH:mm` | Sắp xếp được |
| Kết luận | `Badge` mức kết luận (icon + nhãn §7.1, nền `--verdict-*-bg`, chữ `-label`) | Không có báo cáo (dừng ở bước 1–2) → `Badge neutral` "Chưa xong" |
| Lãi thực/năm | `legal_rate` qua `format.ts`, màu `--verdict-<tông>-label` theo `rate_zone` (D6) | `null` → "—" ink-3 |
| Bên cho vay | Nhãn §7.6 | |
| Báo cáo | Còn hạn: "Xem được đến HH:MM" 13 ink-2 + `ChevronRight`; hết hạn: "Đã tự xóa" 13 ink-3 | So `expires_at` với giờ hiện tại bằng `availability()` trong `view/rules.ts`; `expires_at` null → "—". Máy chủ khởi động lại làm mất phiên sớm → khi mở, màn đích nhận `SESSION_EXPIRED` và chuyển `ExpiredScreen` |
| *(hành động)* | `IconButton` `Trash2` "Xóa khỏi lịch sử" | Chỉ xóa mục cục bộ; nếu phiên còn hạn thì hỏi có xóa luôn dữ liệu trên máy chủ không |

- Bấm hàng còn hạn → mở `/sessions/:id/report` (hoặc đúng bước nếu chưa xong). Bấm hàng hết hạn → `ExpiredScreen` (§9.7), vẫn hiện tóm tắt từ lịch sử.
- Không có hàng nào sau khi lọc → `EmptyState` gọn trong bảng (§8.21).

**`LearnCards`** (P2, "Kiến thức nhanh"): 3 thẻ `Card md` ngang, mỗi thẻ: `BookOpen` 20 primary · thuật ngữ 16/600 ("Lãi thực là gì?", "Mức lãi tối đa theo luật", "Phí hồ sơ có tính vào lãi không?") · 2 dòng 14 ink-2 · link "Đọc thêm" mở `Popover` giải nghĩa. Nội dung **lấy từ backend** (`knowledge/glossary`, đã xác minh theo ADR 0002) qua API (§15 X14, **hoãn**), **không viết cứng trong frontend**. MVP: ẩn khối.

**`HistoryNotice`**: dòng 13 ink-2 cuối trang, icon `Lock` 14: "Lịch sử chỉ lưu trên trình duyệt này, không gửi lên máy chủ." + `ghost sm` "Tắt lưu lịch sử" / "Bật lưu lịch sử". Tắt → hỏi có xóa lịch sử hiện có không; từ đó `ReportScreen` không ghi thêm mục.

**Dữ liệu lịch sử (`state/history.ts`, D12)**
- Khóa `localStorage`: `cv.history.v1` (mảng, tối đa 50 mục, quá thì bỏ mục cũ nhất), `cv.historyEnabled` (mặc định `true`), `cv.activeSession`.
- Mỗi mục chỉ **chép** từ dữ liệu đã có, không tính gì thêm: `session_id`, `file_names`, `page_count`, `created_at`, `step` (1–3), `verdict`, `legal_rate`, `rate_zone`, `lender_kind`, `expires_at`.
- Ai ghi: `UploadScreen` tạo mục khi có `session_id` (step 1); `ConfirmScreen` cập nhật `step`; `ReportScreen` ghi `verdict`, `legal_rate`, `rate_zone` khi tải xong `Report`. **Không** lưu `headline`, finding, trích dẫn hay bất kỳ chữ nào của hợp đồng.
- `localStorage` không dùng được (chế độ riêng tư, bị chặn) → Bảng điều khiển chạy như `history_enabled = false` và hiện `HistoryNotice` "Trình duyệt không cho lưu lịch sử".
- "Xóa dữ liệu của tôi" ở màn Kết quả: xóa phiên trên máy chủ **và** xóa mục tương ứng trong lịch sử.

### 9.6 Báo cáo mẫu (`/sample`)

- Dùng nguyên `ReportView` (§9.3) với `content/sample-report.json`. Dải thông báo trên `PageHeader`: nền brand-50, viền brand-100, bo `md`, icon `Info` 16 primary, 14: "Đây là báo cáo mẫu từ một **hợp đồng giả**, để bạn xem trước kết quả trông thế nào." + `primary md` "Kiểm tra hợp đồng của bạn" (→ `/upload`; đây là `primary` duy nhất, nút "Hỏi tư vấn viên" trong `ReportActions` hạ về `secondary`).
- Tắt các hành động cần phiên ("Xóa dữ liệu", "Thử lại", "Bổ sung thông tin"); giữ "In / lưu PDF", tab, `Popover`, `QuestionsModal`.
- **Dữ liệu mẫu phải là output thật** của pipeline chạy trên một hợp đồng giả trong `backend/tests/fixtures/cases/` — **dùng `case02_deduction`** (`high_risk`, khớp thông điệp chính "phí ngụy trang thành lãi"); nếu case này có ít hơn 2 finding thì dùng `case10_app_daily_fraud`. Chạy chế độ `replay` để kết quả ổn định, xuất JSON qua adapter rồi commit. Không viết tay con số. Contract `Report` đổi → chạy lại `make sample-report` (§15 X15).

### 9.7 Trang phụ: Quyền riêng tư, Phiên hết hạn, 404

- **`PrivacyScreen`** (`/privacy`): trang văn bản rộng 720, `h1` serif · mục lục neo bên trái (≥ 1024, sticky) · các mục `h2` 22/600 + đoạn 16 lh 26. Nội dung theo NFR-4 (Rule.md): dữ liệu gửi đi đâu, giữ bao lâu, che gì, lịch sử cục bộ (D12), cách xóa. Chữ cố định nằm trong `vi.ts` nhóm `privacy.*`; TTL lấy từ cấu hình.
- **`ExpiredScreen`**: `ErrorState` (§8.12) icon `Timer`: "Báo cáo này đã tự xóa" · "Để bảo vệ dữ liệu, hợp đồng và kết quả được xóa sau N phút. Tóm tắt vẫn còn trong lịch sử của bạn." · nếu có mục lịch sử: một hàng tóm tắt (tên tệp · ngày · `Badge` kết luận · lãi thực) · `primary` "Kiểm tra lại hợp đồng này" (→ `/upload`) + `ghost` "Về Tổng quan".
- **`NotFoundScreen`** (`*`): `EmptyState` lớn căn giữa, icon `FileText` 28: "Không tìm thấy trang" · "Đường dẫn có thể đã cũ hoặc gõ nhầm." · `primary` "Về trang chủ" + `ghost` "Mở bảng điều khiển".

---

## 10. Màn hình và trạng thái

Mỗi màn phải dựng **đủ các trạng thái** trước khi coi là xong. Mã màn dùng cho mockup mới.

### 10.0 `HomeScreen` (`/`) và `DashboardScreen` (`/app`)

| Màn | Trạng thái | Mã | Điều kiện | Ghi chú |
|---|---|---|---|---|
| Trang chủ | Thành công | `H1` | | Đủ các khối §9.4 |
| Trang chủ | Người quay lại | `H2` | Có lịch sử cục bộ | Thêm link "Tiếp tục ở Bảng điều khiển" |
| Trang chủ | Không có dữ liệu mẫu | `H3` | Lỗi đọc `sample-report.json` | Ẩn `HeroPreview`, hero 1 cột |
| Trang chủ | Hẹp (< 1024) | `H4` | | Hero 1 cột, preview dưới nút; nav của `SiteHeader` thu vào `IconButton` menu mở `Drawer` |
| Bảng điều khiển | Lần đầu (rỗng) | `D0` | Lịch sử rỗng, không có phiên đang dở | Ẩn `VerdictStats` và bảng; thay bằng `EmptyState` lớn trong vùng bảng: icon `History` · "Chưa có lần kiểm tra nào" · "Kết quả các lần kiểm tra sẽ hiện ở đây, chỉ trên trình duyệt này." · `QuickStart` vẫn ở trên |
| Bảng điều khiển | Thành công | `D1` | Có lịch sử | Đủ các khối §9.5 |
| Bảng điều khiển | Có phiên đang dở | `D2` | `cv.activeSession` còn hạn | `ActiveSessionCard` |
| Bảng điều khiển | Đang hỏi phiên đang dở | `D3` | Đang gọi `GET /api/sessions/{id}` | `ActiveSessionCard` hiện `SkeletonCard`; phần còn lại hiện ngay từ dữ liệu cục bộ |
| Bảng điều khiển | Lọc không ra kết quả | `D4` | | `EmptyState` gọn trong bảng |
| Bảng điều khiển | Tắt lưu lịch sử / trình duyệt chặn | `D5` | `history_enabled = false` | Ẩn `VerdictStats`, bảng; `EmptyState` "Đang tắt lưu lịch sử" + nút `secondary` "Bật lưu lịch sử" (ẩn nút nếu trình duyệt chặn) |
| Bảng điều khiển | Lỗi | | `GET /api/sessions/{id}` lỗi hoặc 404 | Không chặn màn: phiên không còn → xóa `cv.activeSession`, ẩn thẻ; lỗi mạng → giữ thẻ với dòng "Không kiểm tra được phiên" |
| Báo cáo mẫu | | `S1` | | §9.6 |
| Phiên hết hạn · 404 · Quyền riêng tư | | `X1` · `X2` · `P1` | | §9.7 |

### 10.1 `UploadScreen` (`/upload`, D10)

| Trạng thái | Mã | Điều kiện | Ghi chú |
|---|---|---|---|
| Rỗng | `U1` | Chưa có tệp | `Dropzone` lớn, panel thiết lập (nút tắt "Thêm ít nhất 1 trang") |
| Có tệp sẵn từ Bảng điều khiển | `U1b` | `location.state.files` | Vào thẳng `U2`; tệp không hợp lệ hiện như `U6` |
| Có tệp | `U2` | ≥ 1 tệp | `Dropzone` thu gọn, `CapacityMeter`, `FileList` |
| Có ảnh mờ, chưa chọn bên cho vay | `U3` | | `FileRow` cảnh báo cam; nút tắt kèm lý do |
| Đang phân tích | `U4` | Đã gửi, chạy ingest → extraction → classify | `LoadingState steps`, ẩn `Stepper` khả năng bấm |
| Lỗi ảnh mờ | `U5` | `AppError.code = INGEST_BLURRY` | `ErrorState`: "Ảnh trang N bị mờ, vui lòng tải lên ảnh rõ hơn"; ảnh thu nhỏ 120×170 viền cam; 2 mẹo ("Chụp thẳng, đủ sáng, không lóa", "Nếu có bản PDF gốc, hãy tải PDF"); nút "Thay ảnh trang N" + ghost "Quay lại danh sách tệp" |
| Tệp không hợp lệ | `U6` | Sai loại / quá dung lượng / quá trang (frontend kiểm trước, backend kiểm lại) | Dòng lỗi dưới `Dropzone` + `Toast`, không rời màn |
| Lỗi khác | theo `ErrorState` | | §8.12a |

### 10.2 `ConfirmScreen` (`/sessions/:id/confirm`)

| Trạng thái | Mã | Ghi chú |
|---|---|---|
| Thành công | `C1` | `SplitPane`; `Stepper` ở bước 2 |
| Đang tải | `C2` | `LoadingState skeleton-fields` (frontend poll GET khi pipeline trả `extracting`) |
| Lỗi | `C3` | "Chưa đọc được số liệu", nút "Tải lên tệp khác" + ghost "Tự nhập số liệu" |
| Rỗng | | Không trường nào đọc được → mọi thẻ kiểu "Thiếu" (§7.3), `DocumentViewer` vẫn hiện ảnh |
| Hẹp (< 1024) | `C4` | Một cột; nút `secondary md` "Xem bản gốc" ở `PageHeader` mở `Drawer` |

### 10.3 `ReportScreen` (`/sessions/:id/report`)

| Trạng thái | Mã | Nội dung theo thứ tự |
|---|---|---|
| `high_risk` | `R1` | Hero đỏ + KeyNumbers + `RateMultiple`/`RateBar` · tab Điểm cần chú ý · sidebar RiskSummary, Việc nên làm, Disclaimer |
| Xem trên hợp đồng | `R2` | Tab `ContractHighlights` |
| `safe` | `R3` | Hero xanh · `RateBar` · finding **hoặc** `EmptyState` · sidebar "Câu hỏi nên hỏi bên cho vay" |
| `caution` | `R4` | Như `R1`, hero cam; con số chọn theo §7.5 |
| `insufficient` | `R5` | Hero xám xanh có nút §7.1a · `RateBar` đứt khi `unknown` · "Đã thấy N điểm cần chú ý" · Việc nên làm có "Hỏi tư vấn viên" |
| `insufficient` + `OUT_OF_SCOPE_*` | `R5b` | Hero xám xanh không nút, câu lý do ở cột phải, **không** KeyNumbers, chỉ tab Căn cứ + Thuật ngữ nếu có dữ liệu, "Hỏi tư vấn viên" `primary` |
| Đang tải | `R6` | `LoadingState skeleton-report` |
| Lỗi | `R7` | "Chưa tính được kết quả" · "Số liệu bạn đã xác nhận vẫn được giữ." · "Thử lại" + ghost "Quay lại sửa số liệu" |
| Chi tiết finding | `R8` | `FindingCard` mở rộng tại chỗ |
| Thuật ngữ | `R9` | `Popover` (§8.7) |
| Bản in | `R10` | `print.css` |

---

## 11. Câu chữ và định dạng số

### 11.1 `i18n/vi.ts`

- Mọi chữ **cố định** (nhãn nút, tiêu đề màn, câu phụ, nhãn enum §7, câu lỗi mặc định, nội dung Trang chủ và trang Quyền riêng tư) nằm trong `vi.ts`, nhóm theo màn: `home.*`, `dashboard.*`, `privacy.*`, `upload.*` (D10, thay `scan.*`), `confirm.*`, `report.*`, `common.*`, `enum.*`.
- Chữ ở Trang chủ nói về **phạm vi** và **quy định pháp luật** (`ScopeList`, ví dụ trong `FeatureGrid`, `Faq`) phải khớp Rule.md và không được khẳng định điều luật cụ thể chưa xác minh (ADR 0002). Câu có nêu ngưỡng luật (ví dụ "20%/năm") dùng biến lấy từ cấu hình/knowledge, không viết cứng. 🟡 Chủ nhóm `enum.*`: **Lộc**, Hưng duyệt nhãn `LenderKind`, `TriState`, `UnaccountedAction`.
- Chữ **do backend sinh** (`headline`, chữ finding, câu hỏi cho bên cho vay, disclaimer, glossary, `message_vi`) hiển thị nguyên văn, không đưa vào `vi.ts`, không ghép thêm.
- Giọng văn: xưng "bạn", câu ngắn, chủ động, không dọa ("Chưa nên ký", không viết "Bạn sắp bị lừa").
- **Không dùng từ "chụp", "quét", "camera"** trên giao diện người dùng, trừ trong mẹo chất lượng ảnh ("Chụp thẳng, đủ sáng…" khi người dùng tự chụp bằng điện thoại rồi tải lên).
- Không dùng thuật ngữ tiếng Anh trên giao diện người dùng (trang `/dev` thì được).

Ví dụ khóa:

```ts
export const vi = {
  common: { back: 'Quay lại', retry: 'Thử lại', cancel: 'Hủy', close: 'Đóng', save: 'Lưu',
            edit: 'Sửa', understood: 'Đã hiểu', copied: 'Đã sao chép',
            privacy: (min: number) => `Tệp được gửi tới dịch vụ AI để đọc và tự xóa sau ${min} phút`,
            deleteData: 'Xóa dữ liệu của tôi', step: (i: number, n: number) => `Bước ${i}/${n}`,
            steps: ['Tải lên', 'Kiểm tra số liệu', 'Kết quả'] },
  home: { eyebrow: 'Trợ lý kiểm tra hợp đồng vay',
          title: 'Biết rõ lãi thực và rủi ro trước khi ký hợp đồng vay',
          subtitle: 'Tải lên ảnh hoặc PDF. Hệ thống tính lãi thực, kể cả phần ẩn trong phí và khấu trừ, rồi đối chiếu quy định pháp luật.',
          start: 'Bắt đầu kiểm tra', sample: 'Xem báo cáo mẫu', openDashboard: 'Mở bảng điều khiển',
          continueDashboard: 'Tiếp tục ở Bảng điều khiển',
          trust: (min: number) => ['Không cần tài khoản', `Tệp tự xóa sau ${min} phút`, 'Che số CCCD, số điện thoại'],
          nav: { how: 'Cách hoạt động', what: 'Kiểm tra gì', privacy: 'Quyền riêng tư', faq: 'Câu hỏi thường gặp' },
          featuresTitle: 'Hệ thống kiểm tra gì', howTitle: 'Cách hoạt động',
          trustTitle: 'Vì sao kết quả đáng tin', scopeTitle: 'Phạm vi hỗ trợ', privacyTitle: 'Dữ liệu của bạn',
          faqTitle: 'Câu hỏi thường gặp', finalTitle: 'Kiểm tra hợp đồng trước khi đặt bút ký' /* … */ },
  dashboard: { title: 'Tổng quan', subtitle: 'Các lần kiểm tra trên trình duyệt này', newCheck: 'Kiểm tra hợp đồng mới',
               quickDrop: 'Kéo thả hợp đồng vào đây để bắt đầu', choose: 'Chọn tệp',
               active: 'Đang dở', resume: 'Tiếp tục', discard: 'Bỏ lần này',
               expiresAt: (t: string) => `Tự xóa lúc ${t}`, tipsTitle: 'Mẹo để kết quả chính xác',
               statTotal: 'Tổng số lần kiểm tra', search: 'Tìm theo tên tệp', filterAll: 'Tất cả',
               clearHistory: 'Xóa lịch sử', removeEntry: 'Xóa khỏi lịch sử', notFinished: 'Chưa xong',
               viewableUntil: (t: string) => `Xem được đến ${t}`, expired: 'Đã tự xóa',
               cols: { contract: 'Hợp đồng', date: 'Ngày kiểm tra', verdict: 'Kết luận',
                       rate: 'Lãi thực/năm', lender: 'Bên cho vay', report: 'Báo cáo' },
               emptyTitle: 'Chưa có lần kiểm tra nào',
               emptyBody: 'Kết quả các lần kiểm tra sẽ hiện ở đây, chỉ trên trình duyệt này.',
               noMatch: 'Không có lần kiểm tra nào khớp', clearFilter: 'Bỏ lọc',
               historyNotice: 'Lịch sử chỉ lưu trên trình duyệt này, không gửi lên máy chủ.',
               historyOff: 'Tắt lưu lịch sử', historyOn: 'Bật lưu lịch sử', learnTitle: 'Kiến thức nhanh' },
  upload: { eyebrow: 'Bước 1 · Tải lên',
            title: 'Kiểm tra hợp đồng mới',
            subtitle: 'Tải lên ảnh hoặc PDF hợp đồng. Hệ thống đọc số liệu, tính lãi thực và đối chiếu quy định pháp luật.',
            dropTitle: 'Kéo thả ảnh hoặc PDF hợp đồng vào đây', dropActive: 'Thả tệp để tải lên',
            choose: 'Chọn tệp từ máy', or: 'hoặc', pasteHint: 'Mẹo: chụp thẳng, đủ sáng; có thể dán ảnh bằng Ctrl+V',
            limits: (pages: number, mb: number) => `JPG, PNG, HEIC, PDF · tối đa ${pages} trang · ${mb} MB`,
            addMore: 'Thêm trang', full: (n: number) => `Đã đủ ${n} trang`,
            filesTitle: 'Tệp đã thêm', removeAll: 'Bỏ tất cả', moveUp: 'Đưa lên', moveDown: 'Đưa xuống',
            replace: 'Thay tệp', remove: 'Bỏ tệp', blurryHint: 'Ảnh hơi mờ, số liệu có thể bị đọc sai',
            replaceImage: 'Thay ảnh khác',
            setupTitle: 'Thiết lập phân tích', lenderQuestion: 'Bên cho vay là ai?', required: 'bắt buộc',
            consent: 'Tôi đồng ý gửi tệp hợp đồng tới dịch vụ AI để đọc nội dung.',
            analyze: 'Phân tích hợp đồng', needFile: 'Thêm ít nhất 1 trang hợp đồng',
            needLender: 'Chọn bên cho vay để tiếp tục', needConsent: 'Đồng ý gửi tệp để tiếp tục',
            analyzingTitle: 'Đang đọc hợp đồng của bạn',
            analyzingHint: 'Thường mất khoảng 20 giây. Bạn có thể để tab này chạy nền.',
            progress: ['Đọc tài liệu', 'Tìm các khoản tiền', 'Kiểm tra điều khoản'] },
  confirm: { title: 'Kiểm tra lại số liệu',
             subtitle: 'AI có thể đọc nhầm. Đối chiếu với bản gốc bên trái, sửa nếu sai.',
             empty: '— Chưa có', viewOriginal: 'Xem bản gốc', onlyPending: 'Chỉ hiện mục cần xử lý',
             remaining: (n: number) => `Còn ${n} mục cần bạn xác nhận`, allDone: 'Đã xác nhận đủ',
             submit: 'Xác nhận và xem kết quả' },
  report: { title: 'Kết quả kiểm tra', print: 'In / lưu PDF', newCheck: 'Kiểm tra hợp đồng khác',
            tabs: { findings: 'Điểm cần chú ý', contract: 'Xem trên hợp đồng', calc: 'Bảng tính',
                    law: 'Căn cứ pháp luật', glossary: 'Thuật ngữ' },
            findingsTitle: (n: number) => `${n} điểm cần chú ý`, summary: 'Tóm tắt',
            actionsTitle: 'Việc nên làm', askAdvisor: 'Hỏi tư vấn viên',
            questionsForLender: 'Câu hỏi nên hỏi bên cho vay', copyList: 'Sao chép danh sách',
            seeDetail: 'Xem chi tiết', seeInContract: 'Xem trong hợp đồng', collapse: 'Thu gọn',
            addInfo: 'Bổ sung thông tin' },
  enum: { verdict: { safe: 'An toàn', caution: 'Cần cân nhắc', high_risk: 'Rủi ro cao', insufficient: 'Chưa đủ căn cứ' },
          findingType: { legal_risk: 'Rủi ro pháp lý', unfavorable: 'Điều khoản bất lợi',
                         fraud_signal: 'Dấu hiệu tín dụng đen', insufficient_basis: 'Chưa đủ căn cứ' } },
} as const;
```

### 11.2 Định dạng số (`utils/format.ts`)

Giữ nguyên bản 1.2:

| Loại | Quy tắc | Ví dụ |
|---|---|---|
| Tiền (`Money`, int đồng) | Dấu chấm ngăn hàng nghìn, "đ" viết liền | `10000000` → `10.000.000đ` |
| Tiền có dấu (bảng tính) | Dấu trừ "−" (U+2212) khi âm; dương không có "+" | `-2000000` → `−2.000.000đ` |
| Tiền viết gọn | Frontend **không** tự rút gọn | |
| Lãi suất (`Rate`, chuỗi) | ×100, `ROUND_HALF_UP` tới 2 chữ số thập phân của %, bỏ số 0 thừa, dấu phẩy | `"1.1406"` → `114,06%` · `"0.196"` → `19,6%` · `"0.2"` → `20%` |
| Lãi theo kỳ | Kèm đơn vị | `1%/tháng`, `114,06%/năm` |
| Bội số (`cap_multiple`) | 1 chữ số thập phân, dấu phẩy | `"5.7"` → `5,7 lần` |
| Ngày (`Date`) | `dd/mm/yyyy` | `2026-11-25` → `25/11/2026` |
| Giờ (thời điểm phân tích, hết hạn phiên) | `HH:mm` theo giờ máy | `14:32` |
| Dung lượng tệp | 1 chữ số thập phân, dấu phẩy, `KB`/`MB` | `2202009` → `2,1 MB` |

- **Không** parse `Rate` sang `float` để tính; chỉ chuyển để vẽ.
- Vì sao không làm tròn lãi về số nguyên: 19,6% (`near_cap_below`) và 20,4% (`near_cap_above`) sẽ cùng hiện "20%" dù kết luận khác nhau.

---

## 12. Trợ năng

- Tương phản chữ ≥ 4,5:1 (đã đo cho mọi cặp token chính ở §3). Chữ trắng chỉ đặt trên `--color-primary`, `--color-primary-hover`, `--color-ink` (D7).
- Thành phần không phải chữ (viền focus, icon trạng thái, chấm `RateBar`) ≥ 3:1.
- `:focus-visible`: `outline: 2px solid var(--color-brand-400); outline-offset: 2px` hoặc `--shadow-focus` với ô nhập. Không xóa outline mà không thay thế.
- **Bàn phím:** Tab đi theo thứ tự đọc; mọi thao tác kéo thả có cách thay (nút "Chọn tệp", nút ↑ ↓); `Dropzone` mở bằng Enter/Space; Esc đóng lớp nổi; ← → trong `Tabs`, `RadioCardGroup`, `Segmented`. Có link "Bỏ qua tới nội dung chính" ở đầu trang.
- Vùng bấm tối thiểu 32×32 (chuẩn WCAG 2.2 mục 2.5.8 là 24); nút chính 48.
- Nút chỉ có icon: `aria-label` + `Tooltip`. Badge và tag luôn có chữ.
- Nút tắt dùng `disabled` thật + `aria-describedby` trỏ tới dòng lý do.
- Kết quả kéo thả, thêm/bỏ tệp, đổi thứ tự được thông báo qua vùng `aria-live="polite"` ("Đã thêm 2 tệp. Tổng 3/10 trang").
- `DocumentViewer`: ảnh trang có `alt="Trang N của hợp đồng"`; vùng tô có `aria-label` theo trường/finding.
- `@media (prefers-reduced-motion: reduce)`: tắt spin, pulse, cuộn mượt, nháy viền; thay bằng chữ "Đang tải…".
- Thu phóng trình duyệt 200% không vỡ bố cục (chuyển về bố cục `md`).
- Chữ tiếng Việt: kiểm tra đủ dấu (ạ, ữ, ỹ, Ở) với Be Vietnam Pro và Source Serif 4 subset `vietnamese` trên Chrome, Edge, Firefox, Safari.

---

## 13. UI test module (`/dev`)

Theo Phan_cong §5.7 và §6.1, mỗi module có UI để test thủ công. Trang `/dev` dùng **chính các component thật**.

### 13.1 Bố cục

```
┌─ DevToolbar ──────────────────────────────────────────────────────────────────────────┐
│ Case: [ case_03 ▾ ]  Màn: [Home|Dashboard|Upload|Confirm|Report]  Trạng thái: [Tải|Lỗi|Rỗng|OK]  Khung: [1440|1280|1024|768|390] │
├───────────────────────────────────────────────────────────┬───────────────────────────┤
│ Khung viewport (render component thật, co theo tỷ lệ)       │ Tab: [Thực tế] [Fixture] [Lệch] │
│                                                           │ JSON mono 13px, thu gọn nhánh   │
└───────────────────────────────────────────────────────────┴───────────────────────────┘
```

- Khung viewport: iframe hoặc khối có `width` cố định theo nút "Khung" (mặc định **1280×800**), co lại bằng `transform: scale()` cho vừa cột trái; viền border, `--shadow-lg`, nền `--color-canvas`. Panel JSON rộng 420, có nút ẩn/hiện.
- Nền ngoài khung: `#e2e5e9` (`--color-border`) để phân biệt với nền app.
- `DevToolbar`: `Segmented` và `select`; chữ 14px; được dùng tiếng Anh.
- Tab "Lệch": liệt kê đường dẫn của trường lệch giữa thực tế và fixture; dòng lệch nền `--color-mark` và vạch trái 3px `--verdict-caution-line`.
- **Trường bỏ qua khi so lệch** (giữ từ 1.2), có công tắc "Hiện cả trường bỏ qua":
  - mọi object: `schema_version`, `input_hash`, `extraction_id`, `meta.*`;
  - `ExtractionResult`: `*.confidence`, `*.evidence.bbox`;
  - `Report`: câu chữ (`headline`, `findings[].title` / `explanation` / `impact`, `glossary[].meaning`) **khi bật LLM #3**.
- `Money`, `Rate` so **chính xác**; `Rate` so bằng decimal (`"0.20"` bằng `"0.2"`).
- Nhãn "DEV" ở góc (nền ink, chữ trắng, mono 11px).

### 13.2 Ba lớp: View · Adapter · Screen

Giữ nguyên bản 1.2:

```
API (types.gen.ts)  ──►  adapter (src/view/adapters/*.ts)  ──►  View props (src/view/types.ts)  ──►  *View component
        ▲                     chỉ đổi tên, chọn trường;                 do frontend sở hữu,                 chỉ hiển thị,
   Screen gọi API             KHÔNG tính, KHÔNG kết luận                ổn định                             không fetch
```

- **`*View`** (`HomeView`, `DashboardView`, `UploadView`, `ConfirmView`, `ReportView`) chỉ nhận View props + `state` + callback. Không import `types.gen.ts`, không fetch.
- **Adapter** chuyển object API sang View props. **Cấm** tính số, so ngưỡng nghiệp vụ, sinh câu chữ. Contract chốt khác → **chỉ sửa adapter**.
- **`*Screen`** gọi API, gọi adapter, truyền vào `*View`; là lớp duy nhất biết `sessionId`, router, fetch, `File` object.
- Mọi `*View` nhận `state: 'loading' | 'error' | 'empty' | 'success'` và `error?: ViewError`.
- `/dev` chỉ đăng ký route khi `import.meta.env.DEV` hoặc `APP_ENV=dev`.

> **Mục 🟡 không chặn việc dựng.** Dựng theo bản đang ghi; chốt khác thì đổi adapter, đổi fixture UI, chỉ sửa component khi **hình** thay đổi.

### 13.3 View props

Đặt ở `frontend/src/view/types.ts`. Enum chép đúng Data_Contracts §1. Phần Confirm và Report **giữ nguyên bản 1.2**, chỉ thêm trường cho `DocumentViewer`; phần Upload viết lại.

```ts
// ── Dùng chung ──
type Money = number;          // int đồng
type Rate = string;           // chuỗi decimal "0.2"; KHÔNG parse float để tính
type IsoDate = string;        // "YYYY-MM-DD"
type ScreenState = 'loading' | 'error' | 'empty' | 'success';
interface ViewError { code: string; message_vi?: string; params?: { page?: number; files?: string[] } }
type BBox = [number, number, number, number];   // tỷ lệ 0–1 theo ảnh trang: x0, y0, x1, y1
interface Quote { text: string; page: number; clause_label?: string; highlights?: string[]; bbox?: BBox }
interface Term { term: string; meaning: string; example?: string }
interface PageImage { id: string; index: number; image_url: string; width?: number; height?: number }   // width/height đọc từ ảnh khi tải xong nếu API không trả

// ── Trang chủ, Báo cáo mẫu (Lộc) ──
interface HomeViewProps {
  session_ttl_min: number;
  has_history: boolean;                    // chỉ để hiện link "Tiếp tục ở Bảng điều khiển"
  sample: ReportViewProps | null;          // từ content/sample-report.json; null = ẩn HeroPreview
  limits: { max_pages: number; max_bytes: number };
  onStart(): void; onOpenSample(): void; onOpenDashboard(): void;
}
// SampleReportScreen truyền ReportViewProps + cờ is_sample: true cho ReportView (§9.6)

// ── Bảng điều khiển (Lộc) ──
interface HistoryEntryVM {
  session_id: string;
  file_names: string[]; page_count: number | null;
  created_at: string;                      // ISO datetime
  step: 1 | 2 | 3;                         // 3 = đã có Report
  verdict: Verdict | null; legal_rate: Rate | null; rate_zone: RateZone | null;
  lender_kind: LenderKind | null;
  availability: 'available' | 'expired' | 'unknown';   // availability(expires_at, now) trong view/rules.ts
  expires_at: string | null;
}
interface DashboardViewProps {
  state: ScreenState; error?: ViewError;   // 'empty' = D0
  history_enabled: boolean; storage_blocked: boolean;
  entries: HistoryEntryVM[];               // mới nhất trước; lọc/tìm/phân trang làm trong View
  active_session: null | {
    session_id: string; step: 1 | 2; phase: 'idle' | 'analyzing';
    file_names: string[]; page_count: number | null; expires_at: string | null;
  };
  learn: Term[];                           // P2 (X14 hoãn); MVP luôn [] → ẩn LearnCards
  limits: { max_pages: number; max_bytes: number; accept: string };
  onNewCheck(): void; onDropFiles(files: File[]): void;
  onOpenEntry(id: string): void; onRemoveEntry(id: string): void; onClearHistory(): void;
  onResume(): void; onDiscardActive(): void; onToggleHistory(enabled: boolean): void;
}

// ── Màn Tải lên (Hưng) ──
interface UploadFileVM {
  id: string;                              // id phía frontend
  name: string; kind: 'image' | 'pdf'; size_bytes: number;
  page_count: number | null;               // null = PDF chưa được backend đếm
  thumb_url: string | null;                // null = không xem trước được (HEIC)
  quality: 'checking' | 'clear' | 'blurry' | 'glare' | null;   // null = chưa có dữ liệu (§7.4)
}
interface UploadViewProps {
  state: ScreenState; error?: ViewError;
  files: UploadFileVM[];                   // đúng thứ tự sẽ gửi (order)
  limits: { max_pages: number; max_bytes: number; accept: string };   // từ cấu hình
  rejected: { name: string; reason: 'type' | 'size' | 'pages' }[];   // tệp vừa bị từ chối
  lender_kind: LenderKind | null;          // null = chưa chọn
  consent: boolean;
  phase: 'idle' | 'analyzing';
  progress_step?: 1 | 2 | 3;
  session_ttl_min: number;
  onAddFiles(files: File[]): void;         // từ kéo thả, hộp chọn, dán
  onRemoveFile(id: string): void; onRemoveAll(): void;
  onReplaceFile(id: string, file: File): void;
  onReorder(fromIndex: number, toIndex: number): void;
  onSelectLender(k: LenderKind): void; onConsent(v: boolean): void;
  onAnalyze(): void; onCancel(): void;
}

// ── Màn Xác nhận (Hưng) — như 1.2, thêm pages + bbox ──
interface ConfirmFieldVM {
  path: string; label: string;
  value_kind: 'money' | 'date' | 'rate' | 'text';
  value: Money | IsoDate | Rate | null;
  display_vi?: string;
  status: FieldStatus; source: ValueSource; confidence: number | null;
  is_key: boolean; confirmed: boolean;
  lowconf_reason?: string;
  quote?: Quote;                           // quote.bbox → vùng tô trên DocumentViewer
}
interface MoneyItemVM {
  id: string; name: string; amount: Money | null; quote?: Quote;
  payer: Party; payee: Party | null;
  mandatory: TriState; payee_designated_by_lender: TriState | null;
  refundable: TriState | null; deducted_from_disbursement: TriState; occurrences: number;
}
interface ConfirmViewProps {
  state: ScreenState; error?: ViewError;
  pages: PageImage[];                      // từ IntakeSnapshot.page_urls
  lender: { user_choice: LenderKind; detected: LenderKind; quote?: Quote };
  inconsistencies: { type: InconsistencyType; fields: string[]; message_vi: string }[];
  fields: ConfirmFieldVM[];
  money_items: MoneyItemVM[];
  unaccounted: { id: string; amount: Money | null; quote: Quote; action: UnaccountedAction | null }[];
  remaining_count: number;
  confidence_threshold: number;
  glossary: Term[];
  onEdit(path: string, value: unknown): void; onConfirmField(path: string): void;
  onMoneyItem(id: string, patch: Partial<MoneyItemVM>): void;
  onUnaccounted(id: string, action: UnaccountedAction, target?: string): void;
  onChangeLender(k: LenderKind): void; onSubmit(): void;
}

// ── Màn Kết quả (Lộc), theo ADR 0003 — như 1.2, thêm meta + pages ──
interface FindingVM {
  id: string; type: FindingType; severity: 'high' | 'medium' | 'low';
  title: string; impact: string; explanation: string;
  quote?: Quote; calc_text?: string;
  citations: { label: string; url: string }[];
}
interface ReportViewProps {
  state: ScreenState; error?: ViewError;
  meta: { file_names: string[]; page_count: number; analyzed_at: string };  // analyzed_at ISO datetime
  pages: PageImage[];                      // cho tab "Xem trên hợp đồng"; [] thì ẩn tab
  verdict: Verdict; verdict_reason_code: string;
  headline: string; disclaimer: string;
  branch_status: { rule_engine: BranchStatus; clause_analysis: BranchStatus };
  numbers: null | {
    amount_received: Money; total_paid: Money;
    term: { count: number; unit: PeriodUnit } | null;
    legal_rate: Rate | null; rate_zone: RateZone; cap_multiple: Rate | null;
    show_multiple: boolean;                // D15: backend quyết; frontend chỉ đọc
  };
  breakdown: null | {
    cashflows: { date: IsoDate; label: string; amount: Money }[];
    cost_items: { label: string; amount_total: Money; reason: string }[];
  };
  findings: FindingVM[];
  questions_for_lender: string[];
  glossary: Term[];
  onRetry(): void; onAddInfo(): void; onAskAdvisor(): void; onDeleteData(): void;
  onPrint(): void; onNewCheck(): void;
  is_sample?: boolean;                     // §9.6: tắt hành động cần phiên
}
```

- Câu chữ trong View props là **chữ do backend sinh**: hiển thị nguyên văn.
- Quy tắc chọn giao diện theo dữ liệu (§7.1a nút hero, §7.3 kiểu thẻ, §7.5 tông và A/B, lý do tắt nút Phân tích, đếm theo loại cho `RiskSummary`) viết thành **hàm thuần** trong `src/view/rules.ts` (`heroAction`, `fieldTone`, `rateTone`, `rateDisplay`, `analyzeBlockReason`, `countByType`, `countByVerdict`, `filterHistory`, `availability`). `rateDisplay` chỉ đọc `numbers.show_multiple` (D15), mỗi hàm có unit test.

### 13.4 Fixture UI

- Đặt ở `frontend/src/dev/fixtures/<màn>/<tên>.json`, đúng dạng View props (bỏ callback). Ảnh trang mẫu đặt ở `frontend/src/dev/fixtures/pages/*.jpg` (hợp đồng **giả**).
- Công tắc nguồn: **Fixture UI** (mặc định) · **Backend** (`GET /dev/cases` → API → adapter).
- **Bộ tối thiểu**, mỗi dòng là một file; mỗi màn có thêm `loading`, `error-*` theo §8.12a.

| Màn | Fixture | Phủ quy tắc |
|---|---|---|
| Home | `default` · `returning` (có lịch sử) · `no-sample` | §9.4, §10.0 |
| Dashboard | `first-visit` · `active-session` · `active-analyzing` · `history-mixed` (12 mục: đủ 4 mức, có mục chưa xong, có mục hết hạn, có `legal_rate` null) · `history-disabled` · `storage-blocked` | §9.5, §10.0 |
| Upload | `empty` · `two-files` · `pdf-counting-pages` · `blurry-no-lender` · `full-5` · `rejected-files` · `no-consent` · `analyzing-step2` · `error-blurry` | §9.1, §10.1 |
| Confirm | `all-states` · `money-item-lender` · `money-item-third-party` · `unaccounted` · `inconsistency` · `lender-mismatch` · `all-missing` · `no-bbox` (chỉ có trang) · `ready` | §7.3, §8.16, §9.2, §10.2 |
| Report | `high-risk-criminal` · `high-risk-fraud-low-rate` · `caution-above-cap` · `caution-near-cap` · `safe-no-findings` · `safe-near-cap` · `insufficient-unknown` · `insufficient-branch-error` · `out-of-scope` · `rate-over-125` · `no-pages` | §7.1a, §7.5, D6, §9.3, §10.3 |

### 13.5 Trang mẫu component `/dev/ui`

- Mỗi component có một khối: tên + mục spec ("§8.1 Button") + **mọi biến thể** cạnh nhau (variant × size × disabled × loading; mọi `tone` của `Card`; mọi `kind` của `Badge`; `RateBar` đủ 7 `rate_zone` và ca > 125%; `Dropzone` rỗng / kéo vào / thu gọn / đủ; `DocumentViewer` có và không có `bbox`).
- Có công tắc khung 1440 / 1280 / 1024 / 768 / 390.
- Đầu trang: bảng màu đọc từ biến CSS lúc chạy, mẫu chữ cho từng vai trò §4, câu thử dấu "Hợp đồng vay ạ, ữ, ỹ, Ở".
- PR thêm/sửa component **phải** kèm ảnh chụp khối đó trên `/dev/ui` ở khung 1280.

### 13.6 Thứ tự dựng

| # | Việc | Người | Xong khi |
|---|---|---|---|
| 0 | Khung `/dev` (route, `DevToolbar`, khung viewport, công tắc nguồn), `/dev/ui` rỗng | Lộc | Mở được `/dev` và `/dev/ui` |
| 1 | Hưng thêm dependency (X7) trong một PR; `tokens.css`, `base.css` + font (kiểm dấu tiếng Việt của Source Serif 4 ở cỡ 32–44 trên Chrome Windows), `print.css` rỗng, `format.ts` + test, `vi.ts` (`common.*`, `enum.*`), `view/types.ts` | Hưng làm, Lộc duyệt | Trang mẫu hiện đúng bảng màu, chữ |
| 2 | `common/` đợt 1: `AppShell`, `AppHeader`, `Stepper`, `PageHeader`, `Button`, `IconButton`, `Card`, `Badge`, `Checkbox`, `RadioCard`, `Spinner`, `ProgressBar`, `Toast`, `ErrorState`, `PrivacyNote` | Hưng | Đủ biến thể trên `/dev/ui` |
| 3 | **Trước tiên** PR đổi tên D10 (bỏ input `capture`, `/scan` → `/upload`); sau đó `upload/` + `UploadView` + fixture Upload | Hưng | Đủ fixture §13.4 |
| 4 | `common/` đợt 2: `Segmented`, `ConfidenceTag`, `TextField`, `MoneyInput`, `TermText`, `Popover`, `Drawer`, `Skeleton`, `LoadingState`, `DocumentViewer`, `SplitPane`; `confirm/` + `ConfirmView` + fixture Confirm | Hưng (kể cả `DocumentViewer`, Lộc dùng lại ở tab "Xem trên hợp đồng") | Đủ fixture §13.4 |
| 5 | `common/` đợt 3: `Tabs`, `Modal`, `EmptyState`, `Disclaimer`, `Tooltip`, `Badge` loại finding; `report/` + `ReportView` + fixture Report; `view/rules.ts` + test; `print.css` | Lộc | Đủ fixture §13.4 |
| 5b | `common/` đợt 4: `SiteHeader`, `SiteFooter`, `Accordion`, `StatTile`, `DataTable`, `Pagination`, `SearchField`; `home/` + `HomeView`, `dashboard/` + `DashboardView`, `state/history.ts` + test; `PrivacyScreen`, `ExpiredScreen`, `NotFoundScreen`; script xuất `sample-report.json` | Lộc (Trang chủ gọn: P0; còn lại: P1) | Đủ fixture Home, Dashboard §13.4 |
| 6 | Adapter + `*Screen` nối API thật; tab "Lệch" xanh trên case thật | Theo màn | Case thật khớp fixture UI |

Component trong `common/` do người cần trước làm, người kia duyệt (Phan_cong §4). `DocumentViewer` cả hai cùng cần: **báo trước trong họp nhanh** ai làm.

---

## 14. Checklist review PR

- [ ] Không có mã hex, `px` cỡ chữ, khoảng cách, bo góc viết cứng ngoài `tokens.css` (trừ kích thước riêng của component như ảnh thu nhỏ 44×62).
- [ ] Đúng font: serif chỉ ở Hero, `h1`, hộp trích dẫn nguyên văn; còn lại Be Vietnam Pro; không dùng 700.
- [ ] Mỗi màn ≤ 1 nút `primary`.
- [ ] Nút tắt có dòng lý do, nối bằng `aria-describedby`.
- [ ] Đỏ chỉ ở `high_risk` / `fraud_signal` / `criminal_level`; lỗi dùng cam; màu con số lãi theo `rate_zone` (D6).
- [ ] Màu ngữ nghĩa không dùng để trang trí; chỉ một màu thương hiệu (`--color-primary`).
- [ ] Chữ trắng chỉ trên `--color-primary`, `--color-primary-hover`, `--color-ink` (D7).
- [ ] Badge, hero có icon + chữ, không chỉ màu.
- [ ] Map enum đúng bảng §7, nhãn lấy từ `vi.ts`; không có chữ "chụp/quét/camera" ngoài mẹo chất lượng ảnh.
- [ ] Không tự tính số, không ghép câu kết luận, không join object; màn Kết quả chỉ đọc `Report` (ADR 0003); con số qua `format.ts`.
- [ ] Không viết cứng ngưỡng (`confidence`, `cap_multiple`), giới hạn tệp hay TTL phiên.
- [ ] Đủ 4 trạng thái của màn (§10), test được qua `/dev`.
- [ ] `*View` chỉ nhận View props, không import `types.gen.ts`, không fetch; adapter không tính số, không sinh câu.
- [ ] Quy tắc chọn giao diện nằm trong `view/rules.ts` và có unit test.
- [ ] Component mới/sửa có mặt trên `/dev/ui` với mọi biến thể, PR kèm ảnh chụp ở khung 1280; fixture UI §13.4 đã có.
- [ ] Đúng ở 1440, 1280, 1024; không tràn ngang ở 768 và 390; thu phóng 200% không vỡ.
- [ ] Mọi thao tác dùng được bằng bàn phím (đặc biệt `Dropzone`, sắp xếp tệp, `Tabs`, lớp nổi); focus thấy rõ.
- [ ] `IconButton` có `aria-label` + `Tooltip`.
- [ ] Lịch sử cục bộ (D12) chỉ chứa các trường ở §9.5, không có chữ của hợp đồng; mọi đọc/ghi `localStorage` bọc `try/catch` và màn vẫn chạy khi bị chặn.
- [ ] Chữ ở Trang chủ về phạm vi và pháp luật khớp Rule.md, không viết cứng ngưỡng luật; báo cáo mẫu là output thật của pipeline (§9.6).

---

## 15. Câu hỏi còn mở và quyết định đã chốt

Các mục còn 🟡 trong tài liệu là **việc còn mở** ở §15.1, đã áp dụng tạm và **không chặn** việc dựng UI. §15.2 ghi lại các mục đã chốt ngày 28/11/2026.

### 15.1 Việc còn mở

| # | Việc | Tài liệu / code | Liên quan | Mức | Người |
|---|---|---|---|---|---|
| X1 | Định nghĩa đầy đủ `Report` ở Data_Contracts §10 (khớp `backend/app/contracts/report.py`), thêm `meta` (tên tệp, số trang, thời điểm phân tích) và `numbers.show_multiple` (D15) | Data_Contracts §10, `contracts/report.py`, `output_guard` | §9.3, §13.3 | P0 | Lộc (Hưng duyệt) |
| X2 | `output_guard` nhận `AggregatedResult` (giữ từ 1.2) | Kien_truc §2 mục 7 | ADR 0003 | P0 | Lộc |
| X3 | Object `ConfirmView` cho màn Xác nhận, gồm số N mục còn phải xác nhận (giữ từ 1.2) | Data_Contracts §4 / §6 | §7.3, §9.2 | P0 | Hưng (Lộc duyệt) |
| X4 | Đã có `page_urls`, `page_quality` trong `IntakeSnapshot`. **Còn lại:** hiệu chỉnh hai ngưỡng mờ trên ảnh thật; số trang PDF lấy bằng `len(page_urls)` sau `POST /pages` | `ingest`, HUNG_HANDOFF §3 | §7.4, §9.1 | P0 | Hưng |
| X5 | Thêm mã `SESSION_EXPIRED` ở backend (route phiên, báo cáo, intake khi phiên không còn); ghi danh sách mã vào Phan_cong §5.4 | `api/`, Phan_cong §5.4 | §8.12a | P0 | Lộc |
| X6 | Chủ nhóm khóa `enum.*` trong `vi.ts` | Phan_cong §4 | §11.1 | P0 | Cả hai |
| X8 | Dựng mockup HTML theo bản 2.2 cho các màn P0 (mã `H1`, `U1`–`U4`, `C1`, `R1`, `R3`) và gắn link ở đầu file | Design.md | toàn bộ | P0 | Cả hai |
| X10 | `Finding.quote.page` **bắt buộc** có trong `Report`; `bbox` để P2 (MVP `bbox = null`, Data_Contracts §11) | Data_Contracts §9–§10 | §9.3 `ContractHighlights` | P0 / P2 | Lộc (Hưng cấp `bbox` khi làm P2) |
| X14 | API thuật ngữ đã xác minh cho `LearnCards` | `knowledge/`, API | §9.5 | P2, **hoãn** | Lộc |
| X15 | Script `make sample-report`: chạy `case02_deduction` ở chế độ `replay` → adapter → `frontend/src/content/sample-report.json`; dự phòng `case10_app_daily_fraud` | `Makefile`, `scripts/` | §9.6 | P1 | Lộc |
| 9 | Tab "Căn cứ pháp luật" gộp citation: backend trả sẵn danh sách gộp (`Report.citations`)? | Data_Contracts §10 | §9.3 | P1 | Lộc |
| — | Ngưỡng mờ, ngưỡng `confidence` (0,8) chỉnh theo tập dev ngày 5 | cấu hình | §7.3, §7.4 | P0 | Hưng |
| — | Duyệt UI các phần chưa có mockup ở màn Xác nhận: ca `ambiguous` không có giá trị (§7.3 dòng 3), `LenderKindField`, `UnaccountedRow`, `InconsistencyNotice` | Design.md §9.2 | §7.3, §9.2 | P0 | Hưng |

### 15.2 Đã chốt (28/11/2026)

| # | Vấn đề | Chốt | Ghi ở |
|---|---|---|---|
| D10 | Đổi `ScanScreen` → `UploadScreen` | Đổi ngay, PR nhỏ của Hưng trước khi dựng UI mới; `/scan` chuyển hướng sang `/upload`; bỏ `capture="environment"`; route `/` thành `HomeScreen` (Lộc) | D10, §13.6 |
| D12 | Lịch sử | Không tài khoản; lưu tóm tắt trên trình duyệt, **mặc định bật**, có thông báo, công tắc tắt, nút xóa | D12, §9.5 |
| D13 (X11) | Tệp `.docx` | Không nhận trong MVP; báo "lưu thành PDF rồi tải lên" | D13, §9.1, §8.12a |
| D14 | Phạm vi | P0 / P1 / P2 theo §0.1 | §0.1 |
| D15 | Chọn `RateMultiple` / `RateBar` | Backend trả `numbers.show_multiple`; frontend chỉ đọc | D15, §7.5, X1 |
| X7 | Dependency frontend | **Hưng** thêm `@fontsource/be-vietnam-pro`, `@fontsource/source-serif-4`, `lucide-react` (và thư viện decimal nếu cần) trong **một PR**, ghi rõ phiên bản | §2, §13.6 |
| X9 | Thời điểm hết hạn phiên | Đã có `expires_at` trong `SessionCreated`, `SessionInfo`; frontend dùng luôn, không cần API mới | §5.1, §8.12, §9.5 |
| X13 | API trạng thái nhiều phiên | **Bỏ.** Lịch sử suy từ `expires_at` đã lưu; phiên đang dở hỏi bằng `GET /api/sessions/{id}` (đã có); mất phiên sớm thì `SESSION_EXPIRED` → `ExpiredScreen` | §9.5, §10.0 |
| X16 | Người làm | **Lộc:** khung app, Trang chủ (P0), Bảng điều khiển, Báo cáo mẫu, trang phụ (P1), màn Kết quả. **Hưng:** Tải lên, Xác nhận, `DocumentViewer` (Lộc dùng lại) | §0.1, Phan_cong §2 |
| X5 | Mã lỗi | Dùng mã có sẵn: `INGEST_INVALID_FILE`, `INGEST_TOO_LARGE`, `INGEST_TOO_MANY_PAGES`, `INGEST_BLURRY`, `INGEST_ORDER_INVALID`; `INGEST_POSSIBLE_GLARE` là cảnh báo; thêm mới chỉ `SESSION_EXPIRED`; `NETWORK_ERROR` do frontend tự sinh | §8.12a |
| 1 | Nút "Xác nhận và xem kết quả" khi N > 0 | Tắt; N do backend trả | §7.3, §9.2 |
| 3 | Nút trong hero `insufficient` | Theo nguyên nhân, bảng §7.1a | §7.1a |
| 5 | "Ai nhận khoản này?" | Không có "Không rõ"; `payer = unknown` thành câu hỏi bắt buộc | §9.2 |
| 6 | Trường then chốt kiểu "Bình thường" | Phải xác nhận, nút `ghost` "Đúng" | §7.3 |
| 7 | `RateBar` khi lãi > 125% | `ChevronsRight` + "> 125%" | §7.5 |
| 8 | Bên cho vay | Không chọn sẵn; bắt buộc chọn (kể cả "Tôi chưa rõ") | §9.1 |
| 10 | Dán ảnh Ctrl+V | Có, mức **P2** | §9.1 |
| 11 | Font | Giữ Source Serif 4 + Be Vietnam Pro; kiểm dấu tiếng Việt ở cỡ 32–44 trên Chrome Windows ngay khi dựng token; chữ xấu thì tiêu đề chuyển sang Be Vietnam Pro 600 | §4, §13.6 |
| 13 | `HeroPreview` | Dùng component thật; chưa có dữ liệu mẫu thì ẩn (`H3`) | §9.4 |
| 14 | Người quay lại vào `/` | Không tự chuyển sang `/app`; chỉ thêm link | §9.4 |

### 15.3 Đã làm trong code (28/11/2026, branch `Change_Design`)

| Việc | Tệp chính |
|---|---|
| D10: `ScanScreen` → `UploadScreen`, `components/scan/` → `components/upload/`, `/scan` chuyển hướng sang `/upload`, `scan.*` → `upload.*`, bỏ `capture="environment"` | `frontend/src/screens/UploadScreen.tsx`, `App.tsx`, `i18n/vi.ts` |
| D1, D13: một ô chọn tệp + kéo thả; từ chối `.docx`/`.doc` kèm hướng dẫn lưu PDF; giới hạn tệp từ `GET /api/config`; bên cho vay không chọn sẵn; nút tắt có dòng lý do | `UploadScreen.tsx`, `api/config.ts`, `components/upload/LenderKindSelect.tsx` |
| X7: `@fontsource/be-vietnam-pro` 5.3.0, `@fontsource/source-serif-4` 5.3.1, `lucide-react` 1.83.0 (ghim phiên bản) | `frontend/package.json` |
| §3 token + font: `tokens.css` chép nguyên từ §3, `base.css` (font, nền, focus, reduced-motion, skip link) | `frontend/src/styles/` |
| Trang chủ bản gọn (P0): `SiteHeader` (nút chính chỉ hiện khi nút hero ra khỏi màn), `HomeHero`, `FeatureGrid`, `HowItWorks`, `PrivacyBand`, `FinalCta`, `SiteFooter`; route `/` | `frontend/src/screens/HomeScreen.tsx`, `components/home/`, `components/common/Site*.tsx` |
| D15: `ReportNumbers.show_multiple`; ngưỡng `display.show_multiple_min` trong `knowledge/product_rules.yaml`; `output_guard` tính trên `Decimal`; sinh lại `types.gen.ts` | `backend/app/contracts/report.py`, `modules/output_guard/service.py`, `platform/knowledge/` |
| X15: `make sample-report` → `frontend/src/content/sample-report.json` (từ `case02_deduction`) | `scripts/export_sample_report.py`, `Makefile` |
| X5: `SESSION_EXPIRED` **đã có sẵn** trong `platform/storage/sessions.py` (HTTP 410), không cần thêm | |
| Chạy local không mở LAN: bỏ `server.host` ở Vite, bỏ `--host 0.0.0.0` ở `make dev-backend` | `frontend/vite.config.ts`, `Makefile` |

Chưa làm (theo §13.6): restyle màn Tải lên, Xác nhận theo token (`Dropzone`, `FileList`, `SplitPane`, `DocumentViewer`), `common/` đợt 1–3, màn Kết quả, các mục P1. Cỡ chữ 13px và 15px dùng nhiều trong spec nhưng chưa có token riêng; `home.module.css` đang viết thẳng hai giá trị này, cần bổ sung token (`--text-caption`, `--text-md`) khi dựng `common/`.

---

## Phụ lục A. Tham khảo

Thiết kế kết hợp các **mẫu hình** sau, không chép giao diện của trang nào:

| Nguồn | Mẫu hình lấy | Áp dụng ở |
|---|---|---|
| VirusTotal | Một vùng tải lên lớn ở giữa trang làm hành động duy nhất; kết quả mở đầu bằng một tóm tắt tổng rất rõ rồi mới tới chi tiết dạng tab | `Dropzone` (§9.1), `VerdictHero` + `Tabs` (§9.3) |
| Harvey | Bảng màu trung tính tiết chế, tiêu đề serif, nhiều khoảng trắng tạo cảm giác chuyên nghiệp, đáng tin | Token §3, chữ §4, D9 |
| FPT.AI Reader | Tài liệu gốc và dữ liệu trích xuất đặt cạnh nhau, tô vùng trên ảnh để đối chiếu | `SplitPane` + `DocumentViewer` ở màn Xác nhận (§9.2) |
| Foxit / PDFelement / UPDF / Kutools AI Contract Review | Danh sách rủi ro phân loại theo mức, bấm vào là nhảy tới điều khoản trong tài liệu; gợi ý câu hỏi/việc nên làm | `FindingCard`, `ContractHighlights`, `ReportActions` (§9.3) |
| Ademero Legal Risk Analyzer | Tóm tắt mức rủi ro tổng + đếm theo nhóm, mỗi rủi ro kèm giải thích và khuyến nghị | `RiskSummary`, `FindingCard` mở rộng |

---

## Lịch sử thay đổi

| Phiên bản | Ngày | Thay đổi |
|---|---|---|
| 2.2 | 28/11/2026 | **Chốt quyết định**: D10 (đổi tên ngay), D12 (lịch sử cục bộ, mặc định bật), D13 (không nhận `.docx`), D14 (ưu tiên P0/P1/P2, §0.1), D15 (backend trả `show_multiple`). Dùng `expires_at`, `page_urls`, `page_quality`, `AppConfig` có sẵn; bỏ X13; mã lỗi theo code (`INGEST_INVALID_FILE`…, `INGEST_POSSIBLE_GLARE` là cảnh báo). Báo cáo mẫu dùng `case02_deduction`. `DocumentViewer` giao Hưng. §15 tách việc còn mở / đã chốt |
| 2.1 | 28/11/2026 | Thêm **Trang chủ** (§9.4) và **Bảng điều khiển** (§9.5) (D11), Báo cáo mẫu (§9.6), Quyền riêng tư / Phiên hết hạn / 404 (§9.7); bản đồ route §5.5; hai biến thể header (`SiteHeader`, `AppHeader` có nav). Lịch sử cục bộ không tài khoản (D12). Màn Tải lên bỏ phần giới thiệu (chuyển sang Trang chủ), `Dropzone` chuyển vào `common/`. Thêm `Accordion`, `StatTile`, `DataTable`, `Pagination`, `SearchField`; View props `HomeViewProps`, `DashboardViewProps`; fixture Home/Dashboard; khóa `home.*`, `dashboard.*`, `privacy.*`; §1.5 cho phép lặp lại hành động chính trên trang dài; X13–X16 |
| 2.0 | 28/11/2026 | **Đổi toàn bộ hướng thiết kế**: từ web mobile-first dùng camera sang web app desktop-first tải tệp lên (D1, D8). Phong cách mới "hồ sơ pháp lý hiện đại" (D9): token màu sapphire + trung tính, Source Serif 4 + Be Vietnam Pro, bo góc vừa (D5 mới), bỏ blueprint. Màn Quét → Tải lên (`Dropzone`, `FileList`, panel thiết lập, D10). Màn Xác nhận chia đôi với `DocumentViewer`. Màn Kết quả: `VerdictHero` + tabs + sidebar, tab "Xem trên hợp đồng", bản in. BottomSheet → `Popover`/`Modal`/`Drawer`. Thêm `Tabs`, `Toast`, `Stepper`, `SplitPane`, `TextField`. `/dev` dùng khung viewport desktop. View props Upload viết lại; Confirm/Report thêm `pages`, `bbox`, `meta`. Thêm X9–X12. Giữ nguyên phần nghiệp vụ của 1.2 (map enum, D2–D4, D6, ba lớp, định dạng số) |
| 1.2 | 27/11/2026 | §13 viết lại: ba lớp View · Adapter · Screen, View props, fixture UI, `/dev/ui`, thứ tự dựng |
| 1.1 | 27/11/2026 | Đối chiếu Data_Contracts, ADR 0003; thêm D6, D7; §7.1a, §8.12a; §15 |
| 1.0 | 27/11/2026 | Bản đầu, dựng từ mockup mobile (mã `1a`–`1t`) |

## Cập nhật giới hạn ngày 30/11/2026

Theo yêu cầu người dùng: tối đa 10 tệp, tổng 10 trang, tổng 10 MiB mỗi lượt (03/12/2026 nâng lên 30 MiB: bản scan và ảnh chụp điện thoại thường vượt 10 MiB; mỗi trang vẫn được thu về ≤ 2000 px nên chi phí xử lý không đổi). Các ví dụ tải lên ở trên dùng giới hạn mới; file dùng chung backend là contracts/upload_limits.py. Số ảnh không phụ thuộc việc tổng dung lượng mới 0,8 MB. Chưa nghiệm thu latency/model trên tài liệu 10 trang.


### 2026-12-02 — Thu gọn trang chủ và hướng dẫn xác nhận
- Theo yêu cầu mới: thay ba liên kết điều hướng bằng About this ▾; logo trang chủ và nút About this mở cùng hộp thông tin, đóng bằng nút Đóng, Escape hoặc nền ngoài. Hai khối giới thiệu không hiện ở nội dung chính; giữ Cách hoạt động và nút bắt đầu.
- Bỏ ba ví dụ trong thẻ tính năng. Luồng trình duyệt → máy chủ → AI trong About this có ảnh brw.jpg, logocvfy.jpg, rb.jpg do người dùng cung cấp (giữ nguyên ảnh).
- Đổi khẩu hiệu cố định ở màn thao tác thành lời nhắc khi bắt đầu điền/chọn, không chiếm focus, có nút đóng và tự ẩn sau 7 giây. Bỏ dòng chú thích phiên phía dưới nút tải lên theo yêu cầu.
- Màn xác nhận hiển thị Khoản 1, Khoản 2… theo thứ tự tài liệu ở tiêu đề và nút chuyển mục. Giữ nguyên ID nội bộ, quyết định xác nhận và payload API; không đổi quy tắc nghiệp vụ.


### 2026-12-02 — Animation Cách hoạt động
- Thêm khung ảnh minh họa chuyển mờ/trượt nhẹ theo ba bước mỗi 4,5 giây, đồng bộ bước được đánh dấu. Có thể chọn bước trực tiếp và tạm dừng/tiếp tục; chọn thủ công sẽ dừng tự chuyển để đọc.
- Tạm ngưng khi rê chuột/đặt focus vào nội dung, ngoài vùng nhìn hoặc tab bị ẩn; không tự chạy hay chuyển động khi bật giảm chuyển động. Khung ảnh cố định để tránh xô lệch bố cục.
- Gỡ khối CTA cuối trang theo ảnh người dùng đánh dấu; giữ nút bắt đầu ở hero/header. Thu khoảng trống trước footer. Không thay đổi dữ liệu hay luồng phân tích.


### 03/12/2026 — Sửa tràn popover, ngữ cảnh khoản tiền và trình bày giải thích
- Khung đăng nhập/tài khoản kế thừa nowrap từ toolbar: cho xuống dòng, co nội dung flex/grid, bọc chuỗi dài và cuộn khi màn thấp.
- Ngữ cảnh khoản tiền bị cắt giữa từ vì lấy cố định 45 ký tự hai phía. Thay bằng ranh giới câu/dòng, giữ dấu chấm trong số và mệnh đề sau dấu chấm phẩy, không xóa ký tự nguồn hay thay đổi số liệu. Các phiên trích xuất mới dùng cách lấy ngữ cảnh này.
- Giải thích từng trường được gom vào các ô vàng theo từng ý, kèm logo CVfy phía trên bên trái; giữ nguyên giá trị gốc/hiện tại và bằng chứng.
- Riêng mục Dịch vụ AI đọc ảnh dùng logo CVfy; hai ảnh luồng dữ liệu còn lại giữ nguyên.
