from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    STORAGES={
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    },
)
class HomeViewTests(TestCase):
    def test_home_renders_200_with_enforced_csp_local_assets_and_no_inline_js(self):
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Content-Security-Policy", resp.headers)
        self.assertNotIn(b"cdnjs.cloudflare.com", resp.content)
        self.assertNotIn(b"onchange=", resp.content)
        self.assertNotIn(b"lorem ipsm", resp.content)
        self.assertNotIn(b'name="csrf-token"', resp.content)
