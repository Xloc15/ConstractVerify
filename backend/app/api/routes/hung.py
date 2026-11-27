from fastapi import APIRouter

from . import confirm, extraction, pages

router = APIRouter()
router.include_router(pages.router)
router.include_router(extraction.router)
router.include_router(confirm.router)
