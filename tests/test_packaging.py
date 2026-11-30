"""The image is reproducible: its base is pinned to an exact version and content digest."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_docker_base_image_is_pinned_to_an_exact_version_and_digest():
    froms = re.findall(r"^FROM\s+(\S+)", (ROOT / "Dockerfile").read_text(), flags=re.M)
    bases = [f for f in froms if "/" in f or ":" in f]  # external images, not build stages
    assert bases, froms
    for image in bases:
        assert re.fullmatch(
            r"(python:\d+\.\d+\.\d+-slim-[a-z]+|node:\d+\.\d+\.\d+-[a-z]+-slim)@sha256:[0-9a-f]{64}", image
        ), image


def test_the_console_is_built_from_a_pinned_node_image_and_copied_into_the_service():
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert re.search(r"^FROM node:\d+\.\d+\.\d+-[a-z]+-slim@sha256:[0-9a-f]{64} AS console$", dockerfile, flags=re.M)
    assert "npm ci" in dockerfile
    assert re.search(r"^COPY --from=console \S+ \./app/static/console$", dockerfile, flags=re.M)
