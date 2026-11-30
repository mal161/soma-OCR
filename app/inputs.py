"""Checks on what a client sends, before anything reaches the OCR engine."""

from __future__ import annotations

import re
from typing import Literal

from fastapi import UploadFile

from app.errors import ApiError

Kind = Literal["pdf", "png", "jpeg"]

# PDF readers accept a header that starts within the first 1024 bytes (stray bytes before it, such as a byte-order
# mark or mail headers left over from an export), and so does this service; pdfium reads such files the same way.
PDF_HEADER_WINDOW = 1024
_PDF_HEADER = b"%PDF-"

# One Tesseract language: a traineddata name as `tesseract --list-langs` prints it. Letters, digits and
# underscores (eng, chi_sim_vert, deu_latf), optionally under one directory for script models (script/Latin).
# No dots, so no name can point outside the tessdata folder; membership in the installed list is checked too.
_LANG = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,31}(/[A-Za-z][A-Za-z0-9_]{0,31})?")
MAX_LANGUAGES = 16


def pdf_header_offset(data: bytes) -> int | None:
    """Where the `%PDF-` header starts, if it starts within the first PDF_HEADER_WINDOW bytes."""
    at = data.find(_PDF_HEADER, 0, PDF_HEADER_WINDOW - 1 + len(_PDF_HEADER))
    return None if at == -1 else at


def detect_kind(data: bytes) -> Kind | None:
    """The file's real type from its first bytes; the declared content type is ignored."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if pdf_header_offset(data) is not None:
        return "pdf"
    return None


def language_codes(value: str) -> list[str] | None:
    """The codes of a '+'-joined list such as 'eng+swa', or None when the list is malformed."""
    codes = value.split("+")
    if len(codes) > MAX_LANGUAGES or not all(_LANG.fullmatch(c) for c in codes):
        return None
    return codes


def unknown_languages(value: str, installed: set[str]) -> list[str] | None:
    """The codes in `value` that are not installed ([] when all are), or None when `value` is malformed."""
    codes = language_codes(value)
    return None if codes is None else [c for c in codes if c not in installed]


def parse_languages(value: str | None, installed: set[str], default: str) -> str:
    """A '+'-joined list of installed Tesseract language codes, e.g. 'eng+swa'."""
    langs = (value or "").strip() or default
    if unknown_languages(langs, installed) != []:
        raise ApiError(
            400,
            "unsupported_language",
            f"Languages must be installed ones joined by '+'. Installed: {'+'.join(sorted(installed))}.",
        )
    return langs


async def read_capped(file: UploadFile, max_bytes: int) -> bytes:
    """Reads the upload, refusing it once it passes max_bytes."""
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ApiError(413, "file_too_large", f"Files may be at most {max_bytes // (1024 * 1024)} MB.")
    return data
