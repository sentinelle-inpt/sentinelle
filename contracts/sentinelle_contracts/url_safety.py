"""Shared SSRF policy.

Applied at two moments:
  1. by the backend when a user registers a source (`validate_url`),
  2. by the egress guard for EVERY connection a collector opens, including redirects and page
     sub-resources (`resolve_public`), because a safe page can redirect to an unsafe address.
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


def _forbidden(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address):
        inner = ip.ipv4_mapped or ip.sixtofour
        if inner is not None:                       # an IPv4 address dressed as IPv6
            return _forbidden(inner)
        if ip in ipaddress.ip_network("64:ff9b::/96"):   # NAT64
            return _forbidden(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
    # not is_global also covers ranges is_private misses, such as 100.64.0.0/10 (carrier NAT)
    return not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_unspecified


def resolve_public(host: str, port: int) -> list[str]:
    """Resolve a host and return its addresses, or raise if the policy refuses any of them.
    Callers must connect to a returned address, not to the name, so DNS cannot change in between."""
    host = host.strip("[]").lower().rstrip(".")
    trusted = host in _allowed_hosts()
    if not trusted and port not in (80, 443):
        raise UnsafeURLError(f"port {port} is not allowed (80/443 only)")
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError) as e:
        raise UnsafeURLError(f"host '{host}' cannot be resolved") from e
    addresses = list(dict.fromkeys(str(i[4][0]) for i in infos))
    if not trusted:
        for a in addresses:
            if _forbidden(ipaddress.ip_address(a.split("%")[0])):
                raise UnsafeURLError(f"host resolves to a forbidden address ({a})")
    return addresses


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
    try:
        port = parsed.port
    except ValueError as e:
        raise UnsafeURLError("the port is not valid") from e
    if host in _allowed_hosts():
        return url                                  # demo allow-list
    if port not in ALLOWED_PORTS:
        raise UnsafeURLError(f"port {port} is not allowed (80/443 only)")
    if resolve:
        resolve_public(host, port or (443 if parsed.scheme == "https" else 80))
    return url
