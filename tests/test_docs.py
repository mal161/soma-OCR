"""/docs works offline: Swagger UI is served by the instance itself, never from a CDN."""

import re


def test_api_docs_load_swagger_ui_from_this_instance(client):
    html = client.get("/docs").text
    assert "/static/swagger/swagger-ui-bundle.js" in html
    assert "/static/swagger/swagger-ui.css" in html
    external = re.findall(r"""(?:src|href)=["'](https?:)?//""", html)
    assert external == [], "the docs page must not load anything from another host"
    assert '"validatorUrl": null' in html  # no badge calling the public validator


def test_swagger_ui_assets_are_served(client):
    js = client.get("/static/swagger/swagger-ui-bundle.js")
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]
    assert "SwaggerUIBundle" in js.text
    css = client.get("/static/swagger/swagger-ui.css")
    assert css.status_code == 200
    assert css.headers["content-type"].startswith("text/css")


def test_the_authorize_button_has_a_scheme_to_offer(client):
    # Swagger UI shows "Authorize" when the spec declares a security scheme; keep it declared.
    schemes = client.get("/openapi.json").json()["components"]["securitySchemes"]
    assert any(s.get("scheme", "").lower() == "bearer" for s in schemes.values())
