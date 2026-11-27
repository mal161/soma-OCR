"""soma-OCR is a general-purpose service: nothing in the repository may name or assume a particular client application.

The forbidden words are stored reversed so that they never appear in the repository themselves.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_REVERSED = ["inazim", "snoissimmoc stnialpmoc setacovda"]
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", ".vercel"}


def _text_files():
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if path.resolve() == Path(__file__).resolve():
            continue
        try:
            yield path, path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binary file


def test_repository_names_no_client_application():
    pattern = re.compile("|".join(re.escape(w[::-1]) for w in FORBIDDEN_REVERSED), re.IGNORECASE)
    offenders = [str(p.relative_to(ROOT)) for p, text in _text_files() if pattern.search(text) or pattern.search(p.name)]
    assert offenders == []
