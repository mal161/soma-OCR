# Changelog

## 0.1.0 — first release

- `POST /v1/ocr`: read printed text from scanned PDFs and JPEG/PNG images, per page with confidence scores.
- `GET /v1/languages`, `GET /health`, OpenAPI at `/openapi.json` and `/docs`.
- Per-client API keys, one JSON error format, `X-Request-Id` on every response, metadata-only logs.
- English and Kiswahili installed by default; more languages through the `TESSERACT_LANGS` build argument.
- Logo, favicon and a short home page at `/`; the API docs use the favicon.
- Memory: one page in memory per worker, pages fitted to a 25-megapixel budget and Tesseract's size limits, PDFs hiding images over 50 megapixels refused, one OCR thread per worker.
- Transparent PNGs are read on white. Oversized uploads are refused before they are read; uploads without a length get 411.
- OpenAPI declares the bearer key and every error response.
