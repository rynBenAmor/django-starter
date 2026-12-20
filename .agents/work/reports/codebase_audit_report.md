# Codebase Audit Report — Django 6 Upgrade & Starter Review

> **Scope:** Read-only audit of the full repository (Python, templates, JS/SCSS, Nginx, dependencies, and config).  
> **Environment observed:** Python 3.13.6, `venv` has **Django 6.1.4** installed while `requirements.txt` pins **Django 6.0.5**.

---

## A. Summary

- **The project currently fails to start.** An unfinished refactor moving utilities out of `accounts/` into a new `a_core/` app left `a_core` unregistered in `INSTALLED_APPS`, `TEMPLATES` pointing at a deleted `accounts.context_processors` module, and `accounts/views.py` crashing on `manage.py check` with `ImportError: cannot import name 'LanguageTogglerForm' from 'accounts.forms'`.
- **Several critical security holes exist in auth, 2FA, and template helpers:** 2FA is both crashed (`@not_authenticated_required` missing its argument) and brute-forceable (`10000/m` rate limit on a 4-digit code with non-constant-time compare and DB-stored session state), `UserAmin` uses `ModelAdmin` instead of `UserAdmin` (plaintext password risk), `form_helpers.py` has XSS via unescaped `SafeString`, `set_language` has an open redirect, `verify_email` never checks link expiration due to an indentation bug, and `CACHES` defaults to `LocMemCache` (breaking `django-ratelimit` in production).
- **The custom `User` model breaks on user #2:** `User(AbstractUser)` inherits a unique `username` column that `CustomUserManager` never sets, guaranteeing an `IntegrityError` on the second user.
- **Django 6 version & deprecation drift:** `requirements.txt` pins `Django==6.0.5` while `venv`, `AGENTS.md`, and `README.md` reference `Django 6.1.4`. Under Django 6.0, `ADMINS` `(name, email)` tuples are deprecated; under the installed Django 6.1.4, `EMAIL_BACKEND` (migrate to `MAILERS`) and `fail_silently`/`connection` kwargs emit `RemovedInDjango2028Warning`. `SECURE_BROWSER_XSS_FILTER` is dead (removed in Django 4.0).
- **Heavy starter bloat and duplication:** Over ~1,500 lines of unused/broken utilities (`SpamDetector`, `request_rate_limit`, `tag_helpers.py`, 320 lines of e-commerce/blog JSON-LD in `a_core/seo.py`, shadowed built-in template filters, duplicate `handle_partials`, duplicate `toast.html`, and duplicate `agent/skills/` vs `.agents/skills/`) can be deleted outright or replaced with Django built-ins.

---

## B. Findings

