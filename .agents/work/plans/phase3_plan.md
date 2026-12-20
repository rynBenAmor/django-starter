# Phase 3 Plan — Medium/Low Fixes, Utility Pruning, Frontend Cleanup & Test Layout

## Goals
Eliminate remaining Medium/Low bugs, prune dead/duplicated/shadowing starter code, align templates and repo tooling, and bring test packages 100% in line with `AGENTS.md` Section 5.

## Tasks

### 1. Proxy IP & Middleware Hardening
- **`a_core/utils/api_utils.py`:** Fix `get_request_ip()` so it does not blindly trust the client-spoofable leftmost `X-Forwarded-For` entry (prefer `HTTP_X_REAL_IP` or rightmost untrusted hop when behind configurable `TRUSTED_PROXIES`, defaulting safely to `REMOTE_ADDR`).
- **`accounts/middlewares.py`:** Update `IPWhitelistMiddleware` to read trusted client IP via `get_request_ip()`, normalize protected path boundaries with trailing slashes, and defer `reverse('admin:index')` out of `__init__`.

### 2. Utility Fixes & Dead/Redundant Code Pruning
- **Fix bugs in kept utilities:**
  - `a_core/utils/email_utils.py`: Remove stray `self` parameter from module-level `email_is_allowed(email, allowed_domains)`.
  - `a_core/utils/image_utils.py`: Call `image_field.seek(0)` after `Image.open()`, replace deprecated `img._getexif()` with `ImageOps.exif_transpose()`, and pass target ratio (`min_ratio`/`max_ratio`) instead of the invalid `aspect_ratio` to `_suggest_dimensions()`.
  - `a_core/widgets.py`: Guard `KeyValueWidget.format_value()` against empty strings and invalid JSON.
  - `a_core/utils/db_utils.py`: Use POSIX `/` paths (`PurePosixPath`) in `GenerateUniqueFileName`.
  - `a_core/utils/safety_utils.py`: In `is_safe_upload()`, validate `img.format` matches file extension and verify PDF magic header (`%PDF-`).
  - `a_core/templatetags/date_helpers.py`: Replace naive `date.today()` with `django.utils.timezone.localdate()`.
- **Delete redundant/broken/shadowing starter bloat:**
  - `a_core/utils/api_utils.py`: Delete `request_rate_limit` (buggy duplicate of `django-ratelimit`).
  - `a_core/utils/safety_utils.py`: Delete `SpamDetector` and `contains_malicious_code`.
  - `a_core/utils/db_utils.py`: Delete `get_or_create_atomic` (built into `QuerySet.get_or_create`).
  - `a_core/decorators.py`: Delete `atomic_transaction` (`@transaction.atomic` already works as a decorator).
  - `a_core/mixins.py`: Delete `FormMessageMixin` (use built-in `SuccessMessageMixin`).
  - `a_core/templatetags/tag_helpers.py`: Delete (`{% switch %}` crashes on unmatched values).
  - `a_core/templatetags/string_helpers.py`, `list_helpers.py`, `date_helpers.py`: Remove filters that shadow or duplicate Django built-ins (`slugify`, `strip_tags`, `titlecase`, `lowercase`, `uppercase`, `join`, `center`, `truncate_chars`, `truncate_words`, `first`, `last`, `dictsort`, `slice_list`, `paginate`, `year`, `month_name`, `weekday_name`, `to_iso`).

### 3. Templates, Email Branding & Cleanup
- **`templates/emails/email_base.html` & child email templates:** Remove duplicate `<tr>`, remove hardcoded `sefbs.tn`/`FBS` client branding, and fix `{% block email_subject %}` -> `{% block email_heading %}` in `verify_your_email.html` and `password_reset_email.html`.
- **Password reset templates:** Replace removed Font Awesome 4 `fa-check-circle-o` with `fa-regular fa-circle-check` and invalid Bootstrap `mb-6` with `mb-4`.
- **Base/home/components:** Remove unused `templates/includes/components/toast.html`, remove duplicate CSRF token output in `base.html`, remove 4 dummy lorem `messages` from `home/views.py`, and clean up `templates/robots.txt`.
- **`a_django_starter/urls.py` & `settings.py`:** Remove redundant dev `static(STATIC_URL, document_root=STATIC_ROOT)` and replace stdout `print()` banner in `settings.py` (or guard cleanly).

### 4. Repo Tooling, Docs & Test Package Compliance
- **`package.json`:** Add `"dev": "vite"` and `"build": "vite build"` scripts.
- **`.env.example` & `README.md`:** Add `.env.example` (including `REDIS_URL` and `EMAIL_HOST`) and fix `README.md` (`cd django-starter`, valid example emails).
- **Remove duplicate `agent/` directory** (exact duplicate of `.agents/`).
- **Test layout (`AGENTS.md` Section 5):** Split `accounts/tests.py` into `accounts/tests/` (`test_models.py`, `test_views.py`, `test_admin.py`), add `a_core/tests/test_utils.py`, and remove empty `home/tests.py` (or add `home/tests/test_views.py`).

## Decisions to Confirm Before Phase 3
1. **Remove `django-htmlmin`?** (Unmaintained since 2019; drops 6 packages from `requirements.txt` since Nginx gzip/brotli compresses HTML.)
2. **Add Django 6.0 `ContentSecurityPolicyMiddleware` in `SECURE_CSP_REPORT_ONLY` mode?** (Optional hardening; won't break inline scripts while in report-only mode.)
