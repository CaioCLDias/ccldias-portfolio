from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings

# Keyed by client IP. Behind the proxy, uvicorn's --proxy-headers sets request.client from
# X-Forwarded-For, trusted only from FORWARDED_ALLOW_IPS.
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=get_settings().rate_limit_storage_uri,
    key_prefix="portfolio",
    headers_enabled=False,
)
