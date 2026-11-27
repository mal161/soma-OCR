import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

KEY_A = "test-key-a"
KEY_B = "test-key-b"
BASE_ENV = {"API_KEYS": f"client-a:{KEY_A},client-b:{KEY_B}"}


@pytest.fixture
def make_client():
    """Builds a TestClient for an app made from BASE_ENV plus any overrides."""

    def _make(**overrides: str) -> TestClient:
        env = {**BASE_ENV, **overrides}
        return TestClient(create_app(Settings.from_env(env)))

    return _make


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()


@pytest.fixture
def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {KEY_A}"}


# --- Generated fixtures: documents are rendered in the test run, so no binary files live in the repository. ---

import io  # noqa: E402

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"]


def _font(size: int = 40) -> ImageFont.FreeTypeFont:
    for path in FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    raise RuntimeError("DejaVuSans is needed for the OCR fixtures (package fonts-dejavu-core)")


def render_image(text: str, size: tuple[int, int] = (1600, 300)) -> Image.Image:
    img = Image.new("RGB", size, "white")
    ImageDraw.Draw(img).text((40, 120), text, fill="black", font=_font())
    return img


def render_png(text: str) -> bytes:
    buf = io.BytesIO()
    render_image(text).save(buf, "PNG")
    return buf.getvalue()


def render_rotated_jpeg(text: str) -> bytes:
    """A phone-style photo: pixels stored sideways, with EXIF orientation 6 saying 'rotate 90° clockwise to view'."""
    stored = render_image(text).rotate(90, expand=True)
    exif = Image.Exif()
    exif[0x0112] = 6
    buf = io.BytesIO()
    stored.save(buf, "JPEG", quality=95, exif=exif)
    return buf.getvalue()


def render_scanned_pdf(pages: list[str]) -> bytes:
    """An image-only PDF (no text layer), like a scanner produces."""
    images = [render_image(t) for t in pages]
    buf = io.BytesIO()
    images[0].save(buf, "PDF", save_all=True, append_images=images[1:], resolution=150)
    return buf.getvalue()


def blank_png(size: tuple[int, int] = (1200, 400), mode: str = "RGB") -> bytes:
    buf = io.BytesIO()
    Image.new(mode, size, "white" if mode == "RGB" else 1).save(buf, "PNG")
    return buf.getvalue()
