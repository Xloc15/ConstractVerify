"""Lịch sử hợp đồng đã phân tích (ADR 0004 bước 4–5). Chỉ người đã đăng nhập; mọi truy vấn
lọc theo chủ sở hữu. Lưu là hành động chủ động, có đồng ý riêng."""

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from app.api.auth import require_user
from app.api.errors import call
from app.contracts.account import (
    HistoryChat,
    HistoryDetail,
    HistoryItem,
    HistoryList,
    SaveHistoryRequest,
)
from app.contracts.chat import ChatAnswer, ChatRequest

router = APIRouter(prefix="/api/history", tags=["history"])


def _db(request: Request):
    return request.app.state.db


@router.post("", response_model=HistoryItem, status_code=201)
def save(request: Request, body: SaveHistoryRequest):
    user = require_user(request)
    if not body.consent:
        raise HTTPException(
            422,
            detail={
                "code": "HISTORY_CONSENT_REQUIRED",
                "message_vi": "Hãy đồng ý điều khoản lưu trữ trước khi lưu vào lịch sử.",
            },
        )
    pipeline = request.app.state.pipeline
    call(pipeline.claim, body.session_id, user.id)
    record = call(pipeline.history_record, body.session_id)
    return call(lambda: _db(request).save_analysis(user.id, **record))


@router.get("", response_model=HistoryList)
def list_history(request: Request):
    user = require_user(request)
    return HistoryList(
        items=call(_db(request).list_analyses, user.id),
        retention_days=request.app.state.settings.history_retention_days,
    )


@router.get("/{analysis_id}", response_model=HistoryDetail)
def detail(request: Request, analysis_id: str):
    user = require_user(request)
    db = _db(request)
    item, report, _, _ = call(db.get_analysis, user.id, analysis_id)
    turns = call(db.chat_turns, user.id, analysis_id)
    return HistoryDetail(
        item=item,
        report=report,
        chat=HistoryChat(
            analysis_id=analysis_id,
            turns=turns,
            questions_left=request.app.state.pipeline.questions_left(turns),
        ),
    )


@router.delete("/{analysis_id}", status_code=204)
def remove(request: Request, analysis_id: str):
    """Xóa cứng nội dung + hội thoại; chỉ giữ dòng audit không có nội dung."""
    user = require_user(request)
    call(_db(request).delete_analysis, user.id, analysis_id)
    return Response(status_code=204)


@router.get("/{analysis_id}/chat", response_model=HistoryChat)
def chat_history(request: Request, analysis_id: str):
    user = require_user(request)
    turns = call(_db(request).chat_turns, user.id, analysis_id)
    return HistoryChat(
        analysis_id=analysis_id,
        turns=turns,
        questions_left=request.app.state.pipeline.questions_left(turns),
    )


@router.post("/{analysis_id}/chat", response_model=ChatAnswer)
async def ask(request: Request, analysis_id: str, body: ChatRequest):
    user = require_user(request)
    db, pipeline = _db(request), request.app.state.pipeline

    def run():
        _, report, confirmed, clauses = db.get_analysis(user.id, analysis_id)
        history = db.chat_turns(user.id, analysis_id)
        turns, answer = pipeline.chat_on_record(body.message, history, report, confirmed, clauses)
        db.add_chat_turns(user.id, analysis_id, turns)
        return answer

    return await run_in_threadpool(call, run)
