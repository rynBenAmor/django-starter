from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse
from django.test import RequestFactory, TestCase, override_settings

from accounts.middlewares import IPWhitelistMiddleware


class IPWhitelistMiddlewareTests(TestCase):
    @override_settings(TRUSTED_PROXIES=["127.0.0.1"])
    def test_blocks_external_ip_behind_nginx_and_ignores_unrelated_prefix(self):
        mw = IPWhitelistMiddleware(lambda req: HttpResponse("ok"))
        factory = RequestFactory()

        # External client proxied via Nginx (REMOTE_ADDR=127.0.0.1, X-Real-IP=203.0.113.9)
        blocked_req = factory.get("/admin/", REMOTE_ADDR="127.0.0.1", HTTP_X_REAL_IP="203.0.113.9")
        blocked_req.user = AnonymousUser()
        self.assertEqual(mw(blocked_req).status_code, 404)

        # Unrelated path sharing prefix (/admin-docs/) must not be blocked
        unrelated_req = factory.get("/admin-docs/", REMOTE_ADDR="203.0.113.9")
        unrelated_req.user = AnonymousUser()
        self.assertEqual(mw(unrelated_req).status_code, 200)

        # Direct whitelisted localhost allowed
        ok_req = factory.get("/admin/", REMOTE_ADDR="127.0.0.1")
        ok_req.user = AnonymousUser()
        self.assertEqual(mw(ok_req).status_code, 200)
