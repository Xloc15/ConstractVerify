"""Cửa vào duy nhất của module `ingest` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from pathlib import Path
from uuid import uuid4

from app.contracts.errors import AppError
from app.contracts.ingest import Page, PageSet, UploadedFile

from .images import read_image
from .pdf import render
from .quality import measure


def run(files: list[UploadedFile], order: list[int]) -> PageSet:
    if not files or len(files) > 5 or sorted(order) != list(range(len(files))):
        raise AppError("INGEST_ORDER_INVALID", "Chọn 1–5 file và sắp thứ tự không trùng.")
    paths = [Path(file.path).resolve(strict=True) for file in files]
    if sum(path.stat().st_size for path in paths) > 10 * 1024 * 1024:
        raise AppError("INGEST_TOO_LARGE", "Tổng dung lượng tối đa là 10 MB.")
    pages, created = [], []
    try:
        for index in order:
            path = paths[index]
            with path.open("rb") as stream:
                is_pdf = stream.read(5) == b"%PDF-"
            images = render(path, 5 - len(pages)) if is_pdf else [read_image(path)]
            for img in images:
                if len(pages) >= 5:
                    raise AppError("INGEST_TOO_MANY_PAGES", "Tối đa 5 trang.")
                quality = measure(img)
                number = len(pages) + 1
                if quality.is_blurry:
                    raise AppError("INGEST_BLURRY", "Ảnh quá mờ, hãy chụp lại.", {"page": number})
                output = path.parent / f"normalized-{uuid4().hex}.jpg"
                img.save(output, "JPEG", quality=90, exif=b"")
                created.append(output)
                pages.append(
                    Page(
                        page_no=number,
                        image_path=str(output),
                        width=img.width,
                        height=img.height,
                        quality=quality,
                    )
                )
        return PageSet(pages=pages, total_pages=len(pages))
    except Exception as exc:
        for output in created:
            output.unlink(missing_ok=True)
        if isinstance(exc, AppError):
            raise
        raise AppError("INGEST_INVALID_FILE", "Không đọc được ảnh/PDF này.") from None
