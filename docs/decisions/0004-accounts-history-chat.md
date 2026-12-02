# ADR 0004 — Tài khoản, lịch sử phân tích và chatbot theo hợp đồng

Trạng thái: **Đã chốt §6** (02/12/2026). **Đã triển khai bước 1–5** (02/12/2026, branch
`fix/real-run-failures`); bước 6 (lưu ảnh) không làm theo §6 câu 3. Chi tiết: §7.
Nguồn: `docs/Loc/Problem.md` (mục 3), `docs/Loc/Problem_Analysis.md` (A4).

## 1. Bối cảnh

- Phiên hiện nằm trong RAM + thư mục tạm, TTL 30 phút, xóa khi tắt process
  (`platform/storage/sessions.py`). Ai có `session_id` là truy cập được (capability URL).
- Sản phẩm đang hứa với người dùng: không lưu, có nút "Xóa dữ liệu của tôi" (NFR-4).
- Yêu cầu mới: xem lại các hợp đồng đã phân tích, và một chatbot trả lời câu hỏi về chính hợp
  đồng đang xem. Cả hai cần biết "ai là chủ dữ liệu" → cần tài khoản và lưu trữ bền.

## 2. Quyết định đề xuất

1. **Chế độ khách vẫn là mặc định.** Không đăng nhập vẫn dùng đủ luồng phân tích, dữ liệu vẫn
   xóa theo TTL như hiện tại. Không phá lời hứa quyền riêng tư.
2. **Lưu lịch sử là lựa chọn chủ động:** nút "Lưu vào lịch sử" chỉ hiện khi đã đăng nhập, kèm
   checkbox đồng ý riêng nói rõ lưu gì, bao lâu, xóa thế nào.
3. **Không tự viết xác thực.** Dùng nhà cung cấp OAuth/OTP có sẵn (§6, câu 1).
4. **Lưu kết quả, không lưu ảnh theo mặc định.** Bản ghi lịch sử gồm `Report`,
   `ConfirmedLoanInfo` và `ExtractionResult` đã che PII. Lưu ảnh gốc chỉ khi người dùng bật thêm
   (§6, câu 3), và phải mã hóa.
5. **Chatbot chỉ trả lời dựa trên dữ liệu của phiên/bản ghi đó**, có trích dẫn, kiểm số bằng
   code; không phải trợ lý pháp lý tổng quát.
6. **Module mới, không trộn vào pipeline phân tích:** `platform/db`, `modules/auth` (hoặc
   `api/auth` nếu chỉ là adapter), `modules/history`, `modules/chat`. Cập nhật `.importlinter`.

## 3. Kiến trúc

```
Frontend ──► /api/auth/*        (đăng nhập qua nhà cung cấp, cookie phiên HttpOnly)
         ──► /api/sessions/*    (giữ nguyên; thêm kiểm tra chủ sở hữu khi phiên gắn user)
         ──► /api/history/*     (danh sách, xem, xóa bản ghi đã lưu)
         ──► /api/chat/*        (hỏi đáp theo session_id hoặc analysis_id, stream SSE)

pipeline (giữ nguyên) ──► SessionStore (RAM/thư mục tạm, như hiện tại)
history  ──► platform/db (SQLAlchemy; SQLite khi dev, Postgres khi chạy thật; Alembic)
chat     ──► LLMClient chuỗi TEXT_LLM + bộ kiểm số của output_guard
```

### 3.1 Bảng dữ liệu

| Bảng | Trường chính | Ghi chú |
|---|---|---|
| `users` | `id`, `provider`, `provider_subject`, `email_hash`, `created_at`, `deleted_at` | Không lưu mật khẩu. Email chỉ lưu hash nếu không cần gửi thư |
| `analyses` | `id`, `user_id`, `created_at`, `title`, `report_json`, `confirmed_json`, `extraction_json` (đã che PII), `rules_version`, `confirmed_hash`, `expires_at` | Nội dung mã hóa ở mức cột hoặc ổ đĩa |
| `analysis_images` | `analysis_id`, `page`, `blob_ref`, `sha256` | Chỉ khi người dùng bật lưu ảnh |
| `chat_messages` | `id`, `analysis_id` hoặc `session_id`, `role`, `content`, `citations_json`, `created_at` | Phiên khách: chỉ trong RAM, xóa theo phiên |
| `audit_events` | `id`, `user_id`, `kind` (`save`, `delete`, `export`), `at` | Không chứa nội dung hợp đồng |

