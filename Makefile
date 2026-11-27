# Chạy từ thư mục gốc repo. Backend dùng uv, frontend dùng npm.
.PHONY: install dev-backend dev-frontend test lint imports types

install:
	cd backend && uv sync
	cd frontend && npm install

dev-backend:
	cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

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
