"""Bảng dữ liệu tài khoản và lịch sử (ADR 0004 §3.1). Đổi bảng = thêm migration Alembic mới.

Không có bảng ảnh: đã chốt không lưu ảnh gốc (ADR 0004 §6, câu 3).
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("provider", "provider_subject"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    provider: Mapped[str] = mapped_column(String(16))
    provider_subject: Mapped[str] = mapped_column(String(255))
    email_hash: Mapped[str | None] = mapped_column(String(64))
    """sha256 của email chữ thường. Không lưu email gốc."""
    display_name: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LoginSession(Base):
    """Phiên đăng nhập phía server; cookie chỉ chứa token ngẫu nhiên, DB lưu hash của token."""

    __tablename__ = "login_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Analysis(Base):
    """Một hợp đồng đã lưu vào lịch sử. Nội dung mã hóa (Fernet) ở mức cột."""

    __tablename__ = "analyses"
    __table_args__ = (
        Index("ix_analyses_user_created", "user_id", "created_at"),
        UniqueConstraint("user_id", "report_hash"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    verdict: Mapped[str] = mapped_column(String(32))
    report_hash: Mapped[str] = mapped_column(String(128))
    """Report.input_hash: lưu lại cùng một báo cáo thì trả bản ghi cũ, không tạo bản trùng."""
    rules_version: Mapped[str] = mapped_column(String(64))
    report_enc: Mapped[str] = mapped_column(Text)
    confirmed_enc: Mapped[str | None] = mapped_column(Text)
    clauses_enc: Mapped[str] = mapped_column(Text)
    """Điều khoản đã che dữ liệu cá nhân, đủ để chatbot trích nguồn."""
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(
        ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16))
    content_enc: Mapped[str] = mapped_column(Text)
    citations_enc: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    """Chỉ ghi loại hành động và thời điểm, không có nội dung hợp đồng (ADR 0004 §3.2)."""

    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(String(32), index=True)
    kind: Mapped[str] = mapped_column(String(32))
    """login | save | delete | expire | delete_account"""
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
