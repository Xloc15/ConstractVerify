from dataclasses import dataclass


@dataclass(frozen=True)
class ExtractionConfig:
    transport: str = "vision_pages"
    max_calls: int | None = None
    budget_s: float = 90
    concurrency: int = 2