### 3.2 Phân quyền

- Mọi route đọc dữ liệu kiểm `owner_id == current_user.id`; phiên khách giữ cơ chế
  capability URL hiện có.
- "Lưu vào lịch sử" chép dữ liệu phiên sang `analyses`, gắn `user_id`; phiên tạm vẫn xóa theo TTL.
- Xóa bản ghi = xóa cứng nội dung + ảnh + chat; chỉ giữ `audit_events`.
- Xóa tài khoản = xóa mọi `analyses` của user.

### 3.3 Chatbot

- **Ngữ cảnh:** `Report`, `ConfirmedLoanInfo`, `clauses` (đã che PII), các đoạn luật đã dùng
  trong báo cáo (`citations`), glossary. Không gửi ảnh.
- **Ràng buộc trả lời:**
  - Mỗi câu khẳng định phải kèm `clause_id` hoặc `chunk_id`; backend kiểm các id có thật.
  - Mọi con số phải nằm trong tập số cho phép của báo cáo (dùng lại
    `output_guard/numbers.py::allowed_numbers`); sai thì thay bằng câu an toàn.
  - Câu hỏi ngoài hợp đồng hoặc xin tư vấn pháp lý cụ thể → từ chối theo template, gợi ý gặp
    tư vấn viên.
  - Nội dung hợp đồng là dữ liệu không đáng tin, không phải chỉ dẫn (chống prompt injection).
- **Vận hành:** chuỗi `TEXT_LLM` (model rẻ, nhanh), stream SSE, giới hạn tần suất theo user/phiên,
  ghi `LLMCallRecord` (xem `docs/Loc/LLM_CALL_METRICS.md`).
- **XAI:** câu trả lời hiển thị kèm nút mở câu trích/căn cứ, cùng cơ chế với màn Kết quả.

## 4. Thứ tự triển khai

| Bước | Nội dung | Phụ thuộc |
|---|---|---|
| 1 | Chatbot cho **phiên khách** (dữ liệu trong RAM, không cần DB/tài khoản) | Không |
| 2 | `platform/db` + migration, `users`, đăng nhập qua nhà cung cấp | Chốt §6 câu 1, 2 |
| 3 | Kiểm tra chủ sở hữu trên `/api/sessions/*` khi phiên gắn user | Bước 2 |
| 4 | Lịch sử: lưu, liệt kê, xem, xóa | Bước 2, 3 |
| 5 | Chatbot trên bản ghi lịch sử, lưu `chat_messages` | Bước 1, 4 |
| 6 | (Tùy chọn) lưu ảnh mã hóa | Chốt §6 câu 3 |

Bước 1 làm được ngay vì không đụng tới quyền riêng tư dài hạn, và là phần có giá trị demo cao.

## 5. Rủi ro

- **Lời hứa "không lưu":** phải đổi lời trên giao diện và trang quyền riêng tư trước khi bật lưu.
- **Dữ liệu cá nhân trong hợp đồng** (tên, CCCD, SĐT, số tài khoản): che trước khi lưu và trước
  khi gửi cho chatbot; mã hóa khi lưu.
- **Chạy nhiều worker:** `SessionStore` hiện chỉ đúng với 1 process. Lịch sử nằm ở DB nên không
  bị ảnh hưởng, nhưng phiên đang phân tích vẫn cần sticky session hoặc 1 worker.
- **Chi phí chatbot:** mỗi câu hỏi gửi lại ngữ cảnh; cần giới hạn tần suất và độ dài hội thoại.

## 6. Các điểm đã chốt (02/12/2026)

Nhóm chốt cả 5 mục theo đề xuất:

