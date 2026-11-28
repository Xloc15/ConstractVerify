"""Cấu hình đọc từ biến môi trường (xem .env.example)."""

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default)


def _bool(name: str, default: str = "false") -> bool:
    return _env(name, default).strip().lower() in {"1", "true", "yes"}


@dataclass(frozen=True)
class Settings:
    app_env: str = field(default_factory=lambda: _env("APP_ENV", "dev"))
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "fake"))
    """fake | real | replay. DEMO_MODE=true ép thành replay."""
    extraction_mode: str = field(default_factory=lambda: _env("EXTRACTION_MODE", "fixture"))
    """fixture (trả extraction.json theo ảnh fixture) | real (gọi Vision LLM)."""
    demo_mode: bool = field(default_factory=lambda: _bool("DEMO_MODE"))
    session_ttl_min: int = field(default_factory=lambda: int(_env("SESSION_TTL_MIN", "30")))
    llm_api_key: str = field(default_factory=lambda: _env("LLM_API_KEY") or _env("OPENAI_API_KEY"))
    vision_model: str = field(default_factory=lambda: _env("OPENAI_VISION_MODEL"))
    text_model: str = field(
        default_factory=lambda: _env("OPENAI_TEXT_MODEL") or _env("OPENAI_VISION_MODEL")
    )
    llm_timeout_s: float = field(default_factory=lambda: float(_env("LLM_TIMEOUT_S", "60")))
    """Thời gian chờ tối đa cho một lần gọi API (chưa tính retry)."""
    llm_max_retries: int = field(default_factory=lambda: int(_env("LLM_MAX_RETRIES", "2")))
    """Số lần SDK tự thử lại khi lỗi mạng, timeout, 429, 5xx."""
    explain_use_llm: bool = field(default_factory=lambda: _bool("EXPLAIN_USE_LLM"))
    clause_timeout_s: float = field(default_factory=lambda: float(_env("CLAUSE_TIMEOUT_S", "25")))
    knowledge_dir: Path = field(
        default_factory=lambda: Path(_env("KNOWLEDGE_DIR") or REPO_ROOT / "knowledge")
    )
    fixture_dir: Path = field(
        default_factory=lambda: Path(
            _env("FIXTURE_DIR") or REPO_ROOT / "backend/tests/fixtures/cases"
        )
    )
    replay_dir: Path = field(
        default_factory=lambda: Path(_env("REPLAY_DIR") or REPO_ROOT / "demo/cache/llm")
    )
    record_replay: bool = field(default_factory=lambda: _bool("RECORD_REPLAY"))
    session_dir: Path = field(
        default_factory=lambda: Path(
            _env("SESSION_DIR") or Path(tempfile.gettempdir()) / "constractverify-sessions"
        )
    )

    @property
    def provider(self) -> str:
        return "replay" if self.demo_mode else self.llm_provider


settings = Settings()
