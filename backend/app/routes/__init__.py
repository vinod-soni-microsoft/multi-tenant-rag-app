"""Route blueprints – imported by ``create_app()``."""

from app.routes.chat_routes import chat_bp
from app.routes.document_routes import document_bp
from app.routes.health_routes import health_bp
from app.routes.upload_routes import upload_bp

__all__ = ["health_bp", "upload_bp", "chat_bp", "document_bp"]