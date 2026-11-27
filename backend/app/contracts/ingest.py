"""Module ingest: file upload và PageSet."""

from pydantic import Field

from app.contracts.base import ContractModel


class UploadedFile(ContractModel):
    """Staged path supplied by storage; never trust an HTTP-supplied path."""

    path: str
    name: str


class PageSet(ContractModel):
    schema_version: str = "1.0"
    pages: list["Page"]
    total_pages: int = Field(ge=1, le=5)


class Quality(ContractModel):
    sharpness: float
    is_blurry: bool
    glare_ratio: float
    warnings: list[str] = Field(default_factory=list)


class Page(ContractModel):
    page_no: int = Field(ge=1, le=5)
    image_path: str
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    quality: Quality


PageSet.model_rebuild()
