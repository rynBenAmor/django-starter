# accounts/middleware.py

from django.shortcuts import redirect, render
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth import logout
from django.utils.translation import gettext_lazy as _
import logging

from a_core.utils.api_utils import get_request_ip


logger = logging.getLogger(__name__)



class Enforce2FAMiddleware:
    """
    Ensures authenticated users with 2FA enabled have completed 2FA in their current session.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user

        if user.is_authenticated and user.enabled_2fa:
            if not request.session.get("2fa_verified", False):
                logout(request)
                messages.error(
                    request,
                    _("You must verify with 2FA to continue. Please check your email for a verification code"),
                )
                return redirect("accounts:login")

        return self.get_response(request)



class AdminAccessMiddleware:
    """
    * Recommended:
    Restricts access to the admin panel to authenticated staff users only.
    Returns 404 for unauthorized access to hide admin existence.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        admin_url = reverse('admin:index')
        if request.path_info.startswith(admin_url):
            user = request.user
            if not user.is_authenticated or not user.is_staff:
                logger.critical("Unauthorized admin access attempt: IP=%s, Path=%s, User=%s",
                    request.META.get('REMOTE_ADDR'),
                    request.path_info,
                    user if user.is_authenticated else 'Anonymous'
                )
                return render(request, 'http_templates/404.html', status=404)
        return self.get_response(request)



class IPWhitelistMiddleware:
    """
    Situational:
    Restricts access to specified paths (e.g., admin) to whitelisted IP addresses.
    Uses ``get_request_ip`` so it works behind trusted reverse proxies (like Nginx)
    instead of matching ``REMOTE_ADDR == 127.0.0.1`` for every external client.
    """

    WHITELISTED_IPS = {"127.0.0.1", "::1"}
    EXTRA_PROTECTED_PATHS: tuple[str, ...] = ()

    def __init__(self, get_response):
        self.get_response = get_response

    def _get_protected_prefixes(self) -> list[str]:
        prefixes = [reverse("admin:index")]
        prefixes.extend(self.EXTRA_PROTECTED_PATHS)
        return [p if p.endswith("/") else f"{p}/" for p in prefixes if p]

    def __call__(self, request):
        client_ip = get_request_ip(request)
        path_info = request.path_info
        for prefix in self._get_protected_prefixes():
            if path_info == prefix.rstrip("/") or path_info.startswith(prefix):
                if client_ip not in self.WHITELISTED_IPS:
                    logger.critical(
                        "Blocked non-whitelisted IP: IP=%s, Path=%s, User=%s",
                        client_ip,
                        path_info,
                        request.user if request.user.is_authenticated else "Anonymous",
                    )
                    return render(request, "http_templates/404.html", status=404)
                break
        return self.get_response(request)