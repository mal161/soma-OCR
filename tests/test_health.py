import pytest

from app.config import Settings


def test_health_reports_engine_and_languages(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["engine"].startswith("tesseract")
    assert "eng" in body["languages"]
    assert "swa" in body["languages"]


def test_openapi_lists_the_api(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    for p in ("/v1/ocr", "/v1/languages", "/health"):
        assert p in paths
    assert client.get("/docs").status_code == 200


def test_settings_from_env_parses_keys_and_defaults():
    s = Settings.from_env({"API_KEYS": "client-a:k1, client-b:k2"})
    assert s.api_keys == {"client-a": "k1", "client-b": "k2"}
    assert s.max_file_bytes == 10 * 1024 * 1024
    assert s.max_pages == 20
    assert s.default_languages == "eng"
    assert s.cors_origins == []
    assert s.max_concurrent == 2


def test_settings_reject_a_malformed_key_pair():
    with pytest.raises(ValueError):
        Settings.from_env({"API_KEYS": "oops"})
