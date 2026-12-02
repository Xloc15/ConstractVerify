"""Chatbot theo hợp đồng (Lộc, ADR 0004): hỏi đáp trên báo cáo của chính phiên đó."""

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from app.api.errors import call
from app.contracts.chat import ChatAnswer, ChatHistory, ChatRequest

router = APIRouter(prefix="/api/sessions", tags=["chat"])


@router.post("/{session_id}/chat", response_model=ChatAnswer)
async def ask(request: Request, session_id: str, body: ChatRequest):
    """Trả lời một lần (không stream): câu trả lời phải qua kiểm tra nguồn và số trước khi hiện.

    409 REPORT_NOT_READY nếu chưa xác nhận số liệu; 429 CHAT_LIMIT_REACHED khi hết lượt hỏi.
    """
    return await run_in_threadpool(call, request.app.state.pipeline.chat, session_id, body.message)


@router.get("/{session_id}/chat", response_model=ChatHistory)
def history(request: Request, session_id: str):
    return call(request.app.state.pipeline.chat_history, session_id)
