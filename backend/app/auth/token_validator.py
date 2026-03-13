"""JWT token validation using PyJWT with JWKS (Entra ID / generic issuer)."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import jwt
from jwt import PyJWKClient

from app.config import settings

logger = logging.getLogger(__name__)

# Cached JWKS client – will auto-refresh signing keys
_jwks_client: Optional[PyJWKClient] = None


def _get_jwks_client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        jwks_url = (
            f"https://login.microsoftonline.com/{settings.ENTRA_TENANT_ID}"
            f"/discovery/v2.0/keys"
        )
        _jwks_client = PyJWKClient(jwks_url)
    return _jwks_client


async def validate_token(raw_header: str) -> Optional[Dict[str, Any]]:
    """Validate a Bearer token and return its claims, or *None* on failure."""
    if not raw_header or not raw_header.startswith("Bearer "):
        return None
    token = raw_header.removeprefix("Bearer ").strip()
    if not token:
        return None

    # ── Dev-token short-circuit (simple auth without Entra ID) ──────
    if settings.DEV_AUTH_ENABLED and token.startswith("dev-"):
        user_id = token.removeprefix("dev-")
        return {"sub": user_id, "oid": user_id, "preferred_username": user_id}

    try:
        signing_key = _get_jwks_client().get_signing_key_from_jwt(token)
        claims: Dict[str, Any] = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.JWT_AUDIENCE,
            issuer=settings.JWT_ISSUER or None,
        )
        return claims
    except jwt.ExpiredSignatureError:
        logger.warning("Token expired")
    except jwt.InvalidTokenError as exc:
        logger.warning("Invalid token: %s", exc)
    return None