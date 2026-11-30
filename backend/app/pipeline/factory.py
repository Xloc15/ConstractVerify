"""Composition root: dựng KnowledgeBase, storage, LLM client và Pipeline từ Settings."""

import logging
from concurrent.futures import ThreadPoolExecutor

from app.config import Settings
from app.contracts.errors import AppError
from app.platform.knowledge.loader import load_knowledge
from app.platform.llm.providers.gemini import GeminiClient
from app.platform.llm.providers.openai import OpenAIVisionClient
from app.platform.llm.replay import RecordingLLM, ReplayLLM
from app.platform.storage.sessions import SessionStore

from .fixtures import FixtureCatalog
from .orchestrator import Pipeline

log = logging.getLogger(__name__)


def _real(settings: Settings, model: str, timeout: float = 25):
    try:
        if settings.llm_backend == "gemini":
            client = GeminiClient(api_key=settings.gemini_api_key, model=model, timeout=timeout)
        elif settings.llm_backend == "openai":
            client = OpenAIVisionClient(api_key=settings.llm_api_key, model=model, timeout=timeout)
        else:
            raise ValueError(f"LLM_BACKEND không hợp lệ: {settings.llm_backend}")
    except AppError:
        log.warning("LLM thật chưa cấu hình (thiếu API key hoặc model)")
        return None
    if settings.record_replay:
        return RecordingLLM(client, settings.replay_dir)
    return client


def build_pipeline(settings: Settings) -> Pipeline:
    kb = load_knowledge(settings.knowledge_dir)  # sai knowledge → app không khởi động
    provider = settings.provider
    vision = clause = None
    if provider == "real":
        is_gemini = settings.llm_backend == "gemini"
        vision = _real(
            settings,
            settings.gemini_vision_model if is_gemini else settings.vision_model,
            timeout=settings.vision_timeout_s,
        )
        clause = _real(settings, settings.gemini_text_model if is_gemini else settings.text_model)
    elif provider == "replay":
        vision = clause = ReplayLLM(settings.replay_dir)
    elif provider != "fake":
        raise ValueError(f"LLM_PROVIDER không hợp lệ: {provider}")
    return Pipeline(
        kb=kb,
        store=SessionStore(settings.session_dir, settings.session_ttl_min),
        executor=ThreadPoolExecutor(max_workers=4, thread_name_prefix="clause"),
        catalog=FixtureCatalog(settings.fixture_dir),
        extraction_mode=settings.extraction_mode,
        provider=provider,
        vision_llm=vision,
        clause_llm=clause,
        explain_llm=clause if settings.explain_use_llm and provider != "fake" else None,
        clause_timeout_s=settings.clause_timeout_s,
    )
