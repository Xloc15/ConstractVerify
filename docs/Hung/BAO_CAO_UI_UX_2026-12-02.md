# Báo cáo UI/UX — 02/12/2026

## Phạm vi và căn cứ

Thực hiện yêu cầu giao diện tải lên hai cột theo ảnh 1, kết quả dạng các ô chủ đề theo ảnh 2, tông nâu–trắng ngà–đen. Đối chiếu `docs/Loc/Problem.md`, `docs/Design.md`, Rule, Phân công và luồng Scan → trích xuất → xác nhận → tính toán/đối chiếu → báo cáo.

Phần khung và ReportScreen được sửa theo yêu cầu trực tiếp của người dùng trong đợt này; bàn giao Lộc review. Không sửa backend, schema, knowledge/rules, prompt, provider, công thức, `.env` hoặc khóa API. Không tạo điểm rủi ro hay suy diễn thêm kết luận từ giao diện.

## Lỗi/vấn đề và cách khắc phục

| Vấn đề quan sát từ source | Nguyên nhân | Cách sửa tổng quát |
|---|---|---|
| Tải lên kéo dài, nhiều khoảng trống | Toàn bộ nội dung cùng một cột; input tệp gốc chiếm nhiều chỗ | Hai cột tài liệu/thiết lập và hướng dẫn; dropzone nhỏ lại sau khi chọn; danh sách tệp cuộn, giữ thay/bỏ/sắp thứ tự |
| Báo cáo khó đọc nhanh | Kết luận, số liệu, điều khoản đều là panel dọc | Ô kết luận + phạm vi, thẻ số liệu, lưới phát hiện/điều khoản, dòng tiền cạnh câu hỏi/thuật ngữ |
| Lỗi hệ thống màu đỏ | CSS `.error` ghi đè màu caution bằng high-risk | Trả về cam, giữ màu đỏ cho rủi ro cao theo enum; màu lãi gắn rate_zone |
| Không rõ hệ thống đang làm gì | Mọi bước dùng cùng nhãn “Đang đọc”; không có thời gian đã chờ | AnalysisProgress lấy callback prepared/uploaded; đồng hồ đã chờ; thông báo khi chờ lâu; không tạo % hoặc ETA |
| Tên trường kỹ thuật trong lỗi | In nguyên message/path | Helper tiếng Việt dùng chung; giữ mã chẩn đoán, không dùng LLM viết lỗi |
| Không biết mục nào cần xử lý | Nút bị khóa nhưng chưa có chỉ dẫn đầy đủ | Lý do khóa nút + nút cuộn/focus tới trường, khoản thu hoặc số tiền chưa giải thích; không tự xác nhận |
| “Đã nằm trong một trường” khó hiểu | Nhãn dựa trên thuật ngữ schema | Đổi thành “Thuộc một số liệu ở trên”, thêm hướng dẫn phí bằng 0, giữ lựa chọn và validator backend |
| Thử lại sau lỗi xác nhận có thể mất lựa chọn chưa lưu | Nút gọi tải lại snapshot và khởi tạo edits | Nếu dữ liệu đã tải, chỉ yêu cầu kiểm tra lại edits hiện tại; không tải lại phiên, không gửi xác nhận tự động |
| Khối ghi chú trống khi tất cả bằng chứng không hợp lệ | Container vẫn render dù danh sách hợp lệ rỗng | Ẩn container rỗng, giữ lọc bằng chứng hiện có |
| Cảnh báo bản sửa chưa lưu bị lặp trong lần sửa UI này | Thêm lý do nút nhưng còn thông báo cũ | Gộp thành một thông báo có `role=status`, test hồi quy đã qua |

## File thêm/sửa

| File/nhóm | Nội dung và chức năng |
|---|---|
| `src/screens/UploadScreen.tsx` | Workspace hai cột, giai đoạn thật, phản hồi lỗi giữ tệp, gom chất lượng trang vào mục mở rộng |
| `src/components/upload/AnalysisProgress.tsx` (thêm) | Thành phần tiến trình độc lập, dọn timer khi unmount |
| `src/components/upload/PageList.tsx` | Danh sách gọn, thay tệp vẫn sử dụng input bàn phím được |
| `src/screens/ConfirmScreen.tsx` | Lý do khóa nút, liên kết pending, nhãn dễ hiểu, thử lại giữ edits |
| `src/i18n/errors.ts` (thêm), `src/i18n/vi.ts` | Chuyển tên trường sang tiếng Việt và các nhãn xác nhận |
| `src/screens/ReportScreen.tsx` | Nhóm dashboard; giữ kiểm tra hash/version, retry, quote/citation, xóa phiên có xác nhận |
| `src/components/common/ReportObservations.tsx` | Lưới ghi chú, giữ nhóm thiếu thông tin theo chủ thể; không render nhóm không có bằng chứng hợp lệ |
| `src/components/common/AppShell.tsx` | Header, skip-link, vùng main có thể focus |
| `src/components/common/workspace-refresh.css` (thêm), `intake-workspace.css`, `src/styles/tokens.css` | Theme, layout responsive, focus, sticky desktop, màu semantic |
| `frontend/tests/workspace-refresh.spec.tsx` (thêm), `upload-confirm.spec.tsx` | Regression cho tiến độ, timer, lỗi, focus, giữ tệp và giữ edits |
| `frontend/tests/browser/workspace-check.cjs` (thêm) | Harness Edge headless, chặn API thật, ảnh chụp và kiểm tra overflow |
| `docs/Design.md`, README, nhật ký và báo cáo này | Ghi nhận quyết định màu/layout, phạm vi và kết quả kiểm thử |

