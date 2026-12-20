from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse


class HealthzViewTests(TestCase):
    def test_healthz_returns_200_when_db_and_cache_are_healthy(self):
        resp = self.client.get(reverse("healthz"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"status": "ok", "database": "ok", "cache": "ok"})

    @patch("a_core.views.cache.set", side_effect=RuntimeError("redis down"))
    def test_healthz_returns_503_when_cache_fails(self, _mock_set):
        resp = self.client.get(reverse("healthz"))
        self.assertEqual(resp.status_code, 503)
        data = resp.json()
        self.assertEqual(data["status"], "degraded")
        self.assertEqual(data["cache"], "error")
