"""soma-OCR: an open-source OCR API."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from pathlib import Path

import pytesseract
from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.auth import require_client
from app.config import Settings
from app.errors import ApiError, install_error_handlers
from app.console import console_page
from app.home import home_page
from app.schemas import AUTH_RESPONSES, OCR_RESPONSES, HealthOut, LanguagesOut, OcrResponse
from app.inputs import detect_kind, parse_languages, pdf_header_offset, read_capped, unknown_languages
from app.ocr import engine_name, iter_pages, read_document

VERSION = "0.1.0"
STATIC = Path(__file__).resolve().parent / "static"
BODY_OVERHEAD = 64 * 1024  # multipart boundaries and the languages field
log = logging.getLogger("soma_ocr")


def installed_languages() -> list[str]:
    return sorted(l for l in pytesseract.get_languages(config="") if l != "osd")


class RequestIdAndLog:
    """The outermost layer: gives every HTTP response an X-Request-Id, including the CORS preflight answers that
    CORSMiddleware sends without calling the app, and logs one metadata line per request: never document text,
    file names or keys."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        rid = uuid.uuid4().hex
        state = scope.setdefault("state", {})  # what handlers see as request.state
        state["request_id"] = rid
        started = time.perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-Id"] = rid
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            log.info(
                "request id=%s method=%s path=%s client=%s bytes=%s pages=%s status=%s duration_ms=%d",
                rid,
                scope["method"],
                scope["path"],
                state.get("client", "-"),
                state.get("bytes", "-"),
                state.get("pages", "-"),
                status,
                (time.perf_counter() - started) * 1000,
            )


def check_default_languages(settings: Settings) -> None:
    """Fails at startup, not on the first request, when DEFAULT_LANGUAGES names a language that is not installed."""
    installed = installed_languages()
    missing = unknown_languages(settings.default_languages, set(installed))
    if missing:
        raise ValueError(
            f"DEFAULT_LANGUAGES names languages that are not installed: {'+'.join(missing)}. "
            f"Installed: {'+'.join(installed)}. Install more with the TESSERACT_LANGS build argument."
        )


