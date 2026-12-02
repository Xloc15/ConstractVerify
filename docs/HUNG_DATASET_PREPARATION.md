# Phần Hưng - Chuẩn bị dữ liệu và kiểm thử 30/11/2026

## Đã thực hiện

- Chọn VN03/VN04 để tham khảo bố cục giấy vay ngắn. Giữ tài liệu công ty tài chính và nước ngoài để thử ngoài phạm vi; xem SOURCE_SELECTION.md.
- Tạo 9 ca dev tiếng Việt từ fixture tự soạn của repo: đơn giản, phí khấu trừ, góp ngày, thiếu dữ kiện, ngoài phạm vi, phí bên thứ ba, điều khoản bất lợi, khoản chưa rõ, số/chữ không khớp.
- Mỗi ca có PDF, ảnh JPEG, văn bản nguồn, JSON thô và JSON sau chuẩn hóa, bảng dữ kiện để duyệt. Không có dữ liệu cá nhân thật.
- Tạo 27 ảnh mô phỏng mờ/tối/nghiêng, kiểm tra qua ingest. 9 ảnh mờ bị chặn INGEST_BLURRY; 18 ảnh tối/nghiêng qua được. Đây là kiểm tra hành vi hiện tại, không phải hiệu chỉnh ngưỡng CV bằng nhãn thực nghiệm.
- Chạy replay trên 9 ca: 108/108 phép so sánh trường/nhóm khoản tiền khớp. Các trường null cũng được tính nên con số này chỉ thể hiện hồi quy; không công bố là độ chính xác model.
- Bàn giao ConfirmedLoanInfo trên ca đủ điều kiện, suy ra thực nhận 8.000.000đ khi khấu trừ, mở rộng 100 kỳ góp ngày; dữ kiện thiếu vẫn unresolved; ca ngoài phạm vi bị chặn; ca khoản chưa rõ yêu cầu review; số/chữ mâu thuẫn có inconsistency.
- 54 test backend phần intake và HTTP flow đạt; 19 test frontend đạt. Chưa nghiệm thu giao diện trực quan trong trình duyệt.
- API key xác thực được bằng GET /v1/models; không gọi tạo nội dung. Đã cấu hình gpt-5.4-mini trong .env, giữ fake/fixture. Model này hỗ trợ ảnh và structured outputs theo https://developers.openai.com/api/docs/models/gpt-5.4-mini . Việc được liệt kê không chứng minh có quota sử dụng.

## Chưa hoàn thành và lý do

1. **Chưa gọi Vision API thật:** người dùng yêu cầu không trả phí; ảnh Billing gần nhất là $0. Không suy ra số dư/credit miễn phí từ API key hoặc danh sách model. Cần xác nhận grant còn hiệu lực tại API Platform → Billing → Credit grants. Không chạy hàng loạt hoặc tự nạp tiền.
2. **Chưa có ảnh điện thoại/viết tay/lóa thật:** cần in mẫu rồi chụp. Ảnh biến đổi phần mềm chỉ hỗ trợ kiểm tra sơ bộ.
3. **Đáp án chưa được người thứ hai duyệt:** kế thừa fixture tác giả viết; ca mâu thuẫn dùng code chuẩn hóa làm oracle hồi quy. Không lấy output model làm gold label, không tự gắn human_reviewed=true.
4. **Chưa có tập test độc lập 20-30 hợp đồng và số đo accuracy/SLA/chi phí:** tất cả 9 ca thuộc dev do cùng họ fixture đã dùng phát triển. Cần bổ sung hợp đồng độc lập rồi đóng băng trước đánh giá cuối.

## Chạy lại offline

Giải nén toàn bộ. Đặt CONSTRACTVERIFY_REPO trỏ đến repo nếu khác đường dẫn mặc định. Dùng Python của backend chạy scripts/validate_offline.py để tái lập kiểm tra. scripts/build_dev.py tái tạo bộ dev và ảnh từ fixture nên chỉ chạy khi chủ động muốn tái tạo, không dùng sau khi sửa nhãn thủ công.

Để thử UI: dùng từng JPEG/PDF một trang trong dev/, chọn bên cho vay theo case.json. Chế độ fixture hiện nhận ảnh theo hash của fixture cũ; ảnh dev mới không tự được nhận diện. Dùng harness replay để thử ảnh dev offline; UI với ảnh mới cần real mode/API hoặc cơ chế replay được Lộc tích hợp. Không có tuyên bố đã chạy OCR qua UI bằng ảnh dev.

## Bước tiếp theo

Người dùng kiểm tra Credit grants và xem preview.jpg/facts_for_review.json. Khi xác nhận có credit miễn phí, chạy một ca rõ qua model thật, lưu model/prompt/latency/token usage, đối chiếu trường và lỗi; sau đó mới mở rộng. Tiếp tục theo evaluation/PHOTO_TEST_PROTOCOL.md. Phân tích lãi, kho luật và ReportScreen vẫn theo phân công của Lộc.
