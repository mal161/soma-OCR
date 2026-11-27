"""Checks on what a client sends, before anything reaches the OCR engine."""

from __future__ import annotations

import re
from typing import Literal

from fastapi import UploadFile

from app.errors import ApiError

Kind = Literal["pdf", "png", "jpeg"]
_LANGS = re.compile(r"^[a-z_]{3,8}(\+[a-z_]{3,8})*$")


def detect_kind(data: bytes) -> Kind | None:
    """The file's real type from its first bytes; the declared content type is ignored."""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    return None


def parse_languages(value: str | None, installed: set[str], default: str) -> str:
    """A '+'-joined list of installed Tesseract language codes, e.g. 'eng+swa'."""
    langs = (value or "").strip() or default
    if not _LANGS.fullmatch(langs) or any(l not in installed for l in langs.split("+")):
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
