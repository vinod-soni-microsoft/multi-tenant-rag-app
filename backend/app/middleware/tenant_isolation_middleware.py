"""Tenant-isolation middleware – ensures ``g.user_context`` is set.

This runs as a ``before_request`` hook.  It calls the auth layer to
validate the Bearer token and populate ``UserContext`` on ``g``.

Routes that skip authentication (e.g. health check) should be listed
in ``_PUBLIC_PATHS``.
"""

from __future__ import annotations

import logging

from quart import g, request

from app.auth.decorators import _extract_and_validate

logger = logging.getLogger(__name__)

_PUBLIC_PATHS = {"/health", "/api/health"}


async def extract_user_context() -> None:
    """``before_request`` hook: populate ``g.user_context``."""
    if request.path in _PUBLIC_PATHS:
        return
    if request.method == "OPTIONS":
        return
    # Authentication is enforced per-route by @token_required.
    # This hook only pre-populates context when a token is present
    # so that downstream middleware has access.
    await _extract_and_validate()