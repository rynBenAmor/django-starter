"""Centralized SEO helpers, canonical URL builders, and XSS-safe JSON-LD schemas.

Every site-specific value is read lazily from Django settings (all optional), so
overrides in tests (`@override_settings`) and per-environment configs work cleanly.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Iterable
from typing import Any

from django.conf import settings
from django.templatetags.static import static
from django.utils.html import strip_tags
from django.utils.safestring import SafeString, mark_safe

try:
    from .utils import get_safe_image_url  # type: ignore
except ImportError:

    def get_safe_image_url(value: Any) -> str | None:  # type: ignore[misc]
        if not value:
            return None
        url = getattr(value, "url", None)
        if url:
            return url
        text = str(value)
        return text or None


def _setting(name: str, default: Any = "") -> Any:
    return getattr(settings, name, default)


# Characters that could break out of <script type="application/ld+json">
_JSON_LD_ESCAPES = {
    ord(">"): "\\u003e",
    ord("<"): "\\u003c",
    ord("&"): "\\u0026",
    ord("\u2028"): "\\u2028",
    ord("\u2029"): "\\u2029",
}


# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------
def site_origin(request=None) -> str:
    """Return canonical scheme + host without trailing slash."""
    configured = (
        _setting("SEO_SITE_ORIGIN", "")
        or _setting("SITE_DOMAIN_PREFIX", "")
        or _setting("SITE_URL_PREFIX", "")
    ).rstrip("/")
    if _setting("DJANGO_IS_PRODUCTION", False) and configured:
        return configured
    if request is not None:
        try:
            return f"{request.scheme}://{request.get_host()}".rstrip("/")
        except Exception:
            pass
    return configured or "http://localhost:8000"


def absolute_url(path_or_url: str, request=None) -> str:
    """Convert a relative site path into an absolute URL."""
    if not path_or_url:
        return ""
    if path_or_url.startswith(("http://", "https://")):
        return path_or_url
    origin = site_origin(request)
    return f"{origin}/{path_or_url.lstrip('/')}"


def static_absolute_url(static_path: str, request=None) -> str:
    """Return an absolute URL for a static asset path."""
    return absolute_url(static(static_path), request)


def build_canonical_url(request, *, path: str | None = None, page: int | None = None) -> str:
    """
    Build a clean canonical URL stripping tracking/filter/sort query params.
    Preserves ?page=N only when N > 1.
    """
    target_path = path if path is not None else (getattr(request, "path", "/") or "/")
    url = absolute_url(target_path, request)
    if page is not None and page > 1:
        return f"{url}?page={int(page)}"
    return url


# ---------------------------------------------------------------------------
# Text / JSON-LD cleaning
# ---------------------------------------------------------------------------
def clean_text(value: Any, max_length: int = 160) -> str:
    """Convert HTML or text into clean single-line plain text truncated on a word boundary."""
    if not value:
        return ""
    text = strip_tags(str(value))
    text = html.unescape(text)
    text = re.sub(r"[\U00010000-\U0010ffff]", "", text)
    text = re.sub(r"[\r\n\t\xa0]+", " ", text)
    text = re.sub(r"\s{2,}", " ", text).strip()
    if max_length and len(text) > max_length:
        clipped = text[:max_length].rsplit(" ", 1)[0].rstrip(" ,;:-.")
        return f"{clipped or text[:max_length - 1]}…"
    return text


def clean_schema(obj: Any) -> Any:
    """Recursively strip None, empty strings, empty lists, and empty dicts."""
    if isinstance(obj, dict):
        cleaned = {}
        for k, v in obj.items():
            cv = clean_schema(v)
            if cv not in (None, "", [], {}):
                cleaned[k] = cv
        return cleaned
    if isinstance(obj, list):
        cleaned_list = [clean_schema(v) for v in obj]
        return [v for v in cleaned_list if v not in (None, "", [], {})]
    return obj


def serialize_json_ld(data: Any) -> str:
    """Clean and safely serialize a Schema.org dict/list for embedding in a JSON-LD script tag."""
    cleaned = clean_schema(data)
    if not cleaned:
        return ""
    raw = json.dumps(cleaned, ensure_ascii=False, separators=(",", ":"))
    return raw.translate(_JSON_LD_ESCAPES)


def render_json_ld(data: Any) -> SafeString:
    """Render a complete XSS-safe <script type='application/ld+json'> tag."""
    payload = serialize_json_ld(data)
    if not payload:
        return mark_safe("")
    return mark_safe(f'<script type="application/ld+json">{payload}</script>')


# ---------------------------------------------------------------------------
# Identity helpers
# ---------------------------------------------------------------------------
def _business_id(request=None) -> str:
    return f"{site_origin(request)}/#organization"


def _website_id(request=None) -> str:
    return f"{site_origin(request)}/#website"


# ---------------------------------------------------------------------------
# Organization / site graph
# ---------------------------------------------------------------------------
def build_organization_schema(request=None) -> dict[str, Any]:
    """Build a Schema.org Organization / LocalBusiness node from settings."""
    origin = site_origin(request)
    site_name = _setting("SEO_SITE_NAME", "My Site")
    site_legal_name = _setting("SEO_SITE_LEGAL_NAME", site_name)
    site_short_name = _setting("SEO_SITE_SHORT_NAME", "")
    default_description = _setting("SEO_DEFAULT_DESCRIPTION", "")
    logo_static = _setting("SEO_LOGO", "")
    default_og_image_static = _setting("SEO_DEFAULT_OG_IMAGE", "")

    node: dict[str, Any] = {
        "@type": _setting("SEO_ORGANIZATION_TYPE", "Organization"),
        "@id": _business_id(request),
        "name": site_legal_name,
        "url": f"{origin}/",
    }
    if site_short_name:
        node["alternateName"] = site_short_name
    if default_description:
        node["description"] = default_description
    if logo_static:
        node["logo"] = {"@type": "ImageObject", "url": static_absolute_url(logo_static, request)}
    if default_og_image_static:
        node["image"] = [static_absolute_url(default_og_image_static, request)]

    scalar_fields = {
        "email": "SEO_ORGANIZATION_EMAIL",
        "telephone": "SEO_ORGANIZATION_PHONE",
        "priceRange": "SEO_ORGANIZATION_PRICE_RANGE",
        "paymentAccepted": "SEO_ORGANIZATION_PAYMENT_ACCEPTED",
        "currenciesAccepted": "SEO_ORGANIZATION_CURRENCY",
        "hasMap": "SEO_ORGANIZATION_MAP_URL",
    }
    for key, setting_name in scalar_fields.items():
        value = _setting(setting_name, "")
        if value:
            node[key] = value

    same_as = _setting("SEO_ORGANIZATION_SAME_AS", [])
    if same_as:
        node["sameAs"] = list(same_as)

    address = _setting("SEO_ORGANIZATION_ADDRESS", None)
    if address:
        node["address"] = {"@type": "PostalAddress", **address}

    geo = _setting("SEO_ORGANIZATION_GEO", None)
    if geo:
        node["geo"] = {"@type": "GeoCoordinates", **geo}

    hours = _setting("SEO_ORGANIZATION_OPENING_HOURS", None)
    if hours:
        node["openingHoursSpecification"] = [
            {"@type": "OpeningHoursSpecification", **h} for h in hours
        ]

    founder = _setting("SEO_ORGANIZATION_FOUNDER", "")
    if founder:
        node["founder"] = {"@type": "Person", "name": founder}

    return node


def build_site_graph(request=None) -> dict[str, Any]:
    """Global site-wide Schema.org graph: Organization/LocalBusiness + WebSite."""
    origin = site_origin(request)
    site_name = _setting("SEO_SITE_NAME", "My Site")
    site_short_name = _setting("SEO_SITE_SHORT_NAME", "")
    site_locale = _setting("SEO_LOCALE", "en-US")
    search_url_template = _setting("SEO_SEARCH_URL", "")

    website_node: dict[str, Any] = {
        "@type": "WebSite",
        "@id": _website_id(request),
        "name": site_name,
        "url": f"{origin}/",
        "inLanguage": site_locale,
        "publisher": {"@id": _business_id(request)},
    }
    if site_short_name:
        website_node["alternateName"] = site_short_name
    if search_url_template:
        website_node["potentialAction"] = {
            "@type": "SearchAction",
            "target": f"{origin}{search_url_template}",
            "query-input": "required name=search_term_string",
        }

    return {
        "@context": "https://schema.org",
        "@graph": [
            build_organization_schema(request),
            website_node,
        ],
    }


def build_breadcrumbs(items: Iterable[tuple[str, str]], request=None) -> dict[str, Any]:
    """Build a Schema.org BreadcrumbList from (name, path_or_url) pairs."""
    list_elements = []
    for idx, (name, target) in enumerate(items, start=1):
        if not name or not target:
            continue
        list_elements.append(
            {
                "@type": "ListItem",
                "position": idx,
                "name": clean_text(name, max_length=120),
                "item": absolute_url(target, request),
            }
        )
    return {
        "@type": "BreadcrumbList",
        "itemListElement": list_elements,
    }


def build_homepage_schema(request=None) -> dict[str, Any]:
    """WebPage node for the homepage."""
    origin = site_origin(request)
    site_name = _setting("SEO_SITE_NAME", "My Site")
    default_og_title = _setting("SEO_DEFAULT_OG_TITLE", site_name)
    default_description = _setting("SEO_DEFAULT_DESCRIPTION", "")
    site_locale = _setting("SEO_LOCALE", "en-US")

    return {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "@id": f"{origin}/#webpage",
        "url": f"{origin}/",
        "name": default_og_title or site_name,
        "description": default_description,
        "inLanguage": site_locale,
        "isPartOf": {"@id": _website_id(request)},
        "about": {"@id": _business_id(request)},
    }


def build_collection_schema(
    name: str,
    description: str,
    url: str,
    items: Iterable[Any],
    breadcrumbs: Iterable[tuple[str, str]],
    *,
    request=None,
    image_url: str | None = None,
    about: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a generic CollectionPage + ItemList + BreadcrumbList."""
    page_url = absolute_url(url, request)
    site_locale = _setting("SEO_LOCALE", "en-US")
    list_items = []
    for idx, item in enumerate(items, start=1):
        img_raw = get_safe_image_url(getattr(item, "image", None))
        list_items.append(
            {
                "@type": "ListItem",
                "position": idx,
                "name": clean_text(item.name, max_length=120),
                "url": absolute_url(item.get_absolute_url(), request),
                "image": absolute_url(img_raw, request) if img_raw else None,
            }
        )

    collection_node = {
        "@type": "CollectionPage",
        "@id": f"{page_url}#page",
        "url": page_url,
        "name": clean_text(name, max_length=150),
        "description": clean_text(description, max_length=250),
        "inLanguage": site_locale,
        "isPartOf": {"@id": _website_id(request)},
        "image": [absolute_url(image_url, request)] if image_url else None,
        "about": about,
        "mainEntity": {
            "@type": "ItemList",
            "name": clean_text(name, max_length=150),
            "numberOfItems": len(list_items),
            "itemListElement": list_items,
        }
        if list_items
        else None,
    }

    return {
        "@context": "https://schema.org",
        "@graph": [
            collection_node,
            build_breadcrumbs(breadcrumbs, request),
        ],
    }


