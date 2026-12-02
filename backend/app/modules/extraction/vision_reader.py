"""Read one image at a time. Source text remains a model transcription, not verified truth."""

import hashlib
import re
import threading
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
from contextvars import copy_context
from pathlib import Path

from pydantic import Field, ValidationError

from app.contracts.base import ContractModel
from app.contracts.enums import ClauseKind
from app.contracts.errors import AppError
from app.contracts.reading import PageReading
from app.platform.llm.budget import attempt_log, events, llm_step, metrics

from .compact_schema import ReadClause


class VisionBlock(ContractModel):
    kind: ClauseKind = ClauseKind.ARTICLE
    text: str = Field(min_length=1, max_length=100000)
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


def read_pages(pages, llm, *, concurrency=2, cache=None):
    clauses, uncertain, readings = [], {}, []
    prompt_version = "read_page.v2"
    prompt = (Path(__file__).parent / "prompts/read_page.v2.md").read_text(encoding="utf-8")
    prompt += (
        "\nEach block has kind: preamble, article, signature_area or note. "
        "Preserve tables verbatim as article blocks."
    )
    if len({p.page_no for p in pages.pages}) != len(pages.pages):
        raise AppError("EXTRACTION_PAGE_MISMATCH", "Trùng số trang trong hồ sơ.")
    # Fingerprint configuration, not mutable last-used model. Cache is session-owned.
    inner = getattr(llm, "inner", llm)
    models = tuple(c.label for c in getattr(inner, "clients", [])) or (llm.model,)
    # Một trang lỗi thì các trang chưa gọi không gọi nữa (tránh tốn lượt/phí vô ích). Lượt đang
    # chạy không hủy được; nếu thành công vẫn vào cache để lần thử lại không phải đọc lại.
    stop = threading.Event()

    def one(page):
        image_hash = hashlib.sha256(Path(page.image_path).read_bytes()).hexdigest()
        text_layer = getattr(page, "pdf_text", None)
        use_text = bool(text_layer and not getattr(page, "pdf_text_issues", []))
        key = (
            image_hash,
            models,
            prompt_version,
            hashlib.sha256((text_layer or "").encode()).hexdigest(),
            use_text,
        )
        if cache:
            with cache.lock:
                hit = cache.entries.get(key)
                if hit:
                    return (*hit, image_hash, True)
        with attempt_log(), llm_step("read_page"):
            if use_text:
                result = VisionPage(
                    readable=True, blocks=[VisionBlock(text=text_layer, uncertain=False)]
                )
                method, model = "pdf_text", None
            else:
                feedback = None
                for attempt in range(2):
                    if stop.is_set():
                        raise AppError("VISION_PAGE_SKIPPED", "Dừng vì một trang khác bị lỗi.")
                    try:
                        result = VisionPage.model_validate(
                            llm.complete(
                                prompt=prompt,
                                images=[page.image_path],
                                response_model=VisionPage,
                                feedback=feedback,
                            )
                        )
                        if sum(len(b.text) for b in result.blocks) > 20000:
                            raise ValueError("page_text_limit")
                        break
                    except (ValidationError, ValueError):
                        if attempt == 1:
                            raise AppError(
                                "VISION_PAGE_INVALID",
                                "Chưa đọc được cấu trúc trang.",
                                {"page": page.page_no},
                            ) from None
                        feedback = (
                            "Return VisionPage JSON, full text <=20000 characters. "
                            "Do not invent text."
                        )
                method, model = "vision", llm.model
            if (
                not result.readable
                or not result.blocks
                or not any(b.text.strip() for b in result.blocks)
            ):
                raise AppError(
                    "VISION_PAGE_UNREADABLE",
                    "Trang trắng hoặc chưa đọc được đầy đủ.",
                    {"page": page.page_no},
                )
            item = (result, method, model, events(), metrics())
            if cache:
                with cache.lock:
                    if not cache.closed:
                        cache.entries[key] = item
            return (*item, image_hash, False)

    with ThreadPoolExecutor(max_workers=max(1, min(concurrency, 3))) as executor:
        futures = [executor.submit(copy_context().run, one, page) for page in pages.pages]
        wait(futures, return_when=FIRST_EXCEPTION)
        failed = next(
            (f for f in futures if f.done() and not f.cancelled() and f.exception()), None
        )
        if failed is not None:
            stop.set()
            for future in futures:
                future.cancel()
            raise failed.exception()
        results = [future.result() for future in futures]
    total = 0
    for page, (result, method, model, attempts, measured, image_hash, cached) in zip(
        pages.pages, results, strict=True
    ):
        ids, low = [], []
        for block in result.blocks:
            clauses.append(ReadClause(page=page.page_no, kind=block.kind, text=block.text))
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
                method=method,
                raw_text=text,
                sha256=hashlib.sha256(text.encode()).hexdigest(),
                characters=len(text),
                clause_ids=ids,
                article_labels=re.findall(r"(?im)^\s*Điều\s+(\d+)\b", text),
                quality_issues=(["VISION_TRANSCRIPTION_UNVERIFIED"] if method == "vision" else [])
                + (["VISION_UNCERTAIN_TEXT"] if low else []),
                uncertain_lines=low,
                reader_model=model,
                reader_attempts=attempts,
                reader_metrics=measured,
                cache_hit=cached,
                image_sha256=image_hash,
                reader_prompt_version=prompt_version,
            )
        )
    return VisionReading(clauses, uncertain, readings)
