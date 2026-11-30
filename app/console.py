"""The console (web/, built into static/console): the page served at / and /playground when it has been built."""

from __future__ import annotations

import json
import re
from pathlib import Path

CONSOLE_DIR = Path(__file__).parent / "static" / "console"
# Only the placeholder inside the config script tag is replaced, wherever else the token might appear.
CONFIG_SLOT = re.compile(r'(<script id="soma-config" type="application/json">)__SOMA_CONFIG__(</script>)')


def console_page(config: dict) -> str | None:
    """The built console's index.html with this instance's settings injected, or None if it was not built.

    The settings go inside <script type="application/json">, so '<', '>' and '&' are escaped as JSON unicode
    escapes: no value can close the tag or start markup.
    """
    index = CONSOLE_DIR / "index.html"
    if not index.is_file():
        return None
    data = json.dumps(config, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return CONFIG_SLOT.sub(lambda m: m.group(1) + data + m.group(2), index.read_text(encoding="utf-8"), count=1)
