# Báo cáo nâng cấp UI — CVfy, About this và animation

- Ngày: 02/12/2026.
- Branch: `hung/integrate-main-intake`.
- Mốc trước đợt này: `8391ffb`.
- Báo cáo riêng cho đợt giao diện; bổ sung cho các báo cáo xác nhận/trích xuất trước đó.

## Tóm tắt chức năng đã thêm

1. **Nhận diện CVfy:** logo dùng chung ở đầu trang và biểu tượng tab trình duyệt.
2. **Trang chủ trắng xám:** nền xám nhẹ, thẻ trắng, điểm nhấn nâu; ảnh bắt tay bên hợp đồng cạnh phần giới thiệu, bố cục thích ứng desktop/mobile.
3. **About this:** bấm logo trang chủ hoặc nút About this ▾ để xem phạm vi kiểm tra và thông tin dữ liệu. Có ảnh cho luồng trình duyệt → máy chủ → AI, đóng bằng nút, Escape hoặc nền ngoài.
4. **Cách hoạt động có chuyển ảnh:** minh họa ba bước, tự chuyển mỗi 4,5 giây; chọn bước thủ công, tạm dừng/tiếp tục; ngưng khi hover/focus, ra ngoài vùng nhìn hoặc tab ẩn; tôn trọng chế độ giảm chuyển động.
5. **Lời nhắc khi thao tác:** “Đọc rõ trước khi ký” xuất hiện khi bắt đầu điền/chọn, có nút đóng và tự ẩn sau 7 giây, không chiếm focus.
6. **Nhãn khoản tiền dễ hiểu:** hiển thị Khoản 1, Khoản 2… ở tiêu đề, thông báo tương ứng và nút chuyển mục; vẫn lưu đúng ID nội bộ và quyết định của người dùng.

## Nội dung và lý do thay đổi

| Khu vực | Cách khắc phục / cải tiến | Mục đích |
|---|---|---|
| Header và tab | Thêm BrandLogo dùng chung và favicon từ logo được cung cấp | Nhận diện thống nhất |
| Hero | Thêm ảnh hợp đồng, bố cục hai cột rồi xếp dọc ở màn nhỏ | Giảm khoảng trống, thể hiện chủ đề |
| Màu nền | Đồng bộ token trong Design.md và tokens.css | Áp dụng trắng xám nhất quán |
| Nội dung giới thiệu | Chuyển FeatureGrid và PrivacyBand vào hộp About this; bỏ ba ô ví dụ và ba liên kết cũ | Trang chủ gọn hơn, nội dung vẫn truy cập được |
| Luồng dữ liệu | Thêm browser.jpg, logocvfy.jpg, robot.jpg | Minh họa ba bên tham gia xử lý |
| Cách hoạt động | Khung ảnh cố định, chuyển mờ/trượt nhẹ, đánh dấu bước đang xem | Sinh động nhưng không xô lệch bố cục |
| Cuối trang chủ | Bỏ khối CTA lặp, giảm khoảng trống trước footer | Tránh lặp nội dung |
| Upload | Bỏ dòng chú thích phiên theo yêu cầu; chuyển khẩu hiệu thành thông báo khi thao tác | Giảm thông tin thường trực |
| Xác nhận | Dùng số thứ tự hiển thị thay u1/u2; kiểm thử chuyển mục và payload gốc | Dễ hiểu, không làm sai liên kết khoản tiền |

## File chính

- Mới: `frontend/src/components/common/BrandLogo.tsx`, `brand-logo.css`, `frontend/src/components/confirm/amountLabels.ts`.
- Tài nguyên mới: `frontend/public/brand/{logocvfy.jpg,favicon.svg}`, `frontend/public/images/{contract-handshake.jpg,browser.jpg,robot.jpg}`.
- Sửa: `frontend/index.html`, các component `AppShell`, `SiteHeader`, `HomeHero`, `HowItWorks`, `FeatureGrid`, `PrivacyBand` và CSS liên quan.
- Sửa: các screen `HomeScreen`, `UploadScreen`, `ConfirmScreen`, `frontend/src/styles/tokens.css`.
- Kiểm thử: `frontend/tests/upload-confirm.spec.tsx`.
- Tài liệu: `docs/Design.md`, `docs/Hung/NHAT_KY_SUA_DOI.md`, báo cáo này.
- Khối FinalCta được gỡ khỏi HomeScreen; file component vẫn được giữ trong source.

Ảnh dùng nguyên file người dùng cung cấp trong Downloads. Tên thực tế là `chen.jpg`, `brw.jpg`, `rb.jpg`, `logocvfy.jpg`. Favicon nhúng ảnh gốc và giới hạn vùng hiển thị vào biểu tượng tay ký.

## Kiểm chứng đã thực hiện

- `npm.cmd run build`: thành công sau thay đổi cuối cùng.
- Frontend suite: 55/55 tests đạt trong đợt nâng cấp. Sau bổ sung kiểm tra nhãn và chuyển mục, chạy lại `tests/upload-confirm.spec.tsx`: 21/21 tests đạt.
- Kiểm thử xác nhận kiểm tra được: nhãn Khoản 1/Khoản 2, nút chuyển đúng mục, và request vẫn gửi ID u1/u2 cùng quyết định gốc.
- Edge headless: kiểm tra trang chủ/ảnh ở 1440, 1024, 768, 390 và 320px qua các lượt; About this và animation được kiểm tra tại 1440, 390, 320px. Không ghi nhận tràn ngang hoặc lỗi JavaScript trong các lượt này.
- About this: mở/đóng, Escape, trả focus, tải đủ ba ảnh. Lời nhắc: hiện một lần, tự ẩn, không đổi lựa chọn.
- Animation: tự chuyển, tạm dừng/tiếp tục, chọn bước, ngưng khi hover, giảm chuyển động và bố cục mobile.
- `git diff --check`: không phát hiện lỗi whitespace.

## Phạm vi và giới hạn

Đợt này thay đổi giao diện và cách trình bày. Không sửa backend, công thức tính lãi, luật pháp lý, provider API hay schema lưu dữ liệu. Luồng tải lên → đọc → xác nhận → báo cáo được giữ nguyên.

Kiểm thử UI dùng dữ liệu/API mô phỏng, không gọi dịch vụ AI và không tiêu quota key. Kết quả trên không phải cam kết mọi hợp đồng hoặc mọi trình duyệt đều không có lỗi. Các file kết quả kiểm thử cũ trong `evaluation/results` không thuộc đợt giao diện này.

## Kiểm tra nhanh sau khi cập nhật

1. Mở frontend và nhấn Ctrl + F5 để tải CSS/favicon mới.
2. Bấm logo hoặc About this; thử Escape để đóng.
3. Cuộn tới Cách hoạt động: quan sát ảnh chuyển, chọn bước rồi tạm dừng/tiếp tục.
4. Tới tải hợp đồng, chọn thông tin để xem lời nhắc.
5. Với phiên có khoản chưa rõ, kiểm tra nhãn Khoản 1/Khoản 2 và nút chuyển đúng mục; hoàn tất lựa chọn trước khi xác nhận.
