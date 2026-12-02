import cv2
import numpy as np
from PIL import Image

from app.contracts.ingest import PageQuality


def measure(image: Image.Image) -> PageQuality:
    gray = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    glare = float((gray >= 253).mean())
    # White paper is normally saturated. Warn only when a bright region is
    # locally distinct from its surrounding page; a flat white background
    # cannot by itself establish glare or lost text.
    small = cv2.resize(gray, (min(gray.shape[1], 800), min(gray.shape[0], 800)),
                       interpolation=cv2.INTER_AREA)
    local = cv2.blur(small, (31, 31)).astype(np.float32)
    surrounding = cv2.blur(small, (151, 151)).astype(np.float32)
    h, w = small.shape
    inset_y, inset_x = max(1, h // 12), max(1, w // 12)
    bright_patch = (
        (local > 248)
        & (local - surrounding > 12)
    )[inset_y:h - inset_y, inset_x:w - inset_x]
    warnings = ["INGEST_POSSIBLE_GLARE"] if bright_patch.size and bright_patch.mean() > 0.01 else []
    return PageQuality(
        sharpness=sharpness, is_blurry=sharpness < 25, glare_ratio=glare, warnings=warnings
    )
