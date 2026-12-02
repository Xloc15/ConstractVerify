from dataclasses import dataclass


@dataclass(frozen=True)
class ExtractionConfig:
    transport: str = "compact"
    """compact | legacy | vision_pages — cùng mặc định với Settings.extraction_transport."""
    max_calls: int | None = None
    budget_s: float = 90
    concurrency: int = 2
