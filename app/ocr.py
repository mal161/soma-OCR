"""Reading text from images and PDFs with Tesseract. Everything happens in memory; nothing is kept.

Memory rule: a worker holds at most one page at a time, and that page has at most OCR_PIXELS pixels.
"""

from __future__ import annotations

import io
import logging
import math
import os
import time
import warnings
from collections.abc import Iterator
from dataclasses import asdict, dataclass

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError

from app.errors import ApiError

# Tesseract's OpenMP threads fight over a small CPU quota (about 3x slower on 1 vCPU); one thread per worker.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

log = logging.getLogger("soma_ocr")

# Largest image accepted, in pixels (~50 MP: a full page at 600 dpi fits; a "decompression bomb" does not).
MAX_PIXELS = 50_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
# Largest page handed to Tesseract: bigger pages are scaled down to this (about A3 at 600 dpi).
OCR_PIXELS = 25_000_000
# Tesseract refuses images with a side above 32767 px.
MAX_SIDE = 32_000
PDF_DPI = 300
MIN_SHORT_SIDE = 1000  # smaller images are upscaled x2: Tesseract reads small text poorly


@dataclass
class PageResult:
    number: int
    text: str
    confidence: float


@dataclass
class OcrResult:
    engine: str
    languages: str
    pages: list[PageResult]
    text: str
    confidence: float
    duration_ms: int

    def to_json(self) -> dict:
        body = asdict(self)
        body["page_count"] = len(self.pages)
        return body


def _too_large() -> ApiError:
    return ApiError(413, "image_too_large", f"Images may be at most {MAX_PIXELS // 1_000_000} megapixels.")


def _unreadable() -> ApiError:
    return ApiError(422, "unreadable", "The file could not be opened; it may be corrupt.")


def _encrypted() -> ApiError:
    return ApiError(
        422,
        "encrypted_pdf",
        "The PDF is protected with a password, so it cannot be read. Send a copy saved without a password.",
    )


def _is_password_error(e: pdfium.PdfiumError) -> bool:
    return getattr(e, "err_code", None) == pdfium_c.FPDF_ERR_PASSWORD


def _fit_scale(width: float, height: float, wanted: float) -> float:
    """The scale closest to `wanted` that keeps the result within OCR_PIXELS and MAX_SIDE."""
    area = max(width * height, 1.0)
    return min(wanted, math.sqrt(OCR_PIXELS / area), MAX_SIDE / max(width, height, 1.0))


def prepare_image(img: Image.Image) -> Image.Image:
    """Upright, greyscale, transparent areas on white, and sized for Tesseract within the page budget."""
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info:
        # Composite onto white in greyscale (one byte per pixel) rather than full colour, to keep memory low.
        if img.mode not in ("RGBA", "LA"):
            img = img.convert("RGBA")
        alpha = img.getchannel("A")
        img = Image.composite(img.convert("L"), Image.new("L", img.size, 255), alpha)
        del alpha
    else:
        img = img.convert("L")
    wanted = 2.0 if min(img.size) < MIN_SHORT_SIDE else 1.0
    scale = _fit_scale(img.width, img.height, wanted)
    if scale != 1.0:
        size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
        img = img.resize(size, Image.Resampling.LANCZOS)
    return img


def _open_image(data: bytes) -> Image.Image:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(data))
            if img.width * img.height > MAX_PIXELS:  # checked from the header, before decoding
                raise _too_large()
            img.load()
    except Image.DecompressionBombError as e:
        raise _too_large() from e
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as e:
        raise _unreadable() from e
    return img


def _check_embedded_images(page: pdfium.PdfPage) -> None:
    """pdfium decodes embedded images at full size whatever the render scale, so refuse huge ones up front."""
    for obj in page.get_objects(filter=(pdfium_c.FPDF_PAGEOBJ_IMAGE,)):
        width, height = obj.get_px_size()
        if width * height > MAX_PIXELS:
            raise _too_large()


def _unsupported() -> ApiError:
    return ApiError(415, "unsupported_type", "Only PDF, JPEG and PNG files can be read.")


def render_pages(data: bytes, max_pages: int, header_offset: int = 0) -> Iterator[Image.Image]:
    """Yields each PDF page as a greyscale image, one at a time, at 300 dpi or less to fit the page budget.

    `header_offset`: where `%PDF-` starts. pdfium finds a header preceded by stray bytes (within the first 1024)
    itself, as PDF readers do. If such a file does not open, it was most likely never a PDF (another file that
    merely contains the marker), so it is answered as unsupported rather than corrupt.
    """
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as e:
        if _is_password_error(e):
            raise _encrypted() from e
        raise (_unreadable() if header_offset == 0 else _unsupported()) from e
    try:
        if len(pdf) > max_pages:
            raise ApiError(413, "too_many_pages", f"Documents may have at most {max_pages} pages.")
        for index in range(len(pdf)):
            page = pdf[index]
            try:
                _check_embedded_images(page)
                width, height = page.get_size()  # points (1/72 inch)
                bitmap = page.render(scale=_fit_scale(width, height, PDF_DPI / 72), grayscale=True)
                image = bitmap.to_pil().copy()  # detach from pdfium's buffer so the bitmap can be freed now
                bitmap.close()
            finally:
                page.close()
            yield image
    except pdfium.PdfiumError as e:
        raise _unreadable() from e
    finally:
        pdf.close()


def _single_image(data: bytes) -> Iterator[Image.Image]:
    yield _open_image(data)  # a generator, so the caller holds the only reference and can drop it


def _read_page(img: Image.Image, number: int, languages: str) -> tuple[PageResult, int]:
    """One Tesseract pass over a prepared page; text is rebuilt from its word boxes (lines, blank line between paragraphs)."""
    try:
        d = pytesseract.image_to_data(img, lang=languages, output_type=pytesseract.Output.DICT)
    except pytesseract.TesseractError as e:
        log.warning("tesseract failed: %s", type(e).__name__)
        raise ApiError(500, "engine_error", "The OCR engine failed on this document.") from e
    paragraphs: dict[tuple[int, int], dict[int, list[str]]] = {}
    confidences: list[float] = []
    for i, word in enumerate(d["text"]):
        word = word.strip()
        conf = float(d["conf"][i])
        if not word or conf < 0:
            continue
        confidences.append(conf)
        paragraphs.setdefault((d["block_num"][i], d["par_num"][i]), {}).setdefault(d["line_num"][i], []).append(word)
    text = "\n\n".join("\n".join(" ".join(words) for words in lines.values()) for lines in paragraphs.values())
    confidence = round(sum(confidences) / len(confidences), 1) if confidences else 0.0
    return PageResult(number=number, text=text, confidence=confidence), len(confidences)


def read_document(data: bytes, kind: str, languages: str, max_pages: int, pdf_header_offset: int = 0) -> OcrResult:
    started = time.perf_counter()
    images = render_pages(data, max_pages, pdf_header_offset) if kind == "pdf" else _single_image(data)
    pages: list[PageResult] = []
    weighted = 0.0
    words = 0
    for n, raw in enumerate(images, start=1):
        img = prepare_image(raw)
        del raw  # the original is released before Tesseract runs: one page in memory at a time
        page, count = _read_page(img, n, languages)
        del img
        pages.append(page)
        weighted += page.confidence * count
        words += count
    return OcrResult(
        engine=f"tesseract {pytesseract.get_tesseract_version()}",
        languages=languages,
        pages=pages,
        text="\n\n".join(p.text for p in pages if p.text),
        confidence=round(weighted / words, 1) if words else 0.0,
        duration_ms=int((time.perf_counter() - started) * 1000),
    )
