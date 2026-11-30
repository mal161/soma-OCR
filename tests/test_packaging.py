"""The image is reproducible: its base is pinned to an exact version and content digest."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_docker_base_image_is_pinned_to_an_exact_version_and_digest():
    froms = re.findall(r"^FROM\s+(\S+)", (ROOT / "Dockerfile").read_text(), flags=re.M)
    bases = [f for f in froms if "/" in f or ":" in f]  # external images, not build stages
    assert bases, froms
    for image in bases:
        assert re.fullmatch(r"python:\d+\.\d+\.\d+-slim-[a-z]+@sha256:[0-9a-f]{64}", image), image
