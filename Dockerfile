# soma-OCR: one image for laptops, container platforms and private servers.
# Build:  docker build -t soma-ocr .
# Tests:  docker build --target test -t soma-ocr:test . && docker run --rm soma-ocr:test

# The console (web/): built here and copied into the service, so the runtime image needs no Node.
# Pinned like the Python base (`docker buildx imagetools inspect node:22.23.5-trixie-slim`).
FROM node:22.23.5-trixie-slim@sha256:f0960f8dc047f358e3fb428f36ccba21732194fa5f0cac849f401e63e62fb9e6 AS console
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm test && npm run build -- --outDir /console --emptyOutDir

# Base pinned to an exact Python and Debian release and to the content digest of its multi-platform index
# (`docker buildx imagetools inspect python:3.12.16-slim-trixie`), so every build starts from the same bytes.
# To update: pick the new tag, read its index digest the same way, change both, and run the tests.
FROM python:3.12.16-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS base
# Tesseract language packs to install (space-separated Tesseract codes, e.g. "eng swa fra").
ARG TESSERACT_LANGS="eng swa"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr fonts-dejavu-core \
    $(for l in $TESSERACT_LANGS; do printf 'tesseract-ocr-%s ' "$l"; done) \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY pyproject.toml README.md ./
COPY app ./app
COPY --from=console /console ./app/static/console
RUN pip install --no-cache-dir .

FROM base AS test
RUN pip install --no-cache-dir ".[dev]"
# The whole repository, so the independence test sees every file (.dockerignore keeps out .git and env files).
COPY . .
CMD ["pytest", "-q"]

FROM base AS runtime
RUN useradd --create-home --uid 10001 soma
USER soma
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
