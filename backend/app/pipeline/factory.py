"""Composition root: dựng KnowledgeBase, storage, LLM client và Pipeline từ Settings."""

import logging
import math

from app.config import Settings
from app.contracts.errors import AppError
from app.modules.extraction.config import ExtractionConfig
from app.platform.knowledge.loader import load_knowledge
from app.platform.llm.fake import FakeLLM
from app.platform.llm.fallback import FallbackLLM
from app.platform.llm.providers.build import build_client, parse_chain
from app.platform.llm.replay import RecordingLLM, ReplayLLM
from app.platform.storage.sessions import SessionStore
from app.platform.tasks import BoundedThreadPoolExecutor

from .fixtures import FixtureCatalog
from .orchestrator import Pipeline

log = logging.getLogger(__name__)

ROLE_ENV = {"vision": "VISION_LLM", "text": "TEXT_LLM"}


def llm_chain(settings: Settings, role: str) -> FallbackLLM | None:
    """Chuỗi LLM của một nhóm ("vision" | "text"); mục thiếu cấu hình bị bỏ qua kèm cảnh báo."""
    spec = getattr(settings, f"{role}_llm")
    env = dict(settings.llm_env)
    # Compatibility with Hung's saved .env. An explicit chain always wins.
    if not spec and settings.llm_backend == "gemini" and settings.gemini_api_key:
        model = settings.gemini_vision_model if role == "vision" else settings.gemini_text_model
        spec = f"gemini_native:{model}"
        env.setdefault("GEMINI_API_KEY", settings.gemini_api_key)
    entries = parse_chain(role, spec, env)
    if role == "vision":
        # Model đã biết là chỉ đọc chữ: bỏ khỏi chuỗi ảnh nhưng báo rõ để người cấu hình biết.
        text_only = [e for e in entries if e.provider == "groq" and "gpt-oss" in e.model]
        for entry in text_only:
            log.warning(
                "Bỏ %s khỏi VISION_LLM: model chỉ xử lý chữ, không đọc được ảnh. "
                "Đặt model này trong TEXT_LLM.",
                entry.label,
            )
        entries = [e for e in entries if e not in text_only]
    if len(entries) > 3:
        raise AppError(
            "LLM_CHAIN_TOO_LONG",
            f"{ROLE_ENV[role]} có {len(entries)} model; mỗi nhóm chỉ được tối đa 3 "
            f"(đang có: {', '.join(e.label for e in entries)}). Sửa .env rồi khởi động lại.",
        )
    if settings.extraction_transport not in {"compact", "legacy", "vision_pages"}:
        raise AppError(
            "LLM_NOT_CONFIGURED",
            "EXTRACTION_TRANSPORT phải là compact, legacy hoặc vision_pages.",
        )
    if not 0 <= settings.llm_max_retries <= 2:
        raise AppError("LLM_NOT_CONFIGURED", "LLM_MAX_RETRIES phải trong khoảng 0–2.")
    # Nhiều bên: không retry trong từng bên, chuyển ngay sang bên sau cho nhanh.
    retries = settings.llm_max_retries if len(entries) <= 1 else 0
    paged = role == "vision" and settings.extraction_transport == "vision_pages"
    if paged:
        allowed = {v.strip() for v in settings.vision_image_models.split(",") if v.strip()}
        if not entries or any(e.label not in allowed for e in entries):
            raise AppError(
                "VISION_CAPABILITY_REQUIRED",
                "Khai báo đầy đủ provider:model hỗ trợ ảnh trong VISION_IMAGE_MODELS.",
            )
        if (
            not math.isfinite(settings.vision_request_budget_s)
            or not 10 <= settings.vision_request_budget_s <= 600
            or not (
                settings.vision_request_max_calls == 0
                or 2 <= settings.vision_request_max_calls <= 64
            )
        ):
            raise AppError("VISION_BUDGET_INVALID", "Giới hạn Vision: 10–600 giây, 2–64 lượt gọi.")
        retries = 0
        if not 1 <= settings.vision_concurrency <= 3:
            raise AppError("VISION_BUDGET_INVALID", "VISION_CONCURRENCY phải trong khoảng 1–3.")
    clients = []
    for entry in entries:
        try:
            clients.append(
                build_client(
                    entry,
                    timeout=settings.vision_timeout_s
                    if role == "vision"
                    else settings.llm_timeout_s,
                    max_retries=retries,
                )
            )
        except AppError as exc:
            log.warning("Bỏ qua LLM %s: %s", role, exc.message_vi)
    if not clients:
        log.warning("Chưa có LLM %s nào dùng được (kiểm tra %s trong .env)", role, ROLE_ENV[role])
        return None
    log.info("LLM %s theo thứ tự: %s", role, ", ".join(c.label for c in clients))
    chain = FallbackLLM(clients)
    chain.vision_pages_extraction = paged
    chain.request_max_calls = settings.vision_request_max_calls
    chain.request_budget_s = settings.vision_request_budget_s
    chain.compact_extraction = role == "vision" and settings.extraction_transport == "compact"

    if role == "vision":
        log.info("Extraction transport: %s", settings.extraction_transport)
    return chain


def _real(settings: Settings, role: str):
    chain = llm_chain(settings, role)
    if chain is not None and settings.record_replay:
        return RecordingLLM(
            chain, settings.replay_dir, synthetic_only=settings.replay_synthetic_only
        )
    return chain


def build_pipeline(settings: Settings) -> Pipeline:
    kb = load_knowledge(settings.knowledge_dir)  # sai knowledge → app không khởi động
    provider = settings.provider
    vision = clause = None
    if provider == "real":
        vision = _real(settings, "vision")
        clause = _real(settings, "text")
        if settings.extraction_transport == "vision_pages" and clause is None:
            raise AppError(
                "LLM_NOT_CONFIGURED", "vision_pages cần TEXT_LLM cho bước trích dữ kiện."
            )
    elif provider == "replay":
        vision = clause = ReplayLLM(settings.replay_dir)
    elif provider != "fake":
        raise ValueError(f"LLM_PROVIDER không hợp lệ: {provider}")
    return Pipeline(
        kb=kb,
        store=SessionStore(settings.session_dir, settings.session_ttl_min),
        executor=BoundedThreadPoolExecutor(
            max_workers=4, max_pending=32, thread_name_prefix="clause"
        ),
        catalog=FixtureCatalog(settings.fixture_dir),
        extraction_mode=settings.extraction_mode,
        provider=provider,
        vision_llm=vision,
        extraction_config=ExtractionConfig(
            settings.extraction_transport,
            settings.vision_request_max_calls or None,
            settings.vision_request_budget_s,
            settings.vision_concurrency,
        ),
        clause_llm=clause,
        explain_llm=clause if settings.explain_use_llm and provider != "fake" else None,
        chat_llm=clause if provider != "fake" else fake_chat_llm(),
        clause_timeout_s=settings.clause_timeout_s,
        chat_max_questions=settings.chat_max_questions,
    )


def fake_chat_llm() -> FakeLLM:
    """LLM_PROVIDER=fake: trả lời mẫu không trích nguồn, để chạy thử luồng không cần API key."""
    return FakeLLM(
        {
            "ChatRawAnswer": {
                "answer": "Đây là chế độ chạy thử nên trợ lý chưa đọc hợp đồng. "
                "Hãy cấu hình dịch vụ AI để hỏi về hợp đồng này."
            }
        },
        model="fake-chat",
    )
