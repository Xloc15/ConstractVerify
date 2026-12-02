"""Máy trạng thái phiên và điều phối luồng: NƠI DUY NHẤT biết thứ tự các module (Kien_truc §3).

ingest → extraction → classify ─┬─► (nền) clause_analysis
                                └─► confirm → rule_engine → aggregate → explain → output_guard

Cài đặt port `contracts/intake_api.py::IntakePipeline` cho route của Hưng, cộng thêm
report/retry/dev cho route của Lộc.
"""

import hashlib
import json
import logging
import re
import traceback
from concurrent.futures import CancelledError, Executor, Future
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.contracts.calc import CalculationResult
from app.contracts.chat import ChatAnswer, ChatHistory, ChatTurn
from app.contracts.classification import Classification
from app.contracts.enums import BranchStatus, LenderKind, Scope
from app.contracts.errors import AppError
from app.contracts.extraction import Clause, ExtractionResult
from app.contracts.finding import Finding
from app.contracts.ingest import UploadedFile
from app.contracts.intake_api import IntakeSnapshot, UploadPayload
from app.contracts.loan import ConfirmEdits, ConfirmedLoanInfo
from app.contracts.rental import (
    RentalEdits,
    RentalExtraction,
    RentalFieldSpec,
    RentalSnapshot,
)
from app.contracts.report import AggregatedResult, Report
from app.contracts.review import ClauseReviewResult
from app.contracts.session_api import (
    DevAnalyzeRequest,
    DevAnalyzeResponse,
    SessionProgress,
    SessionTimings,
)
from app.modules.aggregate import service as aggregate
from app.modules.chat import service as chat
from app.modules.classify import service as classify
from app.modules.clause_analysis import service as clause_analysis
from app.modules.confirm import service as confirm
from app.modules.explain import service as explain
from app.modules.extraction import service as extraction_module
from app.modules.extraction.pii import redact
from app.modules.ingest import service as ingest
from app.modules.output_guard import service as output_guard
from app.modules.rental import service as rental_module
from app.modules.rule_engine import service as rule_engine
from app.platform.knowledge.models import KnowledgeBase
from app.platform.llm.budget import progress_sink
from app.platform.llm.fake import FakeLLM
from app.platform.observability.logging import TimingSink, timed
from app.platform.storage.sessions import Session, SessionStore

from .fixtures import FixtureCatalog

log = logging.getLogger(__name__)

HISTORY_VERDICT = {
    "safe": "An toàn theo dữ liệu đã kiểm tra",
    "caution": "Cần cân nhắc",
    "high_risk": "Rủi ro cao",
    "insufficient": "Chưa đủ căn cứ",
}
"""Nhãn kết luận trong tiêu đề bản ghi lịch sử (khớp ReportScreen)."""
EMPTY_CLAUSES = {"findings": []}


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fake_clause_llm(response: dict | None) -> FakeLLM:
    """FakeLLM cho LLM #2; tên model gồm hash của response để cache không lẫn giữa các case."""
    payload = response if response is not None else EMPTY_CLAUSES
    tag = _digest(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode())[:12]
    return FakeLLM({"ClauseAnalysisOutput": payload}, model=f"fake-clause:{tag}")


