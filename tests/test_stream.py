"""POST /v1/ocr/stream: the same reading as /v1/ocr, but each page is sent the moment it is read (NDJSON)."""

import json

from tests.conftest import render_png, render_scanned_pdf


def _stream(client, auth, data: bytes, name: str = "scan.pdf", mime: str = "application/pdf", **form):
    return client.post("/v1/ocr/stream", headers=auth, data=form, files={"file": (name, data, mime)})


def _lines(r) -> list[dict]:
    return [json.loads(line) for line in r.text.splitlines() if line.strip()]


def test_streams_one_line_per_page_then_a_summary(client, auth):
    pdf = render_scanned_pdf(["First page mentions the river", "Second page mentions the mountain", "Third page mentions the lake"])
    r = _stream(client, auth, pdf)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/x-ndjson")
    assert r.headers.get("x-request-id")
    lines = _lines(r)
    pages = [l for l in lines if l["type"] == "page"]
    assert [p["number"] for p in pages] == [1, 2, 3]
    assert "river" in pages[0]["text"].lower() and "lake" in pages[2]["text"].lower()
    assert all(0 <= p["confidence"] <= 100 for p in pages)
    done = lines[-1]
    assert done["type"] == "done"
    assert done["page_count"] == 3 and done["engine"].startswith("tesseract") and done["languages"] == "eng"
    assert isinstance(done["duration_ms"], int) and 0 <= done["confidence"] <= 100


def test_streamed_pages_match_the_regular_endpoint(client, auth):
    pdf = render_scanned_pdf(["Both endpoints read the same words", "Page two of the same scan"])
    regular = client.post("/v1/ocr", headers=auth, files={"file": ("scan.pdf", pdf, "application/pdf")}).json()
    streamed = [l for l in _lines(_stream(client, auth, pdf)) if l["type"] == "page"]
    assert [p["text"] for p in streamed] == [p["text"] for p in regular["pages"]]
    assert [p["confidence"] for p in streamed] == [p["confidence"] for p in regular["pages"]]


def test_problems_known_before_reading_are_ordinary_json_errors(client, auth, make_client):
    assert client.post("/v1/ocr/stream", files={"file": ("a.png", render_png("x"), "image/png")}).status_code == 401
    r = _stream(client, auth, b"plain text, not a scan", name="notes.txt", mime="text/plain")
    assert r.status_code == 415 and r.json()["error"] == "unsupported_type"
    limited = make_client(MAX_PAGES="1")
    r = _stream(limited, auth, render_scanned_pdf(["one", "two"]))
    assert r.status_code == 413 and r.json()["error"] == "too_many_pages"


def test_answers_busy_at_once_when_every_slot_is_taken_and_frees_its_slot_when_done(client, auth):
    slots = client.app.state.slots
    taken = 0
    while slots.acquire(blocking=False):
        taken += 1
    try:
        r = _stream(client, auth, render_png("busy"), name="a.png", mime="image/png")
        assert r.status_code == 429 and r.json()["error"] == "busy"
    finally:
        for _ in range(taken):
            slots.release()
    # A finished stream gives its slot back: as many streams as there are slots can run one after another.
    for _ in range(taken + 1):
        assert _stream(client, auth, render_png("again"), name="a.png", mime="image/png").status_code == 200
    assert slots.acquire(blocking=False)
    slots.release()


def test_the_stream_endpoint_is_documented(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/v1/ocr/stream" in paths
    assert "429" in paths["/v1/ocr/stream"]["post"]["responses"]