```
[CRITICAL] Bug — Broken startup from incomplete accounts/ -> a_core/ refactor
  File: accounts/views.py:24, a_django_starter/settings.py:88-96,136
  Problem: `manage.py check` fails immediately with `ImportError: cannot import name 'LanguageTogglerForm' from 'accounts.forms'`. `a_core` is missing from `INSTALLED_APPS` (breaking `{% load strict_static %}`, `{% load form_helpers %}`, and all `a_core` management commands), and `TEMPLATES` still loads the deleted `accounts.context_processors.current_language_context`.
  Fix: Add `'a_core'` to `INSTALLED_APPS`, update the context processor path to `'a_core.context_processors.current_language_context'`, and import `LanguageTogglerForm` from `a_core.forms` (or drop `LanguageTogglerForm` in favor of Django's built-in `i18n` view).
  Effort: trivial

[CRITICAL] Security — 2FA flow is crashed, brute-forceable, and bypassable across sessions
  File: accounts/views.py:74,138-188, accounts/models.py:15, accounts/middlewares.py:15-31, a_core/utils/email_utils.py:72-97
  Problem: (1) `@not_authenticated_required` is applied without its required `next_url` argument (`a_core/utils/decorators.py:21`), causing `/accounts/verify_2fa/` to return a function object and crash. (2) `@ratelimit(rate="10000/m")` on `login_view` and `verify_2fa` effectively disables throttling, letting an attacker brute-force all 9,000 4-digit codes (`1000–9999`) in one minute with no attempt cap and non-constant-time `==`. (3) Storing `is_2fa_authenticated` on the `User` row lets one verified device bypass 2FA on all other sessions, and toggling 2FA on in `toggle_2fa_status_ajax` leaves `is_2fa_authenticated=False`, causing `Enforce2FAMiddleware` to log the user out on the next request. (4) No `CACHES` setting means `LocMemCache` is used, triggering `django_ratelimit.E003` (broken across workers).
  Fix: Pass `next_url` to `@not_authenticated_required`, switch to a 6-digit code checked with `secrets.compare_digest` + max 5 attempts in session, tighten `@ratelimit` (e.g. `5/m`), track 2FA verification in `request.session` (remove `User.is_2fa_authenticated`), and configure a shared `CACHES` backend for production.
  Effort: medium

[CRITICAL] Security — Reflected XSS in form_helpers via unescaped SafeString
  File: a_core/templatetags/form_helpers.py:147-162,195-212
  Problem: `render_field` and `render_form_errors` concatenate `wrapper_class`, `field.errors`, `field.help_text`, and `error` into raw f-strings and wrap the result in `SafeString(html)`. Any validation error or attribute containing user-controlled data executes arbitrary JavaScript.
  Fix: Rewrite with `django.utils.html.format_html` and `format_html_join` (passing explicit args/kwargs per Django 6.0), or delete both tags and render errors in templates.
  Effort: small

[CRITICAL] Security — User admin inherits ModelAdmin instead of UserAdmin (plaintext password risk)
  File: accounts/admin.py:5-7
  Problem: `UserAmin` (misspelled) subclasses `admin.ModelAdmin` instead of `django.contrib.auth.admin.UserAdmin`. Editing or adding a user in Django Admin exposes the password hash field and stores entered passwords in plaintext without hashing.
  Fix: Subclass `django.contrib.auth.admin.UserAdmin` (and rename to `UserAdmin`), configuring `fieldsets`/`add_fieldsets` for email-based auth.
  Effort: small

[CRITICAL] Security — Open redirect in custom set_language view
  File: accounts/views.py:200-213
  Problem: `redirect(request.META.get('HTTP_REFERER', '/'))` redirects to an unvalidated `Referer` header, enabling open redirects; it also sets the language cookie without `secure`/`samesite`/`httponly` flags.
  Fix: Delete `views.set_language` and `LanguageTogglerForm`, and mount Django's built-in `path('i18n/', include('django.conf.urls.i18n'))` (`django.views.i18n.set_language`), which validates `next`/`Referer` via `url_has_allowed_host_and_scheme`.
  Effort: trivial

[CRITICAL] Bug — Second user creation crashes with IntegrityError on unique username
  File: accounts/models.py:8-28, accounts/managers.py:5-33
  Problem: `User` inherits `AbstractUser` (whose `username` field is `unique=True`, default `""`), while `CustomUserManager.create_user()` and `create_superuser()` never set `username`. Creating a second user fails with `UNIQUE constraint failed: accounts_user.username`.
  Fix: Add `username = None` on `User` (with a migration) for email-only auth, or require/generate a unique `username` in `CustomUserManager`.
  Effort: small

[CRITICAL] Security — Email verification token expiration check is unreachable (indentation bug)
  File: accounts/views.py:37-51
  Problem: The `signer.unsign(signed_ts, max_age=...)` check is indented inside `except (..., DoesNotExist):`. When a valid user is found, `signed_ts` is never checked; when triggered on a missing user, it renders `http_templates/410_token_expired.html`, which does not exist (500 error).
  Fix: Remove `TimestampSigner` and `signed_ts` from the URL/view/email helper; Django's `default_token_generator` already enforces expiration via `PASSWORD_RESET_TIMEOUT`.
  Effort: small

[HIGH] Security — Unsafe hardcoded JSON-LD in base.html with undefined variables
  File: templates/base.html:46-198
  Problem: `base.html` embeds a 150-line JSON-LD `<script>` filled with undefined template variables (`{{website_url}}`, `{{business_name}}`, `{{faq_question_1}}`, etc.) using HTML autoescaping rather than JSON/script-safe escaping (`\u003c`/`\u003e`), while the XSS-safe `a_core/seo.py` + `{% site_json_ld %}` already exists unused.
  Fix: Replace lines 46–198 with `{% load seo_helpers %}{% site_json_ld %}` (and replace `<link rel="canonical" href="{{request.build_absolute_uri}}">` with `{% canonical_url %}`).
  Effort: small

[HIGH] Security — Localhost in production CSRF_TRUSTED_ORIGINS & HSTS enabled in dev
  File: a_django_starter/settings.py:61-65,71-73
  Problem: `CSRF_TRUSTED_ORIGINS` unconditionally includes `http://localhost:8000` and `http://127.0.0.1:8000` even when `DJANGO_IS_PRODUCTION=True`, and `f"https://{host}"` produces invalid origins for leading-dot `ALLOWED_HOSTS` entries (`.example.com` -> `https://.example.com`). Meanwhile `SECURE_HSTS_SECONDS = 31536000` (with `PRELOAD`) is active even when `DEBUG=True`.
  Fix: Add localhost origins only when `DEBUG` is True, convert leading-dot hosts to `https://*.example.com`, and set `SECURE_HSTS_*` only when `DJANGO_IS_PRODUCTION` is True.
  Effort: trivial

