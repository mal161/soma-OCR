"""Per-client API keys: `Authorization: Bearer <key>`, compared in constant time."""

from __future__ import annotations

import hmac

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.errors import ApiError

# Declared as a security scheme so /docs offers an "Authorize" button; errors stay in our own format.
bearer = HTTPBearer(auto_error=False, description="An API key issued by whoever runs this instance.")


def require_client(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    """Returns the calling client's name, or raises 401. Logs carry the name, never the key."""
    presented = (creds.credentials if creds else "").strip()
    match: str | None = None
    if presented:
        # Compare against every key (no early exit) so timing does not reveal which keys exist.
        for name, key in request.app.state.settings.api_keys.items():
            if hmac.compare_digest(presented.encode(), key.encode()):
                match = name
    if match is None:
        raise ApiError(401, "unauthorized", "Send a valid API key as 'Authorization: Bearer <key>'.")
    request.state.client = match
    return match
