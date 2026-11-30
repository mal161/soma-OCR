"""Page clean-up: pages that arrive upside down, sideways, tilted or in shadow are still read fully and correctly,
and clean pages are read exactly as before. (bench/accuracy.py measures the same damage over more cases.)"""

import io

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFont

from app.ocr import DEFAULT_OPTIONS, read_document

TEXT = (
    "Riverside Community Library\n"
    "The new reading room opens on Saturday 14 March 2026.\n"
    "Members may borrow up to six books at a time and keep\n"
    "them for three weeks. Please bring your membership card."
)
WORDS = " ".join(TEXT.split())


def _page() -> Image.Image:
    img = Image.new("L", (1700, 700), 255)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 36)
    ImageDraw.Draw(img).multiline_text((110, 110), TEXT, fill=0, font=font, spacing=18)
    return img


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _read(img: Image.Image, options=DEFAULT_OPTIONS) -> str:
    return " ".join(read_document(_png(img), "png", "eng", 20, options=options).text.split())


def _shadowed(img: Image.Image) -> Image.Image:
    ramp = Image.linear_gradient("L").rotate(90, expand=True).resize(img.size).point(lambda v: 255 - int(v * 0.6))
    return ImageChops.multiply(img, ramp)


@pytest.mark.parametrize("angle", [180, 90])
def test_an_upside_down_or_sideways_page_is_turned_upright_and_read(angle):
    assert _read(_page().rotate(angle, expand=True, fillcolor=255)) == WORDS


@pytest.mark.parametrize("angle", [-6, 5])
def test_a_tilted_page_is_straightened_and_read(angle):
    tilted = _page().rotate(angle, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC)
    assert _read(tilted) == WORDS


def test_a_page_in_shadow_is_read_to_the_end_of_every_line():
    assert _read(_shadowed(_page())) == WORDS


def test_the_shadow_clean_up_leaves_evenly_lit_pages_untouched():
    # It helps only uneven lighting; on an even page (a clean scan, a photocopy) it would only amplify speckle.
    from app.ocr import even_out

    clean = _page()
    assert even_out(clean) is clean
    faint = clean.point(lambda v: 150 + int(v * 105 / 255))
    assert even_out(faint) is faint
    shadowed = _shadowed(clean)
    assert even_out(shadowed) is not shadowed


def test_a_clean_page_reads_the_same_with_and_without_clean_up():
    from dataclasses import replace

    plain = replace(DEFAULT_OPTIONS, orient=False, deskew=False, normalize=False)
    assert _read(_page()) == _read(_page(), plain) == WORDS


def test_a_page_with_almost_no_text_is_not_rotated_by_guesswork():
    # Orientation detection needs enough text; with a single short word it must leave the page alone, not fail.
    img = Image.new("L", (900, 400), 255)
    ImageDraw.Draw(img).text((100, 150), "Paid", fill=0, font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 48))
    assert _read(img) == "Paid"
