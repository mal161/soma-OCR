import json
import re

import pytest

import app.console as console

# Like the real build: a comment mentions the placeholder before the script tag that must receive the settings.
BUILT = """<!doctype html><html><head><title>soma-OCR</title></head><body><div id="root"></div>
<!-- The server replaces __SOMA_CONFIG__ below. -->
<script id="soma-config" type="application/json">__SOMA_CONFIG__</script>
<script type="module" src="/static/console/assets/index.js"></script></body></html>"""


@pytest.fixture
def built_console(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text(BUILT, encoding="utf-8")
    monkeypatch.setattr(console, "CONSOLE_DIR", tmp_path)
    return tmp_path


def _config(html: str) -> dict:
    m = re.search(r'<script id="soma-config" type="application/json">(.*?)</script>', html, re.S)
    assert m, "config script missing"
    return json.loads(m.group(1))


def test_the_console_is_served_at_home_and_playground_with_this_instance_settings(built_console, make_client):
    client = make_client(MAX_FILE_MB="4", MAX_PAGES="12", DEFAULT_LANGUAGES="eng+swa")
    for path in ("/", "/playground"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert r.headers["content-type"].startswith("text/html")
        assert "/static/console/assets/index.js" in r.text
        cfg = _config(r.text)
        assert cfg["maxFileMb"] == 4 and cfg["maxPages"] == 12
        assert cfg["defaultLanguages"] == "eng+swa"
        assert {"eng", "swa"} <= set(cfg["languages"])
        assert cfg["engine"].startswith("tesseract")
        assert re.match(r"^\d+\.\d+\.\d+", cfg["version"])
    assert '<script id="soma-config" type="application/json">__SOMA_CONFIG__' not in client.get("/").text


def test_injected_settings_cannot_break_out_of_the_script_tag(built_console):
    html = console.console_page({"version": "</script><script>alert(1)</script>", "languages": ["eng"]})
    assert html is not None
    assert "</script><script>alert(1)" not in html
    assert _config(html)["version"] == "</script><script>alert(1)</script>"


def test_without_a_built_console_the_plain_home_page_is_served(tmp_path, monkeypatch, client):
    monkeypatch.setattr(console, "CONSOLE_DIR", tmp_path / "missing")
    r = client.get("/")
    assert r.status_code == 200
    assert 'src="/static/logo.svg"' in r.text and 'href="/docs"' in r.text
    assert client.get("/playground").status_code == 200


def test_console_routes_are_not_in_the_api_schema(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/" not in paths and "/playground" not in paths
