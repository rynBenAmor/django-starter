from django import forms
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.template import Context, Template
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.models import User
from accounts.views import custom_429


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
    STORAGES={
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    },
)
class AccountViewsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.password = "StrongPass!123"
        self.user = User.objects.create_user(
            email="alice@example.com",
            password=self.password,
            is_email_verified=True,
        )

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
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)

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

    def test_2fa_full_flow_and_session_isolation(self):
        self.user.enabled_2fa = True
        self.user.save(update_fields=["enabled_2fa"])

        resp = self.client.post(
            reverse("accounts:login"),
            {"email": self.user.email, "password": self.password, "next": "/"},
        )
        self.assertRedirects(resp, reverse("accounts:verify_2fa"), fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)

        code = self.client.session["2fa_code"]
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())

        self.assertEqual(self.client.get(reverse("accounts:verify_2fa")).status_code, 200)

        wrong_resp = self.client.post(reverse("accounts:verify_2fa"), {"code": "000000"})
        self.assertEqual(wrong_resp.status_code, 200)
        self.assertEqual(self.client.session["2fa_attempts"], 1)

        ok_resp = self.client.post(reverse("accounts:verify_2fa"), {"code": code})
        self.assertRedirects(ok_resp, "/", fetch_redirect_response=False)
        self.assertTrue(self.client.session.get("2fa_verified"))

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
            self.assertEqual(
                self.client.post(reverse("accounts:verify_2fa"), {"code": "999999"}).status_code,
                200,
            )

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
        self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 200)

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
            "{% load form_helpers %}{% render_field form.name wrapper_class=cls %}{% render_form_errors form %}"
        ).render(Context({"form": form, "cls": 'x"><script>alert(3)</script>'}))

        self.assertNotIn("<script>", rendered)
        self.assertNotIn("<svg onload=", rendered)
        self.assertNotIn("<img src=x onerror=", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)

    def test_custom_429_renders_without_error(self):
        req = RequestFactory().get("/")
        resp = custom_429(req)
        self.assertEqual(resp.status_code, 429)
        self.assertIn(b"429", resp.content)

    def test_signup_creates_unverified_user_and_sends_verification_email(self):
        resp = self.client.post(
            reverse("accounts:signup"),
            {
                "email": "NewUser@Example.com",
                "first_name": "Jane",
                "last_name": "Doe",
                "password1": "VeryStrongPass!99",
                "password2": "VeryStrongPass!99",
            },
        )
        self.assertRedirects(resp, reverse("accounts:login"), fetch_redirect_response=False)
        created = User.objects.get(email="newuser@example.com")
        self.assertFalse(created.is_email_verified)
        self.assertEqual(created.first_name, "Jane")
        self.assertEqual(len(mail.outbox), 1)
        # Plain-text body must contain the full clickable activation link and verify cleanly
        self.assertIn("/accounts/verify_email/", mail.outbox[0].body)
        link_line = next(
            line.strip()
            for line in mail.outbox[0].body.splitlines()
            if "/accounts/verify_email/" in line
        )
        verify_path = link_line.split("testserver", 1)[-1]
        verify_resp = self.client.get(verify_path)
        self.assertRedirects(verify_resp, reverse("accounts:login"), fetch_redirect_response=False)
        created.refresh_from_db()
        self.assertTrue(created.is_email_verified)

    def test_signup_rejects_duplicate_email_and_mismatched_passwords(self):
        resp = self.client.post(
            reverse("accounts:signup"),
            {
                "email": self.user.email,
                "password1": "VeryStrongPass!99",
                "password2": "DifferentPass!99",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(User.objects.filter(email=self.user.email).count(), 1)

    def test_resend_2fa_enforces_cooldown_and_resends_after_cooldown(self):
        self.user.enabled_2fa = True
        self.user.save(update_fields=["enabled_2fa"])

        self.client.post(
            reverse("accounts:login"),
            {"email": self.user.email, "password": self.password},
        )
        first_code = self.client.session["2fa_code"]
        self.assertEqual(len(mail.outbox), 1)

        # Immediate resend blocked by 60s cooldown
        resp_cooldown = self.client.post(reverse("accounts:resend_2fa"))
        self.assertRedirects(resp_cooldown, reverse("accounts:verify_2fa"), fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.client.session["2fa_code"], first_code)

        # Simulate elapsed cooldown -> sends fresh code
        session = self.client.session
        session["2fa_created_at"] = int(session["2fa_created_at"]) - 120
        session.save()

        resp_resent = self.client.post(reverse("accounts:resend_2fa"))
        self.assertRedirects(resp_resent, reverse("accounts:verify_2fa"), fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 2)

    def test_profile_update_and_password_change_flow(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse("accounts:profile"),
            {"first_name": "Alice", "last_name": "Smith"},
        )
        self.assertRedirects(resp, reverse("accounts:profile"), fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Alice")
        self.assertEqual(self.user.last_name, "Smith")

        pw_resp = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": self.password,
                "new_password1": "NewStrongPass!456",
                "new_password2": "NewStrongPass!456",
            },
        )
        self.assertRedirects(
            pw_resp, reverse("accounts:password_change_done"), fetch_redirect_response=False
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewStrongPass!456"))
