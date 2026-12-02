# FIX-008 — Sửa lỗi từ kiểm toán độc lập

Ngày 01/12/2026. Branch `hung/integrate-main-intake`. Chưa commit/push/merge. Thay đổi này được người dùng cho phép sau giai đoạn kiểm toán chỉ đọc. Không coi toàn bộ diff Git hiện tại là thay đổi của FIX-008 vì repo đã có nhiều thay đổi từ trước.

## Nội dung, lý do và cách sửa

| Phát hiện | Thay đổi và lý do | Mức hoàn thành |
|---|---|---|
| F01 | Compact mapping từ chối số gốc/thực nhận trái các số tiền literal trong quote, và rate không khớp phần trăm literal. Đường OCR hiện có tiếp tục repair/recovery thành dữ liệu cần người dùng duyệt. Không thay số sai bằng số đoán. | Chặn phản ví dụ đã tái hiện; chưa chứng minh entailment mọi câu, lịch/fees, nhánh lựa chọn hoặc schema legacy. Human confirmation vẫn bắt buộc. |
| F02 | Đổi ngày giải ngân với lịch `derived` yêu cầu gửi và xác nhận lại repayment. Không thể tái tạo chính xác rule do người dùng sửa chỉ từ lịch ngày đã lưu; vì vậy chặn rõ thay vì giữ lịch cũ. Lịch ghi ngày cụ thể không bị yêu cầu đổi theo ngày giải ngân. | Đã sửa ca tái hiện; chưa thêm lưu trữ rule vào DTO chung. |
| F03 | Report cache key thêm danh tính clause Future; so lại trước commit. Lượt cũ trả SESSION_STALE khi lượt retry mới thay task. API report_ready cũng dùng cùng khóa. | Đã sửa ca đảo thứ tự A/B. |
| F04 | Xóa phiên đặt deleted và tăng generation; extraction phải kiểm lại trước commit; job chờ kiểm lại trước khi gọi model. | Đã chặn enqueue từ extraction cũ; request đã gửi provider không thể thu hồi bằng Future.cancel. |
| F05 | Nhánh session không lưu clause result vào cache toàn cục. Default detailed không cache; entry point legacy vẫn có cache giới hạn 64 mục/5 phút cho tương thích. Sweeper trong lifespan kiểm hết hạn mỗi 10 giây; tombstone chỉ giữ trong TTL. | Cải thiện vòng đời phiên; không cam kết process bị kill sẽ dọn disk, log hoặc dữ liệu provider. |
| F06 | Không rmtree đường dẫn SESSION_DIR lúc startup. Mỗi process tạo namespace instance ngẫu nhiên; dispose chỉ xóa thư mục con thuộc namespace. Test cũ kỳ vọng xóa thư mục bất kỳ được đổi thành bảo vệ thư mục không thuộc phiên. | Đã bỏ thao tác xóa nguy hiểm. Thư mục tồn sau crash phải có chính sách dọn riêng; không tự xóa dữ liệu cũ trong lần sửa này. |
| F07 | Kiểm trang thuộc clause.pages; finding từ clause analysis không có quote bị báo lỗi. Kiểm phủ định mở rộng trong cùng câu trước quote. | Đã chặn các phản ví dụ; cửa sổ câu vẫn là heuristic, chưa chứng minh hiểu mọi điều kiện/ngoại lệ. |
| F08 | Citation ngoài danh sách được cấp vẫn bị loại, đồng thời tăng invalid_items và partial. | Đã sửa việc báo hoàn tất dù đã bỏ căn cứ sai. ID tồn tại vẫn chưa chứng minh luật hỗ trợ nhận định. |
| F09 | Bổ sung kịch bản loại đồng thời toàn bộ khoản chưa rõ, ghi refs và depends_on nếu đổi phía ngưỡng; giữ các kịch bản từng khoản. | Đã bắt phản ví dụ hai phí. Không phải kiểm toàn bộ tổ hợp hoặc chứng minh các biên là cực trị cho mọi dòng tiền phi tuyến. |
| F10 | Giới hạn tối đa 10.000 kỳ trả/kỳ phí trước sinh lịch; lỗi date overflow chuyển thành CONFIRM_SCHEDULE_INVALID. | Đã sửa overflow và count lớn đã nêu. Chưa áp miền số tiền/rate chung cho mọi DTO hoặc fuzz mọi số cực trị. |
| F11 | Giữ nguyên kho luật, verified, ngưỡng, nguồn và gates duyệt người. | Chưa thể xác minh luật thay chuyên gia; versioning hiệu lực vẫn ngoài MVP đã chốt. |
| F12 | IRR lãi 0 trả đúng Decimal(0). Khi disbursement của kịch bản đã cộng giá trị cọc/phí bị loại, không phát economic_rate dưới dạng XIRR dòng tiền mặt đầy đủ; giữ công thức legal_rate cũ. | Tránh số kinh tế thiếu căn cứ; chưa thêm ngày refund/nhiều giải ngân hoặc mở rộng miền tìm nghiệm. |
| F13 | Executor tối đa 4 việc chạy + 32 việc chờ. Khi đầy trả Future lỗi LLM_BUSY, report phản ánh nhánh chưa thực hiện thay vì hàng đợi tăng mãi. | Có giới hạn hàng đợi; chưa có ngân sách tiền/token hoặc deadline tổng xuyên mọi provider/repair. |
| F14 | Đường lỗi clause bất thường chỉ log tên loại exception, không traceback/message payload. | Ca sentinel không lọt log đã đạt; chưa kiểm toán mọi dependency log/provider. |
| F15 | Provider headline tùy chọn vẫn được gọi. Chỉ chấp nhận thay đổi trình bày có cùng chuỗi từ/số (bỏ khác biệt case, khoảng trắng, dấu câu); đổi từ hoặc đảo vai số thì quay về template code. | Giữ số và ý nghĩa câu kết luận đã dựng; không coi numeric allowlist là chứng minh ngữ nghĩa. Chưa cho phép paraphrase tự do. |
| F16 | Không tự đổi thuật toán vùng sáng chỉ để bỏ cảnh báo. Đây là cảnh báo chất lượng, không phải nguyên nhân lỗi HTTP/JSON. | Chưa hiệu chỉnh, cần ảnh chụp có nhãn lóa/không lóa và đo false positives/negatives. |

