# Review phần Lộc — 28/11/2026

- Nhánh: `loc/analysis-backend` (thay đổi chưa commit tại thời điểm review)
- Phạm vi: backend phân tích (pipeline, storage, LLMClient, knowledge loader, rule_engine,
  clause_analysis, aggregate, explain, output_guard), knowledge pháp lý, fixture case01–case12.
- Đối chiếu: `ConstractVerify_Phan_cong.md`, `ConstractVerify_Data_Contracts.md`,
  `ConstractVerify_Kien_truc_va_cau_truc_repo.md`, `ConstractVerify_Rule.md`, ADR 0001/0002.

---

## 1. Tiến độ so với phân công (Phan_cong §2.2)

| Hạng mục | Trạng thái |
|---|---|
| Khung: `pipeline/`, `api/`, `storage/`, `LLMClient` + fake/replay, knowledge loader | ✅ Có |
| `rule_engine` (dòng tiền, `legal_rate`, XIRR bisection trên `Decimal`, các check) | ✅ |
| `clause_analysis`, `aggregate`, `explain`, `output_guard` | ✅ |
| Knowledge: `rules.yaml`, `traps.json`, `legal_chunks.jsonl` (13 đoạn), `SOURCES.md`, templates, `glossary/legal.vi.yaml` | ✅ (mọi rule `verified: false`, chunk `summary_unverified`, đúng ADR 0002) |
| Fixture case06–12 + `expected_analysis.json` viết tay cho 12 case | ✅ |
| `docs/TrapCheck.md` | ❌ Chưa có |
| ADR 0003 (Report là view model) | ❌ Code và `Design.md` đều trỏ tới nhưng file không có trong `docs/decisions/` |
| Frontend `ReportScreen` | ❌ Mới là stub |
| `evaluation/run.py` (recall, báo oan, grounding) | ❌ Chưa có |
| Xác minh pháp lý | ⏳ Chờ người có chuyên môn (đúng quy trình) |

### Kết quả kiểm tra

- `ruff check`: sạch. `ruff format --check`: sạch.
- `pytest`: 110 test qua. 6 test explain/output_guard và các file `tests/integration/*`
  không chạy được vì máy review không có `uv`/`.venv`, thiếu `pillow_heif`.
  **Chưa xác nhận** test luồng đầy đủ và test so với `expected_analysis.json`.
- `lint-imports`: chưa chạy được (chưa cài).
- Việc cần làm: `uv sync --locked` rồi chạy lại toàn bộ trước khi tạo PR.

---

## 2. Vấn đề

### 🔴 Đáng chú ý

**V1. `clause_analysis._convert` tự sửa output LLM trước khi `aggregate` kiểm chứng**
- Vị trí: `backend/app/modules/clause_analysis/service.py` (`_convert`).
- Hiện trạng: bỏ `trap_code` lạ, lọc `chunk_id` ngoài danh sách, kẹp `type` về `max_type`.
- Hệ quả:
  - `TRAP_NOT_FOUND`, `CHUNK_NOT_FOUND`, `TRAP_MAX_TYPE_EXCEEDED` ở `aggregate/validate.py`
    không bao giờ xảy ra với finding từ LLM.
  - Trái nguyên tắc "hạ xuống `insufficient_basis`, **không xóa**" (Data_Contracts §9.3).
  - Mất dữ liệu đo grounding (NFR-2).
- Hướng xử lý: (a) bỏ lọc ở `_convert`, để `aggregate` hạ loại; hoặc (b) giữ lọc và sửa
  Data_Contracts §9.3. Đề xuất (a).

**V2. Cache `clause_analysis` toàn cục, không giới hạn, không xóa theo phiên**
- Vị trí: `_cache` trong `clause_analysis/service.py`.
- Hệ quả: sau khi người dùng bấm "Xóa dữ liệu", `quote` trích từ hợp đồng vẫn nằm trong RAM;
  bộ nhớ tăng không giới hạn. Đụng NFR-4.

**V3. Hai lần `extract` song song trên cùng một lượt upload**
- Vị trí: `backend/app/pipeline/orchestrator.py:113-151`.
- Kịch bản: bấm hai lần → cả hai cùng `generation`, đều ghi kết quả. Lần thứ hai,
  `_start_clause` thấy khóa `(rule_set, lender_kind)` trùng nên giữ task cũ → `clause_analysis`
  phân tích `clauses` của lần trích xuất thứ nhất trong khi phiên giữ lần thứ hai.
- Ở chế độ `fixture` không lộ; với Vision thật `clause_id` có thể lệch → finding bị hạ oan.
- Hướng: từ chối khi `status == "extracting"`, hoặc gắn token cho mỗi lượt extract.

