# ConstractVerify

Trợ lý AI quét và phân tích hợp đồng vay trước khi ký: tính **lãi suất thực** (kể cả phần lãi ngụy trang dưới dạng phí, khấu trừ), đối chiếu quy định pháp luật và giải thích bằng ngôn ngữ dễ hiểu. Dự án cho MoMo Challenge.

> ⚠️ ConstractVerify là **công cụ cảnh báo sớm**, không thay thế luật sư hay cơ quan có thẩm quyền.

## Tài liệu

| File | Nội dung |
|---|---|
| `docs/ConstractVerify_Rule.md` | Yêu cầu bài toán |
| `docs/ConstractVerify_Kien_truc_va_cau_truc_repo.md` | Kiến trúc module, cấu trúc repo, quy tắc phụ thuộc |
| `docs/ConstractVerify_Data_Contracts.md` | Schema dữ liệu giữa các module và enum (nguồn sự thật duy nhất) |
| `docs/ConstractVerify_Phan_cong.md` | Phân công, quy ước nhóm, lịch 7 ngày |
| `docs/ConstractVerify_Review_Data_Contracts.md` | Bản review data contracts |
| `docs/decisions/` | ADR (bản ghi quyết định kiến trúc) |

## Chạy local

Phần intake của Hưng: xem [HUNG_HANDOFF.md](docs/HUNG_HANDOFF.md) để chạy test và
nối pipeline. Pipeline/storage và các module phân tích của Lộc hiện chưa được
cài đặt; route intake trả 503 nếu chưa gắn adapter, không trả báo cáo giả.

Yêu cầu: Python ≥ 3.12 và [uv](https://docs.astral.sh/uv/), Node ≥ 20.

```bash
cp .env.example .env
make install
make llm-check      # (tuỳ chọn) gọi thử LLM thật với key/model trong .env
make dev-backend    # http://localhost:8000/api/health — đọc biến từ .env
make dev-frontend   # http://localhost:5173
make test
```

## Cấu trúc

```
backend/    FastAPI: app/{contracts, modules/<9 module>, platform, pipeline, api}, tests/
frontend/   Vite + React: src/{api, screens, components, i18n}
knowledge/  dữ liệu tri thức (luật, bẫy, template, glossary); người giữ: docs/ConstractVerify_Phan_cong.md §3.5
evaluation/ bộ dữ liệu đánh giá và script đo chỉ số
demo/       cache response LLM cho demo dự phòng
scripts/    script tiện ích
```
