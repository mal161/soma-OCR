<h1>
  <picture>
    <source srcset="app/static/logo-dark.svg" media="(prefers-color-scheme: dark)">
    <img src="app/static/logo.svg" alt="soma-OCR" width="262" height="48">
  </picture>
</h1>

A small, open-source OCR service you can host yourself. Send it a scanned PDF or a photo of a document over HTTP and get the text back, page by page, with a confidence score. *Soma* is Swahili for "read".

- **Self-hosted:** one Docker image; documents never leave the server you run it on.
- **Private by design:** nothing is stored, and logs never contain document text or file names.
- **Simple API:** one endpoint, per-client API keys, OpenAPI docs at `/docs`.
- **English and Kiswahili** out of the box; any [Tesseract language](https://tesseract-ocr.github.io/tessdoc/Data-Files-in-different-versions.html) with one build setting.
- **Apache-2.0**, built on [Tesseract 5](https://github.com/tesseract-ocr/tesseract), [FastAPI](https://fastapi.tiangolo.com) and [pypdfium2](https://github.com/pypdfium2-team/pypdfium2).

It reads **printed** text. Handwriting, tables and form fields are out of scope for now.

## Quick start

```sh
docker build -t soma-ocr .
docker run --rm -p 8080:8080 -e API_KEYS="client-a:change-me-to-a-long-random-key" soma-ocr
```

Read a document:

```sh
curl -H "Authorization: Bearer change-me-to-a-long-random-key" \
     -F "file=@scan.png" \
     -F "languages=eng+swa" \
     http://localhost:8080/v1/ocr
```

```json
{
  "engine": "tesseract 5.5.0",
  "languages": "eng+swa",
  "page_count": 1,
  "pages": [{ "number": 1, "text": "The library received forty thousand books", "confidence": 95.8 }],
  "text": "The library received forty thousand books",
  "confidence": 95.8,
  "duration_ms": 156
}
```

Open <http://localhost:8080> for a short introduction to the instance, or <http://localhost:8080/docs> for the interactive API docs.

## API (v1)

| Method and path | Key | What it does |
|---|---|---|
| `POST /v1/ocr` | yes | Reads a document. `multipart/form-data`: `file` (PDF, JPEG or PNG) and optional `languages` (installed Tesseract codes joined by `+`, e.g. `eng+swa` or `chi_sim_vert`; default `DEFAULT_LANGUAGES`). |
| `POST /v1/ocr/stream` | yes | The same request, but each page is sent the moment it is read: one JSON object per line (NDJSON), `{"type": "page", "number", "text", "confidence"}` for each page, then `{"type": "done", "engine", "languages", "page_count", "confidence", "duration_ms"}`. Problems with the file are ordinary JSON errors sent before any page; a failure part-way ends the stream with `{"type": "error", "error", "message"}`. Use `curl -N` to see pages as they arrive. |
| `GET /v1/languages` | yes | `{ "languages": ["eng", "swa"] }` |
| `GET /health` | no | `{ "ok": true, "engine": "tesseract 5.5.0", "languages": [...] }` |
| `GET /openapi.json`, `GET /docs` | no | Machine-readable and interactive API docs (Swagger UI is served by the instance itself, so the docs work offline). |
| `GET /` | no | A short page for people who open the address in a browser. |

Send the key as `Authorization: Bearer <key>`. `confidence` is 0–100 (Tesseract's mean word confidence); a page with no text has `"text": ""` and confidence 0. Every response carries an `X-Request-Id` header; quote it when reporting a problem.

Errors are JSON, `{ "error": "<code>", "message": "<explanation>" }`:

| Status | `error` | When |
|---|---|---|
| 400 | `bad_request` | No `file` field, or an invalid field. |
| 400 | `unsupported_language` | A language that is not installed, or a malformed list. |
| 401 | `unauthorized` | Missing or wrong API key. |
| 411 | `length_required` | The upload has no `Content-Length` header (curl, browsers and HTTP libraries send one). |
| 413 | `file_too_large` | The file is larger than `MAX_FILE_MB` (refused before the upload is read). |
| 413 | `too_many_pages` | The PDF has more pages than `MAX_PAGES` (refused, not truncated). |
| 413 | `image_too_large` | The image is above 50 megapixels. |
| 415 | `unsupported_type` | Not a PDF, JPEG or PNG, judged by the file's content, not its name or declared type. As in PDF readers, a PDF's `%PDF-` header may start anywhere in the first 1024 bytes; a file whose header is not at the start and that does not open as a PDF is answered here too. |
| 422 | `unreadable` | The file is corrupt or cannot be opened. |
| 422 | `encrypted_pdf` | The PDF is protected with a password; send a copy saved without one. |
| 429 | `busy` | All workers are busy; retry after a few seconds. |
| 500 | `engine_error` | The OCR engine failed. |

Breaking changes will go to `/v2`; `/v1` keeps working.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `API_KEYS` | *(empty: every `/v1` request is refused)* | Comma-separated `name:key` pairs, e.g. `client-a:key1,client-b:key2`. The name appears in logs; the key never does. |
| `MAX_FILE_MB` | `10` | Largest accepted file. |
| `MAX_PAGES` | `20` | Most pages per PDF. |
| `DEFAULT_LANGUAGES` | `eng` | Languages used when a request names none. The service refuses to start if one of them is not installed. |
| `CORS_ORIGINS` | *(empty: no browser access)* | Comma-separated origins allowed to call the API from a browser. Server-to-server use needs nothing. |
| `MAX_CONCURRENT` | `2` | Documents read at once; more answers 429 `busy`. Each slot holds one page at a time and needs up to about 600 MB in the worst case (a 50-megapixel image). |
| `PORT` | `8080` | Port to listen on. |

Use long random keys (for example `openssl rand -hex 32`), one per calling system, so a key can be replaced without affecting others.

### More languages

Language packs are chosen when the image is built:

```sh
docker build --build-arg TESSERACT_LANGS="eng swa fra ara" -t soma-ocr .
```

Use Debian's `tesseract-ocr-<code>` package names without the prefix. Requests name languages as Tesseract lists them (`GET /v1/languages`), e.g. `chi_sim_vert` or `script/Latin`.

## How pages are prepared

Before Tesseract reads a page, soma-OCR:

1. turns it upright from the photo's rotation tag, converts it to greyscale and sizes it for reading (PDF pages at 300 dpi, small images enlarged);
2. evens out shadows and uneven lighting, only when the paper's brightness varies across the page, so clean scans and photocopies are left alone;
3. turns sideways or upside-down pages upright with Tesseract's orientation detection (a page with too little text to judge is left as it is);
4. straightens pages tilted by up to 10 degrees.

On the benchmark in [`bench/`](bench) this takes the mean character error rate on damaged pages from 22.7% to 2.3%, with clean pages unchanged, for about one second more per full A4 page. The results, and the options measured but not adopted, are in [bench/RESULTS.md](bench/RESULTS.md). Run it with `docker run --rm soma-ocr:test python bench/accuracy.py`.

What still helps most is a good input: a flat scan at 200–300 dpi in good light, the right languages selected, and the original digital PDF when one exists.

## Privacy

- Each document is forgotten when the response is sent. Nothing is kept in a database or on disk: uploads larger than 1 MB are buffered in a temporary file and Tesseract reads each page from a temporary image, and both are deleted when the request ends.
- Each request writes one log line: request id, client name, bytes, pages, status and duration. Never text, file names or keys.
- Host it where your documents are allowed to go. Data-protection laws (such as Kenya's Data Protection Act 2019) may require that documents stay in the country.

## Deploying

The same image runs anywhere Docker does. It listens on `$PORT`, runs as a non-root user and needs no database.

- **Your own server:** `docker run -d --restart unless-stopped -p 127.0.0.1:8080:8080 -e API_KEYS=... soma-ocr`, behind your HTTPS reverse proxy (or on a private network next to the system that calls it).
- **Vercel** (container functions, beta): Vercel may detect FastAPI and pick its Python preset, which has no Tesseract. Set the preset to Container and tell it the port:

  ```sh
  vercel link --yes --project soma-ocr
  vercel project update --framework container --yes
  printf '8080' | vercel env add PORT production
  vercel env add API_KEYS production --sensitive   # type client-a:<long random key>
  printf '4' | vercel env add MAX_FILE_MB production  # Vercel refuses bodies over 4.5 MB itself
  vercel deploy --prod
  ```
- **Render, Fly.io, Cloud Run and similar:** create a Docker web service from this repository and set `API_KEYS`.

Give it about 2 GB of memory at the default `MAX_CONCURRENT=2` (measured worst case: 1.2 GB with two 50-megapixel images at once).

## Development

Tests need Tesseract (`eng`, `swa`) and the DejaVu font, so the easiest way to run them is in Docker:

```sh
docker build --target test -t soma-ocr:test . && docker run --rm soma-ocr:test
```

On Linux with `tesseract-ocr tesseract-ocr-eng tesseract-ocr-swa fonts-dejavu-core` installed: `pip install -e ".[dev]" && pytest`.

Test documents are generated during the test run; no binary fixtures live in the repository.

### Console (`web/`)

The page at `/` and `/playground` is a small React app (Vite, Tailwind v4, shadcn/ui) in [`web/`](web). The Docker image builds it in a pinned Node stage and copies it into `app/static/console`, so the runtime image needs no Node. The server injects this instance's settings (version, languages, limits) into the page; the API is unchanged. Without a build, `/` shows a plain home page instead.

```sh
cd web
npm ci
npm test          # unit tests (vitest)
npm run build     # writes ../app/static/console
```

The Playground reads a document page by page through `/v1/ocr/stream` with the key you type, cutting PDFs over this instance's page or size limit into parts that fit and reading them one after another; the key stays in the page's memory and is never stored. The design is in [docs/design.md](docs/design.md).

## Brand

The logo files are in [`app/static`](app/static): `logo.svg` / `logo-dark.svg` (mark and wordmark), `mark.svg` / `mark-dark.svg` (mark only) and `favicon.svg` (small sizes). Rules are in [DESIGN.md](DESIGN.md).

## Licence

[Apache-2.0](LICENSE).
