"""soma-OCR is a general-purpose service: nothing in the repository may name or assume a particular client application.

The forbidden names are stored only as SHA-256 hashes of lower-cased words and three-word phrases, so the
repository never contains them in any form. To forbid another name, add the hash of its lower-cased words
joined by single spaces (one word, or exactly three).
"""

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_WORD_HASHES = {"06cb42381ee98bb82328a3c7383b7c3bb6e6d60ab3ed0f896ef90c3384371b39"}
FORBIDDEN_PHRASE_HASHES = {"93e3bbdf57f3cceacbaa60b1dd488008550dd8fa66d826e88784c78e3cf0f60c"}
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", ".vercel"}
WORD = re.compile(r"[a-z0-9]+")


def _h(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _names_a_client(text: str) -> bool:
    words = WORD.findall(text.lower())
    if any(_h(w) in FORBIDDEN_WORD_HASHES for w in words):
        return True
    return any(_h(" ".join(words[i : i + 3])) in FORBIDDEN_PHRASE_HASHES for i in range(len(words) - 2))


def _text_files():
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        try:
            yield path, path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binary file


def test_the_check_recognises_a_forbidden_word():
    assert _h("example") not in FORBIDDEN_WORD_HASHES
    FORBIDDEN_WORD_HASHES.add(_h("example"))
    try:
        assert _names_a_client("An Example, here.")
    finally:
        FORBIDDEN_WORD_HASHES.discard(_h("example"))


def test_repository_names_no_client_application():
    offenders = [str(p.relative_to(ROOT)) for p, text in _text_files() if _names_a_client(text) or _names_a_client(p.name)]
    assert offenders == []
