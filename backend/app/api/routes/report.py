"""Báo cáo (Lộc): ReportScreen chỉ đọc một object Report (ADR 0003)."""

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from app.api.errors import call
from app.contracts.report import Report

router = APIRouter(prefix="/api/sessions", tags=["report"])


@router.get("/{session_id}/report", response_model=Report)
async def get_report(request: Request, session_id: str):
    """Tính nếu chưa có cho bản confirmed hiện tại; chờ nhánh clause_analysis
    tối đa CLAUSE_TIMEOUT_S.

    Frontend chỉ hiển thị khi `input_hash` khớp `confirmed.hash` đang có.
    """
    return await run_in_threadpool(call, request.app.state.pipeline.report, session_id)


@router.post("/{session_id}/report/retry", response_model=Report)
async def retry_report(request: Request, session_id: str):
    """Nút "Thử lại" (Design §7.1a): chạy lại nhánh phân tích, giữ số liệu đã xác nhận."""
    return await run_in_threadpool(call, request.app.state.pipeline.retry_report, session_id)
