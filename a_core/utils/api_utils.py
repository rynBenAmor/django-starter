import ipaddress

from django.conf import settings
from django.http import HttpRequest
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme


def safe_redirect(request: HttpRequest, url: str | None, fallback_url: str = "/"):
    """
    Redirect to ``url`` only if it is safe for the current request host/scheme,
    otherwise redirect to ``fallback_url``.
    """
    if url and url_has_allowed_host_and_scheme(
        url=url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(url)
    return redirect(fallback_url)


def get_request_ip(request: HttpRequest) -> str:
    """
    Return the client IP address safely.

    Proxy headers (``X-Real-IP``, ``X-Forwarded-For``) are only trusted when the
    immediate peer (``REMOTE_ADDR``) is listed in ``settings.TRUSTED_PROXIES``.
    When reading ``X-Forwarded-For``, hops are scanned right-to-left to return
    the rightmost untrusted IP, preventing client header spoofing.
    """
    remote_addr = (request.META.get("REMOTE_ADDR") or "").strip()
    trusted = set(getattr(settings, "TRUSTED_PROXIES", ["127.0.0.1", "::1"]))

    if remote_addr in trusted:
        real_ip = (request.META.get("HTTP_X_REAL_IP") or "").strip()
        if real_ip:
            return real_ip

        xff = request.META.get("HTTP_X_FORWARDED_FOR") or ""
        if xff:
            hops = [part.strip() for part in xff.split(",") if part.strip()]
            for hop in reversed(hops):
                if hop not in trusted:
                    return hop
            if hops:
                return hops[0]

    return remote_addr


def is_ipv4_address(ip: str) -> bool:
    try:
        return isinstance(ipaddress.ip_address(ip), ipaddress.IPv4Address)
    except ValueError:
        return False


def is_ipv6_address(ip: str) -> bool:
    try:
        return isinstance(ipaddress.ip_address(ip), ipaddress.IPv6Address)
    except ValueError:
        return False


def is_public_ip(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_global
    except ValueError:
        return False