Các đường dẫn `src/` thuộc `frontend/`. Không xóa file nghiệp vụ.

## Kiểm chứng

- `npm.cmd test`: **49/49 tests đạt**, 8 suite. Có warning cũ về future flags React Router, không có test thất bại.
- `npm.cmd run build`: TypeScript và Vite production build đạt.
- Edge headless: upload/report tại **1440, 1024, 768, 390 px**; confirm tại 1440/390 px; không phát hiện tràn ngang hoặc pageerror trong các ca này.
- Ca trình duyệt: màn rỗng; 10 tệp; chờ extraction; lỗi extraction vẫn giữ 10 tệp; báo cáo có số liệu/bằng chứng; mở trích dẫn; thiếu số liệu/timeout; lỗi report; focus trường chưa xác nhận.
- Đã xem ảnh chụp desktop/mobile, sửa khoảng trống bên cột phụ và vùng chọn tệp sau khi có tài liệu.
- Regression cũ vẫn bao phủ: không tự retry pháp lý, không hiện báo cáo sai hash, ngoài phạm vi không bịa số, xóa phiên cần xác nhận, giữ XAI và bản sửa chưa lưu.
- Không chạy API thật, không dùng khóa, không tiêu thụ token. Không thay backend nên không chạy lại bộ backend trong đợt UI này.

Đây là bằng chứng cho các ca đã kiểm tra, không bảo đảm mọi ảnh hợp đồng hoặc dịch vụ AI bên ngoài luôn thành công.

## Chạy và kiểm thử lại

Giữ cách chạy backend đang dùng. Frontend (terminal riêng):

```powershell
cd C:\Users\hungd\projects\ConstractLegal\frontend
npm.cmd run dev
```

Mở địa chỉ Vite in ra, vào `/upload`. Chọn cùng bộ hợp đồng đã test để so sánh. Xác nhận số liệu rồi mở báo cáo; kiểm tra nguồn trích và các mục mở rộng. Nếu dev server đang chạy, tải lại trang để nhận UI mới.

Test offline:

```powershell
cd C:\Users\hungd\projects\ConstractLegal\frontend
npm.cmd test
npm.cmd run build
```

Harness ảnh chụp (Windows có Edge; dùng fixture, không phải test AI end-to-end):

Terminal 1:

```powershell
cd C:\Users\hungd\projects\ConstractLegal\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5175 --strictPort
```

Terminal 2:

```powershell
cd C:\Users\hungd\projects\ConstractLegal
npm.cmd install --prefix "$env:TEMP\cv-ui-browser" playwright --no-save --ignore-scripts --no-audit --no-fund
node frontend/tests/browser/workspace-check.cjs
```

Ảnh và `checks.json` ở `$env:TEMP\cv-ui-review`; có thể đặt `UI_TEST_OUTPUT` và `UI_TEST_BASE_URL`. Playwright chỉ cài trong TEMP, không thêm dependency production. Kết thúc thì Ctrl+C terminal Vite kiểm thử.

## Giới hạn và công việc còn riêng

- Tiến trình chỉ biết chuẩn bị/tải/đợi kết quả trích xuất; API chưa cung cấp tiến độ từng trang/module. Đồng hồ không đo thời gian nội bộ backend và không chứng minh provider đang hoạt động.
- Chưa đo latency/token thật của Fosta/Gemini/Groq và chưa tối ưu số request AI trong đợt UI. Timeout/quota/503 không thể được loại bỏ bằng CSS hay thay nhãn lỗi.
- Chatbot, tài khoản, lịch sử lâu dài, hợp đồng thuê/bất động sản trong Problem.md vẫn là thay đổi kiến trúc riêng, không được đưa vào giao diện bằng nút giả.
- Nội dung kết luận pháp lý và ghi chú xuất phát từ Report; giao diện không sửa kết luận hoặc nâng `verified`.
- Thay đổi hiện ở working tree; chưa commit/push trong đợt này. Các JSON evaluation cũ giữ nguyên.
