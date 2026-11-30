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


def transparent_png(text: str) -> bytes:
    """Black text on a fully transparent background (transparent pixels stored as 0,0,0,0, as most tools do)."""
    img = Image.new("RGBA", (1600, 300), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((40, 120), text, fill=(0, 0, 0, 255), font=_font())
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


# --- Hand-built PDFs for the memory limits (tiny files that would expand to huge bitmaps). ---

import zlib  # noqa: E402


def build_pdf(objs: list[bytes], trailer_extra: bytes = b"") -> bytes:
    """objs are the bodies of objects 1..n; object 1 must be the catalog."""
    out = io.BytesIO()
    out.write(b"%PDF-1.7\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % i + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1))
    for o in offsets:
        out.write(b"%010d 00000 n \n" % o)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R%s >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, trailer_extra, xref))
    return out.getvalue()


def blank_pages_pdf(n: int, width_pt: float, height_pt: float) -> bytes:
    kids = b" ".join(b"%d 0 R" % (3 + i) for i in range(n))
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, n)]
    for _ in range(n):
        objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %s %s] >>" % (str(width_pt).encode(), str(height_pt).encode()))
    return build_pdf(objs)


def embedded_image_pdf(px_w: int, px_h: int) -> bytes:
    """One letter-size page showing one white greyscale image of px_w x px_h pixels (Flate-compressed, so the file stays small)."""
    co = zlib.compressobj(9)
    row = b"\xff" * px_w
    data = b"".join(co.compress(row) for _ in range(px_h)) + co.flush()
    content = b"q 612 0 0 792 0 0 cm /Im0 Do Q"
    return build_pdf([
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /XObject << /Im0 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
        b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode /Length %d >>\nstream\n"
        % (px_w, px_h, len(data)) + data + b"\nendstream",
    ])


def encrypted_pdf() -> bytes:
    """A one-page PDF locked with a user password (standard security handler, RC4 40-bit), so it cannot be opened
    without the password. Its /O and /U entries match no password, which is all a reader needs to ask for one."""
    o, u = bytes(range(32)).hex().encode(), bytes(range(32, 64)).hex().encode()
    return build_pdf(
        [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>",
            b"<< /Filter /Standard /V 1 /R 2 /O <%s> /U <%s> /P -44 >>" % (o, u),
        ],
        trailer_extra=b" /Encrypt 4 0 R /ID [<0123456789abcdef0123456789abcdef> <0123456789abcdef0123456789abcdef>]",
    )
