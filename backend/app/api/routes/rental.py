"""Hợp đồng thuê nhà ở (ADR 0005): xem dữ liệu đã đọc và xác nhận số liệu.

Đọc hợp đồng dùng chung POST /api/sessions/{id}/extraction với contract_type="rental_housing";
báo cáo, chatbot, lịch sử dùng chung route của hợp đồng vay.
"""

from fastapi import APIRouter, Request

from app.api.errors import call
from app.contracts.rental import RentalEdits, RentalSnapshot

router = APIRouter(prefix="/api/sessions", tags=["rental"])


@router.get("/{session_id}/rental", response_model=RentalSnapshot)
def rental_snapshot(request: Request, session_id: str):
    return call(request.app.state.pipeline.rental_snapshot, session_id)


@router.post("/{session_id}/rental/confirm", response_model=RentalSnapshot)
def rental_confirm(request: Request, session_id: str, body: RentalEdits):
    return call(request.app.state.pipeline.confirm_rental, session_id, body)
