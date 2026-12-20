# decorators.py
import logging
import re
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import (
    Http404,
    HttpRequest,
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseForbidden,
)
from django.shortcuts import redirect, render

logger = logging.getLogger(__name__)


def not_authenticated_required(next_url):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if request.user.is_authenticated:
                return redirect(f"{next_url}")
            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator


def ajax_required(header_name="X-Requested-With", header_value="XMLHttpRequest"):
    """
    A decorator to ensure the request is an AJAX request.

    Args:
        header_value (str): The expected value of the header.
        header_name (str): The request header to check (default is 'X-Requested-With').
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if request.headers.get(header_name) != header_value:
                return HttpResponseBadRequest("AJAX request required.")
            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator


def atomic_transaction(func=None):
    """
    Decorator ensuring all database operations inside the function succeed or roll back together.
    Works both with and without parentheses.
    """
    def _decorator(f):
        @wraps(f)
        def _wrapped(*args, **kwargs):
            with transaction.atomic():
                return f(*args, **kwargs)

        return _wrapped

    if func is None:
        return _decorator
    return _decorator(func)


def retry_on_exception(times: int = 3, exceptions=(Exception,), delay_seconds: float = 0.5):
    """
    Decorator to retry a function call on transient exceptions with linear backoff.
    """
    def decorator(func):
        @wraps(func)
        def wrapped(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions:
                    if attempt == times:
                        raise
                    time.sleep(delay_seconds * attempt)

        return wrapped

    return decorator


def staff_member_or_denied(status_code=404, redirect_url=None, log_attempts=False):
    """
    Decorator for views that checks if the user is authenticated and is a staff member.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated or not request.user.is_staff:
                if log_attempts:
                    logger.warning(
                        "Unauthorized access attempt by %s to %s",
                        request.user if request.user.is_authenticated else "anonymous",
                        request.path,
                    )

                if redirect_url:
                    return redirect(redirect_url)

                match status_code:
                    case 403:
                        raise PermissionDenied
                    case 404:
                        raise Http404
                    case _:
                        return HttpResponseForbidden()

            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator


class PartialConfig:
    """Configuration for partial decorator"""

    def __init__(
        self,
        partials: dict[str, str],
        default: str = "deny",
        require_query: bool = True,
        full_template: str | None = None,
    ):
        self.partials = partials
        self.default = default
        self.require_query = require_query
        self.full_template = full_template


def handle_partials(config: PartialConfig):
    """
    HTMX Django 6 exclusive:
    Decorator to handle HTMX partial requests based on a configuration object.
    It checks if the request is an HTMX request and if a valid partial name is provided.
    Depending on the conditions, it renders the appropriate template or raises 404.
    """
    def decorator(view_func: Callable) -> Callable:
        @wraps(view_func)
        def wrapper(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
            is_htmx = request.headers.get("HX-Request") == "true"

            # Explicit intent via query param
            partial_name = None
            if config.require_query:
                partial_name = request.GET.get("partial")
                if partial_name:
                    if not re.match(r"^[a-zA-Z0-9_-]+$", partial_name):
                        logger.warning(f"Invalid partial name attempted: {partial_name}")
                        return HttpResponse("Invalid request", status=400)

            # Get context data from view
            context = view_func(request, *args, **kwargs)

            if isinstance(context, HttpResponse):
                return context

            # Case 1: Valid HTMX partial request
            if is_htmx and partial_name:
                template = config.partials.get(partial_name, config.partials.get(config.default)) or ""
                if not template:
                    return HttpResponseBadRequest("Invalid partial")
                return render(request, template, context)

            # Case 2: HTMX request but missing partial name
            if is_htmx and config.require_query and not partial_name:
                logger.info(f"HTMX request missing partial param: {request.path}")
                if config.default in config.partials:
                    return render(request, config.partials[config.default], context)

            # Case 3: Non-HTMX request with partial param (user typing URL)
            if partial_name and not is_htmx:
                raise Http404

            # Case 4: Normal request - render full page
            if config.full_template:
                return render(request, config.full_template, context)

            return HttpResponse("No template specified", status=500)

        return wrapper

    return decorator
