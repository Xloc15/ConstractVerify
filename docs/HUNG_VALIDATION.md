# Kiểm tra phần Hưng — 27/11/2026

Đợt cài đặt này giữ nguyên phần pipeline/storage/loader và module phân tích của Lộc.

| Kiểm tra | Kết quả / ý nghĩa |
|---|---|
| Backend pytest | 61 test qua: contract, tiền, evidence, coverage, PII, ingest ảnh/PDF/HEIC/EXIF, phân loại, xác nhận, provider giả lập, route adapter |
| Ruff | Kiểm tra và định dạng theo cấu hình repo |
| Import-linter | 5 ràng buộc phụ thuộc được giữ |
| TypeScript + Vite | Build frontend |
| Vitest | 4 test Scan/Confirm: đồng ý gửi ảnh, pipeline thiếu, sửa dữ liệu, xác nhận giá trị suy ra |
| Replay | 5 hợp đồng giả chạy ingest + hậu xử lý, so khớp dữ liệu soạn sẵn; không phải accuracy OCR |
| API thật | Chưa chạy: môi trường chưa có key Vision |
| Ảnh camera/LAN | Chưa nghiệm thu trên thiết bị thật |
| Toàn bộ 4 tính năng | Chờ phần Lộc và kiểm thử tích hợp; không được coi là đã hoàn thành |

Các ảnh fixture được sinh bằng code, không có dữ liệu cá nhân thật. Kết quả replay
chi tiết: `evaluation/results/extraction.json`. Không dùng kết quả này để tuyên bố
đạt ngưỡng extraction ≥90% trên hợp đồng thực hoặc đạt SLA 30 giây với API thật.

Phần kiểm tra shared contracts và interface cần Lộc review trước merge.
