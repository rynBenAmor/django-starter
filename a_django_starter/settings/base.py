from pathlib import Path

from decouple import config
from django.utils.csp import CSP
from django.utils.translation import gettext_lazy as _

from ..logging import LOGGING  # noqa: F401

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# * ----------------------------------------------------------------------------------------------------------
# * Core environment variables
# * ----------------------------------------------------------------------------------------------------------
SECRET_KEY = config("DJANGO_SECRET_KEY", cast=str)
DJANGO_ALLOWED_HOSTS = [
    h.strip() for h in config("DJANGO_ALLOWED_HOSTS", default="").split(",") if h.strip()
]
ALLOWED_HOSTS = DJANGO_ALLOWED_HOSTS
DB_TYPE = config("DB_TYPE", default="sqlite")
DJANGO_BROWSER_RELOAD = config("DJANGO_BROWSER_RELOAD", default=False, cast=bool)
REDIS_URL = config("REDIS_URL", default="")

# Trusted reverse-proxy IPs whose X-Real-IP / X-Forwarded-For headers may be read.
TRUSTED_PROXIES = [
    ip.strip()
    for ip in config("TRUSTED_PROXIES", default="127.0.0.1,::1").split(",")
    if ip.strip()
]

# * ----------------------------------------------------------------------------------------------------------
# * Security baseline (environment-specific flags live in dev.py / prod.py)
# * ----------------------------------------------------------------------------------------------------------
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 5184000  # 60 days
SESSION_COOKIE_HTTPONLY = True

CSRF_COOKIE_HTTPONLY = True
CSRF_FAILURE_VIEW = "accounts.views.csrf_failure"

X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# Django 6.0 native Content Security Policy (Enforced: all JS and Font Awesome bundled locally via Vite)
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF, CSP.NONCE],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "font-src": [CSP.SELF],
    "img-src": [CSP.SELF, "data:", "blob:"],
    "connect-src": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
}

# Django 6.0 Background Tasks (swap BACKEND to a persistent worker queue in production)
TASKS = {
    "default": {
        "BACKEND": "django.tasks.backends.immediate.ImmediateBackend",
    }
}

# * ----------------------------------------------------------------------------------------------------------
# * Application definition
# * ----------------------------------------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # 3rd party apps
    "django_ratelimit",
    # local apps
    "a_core",
    "accounts",
    "home",  # can delete
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",  # must be after SessionMiddleware and before CommonMiddleware
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # local
    "accounts.middlewares.Enforce2FAMiddleware",
    "accounts.middlewares.AdminAccessMiddleware",
]

ROOT_URLCONF = "a_django_starter.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates", BASE_DIR / "accounts/templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.csp",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "a_django_starter.wsgi.application"

# * ----------------------------------------------------------------------------------------------------------
# * Database
# * ----------------------------------------------------------------------------------------------------------
if DB_TYPE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": config("DB_NAME"),
            "USER": config("DB_USER"),
            "PASSWORD": config("DB_PASSWORD"),
            "HOST": config("DB_HOST"),
            "PORT": config("DB_PORT", default="5432", cast=int),
        }
    }

# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# * ----------------------------------------------------------------------------------------------------------
# * Internationalization
# * ----------------------------------------------------------------------------------------------------------
LANGUAGE_CODE = "en"

LANGUAGES = [
    ("en", _("English")),
    ("fr", _("French")),
]

TIME_ZONE = "Africa/Tunis"
USE_I18N = True
USE_TZ = True

LOCALE_PATHS = [
    BASE_DIR / "locale",
]

# * ----------------------------------------------------------------------------------------------------------
# * Rate limiting & Authentication
# * ----------------------------------------------------------------------------------------------------------
RATELIMIT_VIEW = "accounts.views.custom_429"

AUTH_USER_MODEL = "accounts.User"
LOGIN_REDIRECT_URL = "/"
LOGIN_URL = "accounts:login"
LOGOUT_REDIRECT_URL = "accounts:login"

# * ----------------------------------------------------------------------------------------------------------
# * Static & Media files
# * ----------------------------------------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# * ----------------------------------------------------------------------------------------------------------
# * Payments (optional — uncomment and set in .env when enabled)
# * ----------------------------------------------------------------------------------------------------------
# FLOUCI_APP_TOKEN = config("FLOUCI_APP_TOKEN", cast=str, default=None)
# FLOUCI_APP_SECRET = config("FLOUCI_APP_SECRET", cast=str, default=None)
# PAYMEE_API_KEY = config("PAYMEE_API_KEY", cast=str, default=None)
