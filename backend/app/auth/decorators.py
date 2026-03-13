"""Route decorators for authentication and authorisation."""

from __future__ import annotations

import logging
from functools import wraps
from typing import Any, Callable, Optional

from quart import jsonify, request

from app.auth.token_validator import validate_token
from app.auth.user_context import UserContext, set_current_user

logger = logging.getLogger(__name__)


async def _extract_and_validate() -> Optional[UserContext]:
    """Shared helper: validate the Bearer token and set ``g.user_context``.

    Returns the ``UserContext`` on success, or ``None`` if no valid
    token is present.  Does **not** abort the request – the caller
    decides how to handle ``None``.
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header:
        return None

    claims = await validate_token(auth_header)
    if claims is None:
        return None

    user_id = claims.get("oid") or claims.get("sub", "")
    if not user_id:
        return None

    ctx = UserContext(
        user_id=user_id,
        display_name=claims.get("name", ""),
        email=claims.get("preferred_username", ""),
    )
    set_current_user(ctx)
    return ctx


def token_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator that enforces a valid Bearer token on the request.

    After successful validation the *UserContext* is available via
    ``get_current_user()``.
    """

    @wraps(fn)
    async def _wrapper(*args: Any, **kwargs: Any) -> Any:
        ctx = await _extract_and_validate()
        if ctx is None:
            return jsonify({"error": "Authentication required"}), 401
        return await fn(*args, **kwargs)

    return _wrapper