from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.contracts.confirmation import ConfirmView
from app.contracts.intake_api import IntakeSnapshot
from app.contracts.loan import ConfirmEdits

from .intake_gateway import gateway, invoke

router = APIRouter(prefix="/api/sessions", tags=["confirm"])


class DraftRequest(BaseModel):
    edits: ConfirmEdits
    revision: int = Field(ge=0)


@router.put("/{session_id}/confirm/draft", response_model=IntakeSnapshot)
def save_draft(request: Request, session_id: str, body: DraftRequest):
    return invoke(gateway(request).save_draft, session_id, body.edits, body.revision)


@router.post("/{session_id}/confirm", response_model=IntakeSnapshot)
def confirm(request: Request, session_id: str, body: ConfirmEdits):
    return invoke(
        gateway(request).confirm, session_id, body.model_copy(update={"review_required": True})
    )


@router.post("/{session_id}/confirm/review", response_model=ConfirmView)
def review(request: Request, session_id: str, body: ConfirmEdits):
    return invoke(gateway(request).review, session_id, body)
