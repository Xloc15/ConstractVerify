from pathlib import Path

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()
Image.MAX_IMAGE_PIXELS = 40_000_000


def read_image(path: Path) -> Image.Image:
    with Image.open(path) as source:
        if source.format not in {"JPEG", "PNG", "HEIF"}:
            raise ValueError("Unsupported image format")
        if getattr(source, "n_frames", 1) != 1:
            raise ValueError("Multi-frame images are not supported")
        if source.width * source.height > Image.MAX_IMAGE_PIXELS:
            raise ValueError("Image too large")
        result = ImageOps.exif_transpose(source).convert("RGB")
        result.thumbnail((2000, 2000))
        return result
