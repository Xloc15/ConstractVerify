# ConstractVerify: Design.md (quy chuẩn UI)

> **Phiên bản 1.2**, ngày 27/11/2026. Áp dụng cho mọi màn hình của `frontend/` và mọi trang `/dev` dùng để test module.
> **Nguồn:** mockup Claude Design "Contract verification design mockups". Mã màn `1a`–`1t` trong tài liệu này là mã trên mockup. **Link mockup: _(TODO: bổ sung link hoặc ảnh export vào `docs/`)_**.
> **Liên quan:** `ConstractVerify_Data_Contracts.md` (enum, nguồn sự thật cho dữ liệu) · `ConstractVerify_Phan_cong.md` §6.2 (yêu cầu cho file này) · `ConstractVerify_Kien_truc_va_cau_truc_repo.md` (cấu trúc `frontend/`) · **ADR 0003** (`Report` là view model duy nhất cho màn Kết quả).
> **Ký hiệu:** 🟡 **Chờ chốt** = đề xuất của bản 1.1, đã áp dụng vào tài liệu nhưng chưa được cả nhóm duyệt; xem §15. **Mục 🟡 không chặn việc dựng UI** (§13.2).
>
> **Bắt đầu dựng UI test:** đọc §13.2 (ba lớp) → §13.6 (thứ tự, ai làm gì) → §13.3 (View props) → §13.4 (fixture UI). Khi dựng từng component, mở mục spec của nó ở §8–§9 và đối chiếu trên `/dev/ui` (§13.5). Trước khi mở PR, tick §14.

