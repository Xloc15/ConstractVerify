"""Phiên trong RAM + thư mục tạm, TTL tính từ lúc tạo phiên, "Xóa ngay" (Kien_truc §3).

Chạy 1 worker (dữ liệu nằm trong RAM của process). Mỗi phiên có khóa riêng để pipeline
cập nhật nguyên tử (compare-and-swap version ở bước confirm).
"""

import contextlib
import os
import secrets
import shutil
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from app.contracts.chat import ChatTurn
from app.contracts.classification import Classification
from app.contracts.errors import AppError
from app.contracts.extraction import ExtractionResult
from app.contracts.ingest import PageSet
from app.contracts.loan import ConfirmEdits, ConfirmedLoanInfo
from app.contracts.rental import RentalConfirmed, RentalExtraction
from app.contracts.report import Report
from app.contracts.session_api import ProgressEvent, StepTiming

from .reading_cache import ReadingCache

TIMINGS_LIMIT = 200
PROGRESS_LIMIT = 200


@dataclass
class Session:
    id: str
    directory: Path
    created_at: datetime
    expires_at: datetime
    lock: threading.RLock = field(default_factory=threading.RLock)
    status: str = "created"
    deleted: bool = False
    owner_id: str | None = None
    contract_type: str = "loan"
    """"loan" | "rental_housing" (ADR 0005); chọn lúc bắt đầu đọc hợp đồng."""
    rental: RentalExtraction | None = None
    rental_confirmed: RentalConfirmed | None = None
    """Người dùng đã đăng nhập tạo/nhận phiên này; None = phiên khách (capability URL)."""
    generation: int = 0
    """Tăng mỗi lần upload: kết quả trích xuất của lượt cũ bị bỏ."""
    upload_hashes: list[str] = field(default_factory=list)
    fixture_case: str | None = None
    """EXTRACTION_MODE=fixture: case khớp với ảnh đã upload."""
    page_set: PageSet | None = None
    extraction: ExtractionResult | None = None
    classification: Classification | None = None
    confirmed: ConfirmedLoanInfo | None = None
    edits: ConfirmEdits | None = None
    draft: ConfirmEdits | None = None
    draft_revision: int = 0
    clause_task: Any = None
    """concurrent.futures.Future của clause_analysis (pipeline quản lý)."""
    clause_key: tuple | None = None
    clause_generation: int = 0
    """Tăng mỗi lần đổi clause_task; dùng làm khóa cache report thay cho id(Future)."""
    report: Report | None = None
    report_key: tuple | None = None
    error: dict | None = None
    reading_cache: ReadingCache = field(default_factory=ReadingCache)
    timings: list[StepTiming] = field(default_factory=list)
    """Thời gian từng bước (A2). Giới hạn TIMINGS_LIMIT bản ghi, xóa cùng phiên."""
    timings_truncated: bool = False
    progress: list[ProgressEvent] = field(default_factory=list)
    """Sự kiện tiến độ của lượt đọc gần nhất (khung "hệ thống đang làm gì"). Chỉ mã và số đo."""
    chat_turns: list[ChatTurn] = field(default_factory=list)
    """Hội thoại của chatbot theo hợp đồng (ADR 0004). Chỉ trong RAM, xóa cùng phiên."""
    chat_report_hash: str | None = None
    """Report.input_hash mà hội thoại đang dựa vào; đổi báo cáo thì xóa hội thoại cũ."""

    def record_timing(
        self, step: str, started_at: datetime, duration_ms: float, error: str | None
    ) -> None:
        with self.lock:
            if self.deleted:
                return
            self.timings.append(
                StepTiming(
                    step=step,
                    started_at=started_at,
                    duration_ms=duration_ms,
                    ok=error is None,
                    error_code=error,
                    generation=self.generation,
                )
            )
            if len(self.timings) > TIMINGS_LIMIT:
                del self.timings[: len(self.timings) - TIMINGS_LIMIT]
                self.timings_truncated = True

    def record_progress(self, code: str, info: dict) -> None:
        """Nhận sự kiện từ luồng đọc (gọi từ nhiều thread khi đọc trang song song)."""
        allowed = ProgressEvent.model_fields.keys() - {"at", "code"}
        data = {k: v for k, v in info.items() if k in allowed and v is not None}
        event = ProgressEvent(at=datetime.now(UTC), code=code, **data)
        with self.lock:
            if self.deleted:
                return
            self.progress.append(event)
            if len(self.progress) > PROGRESS_LIMIT:
                del self.progress[: len(self.progress) - PROGRESS_LIMIT]


