"""Reading text from images and PDFs with Tesseract. Everything happens in memory; nothing is kept."""

from __future__ import annotations

import io
import math
import time
import warnings
from dataclasses import asdict, dataclass

import pypdfium2 as pdfium
import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError

from app.errors import ApiError

# Largest image we decode, in pixels (~50 megapixels: a full-page scan at 600 dpi fits; a "decompression bomb" does not).
MAX_PIXELS = 50_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
PDF_DPI = 300
MIN_SHORT_SIDE = 1000  # smaller images are upscaled ×2: Tesseract reads small text poorly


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


def _prepare(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img).convert("L")
    if min(img.size) < MIN_SHORT_SIDE:
        img = img.resize((img.width * 2, img.height * 2), Image.Resampling.LANCZOS)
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


def _render_pdf(data: bytes, max_pages: int) -> list[Image.Image]:
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as e:
        raise _unreadable() from e
    try:
        if len(pdf) > max_pages:
            raise ApiError(413, "too_many_pages", f"Documents may have at most {max_pages} pages.")
        images = []
        for page in pdf:
            width, height = page.get_size()  # points (1/72 inch)
            # 300 dpi, or less for oversized pages so a page never renders above MAX_PIXELS.
            scale = min(PDF_DPI / 72, math.sqrt(MAX_PIXELS / max(width * height, 1)))
            images.append(page.render(scale=scale, grayscale=True).to_pil())
            page.close()
        return images
    except pdfium.PdfiumError as e:
        raise _unreadable() from e
    finally:
        pdf.close()


def _read_page(img: Image.Image, number: int, languages: str) -> tuple[PageResult, int]:
    """One Tesseract pass per page; text is rebuilt from its word boxes (lines, blank line between paragraphs)."""
    try:
        d = pytesseract.image_to_data(_prepare(img), lang=languages, output_type=pytesseract.Output.DICT)
    except pytesseract.TesseractError as e:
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


def read_document(data: bytes, kind: str, languages: str, max_pages: int) -> OcrResult:
    started = time.perf_counter()
    images = _render_pdf(data, max_pages) if kind == "pdf" else [_open_image(data)]
    pages: list[PageResult] = []
    weighted = 0.0
    words = 0
    for n, img in enumerate(images, start=1):
        page, count = _read_page(img, n, languages)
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
