# Backend FastAPI. Build context = thư mục gốc repo:
#   docker build -f deploy/backend.Dockerfile .
# Bố cục trong image giữ giống repo (/srv/backend/app, /srv/knowledge) để config.REPO_ROOT đúng.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.5.11 /uv /usr/local/bin/uv

# libglib2.0-0: opencv-python-headless cần khi import.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH

WORKDIR /srv/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev

COPY knowledge /srv/knowledge
COPY backend/alembic.ini ./
COPY backend/app ./app

RUN useradd --create-home --uid 1000 app \
    && mkdir -p /srv/sessions \
    && chown app /srv/sessions
USER app

ENV APP_ENV=prod \
    SESSION_DIR=/srv/sessions

EXPOSE 8000
# Đúng 1 worker: phiên phân tích nằm trong RAM của tiến trình (SessionStore).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
