# Changelog

## Unreleased

- The Playground reads PDFs of any length: a PDF over the instance's page or size limit is cut into parts in the browser (up to `MAX_PAGES` pages each, fewer if a part would be over `MAX_FILE_MB`), read one part after another through `/v1/ocr/stream`, and shown with its pages numbered straight through, so pages appear as each is read. A part that fails stops the reading, keeps the pages already read, and says which pages it could not read. The service's own limits are unchanged; PDFs up to 100 MB can be chosen.
- `POST /v1/ocr/stream`: read a document page by page. Each page is sent as one JSON line (NDJSON) the moment it is read, then a summary line, so callers no longer wait for the whole file; nothing is stored. The console's Playground uses it and shows pages as they arrive. `/v1/ocr` is unchanged.
- Better reading of imperfect pages: sideways and upside-down pages are turned upright (Tesseract's orientation detection), pages tilted by up to 10 degrees are straightened, and shadows or uneven lighting are evened out (only on unevenly lit pages, so clean scans and photocopies are untouched). On the new benchmark (`bench/accuracy.py`, results in `bench/RESULTS.md`) the mean character error rate on damaged pages falls from 22.7% to 2.3%, clean pages are unchanged, and a full A4 page takes about one second longer.
- A console at `/`: Overview (this instance's status, engine, languages and limits, with a ready-to-copy request for its own address) and a Playground at `/playground` to read a document in the browser, page by page with confidence, the JSON response and the equivalent curl. Built with React, Vite, Tailwind and shadcn/ui in `web/`, compiled into the image by a pinned Node stage; fonts (Roboto, Roboto Mono) are bundled, so the page calls no third party. The key typed in the Playground is kept in memory only. Without a build, `/` serves the previous plain page.
- PDFs with stray bytes before the `%PDF-` header (within the first 1024 bytes, as PDF readers allow) are read instead of refused with 415. The safeguards still apply, including the refusal of PDFs hiding huge images. A file with such a prefix that does not open as a PDF is still answered 415 `unsupported_type` (it is most likely another kind of file that merely contains the marker); `unreadable` stays for files that start with the header.
- Language codes: every installed traineddata name is accepted, including long ones such as `chi_sim_vert` and script models such as `script/Latin`; anything else, and any name containing a dot, is still refused.
- `DEFAULT_LANGUAGES` is checked at startup: a malformed value stops the service with a message quoting the value; a language that is not installed stops it with a message naming that language and the installed ones.
- Password-protected PDFs get their own error, 422 `encrypted_pdf`, instead of `unreadable`. Documented in the OpenAPI responses and the README.
- CORS preflight (`OPTIONS`) answers carry an `X-Request-Id` and are logged like every other request.
- The Docker base image is pinned to an exact version and digest (`python:3.12.16-slim-trixie@sha256:5b5f…5016`).
- `/docs` serves Swagger UI 5.34.1 from the instance itself (`app/static/swagger`, see `VENDORED.txt`) instead of a CDN, with the validator badge turned off: the docs work offline and call no third party.

## 0.1.0 — first release

- `POST /v1/ocr`: read printed text from scanned PDFs and JPEG/PNG images, per page with confidence scores.
- `GET /v1/languages`, `GET /health`, OpenAPI at `/openapi.json` and `/docs`.
- Per-client API keys, one JSON error format, `X-Request-Id` on every response, metadata-only logs.
- English and Kiswahili installed by default; more languages through the `TESSERACT_LANGS` build argument.
- Logo, favicon and a short home page at `/`; the API docs use the favicon.
- Memory: one page in memory per worker, pages fitted to a 25-megapixel budget and Tesseract's size limits, PDFs hiding images over 50 megapixels refused, one OCR thread per worker.
- Transparent PNGs are read on white. Oversized uploads are refused before they are read; uploads without a length get 411.
- OpenAPI declares the bearer key and every error response.
