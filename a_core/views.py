import logging

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse

logger = logging.getLogger(__name__)


def healthz_view(request):
    """Lightweight liveness/readiness check for Docker, Kubernetes, and uptime monitors."""
    checks = {"database": "ok", "cache": "ok"}
    healthy = True

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Health check failed: database unreachable")
        checks["database"] = "error"
        healthy = False

    try:
        cache.set("_healthz_probe", "1", timeout=5)
        if cache.get("_healthz_probe") != "1":
            raise RuntimeError("Cache readback mismatch")
    except Exception:
        logger.exception("Health check failed: cache unreachable")
        checks["cache"] = "error"
        healthy = False

    payload = {"status": "ok" if healthy else "degraded", **checks}
    return JsonResponse(payload, status=200 if healthy else 503)
