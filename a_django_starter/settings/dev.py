from decouple import config

from .base import *

DEBUG = True
DJANGO_IS_PRODUCTION = False
DJANGO_CUSTOM_ADMIN_URL = "admin/"  # keeps logs readable in dev
INTERNAL_IPS = ["127.0.0.1"]

# Security flags relaxed for local HTTP development
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

CSRF_TRUSTED_ORIGINS = [
    f"https://*{host}" if host.startswith(".") else f"https://{host}"
    for host in DJANGO_ALLOWED_HOSTS
    if host != "*"
] + [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

# Caching (LocMemCache in dev unless REDIS_URL is configured)
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
    SILENCED_SYSTEM_CHECKS = ["django_ratelimit.E003", "django_ratelimit.W001"]

STORAGES = {
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
}

MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.console.EmailBackend",
    },
}

SITE_DOMAIN_PREFIX = config("SITE_DOMAIN_PREFIX", default="http://127.0.0.1:8000")

if DJANGO_BROWSER_RELOAD:
    INSTALLED_APPS = [*INSTALLED_APPS, "django_browser_reload"]
    MIDDLEWARE = [*MIDDLEWARE, "django_browser_reload.middleware.BrowserReloadMiddleware"]
