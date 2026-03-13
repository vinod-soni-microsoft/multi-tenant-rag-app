"""Request-ID middleware – attaches a UUID to every request."""

from __future__ import annotations

import uuid

from quart import g, request


async def inject_request_id() -> None:
    """``before_request`` hook: reads or creates ``X-Request-ID``."""
    rid = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    g.request_id = rid