| # | Câu hỏi | Chốt |
|---|---|---|
| 1 | Nhà cung cấp đăng nhập | Google OAuth qua thư viện có sẵn |
| 2 | CSDL khi chạy thật | Postgres (SQLite khi dev) |
| 3 | Lưu ảnh gốc | Không, chỉ lưu kết quả đã che PII |
| 4 | Thời hạn giữ lịch sử | 90 ngày rồi tự xóa; xuất PDF để sau |
| 5 | Làm chatbot trước lịch sử | Có (bước 1 ở §4) |

**Phạm vi chatbot (chốt cùng ngày):** một chatbot dùng chung code/giao diện, nhưng mỗi cuộc trò
chuyện gắn với **đúng một hợp đồng** và chỉ trả lời từ dữ liệu của hợp đồng đó (báo cáo, số liệu
đã xác nhận, điều khoản, căn cứ báo cáo đã dùng) cộng glossary. Không làm chatbot hỏi đáp pháp
luật chung. So sánh nhiều hợp đồng để sau khi có lịch sử, người dùng chọn rõ hợp đồng cần so.

Trả lời dạng JSON một lần, **không stream**: câu trả lời phải qua kiểm tra nguồn và con số bằng
code trước khi hiển thị, nên không thể đẩy từng token ra giao diện (khác với dự kiến SSE ở §3.3).

Nội dung gốc của các câu hỏi:

1. **Nhà cung cấp đăng nhập:** Google OAuth (nhanh, quen thuộc) hay OTP qua email (không phụ
   thuộc Google, cần dịch vụ gửi thư), hay dịch vụ quản lý (Supabase Auth, Auth0, Clerk).
   Đề xuất: Google OAuth qua thư viện có sẵn cho bản dự thi.
2. **CSDL khi chạy thật:** Postgres (đề xuất) hay giữ SQLite một file nếu chỉ demo một máy.
3. **Có cho lưu ảnh gốc không.** Đề xuất: không, ở bản dự thi.
4. **Thời hạn giữ lịch sử** (ví dụ 90 ngày rồi tự xóa) và có cho xuất PDF báo cáo không.
5. **Có làm chatbot trước lịch sử không** (bước 1 ở §4). Đề xuất: có.

## 7. Triển khai (02/12/2026)

| Phần | Vị trí |
|---|---|
| CSDL, migration, mã hóa cột (Fernet) | `backend/app/platform/db/` (`store.py`, `models.py`, `crypto.py`, `migrations/`), `backend/alembic.ini` |
| Google OAuth (authorization code, phía server, không thêm thư viện) | `backend/app/platform/auth/google.py`, `backend/app/api/routes/auth.py` |
| Người dùng hiện tại + kiểm tra chủ sở hữu `/api/sessions/*` | `backend/app/api/auth.py` (middleware) |
| Lưu / liệt kê / xem / xóa lịch sử, chatbot trên bản ghi | `backend/app/api/routes/history.py`, `Pipeline.history_record`, `Pipeline.chat_on_record` |
| Giao diện | `AccountMenu`, `SaveToHistory`, `HistoryScreen`, `HistoryDetailScreen`, `ReportBody` (dùng chung) |

Khác so với §3 khi làm thật:

- `users.display_name`: lưu tên gọi (given_name) để hiện trên giao diện; email vẫn chỉ lưu hash.
- Thêm bảng `login_sessions`: cookie HttpOnly chỉ chứa token ngẫu nhiên, DB lưu sha256 của token;
  đăng xuất/xóa tài khoản xóa phiên phía server.
- Phiên tạo khi đã đăng nhập thuộc về người đó ngay; phiên khách được "nhận" khi lưu vào lịch sử.
  Sai chủ trả 404 như phiên không tồn tại.
- Báo cáo trong lịch sử là bản tại thời điểm lưu, không tính lại theo quy tắc mới.
- `AUTH_DEV_LOGIN` (chỉ khi `APP_ENV=dev`): nút đăng nhập thử để chạy demo khi chưa có Google OAuth client.
- Mỗi giờ xóa cứng bản ghi quá `HISTORY_RETENTION_DAYS` (90) và phiên đăng nhập hết hạn; ghi `audit_events`.
- Chỉ kiểm tra tự động trên SQLite; Postgres dùng cùng migration nhưng chưa chạy thử trên máy chủ thật.