class SessionStore:
    def __init__(self, root: Path, ttl_min: int, clock=lambda: datetime.now(UTC)):
        self.root = Path(root)
        self.ttl = timedelta(minutes=ttl_min)
        self.clock = clock
        self._sessions: dict[str, Session] = {}
        self._expired: dict[str, datetime] = {}
        self._lock = threading.Lock()
        # Never recursively delete a configured path on startup. Each process owns a namespace.
        self.root.mkdir(parents=True, exist_ok=True)
        self._purge_stale_instances()
        self.root = self.root / ("instance-" + secrets.token_hex(16))
        self.root.mkdir()

    def _purge_stale_instances(self) -> None:
        """Xóa thư mục `instance-*` do process cũ bỏ lại (crash, kill khi --reload).

        Process đang chạy chạm (utime) thư mục của nó mỗi lần purge_expired, nên chỉ thư mục
        không được chạm quá TTL mới bị coi là rác. Thư mục khác trong root không bị đụng tới.
        """
        cutoff = time.time() - self.ttl.total_seconds()
        for child in self.root.glob("instance-*"):
            try:
                if child.is_dir() and not child.is_symlink() and child.stat().st_mtime < cutoff:
                    shutil.rmtree(child, ignore_errors=True)
            except OSError:
                continue

    def close(self) -> None:
        """Shutdown: hủy mọi phiên và xóa thư mục instance của process này."""
        with self._lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
        for session in sessions:
            self._dispose(session)
        if not self.root.is_symlink():
            shutil.rmtree(self.root, ignore_errors=True)

    def create(self, owner_id: str | None = None) -> Session:
        self.purge_expired()
        sid = secrets.token_urlsafe(24)
        now = self.clock()
        directory = self.root / sid
        directory.mkdir(parents=True)
        session = Session(
            id=sid,
            directory=directory,
            created_at=now,
            expires_at=now + self.ttl,
            owner_id=owner_id,
        )
        with self._lock:
            self._sessions[sid] = session
        return session

    def get(self, sid: str) -> Session:
        self.purge_expired()
        with self._lock:
            session = self._sessions.get(sid)
            expired = sid in self._expired
        if session is None:
            if expired:
                raise AppError("SESSION_EXPIRED", "Phiên đã hết hạn. Hãy bắt đầu lại.")
            raise AppError("SESSION_NOT_FOUND", "Không tìm thấy phiên. Hãy bắt đầu lại.")
        return session

    def delete(self, sid: str) -> None:
        with self._lock:
            session = self._sessions.pop(sid, None)
        if session is None:
            raise AppError("SESSION_NOT_FOUND", "Không tìm thấy phiên. Hãy bắt đầu lại.")
        self._dispose(session)

    def purge_expired(self) -> None:
        now = self.clock()
        with self._lock:
            dead = [s for s in self._sessions.values() if s.expires_at <= now]
            for session in dead:
                del self._sessions[session.id]
                self._expired[session.id] = now
            self._expired = {k: v for k, v in self._expired.items() if now - v < self.ttl}
        for session in dead:
            self._dispose(session)
        with contextlib.suppress(OSError):
            os.utime(self.root)  # đánh dấu instance còn sống (xem _purge_stale_instances)

    def _dispose(self, session: Session) -> None:
        with session.lock:
            session.deleted = True
            session.reading_cache.close()
            session.generation += 1
            task = session.clause_task
            if task is not None:
                task.cancel()
            session.clause_task = None
            session.extraction = session.confirmed = session.report = None
            session.chat_turns = []
        directory = session.directory.resolve()
        if directory.parent == self.root.resolve() and not session.directory.is_symlink():
            shutil.rmtree(directory, ignore_errors=True)

    def __len__(self) -> int:
        return len(self._sessions)
