# Các vấn đề về UI/UX trong sản phẩm hiện tại
- Thay đổi ở trang Homepage: bỏ "About this" đi mà quay lại kiểu thiết kế đưa hết vào 1 trang để người dùng lướt xuống thì hiện dần nội dung vì khi người dùng bắt đầu vào 1 trang chủ của 1 web, họ có xu hướng lướt xuống dưới để khám phá thông tin. Bổ sung thêm hiệu ứng xuất hiện các nội dung khi lướt dần xuống dưới và các hiệu ứng khi đưa con trỏ vào các button hay các nội dung thật bắt mắt và sinh động.

- Làm nổi bật hơn cụm các phần liên quan đến tài khoản như Lịch sử, Đăng xuất, Người dùng. Bổ sung thêm khi đưa trỏ hoặc ấn vô phần người dùng thì hiện khung nhỏ thông tin cơ bản người dùng như Tên, email,... Bổ sung thêm khi ở chế độ khách (chưa đăng nhập) thì hiện gợi ý người dùng Đăng nhập để sử dụng thêm các tính năng Coi lịch sử, sử dụng Chatbot hỏi đáp về hợp đồng,...
-> Cần sửa ở hệ thống, đổi tính năng Chatbot sang tính năng chỉ được dùng khi đã Đăng nhập

- Thay 3 ảnh ở phần Cách hoạt động ở trang Homepage sao cho đúng với nội dung: Tải lên, Kiểm tra số liệu, Nhận kết quả

- Hiện tại hệ thống đã bổ sung thêm Hợp đồng thuê nhà nhưng ở trang "1. Tải lên" vẫn có những chỗ hiển thị cho Hợp đồng vay ở cả 2 loại hợp đồng như: "HỒ SƠ VAY · KIỂM TRA TRƯỚC KHI KÝ", "TỪ VĂN BẢN ĐẾN QUYẾT ĐỊNH",...

- Vẫn có những chỗ hệ thống hiển thị thông báo ở ngôn ngữ kĩ thuật thay vì ngôn ngữ tự nhiên cho người dùng: "Một số trường AI trả về chưa hợp lệ.
Đã giữ văn bản và các trường hợp lệ. Giá trị lỗi được để trống; hãy đối chiếu ảnh và bổ sung hoặc xác nhận chưa có thông tin.

fields.late_interest · Trang 2
fields.breach_penalty · Trang 2"
"Khoản: m1 · amount_kind: fixed "

- Các nút "Trang 1", "Trang 2", "Xem nguồn trang"... ở từng ô trong Đối chiếu và xác nhận các số liệu hơi vô tác dụng, nên bỏ đi. Trong phần Kiểm tra số liệu, các ô chưa được xác nhận thì nên tô đỏ nhẹ, các ô đã xác nhận thì màu xanh lá cây. Bỏ các ô chưa được xác nhận dưới button "Xác nhận dữ liệu đi", chỉ ghi số chỗ chưa xác nhận. Bỏ phần văn bản hợp đồng đi vì đã hiển thị Hợp đồng ở phía bên trái rồi

- Sau khi bấm Xác nhận dữ liệu thì nên thêm hiệu ứng thể hiện hệ thống đang xử lý. Sau đó hiện thông báo và tự động chuyển qua trang "3. Kết quả" luôn.

- Tôi cần phần Kết quả của hợp đồng vay có Các điểm lưu ý, có xem thích, điều khoản và căn cứ chi tiết như bên Hợp đồng thuê nhà, lại còn có đường dẫn tới nguồn tài liệu trích dẫn. Tôi cảm giác bộ luật, tri thức bên Hợp đồng thuê nhà đang chi tiết và đầy đủ hơn. Cần kiểm tra và bổ sung thêm ở phía hệ thống.
Tuy nhiên tôi muốn mục "Các điểm cần lưu ý" và "Nội dung đã đọc và các điểm cần làm rõ" nổi bật để người dùng chú ý phần đó hơn khi đọc Kết quả. Cần thể hiện Explanable AI hơn.

- Ở phần giải thích thuật ngữ, có thể thêm chỗ cho người dùng điền thuật ngữ cần giải thích hoặc có nút gợi ý người dùng dùng tính năng Chatbot để giải nghĩa thêm các thuật ngữ chưa hiểu.

- Ở phần Hỏi thêm về hợp đồng, có thể thay biểu tượng chat bằng biểu tượng hoặc hình nào nhìn đậm chất Chatbot hơn, ở trong khung chat có thể thêm avatar trong đoạn chat giữa người dùng và Chatbot