from fastapi.testclient import TestClient

import app.main as main
from app.config import Settings
from tests.conftest import BASE_ENV, render_png


def test_an_unexpected_failure_still_has_a_request_id_and_cors(monkeypatch, auth):
    def boom(*_args, **_kwargs):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(main, "read_document", boom)
    app = main.create_app(Settings.from_env({**BASE_ENV, "CORS_ORIGINS": "https://app.example"}))
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post(
        "/v1/ocr",
        headers={**auth, "Origin": "https://app.example"},
        files={"file": ("a.png", render_png("x"), "image/png")},
    )
    assert r.status_code == 500
    assert r.json()["error"] == "engine_error"
    assert r.headers.get("x-request-id")
    assert r.headers.get("access-control-allow-origin") == "https://app.example"


def test_an_oversized_upload_is_refused_even_without_a_key(make_client):
    c = make_client(MAX_FILE_MB="1")
    r = c.post("/v1/ocr", files={"file": ("big.png", b"\x89PNG\r\n\x1a\n" + b"\0" * (3 * 1024 * 1024), "image/png")})
    assert r.status_code == 413
    assert r.json()["error"] == "file_too_large"


def test_openapi_declares_the_bearer_key(client):
    spec = client.get("/openapi.json").json()
    schemes = spec["components"]["securitySchemes"].values()
    assert any(s["type"] == "http" and s["scheme"].lower() == "bearer" for s in schemes)
    assert spec["paths"]["/v1/ocr"]["post"]["security"]
    assert spec["paths"]["/v1/languages"]["get"]["security"]


def test_openapi_documents_every_ocr_response(client):
    spec = client.get("/openapi.json").json()
    responses = spec["paths"]["/v1/ocr"]["post"]["responses"]
    for status in ("200", "400", "401", "413", "415", "422", "429", "500"):
        assert status in responses, status
    assert responses["200"]["content"]["application/json"]["schema"]["$ref"].endswith("/OcrResponse")
    assert responses["422"]["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorBody")
    assert "HTTPValidationError" not in spec["components"]["schemas"]
    assert "encrypted_pdf" in responses["422"]["description"]


def test_an_upload_without_a_declared_length_is_refused(client, auth):
    def chunks():
        yield b"--b\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.png\"\r\n\r\n\x89PNG\r\n\x1a\n\r\n--b--\r\n"

    r = client.post("/v1/ocr", headers={**auth, "Content-Type": "multipart/form-data; boundary=b"}, content=chunks())
    assert r.status_code == 411
    assert r.json()["error"] == "length_required"
    assert r.headers.get("x-request-id")
