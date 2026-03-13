"""
Entry-point for the Multi-Tenant RAG backend.

Run with:
    python -m app.main
or:
    hypercorn app.main:app --bind 0.0.0.0:5000
"""

from __future__ import annotations

import logging

from app import create_app
from app.config import settings

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

app = create_app()

if __name__ == "__main__":
    logger.info("Starting Multi-Tenant RAG backend on port %s", settings.APP_PORT)
    app.run(
        host="0.0.0.0",
        port=settings.APP_PORT,
        debug=(settings.APP_ENV == "development"),
    )