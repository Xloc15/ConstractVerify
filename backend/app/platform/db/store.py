"""Truy cập CSDL tài khoản/lịch sử (ADR 0004). Mọi truy vấn lịch sử đều lọc theo `user_id`.

- Phiên đăng nhập: cookie chứa token ngẫu nhiên; DB chỉ lưu sha256(token).
- Nội dung lịch sử (báo cáo, số liệu, điều khoản, chat) mã hóa bằng Fernet trước khi ghi.
- Bản ghi hết hạn (mặc định 90 ngày) không đọc được và bị xóa cứng bởi `purge_expired`.
"""

import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, delete, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.contracts.account import AuthUser, HistoryItem
from app.contracts.chat import ChatTurn
from app.contracts.errors import AppError
from app.contracts.report import Report

from .crypto import Box
from .models import Analysis, AuditEvent, ChatMessage, LoginSession, User

log = logging.getLogger(__name__)
MIGRATIONS = Path(__file__).parent / "migrations"


def _id() -> str:
    return secrets.token_hex(16)


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _utc(value: datetime) -> datetime:
    # SQLite trả datetime không múi giờ dù cột khai báo timezone=True.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        if ":memory:" in url or url in {"sqlite://", "sqlite:///"}:
            engine = create_engine(
                url, connect_args={"check_same_thread": False}, poolclass=StaticPool
            )
        else:
            path = url.split("///", 1)[-1]
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            engine = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def _fk(dbapi_conn, _):  # SQLite tắt khóa ngoại mặc định → bật để xóa dây chuyền
            dbapi_conn.execute("PRAGMA foreign_keys=ON")

        return engine
    return create_engine(url, pool_pre_ping=True)


