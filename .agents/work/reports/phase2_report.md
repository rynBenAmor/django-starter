# Phase 2 Report — High-Severity Security, Django 6.1 Compliance & Broken Features

## Summary of Changes

### 1. Settings Hardening & Django 6.0 / 6.1 Compliance
- **[a_django_starter/settings.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_django_starter/settings.py):**
  - Converted `ADMINS` from `(name, email)` tuples to plain email strings (Django 6.0 deprecation).
  - Migrated `EMAIL_BACKEND` / `EMAIL_*` to Django 6.1 `MAILERS` (eliminating `RemovedInDjango2028Warning`).
  - Gated `http://localhost:8000` / `http://127.0.0.1:8000` in `CSRF_TRUSTED_ORIGINS` on `if DEBUG:` and normalized leading-dot `DJANGO_ALLOWED_HOSTS` entries (`.example.com` -> `https://*.example.com`).
  - Gated `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, and `SECURE_HSTS_PRELOAD` on `if DJANGO_IS_PRODUCTION:`.
  - Removed dead `SECURE_BROWSER_XSS_FILTER = True` (removed in Django 4.0) and redundant `DEFAULT_AUTO_FIELD` (default since Django 6.0; also removed from [accounts/apps.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/apps.py) and [home/apps.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/home/apps.py)).
  - Moved `LocaleMiddleware` directly after `SessionMiddleware` and before `CommonMiddleware`.
  - Updated stale Django 5.2 doc URLs to `en/6.1/` in `settings.py`, [asgi.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_django_starter/asgi.py), and [wsgi.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_django_starter/wsgi.py).
- **[requirements.txt](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/requirements.txt):** Synced `Django==6.1.4` and converted file encoding from UTF-16 LE to UTF-8.
- **[a_core/utils/email_utils.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/utils/email_utils.py):** Replaced deprecated `connection` kwargs with Django 6.1 `using` mailer alias in `EmailMATemplate` and `email_send_safe`.

### 2. XSS-Safe Base SEO & `UnsavedFormWarningMixin`
- **[templates/base.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/templates/base.html):** Replaced the 150-line unescaped JSON-LD block (with undefined template variables) with `{% load seo_helpers %}{% site_json_ld %}` and replaced `<link rel="canonical">` with `{% canonical_url %}`.
- **[a_core/seo.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/seo.py):** Switched settings lookups from import-time snapshots to lazy reads, added `SITE_DOMAIN_PREFIX` fallback alongside `SEO_SITE_ORIGIN`, and removed ~320 lines of dead e-commerce/blog/FAQ schemas for nonexistent models.
- **[a_core/mixins.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/mixins.py):** Fixed `UnsavedFormWarningMixin.__init__` so class-level `unsaved_form_warning_form_id` is preserved, escaped `message` and `form_id` via JSON + Unicode script escapes (`\u003c`/`\u003e`), and removed duplicate `__str__` injection. Removed the mixin from [accounts/forms.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/forms.py) (`LoginForm`) and [login.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/templates/registration/login.html).

### 3. Payment Modules (`a_core/payments/`)
- **[flouci.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/payments/flouci.py):** Switched to stdlib `urllib.request` with `timeout=15` (eliminating missing `requests` dependency), returned `{"link", "payment_id"}`, validated credentials, and added server-side `verify_flouci_payment(payment_id)`.
- **[paymee.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/payments/paymee.py):** Switched to stdlib `urllib.request` with `timeout=15`, resolved live/sandbox URL dynamically, hardened `verify_webhook()` with `hmac.compare_digest()`, required non-empty `PAYMEE_API_KEY`, and strictly parsed `payment_status` (fixing `bool("0") == True`).
- **[invoice.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/payments/invoice.py):** Avoided mutating caller `context`, sanitized `filename` in `Content-Disposition`, passed `base_url` to WeasyPrint, and lazy-imported optional `weasyprint` so the module is safely importable without `requirements.extra.txt`.

### 4. Management Commands & Widget JS
- **[clean_dump.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/management/commands/clean_dump.py):** Filtered default excludes against installed apps (preventing `token_blacklist` `LookupError`).
- **[drop_all_tables.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/management/commands/drop_all_tables.py):** Created `psql/` parent directory before `pg_dump`, added PostgreSQL check, and blocked execution when `DEBUG=False` unless `--force-production` is passed.
- **[backup_psql.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/management/commands/backup_psql.py):** Guarded PostgreSQL engine and used `sys.executable` + `BASE_DIR / "manage.py"`.
- **[migratestart.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/management/commands/migratestart.py):** Removed `super().handle()` (`NotImplementedError`).
- **[key_value_widget.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/templates/widgets/key_value_widget.html):** Replaced invalid `DOMContentLoaded` call and infinite 1s `setInterval` listener leak with an idempotent `MutationObserver` + DOM node creation (avoiding `innerHTML` injection).
- **[image_preview_widget.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/templates/widgets/image_preview_widget.html):** Scoped DOM queries per widget container and null-checked `previewWrapper` in `showLoading()`/`hideLoading()`.

### 5. Verification
- Replaced empty `a_core/tests.py` with `a_core/tests/` (`test_seo.py`, `test_mixins.py`, `test_payments.py`, `test_commands.py`, `test_settings.py`) per `AGENTS.md` Section 5.
- Updated `accounts/tests.py` to use `MAILERS` instead of deprecated `EMAIL_BACKEND`.
- `python -Wd manage.py check` → `0 issues` and **zero deprecation warnings**.
- `python -Wd manage.py test` → **25 tests OK**.
