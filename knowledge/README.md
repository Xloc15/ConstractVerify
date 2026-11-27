# knowledge/

Dữ liệu tri thức (không phải code), nạp lúc khởi động bởi `backend/app/platform/knowledge`.

Mỗi người **tự thêm file thuộc phần của mình** theo `docs/ConstractVerify_Phan_cong.md` §2, §3.5 và cây thư mục ở `docs/ConstractVerify_Kien_truc_va_cau_truc_repo.md` §4:

- **Hưng:** `scope.yaml` (Lộc duyệt), `lexicon/`, `templates/extraction.vi.yaml`, `glossary/confirm.vi.yaml`
- **Lộc:** `rules.yaml`, `traps.json`, `legal_chunks.jsonl`, `SOURCES.md`, `templates/{findings,verdicts,assumptions}.vi.yaml`, `glossary/legal.vi.yaml`

Nguyên tắc: module sinh ra mã nào thì người làm module đó viết câu hiển thị cho mã đó. Phần có nội dung pháp lý thì Lộc duyệt.

- `product_rules.yaml`: cấu hình dữ liệu phục vụ intake (Hưng), không phải quy tắc
  pháp lý. Loader của Lộc gắn `KnowledgeBase.intake` theo `contracts/intake.py`;
  module không tự đọc file.
