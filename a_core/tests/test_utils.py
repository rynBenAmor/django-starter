import io

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone
from PIL import Image

from a_core.templatetags.date_helpers import is_today
from a_core.utils.api_utils import get_request_ip
from a_core.utils.db_utils import GenerateUniqueFileName
from a_core.utils.email_utils import email_is_allowed
from a_core.utils.image_utils import validate_image_aspectratio
from a_core.utils.safety_utils import is_safe_upload
from a_core.widgets import KeyValueWidget


class CoreUtilsTests(TestCase):
    @override_settings(TRUSTED_PROXIES=["127.0.0.1"])
    def test_get_request_ip_prevents_xff_spoofing(self):
        rf = RequestFactory()
        # Untrusted direct client forging X-Forwarded-For must be ignored
        untrusted = rf.get("/", REMOTE_ADDR="198.51.100.5", HTTP_X_FORWARDED_FOR="127.0.0.1")
        self.assertEqual(get_request_ip(untrusted), "198.51.100.5")

        # Behind trusted Nginx appending real client IP on the right
        proxied = rf.get(
            "/",
            REMOTE_ADDR="127.0.0.1",
            HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.7",
        )
        self.assertEqual(get_request_ip(proxied), "203.0.113.7")

    def test_email_is_allowed_works_as_module_function(self):
        self.assertTrue(email_is_allowed("user@Example.com", {"example.com"}))
        self.assertFalse(email_is_allowed("user@evil.com", {"example.com"}))

    def test_validate_image_aspectratio_resets_pointer_and_validates(self):
        buf = io.BytesIO()
        Image.new("RGB", (150, 100), color="red").save(buf, format="PNG")
        buf.seek(0)
        ratio = validate_image_aspectratio(buf, min_ratio=1.3, max_ratio=1.6)
        self.assertEqual(ratio, 1.5)
        self.assertEqual(buf.tell(), 0)

        bad_buf = io.BytesIO()
        Image.new("RGB", (100, 100), color="blue").save(bad_buf, format="PNG")
        bad_buf.seek(0)
        with self.assertRaises(ValidationError) as ctx:
            validate_image_aspectratio(bad_buf, min_ratio=1.5, max_ratio=1.5)
        self.assertIn("800x533", str(ctx.exception))
        self.assertEqual(bad_buf.tell(), 0)

    def test_key_value_widget_handles_empty_and_invalid_json(self):
        w = KeyValueWidget()
        self.assertEqual(list(w.format_value("")), [])
        self.assertEqual(list(w.format_value("{invalid")), [])
        self.assertEqual(list(w.format_value('{"a": "1"}')), [("a", "1")])

    def test_generate_unique_filename_uses_posix_slashes(self):
        gen = GenerateUniqueFileName("uploads/avatars")
        path = gen(None, "Photo.JPG")
        self.assertNotIn("\\", path)
        self.assertTrue(path.startswith("uploads/avatars/"))
        self.assertTrue(path.endswith(".jpg"))

    def test_is_safe_upload_checks_image_format_and_pdf_magic(self):
        # PNG disguised as .jpg must fail
        buf = io.BytesIO()
        Image.new("RGB", (20, 20), color="green").save(buf, format="PNG")
        fake_jpg = SimpleUploadedFile("fake.jpg", buf.getvalue(), content_type="image/jpeg")
        self.assertFalse(is_safe_upload(fake_jpg))

        # Fake PDF without %PDF- header must fail; real %PDF- passes
        bad_pdf = SimpleUploadedFile("x.pdf", b"<html>not pdf</html>", content_type="application/pdf")
        self.assertFalse(is_safe_upload(bad_pdf))
        good_pdf = SimpleUploadedFile("ok.pdf", b"%PDF-1.7\n...", content_type="application/pdf")
        self.assertTrue(is_safe_upload(good_pdf))

    def test_date_helpers_uses_timezone_localdate(self):
        self.assertTrue(is_today(timezone.now()))
