"""soma-OCR: an open-source OCR API."""

from __future__ import annotations

import os

import pytesseract
from fastapi import FastAPI

from app.config import Settings

VERSION = "0.1.0"


def installed_languages() -> list[str]:
    return sorted(l for l in pytesseract.get_languages(config="") if l != "osd")


def engine_name() -> str:
    return f"tesseract {pytesseract.get_tesseract_version()}"


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(
        title="soma-OCR",
        version=VERSION,
        description="Read printed text from scanned PDFs and JPEG/PNG images. *Soma* is Swahili for “read”.",
    )
    app.state.settings = settings

    @app.get("/health", tags=["service"])
    def health() -> dict:
        """Liveness and what this instance can read. No key needed."""
        return {"ok": True, "engine": engine_name(), "languages": installed_languages()}

    @app.get("/v1/languages", tags=["v1"])
    def languages() -> dict:
        return {"languages": installed_languages()}

    @app.post("/v1/ocr", tags=["v1"])
    def ocr() -> dict:
        raise NotImplementedError

    return app


app = create_app(Settings.from_env(os.environ))