**V4. `SessionStore.__init__` gọi `shutil.rmtree(root)` khi khởi động**
- Vị trí: `backend/app/platform/storage/sessions.py:58`.
- Rủi ro: đặt nhầm `SESSION_DIR` vào thư mục quan trọng → bị xóa sạch.
- Hướng: chỉ xóa thư mục con có dấu hiệu là phiên, hoặc kiểm tra file đánh dấu trước khi xóa.

### 🟡 Lệch tài liệu, cần ghi lại hoặc báo Hưng

**V5. Chữ ký hàm đổi so với Phan_cong §3.2**
- `aggregate.run`: thêm `clause_status`, cho `calc=None` (ca out_of_scope).
- `output_guard.run`: thêm `aggregated`.
- §3.2 yêu cầu báo người kia và sửa tài liệu trong cùng PR.

**V6. Thay đổi shared contracts / file của Hưng**
- `contracts/finding.py`: thêm `Finding.params`.
- `contracts/report.py`: thêm `DraftFinding.calc_text`.
- `api/routes/intake_gateway.py` (của Hưng): đổi sang `api/errors.py::http_error`.
- Theo Phan_cong §5.5, PR đụng `contracts/` cần Hưng duyệt.

**V7. Quy tắc gộp trùng ở `aggregate._merge` lỏng hơn spec**
- Code gộp cả khi một bên không có `locations` (`or not mine or not theirs`).
- Spec (Data_Contracts §9.3): phải chung ít nhất một `clause_id`.
- Docstring có giải thích (finding rule_engine không có vị trí) nhưng tài liệu chưa ghi.

**V8. `R-CRIMINAL-MULT` chưa verified vẫn ra ❌**
- `max_type_unverified: fraud_signal` → kết luận `high_risk`.
- Khớp bảng Data_Contracts §9.2, nhưng ADR 0002 (R06) ghi "không suy ra tội phạm chỉ từ một
  chỉ số lãi". Cần chốt rõ và ghi vào ADR (🚨 là dấu hiệu, không phải kết luận tội).

### 🟢 Nhỏ

**V9. `checks.late_interest`** (`rule_engine/checks.py`)
- `if in_term` coi lãi 0% như không có lãi → mức so sánh rơi về trần 20%.
- Khi không có lãi ghi trên giấy, dùng `legal_rate` (đã gồm phí) làm lãi trong hạn → ngưỡng bị
  đẩy lên, dễ bỏ sót.
- `Decimal(terms.per_principal)` lỗi nếu `per_principal` là `None`.

**V10. `checks.breach_penalty`**: cả hai `base` là `unknown` vẫn bị coi là "phạt trên cùng khoản
tiền" → có thể báo oan.

**V11. Lặt vặt**
- `PER_YEAR[week] = 52` trong khi ngày dùng 365 (365/7 ≈ 52,14).
- Reason code `SCHEDULE_ABOVE_RECEIVED` thực ra tính so với gốc ghi giấy (`stated`).
- Comment "đánh lại id" trong `aggregate.run` không khớp code (không đánh lại id).
- `SessionStore._expired` tăng không giới hạn.
- Lifespan trong `main.py` dùng thuộc tính private `store._sessions`.

**V12. `APP_ENV` mặc định là `dev`** (`config.py`) → `/api/dev/*` bật sẵn nếu quên đặt biến.

---

## 3. Điểm làm tốt

- Tiền dùng `int`, lãi suất dùng `Decimal`, không có `float` trong phép tính.
- Kịch bản bảo thủ, kịch bản nhạy cảm, `zone_depends_on` đúng §8.3.
- `allowed_type` chặn ⚖️ khi rule chưa verified hoặc scope không phải `in_scope`.
- `expected_analysis.json` tính tay độc lập (ghi công thức trong `_calc`), không sinh từ rule_engine.
- `output_guard` dựng lại trích dẫn từ kho luật, kiểm số theo làm tròn, có template thay thế.
- Pipeline kiểm version trong khóa phiên; báo cáo chỉ cache khi `input_hash` còn khớp.

---

## 4. Việc tiếp theo đề xuất (theo thứ tự)

1. Cài môi trường (`uv sync --locked`), chạy đủ `pytest` + `lint-imports`.
2. Quyết định hướng xử lý V1.
3. Sửa V2, V3, V4.
4. Viết ADR 0003, `TrapCheck.md`; cập nhật Phan_cong §3.2 và Data_Contracts §9.3 (V5, V7);
   chốt V8 trong ADR.
5. Gửi Hưng review các thay đổi ở V6.
6. Làm `ReportScreen`, `evaluation/run.py`.
