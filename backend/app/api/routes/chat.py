"""Chatbot theo hợp đồng (Lộc, ADR 0004): hỏi đáp trên báo cáo của chính phiên đó.

Chatbot là tính năng của tài khoản: khách vẫn xem đủ báo cáo nhưng phải đăng nhập mới hỏi đáp
(401 AUTH_REQUIRED). Kiểm tra đăng nhập đứng trước mọi kiểm tra khác của phiên.
"""

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from app.api.auth import require_user
from app.api.errors import call
from app.contracts.chat import ChatAnswer, ChatHistory, ChatRequest

CHAT_LOGIN_MESSAGE = "Hãy đăng nhập để hỏi trợ lý về hợp đồng này."

router = APIRouter(prefix="/api/sessions", tags=["chat"])


@router.post("/{session_id}/chat", response_model=ChatAnswer)
async def ask(request: Request, session_id: str, body: ChatRequest):
    """Trả lời một lần (không stream): câu trả lời phải qua kiểm tra nguồn và số trước khi hiện.

    401 AUTH_REQUIRED nếu chưa đăng nhập; 409 REPORT_NOT_READY nếu chưa xác nhận số liệu;
    429 CHAT_LIMIT_REACHED khi hết lượt hỏi.
    """
    require_user(request, CHAT_LOGIN_MESSAGE)
    return await run_in_threadpool(call, request.app.state.pipeline.chat, session_id, body.message)


@router.get("/{session_id}/chat", response_model=ChatHistory)
def history(request: Request, session_id: str):
    require_user(request, CHAT_LOGIN_MESSAGE)
    return call(request.app.state.pipeline.chat_history, session_id)
