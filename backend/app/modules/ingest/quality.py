import cv2
import numpy as np
from PIL import Image

from app.contracts.ingest import PageQuality


def measure(image: Image.Image) -> PageQuality:
    gray = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    glare = float((gray >= 253).mean())
    # Provisional thresholds, evaluated on dev data; white paper alone is not proof of glare.
    warnings = ["INGEST_POSSIBLE_GLARE"] if glare > 0.85 else []
    return PageQuality(
        sharpness=sharpness, is_blurry=sharpness < 25, glare_ratio=glare, warnings=warnings
    )
