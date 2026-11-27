# Changelog

## 0.1.0 — first release

- `POST /v1/ocr`: read printed text from scanned PDFs and JPEG/PNG images, per page with confidence scores.
- `GET /v1/languages`, `GET /health`, OpenAPI at `/openapi.json` and `/docs`.
- Per-client API keys, one JSON error format, `X-Request-Id` on every response, metadata-only logs.
- English and Kiswahili installed by default; more languages through the `TESSERACT_LANGS` build argument.
- Logo, favicon and a short home page at `/`; the API docs use the favicon.
