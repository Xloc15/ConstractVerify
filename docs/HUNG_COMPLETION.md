# Phần Hưng — đợt hoàn thiện 30/11/2026

## Phạm vi thay đổi

- UI Upload/Confirm dùng token thiết kế, bỏ import CSS intake cũ. Thêm dung lượng,
  thay tệp, tiến trình theo sự kiện thực; giữ kiểm tra loại tệp và giới hạn ở hai phía.
- DocumentViewer dùng chung nhận URL ảnh, trang và highlight; chuyển trang, zoom,
  tô theo trang, liên kết hai chiều với các mục xác nhận. SplitPane xuống một cột
  khi hẹp, cho mở/đóng bản gốc. Không suy đoán tọa độ chữ.
- POST `/api/sessions/{id}/confirm/review` trả ConfirmView: trạng thái nguồn,
  confidence, trang, câu gốc, danh sách pending và pending_count do backend tính.
- ConfirmEdits thêm confirmed_fields và review_required (mặc định false để giữ
  tương thích fixture/offline). HTTP confirm luôn ép review_required=true kể cả
  client gửi false. Trường then chốt và dữ kiện mỗi khoản tiền cần xác nhận rõ.
- Xác nhận rằng dữ liệu không có vẫn được chuyển thành unresolved/❓, không bịa giá trị.
  Giá trị suy ra tiếp tục có bước duyệt riêng; preview chạy cùng logic confirm,
  không ghi phiên hoặc tạo báo cáo.
- UI xóa xác nhận cũ khi sửa dữ liệu; phản hồi preview cũ bị bỏ qua. Mất kết nối
  preview thì không bật nút gửi. Confidence tạm 0,8 chỉ dùng hiển thị.

## Điểm dùng chung cần Lộc review

Shared contract và type frontend được sinh lại; pipeline chỉ thêm method review
đọc trong khóa phiên, gọi module confirm qua service.run(preview=True). Không đổi
luồng report/rule engine. Chữ ký bổ sung keyword preview mặc định false.
Năm trường cần duyệt: gốc, thực nhận, ngày nhận, lãi, lịch trả. Khai báo thiếu được
duyệt riêng; khoản tiền chưa giải thích phải có quyết định hợp lệ.

## Chưa nghiệm thu và lý do

| Mục | Lý do / bước tiếp theo |
|---|---|
| API Vision thật, độ đúng ≥90%, SLA 30 giây | Chưa dùng API key/model và ảnh chụp có đáp án trong đợt này. Chạy evaluation/run_extraction.py ở real sau khi cấu hình, không gửi khóa qua chat |
| Bộ 20–30 hợp đồng chụp, dev/test độc lập | Repo chỉ có fixture tổng hợp; cần in/chụp mẫu có thông tin giả, viết đáp án và tách tập trước khi chỉnh prompt |
| Hiệu chỉnh ngưỡng mờ/lóa/confidence | Cần nhãn ảnh thật; giá trị hiện tại vẫn thử nghiệm, không coi là đã hiệu chỉnh |
| Nghiệm thu trình duyệt, responsive và dấu tiếng Việt | Build/test tự động không thay thế kiểm tra trực quan trên Chrome Windows; công cụ browser phiên trước bị chặn |
| Nén ảnh phía trình duyệt trước upload | Đã triển khai JPEG/PNG ở real: cạnh dài tối đa 2.000px khi nén có lợi, JPEG 0,9, xử lý orientation, nền trắng cho alpha, giải phóng bitmap; fallback ảnh gốc nếu không hỗ trợ/lỗi/nén tăng dung lượng. Fixture và PDF/HEIC giữ nguyên. Chất lượng OCR sau nén vẫn cần bộ ảnh thực để đo |
| UI tương tác theo Design 2.2 | Đã bổ sung AppShell/Stepper, thẻ chọn bên cho vay, DraftEditor cho lãi/phạt/kỳ hạn/trả trước/lịch trả/khoản thu, Lưu/Hủy và Enter/Escape. Bản sửa chưa lưu chặn xác nhận cuối. Cần kiểm tra trực quan trên trình duyệt để nghiệm thu khoảng cách/font/responsive |
| Xem báo cáo trên UI | ReportScreen do Lộc phụ trách, hiện là stub. Backend phân tích đã có, đây không phải chức năng Hưng có thể nghiệm thu thay |

Không tự bật verified pháp lý. Kho luật, sửa lỗi storage/cache và ReportScreen thuộc Lộc.

Quy trình chuẩn bị bộ ảnh và nghiệm thu: evaluation/PHOTO_TEST_PROTOCOL.md.

## Kiểm tra đợt này

- Backend: 167 test đạt, gồm test HTTP không thể gửi review_required=false để
  bỏ qua bước duyệt và preview không ghi phiên. Có hai cảnh báo serializer từ
  fixture thử nghiệm gán chuỗi thay enum; test vẫn đạt.
- Frontend: 11 test đạt; TypeScript + Vite build đạt.
- Ruff check và format check toàn backend đạt; 5 import contracts giữ nguyên.
- git diff --check đạt. Chưa commit/push nhánh hung/complete-intake-ui.

Các mô tả "chờ pipeline của Lộc" trong HUNG_HANDOFF/HUNG_VALIDATION là lịch sử
đợt 27/11. Pipeline đã được merge; giới hạn hiện tại là ReportScreen và nghiệm
thu Vision/ảnh chụp, không phải thiếu pipeline.

## Hoàn thiện phần 3 và 4

- Nén chỉ bắt đầu sau khi người dùng đồng ý và bấm Phân tích. Đọc extraction_mode
  từ /api/config; nếu cấu hình lỗi thì giữ ảnh gốc, backend vẫn chuẩn hóa. Mỗi lần
  chỉ giải mã một ảnh để giới hạn bộ nhớ. Dừng chờ sẽ chặn việc upload tiếp theo.
- Giới hạn 5 tệp/10 MiB hiện vẫn áp trên tệp người dùng chọn trước nén; không hứa
  nhận bộ ảnh lớn hơn giới hạn bằng cách nén. PDF/HEIC giữ backend xử lý.
- UI đã có các component dùng lại và bản sửa cục bộ, giữ nguyên số liệu đã xác
  nhận khi Hủy; Lưu mới thay đổi payload và hủy xác nhận cũ. Người dùng phải hoàn
  tất bản sửa trước khi xác nhận cuối. Lọc mục đã xác nhận hỗ trợ nhóm chính.
- Không cần thêm ReportScreen của Lộc để chạy/test các tương tác này. Phần báo
  cáo vẫn do Lộc phụ trách. Backend/schema không đổi trong đợt phần 3–4 này.
- Chưa nghiệm thu độ chính xác Vision, SLA, ngưỡng mờ/lóa hoặc chất lượng đọc
  ảnh sau nén vì người dùng sẽ bổ sung API và dữ liệu sau.

Kiem tra cuoi phan 3-4: 19 test frontend dat; TypeScript/Vite build dat; git diff --check dat. Test FormData xac nhan real gui byte da nen va fixture giu nguyen byte. Chua nghiem thu truc quan trinh duyet hoac OCR tren anh chup.
