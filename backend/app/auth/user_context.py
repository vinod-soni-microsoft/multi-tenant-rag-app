"""Per-request user context extracted from the validated JWT."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from quart import g


@dataclass(frozen=True)
class UserContext:
    """Immutable representation of the authenticated user for the current request."""

    user_id: str
    display_name: str = ""
    email: str = ""


def set_current_user(ctx: UserContext) -> None:
    """Store the *UserContext* on Quart's request-local ``g``."""
    g.user_context = ctx


def get_current_user() -> Optional[UserContext]:
    """Retrieve the *UserContext* from ``g``, or *None* if unauthenticated."""
    return getattr(g, "user_context", None)