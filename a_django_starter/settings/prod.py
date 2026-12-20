from decouple import config

from .base import *

DEBUG = False
DJANGO_IS_PRODUCTION = True
DJANGO_CUSTOM_ADMIN_URL = config("DJANGO_CUSTOM_ADMIN_URL", default="some/custom/abstract/url/")

# Critical error email recipients (Django 6.0 plain email strings)
ADMINS = [
    email.strip()
    for email in config("DJANGO_ADMIN_EMAILS", cast=str).split(",")
    if email.strip()
]

# HTTPS & HSTS
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

CSRF_TRUSTED_ORIGINS = [
    f"https://*{host}" if host.startswith(".") else f"https://{host}"
    for host in DJANGO_ALLOWED_HOSTS
    if host != "*"
]

SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Caching (shared Redis cache required for django-ratelimit across production workers)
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

STORAGES = {
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage",
    },
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
}

TASKS = {
    "default": {
        "BACKEND": "django.tasks.backends.database.DatabaseBackend",
    }
}

# Django 6.1 MAILERS (SMTP)
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": config("EMAIL_HOST", default="smtp.gmail.com"),
            "port": config("EMAIL_PORT", cast=int),
            "username": config("EMAIL_HOST_USER"),
            "password": config("EMAIL_HOST_PASSWORD"),
            "use_tls": True,
        },
    },
}
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL")

SITE_DOMAIN_PREFIX = config("SITE_DOMAIN_PREFIX", default="https://mywebsite.com")
