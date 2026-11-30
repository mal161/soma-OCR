"""Memory and size limits: no input may make the service use more than one page's worth of pixels per worker."""

import inspect
import io
import os

from PIL import Image

from app import ocr
from tests.conftest import blank_pages_pdf, blank_png, embedded_image_pdf, transparent_png


def _post(client, auth, data: bytes, name: str = "doc.pdf", mime: str = "application/pdf"):
    return client.post("/v1/ocr", headers=auth, files={"file": (name, data, mime)})


def test_pdf_pages_are_rendered_one_at_a_time():
    pages = ocr.render_pages(blank_pages_pdf(3, 612, 792), max_pages=20)
    assert inspect.isgenerator(pages)
    assert len(list(pages)) == 3


def test_oversized_pdf_pages_render_within_the_page_budget():
    for img in ocr.render_pages(blank_pages_pdf(2, 14400, 14400), max_pages=20):
        assert img.width * img.height <= ocr.OCR_PIXELS
        assert max(img.size) <= ocr.MAX_SIDE


def test_long_thin_pdf_pages_stay_under_the_engine_side_limit():
    for img in ocr.render_pages(blank_pages_pdf(1, 200, 14400), max_pages=20):
        assert max(img.size) <= ocr.MAX_SIDE


def test_a_pdf_hiding_a_huge_image_is_refused_before_rendering(client, auth):
    r = _post(client, auth, embedded_image_pdf(7200, 7200))  # 51.8 megapixels inside a small file
    assert r.status_code == 413
    assert r.json()["error"] == "image_too_large"


def test_images_are_never_upscaled_past_the_page_budget():
    for size in [(999, 30000), (999, 999), (6000, 6000)]:
        prepared = ocr.prepare_image(Image.new("L", size, 255))
        assert prepared.width * prepared.height <= ocr.OCR_PIXELS, size
        assert max(prepared.size) <= ocr.MAX_SIDE, size


def test_a_tall_narrow_image_is_read_not_a_server_error(client, auth):
    buf = io.BytesIO()
    Image.new("L", (1500, 33000), 255).save(buf, "PNG")
    r = _post(client, auth, buf.getvalue(), name="tall.png", mime="image/png")
    assert r.status_code == 200, r.text


def test_a_transparent_png_is_read_on_white(client, auth):
    r = _post(client, auth, transparent_png("The quick brown fox jumps"), name="t.png", mime="image/png")
    assert r.status_code == 200, r.text
    assert "quick" in r.json()["text"].lower()


def test_tesseract_uses_one_thread_per_worker():
    assert ocr.OCR_PIXELS > 0  # module imported
    assert os.environ.get("OMP_THREAD_LIMIT") == "1"


def test_small_images_are_still_upscaled_for_legibility():
    prepared = ocr.prepare_image(Image.new("L", (800, 300), 255))
    assert prepared.size == (1600, 600)


def test_blank_png_helper_still_works(client, auth):
    assert _post(client, auth, blank_png(), name="b.png", mime="image/png").status_code == 200


def test_stray_bytes_before_the_header_do_not_bypass_the_hidden_image_check(client, auth):
    r = _post(client, auth, b"junk\r\n" + embedded_image_pdf(7200, 7200))
    assert r.status_code == 413
    assert r.json()["error"] == "image_too_large"
