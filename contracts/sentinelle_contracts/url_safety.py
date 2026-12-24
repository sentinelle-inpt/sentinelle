"""Shared SSRF validator (decision DQ-03).

Called twice for every URL:
  1. by the backend when a user registers a source (P1),
  2. by the acquisition worker right before fetching it (P3), because DNS can change.
"""
from __future__ import annotations

import ipaddress
import os
import socket
from urllib.parse import urlparse

ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_PORTS = {None, 80, 443}


class UnsafeURLError(ValueError):
    pass


def _allowed_hosts() -> set[str]:
    """Hosts explicitly trusted for the DEMO only (e.g. the docker service 'demo-sites').
    Leave SSRF_ALLOW_HOSTS empty in any real deployment."""
    return {h.strip().lower() for h in os.getenv("SSRF_ALLOW_HOSTS", "").split(",") if h.strip()}


def _forbidden(ip: ipaddress._BaseAddress) -> bool:
    return (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast
            or ip.is_reserved or ip.is_unspecified)


def validate_url(url: str, *, resolve: bool = True) -> str:
    """Return the URL if it is safe to fetch, else raise UnsafeURLError with the reason."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise UnsafeURLError(f"scheme '{parsed.scheme or '?'}' is not allowed (http/https only)")
    host = (parsed.hostname or "").lower()
    if not host:
        raise UnsafeURLError("the URL has no host")
    if parsed.username or parsed.password:
        raise UnsafeURLError("credentials inside the URL are not allowed")
    if host in _allowed_hosts():
        return url                                  # demo allow-list
    if parsed.port not in ALLOWED_PORTS:
        raise UnsafeURLError(f"port {parsed.port} is not allowed (80/443 only)")
    if not resolve:
        return url
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as e:
        raise UnsafeURLError(f"host '{host}' cannot be resolved") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if _forbidden(ip):
            raise UnsafeURLError(f"host resolves to a forbidden address ({ip})")
    return url
