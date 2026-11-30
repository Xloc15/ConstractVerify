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

Hướng dẫn Gemini Free Tier và vị trí đặt key: [GEMINI_SETUP.md](docs/GEMINI_SETUP.md).
Windows có thể chạy `./scripts/run_backend.ps1` để backend nạp `.env` tự động.

Pipeline/storage và backend phân tích đã được tích hợp. Xem
[HUNG_COMPLETION.md](docs/HUNG_COMPLETION.md) để biết trạng thái intake mới,
các giới hạn và phần cần nghiệm thu. Mặc định dùng fixture/fake; ảnh tùy ý cần
cấu hình real cùng API key/model. ReportScreen hiện vẫn cần Lộc hoàn thiện.

Yêu cầu: Python ≥ 3.12 và [uv](https://docs.astral.sh/uv/), Node ≥ 20.

```bash
cp .env.example .env
make install
make dev-backend    # http://localhost:8000/api/health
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

Giới hạn upload hiện tại (30/11/2026): tối đa 10 tệp, tổng 10 trang, tổng 10 MiB mỗi lượt. Backend dùng chung contracts/upload_limits.py, UI đọc GET /api/config.
