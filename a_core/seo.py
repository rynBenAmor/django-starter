"""Centralized SEO helpers, canonical URL builders, and XSS-safe JSON-LD schemas.

A drop-in, reusable SEO module for Django projects. Every site-specific value is
read from Django settings (all optional), so the module works out of the box with
sensible defaults and can be dropped into any project.

Recommended settings (define in settings.py, override per environment):

    # Identity --------------------------------------------------------------
    SEO_SITE_NAME = "My Site"
    SEO_SITE_LEGAL_NAME = "My Company Ltd"
    SEO_SITE_SHORT_NAME = "MS"
    SEO_LOCALE = "en-US"
    SEO_DEFAULT_DESCRIPTION = "Short tagline or boilerplate description."
    SEO_DEFAULT_OG_TITLE = "My Site — tagline"
    SEO_DEFAULT_OG_IMAGE = "images/og-default.jpg"   # static path
    SEO_LOGO = "images/logo.png"                     # static path

    # Canonical origin ------------------------------------------------------
    # If unset, falls back to SITE_URL_PREFIX, then the request host.
    SEO_SITE_ORIGIN = "https://example.com"

    # Organization / LocalBusiness node ------------------------------------
    SEO_ORGANIZATION_TYPE = "Organization"   # or "LocalBusiness", "HardwareStore", ...
    SEO_ORGANIZATION_EMAIL = "hello@example.com"
    SEO_ORGANIZATION_PHONE = "+1234567890"
    SEO_ORGANIZATION_PRICE_RANGE = "$$"      # or e.g. "100-500"
    SEO_ORGANIZATION_PAYMENT_ACCEPTED = "Cash, Credit Card"
    SEO_ORGANIZATION_CURRENCY = "USD"
    SEO_ORGANIZATION_MAP_URL = "https://maps.app.goo.gl/..."
    SEO_ORGANIZATION_SAME_AS = ["https://facebook.com/...", ...]
    SEO_ORGANIZATION_ADDRESS = {
        "streetAddress": "123 Main St",
        "addressLocality": "City",
        "postalCode": "12345",
        "addressCountry": "US",
    }
    SEO_ORGANIZATION_GEO = {"latitude": 0.0, "longitude": 0.0}
    SEO_ORGANIZATION_OPENING_HOURS = [
        {"dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
         "opens": "09:00", "closes": "17:00"},
    ]
    SEO_ORGANIZATION_FOUNDER = "Jane Doe"

    # URL names used in breadcrumbs (optional, safe defaults) ---------------
    SEO_HOME_URL_NAME = ""       # e.g. "home" or "/"
    SEO_BLOG_URL_NAME = ""       # e.g. "blog:list"
    SEO_CONTACT_URL_NAME = ""    # e.g. "contact"
    SEO_HOME_LABEL = "Home"
    SEO_BLOG_LABEL = "Blog"
    SEO_SEARCH_URL = "/search/?q={search_term_string}"

Notes
-----
* Product / blog / contact schema builders are provided as *reference implementations*.
  They expect model attributes named like the original project (``product_main.product``,
  ``post.get_absolute_url()``, etc.). Adapt or replace them per project.
* Everything else (canonical URLs, JSON-LD safety, breadcrumbs, site graph, SEO context)
  is fully generic.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Iterable
from typing import Any

from django.conf import settings
from django.templatetags.static import static
from django.urls import NoReverseMatch, reverse
from django.utils.html import strip_tags
from django.utils.safestring import SafeString, mark_safe

# Optional project helper. If unavailable, fall back to a tiny extractor that
# handles FieldFile / str / None.
try:
    from .utils import get_safe_image_url  # type: ignore
except ImportError:  # pragma: no cover - fallback for standalone use

    def get_safe_image_url(value: Any) -> str | None:  # type: ignore[misc]
        if not value:
            return None
        url = getattr(value, "url", None)
        if url:
            return url
        text = str(value)
        return text or None


# ---------------------------------------------------------------------------
# Settings-driven configuration (module-level snapshots)
# ---------------------------------------------------------------------------
def _setting(name: str, default: Any = "") -> Any:
    return getattr(settings, name, default)


SITE_NAME: str = _setting("SEO_SITE_NAME", "My Site")
SITE_LEGAL_NAME: str = _setting("SEO_SITE_LEGAL_NAME", SITE_NAME)
SITE_SHORT_NAME: str = _setting("SEO_SITE_SHORT_NAME", "")
DEFAULT_DESCRIPTION: str = _setting("SEO_DEFAULT_DESCRIPTION", "")
DEFAULT_OG_TITLE: str = _setting("SEO_DEFAULT_OG_TITLE", SITE_NAME)
DEFAULT_OG_IMAGE_STATIC: str = _setting("SEO_DEFAULT_OG_IMAGE", "")
LOGO_STATIC: str = _setting("SEO_LOGO", "")
SITE_LOCALE: str = _setting("SEO_LOCALE", "en-US")
SEARCH_URL_TEMPLATE: str = _setting("SEO_SEARCH_URL", "/search/?q={search_term_string}")

HOME_LABEL: str = _setting("SEO_HOME_LABEL", "Home")
BLOG_LABEL: str = _setting("SEO_BLOG_LABEL", "Blog")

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


def _resolve_url(name_or_path: str, fallback: str = "/") -> str:
    """
    Resolve a URL name via reverse, or pass through a path / full URL unchanged.
    Returns ``fallback`` when the name cannot be reversed.
    """
    if not name_or_path:
        return fallback
    if name_or_path.startswith(("http://", "https://", "/")):
        return name_or_path
    try:
        return reverse(name_or_path)
    except NoReverseMatch:
        return fallback


def _home_path() -> str:
    return _resolve_url(_setting("SEO_HOME_URL_NAME", ""), "/")


def _blog_path() -> str:
    return _resolve_url(_setting("SEO_BLOG_URL_NAME", ""), "/")


def _contact_path() -> str:
    return _resolve_url(_setting("SEO_CONTACT_URL_NAME", ""), "/contact/")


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
    """
    Build a Schema.org Organization / LocalBusiness node from settings.

    Set ``SEO_ORGANIZATION_TYPE`` to ``"LocalBusiness"``, ``"HardwareStore"``, etc. to
    unlock richer results. Additional fields (address, geo, hours, sameAs) are only
    emitted when their settings are non-empty.
    """
    origin = site_origin(request)
    node: dict[str, Any] = {
        "@type": _setting("SEO_ORGANIZATION_TYPE", "Organization"),
        "@id": _business_id(request),
        "name": SITE_LEGAL_NAME,
        "url": f"{origin}/",
    }
    if SITE_SHORT_NAME:
        node["alternateName"] = SITE_SHORT_NAME
    if DEFAULT_DESCRIPTION:
        node["description"] = DEFAULT_DESCRIPTION
    if LOGO_STATIC:
        node["logo"] = {"@type": "ImageObject", "url": static_absolute_url(LOGO_STATIC, request)}
    if DEFAULT_OG_IMAGE_STATIC:
        node["image"] = [static_absolute_url(DEFAULT_OG_IMAGE_STATIC, request)]

    # Scalar fields pulled from settings when present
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
    website_node: dict[str, Any] = {
        "@type": "WebSite",
        "@id": _website_id(request),
        "name": SITE_NAME,
        "url": f"{origin}/",
        "inLanguage": SITE_LOCALE,
        "publisher": {"@id": _business_id(request)},
    }
    if SITE_SHORT_NAME:
        website_node["alternateName"] = SITE_SHORT_NAME
    if SEARCH_URL_TEMPLATE:
        website_node["potentialAction"] = {
            "@type": "SearchAction",
            "target": f"{origin}{SEARCH_URL_TEMPLATE}",
            "query-input": "required name=search_term_string",
        }

    return {
        "@context": "https://schema.org",
        "@graph": [
            build_organization_schema(request),
            website_node,
        ],
    }


# ---------------------------------------------------------------------------
# Breadcrumbs
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Homepage
# ---------------------------------------------------------------------------
def build_homepage_schema(request=None) -> dict[str, Any]:
    """WebPage node for the homepage."""
    origin = site_origin(request)
    return {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "@id": f"{origin}/#webpage",
        "url": f"{origin}/",
        "name": DEFAULT_OG_TITLE or SITE_NAME,
        "description": DEFAULT_DESCRIPTION,
        "inLanguage": SITE_LOCALE,
        "isPartOf": {"@id": _website_id(request)},
        "about": {"@id": _business_id(request)},
    }


# ---------------------------------------------------------------------------
# Product (reference implementation — adapt to your model shapes)
# ---------------------------------------------------------------------------
def build_product_schema(product_main, request=None) -> dict[str, Any]:
    """
    Build Product + BreadcrumbList JSON-LD for a product detail page.

    Expected ``product_main`` attributes:
        - ``.product`` -> the Product model
        - ``.available`` -> bool
        - ``.reference`` -> SKU / MPN string
        - ``.get_absolute_url()``

    Expected ``product`` attributes:
        - ``.name``, ``.description`` (optional), ``.rich_description`` (optional)
        - ``.image``, optionally ``.image_2``, ``.image_3``, ``.image_4``
        - optional ``.brand`` (has ``.name`` and optional ``.image``)
        - optional ``.subcategory`` -> ``.category``
        - ``.available`` (bool)
        - ``.get_absolute_url()``
    """
    product = product_main.product
    page_url = absolute_url(product_main.get_absolute_url(), request)

    images = []
    for field_name in ("image", "image_2", "image_3", "image_4"):
        raw_url = get_safe_image_url(getattr(product, field_name, None))
        if raw_url:
            images.append(absolute_url(raw_url, request))
    if not images and LOGO_STATIC:
        images.append(static_absolute_url(LOGO_STATIC, request))

    description = clean_text(
        getattr(product, "description", "") or getattr(product, "rich_description", ""),
        max_length=300,
    )
    if not description:
        description = f"{product.name} — {SITE_NAME}"

    brand_node = None
    brand = getattr(product, "brand", None)
    if brand:
        brand_logo = get_safe_image_url(getattr(brand, "image", None))
        brand_node = {
            "@type": "Brand",
            "name": brand.name,
            "logo": {"@type": "ImageObject", "url": absolute_url(brand_logo, request)}
            if brand_logo
            else None,
        }

    is_in_stock = bool(
        getattr(product_main, "available", False) and getattr(product, "available", False)
    )
    subcategory = getattr(product, "subcategory", None)
    category = getattr(subcategory, "category", None) if subcategory else None

    product_node = {
        "@type": "Product",
        "@id": f"{page_url}#product",
        "name": clean_text(product.name, max_length=150),
        "description": description,
        "sku": getattr(product_main, "reference", None),
        "mpn": getattr(product_main, "reference", None),
        "url": page_url,
        "image": images,
        "category": category.name if category else None,
        "brand": brand_node,
        "offers": {
            "@type": "Offer",
            "url": page_url,
            "priceCurrency": _setting("SEO_ORGANIZATION_CURRENCY", "USD") or "USD",
            "availability": "https://schema.org/InStock"
            if is_in_stock
            else "https://schema.org/OutOfStock",
            "itemCondition": "https://schema.org/NewCondition",
            "seller": {"@id": _business_id(request)},
        },
    }

    crumbs: list[tuple[str, str]] = [(HOME_LABEL, _home_path())]
    if category:
        crumbs.append((category.name.title(), category.get_absolute_url()))
    if subcategory:
        crumbs.append((subcategory.name.title(), subcategory.get_absolute_url()))
    crumbs.append((product.name.title(), product_main.get_absolute_url()))

    return {
        "@context": "https://schema.org",
        "@graph": [
            product_node,
            build_breadcrumbs(crumbs, request),
        ],
    }


# ---------------------------------------------------------------------------
# Collection (list) page — fully generic
# ---------------------------------------------------------------------------
def build_collection_schema(
    name: str,
    description: str,
    url: str,
    products: Iterable[Any],
    breadcrumbs: Iterable[tuple[str, str]],
    *,
    request=None,
    image_url: str | None = None,
    about: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Build a CollectionPage + compliant ItemList + BreadcrumbList.

    Each product must expose ``.name``, ``.get_absolute_url()``, and optionally ``.image``.
    Uses summary ListItems (position, name, url, image) rather than invalid Product nodes.
    """
    page_url = absolute_url(url, request)
    list_items = []
    for idx, product in enumerate(products, start=1):
        img_raw = get_safe_image_url(getattr(product, "image", None))
        list_items.append(
            {
                "@type": "ListItem",
                "position": idx,
                "name": clean_text(product.name, max_length=120),
                "url": absolute_url(product.get_absolute_url(), request),
                "image": absolute_url(img_raw, request) if img_raw else None,
            }
        )

    collection_node = {
        "@type": "CollectionPage",
        "@id": f"{page_url}#page",
        "url": page_url,
        "name": clean_text(name, max_length=150),
        "description": clean_text(description, max_length=250),
        "inLanguage": SITE_LOCALE,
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


# ---------------------------------------------------------------------------
# Blog (reference implementations — adapt to your models/URL names)
# ---------------------------------------------------------------------------
def build_blog_post_schema(
    post, request=None, *, include_graph: bool = True
) -> dict[str, Any]:
    """
    Build BlogPosting (+ optional BreadcrumbList).

    Expected ``post`` attributes: ``.name``, ``.excerpt`` (optional), ``.content`` (optional),
    ``.author`` (str, optional), ``.thumbnail`` (image field, optional),
    ``.created_at`` / ``.updated_at`` (optional datetimes), ``.get_absolute_url()``.
    """
    post_url = absolute_url(post.get_absolute_url(), request)
    thumb_raw = get_safe_image_url(getattr(post, "thumbnail", None))
    author_name = (getattr(post, "author", "") or "").strip()

    article_node: dict[str, Any] = {
        "@type": "BlogPosting",
        "@id": f"{post_url}#article",
        "headline": clean_text(post.name, max_length=110),
        "description": clean_text(
            getattr(post, "excerpt", "") or getattr(post, "content", ""), max_length=200
        ),
        "url": post_url,
        "inLanguage": SITE_LOCALE,
        "image": {"@type": "ImageObject", "url": absolute_url(thumb_raw, request)}
        if thumb_raw
        else None,
        "author": {"@type": "Person", "name": author_name}
        if author_name
        else {"@id": _business_id(request)},
        "publisher": {"@id": _business_id(request)},
        "datePublished": post.created_at.isoformat()
        if getattr(post, "created_at", None)
        else None,
        "dateModified": post.updated_at.isoformat()
        if getattr(post, "updated_at", None)
        else None,
        "mainEntityOfPage": {"@type": "WebPage", "@id": post_url},
    }

    if not include_graph:
        return clean_schema(article_node)

    crumbs = [
        (HOME_LABEL, _home_path()),
        (BLOG_LABEL, _blog_path()),
        (post.name, post.get_absolute_url()),
    ]
    return {
        "@context": "https://schema.org",
        "@graph": [
            article_node,
            build_breadcrumbs(crumbs, request),
        ],
    }


def build_blog_list_schema(posts: Iterable[Any], request=None) -> dict[str, Any]:
    """Build a Schema.org Blog (using blogPost) + BreadcrumbList."""
    blog_url = absolute_url(_blog_path(), request)
    blog_node = {
        "@type": "Blog",
        "@id": f"{blog_url}#blog",
        "name": f"{BLOG_LABEL} — {SITE_SHORT_NAME or SITE_NAME}",
        "url": blog_url,
        "inLanguage": SITE_LOCALE,
        "publisher": {"@id": _business_id(request)},
        "blogPost": [
            build_blog_post_schema(post, request, include_graph=False) for post in posts
        ],
    }
    crumbs = [
        (HOME_LABEL, _home_path()),
        (BLOG_LABEL, _blog_path()),
    ]
    return {
        "@context": "https://schema.org",
        "@graph": [
            blog_node,
            build_breadcrumbs(crumbs, request),
        ],
    }


# ---------------------------------------------------------------------------
# Contact + FAQ (reference implementation)
# ---------------------------------------------------------------------------
def build_contact_faq_schema(
    faqs: Iterable[tuple[str, str]], request=None
) -> dict[str, Any]:
    """Build ContactPage + FAQPage + BreadcrumbList."""
    contact_url = absolute_url(_contact_path(), request)
    contact_node = {
        "@type": "ContactPage",
        "@id": f"{contact_url}#page",
        "url": contact_url,
        "name": f"Contact — {SITE_NAME}",
        "inLanguage": SITE_LOCALE,
        "isPartOf": {"@id": _website_id(request)},
        "about": {"@id": _business_id(request)},
    }
    faq_node = {
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": question,
                "acceptedAnswer": {"@type": "Answer", "text": answer},
            }
            for question, answer in faqs
        ],
    }
    crumbs = [
        (HOME_LABEL, _home_path()),
        ("Contact", _contact_path()),
    ]
    return {
        "@context": "https://schema.org",
        "@graph": [
            contact_node,
            faq_node,
            build_breadcrumbs(crumbs, request),
        ],
    }


# ---------------------------------------------------------------------------
# SEO context (consumed by templates)
# ---------------------------------------------------------------------------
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
    clean_desc = clean_text(description, max_length=160) if description else DEFAULT_DESCRIPTION
    clean_og_desc = clean_text(og_description, max_length=160) if og_description else clean_desc
    resolved_image = (
        absolute_url(og_image, request)
        if og_image
        else (static_absolute_url(DEFAULT_OG_IMAGE_STATIC, request) if DEFAULT_OG_IMAGE_STATIC else "")
    )
    resolved_canonical = canonical_url or (
        build_canonical_url(request) if request is not None else ""
    )

    return {
        "description": clean_desc,
        "og_title": clean_text(og_title, max_length=120) if og_title else DEFAULT_OG_TITLE,
        "og_description": clean_og_desc,
        "og_image": resolved_image,
        "og_type": og_type,
        "canonical_url": resolved_canonical,
        "robots": robots,
        "structured_data": structured_data,
        "extra_og": clean_schema(extra_og or {}),
    }