import logging

from tests.conftest import KEY_A


def test_missing_key_is_unauthorized(client):
    r = client.get("/v1/languages")
    assert r.status_code == 401
    assert r.json()["error"] == "unauthorized"
    assert r.json()["message"]


def test_wrong_key_is_unauthorized(client):
    r = client.get("/v1/languages", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401
    assert r.json()["error"] == "unauthorized"


def test_valid_key_lists_languages(client, auth):
    r = client.get("/v1/languages", headers=auth)
    assert r.status_code == 200
    assert "eng" in r.json()["languages"]


def test_no_keys_configured_refuses_everyone(make_client):
    c = make_client(API_KEYS="")
    assert c.get("/v1/languages", headers={"Authorization": "Bearer "}).status_code == 401


def test_every_response_has_a_request_id(client, auth):
    ids = {
        client.get("/health").headers.get("x-request-id"),
        client.get("/v1/languages").headers.get("x-request-id"),
        client.get("/v1/languages", headers=auth).headers.get("x-request-id"),
        client.get("/nowhere").headers.get("x-request-id"),
    }
    assert None not in ids
    assert len(ids) == 4


def test_unknown_path_uses_the_error_format(client):
    r = client.get("/nowhere")
    assert r.status_code == 404
    assert r.json()["error"] == "not_found"


def test_log_names_the_client_never_the_key(client, auth, caplog):
    with caplog.at_level(logging.INFO, logger="soma_ocr"):
        client.get("/v1/languages", headers=auth)
    lines = [rec.getMessage() for rec in caplog.records if rec.name == "soma_ocr"]
    assert any("client-a" in line and "status=200" in line for line in lines)
    assert not any(KEY_A in line for line in lines)


def test_cors_is_off_by_default(client):
    r = client.get("/health", headers={"Origin": "https://app.example"})
    assert "access-control-allow-origin" not in r.headers


def test_cors_allows_configured_origins(make_client):
    c = make_client(CORS_ORIGINS="https://app.example")
    r = c.get("/health", headers={"Origin": "https://app.example"})
    assert r.headers.get("access-control-allow-origin") == "https://app.example"


def test_a_cors_preflight_has_a_request_id(make_client):
    c = make_client(CORS_ORIGINS="https://app.example")
    preflight = {"Origin": "https://app.example", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"}
    r = c.options("/v1/ocr", headers=preflight)
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "https://app.example"
    assert r.headers.get("x-request-id")
    refused = c.options("/v1/ocr", headers={**preflight, "Origin": "https://other.example"})
    assert refused.status_code == 400
    assert refused.headers.get("x-request-id")


def test_preflights_are_logged_like_other_requests(make_client, caplog):
    c = make_client(CORS_ORIGINS="https://app.example")
    with caplog.at_level(logging.INFO, logger="soma_ocr"):
        r = c.options("/v1/ocr", headers={"Origin": "https://app.example", "Access-Control-Request-Method": "POST"})
    rid = r.headers["x-request-id"]
    assert any(f"id={rid}" in rec.getMessage() and "method=OPTIONS" in rec.getMessage() for rec in caplog.records)
