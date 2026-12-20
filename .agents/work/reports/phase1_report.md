# Phase 1 Report — Critical Security, Auth & User Fixes

## Summary of Changes

### 1. Email-Only Custom `User` Model, Manager, Admin & Backend
- **[accounts/models.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/models.py):** Set `username = None` to eliminate the `IntegrityError` on creating a second user; removed `is_2fa_authenticated` (moved 2FA verification to session state) and `check_2fa_condition`; added `verbose_name` to `is_email_verified` and `enabled_2fa`.
- **[accounts/managers.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/managers.py):** Normalized emails with `.lower().strip()`, validated `is_staff`/`is_superuser` in `create_superuser()`, and delegated cleanly to `create_user()`.
- **[accounts/admin.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/admin.py):** Replaced `UserAmin(admin.ModelAdmin)` with `UserAdmin(BaseUserAdmin)` + email-based `CustomUserCreationForm`/`CustomUserChangeForm` so Admin hashes passwords properly and exposes no raw password hashes.
- **Deleted `accounts/backends.py`** and removed `AUTHENTICATION_BACKENDS` from [settings.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_django_starter/settings.py) — Django's default `ModelBackend` already authenticates by `USERNAME_FIELD = "email"` with built-in dummy-hash timing-attack protection.
- Generated and applied migration `accounts/migrations/0006_remove_user_is_2fa_authenticated_and_more.py`.
- Updated [home/templates/home/home.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/home/templates/home/home.html) and [accounts/templates/accounts/profile.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/templates/accounts/profile.html) from `user.username` to `user.email`.

### 2. 2FA, Auth Flows, Email Verification & Rate Limiting
- **[accounts/views.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/views.py) & [accounts/middlewares.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/middlewares.py):**
  - Fixed `@not_authenticated_required("accounts:profile")` on `verify_2fa` (previously missing `next_url` arg, crashing on every request).
  - Upgraded 2FA from 4-digit to **6-digit** codes (`secrets.randbelow(1_000_000):06d`), constant-time `secrets.compare_digest()`, and a **5-attempt session lockout**. Updated [2fa_code_input.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/templates/includes/components/2fa_code_input.html) to 6 inputs.
  - Moved 2FA verification to `request.session["2fa_verified"] = True` (preventing cross-device bypass and preventing `toggle_2fa_status_ajax` from kicking out the user's current session).
  - Tightened `@ratelimit` from `10000/m` to `10/m` (`login_view`), `5/m` (`verify_2fa`), and `5/h` (`PasswordResetView` in [accounts/urls.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/urls.py)).
  - Added `@require_POST` to `logout_view`.
  - Fixed `?next=` post-login redirect to read `POST` then `GET` and enforce `require_https=request.is_secure()`.
  - Removed broken `TimestampSigner`/`signed_ts` from `verify_email` and [a_core/utils/email_utils.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/utils/email_utils.py) (relying on `default_token_generator`'s built-in `PASSWORD_RESET_TIMEOUT`), switched activation links to `request.scheme`, and logged send failures instead of swallowing exceptions.
- **[a_django_starter/settings.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_django_starter/settings.py) & [a_django_starter/urls.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_django_starter/urls.py):**
  - Added `'django_ratelimit'` to `INSTALLED_APPS`, configured `CACHES` (`RedisCache` via `REDIS_URL` in prod, `LocMemCache` in dev with dev-only `SILENCED_SYSTEM_CHECKS`), set `RATELIMIT_VIEW = "accounts.views.custom_429"`, removed invalid `handler429`, and fixed [429_too_many_requests.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/templates/http_templates/429_too_many_requests.html) (removed dead `notifications:contact` URL).
  - Switched `STORAGES["staticfiles"]` to `StaticFilesStorage` outside production (so tests and dev don't crash on missing manifest entries).

### 3. Open Redirect Fix (i18n) & XSS Fix (`form_helpers`)
- Replaced custom `set_language` view, `LanguageTogglerForm`, and `current_language_context` with Django's built-in `path('i18n/', include('django.conf.urls.i18n'))`, updating [language_toggler.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/templates/includes/components/language_toggler.html) and [base.html](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/templates/base.html) to use built-in `{% load i18n %}` tags. Removed `a_core/forms.py` and `a_core/context_processors.py` and updated [AGENTS.md](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/AGENTS.md).
- Rewrote `render_field` and `render_form_errors` in [a_core/templatetags/form_helpers.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/a_core/templatetags/form_helpers.py) using `format_html` / `format_html_join` (Django 6.0-safe and XSS-safe).

### 4. Automated Verification
- Added 11 tests in [accounts/tests.py](file:///c:/Users/ray3n/Documents/1dev_Dir/django%20projects/django-starter/accounts/tests.py) covering user creation, `UserAdmin` password hashing, safe/unsafe `?next=`, POST-only logout, email verification, 6-digit 2FA + session isolation + 5-attempt lockout + AJAX toggle, `set_language` open-redirect blocking, `form_helpers` XSS escaping, and 429 rendering.
