import ipaddress

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

from app.core.config import get_settings

IPV6_PREFIX = 64


def client_key(request: Request) -> str:
    """The visitor's address; IPv6 by its /64 network, since one host usually owns the whole
    block and could otherwise rotate addresses to dodge the limits."""
    address = get_remote_address(request)
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    if ip.version == 6:
        return str(ipaddress.ip_network(f"{ip}/{IPV6_PREFIX}", strict=False))
    return str(ip)


# Behind the proxy, uvicorn's --proxy-headers sets request.client from X-Forwarded-For, trusted
# only from FORWARDED_ALLOW_IPS.
limiter = Limiter(
    key_func=client_key,
    storage_uri=get_settings().rate_limit_storage_uri,
    key_prefix="portfolio",
    headers_enabled=False,
)
