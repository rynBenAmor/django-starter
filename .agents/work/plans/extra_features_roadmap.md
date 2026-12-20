# Starter Kit Roadmap — Extra Features to Consider Next

All audit findings (Phases 0–3) are resolved. If you want to level up this Django 6.1 starter further without bloating it, here are high-value, composable additions worth considering:

## 1. Auth Completeness (High Value)
- **User Signup / Registration flow** — `login.html` and `home.html` currently link "Sign up" to `#`. Adding a clean signup view + `SignupForm` wired into `send_verification_email()` + `@ratelimit` completes the auth loop end-to-end.
- **2FA "Resend code" endpoint & TOTP/Authenticator app option** — `verify_2fa.html` links "Resend" to `#`. Adding a cooldown-throttled resend POST endpoint (e.g., 60s cooldown) fixes that dead link; optionally offering TOTP (`pyotp`) alongside email OTP gives users phishing-resistant 2FA.
- **Password change & account settings view** — Let authenticated users update their password (`PasswordChangeView`), name, and active sessions from `accounts/profile/`.

## 2. Django 6 Native Feature Upgrades
- **Promote `SECURE_CSP_REPORT_ONLY` → enforced `SECURE_CSP`** — Extract the remaining inline `<script>`/`<style>` blocks (in `theme_toggler.html`, `2fa_code_input.html`, `toast2.html`, `profile.html`, and widget templates) into Vite-bundled JS/SCSS or attach `nonce="{{ csp_nonce }}"`, then switch to enforced `SECURE_CSP`.
- **Django 6.0 Background Tasks (`django.tasks`) for transactional email** — Wrap `send_verification_email` and `send_2fa_code` in `@task` so email sending doesn't block HTTP request threads once a worker backend is plugged in.
- **Health check endpoint (`/healthz/`)** — Lightweight unauthenticated view checking DB + cache connectivity for Docker/Kubernetes/uptime monitors.

## 3. Developer Experience & Production Readiness
- **Docker + Compose starter (`Dockerfile`, `compose.yaml`)** — Multi-stage build (Node/Vite asset build → slim Python/Gunicorn runtime) with optional Postgres + Redis services matching `.env.example`.
- **CI workflow (`.github/workflows/ci.yml`)** — Run `python -Wd manage.py check`, `python -Wd manage.py test`, `makemigrations --check --dry-run`, and `npm run build` on every push/PR.
- **Refresh i18n message catalogs** — Run `django-admin makemessages -l fr` and `compilemessages` so `locale/fr/LC_MESSAGES/django.po` reflects the cleaned templates and views.
- **Font Awesome local bundle via Vite** — Replace the `cdnjs.cloudflare.com` Font Awesome 6 link in `base.html` with `@fortawesome/fontawesome-free` bundled via Vite so CSP can drop external CDN hosts completely and pages work offline.
