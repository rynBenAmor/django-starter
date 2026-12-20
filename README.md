# a personal maximalist django 6.1.4 starter

This project contains:

- Django 6.1.4
- The essentials of an Auth workflow (signup, email verification, 6-digit 2FA + resend, profile edit, password change/reset), modular settings (`settings/base.py`, `dev.py`, `prod.py`), enforced Django 6 CSP, `django.tasks` email queue, and `/healthz/`
- Bootstrap 5 + Font Awesome 7 Free bundled locally via Vite (with webfonts in `static/webfonts/`)
- Hardened Nginx starter config, multi-stage `Dockerfile`, `compose.yaml`, and GitHub Actions CI
- auto browser reload via django-browser-reload==1.18.0 (toggleable using the DJANGO_BROWSER_RELOAD variable)
- Static and media files set up (ready for production)
- Simple translation and theme toggler (can delete or add django-modeltranslation on top of it for a complete solution, decide early or suffer)
- Extra utility: filters/components/widgets/functions/payment methods etc... (centralized in `a_core/` app)
- 3rd party packages include (`django-ratelimit`, `django-browser-reload`)

---

**Note:** Copy `.env.example` to `.env` before running the project.

<details>
<summary>Example <code>.env</code> file</summary>

```env
EMAIL_HOST_USER="fake@fake.fake"
DEFAULT_FROM_EMAIL="fake@fake.fake"
EMAIL_HOST_PASSWORD="fake app password"
EMAIL_PORT=587

DJANGO_IS_PRODUCTION=False
# You can use: python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
DJANGO_SECRET_KEY="django-insecure-r01(sc^4!ugxu##tmb*q&5l!@o7tejc3#%50mh9nn6od3hss#c"
DJANGO_ADMIN_EMAILS="admin1@example.com,admin2@example.com"
DJANGO_BROWSER_RELOAD=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,

DB_TYPE='sqlite'
DB_NAME=''
DB_USER=''
DB_PASSWORD=''
# Use "db" if Django is run inside Docker, else "host.docker.internal" or "localhost"
DB_HOST=localhost
DB_PORT=5432

FLOUCI_APP_SECRET=''
FLOUCI_APP_TOKEN=''

PAYMEE_API_KEY=''

```
</details>

## 📦 Install Dependencies

```bash
git clone "https://github.com/rynBenAmor/django-starter.git"
cd django-starter
python -m venv venv
venv/scripts/activate
pip install -r requirements.txt

npm install
npm run build # builds assets/ into static/

python manage.py collectstatic --noinput --clear # optional
python manage.py migrate
python manage.py runserver
```