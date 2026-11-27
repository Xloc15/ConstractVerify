# ADR 0001 — Bàn giao intake và cách xác nhận

Trạng thái: triển khai đề xuất, chờ Lộc review các shared contract. Ngày 27/11/2026.

1. Giữ nguyên 4 chữ ký service.run và ranh giới import; không cài pipeline thay Lộc.
2. R-REQUIRED-FIELDS thuộc chính sách sản phẩm. Tách thành product_rules.yaml; thiếu
   field không tự tạo finding vi phạm, không bắt mọi field phải có mới xác nhận.
3. Thiếu giá trị tạo unresolved; giá trị đã cung cấp nhưng vi phạm I1/I4/I5 bị từ chối.
4. Dùng phản hồi CONFIRM_DERIVED_REQUIRED để xem trước; không thêm cửa gọi nội bộ
   ngoài service.py. Pipeline không lưu khi nhận lỗi xác nhận.
5. Bổ sung timing/frequency vào MoneyItemDecision để người dùng xác nhận đủ dữ kiện.
   Thêm acknowledged_warnings và reason cho các quyết định cần giải thích.
6. Các additions schema có giá trị mặc định ở nơi phù hợp; module confirm vẫn đòi
   các dữ kiện thực sự cần xác nhận. Schema đang là bản 1.0 khởi tạo, chưa migration
   dữ liệu production. Nếu đã có consumer bên ngoài cần version mới khi tích hợp.
7. API port do Hưng mô tả, Lộc cài composition root; chưa có port trả503 rõ ràng.
8. Lịch tháng neo vào ngày gốc, không lặp phép cộng trên ngày đã bị rút về cuối tháng.
   Phí định kỳ được xem trước và xác nhận; lịch phí không biểu diễn được thì cần
   mở rộng schema trước khi hỗ trợ, không đoán âm thầm.
9. Không dùng kết quả replay để báo cáo accuracy Vision. Tách nghiệm thu code,
   tích hợp và thực nghiệm model thành ba kết quả riêng.

Chi tiết giao diện và mốc nghiệm thu: ../HUNG_HANDOFF.md.