class Pipeline:
    def __init__(
        self,
        *,
        kb: KnowledgeBase,
        store: SessionStore,
        executor: Executor,
        catalog: FixtureCatalog,
        extraction_mode: str = "fixture",
        provider: str = "fake",
        vision_llm=None,
        clause_llm=None,
        explain_llm=None,
        chat_llm=None,
        clause_timeout_s: float = 25,
        chat_max_questions: int = 20,
        extraction_config=None,
    ):
        self.kb = kb
        self.store = store
        self.executor = executor
        self.catalog = catalog
        self.extraction_config = extraction_config
        self.extraction_mode = extraction_mode
        self.provider = provider
        self.vision_llm = vision_llm
        self.clause_llm = clause_llm
        self.explain_llm = explain_llm
        self.clause_timeout_s = clause_timeout_s
        self.chat_llm = chat_llm
        self.chat_max_questions = chat_max_questions

    # ── Port cho route của Hưng (IntakePipeline) ──

    def upload(self, session_id: str, files: list[UploadPayload], order: list[int]):
        session = self.store.get(session_id)
        with session.lock:
            session.generation += 1
            self._reset(session)
            folder = session.directory / f"upload-{session.generation}"
            folder.mkdir(parents=True)
            uploaded, digests = [], []
            for index, payload in enumerate(files):
                suffix = re.sub(r"[^a-z0-9.]", "", Path(payload.filename).suffix.lower())[:8]
                path = folder / f"file{index}{suffix}"
                path.write_bytes(payload.content)
                uploaded.append(UploadedFile(path=str(path), name=payload.filename))
                digests.append(_digest(payload.content))
            try:
                with timed(log, "ingest", session.id, session.record_timing):
                    page_set = ingest.run(uploaded, order)
            except AppError as exc:
                session.status, session.error = "failed", {"code": exc.code}
                raise
            session.page_set = page_set
            session.upload_hashes = [digests[i] for i in order]
            session.status = "uploaded"
            return self._snapshot(session)

    def extract(self, session_id: str, lender_kind: LenderKind, contract_type: str = "loan"):
        if contract_type not in {"loan", "rental_housing"}:
            raise AppError("CONTRACT_TYPE_INVALID", "Loại hợp đồng chưa được hỗ trợ.")
        session = self.store.get(session_id)
        with session.lock:
            if session.status == "extracting":
                raise AppError(
                    "EXTRACTION_IN_PROGRESS", "Hợp đồng vẫn đang được đọc. Hãy chờ rồi thử lại."
                )
            if session.page_set is None:
                raise AppError("SESSION_NO_PAGES", "Hãy tải ảnh hợp đồng trước.")
            session.generation += 1
            generation, pages, digests = session.generation, session.page_set, session.upload_hashes
            self._reset(session, keep_pages=True)
            session.status = "extracting"
            session.progress = []
            session.contract_type = contract_type

        def report(code: str, info: dict) -> None:
            # Lượt đọc cũ (đã bị upload mới thay thế) không được ghi vào tiến độ lượt mới.
            if generation == session.generation:
                session.record_progress(code, info)

        case = rental = None
        try:
            with (
                progress_sink(report),
                timed(log, "extraction", session.id, session.record_timing),
            ):
                if contract_type == "rental_housing":
                    rental = self._read_rental(pages, session)
                elif self.extraction_mode == "fixture":
                    case = self.catalog.match(digests)
                    extraction = ExtractionResult.model_validate(
                        self.catalog.require(case, "extraction.json")
                    )
                else:
                    if self.vision_llm is None:
                        raise AppError(
                            "VISION_NOT_CONFIGURED",
                            "Chưa cấu hình dịch vụ đọc ảnh (VISION_LLM và API key trong .env).",
                        )
                    extraction = extraction_module.run(
                        pages,
                        self.vision_llm,
                        self.kb,
                        config=self.extraction_config,
                        facts_llm=self.clause_llm,
                        cache=session.reading_cache,
                    )
            if rental is None:
                report("classify", {})
                with timed(log, "classify", session.id, session.record_timing):
                    classification = classify.run(extraction, lender_kind, self.kb)
        except AppError as exc:
            report("failed", {"error_code": exc.code})
            with session.lock:
                if generation == session.generation:
                    session.status, session.error = "failed", {"code": exc.code}
            raise
        except Exception as exc:
            token = uuid4().hex
            trace_id = "err_" + "_".join(token[i : i + 4] for i in (0, 4, 8))
            frames = [
                {"file": Path(frame.filename).name, "line": frame.lineno, "function": frame.name}
                for frame in traceback.extract_tb(exc.__traceback__)[-12:]
            ]
            log.error(
                "extraction_internal_failed trace=%s exception=%s frames=%s",
                trace_id,
                type(exc).__name__,
                json.dumps(frames),
            )
            # A bad provider payload must not leave the session stuck in extracting.
            report("failed", {"error_code": "EXTRACTION_INTERNAL_ERROR"})
            with session.lock:
                if generation == session.generation:
                    session.status, session.error = (
                        "failed",
                        {"code": "EXTRACTION_INTERNAL_ERROR", "trace_id": trace_id},
                    )
            raise AppError(
                "EXTRACTION_INTERNAL_ERROR",
                "Không xử lý được kết quả đọc ảnh. Dữ liệu chưa được xác nhận. "
                f"Mã chẩn đoán: {trace_id}. Hãy giữ mã này để kiểm tra lỗi.",
                {"trace_id": trace_id},
            ) from None
        with session.lock:
            if session.deleted or generation != session.generation:
                raise AppError("SESSION_STALE", "Ảnh đã thay đổi trong lúc đọc. Hãy thử lại.")
            if rental is not None:
                session.rental, session.status = rental, "ready"
                session.record_progress("done", {})
                self._start_rental_review(session)
                return self._snapshot(session)
            session.extraction, session.classification = extraction, classification
            session.fixture_case = case
            session.record_progress("done", {})
            session.status = (
                "out_of_scope" if classification.scope is Scope.OUT_OF_SCOPE else "ready"
            )
            self._start_clause(session)
            return self._snapshot(session)

    def snapshot(self, session_id: str):
        session = self.store.get(session_id)
        with session.lock:
            return self._snapshot(session)

    # ── Hợp đồng thuê nhà ở (ADR 0005) ──
    def _read_rental(self, pages, session: Session) -> RentalExtraction:
        """Đọc trang (dùng chung với hợp đồng vay) rồi trích trường thuê nhà qua TEXT_LLM."""
        if self.vision_llm is None or self.clause_llm is None:
            raise AppError(
                "LLM_NOT_CONFIGURED",
                "Hợp đồng thuê nhà cần dịch vụ AI (VISION_LLM và TEXT_LLM trong .env).",
            )
        clauses, readings, _ = extraction_module.read_clauses(
            pages,
            self.vision_llm,
            self.kb,
            config=self.extraction_config,
            cache=session.reading_cache,
        )
        return rental_module.extract(
            clauses, self.clause_llm, self.kb, chosen="rental_housing", page_readings=readings
        )

    def _start_rental_review(self, session: Session) -> None:
        """AI rà soát bẫy điều khoản chạy nền ngay sau khi đọc xong (như hợp đồng vay)."""
        self._cancel_clause(session)
        if session.rental is None or session.deleted:
            return
        llm, clauses, generation, sid = (
            self.clause_llm,
            session.rental.clauses,
            session.generation,
            session.id,
        )

        def job():
            with session.lock:
                if session.deleted or generation != session.generation:
                    raise AppError("SESSION_STALE", "Phiên đã thay đổi hoặc bị xóa.")
            if llm is None:
                raise AppError("LLM_NOT_CONFIGURED", "Chưa cấu hình LLM phân tích điều khoản.")
            with timed(log, "clause_analysis", sid, session.record_timing):
                return rental_module.review(clauses, llm, self.kb)

        session.clause_task, session.clause_key = self.executor.submit(job), ("rental",)
        session.clause_generation += 1

    def _rental_snapshot(self, session: Session) -> RentalSnapshot:
        if session.status == "created":
            raise AppError("SESSION_NO_PAGES", "Hãy tải ảnh hợp đồng trước.")
        if session.contract_type != "rental_housing":
            raise AppError("CONTRACT_TYPE_MISMATCH", "Phiên này không phải hợp đồng thuê nhà.")
        pages = session.page_set.pages if session.page_set else []
        return RentalSnapshot(
            session_id=session.id,
            status=session.status if session.status != "out_of_scope" else "ready",
            extraction=session.rental,
            confirmed=session.rental_confirmed,
            page_urls=[f"/api/sessions/{session.id}/pages/{p.page_no}/image" for p in pages],
            page_quality=[p.quality for p in pages],
            field_specs=[
                RentalFieldSpec(path=f.path, label=f.label, kind=f.kind, required=f.required)
                for f in (self.kb.rental.fields if self.kb.rental else [])
            ],
        )

    def rental_snapshot(self, session_id: str) -> RentalSnapshot:
        session = self.store.get(session_id)
        with session.lock:
            return self._rental_snapshot(session)

    def confirm_rental(self, session_id: str, edits: RentalEdits) -> RentalSnapshot:
        session = self.store.get(session_id)
        with session.lock:
            if session.contract_type != "rental_housing" or session.rental is None:
                raise AppError("CONFIRM_NOT_READY", "Chưa có dữ liệu hợp đồng thuê để xác nhận.")
            current = session.rental_confirmed
            if (
                edits.based_on_version is not None
                and current is not None
                and edits.based_on_version != current.version
            ):
                raise AppError("CONFIRM_CONFLICT", "Số liệu đã được xác nhận ở nơi khác.")
            with timed(log, "confirm", session.id, session.record_timing):
                confirmed = rental_module.confirm(
                    session.rental,
                    edits,
                    self.kb,
                    version=(current.version + 1) if current else 1,
                )
            session.rental_confirmed = confirmed
            session.status, session.report, session.report_key = "confirmed", None, None
            if session.clause_task is None:
                self._start_rental_review(session)
            return self._rental_snapshot(session)

    def _rental_report(self, session: Session) -> Report:
        with session.lock:
            extraction, confirmed = session.rental, session.rental_confirmed
            task, clause_gen = session.clause_task, session.clause_generation
            if extraction is None or confirmed is None:
                raise AppError("REPORT_NOT_READY", "Hãy xác nhận số liệu trước khi xem kết quả.")
            key = ("rental", confirmed.hash, clause_gen)
            if session.report is not None and session.report_key == key:
                return session.report
        sink = session.record_timing
        with timed(log, "report", session.id, sink):
            with timed(log, "clause_wait", session.id, sink):
                result, status = self._clause(task)
            report = rental_module.build_report(confirmed, extraction, result, status, self.kb)
        with session.lock:
            current = (
                "rental",
                session.rental_confirmed.hash if session.rental_confirmed else None,
                session.clause_generation,
            )
            if session.deleted or current != key:
                raise AppError("SESSION_STALE", "Kết quả đã thay đổi. Hãy tải lại báo cáo.")
            if status is not BranchStatus.TIMEOUT:
                session.report, session.report_key = report, key
        return report

    def save_draft(self, session_id: str, edits: ConfirmEdits, revision: int):
        session = self.store.get(session_id)
        with session.lock:
            if (
                session.extraction is None
                or edits.extraction_id != session.extraction.extraction_id
            ):
                raise AppError(
                    "CONFIRM_EXTRACTION_STALE", "Dữ liệu trích xuất đã đổi. Hãy tải lại."
                )
            if revision != session.draft_revision or edits.based_on_version != (
                session.confirmed.version if session.confirmed else None
            ):
                raise AppError(
                    "CONFIRM_VERSION_CONFLICT",
                    "Phiên đã được sửa ở nơi khác. Hãy tải bản mới trước khi tiếp tục.",
                )
            session.draft = edits.model_copy(deep=True)
            session.draft_revision += 1
            return self._snapshot(session)

    def review(self, session_id: str, edits: ConfirmEdits):
        """Hưng review port: read-only, uses the same session lock/version as confirm."""
        session = self.store.get(session_id)
        with session.lock:
            if session.extraction is None or session.classification is None:
                raise AppError("CONFIRM_NOT_READY", "Chưa có dữ liệu trích xuất.")
            classification = session.classification
            if (
                edits.lender_kind is not None
                and edits.lender_kind != classification.lender_kind_user
            ):
                classification = classify.run(session.extraction, edits.lender_kind, self.kb)
            if classification.scope == "out_of_scope":
                from app.contracts.confirmation import ConfirmView

                return ConfirmView(
                    extraction_id=session.extraction.extraction_id,
                    pending_count=0,
                    pending=[],
                    fields=[],
                    scope="out_of_scope",
                    scope_explanations=list(classification.reason_explanations),
                )
            return confirm.run(
                session.extraction, classification, edits, session.confirmed, preview=True
            )

    def confirm(self, session_id: str, edits: ConfirmEdits):
        session = self.store.get(session_id)
        with session.lock:
            if session.extraction is None or session.classification is None:
                raise AppError("CONFIRM_NOT_READY", "Chưa có dữ liệu trích xuất để xác nhận.")
            classification = session.classification
            if (
                edits.lender_kind is not None
                and edits.lender_kind != classification.lender_kind_user
            ):
                classification = classify.run(session.extraction, edits.lender_kind, self.kb)
                if classification.scope is Scope.OUT_OF_SCOPE:
                    session.classification, session.confirmed = classification, None
                    session.status, session.report = "out_of_scope", None
                    self._start_clause(session)
                    return self._snapshot(session)
            # Kiểm version trong khóa phiên = compare-and-swap (HUNG_HANDOFF §4).
            with timed(log, "confirm", session.id, session.record_timing):
                confirmed = confirm.run(
                    session.extraction, classification, edits, session.confirmed
                )
            session.draft = None
            session.draft_revision += 1
            session.classification, session.confirmed, session.edits = (
                classification,
                confirmed,
                edits,
            )
            session.status, session.report, session.report_key = "confirmed", None, None
            self._start_clause(session)  # chỉ chạy lại khi rule_set/lender_kind đổi
            return self._snapshot(session)

    # ── Báo cáo (route của Lộc) ──

    def report(self, session_id: str) -> Report:
        session = self.store.get(session_id)
        if session.contract_type == "rental_housing":
            return self._rental_report(session)
        with session.lock:
            extraction, classification = session.extraction, session.classification
            confirmed, task = session.confirmed, session.clause_task
            clause_gen = session.clause_generation
            if classification is None or extraction is None:
                raise AppError("REPORT_NOT_READY", "Chưa có kết quả trích xuất.")
            out_of_scope = classification.scope is Scope.OUT_OF_SCOPE
            if not out_of_scope and confirmed is None:
                raise AppError("REPORT_NOT_READY", "Hãy xác nhận số liệu trước khi xem kết quả.")
            key = (classification.input_hash, confirmed.hash if confirmed else None, clause_gen)
            if session.report is not None and session.report_key == key:
                return session.report
        sink = session.record_timing
        with timed(log, "report", session.id, sink):
            if out_of_scope:
                findings, status = None, BranchStatus.SKIPPED
            else:
                # Thời gian người dùng thực sự phải chờ nhánh nền (đã chạy song song lúc confirm).
                with timed(log, "clause_wait", session.id, sink):
                    findings, status = self._clause(task)
            _, _, report = self.analyze(
                extraction, classification, confirmed, findings, status, session.id, sink
            )
        with session.lock:
            # Chỉ lưu nếu dữ liệu chưa đổi trong lúc chờ nhánh nền; timeout thì không lưu.
            current = (
                session.classification.input_hash if session.classification else None,
                session.confirmed.hash if session.confirmed else None,
                session.clause_generation,
            )
            if session.deleted or current != key:
                raise AppError("SESSION_STALE", "Kết quả đã thay đổi. Hãy tải lại báo cáo.")
            if status is not BranchStatus.TIMEOUT:
                session.report, session.report_key = report, key
        return report

    def retry_report(self, session_id: str) -> Report:
        session = self.store.get(session_id)
        with session.lock:
            session.report, session.report_key, session.clause_key = None, None, None
            if session.contract_type == "rental_housing":
                self._start_rental_review(session)
            else:
                self._start_clause(session)
        return self.report(session_id)

    def analyze(
        self,
        extraction: ExtractionResult,
        classification: Classification,
        confirmed: ConfirmedLoanInfo | None,
        clause_findings: ClauseReviewResult | list[Finding] | None,
        clause_status: BranchStatus,
        session_id: str | None = None,
        sink: TimingSink | None = None,
    ) -> tuple[CalculationResult | None, AggregatedResult, Report]:
        if classification.scope is Scope.OUT_OF_SCOPE:
            aggregated = aggregate.run([], None, None, classification, extraction, self.kb)
            draft = explain.run(aggregated, None, self.kb, None)
            return None, aggregated, output_guard.run(draft, aggregated, None, None, self.kb)
        with timed(log, "rule_engine", session_id, sink):
            calc, rule_findings = rule_engine.run(confirmed, classification, self.kb)
        with timed(log, "aggregate", session_id, sink):
            aggregated = aggregate.run(
                rule_findings,
                clause_findings,
                calc,
                classification,
                extraction,
                self.kb,
                clause_status=clause_status,
            )
        with timed(log, "explain", session_id, sink):
            draft = explain.run(aggregated, calc, self.kb, self.explain_llm)
        with timed(log, "output_guard", session_id, sink):
            report = output_guard.run(draft, aggregated, calc, confirmed, self.kb)
        return calc, aggregated, report

    # ── Chatbot theo hợp đồng (ADR 0004) ──

    def _questions_left(self, session: Session) -> int:
        asked = sum(t.role == "user" for t in session.chat_turns)
        return max(self.chat_max_questions - asked, 0)

    def chat_history(self, session_id: str) -> ChatHistory:
        session = self.store.get(session_id)
        with session.lock:
            return ChatHistory(
                session_id=session.id,
                turns=list(session.chat_turns),
                questions_left=self._questions_left(session),
            )

    def chat(self, session_id: str, message: str) -> ChatAnswer:
        """Trả lời một câu hỏi dựa trên báo cáo hiện tại của phiên (tính báo cáo nếu chưa có)."""
        session = self.store.get(session_id)
        with session.lock:
            if self._questions_left(session) <= 0:
                raise AppError(
                    "CHAT_LIMIT_REACHED",
                    "Bạn đã dùng hết số câu hỏi cho hợp đồng này.",
                    {"limit": self.chat_max_questions},
                )
            extraction = session.extraction
        if self.chat_llm is None:
            raise AppError("LLM_NOT_CONFIGURED", "Chưa cấu hình dịch vụ AI cho trợ lý hỏi đáp.")
        report = self.report(session_id)  # REPORT_NOT_READY nếu chưa xác nhận số liệu
        with session.lock:
            if session.chat_report_hash != report.input_hash:
                # Báo cáo đã đổi (sửa số liệu, đổi loại bên cho vay): hội thoại cũ không còn đúng.
                session.chat_turns, session.chat_report_hash = [], report.input_hash
            history, confirmed = list(session.chat_turns), session.confirmed
            clauses = (
                session.rental.clauses
                if session.contract_type == "rental_housing" and session.rental
                else extraction.clauses
                if extraction
                else []
            )
        with timed(log, "chat", session.id, session.record_timing):
            answer, citations, outcome = chat.run(
                message,
                history,
                report,
                confirmed,
                clauses,
                self.kb,
                self.chat_llm,
            )
        now = datetime.now(UTC)
        with session.lock:
            if session.deleted or session.chat_report_hash != report.input_hash:
                raise AppError(
                    "SESSION_STALE", "Hợp đồng đã thay đổi trong lúc trả lời. Hãy hỏi lại."
                )
            session.chat_turns += [
                ChatTurn(role="user", content=message, created_at=now),
                ChatTurn(
                    role="assistant",
                    content=answer,
                    citations=citations,
                    outcome=outcome,
                    created_at=now,
                ),
            ]
            return ChatAnswer(
                answer=answer,
                citations=citations,
                outcome=outcome,
                questions_left=self._questions_left(session),
                report_input_hash=report.input_hash,
            )

    # ── Lịch sử (ADR 0004 bước 3–5): pipeline chỉ chuẩn bị dữ liệu, API ghi vào CSDL ──
    def claim(self, session_id: str, user_id: str) -> None:
        """Gắn phiên khách với người vừa đăng nhập; phiên của người khác → coi như không có."""
        session = self.store.get(session_id)
        with session.lock:
            if session.owner_id is None:
                session.owner_id = user_id
            elif session.owner_id != user_id:
                raise AppError("SESSION_NOT_FOUND", "Không tìm thấy phiên. Hãy bắt đầu lại.")

    def history_record(self, session_id: str) -> dict:
        """Dữ liệu để lưu: báo cáo hiện tại, số liệu đã xác nhận, điều khoản ĐÃ CHE dữ liệu cá
        nhân. Không có ảnh (ADR 0004 §6 câu 3). Báo cáo phải tính xong mới lưu được."""
        report = self.report(session_id)  # REPORT_NOT_READY nếu chưa xác nhận số liệu
        session = self.store.get(session_id)
        with session.lock:
            extraction, confirmed = session.extraction, session.confirmed
            rental, rental_confirmed = session.rental, session.rental_confirmed
        patterns = self.kb.intake.pii_patterns
        source = rental.clauses if rental else extraction.clauses if extraction else []
        clauses = [redact(c.model_dump(mode="json"), patterns) for c in source]
        verdict = HISTORY_VERDICT.get(str(report.verdict), "")
        if report.contract_type == "rental_housing":
            rent = report.rental.monthly_rent if report.rental else None
            title = (
                f"Hợp đồng thuê nhà {rent:,} đ/tháng".replace(",", ".")
                if rent
                else "Hợp đồng thuê nhà"
            ) + (f" · {verdict}" if verdict else "")
            return {
                "title": title,
                "report": report,
                "confirmed": rental_confirmed.model_dump(mode="json") if rental_confirmed else None,
                "clauses": clauses,
            }
        principal = confirmed.principal_stated.value if confirmed else None
        title = (
            f"Hợp đồng vay {principal:,} đ".replace(",", ".") if principal else "Hợp đồng vay"
        ) + (f" · {verdict}" if verdict else "")
        return {
            "title": title,
            "report": report,
            "confirmed": confirmed.model_dump(mode="json") if confirmed else None,
            "clauses": clauses,
        }

    def chat_on_record(
        self, message: str, history: list[ChatTurn], report: Report, confirmed, clauses
    ) -> tuple[list[ChatTurn], ChatAnswer]:
        """Chatbot trên bản ghi lịch sử: cùng module chat, cùng kiểm nguồn/số như phiên khách."""
        asked = sum(t.role == "user" for t in history)
        if asked >= self.chat_max_questions:
            raise AppError(
                "CHAT_LIMIT_REACHED",
                "Bạn đã dùng hết số câu hỏi cho hợp đồng này.",
                {"limit": self.chat_max_questions},
            )
        if self.chat_llm is None:
            raise AppError("LLM_NOT_CONFIGURED", "Chưa cấu hình dịch vụ AI cho trợ lý hỏi đáp.")
        answer, citations, outcome = chat.run(
            message,
            history,
            report,
            # Hợp đồng thuê: số liệu đã nằm trong report.rental; không ép vào ConfirmedLoanInfo.
            ConfirmedLoanInfo.model_validate(confirmed)
            if confirmed and report.contract_type == "loan"
            else None,
            [Clause.model_validate(c) for c in clauses],
            self.kb,
            self.chat_llm,
        )
        now = datetime.now(UTC)
        turns = [
            ChatTurn(role="user", content=message, created_at=now),
            ChatTurn(
                role="assistant",
                content=answer,
                citations=citations,
                outcome=outcome,
                created_at=now,
            ),
        ]
        result = ChatAnswer(
            answer=answer,
            citations=citations,
            outcome=outcome,
            questions_left=max(self.chat_max_questions - asked - 1, 0),
            report_input_hash=report.input_hash,
        )
        return turns, result

    def questions_left(self, history: list[ChatTurn]) -> int:
        return max(self.chat_max_questions - sum(t.role == "user" for t in history), 0)

    def timings(self, session_id: str) -> SessionTimings:
        session = self.store.get(session_id)
        with session.lock:
            return SessionTimings(
                session_id=session.id,
                status=session.status,
                steps=list(session.timings),
                truncated=session.timings_truncated,
            )

    def progress(self, session_id: str) -> SessionProgress:
        session = self.store.get(session_id)
        with session.lock:
            return SessionProgress(
                session_id=session.id,
                status=session.status,
                generation=session.generation,
                server_time=datetime.now(UTC),
                events=list(session.progress),
            )

    def page_image(self, session_id: str, page_no: int) -> Path:
        session = self.store.get(session_id)
        with session.lock:
            pages = session.page_set.pages if session.page_set else []
        for page in pages:
            if page.page_no == page_no:
                path = Path(page.image_path).resolve()
                if session.directory.resolve() in path.parents and path.is_file():
                    return path
        raise AppError("PAGE_NOT_FOUND", "Không tìm thấy trang này.")

    # ── /dev (APP_ENV=dev) ──

    def dev_analyze(self, request: DevAnalyzeRequest) -> DevAnalyzeResponse:
        expected, case = None, request.case_id
        if case:
            extraction = ExtractionResult.model_validate(
                self.catalog.require(case, "extraction.json")
            )
            stored = self.catalog.load(case, "classification.json")
            user_kind = request.lender_kind or (stored or {}).get("lender_kind_user", "unknown")
            classification = classify.run(extraction, user_kind, self.kb)
            confirmed = None
            if classification.scope is not Scope.OUT_OF_SCOPE:
                raw = self.catalog.load(case, "confirmed.json")
                if raw and stored and classification.input_hash == stored.get("input_hash"):
                    confirmed = ConfirmedLoanInfo.model_validate(raw)
                else:
                    edits = request.edits or ConfirmEdits.model_validate(
                        self.catalog.load(case, "confirm_edits.json")
                        or {"extraction_id": extraction.extraction_id}
                    )
                    confirmed = confirm.run(
                        extraction,
                        classification,
                        edits.model_copy(update={"lender_kind": None}),
                        None,
                    )
            clause_response = request.clause_response or self.catalog.load(
                case, "llm/clause_analysis.json"
            )
            expected = self.catalog.load(case, "expected_analysis.json")
        else:
            if request.extraction is None or request.classification is None:
                raise AppError(
                    "DEV_REQUEST_INVALID", "Cần case_id hoặc extraction + classification."
                )
            extraction, classification = request.extraction, request.classification
            confirmed, clause_response = request.confirmed, request.clause_response
            if classification.scope is not Scope.OUT_OF_SCOPE and confirmed is None:
                raise AppError("DEV_REQUEST_INVALID", "Cần confirmed cho hợp đồng trong phạm vi.")
        findings, status = None, BranchStatus.SKIPPED
        if classification.scope is not Scope.OUT_OF_SCOPE:
            try:
                findings = clause_analysis.run_detailed(
                    extraction.clauses, classification, fake_clause_llm(clause_response), self.kb
                )
                status = BranchStatus.OK
            except AppError:
                status = BranchStatus.ERROR
        calc, aggregated, report = self.analyze(
            extraction, classification, confirmed, findings, status
        )
        return DevAnalyzeResponse(
            classification=classification,
            calculation=calc,
            aggregated=aggregated,
            report=report,
            expected=expected,
            mismatches=compare_expected(expected, calc, aggregated) if expected else [],
        )

    # ── Nội bộ ──

    def _reset(self, session: Session, keep_pages: bool = False) -> None:
        if not keep_pages:
            session.reading_cache.close()
            session.reading_cache = type(session.reading_cache)()
            session.page_set, session.upload_hashes = None, []
            # Hồ sơ mới: số liệu thời gian cũ không còn mô tả tài liệu đang xử lý.
            session.timings, session.timings_truncated = [], False
        session.extraction = session.classification = session.confirmed = None
        session.draft = None
        session.draft_revision += 1
        session.edits = session.report = session.report_key = session.error = None
        session.fixture_case = None
        session.rental = session.rental_confirmed = None
        session.chat_turns, session.chat_report_hash = [], None
        self._cancel_clause(session)

    def _cancel_clause(self, session: Session) -> None:
        if session.clause_task is not None:
            session.clause_task.cancel()
        session.clause_task, session.clause_key = None, None
        session.clause_generation += 1

    def _clause_llm(self, session: Session):
        if self.provider == "fake":
            response = (
                self.catalog.load(session.fixture_case, "llm/clause_analysis.json")
                if session.fixture_case
                else None
            )
            return fake_clause_llm(response)
        return self.clause_llm

    def _start_clause(self, session: Session) -> None:
        """Chạy nền ngay sau classify, chỉ khi trong phạm vi;

        Đổi rule_set/lender_kind thì chạy lại.
        """
        classification = session.classification
        if session.deleted:
            return
        if classification is None or classification.scope is Scope.OUT_OF_SCOPE:
            self._cancel_clause(session)
            return
        key = (classification.rule_set, classification.lender_kind)
        if session.clause_task is not None and session.clause_key == key:
            return
        self._cancel_clause(session)
        llm = self._clause_llm(session)
        clauses, sid = session.extraction.clauses, session.id
        generation = session.generation

        def job() -> ClauseReviewResult:
            with session.lock:
                if session.deleted or generation != session.generation:
                    raise AppError("SESSION_STALE", "Phiên đã thay đổi hoặc bị xóa.")
            if llm is None:
                raise AppError("LLM_NOT_CONFIGURED", "Chưa cấu hình LLM phân tích điều khoản.")
            with timed(log, "clause_analysis", sid, session.record_timing):
                return clause_analysis.run_detailed(
                    clauses, classification, llm, self.kb, use_cache=False
                )

        session.clause_task, session.clause_key = self.executor.submit(job), key
        session.clause_generation += 1

    def _clause(self, task: Future | None) -> tuple[ClauseReviewResult | None, BranchStatus]:
        if task is None:
            return None, BranchStatus.ERROR
        try:
            return task.result(timeout=self.clause_timeout_s), BranchStatus.OK
        except FutureTimeout:
            return None, BranchStatus.TIMEOUT
        except CancelledError:
            return None, BranchStatus.ERROR
        except Exception as exc:
            log.warning("clause_analysis lỗi (%s)", type(exc).__name__)
            return None, BranchStatus.ERROR

    def _snapshot(self, session: Session) -> IntakeSnapshot:
        if session.status == "created":
            raise AppError("SESSION_NO_PAGES", "Hãy tải ảnh hợp đồng trước.")
        pages = session.page_set.pages if session.page_set else []
        confirmed = session.rental_confirmed or session.confirmed
        return IntakeSnapshot(
            session_id=session.id,
            status=session.status,
            extraction=session.extraction,
            classification=session.classification,
            confirmed=session.confirmed,
            page_urls=[f"/api/sessions/{session.id}/pages/{p.page_no}/image" for p in pages],
            page_quality=[p.quality for p in pages],
            contract_type=session.contract_type,
            confirmed_hash=confirmed.hash if confirmed else None,
            draft=session.draft
            if session.draft
            and session.extraction
            and session.draft.extraction_id == session.extraction.extraction_id
            else None,
            draft_revision=session.draft_revision,
            saved_edits=session.edits,
        )


