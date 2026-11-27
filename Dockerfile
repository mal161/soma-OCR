# soma-OCR: one image for laptops, container platforms and private servers.
# Build:  docker build -t soma-ocr .
# Tests:  docker build --target test -t soma-ocr:test . && docker run --rm soma-ocr:test

FROM python:3.12-slim AS base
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