**Mục lục:** [0. Quyết định đã chốt](#0-quyết-định-đã-chốt) · [1. Nguyên tắc](#1-nguyên-tắc) · [2. Kỹ thuật](#2-kỹ-thuật) · [3. Token](#3-token) · [4. Chữ](#4-chữ) · [5. Bố cục](#5-bố-cục-màn-hình) · [6. Icon](#6-icon) · [7. Enum → giao diện](#7-enum--giao-diện) · [8. Component dùng chung](#8-component-dùng-chung) · [9. Component theo màn](#9-component-theo-màn) · [10. Màn hình và trạng thái](#10-màn-hình-và-trạng-thái) · [11. Câu chữ và định dạng số](#11-câu-chữ-và-định-dạng-số) · [12. Trợ năng](#12-trợ-năng) · [13. UI test module (`/dev`)](#13-ui-test-module-dev) · [14. Checklist review PR](#14-checklist-review-pr) · [15. Câu hỏi còn mở](#15-câu-hỏi-còn-mở)

---

## 0. Quyết định đã chốt

Mockup đưa ra hai phương án ở hai chỗ. Tài liệu này chốt theo gợi ý ở cuối mockup:

| # | Vấn đề | Chốt | Không dùng |
|---|---|---|---|
| D1 | Chọn bên cho vay ở màn Quét | **Phương án A (`1c`)**: chip ngay dưới khung quét, bắt buộc chọn mới bật nút Phân tích | B (`1d`), bottom sheet khi bấm Phân tích |
| D2 | Con số lãi ở màn Kết quả | **Phương án B (`1k`)**: "gấp X lần mức cho phép" khi `cap_multiple ≥ 2`. Các trường hợp còn lại, và luôn luôn trong mục "Bảng tính chi tiết", dùng **thanh so sánh A (`1j`)** | |
| D3 | Màu lỗi | Lỗi hệ thống và ảnh mờ dùng **cam** (`caution`), không dùng đỏ | Đỏ cho lỗi |
| D4 | Màu đỏ | **Chỉ** dùng cho kết luận `high_risk` và finding `fraud_signal` | Đỏ ở bất kỳ chỗ nào khác |
| D5 | Bo góc | **0** cho thẻ, nút, tag, ô nhập (kiểu blueprint). Chỉ bo tròn nút xóa trang và tay kéo của sheet | `border-radius` khác |
| D6 🟡 | Màu của con số lãi (`RateBar`, `RateMultiple`) | Theo **`numbers.rate_zone`**, không theo `verdict` (§7.5). Nhờ vậy D4 vẫn đúng: đỏ chỉ khi `criminal_level`, khi đó luôn có `fraud_signal` | Màu theo `verdict`; đỏ cố định cho phần vượt 20% |
| D7 🟡 | Nền nút chính và ô đã chọn | `--color-primary` (= `accent-700`), vì chữ trắng trên `--color-accent` chỉ đạt khoảng 4,1:1, dưới chuẩn 4,5:1 (§12) | Chữ trắng trên `--color-accent` |

---

## 1. Nguyên tắc

1. **Mobile-first** (thiết kế cho điện thoại trước). Khung chuẩn **390×844**; phải chạy đúng từ 360 đến 430px chiều rộng.
2. **Không dùng màu làm tín hiệu duy nhất.** Mức kết luận và loại phát hiện luôn có **icon + nhãn chữ + màu**.
3. **Tiêu đề và con số đậm (600) chỉ có 2 cỡ:** 26px (tiêu đề màn, con số) và 18px (câu kết luận, tiêu đề thẻ, tiêu đề mục). Nút dùng Barlow Condensed 600. Ngoại lệ duy nhất: **cụm nhấn mạnh trong câu** (16px, ví dụ "gấp 5,7 lần", kết quả cuối của "Cách tính") được dùng 600.
4. **Hành động chính nằm ở 1/3 dưới màn** (dễ bấm bằng ngón cái). Nút chính cao 52px. **Mọi phần tử chạm được có vùng chạm ≥ 44px**; phần tử nhìn thấy nhỏ hơn (nút "Sửa" 40px, link "Xem chi tiết") thì mở rộng vùng chạm bằng padding, xem §12.
5. **Nút bị tắt luôn kèm lý do** ngay bên dưới ("Chọn bên cho vay để tiếp tục").
6. **Frontend không tính, không kết luận, không ghép dữ liệu.** Màn Kết quả chỉ đọc **một object `Report`** (ADR 0003): mọi con số (`Report.numbers`, `Report.breakdown`), loại finding và câu chữ đều có sẵn trong đó. Frontend chỉ định dạng (format) và hiển thị, không join `Report` với `CalculationResult` hay `Finding`.
7. **Thuật ngữ luôn chạm được để xem giải thích** (gạch chân chấm → bottom sheet `1m`).
8. **Mỗi màn có đủ 4 trạng thái:** đang tải, lỗi, rỗng, thành công (§10).
9. **Không viết mã hex trong component.** Mọi màu, cỡ chữ, khoảng cách lấy từ `tokens.css` (§3).

---

## 2. Kỹ thuật

| Hạng mục | Chọn | Ghi chú |
|---|---|---|
| Framework | React + Vite + TypeScript | Theo cấu trúc repo |
| CSS | CSS variables (biến CSS) trong `src/styles/tokens.css` + CSS Modules (`*.module.css`) cho từng component | Không dùng thư viện UI có sẵn (MUI, Ant…) vì sẽ phá kiểu blueprint |
| Font | `@fontsource/barlow` (400, 500, 600, 700) và `@fontsource/barlow-condensed` (400, 600), **gồm subset (tập ký tự) `vietnamese`** | Cài qua npm, chạy offline được khi demo local |
| Icon | `lucide-react`, `strokeWidth={1.5}` | Tên icon ở §6 |
| Hiển thị `Rate` | Xử lý chuỗi trong `format.ts`, hoặc thư viện decimal nhỏ (ví dụ `decimal.js-light`) | §11.2 |

> **Dependency mới** (`@fontsource/*`, `lucide-react`, thư viện decimal nếu dùng) chưa có trong `package.json`. Theo Phan_cong §4, **một người** thêm tất cả trong một PR, người kia duyệt. 🟡 Ai thêm: xem §15.
| Câu chữ giao diện | `src/i18n/vi.ts` | §11 |
| Định dạng số | `src/utils/format.ts` | §11.2 |

**Thư mục component** (theo khung đã chốt; `common/` là thư mục dùng chung ở Phan_cong §4):

```
frontend/src/
├── styles/        tokens.css, base.css (reset + font + body)
├── components/
│   ├── common/    Button, Card, Badge, ConfidenceTag, Chip/ChipGroup, Segmented, TermText,
│   │              BottomSheet, Accordion, TopBar, ActionBar, ScreenLayout, Spinner, Skeleton,
│   │              LoadingState, ErrorState, EmptyState, Disclaimer, PrivacyNote
│   ├── scan/      ScanFrame, PageList, PageThumbnail, QualityBadge, LenderTypePicker, AnalysisProgress
│   ├── confirm/   ConfirmField, MoneyItemRow, MissingFieldNotice, SourceQuote,
│   │              LenderKindField, UnaccountedRow, InconsistencyNotice
│   └── report/    VerdictBanner, KeyNumbers, RateBar, RateMultiple, FindingCard, CalcBreakdown,
│                  CitationList, Glossary/TermSheet, ReportActions
├── i18n/vi.ts
└── utils/format.ts
```

> Component trong `common/` **không biết gì về nghiệp vụ** (không import type từ `api/types.gen.ts`). Component trong `scan/`, `confirm/`, `report/` mới nhận dữ liệu từ API.

---

## 3. Token

Dán nguyên file này vào `frontend/src/styles/tokens.css`. Đây là **nguồn duy nhất** cho màu, chữ, khoảng cách.

```css
:root {
  /* ── Nền tảng (từ hệ Industry) ── */
  --color-bg: #f2f2f3;              /* nền màn */
  --color-text: #1d1f20;            /* chữ chính */
  --color-divider: rgba(29, 31, 32, 0.16); /* viền mảnh, đường kẻ */
  --color-mark: #fce7a0;            /* tô đoạn trích, thuật ngữ đang mở */

  --color-neutral-100: #f5f5f8;     /* nền khung quét, hộp trích dẫn */
  --color-neutral-300: #d4d4d7;     /* track thanh tiến trình, skeleton */
  --color-neutral-400: #b7b7ba;     /* tay kéo sheet, viền bước chưa tới */
  --color-neutral-500: #98989b;     /* viền đứt (tin cậy thấp, ô "Thêm trang") */
  --color-neutral-600: #7a7a7d;     /* giá trị trống "— Chưa có" */
  --color-neutral-700: #5d5d60;     /* chữ phụ */
  --color-neutral-800: #424244;     /* chữ mô tả tác động trong thẻ finding */
  --color-neutral-900: #2b2b2d;     /* backdrop (lớp phủ) 50% */

  --color-accent: #5980a6;          /* thanh tiến trình, viền focus. KHÔNG đặt chữ trắng lên màu này (D7) */
  --color-accent-100: #eef6ff;
  --color-accent-200: #d6ebff;
  --color-accent-300: #b5d9fd;
  --color-accent-400: #94bce3;
  --color-accent-600: #597ea3;
  --color-accent-700: #416180;      /* link, nút chữ, góc khung quét */
  --color-accent-800: #2c455d;
  --color-accent-900: #1d2d3d;      /* ô số trang */
  --color-on-accent: #ffffff;

  /* 🟡 D7: nền có chữ trắng (nút chính, chip/ô đã chọn, ô bước đã xong). Trắng trên accent-700 ≈ 6,4:1 */
  --color-primary: var(--color-accent-700);
  --color-primary-hover: var(--color-accent-800);

  /* ── Kết luận tổng: Verdict (nền · viền/icon · nhãn · câu kết luận) ── */
  --verdict-safe-bg: #e3f1e8;          --verdict-safe-line: #2e7d55;
  --verdict-safe-label: #1c5538;       --verdict-safe-ink: #0f3322;
  --verdict-caution-bg: #fbefd8;       --verdict-caution-line: #b26a00;
  --verdict-caution-label: #6e4300;    --verdict-caution-ink: #3b2400; /* đề xuất, mockup chưa vẽ */
  --verdict-caution-hatch: #ebc98c;    /* 🟡 D6: sọc vượt mức khi rate_zone thuộc nhóm caution */
  --verdict-high-bg: #fbe6e3;          --verdict-high-line: #b42318;
  --verdict-high-label: #7a1a12;       --verdict-high-ink: #3d0d09;
  --verdict-high-hatch: #e9b0a8;       /* sọc vượt mức khi rate_zone = criminal_level */
  --verdict-insufficient-bg: #e6ecf1;  --verdict-insufficient-line: #5b7083;
  --verdict-insufficient-label: #364554; --verdict-insufficient-ink: #1f2a34;

  /* ── Loại phát hiện: FindingType (nền · chữ) ── */
  --finding-legal-bg: #eef6ff;  --finding-legal-fg: #2c455d;  /* ⚖ legal_risk */
  /* unfavorable dùng chung --verdict-caution-*, fraud_signal dùng chung --verdict-high-* */

  /* ── Trạng thái trường ở màn Xác nhận ── */
  --field-missing-bg: #fcf4e4;   --field-missing-line: #e9c98f;
  --field-lowconf-bg: #efeff1;   --field-lowconf-line: #98989b; /* viền ĐỨT */
  --field-inferred-bg: #eef6ff;  --field-inferred-line: #b5d9fd;

  /* ── Chữ ── */
  --font-heading: "Barlow Condensed", system-ui, sans-serif;
  --font-body: "Barlow", system-ui, sans-serif;
  --font-mono: ui-monospace, Menlo, monospace; /* chỉ dùng ở /dev */

  --text-display: 26px;  /* tiêu đề màn, con số */
  --text-emphasis: 18px; /* câu kết luận, tiêu đề thẻ, tiêu đề mục, chữ nút lớn */
  --text-scan: 17px;     /* chỉ dùng cho dòng chính trong khung quét trống */
  --text-body: 16px;
  --text-label: 15px;    /* chip, nút chữ, nhãn nhóm */
  --text-secondary: 14px;
  --text-tag: 13px;

  /* ── Khoảng cách (bước 4px) ── */
  --space-1: 4px;  --space-2: 8px;  --space-3: 12px; --space-4: 16px;
  --space-5: 20px; --space-6: 24px; --space-8: 32px;
  --space-card: 14px;       /* padding thẻ trường, thẻ finding */
  --space-card-lg: 16px;    /* padding VerdictBanner, KeyNumbers */

  /* ── Kích thước ── */
  --tap-primary: 52px;   /* nút chính */
  --tap-min: 44px;       /* nút phụ, chip, segmented */
  --topbar-h: 48px;

  /* ── Bóng ── */
  --shadow-sm: 0 1px 2px rgba(43, 43, 45, 0.14);
  --shadow-md: 0 3px 10px rgba(43, 43, 45, 0.16);
  --shadow-lg: 0 12px 32px rgba(43, 43, 45, 0.22); /* bottom sheet */

  /* ── Chuyển động ── */
  --motion-spin: 0.9s linear infinite;
  --motion-pulse: 1.4s ease-in-out infinite;
}
```

**Quy tắc dùng màu**
- Nền thẻ mặc định **trong suốt**, chỉ có viền `--color-divider`. Thẻ có nền màu chỉ khi mang trạng thái (verdict, trường thiếu/suy ra/tin cậy thấp).
- Chữ phụ luôn là `--color-neutral-700`. Không dùng `opacity` cho chữ.
- Link và nút chữ dùng `--color-accent-700` (đậm hơn `--color-accent` để đủ tương phản).
- Nền có chữ trắng luôn là `--color-primary` (D7). `--color-accent` chỉ dùng cho phần **không có chữ** (thanh tiến trình, viền focus).

---

## 4. Chữ

| Vai trò | Font · weight | Cỡ / line-height | Màu | Dùng ở |
|---|---|---|---|---|
| Tiêu đề màn (`h1`) | Condensed 600 | 26 / 1.12 | text | "Kiểm tra hợp đồng vay", tiêu đề lỗi |
| Con số | Condensed 600 | 26 / 1.1 | text | "10.000.000đ", giá trị trường |
| Câu kết luận | Barlow 600 | 18 / 1.4 | `--verdict-*-ink` | Trong `VerdictBanner` |
| Tiêu đề thẻ / mục | Barlow 600 (thẻ) · Condensed 600 (mục `h3`) | 18 / 1.3 | text | "Phạt chậm trả 5%/ngày", "3 điểm cần chú ý" |
| Nút chính / nút phụ lớn | Condensed 600 | 18 / 1.2 | | "Phân tích hợp đồng" |
| Thân | Barlow 400 (500 khi nhấn) | 16 / 1.5 | text hoặc neutral-700 | Mô tả, câu phụ dưới tiêu đề |
| Nhãn nhóm, chip, nút chữ | Barlow 400/500 | 15 | | "Bên cho vay là ai?", chip |
| Phụ | Barlow 400 | 14 | neutral-700 | Nhãn trường, "Bước 1/3", gợi ý, disclaimer |
| Trích dẫn ngắn | Barlow 400 **italic** | 14 | neutral-700 | `“…cho vay số tiền 10.000.000đ…” · trang 1` |
| Tag, badge | Barlow 400/500 | 13 | theo loại | "Mờ", "Rủi ro pháp lý" |
| Nhãn mức kết luận | Barlow 500, `uppercase`, `letter-spacing: .04em` | 15 | `--verdict-*-label` | "RỦI RO CAO" |

- Con số trong câu tính toán dùng `font-variant-numeric: tabular-nums` (chữ số cùng độ rộng).
- Tiêu đề dài dùng `text-wrap: balance`, đoạn văn dùng `text-wrap: pretty`.
- Không dùng 700 trên giao diện (chỉ tải font để dự phòng).

---

## 5. Bố cục màn hình

### 5.1 Khung một màn

```
┌──────────────────────────────┐
│ TopBar 48px                  │  nút ‹ 44×44 (ghost) + nhãn 14px neutral-700
├──────────────────────────────┤  ("Bước 2/3", "Kết quả kiểm tra")
│ Nội dung (cuộn)              │  padding 4px 20px 24–28px · gap 16px (14px ở màn Xác nhận)
│  Tiêu đề 26 + câu phụ 16     │  nhóm tiêu đề: gap 4px
│  Thẻ…                        │
├──────────────────────────────┤  ActionBar: border-top divider (bỏ viền ở màn lỗi/đang tải)
│ ActionBar (cố định đáy)      │  padding 12px 20px 20px · gap 8–10px
└──────────────────────────────┘
```

| Thành phần | Quy định |
|---|---|
| Lề trái/phải | **20px** (màn lỗi và đang phân tích: 24px) |
| Khoảng cách giữa các khối | 16px |
| Trong thẻ | padding 14px, gap 6px; thẻ lớn padding 16px, gap 8–16px |
| `ScreenLayout` | `display:flex; flex-direction:column; height:100dvh`; vùng nội dung `flex:1; overflow-y:auto`; ActionBar `flex:none` |
| An toàn đáy màn | ActionBar cộng thêm `env(safe-area-inset-bottom)` |
| Màn Quét | Không có TopBar; nhãn "Bước 1/3" nằm trên tiêu đề |
| Trên máy tính | Giữ khung giữa màn, `max-width: 430px`, nền ngoài khung `--color-bg` |

> Thanh giờ "9:41" trên mockup chỉ là khung máy giả, **không** dựng.

### 5.2 Màn hình đầu tiên (above the fold)

Ở màn Kết quả, phần thấy được trước khi cuộn (khoảng 744px đầu của khung 844) phải chứa đủ: **mức kết luận + 1 câu kết luận + con số chính + thẻ finding đầu tiên**. Không chèn gì lên trên `VerdictBanner`.

### 5.3 Bo góc, viền, bóng

- `border-radius: 0` cho mọi thứ (D5). Ngoại lệ: nút xóa trang (tròn 28px), tay kéo sheet (40×4, bo 2px), chấm đánh dấu trên `RateBar` (tròn 16px), spinner (tròn).
- **Dấu "+" ở 4 góc (blueprint corner):** chỉ gắn cho `Card` và **nút chính**. Mỗi dấu 11×11px, đặt lệch ra ngoài góc 6px, màu `text` 55%. Vì dấu nằm ngoài khung, phần tử cha phải còn chỗ ≥ 6px và không được `overflow:hidden` sát cạnh.
- Bóng: `--shadow-lg` cho bottom sheet. Thẻ thường **không** có bóng.

---

## 6. Icon

Dùng `lucide-react`, `strokeWidth={1.5}` (icon dấu tích trong tag và chip: 2.5). Icon luôn đi kèm chữ, trừ nút chỉ có icon (khi đó bắt buộc `aria-label`).

| Ý nghĩa | Icon Lucide | Cỡ |
|---|---|---|
| Khung quét trống | `FileText` | 44 |
| Chụp ảnh | `Camera` | 20 trong nút, 32 trong khung |
| Tải ảnh / PDF lên | `Upload` | 18 |
| Ghi chú riêng tư | `Lock` | 14 |
| Xóa trang | `X` | 14 |
| Rõ, đã xong, chip đã chọn | `Check` | 12–16 |
| Thêm trang | `Plus` | 20 |
| Chụp lại | `RefreshCw` | 16 |
| Lỗi, ảnh mờ, điều khoản bất lợi, Cần cân nhắc | `TriangleAlert` | 32 trong ô lỗi |
| Mất kết nối | `WifiOff` | 32 |
| Quay lại | `ChevronLeft` | 22 |
| Sửa trường | `Pencil` | 16 |
| Hệ thống suy ra | `Info` | 14 |
| Rủi ro cao | `OctagonAlert` | 18 |
| An toàn | `ShieldCheck` | 18 |
| Chưa đủ căn cứ | `CircleHelp` | 18 |
| Dấu hiệu tín dụng đen | `Siren` | 14 |
| Rủi ro pháp lý, căn cứ pháp luật | `Scale` | 14 |
| Bạn nhận → phải trả | `ArrowRight` | 20 |
| Lãi vượt thang 125% trên `RateBar` | `ChevronsRight` | 16 |
| Mâu thuẫn số liệu (màn Xác nhận) | `TriangleAlert` | 16 |
| Lãi gấp X lần | `TrendingUp` | 26 trong ô 52 |
| Xem chi tiết / Thu gọn / Accordion | `ChevronRight` / `ChevronUp` / `ChevronDown` | 16–20 |
| Hỏi tư vấn viên | `MessageCircle` | 20 |
| Xóa dữ liệu | `Trash2` | 16 |
| Không thấy điều khoản đáng lo | `FileCheck` | 32 |

---

## 7. Enum → giao diện

Bảng này là cầu nối giữa `Data_Contracts.md` và UI. Component **phải** map theo đúng bảng, không tự đặt nhãn.

### 7.1 `Verdict` → `VerdictBanner`

| `verdict` | Nhãn (uppercase) | Icon | Token | Trong banner có thêm |
|---|---|---|---|---|
| `safe` | AN TOÀN | `ShieldCheck` | `--verdict-safe-*` | |
| `caution` | CẦN CÂN NHẮC | `TriangleAlert` | `--verdict-caution-*` | |
| `high_risk` | RỦI RO CAO | `OctagonAlert` | `--verdict-high-*` | |
| `insufficient` | CHƯA ĐỦ CĂN CỨ | `CircleHelp` | `--verdict-insufficient-*` | Nút chính (cao 48px), chọn theo bảng §7.1a |

#### 7.1a 🟡 Nút trong banner `insufficient`

Theo Data_Contracts §9.4, `insufficient` có 3 nguyên nhân khác nhau, nên hành động cũng khác nhau. Xét từ trên xuống, dòng đầu tiên khớp thì dùng:

| # | Điều kiện (trong `Report`) | Nút trong banner | Lý do |
|---|---|---|---|
| 1 | `verdict_reason_code` bắt đầu bằng `OUT_OF_SCOPE_` | **Không có nút** | Bổ sung số liệu không đổi được phạm vi |
| 2 | `branch_status.rule_engine` hoặc `branch_status.clause_analysis` là `error` / `timeout` | "Thử lại" → gọi lại bước phân tích, giữ số liệu đã xác nhận | Lỗi hệ thống; bổ sung số liệu không giúp được |
| 3 | Còn lại (thường là `numbers.rate_zone = unknown`) | "Bổ sung thông tin" → quay lại màn Xác nhận | Thiếu số liệu để tính |

Mọi biến thể `insufficient` đều có thêm nút **"Hỏi tư vấn viên"** (`secondary lg`) trong `ReportActions`, vì `output_guard` yêu cầu ca ❓ có gợi ý liên hệ tư vấn viên (Kien_truc §7). Ca `OUT_OF_SCOPE_*` không có nút trong banner nên "Hỏi tư vấn viên" là `primary`.

### 7.2 `FindingType` → `Badge` loại phát hiện

| `type` | Nhãn | Icon | Token |
|---|---|---|---|
| `legal_risk` | Rủi ro pháp lý | `Scale` | `--finding-legal-*` |
| `unfavorable` | Điều khoản bất lợi | `TriangleAlert` | `--verdict-caution-bg` / `-label` |
| `fraud_signal` | Dấu hiệu tín dụng đen | `Siren` | `--verdict-high-bg` / `-label` |
| `insufficient_basis` | Chưa đủ căn cứ | `CircleHelp` | `--verdict-insufficient-bg` / `-label` *(mockup chưa vẽ, đề xuất)* |

Badge: 13px, weight 500, padding 3px 8px, gap 6px, `align-self:flex-start`.

### 7.3 Trạng thái trường ở màn Xác nhận → `ConfirmField`

> 🟡 **Nguồn dữ liệu chưa chốt.** Bảng dưới dùng cả `status`/`confidence` (có trong `FieldValue` của `ExtractionResult`) lẫn `source = derived` (chỉ có trong `ConfirmedValue`). Cần một object cho màn Xác nhận chứa đủ cả hai (giống ADR 0003 cho màn Kết quả). Tạm gọi là `ConfirmView`, định nghĩa ở Data_Contracts; xem §15.

Xét từ trên xuống, **dòng đầu tiên khớp thì dùng**:

| # | Điều kiện (dữ liệu từ API) | Kiểu thẻ | Nền / viền | Tag | Giá trị hiển thị | Nút |
|---|---|---|---|---|---|---|
| 1 | `status` = `not_stated` | Thiếu | `--field-missing-*` | "Hợp đồng không ghi" (nền `--verdict-caution-bg`) | "— Chưa có" (neutral-600) | "+ Thêm <tên trường>" (phụ, 44px, nền `bg`) |
| 2 | `status` = `unreadable` | Thiếu | `--field-missing-*` | "Ảnh không đọc được" | "— Chưa có" | "+ Thêm…" và link "Chụp lại trang N" |
| 3 🟡 | `status` = `ambiguous` **và** `value` = null | Thiếu | `--field-missing-*` | "Hợp đồng ghi không rõ" | "— Chưa có" | "+ Thêm…". `SourceQuote` hiện `raw_text` để người dùng thấy câu gốc |
| 4 | `source` = `derived` | Suy ra | `--field-inferred-*` | "ⓘ Hệ thống suy ra – cần bạn xác nhận" (nền accent-200, chữ accent-900) | giá trị | "Đúng, <câu xác nhận>" (phụ, 44px, full width) + "Sửa" |
| 5 | `status` = `ambiguous` (có `value`) **hoặc** `confidence` < ngưỡng | Tin cậy thấp | `--field-lowconf-bg` + viền **đứt** `--field-lowconf-line` | "Độ tin cậy thấp – <lý do>" (nền neutral-300, chữ neutral-900) | giá trị | "Sửa" |
| 6 | Còn lại | Bình thường | trong suốt, viền divider | | giá trị | "Sửa" |

- Ngưỡng `confidence` (tạm 0,8) lấy từ cấu hình (Data_Contracts Q5), **không** viết cứng trong component. Theo Q5, `confidence` **chỉ để tô màu**, không quyết định trường nào phải xác nhận.
- 🟡 **"Còn N mục cần bạn xác nhận"** đếm: (a) mọi **trường then chốt** chưa xác nhận (Q5: luôn bắt buộc xác nhận, kể cả kiểu "Bình thường"), (b) mọi giá trị `derived` chưa bấm "Đúng" (invariant I3), (c) mọi câu hỏi bắt buộc của `MoneyItemRow` và `UnaccountedRow` chưa trả lời. N do **backend** trả trong `ConfirmView`, frontend không tự đếm (§1.6). Vì vậy trường then chốt kiểu "Bình thường" cũng cần một nút xác nhận; 🟡 đề xuất: nút "Đúng" (`ghost`) cạnh "Sửa".
- Dưới giá trị luôn có `SourceQuote`: trích dẫn italic 14px + "· trang N" (từ `evidence`). Trường suy ra thì dòng này là cách suy ra ("10.000.000đ trừ “phí hồ sơ 2.000.000đ…” · trang 1").

### 7.4 Chất lượng trang → `QualityBadge`, `PageThumbnail`

| Điều kiện (`PageSet.quality`) | Badge | Viền ảnh thu nhỏ |
|---|---|---|
| `is_blurry = false` | "✓ Rõ" (nền `--verdict-safe-bg`, chữ `-label`) | 1px divider |
| `is_blurry = true` | "Mờ" (nền `--verdict-caution-bg`, chữ `-label`) | **2px `--verdict-caution-line`**, ảnh có `blur` |

Trang mờ **không chặn** phân tích (chỉ cảnh báo). Chỉ lỗi `INGEST_BLURRY` từ backend mới chuyển sang màn lỗi `1f`.

> 🟡 **Phụ thuộc chưa có:** `PageSet.quality.is_blurry` chưa được định nghĩa (Data_Contracts §3 để người làm `ingest` quyết). Thiết kế này cần **hai ngưỡng**: (1) "mờ, nên chụp lại" → `is_blurry = true`, chỉ cảnh báo; (2) "quá mờ, không đọc được" → lỗi `INGEST_BLURRY`, chặn. Đồng thời backend phải trả `quality` **ngay sau khi upload từng trang**, trước khi bấm Phân tích, thì màn `1b` mới hiện được cảnh báo. Xem §15.

### 7.5 `RateZone` → `RateBar` (thanh so sánh, `1j`/`1n`/`1o`)

Dữ liệu lấy từ `Report.numbers` (ADR 0003): `legal_rate`, `rate_zone`, `cap_multiple`.

**🟡 Tông màu theo `rate_zone` (D6)**. Dùng cho chấm, sọc, chữ giá trị của `RateBar` và cho `RateMultiple`. **Không** lấy theo `verdict`: ví dụ ca có `fraud_signal` nhưng lãi chỉ 10% vẫn có chấm xanh ở mốc 10%.

| `rate_zone` | Tông | Ghi chú |
|---|---|---|
| `within_cap`, `near_cap_below` | `safe` | |
| `near_cap_above`, `above_cap`, `near_criminal` | `caution` | Khớp kết luận ⚠️ ở Data_Contracts §9.2 |
| `criminal_level` | `high` | Ca này luôn có `fraud_signal`, nên D4 vẫn đúng |
| `unknown` | không màu | Xem dòng cuối danh sách dưới |

- **Thang đo tuyến tính 0–125%.** Vị trí = `min(rate, 1.25) / 1.25`. Mốc 20% nằm ở 16%, mốc 100% nằm ở 80% chiều rộng. Phép tính vị trí chỉ để vẽ, được phép chuyển sang số thực **sau khi** đã định dạng xong giá trị hiển thị (§11.2).
- Track (rãnh nền): cao 8px, `--color-neutral-300`.
- Đoạn từ 0 đến `min(rate, 20%)`: `--verdict-safe-line`.
- Đoạn từ 20% đến `rate` (chỉ khi vượt 20%): sọc chéo `repeating-linear-gradient(45deg, var(--verdict-<tông>-hatch) 0 4px, var(--verdict-<tông>-bg) 4px 8px)`, `<tông>` là `caution` hoặc `high` theo bảng trên.
- Vạch mốc: 1×24px; mốc 20% màu `text` kèm nhãn "20% · tối đa", mốc 100% màu neutral-600 kèm nhãn "100%".
- Chấm đánh dấu 16px, viền `0 0 0 3px var(--color-bg)`, màu `--verdict-<tông>-line`.
- 🟡 **Vượt thang** (`rate` > 125%): chấm nằm ở cuối thang, thay bằng icon `ChevronsRight` 16px cùng màu, kèm nhãn "> 125%" dưới thanh. Giá trị thật vẫn ở dòng trên thanh.
- Dòng trên thanh: "Lãi thực mỗi năm" (trái) · giá trị (phải, 14px/500, màu `--verdict-<tông>-label`).
- `rate_zone = unknown`: track đứt (`repeating-linear-gradient(90deg, neutral-300 0 6px, transparent 6px 10px)`), không có chấm, giá trị "Chưa tính được", chỉ vẽ mốc 20%.

**Chọn A hay B (D2):** `numbers.cap_multiple ≥ 2` → dùng `RateMultiple` (B); còn lại → `RateBar` (A). Mục "Bảng tính chi tiết" luôn có `RateBar`.
- So sánh `≥ 2` trên **giá trị gốc** (chuỗi `Rate`, so bằng decimal), không so trên chuỗi đã làm tròn để hiển thị.
- 🟡 Để frontend không phải tự quyết theo ngưỡng, backend có thể trả sẵn cờ `numbers.show_multiple: bool`. Xem §15.

### 7.6 `LenderKind` → chip ở `LenderTypePicker`

| Giá trị | Nhãn |
|---|---|
| `individual` | Cá nhân |
| `pawn_shop` | Tiệm cầm đồ |
| `app_lender` | App vay |
| `credit_institution` | Ngân hàng / Công ty tài chính |
| `unknown` | Không biết |

### 7.7 `TriState` → `Segmented`

`yes` → "Có" · `no` → "Không" · `unclear` → "Không rõ". Thứ tự luôn là Có · Không · Không rõ.

---

## 8. Component dùng chung

Mỗi component ghi: **mục đích · props chính · quy định hình · trạng thái**. Props (thuộc tính truyền vào) chỉ là gợi ý, người làm được đổi tên nhưng giữ đủ ý.

### 8.1 `Button`

Props: `variant: 'primary' | 'secondary' | 'ghost'`, `size: 'lg' | 'md'`, `icon?`, `block?`, `disabled?`, `disabledReason?`.

| Variant | Hình | Dùng cho |
|---|---|---|
| `primary` | Nền `--color-primary`, chữ trắng, viền cùng màu, **có 4 dấu "+" góc**. Hover `--color-primary-hover` (D7) | 1 hành động chính mỗi màn |
| `secondary` | Trong suốt, viền divider. Hover nền `text` 7% | Hành động phụ, "Hủy", "Câu hỏi nên hỏi bên cho vay" |
| `ghost` | Không viền, chữ `accent-700`. Hover nền accent 10% | "Sửa", "Quay lại danh sách trang", "Xóa dữ liệu" |

- `lg`: cao 52px, Condensed 600 18px. `md`: cao 44px, 15–16px.
- Icon cách chữ 6–8px.
- `disabled`: `opacity: .45`, `cursor: not-allowed`. Nếu có `disabledReason` thì hiện dòng 14px neutral-700, căn giữa, ngay dưới nút.
- Mỗi màn có **tối đa 1 nút `primary`**.

### 8.2 `Card`

Props: `tone?: 'default' | 'missing' | 'lowconf' | 'inferred' | 'clarify' | 'expanded' | Verdict`, `padding?: 'md' | 'lg'`.

- Viền 1px divider, nền trong suốt, có 4 dấu "+" góc, bo 0.
- `tone` đổi nền và viền theo §3 (`clarify`: chỉ viền `--field-missing-line`, nền trong suốt; `expanded`: viền neutral-500).
- `padding`: md = 14px, lg = 16px.

### 8.3 `Badge`

Props: `kind: FindingType | 'clear' | 'blurry'`. Map theo §7.2 và §7.4. Badge luôn có chữ; icon tùy loại.

### 8.4 `ConfidenceTag`

Props: `kind: 'inferred' | 'lowconf' | 'not_stated' | 'unreadable'`, `reason?: string`. Map theo §7.3. 13px, padding 3px 8px, `align-self:flex-start`.

### 8.5 `Chip` / `ChipGroup` (chọn một)

- Chip chưa chọn = `Button secondary` cao 44px, **font Barlow 400 15px** (không dùng Condensed).
- Chip đã chọn = nền `--color-primary`, chữ trắng, weight 500, kèm icon `Check` 14px.
- `ChipGroup`: `flex-wrap: wrap; gap: 8px`; dùng `role="radiogroup"`, mỗi chip `role="radio"` + `aria-checked`.

### 8.6 `Segmented`

- Lưới 3 cột bằng nhau, viền ngoài divider, **có vạch divider giữa mọi ô**, mỗi ô cao 44px, 15px.
- Ô đã chọn: nền `--color-primary`, chữ trắng, weight 500.
- Dùng cho câu hỏi `TriState` (§7.7).

### 8.7 `TermText` (thuật ngữ)

- `text-decoration: underline dotted; text-underline-offset: 4px; cursor: help`.
- Chạm → mở `TermSheet` (§9.3). Khi sheet đang mở, thuật ngữ được tô nền `--color-mark`.
- Là `<button>` không viền để bàn phím và trình đọc màn hình dùng được.

### 8.8 `BottomSheet`

- Backdrop (lớp phủ) `--color-neutral-900` 50%, chạm backdrop để đóng.
- Sheet: dính đáy, nền `bg`, `--shadow-lg`, viền trên divider, padding 10px 20px 20px, gap 14px.
- Tay kéo 40×4px, neutral-400, bo 2px, căn giữa.
- Tiêu đề Condensed 600 26px. Nút đóng ở đáy (`secondary lg`, full width).
- `role="dialog"`, `aria-modal="true"`, focus vào sheet khi mở, Esc để đóng.

### 8.9 `Accordion`

Mỗi hàng: cao ≥ 56px, viền dưới divider, 16px/500, icon `ChevronDown` bên phải (xoay lên khi mở). Nhóm có viền trên divider.

### 8.10 `Spinner` và `Skeleton`

- `Spinner`: tròn, viền 2.5px `accent-300`, `border-top-color: accent-700`, quay `--motion-spin`. Cỡ 16 (cạnh dòng chữ) hoặc 24 (trong danh sách bước).
- `Skeleton` (khung xương chờ tải): thanh nền neutral-300, nhấp nháy opacity 0,55 ↔ 1 theo `--motion-pulse`.
- `SkeletonCard`: viền divider, padding 14px, gap 10px, ba thanh rộng 40% / 65% / 85%, cao 12 / 24 / 12px.

### 8.11 `LoadingState`

Ba dạng, dùng đúng dạng cho từng màn:

| Dạng | Màn | Cấu trúc |
|---|---|---|
| `steps` | Đang phân tích (`1e`) | Tiêu đề 26 + câu phụ ("Thường mất khoảng 20 giây. Bạn cứ giữ màn hình này.") · thanh tiến trình 6px (track neutral-300, phần đã chạy accent) + "Bước 2/3" · danh sách bước (§9.1 `AnalysisProgress`) · ActionBar: `PrivacyNote` + nút "Hủy" (`secondary lg`) |
| `skeleton-fields` | Xác nhận đang tải (`1h`) | Tiêu đề màn giữ nguyên · câu phụ đổi thành `Spinner` 16 + "Đang đọc số liệu từ N trang…" · 4 `SkeletonCard` · nút chính bị tắt |
| `skeleton-report` | Kết quả đang tải (`1p`) | `Spinner` 16 + "Đang tính lãi thực…" · khung banner (thanh 30%/14, 95%/18, 70%/18) · khung 2 con số (2 thanh 38%×40) · 2 `SkeletonCard` |

Vùng chữ trạng thái có `aria-live="polite"`.

### 8.12 `ErrorState`

- Căn giữa, padding trên 72px (màn không TopBar) hoặc 96px, lề 24px, gap 16px.
- Ô icon 64×64, nền `--verdict-caution-bg`, icon 32px `--verdict-caution-line`. **Không bao giờ dùng đỏ** (D3).
- Tiêu đề 26 (`text-wrap: balance`) + mô tả 16 neutral-700. Mô tả phải nói **dữ liệu nào vẫn được giữ** ("Ảnh của bạn vẫn được giữ trong phiên này"). **Không viết cứng số phút**: TTL lấy từ cấu hình `SESSION_TTL_MIN`, và thời gian còn lại phụ thuộc lúc phiên bắt đầu. 🟡 Nếu backend trả thời điểm hết hạn của phiên thì hiện "đến HH:MM".
- ActionBar không viền: nút chính (thử lại / chụp lại) + nút `ghost` 48px (đường lui).
- Nội dung lấy theo `AppError.code` từ backend; câu hiển thị lấy `message_vi`, nếu không có thì lấy từ `vi.ts`. Icon và nút chọn theo bảng §8.12a.

#### 8.12a 🟡 `AppError.code` → `ErrorState`

Nhóm theo **tiền tố** của `code` (Phan_cong §5.4). Danh sách mã đầy đủ do người viết module bổ sung; mã mới không khớp nhóm nào thì rơi vào dòng cuối.

| Nhóm | Ví dụ mã | Icon | Nút chính | Nút `ghost` | Màn |
|---|---|---|---|---|---|
| Mất kết nối (frontend tự sinh khi `fetch` lỗi hoặc timeout, không có response) | `NETWORK_ERROR` | `WifiOff` | "Thử lại" | đường lui của màn | mọi màn |
| Ảnh mờ | `INGEST_BLURRY` | `TriangleAlert` | "Chụp lại trang N" | "Quay lại danh sách trang" | Quét (`1f`) |
| Lỗi đầu vào khác | `INGEST_*` | `TriangleAlert` | "Chụp lại" | "Quay lại danh sách trang" | Quét |
| Không đọc được hợp đồng | `EXTRACTION_*` | `TriangleAlert` | "Chụp lại" | "Tự nhập số liệu" | Xác nhận (`1i`) |
| Phiên hết hạn | `SESSION_EXPIRED` | `TriangleAlert` | "Bắt đầu lại" | | mọi màn |
| Còn lại | | `TriangleAlert` | "Thử lại" | đường lui của màn | mọi màn |

`1i` trên mockup dùng `WifiOff` cho "Chưa đọc được số liệu". Theo bảng này, `WifiOff` **chỉ** dùng khi mất kết nối; lỗi `EXTRACTION_*` dùng `TriangleAlert`.

### 8.13 `EmptyState`

Khung viền **đứt** 1px neutral-400, padding 24px 12px, căn giữa, gap 8px: icon 32 · tiêu đề 18/600 · mô tả 16 neutral-700. Ví dụ ở `1n`: "Không thấy điều khoản đáng lo" / "Vẫn nên đọc kỹ và giữ một bản hợp đồng có chữ ký hai bên."

### 8.14 `Disclaimer` và `PrivacyNote`

- `Disclaimer`: icon `Info` + 14px neutral-700, nằm cuối màn Kết quả, kèm nút `ghost` "Xóa dữ liệu của tôi" (icon `Trash2`). **Bắt buộc có** trên mọi biến thể màn Kết quả. Câu lấy từ `Report.disclaimer`.
- `PrivacyNote`: icon `Lock` 14 + 13px neutral-700: "Ảnh được gửi tới dịch vụ AI để đọc và tự xóa sau N phút", N lấy từ cấu hình `SESSION_TTL_MIN` (không viết cứng 30). Có trên ActionBar của màn Quét và màn Đang phân tích.

### 8.15 `TopBar`, `ActionBar`, `ScreenLayout`

Theo §5.1. `TopBar` nhận `title` (14px neutral-700) và `onBack`. Nút ‹ là `ghost` 44×44, icon màu `text`, `aria-label="Quay lại"`.

---

## 9. Component theo màn

### 9.1 Màn Quét (`components/scan/`, Hưng)

**`ScanFrame`** (khung quét)
- Là `<button>`; chạm vào mở `<input type="file" accept="image/*" capture="environment">` (Phan_cong §6.3).
- Tỷ lệ A4 `aspect-ratio: 1 / 1.414`, nền neutral-100, chữ accent-700, căn giữa ngang.
- 4 góc dạng ngoặc vuông: viền 3px `accent-700`, cạnh 32px.
- **Chưa có trang:** rộng 262px (~45% chiều cao màn); icon `FileText` 44; "Chạm để chụp hợp đồng" 17/500 màu text; "Tối đa 5 trang" 14 neutral-700. Dưới khung: "Đặt giấy trên mặt phẳng, đủ sáng, không lóa" 14 neutral-700.
- **Đã có trang:** thu còn 180px, góc 26px; icon `Camera` 32; "Chạm để chụp<br>trang N" 16/500. Dưới khung: "Đủ sáng, không lóa · [Tải ảnh / PDF lên]" (link accent-700).
- Đủ 5 trang: khung bị tắt, chữ đổi thành "Đã đủ 5 trang".

**`PageList`** + **`PageThumbnail`**
- Nhãn nhóm: "Trang đã thêm" 15/500 + " · 2/5" 400 neutral-700.
- Hàng ảnh thu nhỏ `gap: 12px`; mỗi ảnh 72×102px, nền `#fbfbfc`, viền theo §7.4; dưới ảnh là `QualityBadge` (gap 6px).
- Ô số trang 22×22 ở góc trên trái, nền accent-900, chữ trắng 13/500.
- Nút xóa tròn 28px ở góc trên phải (lệch ra ngoài 10px), nền `bg`, viền divider, icon `X` 14, `aria-label="Xóa trang N"`.
- Ô "Thêm trang" cùng cỡ, viền đứt neutral-500, icon `Plus` 20 + "Thêm trang" 14 accent-700.
- Khi có trang mờ, dưới hàng ảnh hiện **thanh cảnh báo**: nền `--verdict-caution-bg`, chữ `-label`, padding 10px 12px, câu 15px "Trang 2: Mờ – nên chụp lại" + nút `secondary md` "Chụp lại trang này" (viền `-line`, icon `RefreshCw`).

**`LenderTypePicker`** (D1)
- Nhãn "Bên cho vay là ai?" 15/500 + " · bắt buộc" 400 neutral-700; dưới là `ChipGroup` theo §7.6.
- Vị trí: khi **chưa có trang** thì đặt dưới khung quét; khi **đã có trang** thì đặt **trên** `PageList` (theo `1c`).

**ActionBar màn Quét**
- Chưa có trang: `PrivacyNote` + 2 nút cùng hàng: "Chụp ảnh" (`primary lg`, icon `Camera`, `flex: 1.4`) và "Tải ảnh / PDF lên" (`secondary lg` 16px, icon `Upload`, `flex: 1`).
- Đã có trang: `PrivacyNote` + "Phân tích hợp đồng" (`primary lg`, full width). Chưa chọn bên cho vay thì tắt, lý do "Chọn bên cho vay để tiếp tục".

**`AnalysisProgress`** (`1e`)
- `<ol>` 3 bước: "Đọc hợp đồng" · "Tìm các khoản tiền" · "Kiểm tra điều khoản". Mỗi hàng cao ≥ 56px, viền dưới divider, gap 14px, chữ 16px.
- Ô trạng thái 28×28: **xong** = nền `--color-primary` + `Check` trắng, chữ neutral-700 · **đang chạy** = `Spinner` 24, chữ 500 màu text · **chưa tới** = viền neutral-400 + số thứ tự 14px, chữ neutral-700.

### 9.2 Màn Xác nhận (`components/confirm/`, Hưng)

**`ConfirmField`**: theo §7.3. Bố cục trong thẻ (padding 14, gap 6):
1. Hàng đầu: nhãn trường 14 neutral-700 (trái) · nút `ghost` "✎ Sửa" 15px, cao 40 (phải). Trường thiếu thì không có nút Sửa.
2. Giá trị: Condensed 600 26px.
3. `ConfidenceTag` (nếu có).
4. `SourceQuote`.
5. Nút xác nhận hoặc nút thêm (nếu có), cách trên 4px, nền `bg`.

Thứ tự cố định trên màn:
1. `InconsistencyNotice` (nếu có mâu thuẫn), đặt trên cùng.
2. `LenderKindField`.
3. Số tiền ghi trên giấy → Số tiền bạn thực nhận → Ngày nhận tiền → Lãi ghi trên giấy → Lịch trả → Lãi phạt.
4. Các khoản tiền cần làm rõ (`MoneyItemRow`).
5. Các số tiền chưa rõ là gì (`UnaccountedRow`).

**`MoneyItemRow`** (thẻ "Khoản tiền cần làm rõ", tone `clarify`, gap 12)
- Dòng nhỏ "Khoản tiền cần làm rõ" 14/500 màu `--verdict-caution-label`; dưới là tên + số tiền, Condensed 26 ("Phí hồ sơ 2.000.000đ").
- Mỗi câu hỏi: câu 16px + bộ chọn, gap 8:
  - "Ai nhận khoản này?" → `ChipGroup`: Bên cho vay (`lender`) · Người khác (`third_party`). 🟡 **Không có chip "Không rõ"**, vì `ConfirmedMoneyItem.payee` không được là `unknown` (Data_Contracts §7). Bắt buộc chọn; chưa chọn thì tính vào N "mục cần xác nhận".
  - "Có được trả lại không?" → `Segmented` (`refundable`).
  - Chỉ khi chọn "Người khác": thêm "Có bắt buộc phải trả mới được vay không?" (`mandatory`) và "Người nhận có do bên cho vay chỉ định không?" (`payee_designated_by_lender`), cùng dùng `Segmented`. Khi chọn "Bên cho vay" thì **không hỏi** `mandatory`, giữ giá trị trích xuất; theo Data_Contracts §8.2, khoản trả bên cho vay được tính là chi phí vay dù có bắt buộc hay không.
  - Các trường khác cần xác nhận theo Data_Contracts §6 (`payer`, `deducted_from_disbursement`, `amount`, `occurrences`) hiển thị sẵn theo giá trị trích xuất, có nút "Sửa". 🟡 `payer` cũng không được `unknown` sau xác nhận: nếu trích xuất ra `unknown` thì hiện thành câu hỏi bắt buộc "Ai trả khoản này?" (Bạn · Bên cho vay · Người khác).

**🟡 `LenderKindField`** (bên cho vay, `ConfirmEdits.lender_kind`)
- Thẻ thường: nhãn "Bên cho vay" + giá trị (nhãn §7.6) + nút "Sửa". Bấm Sửa thì mở `ChipGroup` §7.6 ngay trong thẻ.
- Khi người dùng đổi giá trị, hiện dòng 14px neutral-700: "Đổi loại bên cho vay sẽ phân tích lại các điều khoản". Lý do: việc đổi sẽ hủy và chạy lại `clause_analysis` (Kien_truc §1).
- Nếu `Classification.lender_kind` khác lựa chọn của người dùng ở màn Quét (`lender_kind_user`), thẻ dùng tone `inferred`, tag "ⓘ Hệ thống nhận ra khác lựa chọn của bạn", kèm `SourceQuote` từ `signals[].evidence`.

**🟡 `UnaccountedRow`** (một `UnaccountedAmount`, tone `clarify`)
- Dòng nhỏ "Số tiền chưa rõ là gì" 14/500 `--verdict-caution-label` · số tiền Condensed 26 (hoặc "— Không rõ số tiền") · `SourceQuote` từ `raw_text` + "· trang N".
- Câu hỏi "Khoản này là gì?" → `ChipGroup` theo `UnaccountedAction`: "Không phải tiền phải trả" (`ignore`) · "Là một khoản phí riêng" (`add_as_money_item`) · "Thuộc một số liệu ở trên" (`part_of_field`).
- Chọn `add_as_money_item` thì mở ngay bên dưới các câu hỏi giống `MoneyItemRow`. Chọn `part_of_field` thì hiện `ChipGroup` liệt kê các trường tiền ở trên.
- Bắt buộc trả lời, nên tính vào N.

**🟡 `InconsistencyNotice`** (danh sách `inconsistencies`)
- Thanh cảnh báo kiểu thanh ảnh mờ ở §9.1: nền `--verdict-caution-bg`, chữ `-label`, icon `TriangleAlert` 16, câu 15px lấy theo `detail_code` từ template (không tự ghép).
- Mỗi mâu thuẫn có link "Xem" cuộn tới thẻ của trường đầu tiên trong `fields`. Thẻ liên quan có thêm vạch trái 3px `--verdict-caution-line`.
- Chỉ cảnh báo, không chặn xác nhận.

**ActionBar màn Xác nhận**: dòng "Còn N mục cần bạn xác nhận" (14, căn giữa) + "Xác nhận và xem kết quả" (`primary lg`). 🟡 Khi N > 0 thì nút **tắt**, dòng trên chính là lý do (`aria-describedby`); bấm vào dòng đó thì cuộn tới mục chưa xác nhận đầu tiên. Khi N = 0 thì ẩn dòng này. Cách đếm N ở §7.3.

### 9.3 Màn Kết quả (`components/report/`, Lộc)

> **Nguồn dữ liệu** (ADR 0003): mọi component dưới đây chỉ đọc từ `Report`. Tên trường như `Report.numbers.*`, `Report.findings[].type` là tên tạm, khớp với bản định nghĩa `Report` sẽ viết ở Data_Contracts §10.

**`VerdictBanner`**: `Card` tone theo `Report.verdict`, padding 16, gap 8. Dòng nhãn (icon 18 + nhãn uppercase, §7.1) · câu kết luận 18/600 màu `-ink` (`Report.headline`). Thuật ngữ trong câu bọc bằng `TermText`. Ca `insufficient` có nút theo §7.1a.

**`KeyNumbers`**: `Card` padding 16, gap 16. Lưới `1fr auto 1fr`, căn đáy: trái "Bạn nhận" + `numbers.amount_received` · giữa `ArrowRight` · phải "Phải trả sau <kỳ hạn>" + `numbers.total_paid` (căn phải). Nhãn 14 neutral-700, số Condensed 26. Khi `numbers.term` null thì nhãn phải chỉ là "Phải trả". Bên dưới là `RateBar` hoặc `RateMultiple` (§7.5). Khi `Report.numbers` null (ca `OUT_OF_SCOPE_*`) thì **không** hiện `KeyNumbers`.

**`RateMultiple`** (B): viền trên divider, padding trên 14, gap 14. Ô 52×52 nền `--verdict-<tông>-bg`, icon `TrendingUp` màu `--verdict-<tông>-line`, `<tông>` theo `rate_zone` (§7.5, D6), nên lãi 60% (`above_cap`) có ô **cam**, không đỏ · "Lãi thực **gấp 5,7 lần** mức cho phép" 16px (cụm in đậm 600 màu `--verdict-<tông>-label`) · dòng phụ 14 "114%/năm so với tối đa 20%/năm".

**`FindingCard`**
- Tiêu đề nhóm trên danh sách: `h3` Condensed 18 "N điểm cần chú ý" (biến thể thiếu căn cứ: "Đã thấy N điểm cần chú ý").
- **Thu gọn** (`1j`): `Badge` loại (`findings[].type`) · tiêu đề 18/600 · tác động 16 neutral-800 · link "Xem chi tiết ›" 15/500, vùng chạm ≥ 44 (§1.4).
- **Mở rộng** (`1l`): tone `expanded`, gap 12, thêm 3 khối (mỗi khối có nhãn 14 neutral-700 + nội dung, gap 6):
  1. "Nguyên văn hợp đồng · trang N, Điều M" → hộp trích dẫn: nền neutral-100, viền divider, padding 12, 16px italic, lh 1.55. Phần quan trọng bọc `<mark>` nền `--color-mark`.
  2. "Cách tính" → 16px `tabular-nums`, kết quả cuối in đậm 600.
  3. "Căn cứ pháp luật · chạm để đọc" → `CitationList`: nút `secondary` cao 44, 14/500, chữ accent-800, viền accent-400, icon `Scale` ("BLDS 2015, Điều 468"). Chạm để mở `url` của citation.
  4. "Thu gọn ⌃" 15/500 accent-700.
- Thứ tự thẻ giữ đúng thứ tự `findings` từ API (đã sắp theo `severity` rồi `type`), frontend không sắp lại.

**`ReportActions`**: `h3` "Việc nên làm" + "Hỏi tư vấn viên" (icon `MessageCircle`) + "Câu hỏi nên hỏi bên cho vay", gap 10. Vai trò nút theo biến thể (mỗi màn tối đa 1 `primary`):

| Biến thể | "Hỏi tư vấn viên" | "Câu hỏi nên hỏi bên cho vay" |
|---|---|---|
| `high_risk`, `caution` | `primary lg` | `secondary lg` |
| `safe` | không có | `secondary lg` |
| `insufficient` (có nút trong banner) | `secondary lg` | `secondary lg` |
| `insufficient` + `OUT_OF_SCOPE_*` | `primary lg` | không có |

- "Câu hỏi nên hỏi bên cho vay" mở `BottomSheet` liệt kê danh sách câu hỏi. 🟡 Danh sách lấy từ **một trường cấp báo cáo** (tạm gọi `Report.questions_for_lender`), do backend gộp từ các finding và lọc trùng. Frontend không tự nối. Xem §15.

**`CalcBreakdown`, `Glossary`**: nằm trong `Accordion` 3 hàng: "Bảng tính chi tiết" (chứa `RateBar` + `Report.breakdown.cashflows` / `cost_items`) · "Căn cứ pháp luật" · "Giải thích thuật ngữ" (`Report.glossary`). Khi `Report.breakdown` null thì ẩn hàng "Bảng tính chi tiết".

**`TermSheet`** (`1m`): `BottomSheet` với tiêu đề "<Thuật ngữ> là gì?" · giải nghĩa 16px lh 1.55 · hộp ví dụ (nền neutral-100, viền divider, padding 12) · nút "Đã hiểu". **Mọi thuật ngữ** (lãi thực, khấu trừ, gốc cuối kỳ, BLDS…) dùng chung component này; nội dung lấy từ `Report.glossary` hoặc glossary của màn Xác nhận.

---

## 10. Màn hình và trạng thái

Mỗi màn phải dựng **đủ các trạng thái trong bảng** trước khi coi là xong.

### 10.1 `ScanScreen`

| Trạng thái | Mockup | Điều kiện | Ghi chú |
|---|---|---|---|
| Rỗng | `1a` | Chưa có trang | Khung quét lớn, 2 nút Chụp / Tải lên |
| Có trang | `1c` | ≥ 1 trang | Khung nhỏ, chip bên cho vay, danh sách trang, nút Phân tích |
| Có trang mờ, chưa chọn bên cho vay | `1b` | | Thanh cảnh báo cam; nút Phân tích tắt kèm lý do |
| Đang phân tích | `1e` | Đã gửi, đang chạy ingest → extraction → classify | `LoadingState steps` |
| Lỗi ảnh mờ | `1f` | `AppError.code = INGEST_BLURRY` | Tiêu đề "Ảnh trang N bị mờ, vui lòng chụp lại"; ảnh thu nhỏ 110×156 viền cam; 2 mẹo; nút "Chụp lại trang N" + ghost "Quay lại danh sách trang" |
| Lỗi khác | theo `ErrorState` | Lỗi khác từ API | |

### 10.2 `ConfirmScreen`

| Trạng thái | Mockup | Ghi chú |
|---|---|---|
| Thành công | `1g` | Tiêu đề "Kiểm tra lại số liệu" + "AI có thể đọc nhầm, bạn sửa nếu sai"; TopBar "Bước 2/3" |
| Đang tải | `1h` | `LoadingState skeleton-fields` |
| Lỗi | `1i` | Icon `WifiOff`, "Chưa đọc được số liệu", nút "Thử lại" + ghost "Tự nhập số liệu" |
| Rỗng | | Không có trường nào đọc được → toàn bộ thẻ ở kiểu "Thiếu" (§7.3), không có màn riêng |

### 10.3 `ReportScreen`

| Trạng thái | Mockup | Nội dung theo thứ tự |
|---|---|---|
| `high_risk` | `1k` (+ `1j` trong Bảng tính) | Banner · KeyNumbers + RateMultiple · finding · Việc nên làm · Accordion · Disclaimer |
| `caution` | *chưa vẽ* | Như `high_risk` nhưng banner cam; con số chọn A/B theo §7.5 |
| `safe` | `1n` | Banner xanh · KeyNumbers + RateBar · finding **hoặc** `EmptyState` nếu không có finding · nút "Câu hỏi nên hỏi bên cho vay" · Accordion · Disclaimer |
| `insufficient` | `1o` | Banner xám xanh có nút theo §7.1a ("Bổ sung thông tin" hoặc "Thử lại") · KeyNumbers + RateBar (đứt khi `rate_zone = unknown`) · "Đã thấy N điểm cần chú ý" · Việc nên làm (có "Hỏi tư vấn viên") · Accordion · Disclaimer |
| `insufficient` + `OUT_OF_SCOPE_*` | *chưa vẽ* | Banner xám xanh không nút, câu lý do, **không** có KeyNumbers, nút "Hỏi tư vấn viên" (`primary`), Disclaimer |
| Đang tải | `1p` | `LoadingState skeleton-report` |
| Lỗi | `1q` | "Chưa tính được kết quả" · "Số liệu bạn đã xác nhận vẫn được giữ." · nút "Thử lại" + ghost "Quay lại sửa số liệu" |
| Chi tiết finding | `1l` | `FindingCard` mở rộng tại chỗ (không chuyển trang) |
| Thuật ngữ | `1m` | `TermSheet` |

---

## 11. Câu chữ và định dạng số

### 11.1 `i18n/vi.ts`

- Mọi chữ **cố định** của giao diện (nhãn nút, tiêu đề màn, câu phụ, nhãn enum ở §7, câu lỗi mặc định) nằm trong `vi.ts`, nhóm theo màn: `scan.*`, `confirm.*`, `report.*`, `common.*`, `enum.*`. 🟡 Chủ nhóm `enum.*`: **Lộc** (cùng chủ với `common.*`), Hưng duyệt các nhãn `LenderKind`, `TriState` và `UnaccountedAction` vì chúng dùng ở màn Quét và Xác nhận. Cần bổ sung vào Phan_cong §4.
- Chữ **do backend sinh** (`headline`, tiêu đề và giải thích finding, câu hỏi cho bên cho vay, disclaimer, glossary, `message_vi` của lỗi) hiển thị nguyên văn, **không** đưa vào `vi.ts`, **không** ghép thêm.
- Giọng văn: xưng "bạn", câu ngắn, chủ động, không dọa ("Không nên ký", không viết "Bạn sắp bị lừa").
- Không dùng thuật ngữ tiếng Anh trên giao diện người dùng (trang `/dev` thì được).

Ví dụ khóa (key):

```ts
export const vi = {
  common: { back: 'Quay lại', retry: 'Thử lại', cancel: 'Hủy', understood: 'Đã hiểu',
            privacy: (min: number) => `Ảnh được gửi tới dịch vụ AI để đọc và tự xóa sau ${min} phút`,
            deleteData: 'Xóa dữ liệu của tôi', step: (i: number, n: number) => `Bước ${i}/${n}` },
  scan: { title: 'Kiểm tra hợp đồng vay', subtitle: 'Chụp rõ từng trang trước khi ký',
          frameEmpty: 'Chạm để chụp hợp đồng', frameMax: 'Tối đa 5 trang',
          frameNext: (n: number) => `Chạm để chụp\ntrang ${n}`,
          tip: 'Đặt giấy trên mặt phẳng, đủ sáng, không lóa',
          capture: 'Chụp ảnh', upload: 'Tải ảnh / PDF lên', addPage: 'Thêm trang',
          lenderQuestion: 'Bên cho vay là ai?', required: 'bắt buộc',
          analyze: 'Phân tích hợp đồng', needLender: 'Chọn bên cho vay để tiếp tục',
          blurryBar: (n: number) => `Trang ${n}: Mờ – nên chụp lại`, recapture: 'Chụp lại trang này' },
  confirm: { title: 'Kiểm tra lại số liệu', subtitle: 'AI có thể đọc nhầm, bạn sửa nếu sai',
             edit: 'Sửa', empty: '— Chưa có', remaining: (n: number) => `Còn ${n} mục cần bạn xác nhận`,
             submit: 'Xác nhận và xem kết quả' },
  report: { topbar: 'Kết quả kiểm tra', findingsTitle: (n: number) => `${n} điểm cần chú ý`,
            actionsTitle: 'Việc nên làm', askAdvisor: 'Hỏi tư vấn viên',
            questionsForLender: 'Câu hỏi nên hỏi bên cho vay', seeDetail: 'Xem chi tiết', collapse: 'Thu gọn',
            addInfo: 'Bổ sung thông tin' },
  enum: { verdict: { safe: 'An toàn', caution: 'Cần cân nhắc', high_risk: 'Rủi ro cao', insufficient: 'Chưa đủ căn cứ' },
          findingType: { legal_risk: 'Rủi ro pháp lý', unfavorable: 'Điều khoản bất lợi',
                         fraud_signal: 'Dấu hiệu tín dụng đen', insufficient_basis: 'Chưa đủ căn cứ' } },
} as const;
```

### 11.2 Định dạng số (`utils/format.ts`)

| Loại | Quy tắc | Ví dụ |
|---|---|---|
| Tiền (`Money`, int đồng) | Dấu chấm ngăn hàng nghìn, chữ "đ" viết liền | `10000000` → `10.000.000đ` |
| Tiền có dấu (`CashFlow.amount` trong bảng tính) | Dấu trừ "−" (U+2212) liền trước số khi âm; dương không có dấu "+" | `-2000000` → `−2.000.000đ` |
| Tiền viết gọn (chỉ trong câu do template sinh) | Frontend **không** tự rút gọn | "2 triệu", "10,3 triệu" |
| Lãi suất (`Rate`, chuỗi `"1.1406"`) | Nhân 100, làm tròn `ROUND_HALF_UP` đến **2 chữ số thập phân** của % (Data_Contracts §0.1), **bỏ số 0 thừa ở cuối**; dấu phẩy thập phân. Áp dụng cho **cả** con số chính lẫn bảng tính | `"1.1406"` → `114,06%` · `"0.196"` → `19,6%` · `"0.2"` → `20%` |
| Lãi theo kỳ | Kèm đơn vị | `1%/tháng`, `114,06%/năm`, `5%/ngày` |
| Bội số (`cap_multiple`) | 1 chữ số thập phân, dấu phẩy | `"5.7"` → `5,7 lần` |

> **Vì sao không làm tròn con số chính đến số nguyên:** 19,6% (`near_cap_below`, ✅) và 20,4% (`near_cap_above`, ⚠️) sẽ cùng hiện "20%" dù kết luận khác nhau. Câu do template sinh (ví dụ `headline` "khoảng 114%/năm") được làm tròn theo template của backend, frontend không sửa.
| Ngày (`Date`) | `dd/mm/yyyy` | `2026-11-25` → `25/11/2026` |

- **Không** parse `Rate` sang `float` để tính toán; chỉ chuyển để hiển thị (dùng thư viện decimal nhỏ hoặc xử lý chuỗi).
- Số tiền trong ô nhập: bàn phím số (`inputMode="numeric"`), tự chèn dấu chấm khi gõ, gửi lên API dạng int.

---

## 12. Trợ năng

- Vùng chạm ≥ 44px (nút chính 52px). Phần tử nhìn thấy nhỏ hơn 44px (nút "Sửa" 40, link "Xem chi tiết") thì mở rộng vùng chạm bằng padding, và bù lại bằng margin âm để bố cục không đổi (như mockup).
- Tương phản chữ ≥ 4,5:1. Không đặt chữ neutral-700 trên nền có màu đậm hơn neutral-100. Chữ trắng chỉ đặt trên `--color-primary` hoặc màu đậm hơn (D7).
- Viền focus (`--color-accent` trên `--color-bg`) cần ≥ 3:1 (yêu cầu cho thành phần không phải chữ). 🟡 Kiểm lại bằng công cụ đo tương phản trước khi chốt token.
- `:focus-visible`: viền 2px `--color-accent`, `outline-offset: 2px`. Không xóa outline mà không thay thế.
- Mọi nút chỉ có icon phải có `aria-label`. Badge và tag có chữ, không chỉ màu.
- Nút tắt dùng `disabled` thật, kèm `aria-describedby` trỏ tới dòng lý do.
- `@media (prefers-reduced-motion: reduce)`: tắt animation spin/pulse, thay bằng chữ "Đang tải…".
- Chữ tiếng Việt: kiểm tra đủ dấu (ạ, ữ, ỹ) với Barlow subset `vietnamese` trên cả iOS và Android.

---

## 13. UI test module (`/dev`)

Theo Phan_cong §5.7 và §6.1, mỗi module phải có UI để test thủ công. Trang `/dev` dùng **chính các component thật** ở §8–§9, chỉ thêm phần khung dành cho dev.

### 13.1 Bố cục

```
┌─ DevToolbar ──────────────────────────────────────────────────────────────┐
│ Case: [ case_03 ▾ ]   Màn: [Scan|Confirm|Report]   Trạng thái: [Tải|Lỗi|Rỗng|OK] │
├─────────────────────────────┬─────────────────────────────────────────────┤
│ Khung máy 390×844           │ Tab: [Thực tế] [Fixture] [Lệch]              │
│ (render component thật)     │ JSON, font mono 13px, có thu gọn từng nhánh  │
└─────────────────────────────┴─────────────────────────────────────────────┘
```

- Màn hình ≥ 1024px: 2 cột; nhỏ hơn: JSON nằm dưới khung máy.
- Khung máy: 390×844, viền divider, `--shadow-lg`, nền `--color-bg`, nội dung cuộn trong khung. Có nút đổi rộng 360 / 390 / 430.
- Nền ngoài khung: `#e4e4e6` để phân biệt với nền app.
- `DevToolbar`: dùng `Segmented` và `select`; chữ 14px; được phép dùng tiếng Anh.
- Tab "Lệch": liệt kê đường dẫn (`Path`) của trường lệch giữa thực tế và fixture; dòng lệch tô nền `--color-mark` và có vạch trái 3px `--verdict-caution-line`.
- **Trường bỏ qua khi so lệch** (luôn khác giữa các lần chạy). Danh sách đặt trong một file cấu hình của trang `/dev`, có công tắc "Hiện cả trường bỏ qua":
  - mọi object: `schema_version`, `input_hash`, `extraction_id`, `meta.*` (`model`, `prompt_version`, `created_at`);
  - `ExtractionResult`: `*.confidence`, `*.evidence.bbox`;
  - `Report`: các câu chữ (`headline`, `findings[].title` / `explanation` / `impact`, `glossary[].meaning`) **khi bật LLM #3**, vì lời văn thay đổi mỗi lần; khi chỉ dùng template thì vẫn so.
- Số (`Money`, `Rate`) so **chính xác**, `Rate` so bằng decimal chứ không so chuỗi (`"0.20"` bằng `"0.2"`).
- Có nhãn "DEV" nhỏ ở góc (nền accent-900, chữ trắng, mono 11px) để không nhầm với app thật khi quay demo.

### 13.2 Ba lớp: View · Adapter · Screen

Contract (`backend/app/contracts/report.py`…) còn đang là stub, và một số mục ở §15 chưa chốt. Để **dựng UI ngay mà không phải chờ**, frontend tách 3 lớp:

```
API (types.gen.ts)  ──►  adapter (src/view/adapters/*.ts)  ──►  View props (src/view/types.ts)  ──►  *View component
        ▲                     chỉ đổi tên, chọn trường;                 do frontend sở hữu,                 chỉ hiển thị,
   Screen gọi API             KHÔNG tính, KHÔNG kết luận                ổn định                             không fetch
```

- **`*View`** (`ScanView`, `ConfirmView`, `ReportView`) chỉ nhận **View props** (§13.3) + `state` + callback. Không import `types.gen.ts`, không fetch.
- **Adapter** chuyển object API sang View props: đổi tên, chọn trường, làm phẳng. **Cấm** tính số, so ngưỡng nghiệp vụ hay sinh câu chữ. Khi contract chốt khác với §13.3, **chỉ sửa adapter**, không sửa component.
- **`*Screen`** (`ScanScreen`…) gọi API, gọi adapter, truyền vào `*View`. Đây là lớp duy nhất biết `sessionId`, router, fetch.
- Mọi `*View` nhận `state: 'loading' | 'error' | 'empty' | 'success'` và `error?: ViewError`, để công tắc "Trạng thái" ở `/dev` ép được từng trạng thái.
- Trang `/dev` chỉ được đăng ký route khi `import.meta.env.DEV` hoặc cờ `APP_ENV=dev`.

> **Mục 🟡 không chặn việc dựng.** Dựng theo bản đang ghi trong tài liệu. Nếu sau này chốt khác: đổi adapter, đổi fixture UI (§13.4), và chỉ sửa component khi **hình** thay đổi.

### 13.3 View props (hợp đồng giữa adapter và component)

Đặt ở `frontend/src/view/types.ts`. Tên trường dùng `snake_case` giống API để adapter mỏng nhất có thể. Kiểu enum (`Verdict`, `RateZone`, `FindingType`, `LenderKind`, `TriState`, `FieldStatus`, `ValueSource`, `Party`, `UnaccountedAction`, `InconsistencyType`, `PeriodUnit`) **chép đúng giá trị** ở Data_Contracts §1; khi có `types.gen.ts` thì import lại từ đó.

```ts
// ── Dùng chung ──
type Money = number;          // int đồng (Data_Contracts §0.1)
type Rate = string;           // chuỗi decimal "0.2"; KHÔNG parse float để tính (§11.2)
type IsoDate = string;        // "YYYY-MM-DD"
type ScreenState = 'loading' | 'error' | 'empty' | 'success';
interface ViewError { code: string; message_vi?: string; params?: { page?: number } }
interface Quote { text: string; page: number; clause_label?: string; highlights?: string[] } // highlights: chuỗi con khớp nguyên văn trong text, để bọc <mark>
interface Term { term: string; meaning: string; example?: string }

// ── Màn Quét (Hưng) ──
interface ScanViewProps {
  state: ScreenState; error?: ViewError;
  pages: { id: string; index: number; thumb_url: string; is_blurry: boolean }[];
  max_pages: number;                       // 5
  lender_kind: LenderKind | null;          // null = chưa chọn → nút Phân tích tắt
  phase: 'idle' | 'analyzing';
  progress_step?: 1 | 2 | 3;               // khi analyzing (§9.1 AnalysisProgress)
  session_ttl_min: number;                 // cho PrivacyNote
  onCapture(): void; onUpload(): void; onRemovePage(id: string): void;
  onRecapture(id: string): void; onSelectLender(k: LenderKind): void; onAnalyze(): void; onCancel(): void;
}

// ── Màn Xác nhận (Hưng) ──
interface ConfirmFieldVM {
  path: string;                            // "fields.amount_received"
  label: string;                           // nhãn hiển thị; lấy từ vi.ts theo path
  value_kind: 'money' | 'date' | 'rate' | 'text';
  value: Money | IsoDate | Rate | null;
  display_vi?: string;                     // 🟡 với trường phức hợp (lãi, lịch trả, lãi phạt): câu do template backend sinh, frontend không ghép
  status: FieldStatus; source: ValueSource; confidence: number | null;
  is_key: boolean; confirmed: boolean;
  lowconf_reason?: string;                 // "<lý do>" trong tag Tin cậy thấp
  quote?: Quote;                           // SourceQuote; trường derived thì là câu cách suy ra
}
interface MoneyItemVM {
  id: string; name: string; amount: Money | null; quote?: Quote;
  payer: Party; payee: Party | null;       // null = chưa chọn
  mandatory: TriState; payee_designated_by_lender: TriState | null;
  refundable: TriState | null; deducted_from_disbursement: TriState; occurrences: number;
}
interface ConfirmViewProps {
  state: ScreenState; error?: ViewError;
  lender: { user_choice: LenderKind; detected: LenderKind; quote?: Quote };
  inconsistencies: { type: InconsistencyType; fields: string[]; message_vi: string }[];
  fields: ConfirmFieldVM[];                // đã theo thứ tự §9.2
  money_items: MoneyItemVM[];
  unaccounted: { id: string; amount: Money | null; quote: Quote; action: UnaccountedAction | null }[];
  remaining_count: number;                 // N, do backend đếm (§7.3)
  confidence_threshold: number;            // từ cấu hình, tạm 0.8
  glossary: Term[];
  onEdit(path: string, value: unknown): void; onConfirmDerived(path: string): void;
  onMoneyItem(id: string, patch: Partial<MoneyItemVM>): void;
  onUnaccounted(id: string, action: UnaccountedAction, target?: string): void;
  onChangeLender(k: LenderKind): void; onSubmit(): void;
}

// ── Màn Kết quả (Lộc), theo ADR 0003 ──
interface FindingVM {
  id: string; type: FindingType; severity: 'high' | 'medium' | 'low';
  title: string; impact: string; explanation: string;
  quote?: Quote; calc_text?: string;
  citations: { label: string; url: string }[];
}
interface ReportViewProps {
  state: ScreenState; error?: ViewError;
  verdict: Verdict; verdict_reason_code: string;
  headline: string; disclaimer: string;
  branch_status: { rule_engine: BranchStatus; clause_analysis: BranchStatus };
  numbers: null | {
    amount_received: Money; total_paid: Money;
    term: { count: number; unit: PeriodUnit } | null;
    legal_rate: Rate | null; rate_zone: RateZone; cap_multiple: Rate | null;
  };
  breakdown: null | {
    cashflows: { date: IsoDate; label: string; amount: Money }[];   // amount có dấu
    cost_items: { label: string; amount_total: Money; reason: string }[];
  };
  findings: FindingVM[];                   // giữ đúng thứ tự từ API
  questions_for_lender: string[];
  glossary: Term[];
  onRetry(): void; onAddInfo(): void; onAskAdvisor(): void; onDeleteData(): void;
}
```

- Câu chữ trong View props (`headline`, `title`, `message_vi`, `display_vi`, `label` của cashflow) là **chữ do backend sinh**: component hiển thị nguyên văn (§11.1).
- Quy tắc chọn giao diện theo dữ liệu (§7.1a nút banner, §7.3 kiểu thẻ, §7.5 tông màu và A/B) viết thành **hàm thuần** trong `src/view/rules.ts` (ví dụ `bannerAction(props)`, `fieldTone(field, threshold)`, `rateTone(zone)`), mỗi hàm có unit test. Đây là quy tắc **hiển thị**, không phải kết luận nghiệp vụ, và là chỗ duy nhất được viết các quy tắc đó.

### 13.4 Fixture UI (dựng không cần backend)

- Đặt ở `frontend/src/dev/fixtures/<màn>/<tên>.json`, **đúng dạng View props** (bỏ callback). `/dev` có công tắc nguồn: **Fixture UI** (mặc định, không cần backend) · **Backend** (`GET /dev/cases` → API → adapter).
- Fixture UI **khác** fixture case ở `backend/tests/fixtures/cases/` (Phan_cong §3.3): fixture case là đáp án nghiệp vụ, còn fixture UI dùng để phủ mọi biến thể hình. Khi backend chạy được, case thật đi qua adapter phải ra View props **khớp** fixture UI cùng tên (tab "Lệch").
- **Bộ tối thiểu phải có**, mỗi dòng là một file. Mỗi màn có thêm `loading`, `error-*` theo §8.12a.

| Màn | Fixture | Phủ quy tắc |
|---|---|---|
| Scan | `empty` · `two-pages` · `blurry-no-lender` · `full-5` · `analyzing-step2` · `error-blurry` | §9.1, §10.1, `1a`–`1f` |
| Confirm | `all-states` (đủ 6 kiểu thẻ ở §7.3) · `money-item-lender` · `money-item-third-party` · `unaccounted` · `inconsistency` · `lender-mismatch` · `all-missing` · `ready` (N = 0) | §7.3, §9.2, §10.2 |
| Report | `high-risk-criminal` (lãi ≥ 110%, `RateMultiple` đỏ) · `high-risk-fraud-low-rate` (fraud nhưng lãi 10%, chấm xanh) · `caution-above-cap` (60%, `RateMultiple` cam) · `caution-near-cap` (20,4%, `RateBar`) · `safe-no-findings` (`EmptyState`) · `safe-near-cap` (19,6%) · `insufficient-unknown` · `insufficient-branch-error` · `out-of-scope` · `rate-over-125` | §7.1a, §7.5, D6, §10.3 |

### 13.5 Trang mẫu component `/dev/ui`

Đây là **nguồn đối chiếu chung** để hai người dựng giống nhau. Ai làm component nào thì thêm component đó vào trang này.
- Mỗi component trong `common/` và `scan/`, `confirm/`, `report/` có một khối: tên + mục spec (ví dụ "§8.1 Button") + **mọi biến thể** đặt cạnh nhau (variant × size × disabled; mọi `tone` của `Card`; mọi `kind` của `Badge`; `RateBar` cho đủ 7 `rate_zone` và ca > 125%).
- Có công tắc độ rộng 360 / 390 / 430 như khung máy ở §13.1.
- Đầu trang hiện bảng màu từ `tokens.css` (đọc biến CSS lúc chạy, không chép mã hex) và mẫu chữ cho từng vai trò ở §4, gồm câu thử dấu "Hợp đồng vay ạ, ữ, ỹ".
- PR thêm hoặc sửa component **phải** kèm ảnh chụp khối đó trên `/dev/ui`.

### 13.6 Thứ tự dựng

Bám lịch Phan_cong §7. Bước sau dùng lại bước trước, nên **không dựng lại** những gì đã có trong `common/`.

| # | Việc | Người | Ngày | Xong khi |
|---|---|---|---|---|
| 0 | Khung `/dev` (route, `DevToolbar`, khung máy, công tắc nguồn), `/dev/ui` rỗng | Lộc (khung frontend) | 1–2 | Mở được `/dev` và `/dev/ui` |
| 1 | `tokens.css`, `base.css` + font, `format.ts` (tiền, ngày, `Rate`) + unit test, `vi.ts` nhóm `common.*`, `enum.*`, `view/types.ts` | Hưng làm, Lộc duyệt (Hưng cần trước) | 2 | Trang mẫu hiện đúng bảng màu và chữ |
| 2 | `common/` đợt 1: `ScreenLayout`, `TopBar`, `ActionBar`, `Button`, `Card`, `Chip`/`ChipGroup`, `Spinner`, `ErrorState`, `PrivacyNote`, `Badge` (`clear` / `blurry`) | Hưng | 2 | Đủ biến thể trên `/dev/ui` |
| 3 | `scan/` + `ScanView` + fixture Scan | Hưng | 2–3 | Đủ fixture §13.4 |
| 4 | `common/` đợt 2: `Segmented`, `ConfidenceTag`, `TermText`, `BottomSheet`, `Skeleton`, `LoadingState`; `confirm/` + `ConfirmView` + fixture Confirm | Hưng | 4 | Đủ fixture §13.4 |
| 5 | `common/` đợt 3: `Accordion`, `EmptyState`, `Disclaimer`, `Badge` loại finding; `report/` + `ReportView` + fixture Report; `view/rules.ts` + test | Lộc (có thể bắt đầu từ ngày 2 với fixture UI) | 2–5 | Đủ fixture §13.4 |
| 6 | Adapter + `*Screen` nối API thật; tab "Lệch" xanh trên case thật | Theo màn | khi API sẵn | Case thật khớp fixture UI |

Component trong `common/` do người cần trước làm, người kia duyệt (Phan_cong §4). Nếu cả hai cùng cần một component, **báo trước trong họp nhanh** để tránh mỗi người dựng một bản.

---

## 14. Checklist review PR

Người duyệt PR frontend tick đủ trước khi merge:

- [ ] Không có mã hex, `px` cỡ chữ hay khoảng cách viết cứng ngoài `tokens.css` (trừ kích thước riêng của component như 72×102).
- [ ] Đúng font: tiêu đề, con số, nút dùng Condensed 600; chip và thân dùng Barlow.
- [ ] Mỗi màn ≤ 1 nút `primary`, nằm ở ActionBar hoặc cuối nội dung.
- [ ] Nút tắt có dòng lý do.
- [ ] Đỏ chỉ xuất hiện ở `high_risk` / `fraud_signal` / `rate_zone = criminal_level`; lỗi dùng cam; màu con số lãi theo `rate_zone` (D6).
- [ ] Chữ trắng chỉ đặt trên `--color-primary` (D7).
- [ ] Badge, banner có icon + chữ, không chỉ màu.
- [ ] Map enum đúng bảng §7, nhãn lấy từ `vi.ts`.
- [ ] Không tự tính số, không ghép câu kết luận, không join object; màn Kết quả chỉ đọc `Report` (ADR 0003); con số định dạng qua `format.ts`.
- [ ] Không viết cứng ngưỡng (`confidence`, `cap_multiple`) hay TTL phiên.
- [ ] Đủ 4 trạng thái của màn (§10), test được qua `/dev`.
- [ ] `*View` chỉ nhận View props (§13.3), không import `types.gen.ts`, không fetch; adapter không tính số, không sinh câu.
- [ ] Quy tắc chọn giao diện nằm trong `view/rules.ts` và có unit test.
- [ ] Component mới hoặc sửa có mặt trên `/dev/ui` với mọi biến thể, PR kèm ảnh chụp; fixture UI tương ứng ở §13.4 đã có.
- [ ] Chạy đúng ở 360px và 430px, không tràn ngang; dấu "+" góc không bị cắt.
- [ ] Icon buttons có `aria-label`; focus thấy được bằng bàn phím.

---

## 15. Câu hỏi còn mở

Các mục đánh dấu 🟡 trong tài liệu đã được **áp dụng tạm** theo đề xuất dưới đây. Khi chốt, xóa dấu 🟡 ở chỗ tương ứng; khi đổi ý, sửa cả chỗ đó.

### 15.1 Cần sửa tài liệu khác (Design.md chỉ tham chiếu)

| # | Việc | Tài liệu | Liên quan | Người chốt |
|---|---|---|---|---|
| X1 | Định nghĩa đầy đủ `Report` (view model, ADR 0003): `verdict`, `verdict_reason_code`, `headline`, `disclaimer`, `glossary[]`, `branch_status`, `numbers?` (`amount_received`, `total_paid`, `term`, `legal_rate`, `rate_zone`, `cap_multiple`), `breakdown?` (`cashflows`, `cost_items`), `findings[]` (gộp `Finding` với phần chữ), `questions_for_lender[]`, `input_hash`; ghi rõ trường nào null trong ca nào | Data_Contracts §10 | §7.5, §9.3, §10.3 | Lộc (Hưng duyệt) |
| X2 | `output_guard` nhận thêm `AggregatedResult` để lấy `type`, `severity` của finding | Kien_truc §2 mục 7, Phan_cong §3.2 | ADR 0003 | Lộc |
| X3 | Object cho màn Xác nhận (`ConfirmView`): mỗi trường có `status`, `confidence`, `evidence`, `source`, `is_key`, `confirmed`; kèm `money_items`, `unaccounted`, `inconsistencies`, `lender_kind` (người dùng chọn và hệ thống nhận ra) và số **N mục còn phải xác nhận** | Data_Contracts §4 / §6 | §7.3, §9.2 | Hưng (Lộc duyệt) |
| X4 | `PageSet.quality`: hai ngưỡng mờ (cảnh báo / chặn) và trả `quality` ngay sau khi upload từng trang | Data_Contracts §3 | §7.4, `1b` | Hưng |
| X5 | Danh sách mã `AppError.code` theo tiền tố; thêm `SESSION_EXPIRED`; quy ước `NETWORK_ERROR` do frontend tự sinh | Phan_cong §5.4 | §8.12a | Cả hai |
| X6 | Chủ nhóm khóa `enum.*` trong `vi.ts` | Phan_cong §4 | §11.1 | Cả hai |
| X7 | Người thêm dependency frontend (`@fontsource/*`, `lucide-react`, decimal) | `package.json` | §2 | Cả hai |
| X8 | Link mockup hoặc ảnh export | Design.md (đầu file) | toàn bộ mã `1a`–`1t` | Người có quyền truy cập mockup |

### 15.2 Quyết định thiết kế đang áp dụng tạm

| # | Câu hỏi | Đề xuất đang áp dụng | Người chốt |
|---|---|---|---|
| 1 | Nút "Xác nhận và xem kết quả" có tắt khi N > 0? Mockup `1g` vẽ nút đang bật | **Tắt**; N đếm trường then chốt (Q5) + `derived` (I3) + câu hỏi bắt buộc của khoản tiền; N do backend trả (§7.3, §9.2) | Hưng |
| 2 | Quy tắc chọn A/B ở §7.5 (`cap_multiple ≥ 2`) | Dùng tạm, chỉnh sau khi xem trên 3 case demo. Cân nhắc để backend trả cờ `numbers.show_multiple` | Lộc |
| 3 | Biến thể `caution` và màn `OUT_OF_SCOPE` chưa có mockup | Dựng theo §10.3; màu câu kết luận `--verdict-caution-ink` | Lộc |
| 4 | Badge `insufficient_basis` chưa có mockup | Theo §7.2 | Lộc |
| 5 | Nội dung "Bảng tính chi tiết" và sheet "Câu hỏi nên hỏi bên cho vay" chưa có mockup | Bảng tính: `RateBar` + bảng `breakdown.cashflows` (cột Ngày · Khoản · Số tiền) dùng style bảng Industry (tiêu đề 11px uppercase); Câu hỏi: `BottomSheet` liệt kê `Report.questions_for_lender` (backend gộp, lọc trùng) | Lộc |
| 6 | Màn nhập tay khi chọn "Tự nhập số liệu" (`1i`) | Dùng lại `ConfirmView` với mọi trường ở kiểu "Thiếu" | Hưng |
| 7 | D6: màu con số lãi theo `rate_zone` | Bảng §7.5; thêm token `--verdict-caution-hatch` | Lộc |
| 8 | D7: nền chữ trắng là `accent-700` thay vì `accent` (lệch mockup) | Token `--color-primary`. Nếu muốn giữ màu mockup thì phải tăng cỡ chữ nút lên ≥ 18,66px/700 hoặc đổi chữ sang màu tối | Cả hai |
| 9 | Nút trong banner `insufficient` theo nguyên nhân | Bảng §7.1a | Lộc |
| 10 | Bảng `AppError.code` → `ErrorState` | Bảng §8.12a | Cả hai |
| 11 | Bỏ chip "Không rõ" ở "Ai nhận khoản này?"; hỏi `payer` khi trích xuất ra `unknown` | §9.2 `MoneyItemRow` | Hưng |
| 12 | UI cho `lender_kind` ở màn Xác nhận, `UnaccountedAmount`, `inconsistencies` (chưa có mockup) | `LenderKindField`, `UnaccountedRow`, `InconsistencyNotice` ở §9.2 | Hưng |
| 13 | Trường then chốt kiểu "Bình thường" cũng phải xác nhận (Q5) | Thêm nút "Đúng" cạnh "Sửa" | Hưng |
| 14 | `RateBar` khi lãi > 125% | Icon `ChevronsRight` + nhãn "> 125%" ở cuối thang | Lộc |

---

## Lịch sử thay đổi

| Phiên bản | Ngày | Thay đổi |
|---|---|---|
| 1.0 | 27/11/2026 | Bản đầu, dựng từ mockup |
| 1.2 | 27/11/2026 | §13 viết lại để dựng UI test ngay khi contract còn là stub: ba lớp View · Adapter · Screen, View props (§13.3), fixture UI và bộ tối thiểu (§13.4), trang mẫu `/dev/ui` (§13.5), thứ tự dựng theo lịch 7 ngày (§13.6). Thêm mục "Bắt đầu dựng UI test" ở đầu file và 3 dòng checklist ở §14 |
| 1.1 | 27/11/2026 | Đối chiếu với Data_Contracts và áp dụng ADR 0003. Thêm D6 (màu lãi theo `rate_zone`), D7 (`--color-primary`). Làm tròn lãi theo Data_Contracts §0.1. ConfirmField: ca `ambiguous` không có giá trị, cách đếm N. MoneyItemRow: bỏ `payee = unknown`. Thêm `LenderKindField`, `UnaccountedRow`, `InconsistencyNotice`, bảng §7.1a, §8.12a. Đổi `ui/` → `common/`. Bỏ TTL viết cứng. Danh sách trường bỏ qua ở `/dev`. Vùng chạm ≥ 44. §15 tách thành việc ở tài liệu khác và quyết định tạm |