class Database:
    def __init__(
        self,
        url: str,
        key: str,
        *,
        retention_days: int = 90,
        login_days: int = 30,
        clock=lambda: datetime.now(UTC),
    ):
        self.engine = make_engine(url)
        self._session = sessionmaker(self.engine, expire_on_commit=False)
        self.box = Box(key)
        self.retention_days = retention_days
        self.login_days = login_days
        self.clock = clock

    # ── vòng đời ──
    def migrate(self) -> None:
        cfg = Config()
        cfg.set_main_option("script_location", str(MIGRATIONS))
        with self.engine.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")

    def close(self) -> None:
        self.engine.dispose()

    def _audit(self, db: Session, user_id: str | None, kind: str) -> None:
        db.add(AuditEvent(id=_id(), user_id=user_id, kind=kind, at=self.clock()))

    # ── người dùng + đăng nhập ──
    def upsert_user(
        self, provider: str, subject: str, email: str | None, display_name: str
    ) -> AuthUser:
        name = (display_name or "Bạn").strip()[:80] or "Bạn"
        with self._session.begin() as db:
            user = db.scalar(
                select(User).where(User.provider == provider, User.provider_subject == subject)
            )
            if user is None:
                user = User(
                    id=_id(),
                    provider=provider,
                    provider_subject=subject,
                    email_hash=_sha(email.strip().lower()) if email else None,
                    display_name=name,
                    created_at=self.clock(),
                )
                db.add(user)
            else:
                user.display_name = name
            self._audit(db, user.id, "login")
            return AuthUser(id=user.id, display_name=user.display_name, provider=user.provider)

    def create_login(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        now = self.clock()
        with self._session.begin() as db:
            db.add(
                LoginSession(
                    token_hash=_sha(token),
                    user_id=user_id,
                    created_at=now,
                    expires_at=now + timedelta(days=self.login_days),
                )
            )
        return token

    def user_for_token(self, token: str | None) -> AuthUser | None:
        if not token:
            return None
        with self._session() as db:
            row = db.execute(
                select(User, LoginSession.expires_at)
                .join(LoginSession, LoginSession.user_id == User.id)
                .where(LoginSession.token_hash == _sha(token))
            ).first()
        if row is None or _utc(row[1]) <= self.clock():
            return None
        user = row[0]
        return AuthUser(id=user.id, display_name=user.display_name, provider=user.provider)

    def logout(self, token: str | None) -> None:
        if token:
            with self._session.begin() as db:
                db.execute(delete(LoginSession).where(LoginSession.token_hash == _sha(token)))

    def delete_user(self, user_id: str) -> None:
        """Xóa tài khoản = xóa mọi lịch sử, chat, phiên đăng nhập (ADR 0004 §3.2)."""
        with self._session.begin() as db:
            ids = select(Analysis.id).where(Analysis.user_id == user_id)
            db.execute(delete(ChatMessage).where(ChatMessage.analysis_id.in_(ids)))
            db.execute(delete(Analysis).where(Analysis.user_id == user_id))
            db.execute(delete(LoginSession).where(LoginSession.user_id == user_id))
            db.execute(delete(User).where(User.id == user_id))
            self._audit(db, user_id, "delete_account")

    # ── lịch sử ──
    def _item(self, row: Analysis) -> HistoryItem:
        return HistoryItem(
            id=row.id,
            title=row.title,
            verdict=row.verdict,
            created_at=_utc(row.created_at),
            expires_at=_utc(row.expires_at),
        )

    def _owned(self, db: Session, user_id: str, analysis_id: str) -> Analysis:
        row = db.scalar(
            select(Analysis).where(
                Analysis.id == analysis_id,
                Analysis.user_id == user_id,
                Analysis.expires_at > self.clock(),
            )
        )
        if row is None:
            # Không phân biệt "không có" với "của người khác": không lộ sự tồn tại của bản ghi.
            raise AppError("HISTORY_NOT_FOUND", "Không tìm thấy hợp đồng này trong lịch sử.")
        return row

    def save_analysis(
        self,
        user_id: str,
        *,
        title: str,
        report: Report,
        confirmed: dict | None,
        clauses: list[dict],
    ) -> HistoryItem:
        now = self.clock()
        with self._session.begin() as db:
            existing = db.scalar(
                select(Analysis).where(
                    Analysis.user_id == user_id, Analysis.report_hash == report.input_hash
                )
            )
            if existing is not None and _utc(existing.expires_at) > now:
                return self._item(existing)
            if existing is not None:
                db.delete(existing)
                db.flush()
            row = Analysis(
                id=_id(),
                user_id=user_id,
                title=title[:200],
                verdict=str(report.verdict),
                report_hash=report.input_hash,
                rules_version=report.provenance.rules_version if report.provenance else "",
                report_enc=self.box.seal(report.model_dump(mode="json")),
                confirmed_enc=self.box.seal(confirmed) if confirmed is not None else None,
                clauses_enc=self.box.seal(clauses),
                created_at=now,
                expires_at=now + timedelta(days=self.retention_days),
            )
            db.add(row)
            self._audit(db, user_id, "save")
            return self._item(row)

    def list_analyses(self, user_id: str) -> list[HistoryItem]:
        with self._session() as db:
            rows = db.scalars(
                select(Analysis)
                .where(Analysis.user_id == user_id, Analysis.expires_at > self.clock())
                .order_by(Analysis.created_at.desc())
            ).all()
        return [self._item(r) for r in rows]

    def get_analysis(self, user_id: str, analysis_id: str):
        """(HistoryItem, Report, confirmed dict | None, clauses list)."""
        with self._session() as db:
            row = self._owned(db, user_id, analysis_id)
        return (
            self._item(row),
            Report.model_validate(self.box.open(row.report_enc)),
            self.box.open(row.confirmed_enc) if row.confirmed_enc else None,
            self.box.open(row.clauses_enc),
        )

    def delete_analysis(self, user_id: str, analysis_id: str) -> None:
        with self._session.begin() as db:
            row = self._owned(db, user_id, analysis_id)
            db.execute(delete(ChatMessage).where(ChatMessage.analysis_id == row.id))
            db.delete(row)
            self._audit(db, user_id, "delete")

    def purge_expired(self) -> int:
        now = self.clock()
        with self._session.begin() as db:
            rows = db.execute(
                select(Analysis.id, Analysis.user_id).where(Analysis.expires_at <= now)
            ).all()
            if rows:
                ids = [r[0] for r in rows]
                db.execute(delete(ChatMessage).where(ChatMessage.analysis_id.in_(ids)))
                db.execute(delete(Analysis).where(Analysis.id.in_(ids)))
                for _, user_id in rows:
                    self._audit(db, user_id, "expire")
            db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
        if rows:
            log.info("history_purged count=%d", len(rows))
        return len(rows)

    # ── chat trên bản ghi lịch sử ──
    def chat_turns(self, user_id: str, analysis_id: str) -> list[ChatTurn]:
        with self._session() as db:
            self._owned(db, user_id, analysis_id)
            rows = db.scalars(
                select(ChatMessage)
                .where(ChatMessage.analysis_id == analysis_id)
                .order_by(ChatMessage.created_at, ChatMessage.id)
            ).all()
        return [
            ChatTurn(
                role=r.role,
                content=self.box.open(r.content_enc),
                citations=self.box.open(r.citations_enc),
                outcome=r.outcome,
                created_at=_utc(r.created_at),
            )
            for r in rows
        ]

    def add_chat_turns(self, user_id: str, analysis_id: str, turns: list[ChatTurn]) -> None:
        with self._session.begin() as db:
            self._owned(db, user_id, analysis_id)
            for i, turn in enumerate(turns):
                db.add(
                    ChatMessage(
                        id=_id(),
                        analysis_id=analysis_id,
                        role=turn.role,
                        content_enc=self.box.seal(turn.content),
                        citations_enc=self.box.seal(
                            [c.model_dump(mode="json") for c in turn.citations]
                        ),
                        outcome=turn.outcome,
                        # Giữ thứ tự hỏi → đáp khi hai bản ghi cùng thời điểm.
                        created_at=turn.created_at + timedelta(microseconds=i),
                    )
                )
