import pytest

from tests.conftest import blank_png, encrypted_pdf, render_png, render_rotated_jpeg, render_scanned_pdf


def _post(client, auth, data: bytes, name: str = "doc.png", mime: str = "image/png", **form):
    return client.post("/v1/ocr", headers=auth, data=form, files={"file": (name, data, mime)})


def test_reads_english_from_a_png(client, auth):
    r = _post(client, auth, render_png("The library received forty thousand books"))
    assert r.status_code == 200, r.text
    body = r.json()
    text = body["text"].lower()
    for word in ("library", "forty", "books"):
        assert word in text
    assert body["confidence"] >= 70
    assert body["page_count"] == 1
    assert body["pages"][0]["number"] == 1
    assert body["engine"].startswith("tesseract")
    assert body["languages"] == "eng"
    assert isinstance(body["duration_ms"], int)


def test_reads_kiswahili_when_asked(client, auth):
    r = _post(client, auth, render_png("Maktaba ilipokea vitabu elfu arobaini"), languages="eng+swa")
    assert r.status_code == 200, r.text
    text = r.json()["text"].lower()
    assert "maktaba" in text
    assert "vitabu" in text
    assert r.json()["languages"] == "eng+swa"


def test_reads_each_page_of_a_scanned_pdf(client, auth):
    pdf = render_scanned_pdf(["First page mentions the river", "Second page mentions the mountain"])
    r = _post(client, auth, pdf, name="scan.pdf", mime="application/pdf")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["page_count"] == 2
    assert body["pages"][1]["number"] == 2
    assert "river" in body["pages"][0]["text"].lower()
    assert "mountain" in body["pages"][1]["text"].lower()
    assert "river" in body["text"].lower() and "mountain" in body["text"].lower()


def test_turns_a_rotated_phone_photo_upright(client, auth):
    r = _post(client, auth, render_rotated_jpeg("The garden needs more water"), name="photo.jpg", mime="image/jpeg")
    assert r.status_code == 200, r.text
    assert "garden" in r.json()["text"].lower()


def test_refuses_a_small_file_that_decodes_to_a_huge_image(client, auth):
    huge = blank_png((12_000, 12_000), mode="1")
    assert len(huge) < 1024 * 1024
    r = _post(client, auth, huge)
    assert r.status_code == 413
    assert r.json()["error"] == "image_too_large"


def test_refuses_a_pdf_with_too_many_pages(make_client, auth):
    c = make_client(MAX_PAGES="2")
    r = _post(c, auth, render_scanned_pdf(["one", "two", "three"]), name="long.pdf", mime="application/pdf")
    assert r.status_code == 413
    assert r.json()["error"] == "too_many_pages"


def test_a_corrupt_pdf_is_unreadable(client, auth):
    r = _post(client, auth, b"%PDF-1.4 garbage", name="bad.pdf", mime="application/pdf")
    assert r.status_code == 422
    assert r.json()["error"] == "unreadable"


def test_a_corrupt_png_is_unreadable(client, auth):
    r = _post(client, auth, b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
    assert r.status_code == 422
    assert r.json()["error"] == "unreadable"


def test_answers_busy_at_once_when_every_slot_is_taken(client, auth):
    slots = client.app.state.slots
    taken = 0
    while slots.acquire(blocking=False):
        taken += 1
    try:
        r = _post(client, auth, render_png("busy"))
    finally:
        for _ in range(taken):
            slots.release()
    assert taken == 2
    assert r.status_code == 429
    assert r.json()["error"] == "busy"


def test_a_blank_page_has_no_text_and_zero_confidence(client, auth):
    r = _post(client, auth, blank_png())
    assert r.status_code == 200, r.text
    assert r.json()["text"] == ""
    assert r.json()["confidence"] == 0


def test_reads_a_pdf_with_stray_bytes_before_its_header(client, auth):
    pdf = b"\xef\xbb\xbf\r\n" + render_scanned_pdf(["The harbour opens at dawn"])
    r = _post(client, auth, pdf, name="scan.pdf", mime="application/pdf")
    assert r.status_code == 200, r.text
    assert "harbour" in r.json()["text"].lower()


def test_a_password_protected_pdf_has_its_own_error(client, auth):
    r = _post(client, auth, encrypted_pdf(), name="locked.pdf", mime="application/pdf")
    assert r.status_code == 422
    assert r.json()["error"] == "encrypted_pdf"
    assert "password" in r.json()["message"].lower()


@pytest.mark.parametrize(
    "data",
    [
        b"GIF89a junk %PDF-1.4 nothing",  # another image type that happens to contain the marker
        b"notes about the %PDF-1.7 header",  # a text file mentioning it
    ],
)
def test_a_non_pdf_mentioning_the_pdf_marker_is_unsupported_not_corrupt(client, auth, data):
    r = _post(client, auth, data, name="x.pdf", mime="application/pdf")
    assert r.status_code == 415
    assert r.json()["error"] == "unsupported_type"


def test_a_password_protected_pdf_with_stray_bytes_before_its_header_is_still_encrypted_pdf(client, auth):
    r = _post(client, auth, b"junk\r\n" + encrypted_pdf(), name="locked.pdf", mime="application/pdf")
    assert r.status_code == 422
    assert r.json()["error"] == "encrypted_pdf"
