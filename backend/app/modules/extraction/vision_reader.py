"""Read one image at a time. Source text remains a model transcription, not verified truth."""

import hashlib
import re
from pathlib import Path

from pydantic import Field, ValidationError

from app.contracts.base import ContractModel
from app.contracts.errors import AppError
from app.contracts.reading import PageReading

from .compact_schema import ReadClause


class VisionBlock(ContractModel):
    text: str = Field(min_length=1, max_length=12000)
    uncertain: bool


class VisionPage(ContractModel):
    readable: bool
    blocks: list[VisionBlock] = Field(max_length=100)


class VisionReading:
    def __init__(self, clauses, uncertain, readings):
        self.clauses, self.uncertain, self.readings = clauses, uncertain, readings

    def __iter__(self):
        yield self.clauses
        yield self.uncertain


def read_pages(pages, llm):
    clauses, uncertain, readings = [], {}, []
    prompt = (Path(__file__).parent / "prompts/read_page.v1.md").read_text(encoding="utf-8")
    if len({p.page_no for p in pages.pages}) != len(pages.pages):
        raise AppError("EXTRACTION_PAGE_MISMATCH", "Trùng số trang trong hồ sơ.")
    total = 0
    from app.platform.llm.budget import events

    for page in pages.pages:
        event_start = len(events())
        feedback = None
        for attempt in range(2):
            try:
                raw = llm.complete(
                    prompt=prompt,
                    images=[page.image_path],
                    response_model=VisionPage,
                    feedback=feedback,
                )
                result = VisionPage.model_validate(raw)
                if sum(len(b.text) for b in result.blocks) > 20000:
                    raise ValueError("page_text_limit")
                break
            except (ValidationError, ValueError):
                if attempt == 1:
                    raise AppError(
                        "VISION_PAGE_INVALID",
                        "Chưa đọc được cấu trúc trang. Hãy thử ảnh rõ hơn.",
                        {"page": page.page_no},
                    ) from None
                feedback = (
                    "Return only VisionPage JSON; transcribe this image fully, "
                    "maximum 20000 characters. Do not invent text."
                )
        if (
            not result.readable
            or not result.blocks
            or not any(b.text.strip() for b in result.blocks)
        ):
            raise AppError(
                "VISION_PAGE_UNREADABLE",
                "Trang trắng hoặc chưa đọc được đầy đủ. Kiểm tra trang gốc.",
                {"page": page.page_no},
            )
        ids, low = [], []
        for block in result.blocks:
            clauses.append(ReadClause(page=page.page_no, kind="article", text=block.text))
            ids.append(f"c{len(clauses)}")
            if block.uncertain:
                uncertain[len(clauses)] = block.text.splitlines()
                low.extend(block.text.splitlines())
        text = "\n".join(b.text for b in result.blocks)
        total += len(text)
        if total > 100000:
            raise AppError(
                "VISION_TEXT_LIMIT", "Hồ sơ vượt giới hạn văn bản cho một lượt phân tích."
            )
        readings.append(
            PageReading(
                page=page.page_no,
                method="vision",
                raw_text=text,
                sha256=hashlib.sha256(text.encode()).hexdigest(),
                characters=len(text),
                clause_ids=ids,
                article_labels=re.findall(r"(?im)^\s*Điều\s+(\d+)\b", text),
                quality_issues=["VISION_TRANSCRIPTION_UNVERIFIED"]
                + (["VISION_UNCERTAIN_TEXT"] if low else []),
                uncertain_lines=low,
                reader_model=llm.model,
                reader_attempts=events()[event_start:],
                image_sha256=hashlib.sha256(Path(page.image_path).read_bytes()).hexdigest(),
                reader_prompt_version="read_page.v1",
            )
        )
    return VisionReading(clauses, uncertain, readings)
