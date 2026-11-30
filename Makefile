# Chạy từ thư mục gốc repo. Backend dùng uv, frontend dùng npm.
.PHONY: install dev-backend dev-frontend test lint imports types sample-report llm-check llm-models

install:
	cd backend && uv sync
	cd frontend && npm install

dev-backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000 --env-file ../.env

# Liệt kê model mà từng API key trong .env được dùng (không tốn lượt gọi model).
llm-models:
	cd backend && uv run --env-file ../.env python ../scripts/list_models.py

# Gọi thử từng LLM trong VISION_LLM / TEXT_LLM (tốn 2–3 request mỗi mục).
llm-check:
	cd backend && uv run --env-file ../.env python ../scripts/check_llm.py

dev-frontend:
	cd frontend && npm run dev

test:
	cd backend && uv run pytest

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .

imports:
	cd backend && uv run lint-imports

types:
	sh scripts/gen_types.sh

# Báo cáo mẫu cho Trang chủ và /sample (Design.md §9.6). Chạy lại khi contract Report đổi.
sample-report:
	cd backend && uv run python ../scripts/export_sample_report.py
