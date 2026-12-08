"""
Shared slowapi rate-limiter instance.

Imported by main.py (to attach to app.state) and by routers that need
per-endpoint limits. Creating the limiter here avoids circular imports.
"""

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings


def client_ip(request: Request) -> str:
    """The visitor's address: the edge's own header when one is configured, else the
    address uvicorn resolved from the trusted proxies (see Dockerfile.production)."""
    if settings.client_ip_header:
        value = request.headers.get(settings.client_ip_header, "").strip()
        if value:
            return value
    return get_remote_address(request)


limiter = Limiter(key_func=client_ip)
