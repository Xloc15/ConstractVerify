from fastapi import APIRouter, Request

from app.contracts.intake_api import ExtractRequest, IntakeSnapshot

from .intake_gateway import gateway, invoke

router = APIRouter(prefix="/api/sessions", tags=["extraction"])


@router.post("/{session_id}/extraction", response_model=IntakeSnapshot)
def extract(request: Request, session_id: str, body: ExtractRequest):
    return invoke(gateway(request).extract, session_id, body.lender_kind)


@router.get("/{session_id}/extraction", response_model=IntakeSnapshot)
def snapshot(request: Request, session_id: str):
    return invoke(gateway(request).snapshot, session_id)