def compare_expected(expected: dict, calc, aggregated: AggregatedResult) -> list[str]:
    """So kết quả với expected_analysis.json (NFR-3: tiền khớp tới đồng, lãi khớp 2 số lẻ của %)."""
    from decimal import ROUND_HALF_UP, Decimal

    def pct(value) -> str | None:
        if value is None:
            return None
        return str((Decimal(str(value)) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    actual = {
        "verdict": aggregated.verdict.value,
        "verdict_reason_code": aggregated.verdict_reason_code,
        "rate_zone": calc.rate_zone.value if calc else None,
        "legal_rate_pct": pct(calc.legal_rate.value) if calc else None,
        "total_cost": calc.total_cost if calc else None,
        "total_paid": calc.total_paid if calc else None,
        "zone_depends_on": list(calc.zone_depends_on) if calc else [],
        "finding_rule_ids": sorted({f.rule_id for f in aggregated.findings if f.rule_id}),
        "finding_trap_codes": sorted({f.trap_code for f in aggregated.findings if f.trap_code}),
        "finding_types": sorted({f.type.value for f in aggregated.findings}),
        "downgraded_trap_codes": sorted(
            {f.trap_code for f in aggregated.findings if f.original_type and f.trap_code}
        ),
    }
    out = []
    for key, want in expected.items():
        if key.startswith("_") or key not in actual:
            continue
        got = actual[key]
        if key == "legal_rate_pct" and want is not None:
            want = str(Decimal(str(want)).quantize(Decimal("0.01")))
        if isinstance(want, list):
            want = sorted(want)
        if got != want:
            out.append(f"{key}: expected {want!r}, got {got!r}")
    return out
