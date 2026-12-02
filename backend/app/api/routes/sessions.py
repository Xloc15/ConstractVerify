"""Vòng đời phiên (Lộc): tạo, xem trạng thái, xóa ngay, ảnh trang, cấu hình cho UI."""

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse

from app.api.auth import current_user
from app.api.errors import call
from app.contracts.session_api import (
    AppConfig,
    SessionCreated,
    SessionInfo,
    SessionProgress,
    SessionTimings,
)

router = APIRouter(prefix="/api", tags=["sessions"])


def pipeline(request: Request):
    return request.app.state.pipeline


@router.get("/config", response_model=AppConfig)
def config(request: Request):
    settings = request.app.state.settings
    return AppConfig(
        session_ttl_min=settings.session_ttl_min,
        extraction_mode=settings.extraction_mode,
        llm_provider=settings.provider,
        dev_endpoints=settings.app_env == "dev",
    )


@router.post("/sessions", response_model=SessionCreated, status_code=201)
def create_session(request: Request):
    user = current_user(request)
    # Đã đăng nhập → phiên thuộc người đó (chỉ họ truy cập được); khách → capability URL.
    session = pipeline(request).store.create(owner_id=user.id if user else None)
    return SessionCreated(
        session_id=session.id,
        expires_at=session.expires_at,
        ttl_min=request.app.state.settings.session_ttl_min,
    )


@router.get("/sessions/{session_id}", response_model=SessionInfo)
def session_info(request: Request, session_id: str):
    session = call(pipeline(request).store.get, session_id)
    with session.lock:
        confirmed = session.confirmed
        key = (
            session.classification.input_hash if session.classification else None,
            confirmed.hash if confirmed else None,
            session.clause_generation,
        )
        return SessionInfo(
            session_id=session.id,
            status=session.status,
            expires_at=session.expires_at,
            has_extraction=session.extraction is not None,
            has_confirmed=confirmed is not None,
            confirmed_version=confirmed.version if confirmed else None,
            report_ready=session.report is not None and session.report_key == key,
        )


@router.get("/sessions/{session_id}/timings", response_model=SessionTimings)
def session_timings(request: Request, session_id: str):
    """Thời gian từng bước của phiên (ms). Chỉ có mã bước/mã lỗi, không có nội dung hợp đồng."""
    return call(pipeline(request).timings, session_id)


@router.get("/sessions/{session_id}/progress", response_model=SessionProgress)
def session_progress(request: Request, session_id: str):
    """Tiến độ đọc hợp đồng (giao diện hỏi mỗi 1–2 giây trong lúc chờ). Chỉ mã và số đo."""
    return call(pipeline(request).progress, session_id)


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(request: Request, session_id: str):
    """Nút "Xóa dữ liệu của tôi": xóa phiên, ảnh và mọi kết quả ngay lập tức."""
    call(pipeline(request).store.delete, session_id)
    return Response(status_code=204)


@router.get("/sessions/{session_id}/pages/{page_no}/image", response_class=FileResponse)
def page_image(request: Request, session_id: str, page_no: int):
    path = call(pipeline(request).page_image, session_id, page_no)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
