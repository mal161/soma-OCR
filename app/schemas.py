"""Response shapes, so /openapi.json and /docs describe exactly what the service returns."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    error: str = Field(description="Machine-readable code, e.g. unsupported_type.", examples=["unsupported_type"])
    message: str = Field(description="What went wrong and how to fix it.")


class PageOut(BaseModel):
    number: int = Field(description="1-based page number.")
    text: str
    confidence: float = Field(ge=0, le=100, description="Mean word confidence, 0–100; 0 when the page has no text.")


class OcrResponse(BaseModel):
    engine: str = Field(examples=["tesseract 5.5.0"])
    languages: str = Field(examples=["eng+swa"])
    page_count: int
    pages: list[PageOut]
    text: str = Field(description="All pages' text, separated by blank lines.")
    confidence: float = Field(ge=0, le=100, description="Word-weighted mean over all pages.")
    duration_ms: int


class LanguagesOut(BaseModel):
    languages: list[str] = Field(examples=[["eng", "swa"]])


class HealthOut(BaseModel):
    ok: bool
    engine: str
    languages: list[str]


def _err(description: str) -> dict:
    return {"model": ErrorBody, "description": description}


AUTH_RESPONSES: dict[int | str, dict] = {401: _err("Missing or wrong API key (`unauthorized`).")}

OCR_RESPONSES: dict[int | str, dict] = {
    400: _err("`bad_request` (no `file` field) or `unsupported_language`."),
    **AUTH_RESPONSES,
    413: _err("`file_too_large`, `too_many_pages` or `image_too_large`."),
    415: _err("`unsupported_type`: not a PDF, JPEG or PNG (judged by content)."),
    422: _err("`unreadable`: the file is corrupt or cannot be opened; `encrypted_pdf`: the PDF needs a password."),
    429: _err("`busy`: every worker is busy; retry in a few seconds."),
    500: _err("`engine_error`: the OCR engine failed."),
}
