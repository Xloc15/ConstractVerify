from PIL import Image, ImageDraw

from app.modules.ingest.quality import measure


def test_white_contract_page_does_not_look_like_glare():
    image = Image.new("RGB", (900, 1200), "white")
    draw = ImageDraw.Draw(image)
    for y in range(100, 1050, 24):
        draw.text((80, y), "HOP DONG VAY 100.000.000 DONG" * 2, fill="black")
    result = measure(image)
    assert result.glare_ratio > 0.85
    assert result.warnings == []


def test_bright_patch_on_darker_page_warns():
    image = Image.new("RGB", (900, 1200), (190, 190, 190))
    draw = ImageDraw.Draw(image)
    for y in range(100, 1050, 24):
        draw.text((80, y), "HOP DONG VAY 100.000.000 DONG" * 2, fill="black")
    draw.ellipse((250, 340, 650, 740), fill="white")
    assert "INGEST_POSSIBLE_GLARE" in measure(image).warnings