def build_seo_context(
    request=None,
    *,
    description: str | None = None,
    og_title: str | None = None,
    og_description: str | None = None,
    og_image: str | None = None,
    og_type: str = "website",
    canonical_url: str | None = None,
    robots: str = "index, follow",
    structured_data: dict[str, Any] | None = None,
    extra_og: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Return a normalized ``seo`` dict consumed by your base template."""
    site_name = _setting("SEO_SITE_NAME", "My Site")
    default_description = _setting("SEO_DEFAULT_DESCRIPTION", "")
    default_og_title = _setting("SEO_DEFAULT_OG_TITLE", site_name)
    default_og_image_static = _setting("SEO_DEFAULT_OG_IMAGE", "")

    clean_desc = clean_text(description, max_length=160) if description else default_description
    clean_og_desc = clean_text(og_description, max_length=160) if og_description else clean_desc
    resolved_image = (
        absolute_url(og_image, request)
        if og_image
        else (static_absolute_url(default_og_image_static, request) if default_og_image_static else "")
    )
    resolved_canonical = canonical_url or (
        build_canonical_url(request) if request is not None else ""
    )

    return {
        "description": clean_desc,
        "og_title": clean_text(og_title, max_length=120) if og_title else default_og_title,
        "og_description": clean_og_desc,
        "og_image": resolved_image,
        "og_type": og_type,
        "canonical_url": resolved_canonical,
        "robots": robots,
        "structured_data": structured_data,
        "extra_og": clean_schema(extra_og or {}),
    }
