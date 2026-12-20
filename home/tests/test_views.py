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
    def test_home_renders_200_with_csp_report_only_header_and_no_dummy_messages(self):
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Content-Security-Policy-Report-Only", resp.headers)
        self.assertNotIn(b"lorem ipsm", resp.content)
        self.assertNotIn(b'name="csrf-token"', resp.content)
