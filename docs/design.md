# soma-OCR — design

*Soma* is Swahili for "read". The product and its repository are named **soma-OCR**.

## Intent and why

Many systems receive scanned documents and photos of paper — letters, receipts, forms — and need their text: to summarise them, search them or check them. Cloud OCR services are not open source and send documents to another country, which public bodies under data-protection laws (such as Kenya's Data Protection Act 2019) often cannot do. soma-OCR is a small, self-hostable OCR service any developer can run with one `docker run`, call over HTTP with an API key, and host wherever their documents are allowed to go.

Success: a developer who has never seen soma-OCR reads the README, starts it locally, sends a scanned PDF with curl and gets its text back with a confidence score, in under ten minutes; and can deploy the same image to Vercel, Render or their own server.

## Goals

1. Read printed text from scanned PDFs and JPEG/PNG images, returning text per page with a confidence score.
2. A small, stable, versioned HTTP API (`/v1`) with per-client API keys and machine-readable docs (OpenAPI).
3. One Docker image that runs the same on a laptop, a container platform or a private server.
4. Privacy by design: documents are processed and forgotten; document text never appears in logs.
5. Easy to extend: more languages through a build setting; the engine can be swapped behind the same API later.

## Non-goals

- Handwriting, tables/layout/form-field extraction, translation, search, storing documents.
- Accounts, sign-ups, billing, per-client quotas or a dashboard (a hosted platform may come later; nothing in this design should block it).

## Anti-goals

- Keeping documents or their text after answering, or logging text or file names.
- Code, names, defaults, examples or docs that assume one particular client application.
- Non-permissive dependencies (AGPL/GPL libraries linked into the service) that would stop others from hosting or modifying it.

## Constraints

- Open source under **Apache-2.0**; dependencies permissive (Apache/MIT/BSD). Tesseract (Apache-2.0) is the engine; PDF pages are rendered with **pypdfium2** (not PyMuPDF, which is AGPL).
- Must run within common serverless container limits: ~2 GB memory, 1 vCPU, a few minutes per request, request bodies of ~4.5 MB on some hosts (Vercel).
- Must start without any external service (no database, no queue).

## Design

- **Stack:** Python 3.12, FastAPI + Uvicorn, Tesseract 5, pypdfium2, Pillow (greyscale, EXIF rotation, upscaling small images). Runs as a non-root user and listens on `$PORT` (default 8080).
- **Languages:** the image installs Tesseract language packs from a build argument, `TESSERACT_LANGS` (default `eng swa` — English and Kiswahili); `DEFAULT_LANGUAGES` (default `eng`) is used when a request names none and is checked against the installed languages at startup. Requests may ask only for installed languages.
- **API v1:**
  - `POST /v1/ocr` — `multipart/form-data`: `file` (PDF, JPEG or PNG) and optional `languages` (e.g. `eng+swa`). Header `Authorization: Bearer <key>`.
    200: `{ "engine": "tesseract 5.x", "languages": "eng+swa", "page_count": n, "pages": [{ "number": 1, "text": "...", "confidence": 0–100 }], "text": "...", "confidence": 0–100, "duration_ms": n }`.
    Errors as JSON `{ "error": "<code>", "message": "..." }`: 400 bad request or unsupported language, 401 missing/wrong key, 413 file too large or too many pages, 415 unsupported type (checked by the file's magic bytes, not its declared type; a PDF header may start within the first 1024 bytes), 422 unreadable or corrupt file or password-protected PDF (`encrypted_pdf`), 429 too busy, 500 engine failure. Every response carries an `X-Request-Id`.
  - `GET /v1/languages` — installed languages (needs a key).
  - `GET /health` — `{ ok, engine, languages }`, no key, no counts.
  - OpenAPI at `/openapi.json` and interactive docs at `/docs` (Swagger UI served by the instance, no CDN).
  - Breaking changes go to a new version (`/v2`) while `/v1` keeps working.
- **Settings (env):** `API_KEYS` (`name:key` pairs, comma-separated; e.g. `client-a:…,client-b:…`), `MAX_FILE_MB` (10), `MAX_PAGES` (20, beyond which a document is refused, not truncated), `DEFAULT_LANGUAGES`, `CORS_ORIGINS` (empty = no browser access; server-to-server by default), `PORT`. Keys are compared in constant time; the key's *name* appears in logs, the key never does.
- **Privacy:** each request's files live in memory or a per-request temporary directory deleted before responding. Logs: request id, client name, bytes, pages, duration, status — never text or file names.
- **Tests (pytest):** fixtures are generated in the test run (Pillow renders known English and Kiswahili sentences to a PNG and to an image-only PDF); tests check the recognised text, confidence, page limits and every error code, plus an **independence check** that fails if the repository mentions any particular client application.
- **Repository:** public `mal161/soma-OCR`, with README (what it is, quick start, curl examples, settings, deploying to Vercel / Render / a server), `docs/design.md` (this document), LICENSE (Apache-2.0), CHANGELOG, Dockerfile at the root, and GitHub Actions running the tests.
- **Hosting:** any Docker host. Vercel container functions (beta) work within their limits; Render or a private server are documented alternatives.

## Left to the builder

- Exact preprocessing (thresholding, deskew) as long as the fixtures read correctly; worker concurrency and the 429 rule.

## Decisions in v0.1

- **Preprocessing:** EXIF rotation, greyscale, and ×2 upscaling when the shorter side is under 1,000 px. No thresholding or deskew yet.
- **Image size guard:** images above 50 megapixels are refused with 413 `image_too_large`, checked from the file header before decoding; PDF pages are rendered at 300 dpi, or lower for oversized pages so no page exceeds that size.
- **Concurrency:** `MAX_CONCURRENT` (default 2) documents are read at once; when every slot is taken the service answers 429 `busy` immediately instead of queueing, so memory stays bounded and callers retry.
- **Confidence:** a page's confidence is the mean of Tesseract's word confidences; the document's is the word-weighted mean over its pages; a page with no words has text `""` and confidence 0.

## Decisions after v0.1: page clean-up

- Every page gets orientation detection, deskew and (when the background is uneven) shadow removal before reading, configured in `app/ocr.py` `OcrOptions` and measured by `bench/accuracy.py`.
- Orientation detection runs on every page, not only on low-confidence ones: a sideways receipt was read 30% wrong at 96% confidence, so confidence cannot decide it.
- Shadow removal is skipped when the paper's brightness varies by fewer than 40 grey levels: on evenly lit photocopies it only amplified speckle (a letter went from 0% to 0.5% errors).
- Not adopted, with numbers in `bench/RESULTS.md`: Tesseract's "best" models (small gain on the worst page only, 25% slower, 15 MB larger), a contrast stretch on every page (mixed), and single-column layout by default (fixes receipts but would mis-order multi-column documents; a candidate for an opt-in setting).

