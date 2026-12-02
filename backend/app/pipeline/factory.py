"""Composition root: dựng KnowledgeBase, storage, LLM client và Pipeline từ Settings."""

import logging

from app.config import Settings
from app.contracts.errors import AppError
from app.platform.knowledge.loader import load_knowledge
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
    if len(entries) > 3:
        raise AppError("LLM_CHAIN_TOO_LONG", "Mỗi nhóm chỉ cấu hình tối đa 3 model dự phòng.")
    if settings.extraction_transport not in {"ocr", "compact", "legacy", "vision_pages"}:
        raise AppError(
            "LLM_NOT_CONFIGURED",
            "EXTRACTION_TRANSPORT phải là ocr, compact, legacy hoặc vision_pages.",
        )
    if not 0 <= settings.llm_max_retries <= 2:
        raise AppError("LLM_NOT_CONFIGURED", "LLM_MAX_RETRIES phải trong khoảng 0–2.")
    # Nhiều bên: không retry trong từng bên, chuyển ngay sang bên sau cho nhanh.
    retries = settings.llm_max_retries if len(entries) <= 1 else 0
    paged = role == "vision" and settings.extraction_transport == "vision_pages"
    if paged:
        import math

        allowed = {v.strip() for v in settings.vision_image_models.split(",") if v.strip()}
        if not entries or any(e.label not in allowed for e in entries):
            raise AppError(
                "VISION_CAPABILITY_REQUIRED",
                "Khai báo đầy đủ provider:model hỗ trợ ảnh trong VISION_IMAGE_MODELS.",
            )
        if (
            not math.isfinite(settings.vision_request_budget_s)
            or not 10 <= settings.vision_request_budget_s <= 600
            or not 2 <= settings.vision_request_max_calls <= 64
        ):
            raise AppError("VISION_BUDGET_INVALID", "Giới hạn Vision: 10–600 giây, 2–64 lượt gọi.")
        retries = 0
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
    chain.ocr_extraction = role == "vision" and settings.extraction_transport == "ocr"
    if role == "vision":
        log.info("Extraction transport: %s", settings.extraction_transport)
    return chain


def _real(settings: Settings, role: str):
    chain = llm_chain(settings, role)
    if chain is not None and settings.record_replay:
        return RecordingLLM(chain, settings.replay_dir)
    return chain


def build_pipeline(settings: Settings) -> Pipeline:
    kb = load_knowledge(settings.knowledge_dir)  # sai knowledge → app không khởi động
    provider = settings.provider
    vision = clause = None
    if provider == "real":
        vision = _real(settings, "vision")
        clause = _real(settings, "text")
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
        clause_llm=clause,
        explain_llm=clause if settings.explain_use_llm and provider != "fake" else None,
        clause_timeout_s=settings.clause_timeout_s,
    )
