import ipaddress

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

from app.core.config import get_settings

IPV6_PREFIX = 64


def client_ip(request: Request) -> str:
    """The visitor's IP. Behind the edge proxy the TCP peer is the ingress, so the address comes
    from CLIENT_IP_HEADER, which the proxy in front of the cluster always overwrites."""
    header = get_settings().client_ip_header
    if header:
        value = request.headers.get(header, "").split(",")[0].strip()
        if _is_ip(value):
            return value
    return get_remote_address(request)


def client_key(request: Request) -> str:
    """The visitor's address; IPv6 by its /64 network, since one host usually owns the whole
    block and could otherwise rotate addresses to dodge the limits."""
    address = client_ip(request)
    if not _is_ip(address):
        return address
    ip = ipaddress.ip_address(address)
    if ip.version == 6:
        return str(ipaddress.ip_network(f"{ip}/{IPV6_PREFIX}", strict=False))
    return str(ip)


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


# Counters live in Redis in production, so the limits hold across replicas and restarts. Keys
# start with "portfolio:" (the prefix the shared Redis ACL allows); if Redis is unreachable the
# limits fall back to memory instead of failing requests.
limiter = Limiter(
    key_func=client_key,
    storage_uri=get_settings().rate_limit_storage_uri,
    storage_options={"key_prefix": "portfolio"},
    in_memory_fallback_enabled=True,
    headers_enabled=False,
)
