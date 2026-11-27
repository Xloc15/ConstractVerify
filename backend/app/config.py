"""Cấu hình đọc từ biến môi trường (xem .env.example)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "dev")
    llm_provider: str = os.getenv("LLM_PROVIDER", "fake")
    extraction_mode: str = os.getenv("EXTRACTION_MODE", "fixture")
    demo_mode: bool = os.getenv("DEMO_MODE", "false").lower() == "true"
    session_ttl_min: int = int(os.getenv("SESSION_TTL_MIN", "30"))


settings = Settings()
