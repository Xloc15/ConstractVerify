import json
from pathlib import PurePath
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from starlette.concurrency import run_in_threadpool

from app.contracts.intake_api import IntakeSnapshot, UploadPayload
from app.contracts.upload_limits import MAX_UPLOAD_BYTES, MAX_UPLOAD_FILES, MAX_UPLOAD_MB

from .intake_gateway import gateway, invoke

router = APIRouter(prefix="/api/sessions", tags=["scan"])


@router.post("/{session_id}/pages", response_model=IntakeSnapshot)
async def upload_pages(
    request: Request,
    session_id: str,
    files: Annotated[list[UploadFile], File()],
    order: Annotated[str, Form()],
):
    service = gateway(request)
    try:
        indexes = json.loads(order)
        if (
            not isinstance(indexes, list)
            or any(type(i) is not int for i in indexes)
            or sorted(indexes) != list(range(len(files)))
            or not 1 <= len(files) <= MAX_UPLOAD_FILES
        ):
            raise ValueError
    except (ValueError, TypeError):
        raise HTTPException(
            422, detail={"code": "INGEST_ORDER_INVALID", "message_vi": "Thứ tự file không hợp lệ."}
        ) from None
    uploads, total = [], 0
    try:
        for file in files:
            data = bytearray()
            while chunk := await file.read(64 * 1024):
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        413,
                        detail={
                            "code": "INGEST_TOO_LARGE",
                            "message_vi": f"Tổng dung lượng tối đa {MAX_UPLOAD_MB} MB.",
                        },
                    )
                data.extend(chunk)
            uploads.append(UploadPayload(PurePath(file.filename or "upload").name, bytes(data)))
    finally:
        for file in files:
            await file.close()
    return await run_in_threadpool(invoke, service.upload, session_id, uploads, indexes)
