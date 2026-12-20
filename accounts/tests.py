from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.template import Context, Template
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.models import User


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    STORAGES={
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
    },
)
class Phase1SecurityAndAuthTests(TestCase):
    def setUp(self):
        cache.clear()
        self.password = "StrongPass!123"
        self.user = User.objects.create_user(
            email="alice@example.com",
            password=self.password,
            is_email_verified=True,
        )

    def test_create_multiple_users_without_username_collision(self):
        u2 = User.objects.create_user(email="bob@example.com", password=self.password)
        su = User.objects.create_superuser(email="admin@example.com", password=self.password)
        self.assertEqual(User.objects.count(), 3)
        self.assertTrue(su.is_staff and su.is_superuser and su.is_email_verified)
        self.assertEqual(u2.email, "bob@example.com")

    def test_user_admin_subclasses_django_user_admin_and_hashes_password(self):
        ma = admin.site._registry[User]
        self.assertIsInstance(ma, BaseUserAdmin)
        form = ma.add_form(
            data={
                "email": "newadmin@example.com",
                "usable_password": "true",
                "password1": self.password,
                "password2": self.password,
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        created = form.save()
        self.assertNotEqual(created.password, self.password)
        self.assertTrue(created.check_password(self.password))

    def test_login_respects_safe_next_and_blocks_open_redirect(self):
        resp = self.client.post(
            reverse("accounts:login"),
            {"email": self.user.email, "password": self.password, "next": "/"},
        )
        self.assertRedirects(resp, "/", fetch_redirect_response=False)

        self.client.logout()
        resp = self.client.post(
            reverse("accounts:login"),
            {"email": self.user.email, "password": self.password, "next": "https://evil.example/phish"},
        )
        self.assertRedirects(resp, reverse("accounts:profile"), fetch_redirect_response=False)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        resp_get = self.client.get(reverse("accounts:logout"))
        self.assertEqual(resp_get.status_code, 405)

        resp_post = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(resp_post, reverse("accounts:login"), fetch_redirect_response=False)

    def test_verify_email_valid_and_invalid_tokens(self):
        unverified = User.objects.create_user(email="unv@example.com", password=self.password)
        uid = urlsafe_base64_encode(force_bytes(unverified.pk))
        token = default_token_generator.make_token(unverified)

        bad_resp = self.client.get(
            reverse("accounts:verify_email", kwargs={"uidb64": uid, "token": "bad-token"})
        )
        self.assertEqual(bad_resp.status_code, 410)

        ok_resp = self.client.get(
            reverse("accounts:verify_email", kwargs={"uidb64": uid, "token": token})
        )
        self.assertRedirects(ok_resp, reverse("accounts:login"), fetch_redirect_response=False)
        unverified.refresh_from_db()
        self.assertTrue(unverified.is_email_verified)

    def test_2fa_full_flow_session_isolation_and_attempt_lockout(self):
        self.user.enabled_2fa = True
        self.user.save(update_fields=["enabled_2fa"])

        # Step 1: Login triggers 6-digit 2FA email and redirects to verify_2fa
        resp = self.client.post(
            reverse("accounts:login"),
            {"email": self.user.email, "password": self.password, "next": "/"},
        )
        self.assertRedirects(resp, reverse("accounts:verify_2fa"), fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)

        code = self.client.session["2fa_code"]
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())

        # GET verify_2fa renders cleanly (decorator fixed)
        get_resp = self.client.get(reverse("accounts:verify_2fa"))
        self.assertEqual(get_resp.status_code, 200)

        # Wrong code increments attempts; valid code succeeds and marks session verified
        wrong_resp = self.client.post(reverse("accounts:verify_2fa"), {"code": "000000"})
        self.assertEqual(wrong_resp.status_code, 200)
        self.assertEqual(self.client.session["2fa_attempts"], 1)

        ok_resp = self.client.post(reverse("accounts:verify_2fa"), {"code": code})
        self.assertRedirects(ok_resp, "/", fetch_redirect_response=False)
        self.assertTrue(self.client.session.get("2fa_verified"))

        # A second client without 2fa_verified in session gets logged out by Enforce2FAMiddleware
        other_client = self.client_class()
        other_client.force_login(self.user)
        blocked = other_client.get(reverse("accounts:profile"))
        self.assertRedirects(blocked, reverse("accounts:login"), fetch_redirect_response=False)

    def test_2fa_lockout_after_max_attempts(self):
        self.user.enabled_2fa = True
        self.user.save(update_fields=["enabled_2fa"])

        self.client.post(
            reverse("accounts:login"),
            {"email": self.user.email, "password": self.password},
        )
        for _ in range(4):
            cache.clear()
            resp = self.client.post(reverse("accounts:verify_2fa"), {"code": "999999"})
            self.assertEqual(resp.status_code, 200)

        cache.clear()
        final_resp = self.client.post(reverse("accounts:verify_2fa"), {"code": "999999"})
        self.assertRedirects(final_resp, reverse("accounts:login"), fetch_redirect_response=False)
        self.assertNotIn("2fa_code", self.client.session)

    def test_toggle_2fa_keeps_current_session_authenticated(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse("accounts:toggle_2fa_ajax"),
            HTTP_X_REQUESTED_WITH="MadeWithFetch",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["enabled_2fa"])

        # Subsequent request must NOT log the user out
        profile_resp = self.client.get(reverse("accounts:profile"))
        self.assertEqual(profile_resp.status_code, 200)

    def test_builtin_set_language_blocks_open_redirect(self):
        resp = self.client.post(
            reverse("set_language"),
            {"language": "fr", "next": "https://evil.example/steal"},
            HTTP_REFERER="https://evil.example/steal",
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], "/")

    def test_form_helpers_escape_xss_in_errors_and_attrs(self):
        class XSSForm(forms.Form):
            name = forms.CharField(help_text="<img src=x onerror=alert(1)>")

        form = XSSForm(data={"name": ""})
        form.is_valid()
        form.add_error("name", "<script>alert(1)</script>")
        form.add_error(None, "<svg onload=alert(2)>")

        rendered = Template(
            '{% load form_helpers %}{% render_field form.name wrapper_class=cls %}{% render_form_errors form %}'
        ).render(Context({"form": form, "cls": 'x"><script>alert(3)</script>'}))

        self.assertNotIn("<script>", rendered)
        self.assertNotIn("<svg onload=", rendered)
        self.assertNotIn("<img src=x onerror=", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)

    def test_custom_429_renders_without_error(self):
        from django.test import RequestFactory
        from accounts.views import custom_429

        req = RequestFactory().get("/")
        resp = custom_429(req)
        self.assertEqual(resp.status_code, 429)
        self.assertIn(b"429", resp.content)
