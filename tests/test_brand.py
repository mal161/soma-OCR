def test_home_page_introduces_the_service(client, monkeypatch, tmp_path):
    # The plain page is what "/" serves when the console (web/) has not been built.
    import app.console as console

    monkeypatch.setattr(console, "CONSOLE_DIR", tmp_path / "missing")
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    html = r.text
    assert "soma-OCR" in html
    assert 'src="/static/logo.svg"' in html
    assert 'rel="icon"' in html and "/static/favicon.svg" in html
    assert 'href="/docs"' in html
    assert "eng" in html and "swa" in html  # this instance's installed languages


def test_logo_and_favicon_are_served_as_svg(client):
    for path in ("/static/logo.svg", "/static/mark.svg", "/static/favicon.svg", "/favicon.ico"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert r.headers["content-type"].startswith("image/svg+xml"), path
        assert "<title" in r.text and "soma-OCR" in r.text, path


def test_api_docs_use_the_favicon(client):
    r = client.get("/docs")
    assert r.status_code == 200
    assert "/static/favicon.svg" in r.text


def test_home_page_is_not_in_the_api_schema(client):
    assert "/" not in client.get("/openapi.json").json()["paths"]
