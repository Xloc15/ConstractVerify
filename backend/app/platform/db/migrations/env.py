"""Alembic env: chạy tự động lúc khởi động (platform/db/store.py) hoặc bằng CLI
(`cd backend && alembic upgrade head`, đọc DATABASE_URL)."""

from alembic import context
from sqlalchemy import create_engine

from app.platform.db.models import Base

config = context.config
connection = config.attributes.get("connection")


def run(conn) -> None:
    # render_as_batch: SQLite không ALTER được nhiều thứ; batch mode tạo bảng mới rồi chép dữ liệu.
    context.configure(connection=conn, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


if connection is not None:
    run(connection)
else:
    from app.config import settings

    with create_engine(settings.database_url).connect() as conn:
        run(conn)
