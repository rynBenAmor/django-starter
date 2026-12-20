# Phase 2 Plan — High-Severity Security, Django 6 Compliance & Broken Features

## Goals
Resolve all remaining **High** findings and **Django 6.0 / 6.1** deprecations so settings, SEO, payments, widgets, and management commands are production-hardened and warning-free.

## Tasks

### 1. Settings Security & Django 6.0 / 6.1 Deprecations
- **`a_django_starter/settings.py`:**
  - Gate `http://localhost:8000` / `http://127.0.0.1:8000` in `CSRF_TRUSTED_ORIGINS` on `if DEBUG:`, and normalize leading-dot `DJANGO_ALLOWED_HOSTS` entries (`.example.com` -> `https://*.example.com`).
  - Gate `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, and `SECURE_HSTS_PRELOAD` on `if DJANGO_IS_PRODUCTION:`.
  - Remove dead `SECURE_BROWSER_XSS_FILTER = True` (removed in Django 4.0) and redundant `DEFAULT_AUTO_FIELD` declarations (`settings.py`, `accounts/apps.py`, `home/apps.py`).
  - Convert `ADMINS` from `(name, email)` tuples to a plain list of email strings (Django 6.0 deprecation).
  - Reconcile Django version pin (`requirements.txt` `6.0.5` vs `venv`/`AGENTS.md`/`README.md` `6.1.4`) and migrate `EMAIL_BACKEND` -> `MAILERS` (plus clean deprecated `fail_silently`/`connection` kwargs in `email_utils.py`) if staying on 6.1.4.
  - Move `LocaleMiddleware` directly after `SessionMiddleware` (before `CommonMiddleware`).
  - Align `SITE_DOMAIN_PREFIX` with `a_core/seo.py` (`SEO_SITE_ORIGIN` / `SITE_DOMAIN_PREFIX`) and update stale `en/5.2/` doc links.

### 2. Base Template JSON-LD & `UnsavedFormWarningMixin`
- **`templates/base.html` & `a_core/seo.py`:**
  - Replace the 150-line hardcoded/unescaped JSON-LD block in `base.html` with `{% load seo_helpers %}{% site_json_ld %}` and `{% canonical_url %}`.
  - Read settings lazily in `a_core/seo.py` (instead of import-time snapshots) and trim app-specific Product/Blog/FAQ reference schemas.
- **`a_core/mixins.py` & `accounts/forms.py` & `accounts/templates/registration/login.html`:**
  - Fix `UnsavedFormWarningMixin.__init__` so class-level `unsaved_form_warning_form_id` isn't wiped to `None`.
  - Escape `message` and `form_id` safely (via `escapejs` / `json.dumps` or `data-*` attributes) instead of raw `mark_safe` interpolation, and pick a single rendering hook (remove duplicate injection).
  - Remove `UnsavedFormWarningMixin` from `LoginForm` and `login.html`.

### 3. Payment Modules (`a_core/payments/`)
- **`flouci.py`:** Add explicit `timeout=15` and `raise_for_status()`, return `(link, payment_id)`, and add server-side `verify_flouci_payment(payment_id)`.
- **`paymee.py`:** Add `timeout=15`, `raise_for_status()`, and JSON error handling; fix `verify_webhook()` to validate `PAYMEE_API_KEY` is configured, strictly parse `payment_status` (avoiding `bool("0") == True`), and compare checksums with `hmac.compare_digest()`.
- **`requirements.txt`:** Add `requests` (or refactor both payment modules to stdlib `urllib.request` to avoid an extra dependency).
- **`invoice.py`:** Copy `context` before setting `domain` and sanitize `filename` in `Content-Disposition`.

### 4. Broken Management Commands (`a_core/management/commands/`)
- **`migratestart.py`:** Remove `super().handle()` (or delete the command).
- **`clean_dump.py`:** Filter `excludes` via `apps.is_installed(...)` so missing apps (`token_blacklist`) don't crash `dumpdata`.
- **`drop_all_tables.py`:** Create `backup_path.parent` (`psql/`), check PostgreSQL engine, and block execution when `not settings.DEBUG` unless an explicit `--force-production` flag is passed.
- **`backup_psql.py`:** Use `sys.executable`, `settings.BASE_DIR / "manage.py"`, and guard against SQLite.

### 5. Broken Widget JS (`a_core/templates/widgets/`)
- **`key_value_widget.html`:** Fix invalid `DOMContentLoaded` call and replace the infinite 1s `setInterval` listener leak with `MutationObserver` + `dataset.initialized` guard (or event delegation).
- **`image_preview_widget.html`:** Scope DOM lookups to each widget container and null-check `previewWrapper` in `showLoading()` so initial uploads don't throw `TypeError`.

### 6. Verification
- Run `python -Wd manage.py check` and `python -Wd manage.py check --deploy` (zero deprecation warnings).
- Add unit tests in `a_core/tests.py` covering SEO JSON-LD escaping, `UnsavedFormWarningMixin`, `verify_webhook`, `clean_dump` exclude filtering, and `settings` production/dev invariants.
