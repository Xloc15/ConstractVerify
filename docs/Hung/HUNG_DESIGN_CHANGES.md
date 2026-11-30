# Thay đổi phần Hưng theo Design 2.2

- Ngày: 28/11/2026. Branch: `Change_Design` (tách từ `main` sau PR #5).
- Người thực hiện: Lộc (cùng Claude Code). **Hưng duyệt** trong PR của branch này.
- Lý do: nhóm đổi từ *web mobile-first dùng camera* sang *web app desktop, tải tệp lên* (Design.md D1, D8).
- Tài liệu gốc: `docs/Design.md` bản 2.2. Các mục nhắc tới: D1, D10, D12–D15, §0.1 (ưu tiên), §9.1–§9.2, §15.

> **Cần làm ngay sau khi PR này merge:** nếu đang có branch dở dùng `ScanScreen`, `components/scan/` hay `vi.scan.*`, hãy rebase lên `main` và đổi tên theo §2 bên dưới.

---

## 1. Quyết định ảnh hưởng tới phần Hưng (cần Hưng xác nhận)

Các mục dưới đây đã ghi "chốt" trong Design.md §15.2 theo đề xuất của Lộc. Hưng không đồng ý mục nào thì ghi vào PR để sửa lại.

| # | Quyết định | Ảnh hưởng |
|---|---|---|
| D1 | Chỉ **tải tệp lên** (chọn tệp, kéo thả; dán Ctrl+V là P2). Không dùng camera | Đã bỏ `<input capture="environment">` |
| D10 | Đổi tên `ScanScreen` → `UploadScreen`, `scan/` → `upload/`, `/scan` → `/upload`, `scan.*` → `upload.*` | Đã đổi trong code (§2) |
| D13 | **Không nhận `.docx`** trong MVP; báo người dùng lưu thành PDF | Frontend đã chặn. `ingest` không cần đổi |
| D14 | Ưu tiên P0/P1/P2 (Design.md §0.1) | Phần Hưng đều là **P0**: Tải lên, Xác nhận, `DocumentViewer` |
| X16 | `DocumentViewer` (xem ảnh trang gốc, tô vùng) giao **Hưng** | Lộc dùng lại ở tab "Xem trên hợp đồng" của màn Kết quả |
| X7 | Hưng là người thêm dependency frontend | **Đã thêm sẵn** trong PR này (§3) |
| §15.2 #8 | Bên cho vay **không chọn sẵn**; bắt buộc chọn (kể cả "Tôi chưa rõ") | Đã làm (§2.3) |
| §15.2 #1, #5, #6 | Nút Xác nhận tắt khi N > 0; bỏ "Không rõ" ở "Ai nhận khoản này?"; trường then chốt kiểu Bình thường cũng phải bấm "Đúng" | Chưa làm, thuộc bước dựng lại màn Xác nhận |
| X5 | Mã lỗi giữ nguyên như code `ingest` (`INGEST_INVALID_FILE`, `INGEST_TOO_LARGE`, `INGEST_TOO_MANY_PAGES`, `INGEST_BLURRY`, `INGEST_ORDER_INVALID`); `INGEST_POSSIBLE_GLARE` là **cảnh báo**, không phải lỗi | Không cần sửa backend |

---

## 2. Thay đổi trong code phần Hưng

**Backend của Hưng (`ingest`, `extraction`, `classify`, `confirm`, các route `pages`/`extraction`/`confirm`): không sửa gì.**

### 2.1 Đổi tên (dùng `git mv`, giữ lịch sử)

| Cũ | Mới |
|---|---|
| `frontend/src/screens/ScanScreen.tsx` | `frontend/src/screens/UploadScreen.tsx` |
| `frontend/src/components/scan/` (`LenderKindSelect.tsx`, `PageList.tsx`, `.gitkeep`) | `frontend/src/components/upload/` |
| `frontend/tests/scan-confirm.spec.tsx` | `frontend/tests/upload-confirm.spec.tsx` |
| Route `/scan` | `/upload`. `/scan` vẫn còn, chỉ chuyển hướng sang `/upload` |

### 2.2 `UploadScreen.tsx` (viết lại từ `ScanScreen.tsx`)

Logic gọi API giữ nguyên: `scan(files, lender, signal, onPages)` trong `api/intake.ts`. Phần thay đổi:
- Bỏ ô "Chụp ảnh" (`capture="environment"`). Chỉ còn **một** `<input type="file" multiple>` với `accept` lấy từ `api/config.ts`.
- **Kéo thả**: thả tệp vào khung màn hình là thêm tệp (`onDragOver` / `onDrop`); có chữ "Thả tệp để tải lên" khi đang kéo.
- **Kiểm tra tệp** trước khi thêm (`checkFile` trong `api/config.ts`):
  - `.docx`, `.doc`, `.odt`, `.rtf` → không thêm, báo `vi.upload.wordNotSupported`;
  - định dạng khác ngoài JPG/PNG/HEIC/PDF → không thêm, báo `vi.upload.invalidType`;
  - tệp hợp lệ trong cùng lượt vẫn được thêm.
- **Giới hạn** số tệp, dung lượng lấy từ `GET /api/config` (`max_pages`, `max_upload_mb`); lỗi API thì dùng mặc định 5 / 10 MB. Trước đây viết cứng `5` và `10 * 1024 * 1024`.
- **Bên cho vay** mặc định `null` (trước là `"unknown"`).
- **Nút "Phân tích hợp đồng"** tắt kèm dòng lý do (`aria-describedby`), xét theo thứ tự: chưa có tệp → chưa chọn bên cho vay → chưa đồng ý gửi tệp.
- Giao diện **vẫn là bản cũ** (`IntakeLayout` + `intake.css`, thêm class `.dropzone`). Dựng lại theo token là bước §13.6 #3 của Design.md.

### 2.3 Component

- `upload/LenderKindSelect.tsx`: prop `value` đổi thành `LenderKind | null`. Khi `null` thì hiện dòng chọn "Chọn bên cho vay…" (bị tắt); `<select required>`. `ConfirmScreen` vẫn truyền `LenderKind` như cũ, không phải sửa gì.
- `upload/PageList.tsx`: chỉ đổi `vi.scan.*` → `vi.upload.*`.
- `common/IntakeLayout.tsx` (dùng chung): logo trỏ về `/` (Trang chủ); nhãn bước lấy từ `vi.common.steps` ("Tải lên · Kiểm tra số liệu · Kết quả"); disclaimer lấy từ `vi.common.disclaimer`; bỏ dòng phụ đề dưới logo.

### 2.4 `ConfirmScreen.tsx`

Chỉ sửa tham chiếu, không đổi logic:
- import `components/scan/LenderKindSelect` → `components/upload/LenderKindSelect`;
- `vi.scan.failed` → `vi.upload.failed`, `vi.scan.glare` → `vi.upload.glare`;
- link quay lại `/scan` → `/upload`.

### 2.5 `i18n/vi.ts`: nhóm `scan.*` → `upload.*`

| Khóa cũ (`scan.*`) | Bây giờ |
|---|---|
| `title`, `subtitle`, `steps` | Bỏ. Nhãn bước chuyển sang `common.steps`, `common.stepsLabel` |
| `disclaimer` | Chuyển sang `common.disclaimer` |
| `camera` | **Bỏ** (không còn camera) |
| `heading` | `upload.heading` = "Kiểm tra hợp đồng mới" |
| `help` | `upload.help(pages, mb)`: thành **hàm**, không còn chữ "chụp/đặt giấy phẳng" |
| `limits` | `upload.limits(pages, mb)`: thành **hàm** |
| `start` | `upload.start` = "Phân tích hợp đồng" (trước: "Đọc hợp đồng") |
| `lenders` | Nhãn ngắn theo Design §7.6: Cá nhân · Tiệm cầm đồ · App vay · Ngân hàng / Công ty tài chính · Tôi chưa rõ |
| `glare`, `choose`, `lender`, `up`, `down`, `remove`, `consent`, `reading`, `cancel`, `failed`, `sessionNotice` | Giữ tên khóa, đổi nhóm sang `upload.*`; `consent` đổi "ảnh" → "tệp"; `choose` = "Chọn tệp từ máy" |
| *(mới)* | `eyebrow`, `drop`, `dropActive`, `chooseLender`, `wordNotSupported(names)`, `invalidType(names)`, `needFile`, `needLender`, `needConsent` |

Nhóm `confirm.*` chỉ đổi 2 câu: `back` = "Quay lại tải lên", `noExtraction` = "…quay lại bước tải lên."

### 2.6 Test (`tests/upload-confirm.spec.tsx`)

- 2 test cũ của Scan đổi sang `UploadScreen`, `text.upload.*`, thêm bước chọn bên cho vay. Test đầu tiên kiểm thêm **dòng lý do** ở từng bước (chưa có tệp → chưa chọn bên cho vay → chưa đồng ý).
- **Thêm 3 test cho màn Tải lên:** không còn input `capture` và chỉ có 1 input tệp · từ chối `.docx` nhưng giữ tệp PNG hợp lệ · kéo thả thêm được tệp.
- 2 test mới khác thuộc phần Lộc (Trang chủ, chuyển hướng `/scan` → `/upload`) nằm cùng tệp.
- 2 test Confirm giữ nguyên, vẫn đạt.

---

## 3. Thay đổi dùng chung có liên quan

| Thay đổi | Tệp | Ghi chú cho Hưng |
|---|---|---|
| Dependency (X7): `@fontsource/be-vietnam-pro` 5.3.0, `@fontsource/source-serif-4` 5.3.1, `lucide-react` 1.83.0, ghim đúng phiên bản | `frontend/package.json`, `package-lock.json` | Chạy `npm install` sau khi pull |
| Token (Design §3) và base | `frontend/src/styles/tokens.css`, `base.css` (import trong `main.tsx`) | Dùng các biến này khi dựng lại Tải lên / Xác nhận; **không viết mã hex** trong component. `intake.css` cũ vẫn còn và đang ghi đè font/nền trên 2 màn của Hưng cho tới khi dựng lại |
| Cấu hình và kiểm tra tệp | `frontend/src/api/config.ts` (`loadLimits`, `ACCEPT`, `checkFile`) | Dùng lại cho `Dropzone` khi dựng UI mới |
| CSS Modules | `frontend/src/vite-env.d.ts` | Có thể dùng `*.module.css` |
| Vite không còn `server.host: true`; `make dev-backend` bỏ `--host 0.0.0.0` | `vite.config.ts`, `Makefile` | **Không còn mở app từ điện thoại qua LAN.** Ảnh chụp bằng điện thoại thì chép sang máy rồi tải lên |
| Trang chủ ở `/` (Lộc) | `screens/HomeScreen.tsx`, `components/home/` | Nút "Bắt đầu kiểm tra" dẫn tới `/upload` |

---

## 4. Việc còn lại của Hưng (Design.md §13.6, đều là P0)

1. **Duyệt PR này**, nhất là §1 (quyết định) và §2.5 (nhãn `lenders`).
2. **Bộ component dùng chung đợt 1** (`common/`): `AppShell`, `AppHeader`, `Stepper`, `PageHeader`, `Button`, `IconButton`, `Card`, `Badge`, `Checkbox`, `RadioCard`, `Spinner`, `ProgressBar`, `Toast`, `ErrorState`, `PrivacyNote`. Trước đó kiểm dấu tiếng Việt của Source Serif 4 ở cỡ 32–44 trên Chrome Windows (§15.2 #11).
3. **Dựng lại màn Tải lên** theo §9.1: `Dropzone`, `FileList`/`FileRow` (thứ tự, thay tệp, `QualityBadge` lấy từ `page_quality`), `CapacityMeter`, `LenderTypePicker` dạng thẻ chọn, `ConsentCheck`, `AnalysisProgress`; xong thì bỏ `IntakeLayout`/`intake.css` ở màn này.
4. **`DocumentViewer` + `SplitPane`** (§8.16–§8.17): ảnh lấy từ `IntakeSnapshot.page_urls`; MVP tô **theo trang** (`bbox = null`).
5. **Dựng lại màn Xác nhận** theo §9.2: bố cục chia đôi, sửa trực tiếp trên thẻ, các mục #1, #5, #6 ở §1; duyệt UI các phần chưa có mockup (`LenderKindField`, `UnaccountedRow`, `InconsistencyNotice`, ca `ambiguous` không có giá trị).
6. **Việc mở còn lại** (Design.md §15.1):
   - X3: object `ConfirmView`, có số N mục còn phải xác nhận do backend đếm;
   - X4: hiệu chỉnh hai ngưỡng ảnh mờ trên ảnh thật;
   - chỉnh ngưỡng `confidence` theo tập dev.

---

## 5. Kiểm tra đã chạy

| Hạng mục | Kết quả |
|---|---|
| `vitest` (frontend) | 9/9 đạt (trước: 4) |
| `tsc -b` | Sạch |
| `npm run build` | Thành công, có đủ font subset `vietnamese` |
| `pytest` (backend, môi trường ảo tạm vì máy review không có `uv`) | 163/163 đạt |
| `ruff check`, `ruff format --check` | Sạch |
| Mở trên trình duyệt | **Chưa**: màn Tải lên mới chỉ kiểm bằng test |
