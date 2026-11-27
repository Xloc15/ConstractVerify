# ADR 0002 — Ràng buộc pháp lý sau review của Hưng

Trạng thái: yêu cầu sản phẩm đã chốt; các quy tắc pháp lý chưa verified.
Không phải bản xác minh pháp luật hay công thức tính lãi.

- Giữ nguyên 4 chức năng và kiến trúc module; luật/rule được kiểm soát riêng.
- R-REQUIRED-FIELDS chuyển sang kiểm tra dữ liệu sản phẩm.
- Mỗi rule phải có trigger, output enum và max output khi verified=false.
- AI chỉ được approve_pending_human. verified=true phải có verified_by là người
  (giảng viên/người có chuyên môn luật), vai trò, ngày và bằng chứng review.
- MVP ưu tiên R01 (phạm vi), R02 (trần lãi), R04 (chậm trả), R06 (lãi nặng),
  cùng rule trả trước hạn theo khoản 2 Điều 470 đã được yêu cầu review.
- R02: tham số có ngày hiệu lực; tách công thức kỹ thuật khỏi căn cứ áp luật;
  giải thích phần vượt không có hiệu lực chỉ khi đủ căn cứ.
- R03: giới hạn nhánh áp dụng, không vô tình chặn các nhánh Điều 466.
- R04: phân biệt mức mặc định/trần theo NQ01/2019, xử lý lãi trong hạn vượt trần.
- R06: cần công thức thu lợi bất chính và trình bày riêng điều kiện lãi suất với
  điều kiện bổ sung. Không suy ra tội phạm chỉ từ một chỉ số lãi.
- R05/R08 và các rule phụ của LLM: tối đa unfavorable, trích chunk_id có thật.
- R07: không mặc định loại trừ app doanh nghiệp khỏi phạm vi luật người tiêu dùng;
  phải kiểm tra quan hệ thực tế. Vay cá nhân thông thường không áp tự động S05.
- R09 defer: không phát câu có thể bị xử phạt hành chính trong báo cáo MVP.
- Đòi nợ/quyền riêng tư: defer kết luận pháp lý cho đến khi có nguồn và rule cụ thể.

Lộc giữ phần pháp lý và việc triển khai ở rule_engine/aggregate/output_guard.
Hưng cung cấp dữ kiện, nguyên văn và Classification, không bật verified.
