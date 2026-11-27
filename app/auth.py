"""Per-client API keys: `Authorization: Bearer <key>`, compared in constant time."""

from __future__ import annotations

import hmac

from fastapi import Request

from app.errors import ApiError


def require_client(request: Request) -> str:
    """Returns the calling client's name, or raises 401. Logs carry the name, never the key."""
    header = request.headers.get("authorization", "")
    scheme, _, presented = header.partition(" ")
    presented = presented.strip()
    match: str | None = None
    if scheme.lower() == "bearer" and presented:
        # Compare against every key (no early exit) so timing does not reveal which keys exist.
        for name, key in request.app.state.settings.api_keys.items():
            if hmac.compare_digest(presented.encode(), key.encode()):
                match = name
    if match is None:
        raise ApiError(401, "unauthorized", "Send a valid API key as 'Authorization: Bearer <key>'.")
    request.state.client = match
    return match