## File liên quan và ranh giới phân công

- Hưng: `modules/extraction/{adapter,value_safety}.py`, `modules/confirm/{service,schedule}.py`.
- Lộc/khung dùng chung: `platform/storage/sessions.py`, `platform/tasks.py` (mới), `pipeline/{factory,orchestrator}.py`, `api/routes/sessions.py`, `main.py`, `modules/clause_analysis/service.py`, `modules/aggregate/validate.py`, `modules/rule_engine/{service,rates}.py`, `modules/explain/service.py`.
- Tests: `tests/integration/test_audit_regressions.py` (mới); test storage và headline cập nhật kỳ vọng theo bảo vệ mới, không giảm yêu cầu an toàn.
- Không sửa API schema, frontend, dependency, `.env`, file config, rules.yaml hoặc legal_chunks. Các thay đổi phần Lộc cần Lộc review trước merge theo phân công.

## Kiểm chứng

- Source cô lập: toàn bộ **365 test đạt**, gồm 18 ca hồi quy mới.
- Source repo sau áp dụng: toàn bộ **365 test đạt**, 2 cảnh báo serializer tồn tại trong test cũ; JUnit và log nằm trong thư mục kiểm toán.
- Ca hoàn cọc thêm sau đó: nhóm hồi quy mở rộng **19 test đạt** cả trên source cô lập và trực tiếp trong repo; tổng test sau thêm ca này là 366, chưa ghi nhận toàn suite 366 nếu chưa có log hoàn tất tương ứng.
- Ruff source sau áp dụng: `All checks passed!`.
- Frontend không thay đổi trong FIX-008; kết quả kiểm toán trước đó 37 test và TypeScript đạt. Chưa chạy browser thực trong đợt sửa này.
- Không gọi Gemini/Groq/OpenAI thật, không phát sinh chi phí model từ kiểm thử. Các test dùng fixture/FakeLLM; không thay fixture vào yêu cầu thật khi lỗi.
- File `fix_integrity.json` đối chiếu hash với baseline kiểm toán, gồm `.env`, config, toàn bộ knowledge. Không công bố nội dung key.

## Cách kiểm thử lại

1. Dừng backend cũ rồi khởi động lại bằng script repo để nạp source mới. Giữ nguyên provider/key đã cấu hình; không dán key vào terminal/chat.
2. Tạo phiên upload mới, trước hết dùng ảnh/PDF rõ có đủ tiền và lịch trả. Chọn đúng bên cho vay và đọc màn xác nhận trước khi chấp nhận.
3. Khi sửa ngày giải ngân của lịch suy ra, gửi lại repayment rule/lịch và xác nhận giá trị suy ra. Nếu UI chỉ gửi ngày, thông báo yêu cầu nhập lại lịch là hành vi dự kiến.
4. Kiểm tra report khớp số đã duyệt; retry không quay về kết quả cũ. Thử thiếu dữ kiện/ngoài phạm vi: báo insufficient/out_of_scope đúng lý do cũng là xử lý đúng.
5. HTTP 429/503/quota vẫn có thể xảy ra ở dịch vụ thật. Lưu trace ID, mã lỗi, bước và tên bộ ảnh; không gửi API key. Cần ngân sách và bộ holdout có nhãn cho vòng API thật.

Không khẳng định xử lý chính xác mọi ảnh/hợp đồng. Những mục còn một phần ở bảng trên là công việc tiếp theo có điều kiện kiểm chứng, không được đổi thành trạng thái “đã xong” chỉ vì test code đạt.
