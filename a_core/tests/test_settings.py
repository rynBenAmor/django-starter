from django.conf import settings
from django.test import TestCase


class SettingsHardeningTests(TestCase):
    def test_locale_middleware_is_between_session_and_common(self):
        mw = settings.MIDDLEWARE
        session_idx = mw.index("django.contrib.sessions.middleware.SessionMiddleware")
        locale_idx = mw.index("django.middleware.locale.LocaleMiddleware")
        common_idx = mw.index("django.middleware.common.CommonMiddleware")
        self.assertLess(session_idx, locale_idx)
        self.assertLess(locale_idx, common_idx)

    def test_enforced_csp_tasks_mailers_and_no_htmlmin(self):
        self.assertIn("django.middleware.csp.ContentSecurityPolicyMiddleware", settings.MIDDLEWARE)
        self.assertTrue(getattr(settings, "SECURE_CSP", None))
        self.assertNotIn("'unsafe-inline'", settings.SECURE_CSP["script-src"])
        self.assertFalse(any("htmlmin" in m for m in settings.MIDDLEWARE))
        self.assertFalse(hasattr(settings, "SECURE_BROWSER_XSS_FILTER"))
        self.assertIn("default", settings.MAILERS)
        self.assertIn("default", settings.TASKS)
