"""Cửa vào duy nhất của module `extraction` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

import json
from pathlib import Path

from pydantic import ValidationError

from app.contracts.errors import AppError
from app.contracts.extraction import ExtractionResult
from app.contracts.ingest import PageSet
from app.platform.knowledge.models import KnowledgeBase
from app.platform.llm.client import LLMClient
from app.platform.llm.feedback import validation_feedback

from .postprocess import process
from .raw_schema import VisionExtraction


def run(pages: PageSet, llm: LLMClient, kb: KnowledgeBase) -> ExtractionResult:
    if pages.total_pages != len(pages.pages):
        raise AppError("EXTRACTION_PAGE_MISMATCH", "Số trang không nhất quán.")
    prompt = (Path(__file__).parent / "prompts" / "extract.v1.md").read_text(encoding="utf-8")
    prompt += "\nTừ điển nhận diện (không phải kết luận pháp lý):\n" + json.dumps(
        {"signals": kb.intake.signal_keywords, "money_labels": kb.intake.money_labels},
        ensure_ascii=False,
    )
    feedback = None
    for attempt in range(2):
        try:
            response = llm.complete(
                prompt=prompt,
                images=[p.image_path for p in pages.pages],
                response_model=VisionExtraction,
                feedback=feedback,
            )
            raw = VisionExtraction.model_validate(response)
            allowed_pages = {p.page_no for p in pages.pages}
            represented = {page for clause in raw.clauses for page in clause.pages}
            if represented != allowed_pages:
                raise ValueError("Invalid clause page")
            return process(raw, kb.intake, llm.model)
        except (ValidationError, ValueError) as exc:
            if attempt:
                raise AppError(
                    "EXTRACTION_SCHEMA_INVALID",
                    "Không trích xuất được dữ liệu hợp lệ. Hãy kiểm tra ảnh.",
                ) from None
            feedback = validation_feedback(
                exc, "Kiểm tra schema, tham chiếu trang và quote nguyên văn."
            )
    raise AssertionError("unreachable")