def create_app(settings: Settings) -> FastAPI:
    check_default_languages(settings)
    app = FastAPI(
        title="soma-OCR",
        version=VERSION,
        description="Read printed text from scanned PDFs and JPEG/PNG images. *Soma* is Swahili for “read”.",
        docs_url=None,
    )
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    app.state.settings = settings
    app.state.slots = threading.BoundedSemaphore(settings.max_concurrent)
    install_error_handlers(app)
    if not settings.api_keys:
        log.warning("API_KEYS is empty: every /v1 request will be refused.")

    @app.middleware("http")
    async def size_checks_and_errors(request: Request, call_next):
        declared = request.headers.get("content-length", "")
        try:
            if request.method == "POST" and not declared.isdigit():
                # Without a declared length the body could only be measured by reading (and spooling) all of it.
                response = JSONResponse(
                    {"error": "length_required", "message": "Send the upload with a Content-Length header."},
                    status_code=411,
                )
            elif declared.isdigit() and int(declared) > settings.max_file_bytes + BODY_OVERHEAD:
                # Refused before reading a byte of the body, and before the key is checked.
                response = JSONResponse(
                    {"error": "file_too_large", "message": f"Files may be at most {settings.max_file_bytes // (1024 * 1024)} MB."},
                    status_code=413,
                )
            else:
                response = await call_next(request)
        except Exception as e:  # anything unhandled still gets our error format, CORS headers and the request id
            log.error("unhandled %s id=%s", type(e).__name__, request.state.request_id)
            response = JSONResponse(
                {"error": "engine_error", "message": "The OCR engine failed on this request."}, status_code=500
            )
        return response

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
            expose_headers=["X-Request-Id"],
        )
    # Added last, so it wraps everything above (the CORS preflight answers included).
    app.add_middleware(RequestIdAndLog)

    def instance_config() -> dict:
        return {
            "version": VERSION,
            "engine": engine_name(),
            "languages": installed_languages(),
            "defaultLanguages": settings.default_languages,
            "maxFileMb": settings.max_file_bytes // (1024 * 1024),
            "maxPages": settings.max_pages,
        }

    @app.get("/", include_in_schema=False, response_class=HTMLResponse)
    @app.get("/playground", include_in_schema=False, response_class=HTMLResponse)
    def home() -> str:
        # The console (web/) when it was built; otherwise the plain page, so the service never lacks a home page.
        return console_page(instance_config()) or home_page(
            VERSION, engine_name(), installed_languages(), settings.default_languages
        )

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(STATIC / "favicon.svg", media_type="image/svg+xml")

    @app.get("/docs", include_in_schema=False)
    def docs() -> HTMLResponse:
        # Swagger UI is vendored in app/static/swagger (see VENDORED.txt): the docs work offline and call no CDN.
        # No validator badge, which would send the spec's address to the public Swagger validator.
        return get_swagger_ui_html(
            openapi_url="/openapi.json",
            title="soma-OCR API",
            swagger_js_url="/static/swagger/swagger-ui-bundle.js",
            swagger_css_url="/static/swagger/swagger-ui.css",
            swagger_favicon_url="/static/favicon.svg",
            swagger_ui_parameters={"validatorUrl": None},
        )

    @app.get("/health", tags=["service"], response_model=HealthOut)
    def health() -> dict:
        """Liveness and what this instance can read. No key needed."""
        return {"ok": True, "engine": engine_name(), "languages": installed_languages()}

    @app.get("/v1/languages", tags=["v1"], response_model=LanguagesOut, responses=AUTH_RESPONSES)
    def languages(_: str = Depends(require_client)) -> dict:
        """Installed OCR languages (Tesseract codes)."""
        return {"languages": installed_languages()}

    @app.post("/v1/ocr", tags=["v1"], response_model=OcrResponse, responses=OCR_RESPONSES)
    async def ocr(
        request: Request,
        _: str = Depends(require_client),
        file: UploadFile | None = File(None, description="A PDF, JPEG or PNG."),
        languages: str | None = Form(None, description="Tesseract codes joined by '+', e.g. eng+swa."),
    ) -> dict:
        """Read the text of a scanned PDF or an image."""
        if file is None:
            raise ApiError(400, "bad_request", "Send the document in a multipart field named 'file'.")
        data = await read_capped(file, settings.max_file_bytes)
        request.state.bytes = len(data)
        kind = detect_kind(data)
        if kind is None:
            raise ApiError(415, "unsupported_type", "Only PDF, JPEG and PNG files can be read.")
        langs = parse_languages(languages, set(installed_languages()), settings.default_languages)
        # A full house answers 429 at once rather than queueing: callers retry, and memory stays bounded.
        if not app.state.slots.acquire(blocking=False):
            raise ApiError(429, "busy", "All OCR workers are busy. Retry in a few seconds.")
        try:
            offset = pdf_header_offset(data) if kind == "pdf" else 0
            result = await run_in_threadpool(read_document, data, kind, langs, settings.max_pages, offset or 0)
        finally:
            app.state.slots.release()
        request.state.pages = len(result.pages)
        return result.to_json()

    @app.post(
        "/v1/ocr/stream",
        tags=["v1"],
        responses={
            200: {
                "description": "One JSON object per line (NDJSON): `{\"type\": \"page\", \"number\", \"text\", \"confidence\"}` "
                "for each page as soon as it is read, then `{\"type\": \"done\", \"engine\", \"languages\", \"page_count\", "
                "\"confidence\", \"duration_ms\"}`. A failure part-way ends the stream with `{\"type\": \"error\", \"error\", "
                "\"message\"}`.",
                "content": {"application/x-ndjson": {}},
            },
            **OCR_RESPONSES,
        },
    )
    async def ocr_stream(
        request: Request,
        _: str = Depends(require_client),
        file: UploadFile | None = File(None, description="A PDF, JPEG or PNG."),
        languages: str | None = Form(None, description="Tesseract codes joined by '+', e.g. eng+swa."),
    ) -> StreamingResponse:
        """Read a document like /v1/ocr, but get each page the moment it is read instead of waiting for the whole file.

        Problems with the file (type, size, page count, password, language) are ordinary JSON errors, sent before any page."""
        if file is None:
            raise ApiError(400, "bad_request", "Send the document in a multipart field named 'file'.")
        data = await read_capped(file, settings.max_file_bytes)
        request.state.bytes = len(data)
        kind = detect_kind(data)
        if kind is None:
            raise ApiError(415, "unsupported_type", "Only PDF, JPEG and PNG files can be read.")
        langs = parse_languages(languages, set(installed_languages()), settings.default_languages)
        if not app.state.slots.acquire(blocking=False):
            raise ApiError(429, "busy", "All OCR workers are busy. Retry in a few seconds.")
        started = time.perf_counter()
        offset = pdf_header_offset(data) if kind == "pdf" else 0
        pages = iter_pages(data, kind, langs, settings.max_pages, offset or 0)
        try:
            # The file is opened and its first page read before answering, so problems with it are JSON errors.
            first = await run_in_threadpool(next, pages, None)
        except BaseException:
            pages.close()
            app.state.slots.release()
            raise

        async def lines():
            count, weighted, words = 0, 0.0, 0
            current = first
            try:
                while current is not None:
                    page, n = current
                    count, weighted, words = count + 1, weighted + page.confidence * n, words + n
                    yield json.dumps({"type": "page", "number": page.number, "text": page.text, "confidence": page.confidence}) + "\n"
                    current = await run_in_threadpool(next, pages, None)
                yield json.dumps(
                    {
                        "type": "done",
                        "engine": engine_name(),
                        "languages": langs,
                        "page_count": count,
                        "confidence": round(weighted / words, 1) if words else 0.0,
                        "duration_ms": int((time.perf_counter() - started) * 1000),
                    }
                ) + "\n"
            except ApiError as e:
                yield json.dumps({"type": "error", "error": e.code, "message": e.message}) + "\n"
            except Exception as e:
                log.error("stream failed %s id=%s", type(e).__name__, request.state.request_id)
                yield json.dumps({"type": "error", "error": "engine_error", "message": "The OCR engine failed on this request."}) + "\n"
            finally:
                pages.close()
                app.state.slots.release()
                request.state.pages = count

        return StreamingResponse(lines(), media_type="application/x-ndjson")

    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
app = create_app(Settings.from_env(os.environ))