[HIGH] Security — Unescaped script interpolation & broken form_id in UnsavedFormWarningMixin
  File: a_core/mixins.py:103-177, accounts/forms.py:11, accounts/templates/registration/login.html:18
  Problem: `__init__` does `kwargs.pop('unsaved_form_warning_form_id', None)`, wiping out any class-level `unsaved_form_warning_form_id`. `form_id` is interpolated raw into `mark_safe(<script>...)`, and `message.replace("'", "\\'")` fails to escape backslashes or `</script>`. `__str__` also appends the `<script>` automatically while `login.html` renders `{{ form.unsaved_form_warning_script|safe }}`, duplicating it on `{{ form }}` and triggering unsaved-changes alerts on the login form.
  Fix: Default to `self.unsaved_form_warning_form_id`, pass `message` via `escapejs` or `data-*` attributes (avoiding inline `<script>` + `mark_safe`), remove the mixin from `LoginForm`, and pick one rendering hook (don't inject in both `__str__` and template).
  Effort: small

[HIGH] Security — GET logout allowed & PasswordResetView lacks rate limiting
  File: accounts/views.py:124-131, accounts/urls.py:25-32
  Problem: `logout_view` accepts GET requests (allowing forced logout via `<img src="/accounts/logout/">`; Django's `LogoutView` removed GET support in Django 5.0). `PasswordResetView` has no `@ratelimit`, allowing password-reset email flooding.
  Fix: Add `@require_POST` to `logout_view` (or use `LogoutView`) and decorate `PasswordResetView` with `@method_decorator(ratelimit(key="ip", rate="5/h", method="POST", block=True), name="post")`.
  Effort: trivial

[HIGH] Bug — Post-login ?next= redirect is completely broken
  File: accounts/views.py:78-83, accounts/templates/registration/login.html:14,50-52
  Problem: `login.html` posts to `action="{% url 'accounts:login' %}"` (dropping the query string) and sends `next` in a hidden POST input, but `login_view` only reads `request.GET.get("next")`. `url_has_allowed_host_and_scheme` also omits `require_https=request.is_secure()`.
  Fix: Read `request.POST.get("next") or request.GET.get("next") or resolve_url("accounts:profile")` and pass `require_https=request.is_secure()`.
  Effort: trivial

[HIGH] Security — Payment integrations missing timeouts, Flouci verification, constant-time HMAC, and requests dependency
  File: a_core/payments/flouci.py:2,77, a_core/payments/paymee.py:4,13,70-97, requirements.txt
  Problem: Both payment modules import `requests`, which is not in `requirements.txt`, and make `requests.post()` calls with no `timeout` (can hang workers indefinitely). `flouci.py` discards `payment_id` and has no server-side verification call (relying on `success_link` redirect allows payment bypass). `paymee.py`'s `verify_webhook` uses `==` instead of `hmac.compare_digest`, treats truthy strings like `"0"`/`"false"` as `"1"`, and hashes literal `"None"` if `PAYMEE_API_KEY` is unset.
  Fix: Add `requests` (or use stdlib `urllib.request`) with `timeout=15` and `raise_for_status()`, return `(link, payment_id)` + add `verify_flouci_payment()`, guard missing `PAYMEE_API_KEY`, validate `payment_status` strictly as bool/int, and use `hmac.compare_digest`.
  Effort: medium

[HIGH] Django 6 Compatibility — Deprecated ADMINS tuples (6.0), EMAIL_BACKEND/fail_silently (6.1), and version mismatch
  File: a_django_starter/settings.py:48-51,256-267, a_core/utils/email_utils.py:61,158, requirements.txt:3, AGENTS.md:3, README.md:1
  Problem: `requirements.txt` pins `Django==6.0.5`, while `venv`, `AGENTS.md`, and `README.md` are on **Django 6.1.4**. `ADMINS` uses `(name, email)` tuples (deprecated in Django 6.0). Under Django 6.1.4, `EMAIL_BACKEND` immediately emits `RemovedInDjango2028Warning: The EMAIL_BACKEND setting is deprecated. Migrate to MAILERS before Django 2028.`, and `fail_silently`/`connection` arguments on `send_mail`/`EmailMultiAlternatives` are deprecated.
  Fix: Change `ADMINS` to `[email.strip() for email in ...]`. Pick one target version across `requirements.txt`, `venv`, `AGENTS.md`, and `README.md`; if staying on 6.1+, migrate `EMAIL_*` settings to `MAILERS` and remove deprecated `fail_silently`/`connection` kwargs.
  Effort: small

[HIGH] Convention — AGENTS.md and README.md contradict the new a_core/ app split
  File: AGENTS.md:17, README.md:11, a_core/, accounts/templates/widgets/
  Problem: `AGENTS.md` and `README.md` document that utilities, template tags, widgets, and payments live in `accounts/`, but uncommitted changes moved them into `a_core/` while leaving widget templates in `accounts/templates/widgets/` and stale `from accounts.*` docstrings in `a_core/fields.py:46`, `a_core/widgets.py:19`, and `a_core/payments/paymee.py:109`.
  Fix: Either commit to `a_core/` (register it in `INSTALLED_APPS`, move `accounts/templates/widgets/` to `a_core/templates/widgets/`, fix docstrings, and update `AGENTS.md` + `README.md`) or revert the move back into `accounts/`.
  Effort: small

[HIGH] Bug — All four custom backup/DB management commands crash or lack safety guards
  File: a_core/management/commands/migratestart.py:12, clean_dump.py:25-26, drop_all_tables.py:84-87, backup_psql.py:121-125
  Problem: `migratestart` calls `super().handle()`, which always raises `NotImplementedError`. `clean_dump` excludes `token_blacklist.*` (not installed), crashing `dumpdata` (and `backup_psql`'s fixture step) with `LookupError`. `drop_all_tables` writes to `<backup_dir>/psql/...` without creating `psql/`, lacks a `DEBUG`/production guard, and crashes on SQLite. `backup_psql` uses `os.sys.executable` + relative `"manage.py"` and crashes on SQLite (`db["USER"]`).
  Fix: Remove `super().handle()` in `migratestart` (or delete it); filter `clean_dump` excludes against `apps.is_installed()`; call `backup_path.parent.mkdir(parents=True, exist_ok=True)` and block `drop_all_tables` when `not settings.DEBUG` (unless explicit flag); validate PostgreSQL engine and use `sys.executable` + `settings.BASE_DIR / "manage.py"`.
  Effort: small

[HIGH] Bug — Infinite click-listener leak in key_value_widget.html & null crash in image_preview_widget.html
  File: accounts/templates/widgets/key_value_widget.html:203-235, accounts/templates/widgets/image_preview_widget.html:142-144,242
  Problem: `key_value_widget.html` passes `container = document.querySelector(...)` (an Element, not a function) to `addEventListener('DOMContentLoaded', ...)` and runs `initKeyValueWidgets()` on a 1s `setInterval` forever with no idempotency guard—attaching a duplicate click listener every second. `image_preview_widget.html` calls `previewWrapper.appendChild(...)` in `showLoading()`, crashing with `TypeError` whenever no image is currently saved, and uses unscoped `document.querySelector` (breaking multiple image widgets per form).
  Fix: Use event delegation or a `MutationObserver` + `dataset.initialized` flag in `key_value_widget.html`; scope DOM queries to the widget wrapper and null-check `previewWrapper` in `image_preview_widget.html`.
  Effort: small

[MEDIUM] Security — IP spoofing in get_request_ip & broken IPWhitelistMiddleware behind Nginx
  File: a_core/utils/api_utils.py:72-93, accounts/middlewares.py:55-84, nginx/starter-file-for-nginx:137
  Problem: `get_request_ip` blindly trusts the leftmost entry of `X-Forwarded-For`, which clients can spoof because Nginx uses `$proxy_add_x_forwarded_for` (appending). Conversely, `IPWhitelistMiddleware` reads `REMOTE_ADDR`, which behind Nginx is always `127.0.0.1` (letting all external traffic bypass the whitelist), and checks `startswith(path)` without trailing-slash boundaries (`/admin-x` matches `/admin`).
  Fix: Read `HTTP_X_REAL_IP` (set by Nginx) or rightmost untrusted hop when behind a trusted proxy; normalize protected paths with trailing slashes and avoid calling `reverse()` in `__init__`.
  Effort: small

[MEDIUM] Bug — LocaleMiddleware misordered & django-htmlmin unmaintained
  File: a_django_starter/settings.py:107-109, requirements.txt:5,7,10
  Problem: `LocaleMiddleware` is positioned after `CommonMiddleware` and `HtmlMinifyMiddleware`, whereas Django requires it after `SessionMiddleware` and before `CommonMiddleware` so `APPEND_SLASH` redirects respect locale. `django-htmlmin==0.11.0` has been unmaintained since 2019 and pulls in `beautifulsoup4`, `html5lib`, `six`, `soupsieve`, and `webencodings` for minimal gain when Nginx serves gzip/brotli.
  Fix: Move `LocaleMiddleware` immediately after `SessionMiddleware`. Consider removing `django-htmlmin` and its transitive dependencies.
  Effort: trivial

[MEDIUM] Security — AuthByEmailBackend introduces timing side-channel and duplicates ModelBackend
  File: accounts/backends.py:8-17, a_django_starter/settings.py:212-214
  Problem: `AuthByEmailBackend` returns `None` immediately on `DoesNotExist` without running a dummy password hash (enabling timing-based email enumeration) and skips email normalization. Because `User.USERNAME_FIELD = 'email'`, Django's built-in `ModelBackend` already authenticates by email *with* timing-attack protection.
  Fix: Delete `accounts/backends.py` and remove `AUTHENTICATION_BACKENDS` from `settings.py`.
  Effort: trivial

[MEDIUM] Bug — Email templates use wrong block name and leak hardcoded client branding (sefbs.tn / FBS)
  File: templates/emails/email_base.html:35-38,45-46, accounts/templates/registration/verify_your_email.html:4,22, accounts/templates/registration/password_reset_email.html:3
  Problem: `email_base.html` defines `{% block email_heading %}`, while both child templates override `{% block email_subject %}` (so greetings never render). `email_base.html` also contains a duplicate `<tr>` tag and hardcoded `https://sefbs.tn/` / `Visitez sefbs.tn` links; `verify_your_email.html` says `activer mon compte FBS`.
  Fix: Rename child blocks to `email_heading`, remove the extra `<tr>`, and replace `sefbs.tn`/`FBS` with generic starter placeholders or settings.
  Effort: trivial

[MEDIUM] Bug — Duplicated handle_partials decorator with debug print() and 500 on denied partial
  File: a_core/decorators.py:1-81, a_core/utils/decorators.py:150-234
  Problem: `PartialConfig` and `handle_partials` are duplicated verbatim in both files. Both contain a debug `print(request.get_host() + request.path)`. When an unknown `partial` query param arrives and `default="deny"` is not in `config.partials`, `template` becomes `""` and `render(request, "", context)` raises a 500 `TemplateDoesNotExist` instead of 400/404.
  Fix: Delete `a_core/decorators.py` (or the copy in `a_core/utils/decorators.py`), remove `print()`, and return `HttpResponseBadRequest` / `Http404` when `template` is empty.
  Effort: trivial

[MEDIUM] Bug — Multiple broken utility functions across a_core/
  File: multiple files
  Problem:
  - `a_core/utils/email_utils.py:183`: `def email_is_allowed(self, email, ...)` has a stray `self` parameter on a module function (`TypeError` on call); `send_verification_email:42` hardcodes `https://` even in dev and silently swallows all exceptions (`except Exception: pass`).
  - `a_core/utils/image_utils.py:100-121`: `validate_image_aspectratio` never calls `image_field.seek(0)` after `Image.open()`, uses private `img._getexif()` instead of `ImageOps.exif_transpose()`, and passes the *invalid* `aspect_ratio` to `_suggest_dimensions()` (suggesting wrong dimensions).
  - `a_core/widgets.py:34-36`: `KeyValueWidget.format_value` crashes with `JSONDecodeError` on `""` or invalid JSON.
  - `a_core/templatetags/tag_helpers.py:7,122`: `{% switch %}` without `{% else %}` crashes with `AssertionError` on non-matching input; `case_tag` returns `None`.
  - `a_core/utils/safety_utils.py:93-127,145-281`: `is_safe_upload` never inspects PDFs and doesn't check `img.format` against the file extension; `SpamDetector` ships placeholder `"your spammiest words"`, flags all Arabic/non-Latin-1 scripts, and rejects any string containing digits or 15+ char words.
  - `a_core/utils/api_utils.py:16-55`: `request_rate_limit` has a non-atomic `get`/`incr` race, mints a fresh `uuid4` per cookieless request (trivial bot bypass), and duplicates `django-ratelimit`.
  Fix: Delete `request_rate_limit`, `SpamDetector`, `contains_malicious_code`, and `tag_helpers.py`; fix the remaining 3 helpers (`email_is_allowed`, `validate_image_aspectratio`, `KeyValueWidget.format_value`).
  Effort: small

[MEDIUM] Bug — Invalid handler429 in urls.py & broken URL in orphaned 429 template
  File: a_django_starter/urls.py:42, templates/http_templates/429_too_many_requests.html:8,90
  Problem: Django has no `handler429` hook (`django-ratelimit` raises `Ratelimited(PermissionDenied)` -> `handler403` unless `RATELIMIT_VIEW` is configured). `429_too_many_requests.html` is never rendered, has `<title>403 - Accès interdit</title>`, and contains `{% url 'notifications:contact' %}` (which raises `NoReverseMatch`).
  Fix: Remove `handler429`, configure `RATELIMIT_VIEW = "accounts.views.custom_429"` returning status 429 with `429_too_many_requests.html`, and remove the dead `notifications:contact` URL + fix the `<title>`.
  Effort: trivial

[MEDIUM] Bug — SITE_DOMAIN_PREFIX vs SITE_URL_PREFIX mismatch & import-time settings snapshots in seo.py
  File: a_django_starter/settings.py:295, a_core/seo.py:94-106,127
  Problem: `settings.py` defines `SITE_DOMAIN_PREFIX` while `a_core/seo.py` reads `SITE_URL_PREFIX`, so the fallback is silently ignored. `a_core/seo.py` also snapshots settings (`SITE_NAME`, etc.) at import time, breaking `@override_settings` in tests.
  Fix: Standardize on one setting name (`SEO_SITE_ORIGIN` / `SITE_DOMAIN_PREFIX`) and read settings lazily inside functions.
  Effort: trivial

[MEDIUM] Over-engineering — Template tags shadow Django built-ins and seo.py ships dead e-commerce/blog schemas
  File: a_core/templatetags/string_helpers.py, list_helpers.py, date_helpers.py, a_core/seo.py:354-678
  Problem: `string_helpers` shadows built-in `slugify`, `join`, and `center` (breaking `|center:20` with an incompatible `"20,+"` signature) and duplicates `striptags`, `title`, `lower`, `upper`, `truncatechars`, `truncatewords`. `list_helpers` shadows `first`, `last`, `dictsort` and duplicates `slice`. `date_helpers` uses naive `date.today()` instead of `timezone.localdate()` and duplicates `|date:"Y"/"F"/"l"/"c"` (breaking i18n via OS `strftime`). `a_core/seo.py` has ~320 lines of domain-specific `Product`/`Blog`/`FAQ` schemas referencing nonexistent models.
  Fix: Delete shadowed/built-in duplicate filters, switch remaining date helpers to `timezone.localdate()`, and trim `a_core/seo.py` to generic canonical/JSON-LD/site-graph/breadcrumb helpers.
  Effort: small

[MEDIUM] Upgrade hygiene — Missing Vite npm scripts, missing .env.example, dummy home messages, stale robots.txt/README
  File: package.json:6-8, templates/robots.txt:4,10, home/views.py:8-11, README.md:27,53
  Problem: `package.json` lacks `dev`/`build` scripts. There is no `.env.example` file, `README.md`'s example uses invalid emails (`admin1.fake.fake`) and wrong folder name (`cd django-starter-bt5`). `home_view` emits 4 dummy lorem messages on every request. `robots.txt` hardcodes `Disallow: /admin/*` and `Sitemap: https://www.example.com/sitemap.xml`.
  Fix: Add `"dev": "vite"` and `"build": "vite build"` to `package.json`, commit a `.env.example`, remove dummy messages from `home_view`, and clean up `robots.txt` and `README.md`.
  Effort: trivial

[LOW] Dead code — Orphaned toast.html, duplicate agent/skills/ folder, and dev static/invoice/upload_to polish
  File: templates/includes/components/toast.html, agent/skills/, a_django_starter/settings.py:238-245, a_django_starter/urls.py:47, a_core/payments/invoice.py:34,41, a_core/utils/db_utils.py:96
  Problem: `toast.html` is unused (`base.html` includes `toast2.html`). `agent/skills/` duplicates `.agents/skills/`. `ManifestStaticFilesStorage` is active in `DEBUG=True` (fragile if `collectstatic` isn't run) and `urls.py:47` redundantly serves `STATIC_ROOT` in dev. `invoice.py` mutates caller's `context['domain']` and interpolates unsanitized `filename` into `Content-Disposition`. `GenerateUniqueFileName` uses `os.path.join` (Windows backslashes in storage paths).
  Fix: Delete `toast.html` and `agent/skills/`; use `StaticFilesStorage` when `DEBUG=True` and drop `urls.py:47`; copy `context` and sanitize `filename` in `invoice.py`; join `upload_to` with `/` (`PurePosixPath`).
  Effort: small

[LOW] Conventions — Mixed i18n, broken Font Awesome 4 icons, invalid Bootstrap classes, duplicated error-page CSS
  File: templates/base.html:3,10,229, templates/http_templates/*.html, accounts/templates/registration/password_reset_*.html, home/templates/home/home.html:14, accounts/templates/accounts/profile.html:6,13, locale/fr/LC_MESSAGES/django.po
  Problem: `base.html` defaults `<html lang>` to `"fr"` despite `LANGUAGE_CODE = 'en'` and renders the CSRF token twice (`<meta>` and `{% csrf_token %}`). `password_reset_complete.html` and `password_reset_done.html` use removed FA4 `fa-check-circle-o` and nonexistent Bootstrap `mb-6`. `home.html` and `profile.html` display `user.username` (empty for email-only users). All 6 `http_templates/*.html` copy-paste ~100 lines of CSS and mix `lang="en"` with French copy. `locale/fr/LC_MESSAGES/django.po` is stale (old paths, fuzzy entries, `"courrier electronic"`).
  Fix: Use `{% get_current_language %}` in `base.html`, update icons to `fa-regular fa-circle-check` and `mb-4`, display `user.email`, extract a shared `http_templates/base_error.html`, and refresh translations.
  Effort: small

[NIT] Upgrade hygiene — Stale Django 5.2 doc URLs, redundant DEFAULT_AUTO_FIELD, settings print(), unused imports, zero tests
  File: a_django_starter/settings.py:24-31,179,251, asgi.py:7, wsgi.py:7, accounts/apps.py:5, home/apps.py:5, accounts/views.py:1,17,21, home/views.py:2, a_core/utils/decorators.py:10,14,16
  Problem: Doc links still reference `en/5.2/`. Explicit `DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'` in `settings.py`, `accounts/apps.py`, and `home/apps.py` is redundant since Django 6.0 defaults to `BigAutoField`. `settings.py` prints startup config to stdout on every import (including management commands). Several files have duplicate/unused imports, and all `tests.py` files are empty.
  Fix: Update doc links, remove redundant `DEFAULT_AUTO_FIELD` declarations, remove/log the `settings.py` banner, clean unused imports, and add basic smoke tests for auth, 2FA, and `manage.py check`.
  Effort: small

[NIT] Django 6 Opportunity — Replace removed SECURE_BROWSER_XSS_FILTER with native ContentSecurityPolicyMiddleware
  File: a_django_starter/settings.py:75-78
  Problem: `SECURE_BROWSER_XSS_FILTER = True` was removed in Django 4.0 and sits under a `#csp policy` comment doing nothing. Django 6.0 ships native CSP support (`ContentSecurityPolicyMiddleware` + `SECURE_CSP` / `SECURE_CSP_REPORT_ONLY`).
  Fix: Delete `SECURE_BROWSER_XSS_FILTER = True` and optionally wire `django.middleware.csp.ContentSecurityPolicyMiddleware` with `SECURE_CSP_REPORT_ONLY` (note: inline `<script>`/`<style>` blocks in templates will need nonces or extraction into Vite bundles before enforcing strict CSP).
  Effort: medium
```

---

## C. Simplification Candidates

Items whose cleanest fix is **delete it** or **replace with Django built-ins**:

1. **`accounts/backends.py` (`AuthByEmailBackend`)** — Delete entirely; Django's built-in `ModelBackend` already authenticates via `USERNAME_FIELD = 'email'` with timing-attack protection.
2. **`accounts/views.py:set_language` + `a_core/forms.py:LanguageTogglerForm` + `a_core/context_processors.py`** — Replace with Django's built-in `django.conf.urls.i18n` (`set_language` view) and `{% get_current_language %}` / `{% get_available_languages %}` from `{% load i18n %}`.
3. **`a_core/utils/decorators.py:atomic_transaction`** — Delete; `@transaction.atomic` already works with or without parentheses.
4. **`a_core/utils/db_utils.py:get_or_create_atomic`** — Delete; `Model.objects.get_or_create()` is already atomic and handles `IntegrityError`.
5. **`a_core/mixins.py:FormMessageMixin`** — Delete; replace with Django's built-in `django.contrib.messages.views.SuccessMessageMixin`.
6. **`a_core/utils/api_utils.py:request_rate_limit`** — Delete; buggy, cookieless-bypassable duplicate of `django-ratelimit`.
7. **`a_core/utils/safety_utils.py:SpamDetector` & `contains_malicious_code`** — Delete; placeholder keyword sets, broken heuristics, and false sense of XSS security.
8. **`a_core/decorators.py`** (or the duplicate half of `a_core/utils/decorators.py`) — Delete the duplicate `PartialConfig` / `handle_partials` copy.
9. **`a_core/templatetags/tag_helpers.py` (`{% switch %}`/`{% case %}`)** — Delete; crashes on unmatched values and Django's `{% if %}`/`{% elif %}` is cleaner.
10. **Shadowed/redundant template filters** in `string_helpers.py` (`slugify`, `strip_tags`, `titlecase`, `lowercase`, `uppercase`, `join`, `center`, `truncate_chars`, `truncate_words`), `list_helpers.py` (`first`, `last`, `dictsort`, `slice_list`, `paginate`), and `date_helpers.py` (`year`, `month_name`, `weekday_name`, `to_iso`) — Delete and use Django built-in filters + `Paginator`.
11. **`a_core/seo.py:354-678`** (`build_product_schema`, `build_blog_*`, `build_contact_faq_schema`) — Delete app-specific reference schemas for nonexistent models; keep only the generic SEO/JSON-LD core.
12. **`templates/includes/components/toast.html` & `agent/skills/`** — Delete dead/duplicated files.
13. **`django-htmlmin` (+ `beautifulsoup4`, `html5lib`, `six`, `soupsieve`, `webencodings`)** — Consider deleting from `requirements.txt` and `MIDDLEWARE`; unmaintained since 2019 and superseded by Nginx gzip/brotli.
14. **`a_django_starter/settings.py:76` (`SECURE_BROWSER_XSS_FILTER`) & `:251` (`DEFAULT_AUTO_FIELD`) + `accounts/apps.py:5` + `home/apps.py:5`** — Delete dead/now-default settings.
15. **`a_core/management/commands/migratestart.py`** — Delete broken 12-line wrapper (or fix if genuinely desired).

---

## D. Django 6 Upgrade Checklist

> **Version note:** `requirements.txt` pins `Django==6.0.5`, while the active `venv`, `AGENTS.md`, and `README.md` are on **Django 6.1.4**. Items below cover both 6.0 and 6.1 so you can settle on one target cleanly.

### Needs action
- [ ] **Reconcile Django version pin** (`requirements.txt` `6.0.5` vs `venv`/`AGENTS.md`/`README.md` `6.1.4`).
- [ ] **`ADMINS` setting format** (`a_django_starter/settings.py:48-51`) — Replace `(name, email)` tuples with a list of email strings.  
  *Ref:* Django 6.0 release notes → *Features deprecated in 6.0 → Miscellaneous* (`ADMINS` and `MANAGERS` tuple pairs).
- [ ] **`EMAIL_BACKEND` → `MAILERS` & deprecated email kwargs** (`a_django_starter/settings.py:256-267`, `a_core/utils/email_utils.py:61,158`) — Confirmed active `RemovedInDjango2028Warning` under installed Django 6.1.4. Migrate to `MAILERS` if targeting 6.1+.  
  *Ref:* Django 6.1 deprecation (`RemovedInDjango2028Warning`: `EMAIL_BACKEND`, `fail_silently`, `connection`).
- [ ] **Remove dead `SECURE_BROWSER_XSS_FILTER = True`** (`a_django_starter/settings.py:76`) — Removed in Django 4.0; optionally adopt Django 6.0's `ContentSecurityPolicyMiddleware` + `SECURE_CSP_REPORT_ONLY`.  
  *Ref:* Django 6.0 release notes → *What's new in Django 6.0 → Content Security Policy support*.
- [ ] **Drop redundant `DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'`** (`a_django_starter/settings.py:251`, `accounts/apps.py:5`, `home/apps.py:5`) — Now the framework default.  
  *Ref:* Django 6.0 release notes → *What's new in Django 6.0 → Models / Settings* (`DEFAULT_AUTO_FIELD` defaults to `BigAutoField`).
- [ ] **Fix `django_ratelimit.E003` (`LocMemCache`)** (`a_django_starter/settings.py`) — Configure a shared cache backend for production and verify `django-ratelimit==4.1.0` with `python manage.py check --deploy` once startup `ImportError` is fixed.
- [ ] **Verify `django-htmlmin==0.11.0` with `HTML_MINIFY=True`** — *Needs verification* under production mode (`DJANGO_IS_PRODUCTION=True`) with real rendered templates; package is unmaintained since 2019 (recommended to remove).
- [ ] **Update stale Django 5.2 doc URLs** (`settings.py:179`, `asgi.py:7`, `wsgi.py:7`).

### Checked and clean for Django 6.0 / 6.1
- [x] **`format_html()` without args/kwargs** (*Features removed in 6.0*): No calls present (when fixing `form_helpers.py`, always pass args/kwargs).
- [x] **`Model.save()` / `asave()` positional arguments** (*Features removed in 6.0*): All `.save()` calls use keyword args (`update_fields=...`) or no args.
- [x] **`BaseConstraint` positional args / `CheckConstraint(check=...)`** (*Features removed in 6.0*): None used.
- [x] **`FORMS_URLFIELD_ASSUME_HTTPS` & `DjangoDivFormRenderer`** (*Features removed in 6.0*): None used.
- [x] **`django.core.mail` positional optional args** (*Features deprecated in 6.0*): `send_mail()` and `EmailMultiAlternatives()` pass optional args as keywords (note 6.1 deprecation of `fail_silently`/`connection` above).
- [x] **`finders.find(all=...)` & `login(request, None)`** (*Features removed in 6.1*): `strict_static.py` calls `finders.find(path)` with no `all` arg; `login(request, user)` always passes a verified `user`.
- [x] **`django.utils.itercompat`, `cx_Oracle`, `ModelAdmin.lookup_allowed` / `log_deletion`** (*Features removed in 6.0*): None used.
- [x] **Django 6.0 template partials (`template.html#partial`)**: Already anticipated in `handle_partials` (`a_core/decorators.py`); just deduplicate and fix the missing-partial 500 bug.
