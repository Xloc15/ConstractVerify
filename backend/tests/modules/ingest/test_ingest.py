import pytest
from PIL import Image, ImageDraw

from app.contracts.errors import AppError
from app.contracts.ingest import UploadedFile
from app.modules.ingest.service import run


def test_blur_blocks_and_cleans(tmp_path):
    path = tmp_path / "blank.png"
    Image.new("RGB", (800, 1000), "white").save(path)
    with pytest.raises(AppError, match="INGEST_BLURRY"):
        run([UploadedFile(path=str(path), name=path.name)], [0])
    assert not list(tmp_path.glob("normalized-*"))


def test_page_order(tmp_path):
    files = []
    for width in (600, 800):
        img = Image.new("RGB", (width, 1000), "white")
        draw = ImageDraw.Draw(img)
        for y in range(50, 950, 12):
            draw.text((20, y), "CONTRACT TEST 10.000.000 VND " * 3, fill="black")
        path = tmp_path / f"{width}.png"
        img.save(path)
        files.append(UploadedFile(path=str(path), name=path.name))
    pages = run(files, [1, 0])
    assert [p.width for p in pages.pages] == [800, 600]
    assert pages.total_pages == 2


def test_order_rejected():
    with pytest.raises(AppError, match="INGEST_ORDER_INVALID"):
        run([], [])


def test_pdf_render_and_page_limit(tmp_path):
    import pymupdf

    document = pymupdf.open()
    page = document.new_page()
    for y in range(50, 700, 16):
        page.insert_text((40, y), "CONTRACT VND 10.000.000 - test document", fontsize=11)
    path = tmp_path / "one.pdf"
    document.save(path)
    document.close()
    result = run([UploadedFile(path=str(path), name=path.name)], [0])
    assert result.total_pages == 1
    too_many = pymupdf.open()
    for _ in range(11):
        too_many.new_page()
    path2 = tmp_path / "eleven.pdf"
    too_many.save(path2)
    too_many.close()
    with pytest.raises(AppError, match="INGEST_INVALID_FILE"):
        run([UploadedFile(path=str(path2), name=path2.name)], [0])


def test_exif_orientation_and_heic(tmp_path):
    from pillow_heif import from_pillow

    from app.modules.ingest.images import read_image

    image = Image.new("RGB", (600, 800), "white")
    exif = image.getexif()
    exif[274] = 6
    jpeg = tmp_path / "rotate.jpg"
    image.save(jpeg, exif=exif)
    assert read_image(jpeg).size == (800, 600)
    heic = tmp_path / "phone.heic"
    from_pillow(image).save(heic)
    assert read_image(heic).size == (600, 800)


def test_ten_images_accepted_and_eleven_rejected(tmp_path):
    img = Image.new("RGB", (600, 1000), "white")
    draw = ImageDraw.Draw(img)
    for y in range(50, 950, 12):
        draw.text((20, y), "CONTRACT TEST VND " * 3, fill="black")
    path = tmp_path / "contract.png"
    img.save(path)
    files = [UploadedFile(path=str(path), name=f"page{i}.png") for i in range(10)]
    result = run(files, list(range(10)))
    assert result.total_pages == 10
    assert [p.page_no for p in result.pages] == list(range(1, 11))
    with pytest.raises(AppError, match="INGEST_ORDER_INVALID"):
        run(files + [files[0]], list(range(11)))


def test_ten_page_pdf_accepted_and_mixed_pages_cannot_exceed_cap(tmp_path):
    import pymupdf

    document = pymupdf.open()
    for _ in range(10):
        page = document.new_page()
        for y in range(50, 700, 16):
            page.insert_text((40, y), "CONTRACT VND 10.000.000 - test document", fontsize=11)
    path = tmp_path / "ten.pdf"
    document.save(path)
    document.close()
    file = UploadedFile(path=str(path), name=path.name)
    assert run([file], [0]).total_pages == 10
    with pytest.raises(AppError):
        run([file, file], [0, 1])
