# AGENTS.md

Guidance for AI coding agents working on this Django 6.1.4 starter project.

> **Read this first.** This file describes how the project is wired together and the conventions agents should follow. If you discover the actual codebase differs from what is documented here, **update this file** as part of your change (don't silently work around it).

---

## 1. Project Overview

A "maximalist" Django 6.1.4 starter kit that ships with:

- Auth workflow (signup, email verification, 6-digit session 2FA + resend, profile update, password change/reset) + modular hardened settings (`a_django_starter/settings/{base,dev,prod}.py`) + enforced Django 6 CSP + `django.tasks` email queue + `/healthz/`
- Bootstrap 5 + Font Awesome 7 Free bundled locally through **Vite**
- Static + media configured for production
- i18n (translation) and a light/dark theme toggler
- Payment integrations scaffolded (Flouci, Paymee)
- Utility layer (filters, components, widgets, decorators, mixins, payments, SEO, tasks, management commands) **centralized in the `a_core/` app**
- Hardened Nginx config (`nginx/starter-file-for-nginx`), multi-stage `Dockerfile`, `compose.yaml`, and GitHub Actions CI (`.github/workflows/ci.yml`)
- 3rd-party helpers: `django-ratelimit`, `django-browser-reload`
- Optional Postgres (SQLite is the default)

The project is meant to be a baseline that gets extended, so prefer **small, composable additions** that respect the existing layout over sweeping refactors.

---

## 2. Tech Stack

| Layer | Choice |
|---|---|
| Framework | Django 6.1.4 |
| Python deps | `requirements.txt` (includes `django-ratelimit`, `django-browser-reload==1.18.0`) |
| Frontend bundler | Vite |
| CSS | Bootstrap 5 |
| Icons | Font Awesome 7 Free (bundled locally via Vite) |
| DB | SQLite (default) or PostgreSQL |
| Email | SMTP |
| Live reload | `django-browser-reload` (toggleable) |

Assume **no TypeScript, no SPA framework, no Tailwind** unless the user explicitly asks.

---

## 3. Repository Layout (expected)

- `a_django_starter/` — Modular settings package (`settings/base.py`, `settings/dev.py`, `settings/prod.py`), URLs, WSGI/ASGI, logging config
- `a_core/` — Shared starter utilities: `decorators.py`, `mixins.py`, `fields.py`, `widgets.py`, `seo.py`, `tasks.py`, `views.py` (`/healthz/`), `payments/`, `templatetags/`, `utils/`, `management/commands/`, `templates/widgets/`
- `accounts/` — Custom `User` model, auth/2FA views, forms, middlewares, and registration/profile templates
- `home/` — Starter homepage app (can be replaced or deleted)
- `templates/` — Shared base layout, includes/components, emails, and HTTP error templates
- `assets/` → built by Vite into `static/`

Some folders are created lazily. Verify before creating duplicates.


## 4. Output and artifacts
always after finishing paste artifacts as markdowns under '.agents/work/plans' or '.agents/work/reports'


## 5. Testing conventions

- Always write Django tests in a dedicated `tests/` package per app — never scatter test functions across `views.py`, `models.py`, or `tests.py`.
- One test module per concern, named after what it covers:
  - `tests/test_views.py` — view logic, status codes, templates, redirects
  - `tests/test_models.py` — model methods, constraints, managers
  - `tests/test_forms.py` — form validation and cleaning
  - `tests/test_urls.py` — URL routing and reverse resolution
  - `tests/test_serializers.py` — serializer validation and output (DRF)
  - `tests/test_admin.py` — admin registrations and custom admin behavior
  - `tests/test_tasks.py` — Celery/background tasks
  - `tests/test_signals.py` — signal handlers
  - `tests/test_utils.py` — helpers and pure functions
  - `tests/test_integration.py` — multi-layer flows (view + model + DB)
- If a module grows beyond ~300 lines or mixes unrelated concerns, split it further with a suffix: `test_views_auth.py`, `test_views_billing.py`, etc.
- Keep `tests/__init__.py` empty (or absent if using namespace packages) so Django's test runner discovers the package.
- Do not create a `tests.py` file alongside the `tests/` package — Django will complain about duplicate module names.
- Each test module should be runnable in isolation:

      python manage.py test app_name.tests.test_views

- Use `TestCase` / `TransactionTestCase` from `django.test` (or DRF's `APITestCase`) — never `unittest.TestCase` when DB access is involved.
- Fixtures, factories, and shared helpers go in `tests/factories.py` or `tests/helpers.py`, not duplicated across modules.
- Name tests as behavior statements: `test_returns_403_for_anonymous_user`, not `test_view_1`.
- Every new view, model method, form, or serializer must ship with at least one test in the matching module in the same commit/PR.
- Run the full suite before finishing any task:

      python manage.py test

### Example layout

    app_name/
        tests/
            __init__.py
            factories.py
            helpers.py
            test_views.py
            test_models.py
            test_forms.py
            test_urls.py
            test_serializers.py
            test_admin.py
            test_tasks.py
            test_signals.py
            test_utils.py
            test_integration.py