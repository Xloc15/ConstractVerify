# ADR 0005 — Mở rộng loại hợp đồng: Thuê nhà ở (plugin theo `contract_type`)

Trạng thái: **Đã triển khai Thuê nhà ở** (02/12/2026). Đặt cọc mua nhà đất: đợt sau, cùng khuôn.
Web search: hoãn (theo `docs/Loc/Problem_Analysis.md` A5).
Nguồn: `docs/Loc/Problem.md` (mở rộng hợp đồng thuê, bất động sản), A5.

## 1. Bối cảnh

Gần như mọi tầng đang viết riêng cho hợp đồng vay: schema trích xuất (gốc, lãi, lịch trả),
`rule_engine` (lãi thực, trần lãi), bộ bẫy, `scope.yaml`, màn Kiểm tra số liệu. Nhóm chọn: dựng
điểm mở rộng theo `contract_type`, làm trọn luồng cho một loại (thuê nhà ở), giữ nguyên hợp đồng vay.

## 2. Quyết định

1. **Người dùng chọn loại hợp đồng** ở màn Tải lên (`contract_type`: `loan` | `rental_housing`).
   Backend kiểm tra chéo bằng từ khóa trong văn bản (không LLM) và cảnh báo nếu lệch
   (`TypeCheck`), kể cả khi văn bản là hợp đồng đặt cọc/mua bán nhà đất (chưa hỗ trợ).
2. **Bước đọc trang dùng chung**: `extraction.read_clauses()` (PDF có chữ → dùng chữ; ảnh → AI
   đọc từng trang; che dữ liệu cá nhân). Mỗi loại hợp đồng có module riêng từ sau bước này.
3. **Module `modules/rental`** (độc lập, theo `.importlinter`):
   - trích trường qua `TEXT_LLM`; AI chỉ chỉ ra **dòng nguồn**, câu trích do code cắt từ văn bản;
     số tiền/số ngày/ngày tháng không khớp câu trích → `ambiguous` (người dùng xác nhận), không bỏ;
   - xác nhận số liệu (bắt buộc đánh dấu đã đối chiếu; tiền thuê bắt buộc);
   - quy tắc do code kiểm (RR01–RR05) và AI rà soát 8 bẫy điều khoản (TR01–TR08) chạy nền;
   - dựng `Report` (dùng lại contract chung: `contract_type`, khối `rental`, `numbers = null`).
4. **Tri thức tách riêng**: `knowledge/rental/rental.vi.yaml` (trường, bẫy, quy tắc, câu chữ),
   `knowledge/glossary/rental.vi.yaml`; đoạn luật trong `legal_chunks.jsonl` với
   `pham_vi: rental_housing` (bộ lọc của hợp đồng vay chỉ lấy `civil_loan`, nên không lẫn).
   Loader kiểm chéo: mọi trích dẫn phải tồn tại và thuộc phạm vi `rental_housing`.
5. **Báo cáo, chatbot, lịch sử dùng chung** route và giao diện; `ReportBody` hiện khối số liệu thuê nhà.

## 3. Căn cứ pháp lý (ADR 0002)

- Nguyên văn, đọc trực tiếp từ văn bản chính thức:
  - Luật Nhà ở 2023 (27/2023/QH15), Công báo số 39+40 ngày 08-01-2024,
    `datafiles.chinhphu.vn/cpp/files/vbpq/2024/01/luat27_tiep.pdf`: Điều 163, 164 k2, 170 k1–k2,
    171 k2, 172 k1–k4, 173.
  - Bộ luật Dân sự 2015 (91/2015/QH13), bản scan đăng trên vanban.chinhphu.vn: Điều 328, 418,
    428 k1–k2, 472, 474, 477, 478, 479, 481, 482 k1.
- `text_kind: verbatim`, `verified: false`. Chưa có người có chuyên môn luật duyệt nên mọi phát hiện
  tối đa `unfavorable`, kết luận tối đa `caution`; báo cáo ghi rõ điều này trong lời lưu ý.
- Luật 43/2024/QH15 đã sửa một số điều của Luật Nhà ở; khi duyệt cần đối chiếu bản hợp nhất.
- Ngưỡng "cọc trên 3 tháng tiền thuê" (RR01) là **ngưỡng sản phẩm**, không phải quy định pháp luật;
  báo cáo nói rõ điều này.

## 4. Kiểm chứng

- Test: `backend/tests/modules/rental`, `backend/tests/integration/test_rental_flow.py`,
  `frontend/tests/rental.spec.tsx`.
- Chạy thật (Gemini, hợp đồng mẫu tự soạn 2 trang có cài bẫy): trích đúng 11/11 trường có trong
  văn bản; phát hiện 6/6 bẫy cài sẵn và 3 quy tắc; khoảng 4,7 nghìn token cho PDF có lớp chữ.

## 5. Đợt sau

- Đặt cọc mua nhà đất: thêm `contract_type = deposit_sale` theo cùng khuôn (trường, bẫy, quy tắc,
  đoạn luật BLDS Điều 328 + Luật Kinh doanh BĐS 2023 + Luật Đất đai 2024 tra từ văn bản chính thức).
- Người có chuyên môn luật duyệt bộ bẫy/quy tắc thuê nhà để nâng mức kết luận.
