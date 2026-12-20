from django.test import RequestFactory, TestCase, override_settings

from a_core.seo import (
    build_canonical_url,
    build_site_graph,
    render_json_ld,
    site_origin,
)


class SeoHelpersTests(TestCase):
    def test_render_json_ld_escapes_script_breakout_chars(self):
        payload = {"name": "</script><script>alert(1)</script>&test"}
        rendered = render_json_ld(payload)
        self.assertNotIn("</script><script>", rendered)
        self.assertIn("\\u003c/script\\u003e", rendered)
        self.assertIn("\\u0026test", rendered)

    @override_settings(
        DJANGO_IS_PRODUCTION=True,
        SEO_SITE_ORIGIN="",
        SITE_DOMAIN_PREFIX="https://starter.example.com",
        SEO_SITE_NAME="Starter Dynamic",
    )
    def test_settings_are_read_lazily_and_support_site_domain_prefix(self):
        self.assertEqual(site_origin(), "https://starter.example.com")
        graph = build_site_graph()
        website = graph["@graph"][1]
        self.assertEqual(website["name"], "Starter Dynamic")
        self.assertEqual(website["url"], "https://starter.example.com/")

    def test_build_canonical_url_strips_tracking_params_and_keeps_page(self):
        req = RequestFactory().get("/articles/?utm_source=x&page=2")
        self.assertEqual(
            build_canonical_url(req),
            "http://testserver/articles/",
        )
        self.assertEqual(
            build_canonical_url(req, page=2),
            "http://testserver/articles/?page=2",
        )
