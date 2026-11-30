import pytest

from app.errors import ApiError
from app.inputs import detect_kind, parse_languages, pdf_header_offset

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize(
    ("data", "kind"),
    [
        (b"%PDF-1.7\n...", "pdf"),
        (b"\xef\xbb\xbf%PDF-1.4\n...", "pdf"),  # a byte-order mark before the header
        (b"Content-Type: application/pdf\r\n\r\n%PDF-1.4\n...", "pdf"),  # leftovers from a mail or HTTP export
        (b"\0" * 1023 + b"%PDF-1.7", "pdf"),  # header starting at the last byte of the first 1024
        (b"\0" * 1024 + b"%PDF-1.7", None),  # header starting after them: not a PDF, as for PDF readers
        (PNG_MAGIC + b"%PDF-1.7", "png"),
        (PNG_MAGIC + b"rest", "png"),
        (b"\xff\xd8\xff\xe0rest", "jpeg"),
        (b"PK\x03\x04zipfile", None),
        (b"hello", None),
        (b"", None),
    ],
)
def test_detect_kind_uses_magic_bytes(data, kind):
    assert detect_kind(data) == kind


def test_parse_languages_accepts_installed_languages():
    assert parse_languages("eng+swa", {"eng", "swa"}, "eng") == "eng+swa"


def test_parse_languages_falls_back_to_the_default():
    assert parse_languages(None, {"eng", "swa"}, "eng") == "eng"
    assert parse_languages("  ", {"eng", "swa"}, "eng") == "eng"


@pytest.mark.parametrize("value", ["chi_sim_vert", "eng+chi_sim_vert", "script/Latin", "eng+script/Latin+deu_latf"])
def test_parse_languages_accepts_real_traineddata_names(value):
    installed = {"eng", "swa", "chi_sim_vert", "script/Latin", "deu_latf"}
    assert parse_languages(value, installed, "eng") == value


@pytest.mark.parametrize(
    "value",
    ["eng+../../x", "fra", "eng+fra", "eng;rm", "ENG", "../eng", "script/../eng", "/eng", "eng+", "+eng", "eng++swa", "eng swa", "eng\nswa", "a" * 65],
)
def test_parse_languages_refuses_unsafe_or_missing_languages(value):
    # Malformed names are refused even when the engine lists them as installed.
    installed = {"eng", "swa", "../eng", "script/../eng", "/eng", "eng swa", "a" * 65}
    with pytest.raises(ApiError) as e:
        parse_languages(value, installed, "eng")
    assert e.value.status == 400
    assert e.value.code == "unsupported_language"


def test_ocr_refuses_a_text_file_named_png(client, auth):
    r = client.post("/v1/ocr", headers=auth, files={"file": ("x.png", b"just some text", "image/png")})
    assert r.status_code == 415
    assert r.json()["error"] == "unsupported_type"


def test_ocr_refuses_a_zip_declared_as_png(client, auth):
    r = client.post("/v1/ocr", headers=auth, files={"file": ("x.png", b"PK\x03\x04" + b"\0" * 100, "image/png")})
    assert r.status_code == 415


def test_ocr_refuses_a_file_over_the_limit(make_client, auth):
    c = make_client(MAX_FILE_MB="1")
    big = PNG_MAGIC + b"\0" * (1536 * 1024)
    r = c.post("/v1/ocr", headers=auth, files={"file": ("big.png", big, "image/png")})
    assert r.status_code == 413
    assert r.json()["error"] == "file_too_large"


def test_ocr_without_a_file_is_a_bad_request(client, auth):
    r = client.post("/v1/ocr", headers=auth, data={"languages": "eng"})
    assert r.status_code == 400
    assert r.json()["error"] == "bad_request"


def test_ocr_refuses_an_unsupported_language(client, auth):
    r = client.post("/v1/ocr", headers=auth, data={"languages": "eng+../../x"}, files={"file": ("a.png", PNG_MAGIC, "image/png")})
    assert r.status_code == 400
    assert r.json()["error"] == "unsupported_language"


def test_ocr_needs_a_key_before_anything_else(client):
    r = client.post("/v1/ocr", files={"file": ("x.png", b"text", "image/png")})
    assert r.status_code == 401


def test_pdf_header_offset_says_where_the_header_starts():
    assert pdf_header_offset(b"%PDF-1.7\n") == 0
    assert pdf_header_offset(b"junk\r\n%PDF-1.7\n") == 6
    assert pdf_header_offset(b"\0" * 1024 + b"%PDF-1.7") is None
    assert pdf_header_offset(b"hello") is None
