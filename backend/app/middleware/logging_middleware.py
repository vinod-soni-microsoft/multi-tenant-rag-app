"""Structured request / response logging middleware."""

from __future__ import annotations

import logging
import time

from quart import Response, g, request

logger = logging.getLogger("app.http")


async def log_request() -> None:
    """``before_request`` hook: record start time."""
    g.start_time = time.monotonic()
    logger.info(
        ">> %s %s  request_id=%s",
        request.method,
        request.path,
        getattr(g, "request_id", "-"),
    )


async def log_response(response: Response) -> Response:
    """``after_request`` hook: log status + duration."""
    elapsed = (time.monotonic() - getattr(g, "start_time", time.monotonic())) * 1000
    logger.info(
        "<< %s %s  status=%s  %.1fms  request_id=%s",
        request.method,
        request.path,
        response.status_code,
        elapsed,
        getattr(g, "request_id", "-"),
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    return response