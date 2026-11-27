from fastapi import APIRouter, Request

from app.contracts.intake_api import IntakeSnapshot
from app.contracts.loan import ConfirmEdits

from .intake_gateway import gateway, invoke

router = APIRouter(prefix="/api/sessions", tags=["confirm"])


@router.post("/{session_id}/confirm", response_model=IntakeSnapshot)
def confirm(request: Request, session_id: str, body: ConfirmEdits):
    return invoke(gateway(request).confirm, session_id, body)
